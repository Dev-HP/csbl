"""Simulador do voo e dos sensores (sem ROS). O nó sim_node só publica o que sai daqui.

Modelo do drone: o mesmo do artigo (duplo integrador discreto, Δt = 0,1 s), com a
aceleração escolhida para seguir um rumo que varia suavemente e evita as bordas do mapa.
Sensores: IMU (viés + ruído, frame ENU), bússola (rumo + ruído), VIO (deslocamento com
erro de escala e ruído -> deriva), GNSS (janelas configuráveis) e câmera nadir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .camera import footprint_m, renderizar
from .mapa import MapaGeo


@dataclass
class ParamsSim:
    dt: float = 0.1
    velocidade: float = 12.0              # m/s
    altitude: float = 300.0               # m
    fov_deg: float = 60.0
    cam_px: int = 128
    taxa_img_hz: float = 1.0
    vies_imu: tuple = (0.03, -0.02)       # m/s²
    sigma_imu: float = 0.05               # m/s²
    sigma_yaw_deg: float = 2.0
    vio_erro_escala: float = 0.02         # desvio do fator de escala (sorteado por voo)
    vio_ruido_frac: float = 0.02          # ruído por passo, fração do deslocamento
    sigma_gnss: float = 2.0
    janelas_gnss: list = field(default_factory=list)   # [[t0, t1], ...] com GNSS disponível
    ruido_img: float = 0.03
    margem_m: float = 350.0
    x0: float | None = None               # posição inicial (None = sorteada)
    y0: float | None = None
    yaw0: float | None = None


class Simulador:
    def __init__(self, mapa: MapaGeo, p: ParamsSim | None = None, seed: int = 0):
        self.mapa, self.p = mapa, p or ParamsSim()
        self.r = np.random.default_rng(seed)
        self.r_gnss = np.random.default_rng(seed + 1_000_000)
        P = self.p
        self.largura_cam = footprint_m(P.altitude, P.fov_deg)
        m = P.margem_m
        x = P.x0 if P.x0 is not None else self.r.uniform(m, mapa.largura_m - m)
        y = P.y0 if P.y0 is not None else self.r.uniform(m, mapa.altura_m - m)
        self.yaw = P.yaw0 if P.yaw0 is not None else self.r.uniform(-math.pi, math.pi)
        self.pos = np.array([x, y], float)
        self.vel = P.velocidade * np.array([math.cos(self.yaw), math.sin(self.yaw)])
        self.omega = 0.0
        self.t = 0.0
        self.k = 0
        self.vies = np.array(P.vies_imu, float)
        self.escala_vio = 1.0 + self.r.normal(0, P.vio_erro_escala)
        self.odom = np.zeros(2)                  # posição integrada pela VIO (frame odom)
        self.passos_img = max(1, int(round(1.0 / (P.taxa_img_hz * P.dt))))

    def _gnss_ok(self):
        return any(a <= self.t < b for a, b in self.p.janelas_gnss)

    def _comando_rumo(self):
        """Passeio aleatório na taxa de giro + desvio suave das bordas."""
        P, M = self.p, self.mapa
        self.omega = float(np.clip(self.omega + self.r.normal(0, 0.01), -0.06, 0.06))
        x, y = self.pos
        perto = min(x, y, M.largura_m - x, M.altura_m - y) < P.margem_m + 150
        if perto:
            alvo = math.atan2(M.altura_m / 2 - y, M.largura_m / 2 - x)
            err = (alvo - self.yaw + math.pi) % (2 * math.pi) - math.pi
            self.omega = float(np.clip(0.8 * err, -0.15, 0.15))
        return self.yaw + self.omega * P.dt

    def passo(self) -> dict:
        """Avança Δt. Retorna as leituras dos sensores e a verdade (só para avaliação)."""
        P = self.p
        yaw_novo = self._comando_rumo()
        v_alvo = P.velocidade * np.array([math.cos(yaw_novo), math.sin(yaw_novo)])
        a = (v_alvo - self.vel) / P.dt                                    # aceleração real (ENU)
        desloc = self.vel * P.dt + 0.5 * a * P.dt ** 2                    # x(k+1) = A x + B u
        self.pos = self.pos + desloc
        self.vel = self.vel + a * P.dt
        self.yaw = yaw_novo
        self.t += P.dt
        self.k += 1

        out = dict(t=self.t,
                   verdade=dict(x=self.pos[0], y=self.pos[1], yaw=self.yaw, vx=self.vel[0], vy=self.vel[1]))
        out["imu"] = a + self.vies + self.r.normal(0, P.sigma_imu, 2)
        out["yaw_medido"] = self.yaw + math.radians(self.r.normal(0, P.sigma_yaw_deg))
        d = np.linalg.norm(desloc)
        self.odom = self.odom + self.escala_vio * desloc + self.r.normal(0, P.vio_ruido_frac * d + 1e-3, 2)
        out["vio"] = self.odom.copy()
        out["gnss"] = (self.pos + self.r_gnss.normal(0, P.sigma_gnss, 2)) if self._gnss_ok() else None
        if self.k % self.passos_img == 0:
            out["imagem"] = renderizar(self.mapa.textura, self.mapa.res_m, self.pos[0], self.pos[1], self.yaw,
                                       self.largura_cam, P.cam_px, self.r, ruido=P.ruido_img)
        return out
