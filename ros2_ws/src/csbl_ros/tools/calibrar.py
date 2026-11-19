"""Calibração conformal por trajetória: roda N voos offline, guarda o escore da posição
verdadeira em cada imagem e calcula q̂_k (Seção 3.5 do artigo).

Uso: python tools/calibrar.py --n 100 --alpha 0.10 --duracao 120 [--mapa pasta] [--saida arquivo.json]
"""
import argparse
import os
import time
from multiprocessing import Pool

import numpy as np

from _comum import RAIZ, carregar_mapa, voar
from csbl_ros.core import ParamsEst, ParamsSim, TabelaQhat, quantis

_MAPA = None


def _init(pasta):
    global _MAPA
    _MAPA = carregar_mapa(pasta)


def _um(args):
    seed, dur, alt, fov, extra = args
    return [r["score_verdade"] for r in voar(_MAPA, seed, None, dur, ParamsSim(altitude=alt, fov_deg=fov),
                                             ParamsEst(altitude=alt, fov_deg=fov, **extra))]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--duracao", type=float, default=120.0)
    ap.add_argument("--seed0", type=int, default=10_000)       # sementes separadas das de teste
    ap.add_argument("--mapa", default=None)
    ap.add_argument("--saida", default=os.path.join(RAIZ, "config", "qhat_sintetico.json"))
    ap.add_argument("--altitude", type=float, default=300.0, help="altura sobre o solo (m), no sim e no estimador")
    ap.add_argument("--fov_deg", type=float, default=60.0, help="FOV da câmera (lado do quadrado), no sim e no estimador")
    ap.add_argument("--est", nargs="*", default=[], metavar="CHAVE=VALOR",
                    help="parâmetros extras do estimador, ex.: --est n_reloc=3 raio_max_rastreio=180")
    ap.add_argument("--proc", type=int, default=os.cpu_count())
    a = ap.parse_args()
    extra = {k: (int(v) if v.lstrip("-").isdigit() else float(v)) for k, v in (e.split("=", 1) for e in a.est)}
    t0 = time.time()
    with Pool(a.proc, initializer=_init, initargs=(a.mapa,)) as pool:
        S = np.array(pool.map(_um, [(a.seed0 + i, a.duracao, a.altitude, a.fov_deg, extra) for i in range(a.n)]))
    q = quantis(S, a.alpha)
    TabelaQhat(q, a.alpha, dict(n=a.n, duracao=a.duracao, seed0=a.seed0, altitude=a.altitude, fov_deg=a.fov_deg, est=extra,
                                mapa=a.mapa or "sintetico")).salvar(a.saida)
    print(f"{a.n} voos em {time.time() - t0:.0f} s -> {a.saida}")
    print("q_hat nas imagens 0, 5, 10, 20, 40, 80:", np.round(q[[0, 5, 10, 20, 40, min(80, len(q) - 1)]], 3))
