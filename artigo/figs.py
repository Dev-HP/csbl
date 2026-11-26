# Gera as figuras do artigo na pasta fig/ (arquitetura, fluxo, hipóteses, resultados).
# Pré-requisito: rodar antes  TWIN=1.0 python csbl.py  (cria res_CSBL_1.0.npy).
# Uso:  python figs.py
import os
os.environ["TWIN"] = "1.0"
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import csbl as C

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#52514e",
                     "axes.labelcolor": "#0b0b0b", "xtick.color": "#52514e", "ytick.color": "#52514e"})
BLUE, ORANGE, AQUA, YELLOW, VIOLET = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#6250d6"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
OUT = "fig"; os.makedirs(OUT, exist_ok=True)

def box(ax, x, y, w, h, title, lines, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02",
                                fc=color + "22", ec=color, lw=1.6))
    ax.text(x + w / 2, y + h - 0.07, title, ha="center", va="top", fontsize=10.5, weight="bold", color=INK)
    for i, s in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.2 - i * 0.1, s, ha="center", va="top", fontsize=9, color=INK2)

def arrow(ax, x0, y0, x1, y1, txt=None, curved=False):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", lw=1.4, color=INK2,
                                connectionstyle="arc3,rad=-0.25" if curved else "arc3"))
    if txt: ax.text((x0 + x1) / 2, (y0 + y1) / 2 - (0.24 if curved else -0.03), txt, ha="center",
                    va="bottom" if not curved else "top", fontsize=8.5, color=INK2, style="italic")

# Figura 1 - arquitetura
fig, ax = plt.subplots(figsize=(10, 3.0)); ax.set_xlim(0, 4.3); ax.set_ylim(-0.42, 0.72); ax.axis("off")
W, H, Y = 0.92, 0.6, 0.08
specs = [("Ambiente do UAV", ["simulador Python + ROS 2", "duplo integrador, IMU, VIO", "perda de GNSS simulada"], BLUE),
         ("Percepção", ["câmera nadir RGB", "IMU / VIO", "deslocamento Δₖ"], AQUA),
         ("Referência", ["ortofotos / satélite", "matching cross-view", "verossimilhança ℓₖ(c)"], YELLOW),
         ("CSBL", ["crença bₖ(c) em grade", "conjunto conformal Cₖ", "decidir ou abster-se"], VIOLET)]
for i, (t, l, c) in enumerate(specs):
    box(ax, 0.05 + i * 1.07, Y, W, H, t, l, c)
    if i < 3: arrow(ax, 0.05 + i * 1.07 + W + 0.01, Y + H / 2, 0.05 + (i + 1) * 1.07 - 0.01, Y + H / 2)
arrow(ax, 0.05 + 3 * 1.07 + W / 2, Y - 0.02, 0.05 + 1.07 + W / 2, Y - 0.02,
      "histórico da trajetória realimenta a predição", curved=True)
fig.savefig(f"{OUT}/fig1_arquitetura.png", dpi=220, bbox_inches="tight"); plt.close(fig)

# Figura 2 - fluxo
fig, ax = plt.subplots(figsize=(10, 1.5)); ax.set_xlim(0, 5.25); ax.set_ylim(0.05, 0.62); ax.axis("off")
steps = [("1. Aquisição", ["imagem Iₖ, IMU"], BLUE), ("2. Movimento", ["Δₖ e Σₖ (VIO)"], AQUA),
         ("3. Cross-view", ["ℓₖ(c) no mapa"], YELLOW), ("4. Atualização", ["bₖ ∝ ℓₖ · (Δₖ ∗ bₖ₋₁)"], VIOLET),
         ("5. Decisão", ["Cₖ, compromisso", "ou abstenção"], ORANGE)]
for i, (t, l, c) in enumerate(steps):
    box(ax, 0.03 + i * 1.04, 0.1, 0.9, 0.5, t, l, c)
    if i < 4: arrow(ax, 0.03 + i * 1.04 + 0.91, 0.35, 0.03 + (i + 1) * 1.04 - 0.01, 0.35)
