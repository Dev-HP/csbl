"""Ponte de operação real (PX4 / ArduPilot via MAVROS + câmera V4L2/OpenCV).

Converte os dados da controladora de voo e da câmera física para os tópicos do CSBL:
  Assina (MAVROS):
    /mavros/imu/data                sensor_msgs/Imu (corpo FLU, atitude em ENU) -> /imu/data (aceleração em ENU)
    /mavros/local_position/odom     nav_msgs/Odometry (EKF local da controladora) -> /vio/odom
    /mavros/global_position/raw/fix sensor_msgs/NavSatFix (opcional) -> /gnss/fix
  Câmera física (se usar_camera_usb=True):
    uma thread lê a câmera continuamente e o timer publica o quadro MAIS RECENTE em /camera/image_raw,
    com o carimbo de tempo da captura (evita os quadros atrasados do buffer do VideoCapture).

Sobre a aceleração: o acelerômetro mede a força específica f = a − g. Rotacionada para ENU, a gravidade fica
só no eixo vertical, então as componentes leste/norte de f são a aceleração horizontal. Isso só vale com a
atitude correta: um erro de 1° na atitude vaza g·sen(1°) ≈ 0,17 m/s² para o plano horizontal.

LIMITAÇÕES CONHECIDAS (este nó é um protótipo de bancada, não um sistema de navegação de voo):
  * a altitude e o FOV usados pelo estimador são parâmetros fixos do csbl_node (não lê barômetro/AGL);
  * não há compensação de rolagem/arfagem: 5° de inclinação a 300 m deslocam a imagem em ~26 m;
  * não há calibração de lente; o recorte quadrado central muda o FOV efetivo (configure fov_deg do
    csbl_node como o FOV do LADO MENOR da imagem);
  * sem GNSS, /mavros/local_position/odom só existe se a controladora tiver outra fonte (fluxo óptico, VIO);
    com GNSS ligado na controladora, essa "odometria" já contém o GNSS;
  * a estimativa do CSBL NÃO é enviada de volta à controladora (não há /mavros/vision_pose).
"""
from __future__ import annotations

import math
import threading

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Image, Imu, NavSatFix

from csbl_ros.nodes.ros_util import imagem_para_msg, quat_de_yaw, timer_estavel


def rotacionar_corpo_para_enu(ax: float, ay: float, az: float, q) -> tuple[float, float, float]:
    """Rotaciona a força específica do corpo (FLU) para ENU pelo quatérnio de atitude.
    Retorna (leste, norte, yaw). A gravidade fica no eixo vertical, que é descartado."""
    x, y, z, w = q.x, q.y, q.z, q.w
    r00 = 1.0 - 2.0 * (y * y + z * z)
    r01 = 2.0 * (x * y - z * w)
    r02 = 2.0 * (x * z + y * w)
    r10 = 2.0 * (x * y + z * w)
    r11 = 1.0 - 2.0 * (x * x + z * z)
    r12 = 2.0 * (y * z - x * w)
    a_east = r00 * ax + r01 * ay + r02 * az
    a_north = r10 * ax + r11 * ay + r12 * az
    yaw = math.atan2(r10, r00)
    return a_east, a_north, yaw


