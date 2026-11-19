"""Intervalos de confiança por voo (bootstrap) para as métricas de tools/avaliar.py.

As imagens de um mesmo voo são correlacionadas; a unidade independente é o voo. Este script
reamostra VOOS com reposição e recalcula as métricas agregadas (mesmas definições de avaliar.py).
Lê o CSV já gravado, então não roda nenhuma simulação.

Uso: python tools/intervalos.py [--csv resultados/avaliacao_por_imagem.csv] [--B 5000] [--r_ok 60]
"""
import argparse
import csv
import json
import os

import numpy as np

from _comum import RAIZ

COMPROMETIDO = ("LOCALIZADO", "RASTREANDO", "GNSS")


def por_voo(caminho, r_ok):
    with open(caminho, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    voos = {}
    for r in linhas:
        e = lambda a, b: np.hypot(float(r[a]) - float(r["x"]), float(r[b]) - float(r["y"]))
        com = r["estado"] in COMPROMETIDO
        voos.setdefault(r["seed"], []).append((
            com and e("est_x", "est_y") > r_ok,     # falso compromisso CSBL
            e("map_x", "map_y") > r_ok,              # falso compromisso MAP
            e("top1_x", "top1_y") > r_ok,            # falso compromisso Top-1
            com,                                     # disponibilidade
            r["cobre"] == "True",                    # cobertura
        ))
    # por voo: somas e número de imagens (agregado = soma das somas / soma das imagens)
    return np.array([np.sum(np.array(v, float), axis=0) for v in voos.values()]), \
        np.array([len(v) for v in voos.values()], float)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=os.path.join(RAIZ, "resultados", "avaliacao_por_imagem.csv"))
    ap.add_argument("--B", type=int, default=5000)
    ap.add_argument("--r_ok", type=float, default=60.0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    S, n = por_voo(a.csv, a.r_ok)
    nomes = ["fc_csbl", "fc_map", "fc_top1", "disponibilidade", "cobertura"]
    pontual = S.sum(0) / n.sum()
    rng = np.random.default_rng(a.seed)
    idx = rng.integers(0, len(n), (a.B, len(n)))
    boot = S[idx].sum(1) / n[idx].sum(1)[:, None]
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    res = dict(csv=os.path.relpath(a.csv, RAIZ).replace(os.sep, "/"), voos=int(len(n)), imagens=int(n.sum()), B=a.B,
               voos_com_falso_compromisso_csbl=int((S[:, 0] > 0).sum()))
    for i, k in enumerate(nomes):
        res[k] = dict(valor=round(float(pontual[i]), 4), ic95=[round(float(lo[i]), 4), round(float(hi[i]), 4)])
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return res


if __name__ == "__main__":
    main()
