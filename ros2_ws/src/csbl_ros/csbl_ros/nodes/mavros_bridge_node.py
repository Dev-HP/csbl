"""Ponte de Operação Real (PX4 / ArduPilot via MAVROS + Câmera V4L2/OpenCV).

Converte os dados reais da controladora de voo e da câmera física para os tópicos do CSBL:
  Assina (MAVROS):
    /mavros/imu/data                sensor_msgs/Imu (frame corpo FLU/FRD -> rotaciona para ENU e desconta gravidade)
    /mavros/local_position/odom     nav_msgs/Odometry (VIO / EKF2 local -> /vio/odom)
    /mavros/global_position/raw/fix sensor_msgs/NavSatFix (opcional -> /gnss/fix)
  Câmera Física (se usar_camera_usb=True):
    Captura quadros reais via OpenCV VideoCapture(camera_device) e publica em /camera/image_raw (1 Hz).
"""
from __future__ import annotations

import math

import cv2
import numpy as np
import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Image, Imu, NavSatFix

from csbl_ros.nodes.ros_util import imagem_para_msg, quat_de_yaw


def rotacionar_corpo_para_enu(ax: float, ay: float, az: float, q) -> tuple[float, float, float]:
    """Rotaciona aceleração do frame do corpo (FLU) para ENU usando o quatérnio de atitude e desconta g."""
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


class MavrosBridgeNode(Node):
    def __init__(self):
        super().__init__("csbl_mavros_bridge")
        dp = self.declare_parameter
        dp("usar_camera_usb", True)
        dp("camera_device", 0)
        dp("cam_px", 128)
        dp("taxa_img_hz", 1.0)
        dp("repassar_gnss", False)  # False = voo real sem GNSS (modo CSBL puro)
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
        if g("usar_camera_usb"):
            dev = g("camera_device")
            self.cap = cv2.VideoCapture(dev)
            self.create_timer(1.0 / max(float(g("taxa_img_hz")), 0.1), self._capturar_camera)
            self.get_logger().info(f"Ponte MAVROS + Câmera USB ativa (device={dev}, {self.cam_px}x{self.cam_px} px)")
        else:
            self.get_logger().info("Ponte MAVROS ativa (usando tópico /camera/image_raw externo)")

    def _on_mavros_imu(self, m: Imu):
        ae, an, yaw = rotacionar_corpo_para_enu(
            m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z, m.orientation
        )
        out = Imu()
        out.header = m.header
        out.header.frame_id = "base_link"
        out.linear_acceleration.x = float(ae)
        out.linear_acceleration.y = float(an)
        out.linear_acceleration.z = 9.81
        quat_de_yaw(out.orientation, yaw)
        out.orientation_covariance = m.orientation_covariance
        self.pub_imu.publish(out)

    def _on_mavros_odom(self, m: Odometry):
        out = Odometry()
        out.header = m.header
        out.header.frame_id = "odom"
        out.child_frame_id = "base_link"
        out.pose = m.pose
        out.twist = m.twist
        self.pub_vio.publish(out)

    def _on_mavros_gnss(self, m: NavSatFix):
        if self.repassar_gnss:
            self.pub_gnss.publish(m)

    def _capturar_camera(self):
        if self.cap is None or not self.cap.isOpened():
            return
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        h, w = gray.shape[:2]
        lado = min(h, w)
        y0, x0 = (h - lado) // 2, (w - lado) // 2
        crop = gray[y0:y0 + lado, x0:x0 + lado]
        redim = cv2.resize(crop, (self.cam_px, self.cam_px), interpolation=cv2.INTER_AREA)
        img_f32 = redim.astype(np.float32) / 255.0
        st = self.get_clock().now().to_msg()
        self.pub_img.publish(imagem_para_msg(img_f32, st))

    def destroy_node(self):
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    n = MavrosBridgeNode()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
