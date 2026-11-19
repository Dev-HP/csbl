"""Verossimilhança cross-view: imagem retificada da câmera x mapa de referência.

Interface estável (para depois trocar NCC por descritores aprendidos):
    VerossimilhancaNCC(mapa, celula_m, tau, eps).likelihood(patch) -> array (G_lin, G_col)
"""
from __future__ import annotations

import cv2
import numpy as np


class VerossimilhancaNCC:
    """NCC (TM_CCOEFF_NORMED, calculada por FFT no OpenCV) contra o mapa inteiro,
    reduzida por máximo para a grade da crença.

        l(c) = eps + exp((s(c) − s_max) / tau),   s ∈ [−1, 1]

    Relativo ao melhor casamento da imagem: o piso eps vale "eps vezes o melhor lugar",
    então um falso match nunca zera a posição verdadeira e imagens sem textura
    (scores todos parecidos) quase não mudam a crença.
    """

    def __init__(self, referencia: np.ndarray, res_m: float, celula_m: float,
                 tau: float = 0.08, eps: float = 0.02):
        self.ref = referencia.astype(np.float32)
        self.res_m = res_m
        self.cp = int(round(celula_m / res_m))            # pixels do mapa por célula
        if self.cp < 1 or abs(self.cp * res_m - celula_m) > 1e-6:
            raise ValueError("celula_m deve ser múltiplo inteiro de res_m")
        self.G = (self.ref.shape[0] // self.cp, self.ref.shape[1] // self.cp)
        self.tau, self.eps = tau, eps
        self.ultimo_score = None

    def scores(self, patch: np.ndarray) -> np.ndarray:
        """Mapa de NCC do tamanho da grade (máximo dentro de cada célula)."""
        p = patch.astype(np.float32)
        m = p.shape[0]
        R = cv2.matchTemplate(self.ref, p, cv2.TM_CCOEFF_NORMED)
        S = np.full(self.ref.shape, -1.0, np.float32)
        h = m // 2
        S[h:h + R.shape[0], h:h + R.shape[1]] = R
        g0, g1 = self.G
        S = S[:g0 * self.cp, :g1 * self.cp].reshape(g0, self.cp, g1, self.cp).max(axis=(1, 3))
        S = np.nan_to_num(S, nan=-1.0)
        self.ultimo_score = S
        return S

    def likelihood(self, patch: np.ndarray) -> np.ndarray:
        S = self.scores(patch)
        return self.eps + np.exp((S - S.max()) / self.tau)
