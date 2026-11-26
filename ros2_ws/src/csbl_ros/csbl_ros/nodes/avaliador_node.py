"""Nó avaliador: compara a estimativa com a verdade (só ele lê /ground_truth).

Assina /ground_truth/pose e /csbl/estado. Publica /csbl/erro (std_msgs/Float64, m).
Grava um CSV enriquecido por imagem e, ao encerrar, um resumo JSON + registro completo
de autolocalização (marco da 1ª localização, sequência de confirmação e transições).
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import os
import time

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from std_msgs.msg import Float64, String

from csbl_ros.nodes.ros_util import timer_estavel

COMPROMETIDO = ("LOCALIZADO", "RASTREANDO", "GNSS")


class AvaliadorNode(Node):
    def __init__(self):
        super().__init__("csbl_avaliador")
        self.declare_parameter("saida_dir", os.path.join(os.getcwd(), "resultados_ros"))
        self.declare_parameter("r_ok", 60.0)
        self.r_ok = self.get_parameter("r_ok").value
        pasta = self.get_parameter("saida_dir").value
        os.makedirs(pasta, exist_ok=True)
        carimbo = time.strftime("%Y%m%d_%H%M%S")
        self.arq_csv = os.path.join(pasta, f"voo_{carimbo}.csv")
        self.arq_json = os.path.join(pasta, f"resumo_{carimbo}.json")
        self.arq_reg = os.path.join(pasta, f"registro_autolocalizacao_{carimbo}.json")
        self.f = open(self.arq_csv, "w", newline="")
        self.w = csv.writer(self.f)
        self.w.writerow(["t", "estado", "raio", "erro_est", "erro_map", "x", "y", "est_x", "est_y", "lat", "lon",
                         "seguidas", "q_hat", "area_m2", "n_hipoteses", "score_max", "sigma_pos_m"])
        self.gt = None
        self.gt_t, self.gt_xy = [], []          # histórico da verdade por instante (tempo do carimbo)
        self.linhas = []
        self.quadros = []
        self.transicoes = []
        self.marco_autoloc = None
        self._estado_ant = None
        self.t_loc = None
        self.create_subscription(PoseStamped, "/ground_truth/pose", self._gt, 50)
        self.create_subscription(String, "/csbl/estado", self._estado, 10)
        self.pub_erro = self.create_publisher(Float64, "/csbl/erro", 10)
        timer_estavel(self, 10.0, self._log)
        self.get_logger().info(f"gravando em {self.arq_csv}")

    def _gt(self, m: PoseStamped):
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        if self.gt_t and t < self.gt_t[-1]:      # tempo voltou (novo voo): recomeça o histórico
            self.gt_t, self.gt_xy = [], []
        self.gt_t.append(t)
        self.gt_xy.append((m.pose.position.x, m.pose.position.y))
        if len(self.gt_t) > 6000:
            del self.gt_t[:1000], self.gt_xy[:1000]
        self.gt = self.gt_xy[-1]

    def _verdade_em(self, t):
        """Verdade no instante t da imagem (a mais próxima no histórico). Antes usava a última recebida,
        que já está adiantada quando o estimador termina de processar a imagem."""
        if not self.gt_t:
            return None
        i = bisect.bisect_left(self.gt_t, t)
        cand = [j for j in (i - 1, i) if 0 <= j < len(self.gt_t)]
        return self.gt_xy[min(cand, key=lambda j: abs(self.gt_t[j] - t))]

    def _estado(self, m: String):
        if self.gt is None:
            return
        d = json.loads(m.data)
        self.gt = self._verdade_em(float(d["t"]))
        ex, ey = d["est_xy"]
        mx, my = d["map_xy"]
        e = math.hypot(ex - self.gt[0], ey - self.gt[1])
        em = math.hypot(mx - self.gt[0], my - self.gt[1])
        self.pub_erro.publish(Float64(data=float(e)))
        self.linhas.append((d["estado"], e, em))
        seg = d.get("seguidas", 0)
        q_val = d.get("q", 0.0)
        area = d.get("area", 0.0)
        hips = d.get("hipoteses", [])
        smax = d.get("score_max", 0.0)
        sig_p = d.get("sigma_pos_m", d["raio"] / 2.0)

        self.w.writerow([
            f"{d['t']:.2f}", d["estado"], f"{d['raio']:.1f}", f"{e:.2f}", f"{em:.2f}",
            f"{self.gt[0]:.2f}", f"{self.gt[1]:.2f}", f"{ex:.2f}", f"{ey:.2f}",
            f"{d['lat']:.6f}", f"{d['lon']:.6f}",
            seg, f"{q_val:.4f}", f"{area:.0f}", len(hips), f"{smax:.4f}", f"{sig_p:.2f}"
        ])

        reg_q = dict(
            t=round(float(d["t"]), 2), k_img=int(d.get("k_img", len(self.quadros) + 1)),
            estado=d["estado"], seguidas=seg, raio_m=round(float(d["raio"]), 1),
            area_m2=round(float(area), 0), q_hat=round(float(q_val), 4),
            n_hipoteses=len(hips), hipoteses=hips, score_max=round(float(smax), 4),
            x_real=round(float(self.gt[0]), 2), y_real=round(float(self.gt[1]), 2),
            est_x=round(float(ex), 2), est_y=round(float(ey), 2),
            map_x=round(float(mx), 2), map_y=round(float(my), 2),
            lat_est=round(float(d["lat"]), 6), lon_est=round(float(d["lon"]), 6),
            erro_csbl_m=round(float(e), 2), erro_map_m=round(float(em), 2),
            sigma_pos_m=round(float(sig_p), 2),
        )
        self.quadros.append(reg_q)

        if d["estado"] != self._estado_ant:
            self.transicoes.append(dict(
                t_s=reg_q["t"], k_img=reg_q["k_img"],
                de=self._estado_ant or "INICIO", para=d["estado"],
                raio_m=reg_q["raio_m"], n_hipoteses=reg_q["n_hipoteses"],
                erro_csbl_m=reg_q["erro_csbl_m"], erro_map_m=reg_q["erro_map_m"],
            ))
            self._estado_ant = d["estado"]

        if self.t_loc is None and d["estado"] == "LOCALIZADO" and e <= self.r_ok:
            self.t_loc = d["t"]
            ultimos_3 = self.quadros[-3:]
            self.marco_autoloc = dict(
                evento="PRIMEIRA_AUTOLOCALIZACAO_CORRETA",
                t_loc_s=reg_q["t"],
                k_img=reg_q["k_img"],
                posicao_real_xy_m=[reg_q["x_real"], reg_q["y_real"]],
                posicao_estimada_xy_m=[reg_q["est_x"], reg_q["est_y"]],
                coordenadas_geograficas_estimadas=dict(lat=reg_q["lat_est"], lon=reg_q["lon_est"]),
                erro_posicao_m=reg_q["erro_csbl_m"],
                raio_conjunto_conformal_m=reg_q["raio_m"],
                area_conjunto_conformal_m2=reg_q["area_m2"],
                quantil_conformal_qhat=reg_q["q_hat"],
                score_ncc_max=reg_q["score_max"],
                sequencia_confirmacao_consecutiva=[
                    dict(passo=idx + 1, t_s=q["t"], estado=q["estado"], raio_m=q["raio_m"], erro_m=q["erro_csbl_m"])
                    for idx, q in enumerate(ultimos_3)
                ],
            )
            self.get_logger().info(
                f"[AUTOLOCALIZAÇÃO] Confirmada em t = {d['t']:.0f} s (k={reg_q['k_img']}): "
                f"lat={d['lat']:.5f}, lon={d['lon']:.5f} | erro={e:.1f} m | raio={d['raio']:.1f} m"
            )

    def resumo(self) -> dict:
        if not self.linhas:
            return {}
        est = np.array([l[0] in COMPROMETIDO for l in self.linhas])
        e = np.array([l[1] for l in self.linhas])
        em = np.array([l[2] for l in self.linhas])
        return dict(
            imagens=len(self.linhas),
            falso_compromisso=float(np.mean(est & (e > self.r_ok))),
            falso_compromisso_map_pontual=float(np.mean(em > self.r_ok)),
            disponibilidade=float(np.mean(est)),
            erro_mediano_comprometido=float(np.median(e[est])) if est.any() else None,
            erro_rmse_comprometido=float(np.sqrt(np.mean(e[est] ** 2))) if est.any() else None,
            erro_p95_comprometido=float(np.percentile(e[est], 95)) if est.any() else None,
            erro_final_m=float(e[-1]),
            t_primeira_localizacao=self.t_loc,
        )

    def _log(self):
        r = self.resumo()
        if r:
            self.get_logger().info(json.dumps(r))
        self.f.flush()

    def finalizar(self):
        r = self.resumo()
        with open(self.arq_json, "w", encoding="utf-8") as f:
            json.dump(r, f, indent=1, ensure_ascii=False)
        relatorio = dict(
            resumo_global=r,
            marco_autolocalizacao=self.marco_autoloc,
            historico_transicoes=self.transicoes,
        )
        with open(self.arq_reg, "w", encoding="utf-8") as f:
            json.dump(relatorio, f, indent=2, ensure_ascii=False)
        self.f.close()


def main(args=None):
    rclpy.init(args=args)
    n = AvaliadorNode()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, SystemExit, ExternalShutdownException):
        pass
    finally:
        n.finalizar()
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
