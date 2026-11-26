"""Nó do estimador CSBL: o drone descobre onde está no mapa de satélite sem GNSS.

Assina
  /imu/data, /vio/odom, /gnss/fix (usado só se houver fix), /camera/image_raw
Publica
  /csbl/pose        geometry_msgs/PoseWithCovarianceStamped  (a cada IMU, ~10 Hz)
  /csbl/fix         sensor_msgs/NavSatFix   lat/lon estimados (NO_FIX enquanto não localizado)
  /csbl/estado      std_msgs/String (JSON)  estado, raio, área, hipóteses, q̂, lat/lon, seguidas
  /csbl/crenca      nav_msgs/OccupancyGrid  crença em escala log (RViz, esquema 'costmap')
  /csbl/hipoteses   visualization_msgs/MarkerArray  esferas nas hipóteses (tamanho ~ massa)
  /csbl/caminho     nav_msgs/Path            caminho estimado (só quando localizado/rastreando)
Nunca usa /ground_truth.
"""
from __future__ import annotations

import json
import math
import os

import rclpy
from rclpy.executors import ExternalShutdownException
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.node import Node
from sensor_msgs.msg import Image, Imu, NavSatFix, NavSatStatus
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

from csbl_ros.core import (GNSS, LOCALIZADO, RASTREANDO, EstimadorCSBL, MapaGeo, ParamsEst,
                           TabelaQhat)
from csbl_ros.nodes.ros_util import (crenca_para_occupancy, msg_para_imagem, pasta_share, quat_de_yaw,
                                    stamp_s, yaw_de_quat)

COR_ESTADO = {"PROCURANDO": (0.6, 0.6, 0.6), "AMBIGUO": (0.93, 0.63, 0.0), "LOCALIZADO": (0.1, 0.69, 0.48),
              "RASTREANDO": (0.16, 0.47, 0.84), "GNSS": (0.38, 0.31, 0.84)}


