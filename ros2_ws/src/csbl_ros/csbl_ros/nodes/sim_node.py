"""Nó de simulação: voo do drone sobre o mapa de satélite e todos os sensores.

Publica
  /imu/data            sensor_msgs/Imu        aceleração (frame ENU, já com viés e ruído) + rumo da bússola
  /vio/odom            nav_msgs/Odometry      posição integrada pela VIO (frame odom, com deriva)
  /gnss/fix            sensor_msgs/NavSatFix  STATUS_NO_FIX fora das janelas de GNSS
  /camera/image_raw    sensor_msgs/Image      câmera nadir (mono8)
  /ground_truth/pose   geometry_msgs/PoseStamped  verdade (só o avaliador usa)
  /ground_truth/path   nav_msgs/Path
  /mapa/satelite       nav_msgs/OccupancyGrid (transient local) mapa de referência para o RViz
"""
from __future__ import annotations

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from builtin_interfaces.msg import Time
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.node import Node
from sensor_msgs.msg import Image, Imu, NavSatFix, NavSatStatus
from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster

from csbl_ros.core import MapaGeo, ParamsSim, Simulador
from csbl_ros.nodes.ros_util import (QOS_MAPA, imagem_para_msg, pasta_share, quat_de_yaw,
                                    satelite_para_occupancy, tempo_msg, timer_estavel)


class SimNode(Node):
    def __init__(self):
        super().__init__("csbl_sim")
        dp = self.declare_parameter
        dp("mapa_dir", "")
        dp("seed", 43)
        dp("fator_tempo", 1.0)            # 2.0 = duas vezes mais rápido que o tempo real
        dp("duracao_s", 120.0)            # duração do voo em s (0.0 = sem fim)
        dp("velocidade", 12.0)
        dp("altitude", 300.0)
        dp("fov_deg", 60.0)
        dp("cam_px", 128)
        dp("taxa_img_hz", 1.0)
        dp("janelas_gnss", [0.0, 0.0])    # pares [t0, t1, t2, t3, ...] com GNSS disponível
        dp("x0", float("nan"))
        dp("y0", float("nan"))
        g = lambda n: self.get_parameter(n).value

        pasta = g("mapa_dir") or pasta_share("mapas", "sintetico")
        self.mapa = MapaGeo.carregar(pasta)
        jan = list(g("janelas_gnss"))
        janelas = [[jan[i], jan[i + 1]] for i in range(0, len(jan) - 1, 2) if jan[i + 1] > jan[i]]
        x0, y0 = g("x0"), g("y0")
        p = ParamsSim(velocidade=g("velocidade"), altitude=g("altitude"), fov_deg=g("fov_deg"),
                      cam_px=g("cam_px"), taxa_img_hz=g("taxa_img_hz"), janelas_gnss=janelas,
                      x0=None if math.isnan(x0) else x0, y0=None if math.isnan(y0) else y0)
        self.sim = Simulador(self.mapa, p, seed=g("seed"))
        self.duracao = g("duracao_s")

        self.pub_imu = self.create_publisher(Imu, "/imu/data", 50)
        self.pub_vio = self.create_publisher(Odometry, "/vio/odom", 50)
        self.pub_gnss = self.create_publisher(NavSatFix, "/gnss/fix", 10)
        self.pub_img = self.create_publisher(Image, "/camera/image_raw", 5)
        self.pub_gt = self.create_publisher(PoseStamped, "/ground_truth/pose", 50)
        self.pub_gt_path = self.create_publisher(Path, "/ground_truth/path", 5)
        self.pub_mapa = self.create_publisher(OccupancyGrid, "/mapa/satelite", QOS_MAPA)
        self.path = Path()
        self.path.header.frame_id = "map"

        self.tf_static = StaticTransformBroadcaster(self)
        t = TransformStamped()
        t.header.stamp = self._stamp()
        t.header.frame_id, t.child_frame_id = "map", "odom"
        t.transform.rotation.w = 1.0
        self.tf_static.sendTransform(t)

        self._publicar_mapa()
        timer_estavel(self, 5.0, self._publicar_mapa)
        timer_estavel(self, p.dt / max(g("fator_tempo"), 1e-3), self._passo)
        self.get_logger().info(
            f"mapa '{self.mapa.nome}' {self.mapa.largura_m / 1000:.1f} x {self.mapa.altura_m / 1000:.1f} km, "
            f"início sorteado (seed {g('seed')}), GNSS: {janelas or 'indisponível o voo todo'}")

    def _stamp(self) -> Time:
        """Converte self.sim.t em builtin_interfaces/msg/Time para preservar o tempo de voo."""
        return tempo_msg(self.sim.t)

    def _publicar_mapa(self):
        self.pub_mapa.publish(satelite_para_occupancy(self.mapa.referencia, self.mapa.res_m,
                                                      self._stamp()))

    def _passo(self):
        if self.duracao > 0 and self.sim.t >= self.duracao - 1e-9:
            self.get_logger().info("fim do voo")
            raise SystemExit
        o = self.sim.passo()
        st = self._stamp()

        m = Imu()
        m.header.stamp, m.header.frame_id = st, "base_link"
        m.linear_acceleration.x, m.linear_acceleration.y = float(o["imu"][0]), float(o["imu"][1])
        m.linear_acceleration.z = 9.81
        quat_de_yaw(m.orientation, float(o["yaw_medido"]))
        m.orientation_covariance[8] = math.radians(self.sim.p.sigma_yaw_deg) ** 2
        self.pub_imu.publish(m)

        od = Odometry()
        od.header.stamp, od.header.frame_id, od.child_frame_id = st, "odom", "base_link"
        od.pose.pose.position.x, od.pose.pose.position.y = float(o["vio"][0]), float(o["vio"][1])
        od.pose.pose.orientation.w = 1.0
        self.pub_vio.publish(od)

        v = o["verdade"]
        gt = PoseStamped()
        gt.header.stamp, gt.header.frame_id = st, "map"
        gt.pose.position.x, gt.pose.position.y = float(v["x"]), float(v["y"])
        quat_de_yaw(gt.pose.orientation, float(v["yaw"]))
        self.pub_gt.publish(gt)

        if o["gnss"] is not None or self.sim.k % 10 == 0:
            f = NavSatFix()
            f.header.stamp, f.header.frame_id = st, "gnss"
            if o["gnss"] is not None:
                f.status.status = NavSatStatus.STATUS_FIX
                f.latitude, f.longitude = self.mapa.latlon(*o["gnss"])
                f.position_covariance[0] = f.position_covariance[4] = self.sim.p.sigma_gnss ** 2
                f.position_covariance_type = NavSatFix.COVARIANCE_TYPE_DIAGONAL_KNOWN
            else:
                f.status.status = NavSatStatus.STATUS_NO_FIX
            self.pub_gnss.publish(f)

        if "imagem" in o:
            self.pub_img.publish(imagem_para_msg(o["imagem"], st))
            self.path.header.stamp = st
            self.path.poses.append(gt)
            self.pub_gt_path.publish(self.path)


def main(args=None):
    rclpy.init(args=args)
    n = SimNode()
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
