"""Estimador CSBL completo (sem ROS): relocalização global por imagem de satélite
+ rastreamento local por Kalman depois do compromisso.

Fluxo por imagem (Seção 3 do artigo):
  1. predição da crença pelo deslocamento da VIO desde a última imagem
  2. verossimilhança cross-view (NCC da imagem retificada contra o mapa)
  3. atualização bayesiana
  4. conjunto conformal C_k = HPD(q̂_k)
  5. decisão: LOCALIZADO se raio(C_k) ≤ r; senão AMBÍGUO (≥ 2 hipóteses) ou PROCURANDO.
     Depois de um compromisso, se o conjunto voltar a crescer (ex.: sobre mata ou água)
     mas continuar contendo a estimativa do KF, o estado é RASTREANDO (IMU + VIO).
Entre imagens, a IMU alimenta o KF6 (só depois do primeiro compromisso).
A posição verdadeira NUNCA entra aqui.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .camera import footprint_m, retificar
from .conformal import TabelaQhat
from .crossview import VerossimilhancaNCC
from .grid import GridBelief
from .kf import KF6
from .mapa import MapaGeo

PROCURANDO, AMBIGUO, LOCALIZADO, RASTREANDO, GNSS = "PROCURANDO", "AMBIGUO", "LOCALIZADO", "RASTREANDO", "GNSS"


@dataclass
class ParamsEst:
    celula_m: float = 20.0
    tau: float = 0.08
    eps: float = 0.02
    alpha: float = 0.10
    r_compromisso: float = 60.0           # m
    sigma_vio_base: float = 4.0           # m por imagem
    sigma_vio_frac: float = 0.05          # fração do deslocamento
    altitude: float = 300.0               # do barômetro
    fov_deg: float = 60.0
    massa_min_hipotese: float = 0.05      # para contar uma componente como hipótese
    n_consecutivos: int = 3               # imagens seguidas com raio ≤ r antes do 1º compromisso
    # Salvaguardas encontradas na validação em mapa real (Sentinel-2). Os padrões reproduzem o
    # comportamento publicado; os valores recomendados estão em TESTE_DRONE.md.
    n_reloc: int = 1                      # imagens seguidas exigidas para SALTAR (> 3r) para longe do KF
    raio_max_rastreio: float | None = None  # raio máximo do conjunto para continuar em RASTREANDO (None = sem limite)
    dt: float = 0.1


class EstimadorCSBL:
    def __init__(self, mapa: MapaGeo, qhat: TabelaQhat | None, p: ParamsEst | None = None):
        self.mapa, self.p = mapa, p or ParamsEst()
        P = self.p
        self.ver = VerossimilhancaNCC(mapa.referencia, mapa.res_m, P.celula_m, P.tau, P.eps)
        self.grid = GridBelief(self.ver.G, P.celula_m, mapa.altura_m)
        self.qhat = qhat or TabelaQhat([], P.alpha)
        self.kf = KF6(dt=P.dt)
        self.largura_cam = footprint_m(P.altitude, P.fov_deg)
        self.reiniciar()

    def reiniciar(self):
        self.grid.uniforme()
        self.kf = KF6(dt=self.p.dt)
        self.k_img = 0
        self.odom_ult = None
        self.odom_atual = None
        self.t_ult = None
        self.estado = PROCURANDO
        self.seguidas = 0
        self.ultimo = {}

    # ---------- entradas ----------
    def on_imu(self, a_m):
        self.kf.predict(a_m)

    def on_vio(self, odom_xy):
        self.odom_atual = np.asarray(odom_xy, float)

    def on_gnss(self, xy, sigma=2.0):
        xy = np.asarray(xy, float)
        self.grid.gaussiana(xy[0], xy[1], max(sigma, self.p.celula_m))
        if not self.kf.ativo:
            self.kf.iniciar(*xy, sigma_p=sigma)
        else:
            self.kf.update(xy, np.eye(2) * sigma ** 2, gate=None)
        self.estado = GNSS
        self.k_img = 0        # se o GNSS cair de novo, a busca recomeça com a crença ancorada

    def on_imagem(self, img, yaw_medido: float, t: float) -> dict:
        P = self.p
        # 1) predição pelo movimento relativo
        d = np.zeros(2)
        if self.odom_atual is not None and self.odom_ult is not None:
            d = self.odom_atual - self.odom_ult
        if self.k_img > 0:
            sig = P.sigma_vio_base + P.sigma_vio_frac * float(np.linalg.norm(d))
            self.grid.predict(d[0], d[1], sig)
        dt_img = (t - self.t_ult) if self.t_ult is not None else None
        self.odom_ult = None if self.odom_atual is None else self.odom_atual.copy()
        self.t_ult = t
        # 2-3) verossimilhança cross-view e atualização
        patch = retificar(img, yaw_medido, self.largura_cam, self.mapa.res_m)
        lik = self.ver.likelihood(patch)
        self.grid.update(lik)
        # 4) conjunto calibrado
        q = self.qhat(self.k_img)
        C = self.grid.hpd_set(q)
        raio, area, hip = self.grid.descrever_conjunto(C)
        hip = [h for h in hip if h[0] >= P.massa_min_hipotese] or hip[:1]
        mx, my = self.grid.map_xy()
        # 5) decisão
        self.seguidas = self.seguidas + 1 if raio <= P.r_compromisso else 0
        # 1º compromisso exige n imagens seguidas; depois de localizado, basta uma
        precisa = 1 if self.kf.ativo else P.n_consecutivos
        if self.kf.ativo and np.linalg.norm(self.kf.pos - [mx, my]) > 3 * P.r_compromisso:
            precisa = max(precisa, P.n_reloc)            # saltar para longe exige mais evidência
        compromisso = self.seguidas >= precisa
        if compromisso:
            R = np.eye(2) * max(raio / 2.0, P.celula_m / 2.0) ** 2
            v = d / dt_img if (dt_img and dt_img > 0) else np.zeros(2)
            if (not self.kf.ativo) or np.linalg.norm(self.kf.pos - [mx, my]) > 3 * P.r_compromisso:
                self.kf.iniciar(mx, my, *v, sigma_p=max(raio / 2, P.celula_m))
            else:
                self.kf.update([mx, my], R)
                if dt_img:
                    self.kf.update_velocidade(v, sigma_v=1.0)
            self.estado = LOCALIZADO
        elif (self.kf.ativo and bool(C[self.grid.celula_de_xy(*self.kf.pos)]) and len(hip) < 2
              and (P.raio_max_rastreio is None or raio <= P.raio_max_rastreio)):
            self.estado = RASTREANDO
            if raio <= 3 * P.r_compromisso:            # correção fraca, com gating
                self.kf.update([mx, my], np.eye(2) * (raio / 2.0) ** 2)
        else:
            self.estado = AMBIGUO if len(hip) >= 2 else PROCURANDO
        self.k_img += 1
        lat, lon = self.mapa.latlon(mx, my)
        self.ultimo = dict(t=t, estado=self.estado, k_img=self.k_img, q=q, raio=raio, area=area,
                           hipoteses=hip, map_xy=(mx, my), lat=lat, lon=lon, compromisso=compromisso,
                           conjunto=C, score_max=float(self.ver.ultimo_score.max()))
        return self.ultimo

    # ---------- saídas ----------
    def pose(self):
        """Melhor estimativa de posição neste instante e sua covariância 2x2."""
        if self.kf.ativo and self.estado in (LOCALIZADO, RASTREANDO, GNSS):
            return self.kf.pos, self.kf.cov_pos
        mx, my = self.grid.map_xy()
        r = self.ultimo.get("raio", self.mapa.largura_m)
        return np.array([mx, my]), np.eye(2) * (r / 2) ** 2
