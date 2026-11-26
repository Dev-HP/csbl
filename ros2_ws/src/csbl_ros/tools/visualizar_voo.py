"""Figura de um voo: crença sobre o mapa de satélite em alguns instantes + erro no tempo.
Com --quadros, salva um PNG por imagem (para montar vídeo com ffmpeg).

Uso: python tools/visualizar_voo.py --seed 7 [--quadros]
     ffmpeg -framerate 8 -i resultados/quadros/q_%03d.png -pix_fmt yuv420p demo.mp4
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from _comum import RAIZ, carregar_mapa, carregar_qhat, voar  # noqa: E402
from csbl_ros.core import ParamsEst, ParamsSim  # noqa: E402

def descrever_mapa(pasta):
    """Texto do título que diz de onde vem o mapa (real ou sintético), para a figura não enganar."""
    pasta = pasta or os.path.join(RAIZ, "mapas", "sintetico")
    fonte = os.path.join(pasta, "fonte.json")
    if os.path.exists(fonte):
        with open(fonte, encoding="utf-8") as f:
            d = json.load(f)
        dt = lambda s: "/".join(reversed(s.split("-")))
        return (f"Sentinel-2 real ({os.path.basename(os.path.normpath(pasta))}): mapa {dt(d['referencia']['data'])}, "
                f"câmera simulada a partir da imagem de {dt(d['camera']['data'])}")
    return f"mapa SINTÉTICO ({os.path.basename(os.path.normpath(pasta))}): não é imagem de satélite"


COR = {"PROCURANDO": "#8a8a8a", "AMBIGUO": "#eda100", "LOCALIZADO": "#1baf7a", "RASTREANDO": "#2a78d6",
       "GNSS": "#6250d6"}


def painel(ax, mapa, regs, i, titulo=True):
    r = regs[i]
    ext = [0, mapa.largura_m / 1000, 0, mapa.altura_m / 1000]
    ax.imshow(mapa.referencia, cmap="gray", extent=ext, vmin=0, vmax=1)
    b = r["crenca"]
    lb = np.log10(b / b.max() + 1e-9)
    ax.imshow(np.ma.masked_less(lb, -3), cmap="magma", alpha=0.6, extent=ext, vmin=-3, vmax=0)
    ax.contour(np.linspace(0, ext[1], b.shape[1]), np.linspace(ext[3], 0, b.shape[0]),
               r["conjunto"].astype(float), levels=[0.5], colors=["#00e5ff"], linewidths=1.2)
    xs = np.array([q["x"] for q in regs[:i + 1]]) / 1000
    ys = np.array([q["y"] for q in regs[:i + 1]]) / 1000
    ax.plot(xs, ys, color="white", lw=1.2)
    ax.plot(xs[-1], ys[-1], "o", ms=6, mfc="white", mec="black")
    if r["estado"] in ("LOCALIZADO", "RASTREANDO"):
        ax.plot(r["est_x"] / 1000, r["est_y"] / 1000, "x", ms=9, mew=2.2, color=COR[r["estado"]])
    for nome, (x0, y0, x1, y1) in mapa.regioes.items():
        ax.add_patch(plt.Rectangle((x0 / 1000, y0 / 1000), (x1 - x0) / 1000, (y1 - y0) / 1000,
                                   fill=False, ls=":", ec="#ffffffaa", lw=0.8))
        ax.text(x0 / 1000 + 0.03, y1 / 1000 - 0.12, nome, color="white", fontsize=6.5)
    if titulo:
        ax.set_title(f"t = {r['t']:.0f} s · {r['estado']} · raio {r['raio']:.0f} m",
                     fontsize=9, color=COR[r["estado"]], loc="left")
    ax.set_xticks([]); ax.set_yticks([])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--duracao", type=float, default=120.0)
    ap.add_argument("--quadros", action="store_true")
    ap.add_argument("--saida", default=os.path.join(RAIZ, "resultados"))
    ap.add_argument("--mapa", default=None, help="pasta do mapa (padrão: mapas/sintetico)")
    ap.add_argument("--qhat", default=None, help="tabela q̂ (padrão: config/qhat_sintetico.json)")
    ap.add_argument("--altitude", type=float, default=300.0, help="altura sobre o solo (m), no sim e no estimador")
    ap.add_argument("--est", nargs="*", default=[], metavar="CHAVE=VALOR",
                    help="parâmetros extras do estimador, ex.: --est n_reloc=3 raio_max_rastreio=180")
    a = ap.parse_args()
    extra = {k: (int(v) if v.lstrip("-").isdigit() else float(v)) for k, v in (e.split("=", 1) for e in a.est)}
    mapa, q = carregar_mapa(a.mapa), carregar_qhat(a.qhat)
    regs = voar(mapa, a.seed, q, a.duracao, ParamsSim(altitude=a.altitude), ParamsEst(altitude=a.altitude, **extra),
                guardar_crenca=True)
    os.makedirs(a.saida, exist_ok=True)

    ks = [0, 5]
    k_loc = next((i for i, r in enumerate(regs) if r["estado"] == "LOCALIZADO"), len(regs) - 1)
    ks += [max(k_loc - 1, 6), min(k_loc + 30, len(regs) - 1)]
    fig = plt.figure(figsize=(14, 7.6))
    for j, i in enumerate(ks):
        painel(fig.add_subplot(2, 4, j + 1), mapa, regs, i)
    ax = fig.add_subplot(2, 1, 2)
    t = [r["t"] for r in regs]
    e_est = [np.hypot(r["est_x"] - r["x"], r["est_y"] - r["y"]) for r in regs]
    e_top = [np.hypot(r["top1_x"] - r["x"], r["top1_y"] - r["y"]) for r in regs]
    ax.semilogy(t, e_top, color="#eb6834", lw=1.2, label="Top-1 (só a imagem atual)")
    ax.semilogy(t, e_est, color="#2a78d6", lw=1.8, label="estimativa CSBL")
    ax.semilogy(t, [r["raio"] for r in regs], color="#6250d6", lw=1.2, ls="--", label="raio do conjunto Cₖ")
    ax.axhline(60, color="#52514e", lw=0.8, ls=":")
    ax.text(t[-1], 64, "r = 60 m", ha="right", fontsize=8, color="#52514e")
    for i in range(len(regs) - 1):
        ax.axvspan(t[i], t[i + 1], color=COR[regs[i]["estado"]], alpha=0.12, lw=0)
    ax.set_xlabel("tempo de voo sem GNSS (s)"); ax.set_ylabel("metros (escala log)")
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.text(0.005, 0.03, "fundo: cinza = procurando · amarelo = ambíguo · verde = localizado · azul = rastreando",
            transform=ax.transAxes, fontsize=7.5, color="#52514e")
    ax.spines[["top", "right"]].set_visible(False)
    cfg = f"{a.altitude:.0f} m" + ("" if not extra else " · " + ", ".join(f"{k}={v}" for k, v in extra.items()))
    fig.suptitle(f"Relocalização global sem GNSS — voo seed {a.seed} ({cfg})\n{descrever_mapa(a.mapa)}",
                 fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    out = os.path.join(a.saida, f"voo_seed{a.seed}.png")
    fig.savefig(out, dpi=150)
    print("figura:", out, "| primeiro LOCALIZADO em t =", regs[k_loc]["t"])

    if a.quadros:
        pasta = os.path.join(a.saida, "quadros"); os.makedirs(pasta, exist_ok=True)
        for i in range(len(regs)):
            f, ax = plt.subplots(figsize=(6, 6))
            painel(ax, mapa, regs, i)
            f.tight_layout(); f.savefig(os.path.join(pasta, f"q_{i:03d}.png"), dpi=110); plt.close(f)
        print("quadros em", pasta)
