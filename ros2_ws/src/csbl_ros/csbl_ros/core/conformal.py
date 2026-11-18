"""Calibração conformal por trajetória (mesma regra do protótipo csbl.py).

S: matriz n x T de escores (n voos de calibração, T imagens por voo).
q̂_k = quantil( S[:, k] ; ⌈(n+1)(1−α)⌉ / n )   ->   P(c* ∈ C_k) ≥ 1 − α
"""
from __future__ import annotations

import json

import numpy as np


def quantis(S: np.ndarray, alpha: float) -> np.ndarray:
    n = S.shape[0]
    nivel = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return np.quantile(S, nivel, axis=0, method="higher")


class TabelaQhat:
    """q̂ por índice de imagem desde o início da busca; depois do fim usa o último valor."""

    def __init__(self, qhat, alpha: float, info: dict | None = None):
        self.qhat = np.asarray(qhat, float)
        self.alpha = alpha
        self.info = info or {}

    def __call__(self, k: int) -> float:
        if self.qhat.size == 0:
            return 1.0 - self.alpha
        return float(self.qhat[min(k, self.qhat.size - 1)])

    def salvar(self, caminho: str):
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dict(alpha=self.alpha, qhat=self.qhat.tolist(), info=self.info), f, indent=1)

    @staticmethod
    def carregar(caminho: str) -> "TabelaQhat":
        with open(caminho, encoding="utf-8") as f:
            d = json.load(f)
        return TabelaQhat(d["qhat"], d["alpha"], d.get("info"))
