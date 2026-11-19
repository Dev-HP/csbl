"""Crença em grade sobre o mapa (filtro de Bayes discreto) e conjunto HPD.

Mesma lógica do protótipo csbl.py, agora com a grade na orientação da imagem
(linha 0 = norte) para casar direto com o mapa de satélite.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter, label, shift as nd_shift, sum_labels


class GridBelief:
    def __init__(self, shape, celula_m: float, H_m: float):
        self.shape = tuple(shape)
        self.celula_m = celula_m
        self.H_m = H_m                                   # altura do mapa em metros (para converter y)
        self.b = np.full(self.shape, 1.0 / np.prod(self.shape))

    # ---------- conversões ----------
    def celula_de_xy(self, x, y):
        lin = int((self.H_m - y) // self.celula_m)
        col = int(x // self.celula_m)
        return min(max(lin, 0), self.shape[0] - 1), min(max(col, 0), self.shape[1] - 1)

    def xy_de_celula(self, lin, col):
        return (col + 0.5) * self.celula_m, self.H_m - (lin + 0.5) * self.celula_m

    # ---------- inicialização ----------
    def uniforme(self):
        self.b[:] = 1.0 / self.b.size

    def gaussiana(self, x, y, sigma_m):
        lin, col = np.mgrid[0:self.shape[0], 0:self.shape[1]]
        cx, cy = self.xy_de_celula(lin, col)
        self.b = np.exp(-((cx - x) ** 2 + (cy - y) ** 2) / (2 * sigma_m ** 2)) + 1e-300
        self.b /= self.b.sum()

    # ---------- filtro ----------
    def predict(self, dx_m: float, dy_m: float, sigma_m: float):
        """Desloca a crença pelo movimento relativo (VIO) e borra pela incerteza dele."""
        d_lin, d_col = -dy_m / self.celula_m, dx_m / self.celula_m
        b = nd_shift(self.b, (d_lin, d_col), order=1, mode="constant", cval=0.0)
        b = gaussian_filter(b, sigma_m / self.celula_m + 0.5)
        b += 1e-12 * b.max() + 1e-300                    # piso: nenhuma célula fica impossível
        self.b = b / b.sum()

    def update(self, lik: np.ndarray):
        b = self.b * lik
        s = b.sum()
        self.b = b / s if s > 0 else lik / lik.sum()

    # ---------- leitura ----------
    def map_celula(self):
        return np.unravel_index(int(np.argmax(self.b)), self.shape)

    def map_xy(self):
        return self.xy_de_celula(*self.map_celula())

    def hpd_set(self, q: float) -> np.ndarray:
        if q >= 1.0:
            return np.ones(self.shape, bool)
        f = self.b.ravel()
        o = np.argsort(-f)
        n = int(np.searchsorted(np.cumsum(f[o]), min(q, 1.0) - 1e-12)) + 1
        m = np.zeros(f.size, bool)
        m[o[:min(n, f.size)]] = True
        return m.reshape(self.shape)

    def score_da_verdade(self, x, y) -> float:
        """Escore de não conformidade: massa necessária para incluir a célula verdadeira."""
        v = self.b[self.celula_de_xy(x, y)]
        return float(self.b[self.b >= v].sum())

    def descrever_conjunto(self, C: np.ndarray):
        """Raio (m) em torno do MAP, área (m²), nº de hipóteses (componentes) e seus centros."""
        lm, cm = self.map_celula()
        idx = np.argwhere(C)
        raio = float(np.max(np.hypot(idx[:, 0] - lm, idx[:, 1] - cm))) * self.celula_m + self.celula_m / 2
        rot, n = label(C, structure=np.ones((3, 3)))
        hip = []
        if n:
            # massa e centroide ponderado de cada componente, vetorizados (antes: um laço com uma
            # varredura da grade por componente, lento quando o conjunto está fragmentado)
            idx = np.arange(1, n + 1)
            lin, col = np.indices(self.shape)
            massa = sum_labels(self.b, rot, idx)
            l_med = sum_labels(self.b * lin, rot, idx) / massa
            c_med = sum_labels(self.b * col, rot, idx) / massa
            hip = [(float(m), *self.xy_de_celula(l, c)) for m, l, c in zip(massa, l_med, c_med)]
        hip.sort(reverse=True)
        return raio, float(C.sum()) * self.celula_m ** 2, hip
