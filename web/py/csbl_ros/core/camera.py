"""Câmera nadir: renderiza a imagem do drone a partir da textura e a retifica para o
estimador (norte para cima, na resolução do mapa).

Convenção de rumo (yaw): ângulo em rad a partir do leste, anti-horário (ENU).
Na imagem da câmera, "para cima" = frente do drone e "para a direita" = lado direito.
"""
from __future__ import annotations

import math

import cv2
import numpy as np


def footprint_m(altitude_m: float, fov_deg: float) -> float:
    """Largura do chão vista pela câmera nadir."""
    return 2.0 * altitude_m * math.tan(math.radians(fov_deg) / 2.0)


def renderizar(textura: np.ndarray, res_m: float, x: float, y: float, yaw: float,
               largura_m: float, n_px: int, rng: np.random.Generator | None = None,
               ruido: float = 0.02, desfoque: float = 0.5) -> np.ndarray:
    """Imagem n_px x n_px (float32, [0,1]) que a câmera veria em (x, y, yaw)."""
    H = textura.shape[0]
    s = largura_m / n_px                     # m por pixel da câmera
    c = (n_px - 1) / 2.0
    sy, cy = math.sin(yaw), math.cos(yaw)
    # pixel da câmera (u, v) -> mundo:  pos + (u-c)·s·direita + (c-v)·s·frente
    # direita = (sin yaw, −cos yaw); frente = (cos yaw, sin yaw)
    # mundo -> pixel do mapa: col = x/res − 0,5 ; lin = H − y/res − 0,5
    a_u = (s * sy) / res_m;  a_v = (-s * cy) / res_m
    col0 = x / res_m - 0.5 - a_u * c - a_v * c
    # y_mundo = y + (u-c)·s·(−cos) + (c−v)·s·sin  ->  lin = H − y_mundo/res − 0,5
    lin_u = (s * cy) / res_m
    lin_v = (s * sy) / res_m
    lin0 = H - y / res_m - 0.5 - lin_u * c - lin_v * c
    M = np.array([[a_u, a_v, col0], [lin_u, lin_v, lin0]], np.float32)
    img = cv2.warpAffine(textura, M, (n_px, n_px), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT)
    if desfoque > 0:
        img = cv2.GaussianBlur(img, (0, 0), desfoque)
    if rng is not None and ruido > 0:
        img = img + rng.normal(0, ruido, img.shape).astype(np.float32)
    return np.clip(img, 0, 1).astype(np.float32)


def retificar(img: np.ndarray, yaw_medido: float, largura_m: float, res_mapa_m: float) -> np.ndarray:
    """Gira a imagem da câmera para norte-para-cima e reamostra para a resolução do mapa.
    Recorta o maior quadrado interno que não tem cantos vazios em qualquer rumo."""
    n = img.shape[0]
    s = largura_m / n
    c = (n - 1) / 2.0
    m = int(math.floor(largura_m / res_mapa_m / math.sqrt(2.0)))
    m -= (m + 1) % 2                          # ímpar, centro bem definido
    cm = (m - 1) / 2.0
    sy, cy = math.sin(yaw_medido), math.cos(yaw_medido)
    # saída (j, i) norte-para-cima: leste = (j−cm)·res, norte = (cm−i)·res
    # direita = leste·sin + norte·(−cos);  frente = leste·cos + norte·sin
    # u = c + direita/s ;  v = c − frente/s
    r = res_mapa_m / s
    u_j, u_i = r * sy, r * cy
    v_j, v_i = -r * cy, r * sy
    u0 = c - u_j * cm - u_i * cm
    v0 = c - v_j * cm - v_i * cm
    M = np.array([[u_j, u_i, u0], [v_j, v_i, v0]], np.float32)
    return cv2.warpAffine(img, M, (m, m), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REFLECT)
