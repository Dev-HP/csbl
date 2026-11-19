"""Avaliação offline em voos novos (sementes diferentes das de calibração).

Métricas por imagem (Seção 4.6 do artigo): falso compromisso, disponibilidade, cobertura,
erro; por voo: tempo até o primeiro compromisso correto. Compara com Top-1 e MAP pontual.

Uso: python tools/avaliar.py --n 50 [--qhat config/qhat_sintetico.json] [--saida resultados]
"""
import argparse
import csv
import json
import os
import time
from multiprocessing import Pool

import numpy as np

from _comum import RAIZ, carregar_mapa, carregar_qhat, voar
from csbl_ros.core import ParamsEst, ParamsSim

_MAPA = _Q = None
R = None


def _init(pasta, qpath):
    global _MAPA, _Q
    _MAPA, _Q = carregar_mapa(pasta), carregar_qhat(qpath)


def _um(args):
    seed, dur, alt, fov, extra = args
    regs = voar(_MAPA, seed, _Q, dur, ParamsSim(altitude=alt, fov_deg=fov), ParamsEst(altitude=alt, fov_deg=fov, **extra))
    for r in regs:
        r["seed"] = seed
    return regs


def resumo(regs, r_ok):
    e_map = np.array([np.hypot(r["map_x"] - r["x"], r["map_y"] - r["y"]) for r in regs])
    e_est = np.array([np.hypot(r["est_x"] - r["x"], r["est_y"] - r["y"]) for r in regs])
    e_top = np.array([np.hypot(r["top1_x"] - r["x"], r["top1_y"] - r["y"]) for r in regs])
    # mesma regra do avaliador_node: GNSS também é compromisso (não ocorre nos voos sem GNSS)
    com = np.array([r["estado"] in ("LOCALIZADO", "RASTREANDO", "GNSS") for r in regs])
    cov = np.array([r["cobre"] for r in regs])
    out = dict(
        imagens=len(regs),
        fc_top1=float(np.mean(e_top > r_ok)),
        fc_map=float(np.mean(e_map > r_ok)),
        fc_csbl=float(np.mean(com & (e_est > r_ok))),
        disponibilidade=float(np.mean(com)),
        cobertura=float(np.mean(cov)),
        erro_mediano_top1=float(np.median(e_top)),
        erro_mediano_map=float(np.median(e_map)),
        erro_mediano_csbl=float(np.median(e_est[com])) if com.any() else None,
        erro_p95_csbl=float(np.percentile(e_est[com], 95)) if com.any() else None,
    )
    tl = []
    for s in sorted({r["seed"] for r in regs}):
        rs = [r for r in regs if r["seed"] == s]
        t = next((r["t"] for r in rs if r["estado"] == "LOCALIZADO"
                  and np.hypot(r["est_x"] - r["x"], r["est_y"] - r["y"]) <= r_ok), None)
        tl.append(t)
    ok = [t for t in tl if t is not None]
    out["voos_localizados"] = f"{len(ok)}/{len(tl)}"
    out["tempo_mediano_ate_localizar_s"] = float(np.median(ok)) if ok else None
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--duracao", type=float, default=120.0)
    ap.add_argument("--r_ok", type=float, default=60.0, help="erro máximo aceito (m) = r de compromisso")
    ap.add_argument("--mapa", default=None)
    ap.add_argument("--qhat", default=None)
    ap.add_argument("--saida", default=os.path.join(RAIZ, "resultados"))
    ap.add_argument("--altitude", type=float, default=300.0, help="altura sobre o solo (m), no sim e no estimador")
    ap.add_argument("--fov_deg", type=float, default=60.0, help="FOV da câmera (lado do quadrado), no sim e no estimador")
    ap.add_argument("--est", nargs="*", default=[], metavar="CHAVE=VALOR",
                    help="parâmetros extras do estimador, ex.: --est n_reloc=3 raio_max_rastreio=180")
    ap.add_argument("--proc", type=int, default=os.cpu_count())
    a = ap.parse_args()
    extra = {k: (int(v) if v.lstrip("-").isdigit() else float(v)) for k, v in (e.split("=", 1) for e in a.est)}
    os.makedirs(a.saida, exist_ok=True)
    t0 = time.time()
    with Pool(a.proc, initializer=_init, initargs=(a.mapa, a.qhat)) as pool:
        regs = [r for v in pool.map(_um, [(s, a.duracao, a.altitude, a.fov_deg, extra) for s in range(a.n)]) for r in v]
    res = resumo(regs, a.r_ok)
    with open(os.path.join(a.saida, "avaliacao.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    campos = [k for k in regs[0] if k not in ("crenca", "conjunto", "imagem")]
    with open(os.path.join(a.saida, "avaliacao_por_imagem.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader(); w.writerows(regs)
    print(f"{a.n} voos em {time.time() - t0:.0f} s")
    print(json.dumps(res, indent=1, ensure_ascii=False))