class CsblNode(Node):
    def __init__(self):
        super().__init__("csbl_estimador")
        dp = self.declare_parameter
        dp("mapa_dir", "")
        dp("qhat_arquivo", "")
        dp("celula_m", 20.0)
        dp("tau", 0.08)
        dp("eps", 0.02)
        dp("alpha", 0.10)
        dp("r_compromisso", 60.0)
        dp("n_consecutivos", 3)
        dp("n_reloc", 1)                  # salvaguarda: 1 = comportamento publicado; 3 = recomendado em campo
        dp("raio_max_rastreio", 0.0)      # salvaguarda: 0 = sem limite (publicado); 180 m = recomendado
        dp("altitude", 300.0)
        dp("fov_deg", 60.0)
        dp("publicar_crenca", True)
        g = lambda n: self.get_parameter(n).value

        self.mapa = MapaGeo.carregar(g("mapa_dir") or pasta_share("mapas", "sintetico"))
        qarq = g("qhat_arquivo") or pasta_share("config", "qhat_sintetico.json")
        qhat = TabelaQhat.carregar(qarq) if os.path.exists(qarq) else None
        if qhat is None:
            self.get_logger().warn(f"sem q̂ calibrado ({qarq}); usando massa fixa 1−α. Rode tools/calibrar.py.")
        p = ParamsEst(celula_m=g("celula_m"), tau=g("tau"), eps=g("eps"), alpha=g("alpha"),
                      r_compromisso=g("r_compromisso"), n_consecutivos=g("n_consecutivos"),
                      n_reloc=int(g("n_reloc")), raio_max_rastreio=(float(g("raio_max_rastreio")) or None),
                      altitude=g("altitude"), fov_deg=g("fov_deg"))
        self.est = EstimadorCSBL(self.mapa, qhat, p)
        self.pub_crenca_on = g("publicar_crenca")
        self.yaw = None

        self.create_subscription(Imu, "/imu/data", self._imu, 50)
        self.create_subscription(Odometry, "/vio/odom", self._vio, 50)
        self.create_subscription(NavSatFix, "/gnss/fix", self._gnss, 10)
        self.create_subscription(Image, "/camera/image_raw", self._imagem, 5)
        self.pub_pose = self.create_publisher(PoseWithCovarianceStamped, "/csbl/pose", 20)
        self.pub_fix = self.create_publisher(NavSatFix, "/csbl/fix", 10)
        self.pub_estado = self.create_publisher(String, "/csbl/estado", 10)
        self.pub_crenca = self.create_publisher(OccupancyGrid, "/csbl/crenca", 2)
        self.pub_hip = self.create_publisher(MarkerArray, "/csbl/hipoteses", 5)
        self.pub_path = self.create_publisher(Path, "/csbl/caminho", 5)
        self.path = Path()
        self.path.header.frame_id = "map"
        self._estado_ant = None
        self.get_logger().info("CSBL pronto: crença uniforme sobre o mapa inteiro (posição desconhecida)")

    # ---------- entradas ----------
    def _imu(self, m: Imu):
        self.yaw = yaw_de_quat(m.orientation)
        self.est.on_imu([m.linear_acceleration.x, m.linear_acceleration.y])
        self._publicar_pose(m.header.stamp)

    def _vio(self, m: Odometry):
        self.est.on_vio([m.pose.pose.position.x, m.pose.pose.position.y])

    def _gnss(self, m: NavSatFix):
        if m.status.status >= NavSatStatus.STATUS_FIX:
            sig = math.sqrt(max(m.position_covariance[0], 1.0))
            self.est.on_gnss(self.mapa.xy_de_latlon(m.latitude, m.longitude), sig)

    def _imagem(self, m: Image):
        if self.yaw is None:
            return
        r = self.est.on_imagem(msg_para_imagem(m), self.yaw, stamp_s(m.header.stamp))
        st = m.header.stamp
        pe, cov = self.est.pose()
        est_lat, est_lon = self.mapa.latlon(float(pe[0]), float(pe[1]))
        info = {k: r[k] for k in ("t", "estado", "k_img", "q", "raio", "area", "lat", "lon", "compromisso",
                                  "score_max")}
        info["seguidas"] = int(self.est.seguidas)
        info["n_consecutivos"] = int(self.est.p.n_consecutivos)
        info["map_xy"] = list(map(float, r["map_xy"]))
        info["est_xy"] = [float(pe[0]), float(pe[1])]
        info["est_latlon"] = [float(est_lat), float(est_lon)]
        info["sigma_pos_m"] = float(math.sqrt(max(0.5 * (cov[0, 0] + cov[1, 1]), 0.0)))
        info["hipoteses"] = [[round(h[0], 3), round(h[1], 1), round(h[2], 1)] for h in r["hipoteses"][:5]]
        self.pub_estado.publish(String(data=json.dumps(info)))
        fam = "loc" if r["estado"] in (LOCALIZADO, RASTREANDO) else r["estado"]
        if fam != self._estado_ant or (fam == "loc" and r["k_img"] % 15 == 0):
            self.get_logger().info(self._texto_estado(r))
            self._estado_ant = fam
        if self.pub_crenca_on:
            self.pub_crenca.publish(crenca_para_occupancy(self.est.grid.b, self.est.grid.celula_m, st))
        self._publicar_hipoteses(r, st)
        if r["estado"] in (LOCALIZADO, RASTREANDO, GNSS):
            ps = PoseStamped()
            ps.header.stamp, ps.header.frame_id = st, "map"
            ps.pose.position.x, ps.pose.position.y = float(pe[0]), float(pe[1])
            ps.pose.orientation.w = 1.0
            self.path.header.stamp = st
            self.path.poses.append(ps)
            self.pub_path.publish(self.path)

    # ---------- saídas ----------
    def _texto_estado(self, r):
        if r["estado"] == LOCALIZADO:
            return (f"LOCALIZADO em lat {r['lat']:.5f}, lon {r['lon']:.5f} "
                    f"(raio {r['raio']:.0f} m, área {r['area']/1e4:.2f} ha, q̂={r['q']:.3f}, t = {r['t']:.0f} s)")
        if r["estado"] == "AMBIGUO":
            return f"AMBÍGUO: {len(r['hipoteses'])} hipóteses, raio {r['raio']:.0f} m (t = {r['t']:.0f} s)"
        return f"{r['estado']}: raio {r['raio']:.0f} m (seguidas {self.est.seguidas}/{self.est.p.n_consecutivos}, t = {r['t']:.0f} s)"

    def _publicar_pose(self, st):
        pe, cov = self.est.pose()
        m = PoseWithCovarianceStamped()
        m.header.stamp, m.header.frame_id = st, "map"
        m.pose.pose.position.x, m.pose.pose.position.y = float(pe[0]), float(pe[1])
        m.pose.pose.position.z = float(self.est.p.altitude)
        quat_de_yaw(m.pose.pose.orientation, self.yaw or 0.0)
        c = [0.0] * 36
        c[0], c[1], c[6], c[7] = float(cov[0, 0]), float(cov[0, 1]), float(cov[1, 0]), float(cov[1, 1])
        c[14] = c[21] = c[28] = 1e6
        c[35] = math.radians(2.0) ** 2
        m.pose.covariance = c
        self.pub_pose.publish(m)

        f = NavSatFix()
        f.header.stamp, f.header.frame_id = st, "map"
        if self.est.estado in (LOCALIZADO, RASTREANDO, GNSS):
            f.status.status = NavSatStatus.STATUS_FIX
            f.latitude, f.longitude = self.mapa.latlon(float(pe[0]), float(pe[1]))
            f.position_covariance[0], f.position_covariance[4] = float(cov[0, 0]), float(cov[1, 1])
            f.position_covariance_type = NavSatFix.COVARIANCE_TYPE_APPROXIMATED
        else:
            f.status.status = NavSatStatus.STATUS_NO_FIX
        self.pub_fix.publish(f)

    def _publicar_hipoteses(self, r, st):
        arr = MarkerArray()
        apagar = Marker()
        apagar.action = Marker.DELETEALL
        arr.markers.append(apagar)
        cor = COR_ESTADO.get(r["estado"], (1.0, 1.0, 1.0))
        for i, (massa, x, y) in enumerate(r["hipoteses"][:8]):
            mk = Marker()
            mk.header.stamp, mk.header.frame_id = st, "map"
            mk.ns, mk.id, mk.type, mk.action = "hipoteses", i, Marker.SPHERE, Marker.ADD
            mk.pose.position.x, mk.pose.position.y, mk.pose.position.z = float(x), float(y), 5.0
            mk.pose.orientation.w = 1.0
            d = 60.0 + 340.0 * math.sqrt(max(massa, 0.0))
            mk.scale.x = mk.scale.y = mk.scale.z = d
            mk.color.r, mk.color.g, mk.color.b = cor
            mk.color.a = 0.55
            arr.markers.append(mk)
            tx = Marker()
            tx.header = mk.header
            tx.ns, tx.id, tx.type, tx.action = "rotulos", i, Marker.TEXT_VIEW_FACING, Marker.ADD
            tx.pose.position.x, tx.pose.position.y, tx.pose.position.z = float(x), float(y) + d, 10.0
            tx.pose.orientation.w = 1.0
            tx.scale.z = 90.0
            tx.color.r = tx.color.g = tx.color.b = tx.color.a = 1.0
            tx.text = f"{100 * massa:.0f}%"
            arr.markers.append(tx)
        st_txt = Marker()
        st_txt.header.stamp, st_txt.header.frame_id = st, "map"
        st_txt.ns, st_txt.id, st_txt.type, st_txt.action = "estado", 0, Marker.TEXT_VIEW_FACING, Marker.ADD
        st_txt.pose.position.x = self.mapa.largura_m / 2
        st_txt.pose.position.y = self.mapa.altura_m + 150.0
        st_txt.pose.orientation.w = 1.0
        st_txt.scale.z = 160.0
        st_txt.color.r, st_txt.color.g, st_txt.color.b = cor
        st_txt.color.a = 1.0
        st_txt.text = self._texto_estado(r)
        arr.markers.append(st_txt)
        self.pub_hip.publish(arr)


def main(args=None):
    rclpy.init(args=args)
    n = CsblNode()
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