def recortar_quadrado(gray: np.ndarray, n_px: int) -> np.ndarray:
    """Recorte quadrado central redimensionado para n_px x n_px, em float32 [0, 1]."""
    h, w = gray.shape[:2]
    lado = min(h, w)
    y0, x0 = (h - lado) // 2, (w - lado) // 2
    crop = gray[y0:y0 + lado, x0:x0 + lado]
    return cv2.resize(crop, (n_px, n_px), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0


class MavrosBridgeNode(Node):
    def __init__(self):
        super().__init__("csbl_mavros_bridge")
        dp = self.declare_parameter
        dp("usar_camera_usb", True)
        dp("camera_device", 0)
        dp("cam_px", 128)
        dp("taxa_img_hz", 1.0)
        dp("repassar_gnss", False)  # False = voo sem GNSS (modo CSBL puro)
        g = lambda n: self.get_parameter(n).value

        self.cam_px = int(g("cam_px"))
        self.repassar_gnss = bool(g("repassar_gnss"))

        self.pub_imu = self.create_publisher(Imu, "/imu/data", 50)
        self.pub_vio = self.create_publisher(Odometry, "/vio/odom", 50)
        self.pub_gnss = self.create_publisher(NavSatFix, "/gnss/fix", 10)
        self.pub_img = self.create_publisher(Image, "/camera/image_raw", 5)

        self.create_subscription(Imu, "/mavros/imu/data", self._on_mavros_imu, 50)
        self.create_subscription(Odometry, "/mavros/local_position/odom", self._on_mavros_odom, 50)
        self.create_subscription(NavSatFix, "/mavros/global_position/raw/fix", self._on_mavros_gnss, 10)

        self.cap = None
        self._quadro = None            # (imagem float32, carimbo de tempo da captura)
        self._trava = threading.Lock()
        self._rodando = False
        self._thread = None
        if g("usar_camera_usb"):
            dev = g("camera_device")
            self.cap = cv2.VideoCapture(dev)
            if not self.cap.isOpened():
                self.get_logger().error(f"não foi possível abrir a câmera (device={dev})")
            else:
                self._rodando = True
                self._thread = threading.Thread(target=self._ler_camera, daemon=True)
                self._thread.start()
            timer_estavel(self, 1.0 / max(float(g("taxa_img_hz")), 0.1), self._publicar_quadro)
            self.get_logger().info(f"ponte MAVROS + câmera USB ativa (device={dev}, {self.cam_px}x{self.cam_px} px)")
        else:
            self.get_logger().info("ponte MAVROS ativa (usando tópico /camera/image_raw externo)")
        self.get_logger().warn(
            "protótipo de bancada: altitude/FOV fixos no csbl_node, sem compensação de inclinação e "
            "sem retorno da estimativa à controladora (ver docstring de mavros_bridge_node.py)")

    # ---------- MAVROS ----------
    def _on_mavros_imu(self, m: Imu):
        ae, an, yaw = rotacionar_corpo_para_enu(
            m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z, m.orientation)
        out = Imu()
        out.header.stamp = m.header.stamp
        out.header.frame_id = "base_link"
        out.linear_acceleration.x = float(ae)
        out.linear_acceleration.y = float(an)
        out.linear_acceleration.z = 9.81
        quat_de_yaw(out.orientation, yaw)
        out.orientation_covariance = m.orientation_covariance
        self.pub_imu.publish(out)

    def _on_mavros_odom(self, m: Odometry):
        out = Odometry()
        out.header.stamp = m.header.stamp
        out.header.frame_id = "odom"
        out.child_frame_id = "base_link"
        out.pose = m.pose
        out.twist = m.twist
        self.pub_vio.publish(out)

    def _on_mavros_gnss(self, m: NavSatFix):
        if self.repassar_gnss:
            self.pub_gnss.publish(m)

    # ---------- câmera ----------
    def _ler_camera(self):
        """Lê continuamente para esvaziar o buffer do driver; guarda só o quadro mais recente."""
        while self._rodando and rclpy.ok():
            ok, frame = self.cap.read()
            if not ok or frame is None:
                continue
            st = self.get_clock().now().to_msg()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
            img = recortar_quadrado(gray, self.cam_px)
            with self._trava:
                self._quadro = (img, st)

    def _publicar_quadro(self):
        with self._trava:
            q, self._quadro = self._quadro, None
        if q is not None:
            self.pub_img.publish(imagem_para_msg(q[0], q[1]))

    def destroy_node(self):
        self._rodando = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    n = MavrosBridgeNode()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, SystemExit, ExternalShutdownException):
        pass
    finally:
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