fig.savefig(f"{OUT}/fig2_fluxo.png", dpi=220, bbox_inches="tight"); plt.close(fig)

# Figura 3 - evolucao real das hipoteses (prototipo)
q = C.calibrate(100, 1, True)
for seed in range(40):
    r = np.random.default_rng(1000 + seed)
    o = C.run(r, True)
    if C.in_twin(o[0]["p"]) and np.linalg.norm(o[3]["map"] - o[3]["p"]) > 100 and \
       np.linalg.norm(o[25]["map"] - o[25]["p"]) < 30:
        break
P = np.array([s["p"] for s in o])
fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.7))
for ax, k in zip(axs, [3, 10, 25]):
    post = o[k]["post"]
    ax.imshow(np.log10(post.T + 1e-9), origin="lower", extent=[0, C.L, 0, C.L], cmap="Blues", vmin=-6, vmax=-1)
    S = C.hpd_set(post, q[k])
    ax.contour(C.xs, C.xs, S.T.astype(float), levels=[0.5], colors=[ORANGE], linewidths=1.6)
    for c0 in (C.R1, C.R1 + C.D):
        ax.add_patch(plt.Circle(c0, C.RAD, fill=False, ls="--", ec=INK2, lw=0.8))
    ax.plot(P[:k + 1, 0], P[:k + 1, 1], color=INK, lw=1.4)
    ax.plot(*P[k], "o", ms=6, mfc="white", mec=INK, mew=1.5)
    ax.set_title(f"k = {k} s", fontsize=10, color=INK); ax.set_xticks([]); ax.set_yticks([])
axs[0].plot([], [], color=ORANGE, lw=1.6, label="conjunto Cₖ (90%)")
axs[0].plot([], [], color=INK, lw=1.4, label="trajetória real")
axs[0].plot([], [], ls="--", color=INK2, lw=0.8, label="regiões gêmeas")
fig.legend(loc="lower center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, -0.04))
fig.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig(f"{OUT}/fig3_hipoteses.png", dpi=220, bbox_inches="tight"); plt.close(fig)

# Figura 5 - resultados ao longo do tempo (TWIN=1.0)
R = np.load("res_CSBL_1.0.npy", allow_pickle=True).item()
t = np.arange(C.T)
m = lambda k: R[k].reshape(200, C.T).mean(0)
fig, axs = plt.subplots(1, 2, figsize=(10.5, 3.6))
ax = axs[0]
for k, lab, col in [("fc_top1", "Cross-view Top-1", ORANGE), ("fc_map", "Filtro (MAP pontual)", BLUE),
                    ("fc_set", "CSBL", VIOLET)]:
    ax.plot(t, m(k), color=col, lw=2, label=lab)
ax.set_xlabel("tempo desde a perda do GNSS (s)"); ax.set_ylabel("taxa de falso compromisso")
ax.set_title("(a) Compromissos incorretos", fontsize=10, loc="left")
ax.legend(frameon=False, fontsize=8.5)
ax = axs[1]
ax.plot(t, m("cov"), color=AQUA, lw=2, label="cobertura de Cₖ")
ax.plot(t, m("commit"), color=VIOLET, lw=2, label="fração com compromisso")
ax.axhline(0.9, color=INK2, lw=1, ls=":"); ax.text(58, 0.86, "1 − α = 0,90", ha="right", fontsize=8, color=INK2)
ax.set_xlabel("tempo desde a perda do GNSS (s)"); ax.set_ylabel("proporção")
ax.set_title("(b) Cobertura e disponibilidade do CSBL", fontsize=10, loc="left")
ax.legend(frameon=False, fontsize=8.5, loc="lower right")
for ax in axs:
    ax.set_ylim(0, 1.02); ax.grid(color=GRID, lw=0.6); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{OUT}/fig5_resultados.png", dpi=220, bbox_inches="tight"); plt.close(fig)
print("seed", 1000 + seed)
