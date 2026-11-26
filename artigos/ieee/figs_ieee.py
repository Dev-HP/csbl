"""Gera as figuras e os números auxiliares do artigo IEEE a partir dos resultados JÁ GRAVADOS.

Não roda calibração nem avaliação: lê resultados_mapa_real/*, mapas_reais/* e resultados_ros/*.
A única medição nova é o tempo de processamento por imagem (seção de implementação), feita
rodando o estimador em um voo e gravada em fig/tempo_processamento.json.

Uso (na raiz do repositório):  python artigos/ieee/figs_ieee.py
"""
import csv
import json
import os
import platform
import sys
import time

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker  # noqa: F401
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

AQUI = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(AQUI, "..", "..", "ros2_ws", "src", "csbl_ros")
sys.path.insert(0, PKG)
from csbl_ros.core import EstimadorCSBL, MapaGeo, ParamsEst, ParamsSim, Simulador, TabelaQhat  # noqa: E402
from csbl_ros.core.camera import footprint_m, renderizar, retificar  # noqa: E402

FIG = os.path.join(AQUI, "fig")
os.makedirs(FIG, exist_ok=True)
RES = os.path.join(PKG, "resultados_mapa_real")
MAPAS = os.path.join(PKG, "mapas_reais")
R_OK = 60.0
COMPROMETIDO = ("LOCALIZADO", "RASTREANDO", "GNSS")

# largura de coluna IEEE: 3,5 pol; página: 7,16 pol
COL, PAG = 3.5, 7.16
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})
# vírgula decimal nos eixos (texto em português)
VIRGULA = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ","))
COR = {"top1": "#E4572E", "map": "#F3A712", "csbl": "#2E6FBA", "cinza": "#7A7A7A"}

# cenários avaliados (pasta de resultados, rótulo curto, cor das curvas)
CENARIOS = [
    ("A_seca_300m_salvaguardas", "PVH seca (A)", "#2E6FBA"),
    ("B_chuva_300m_salvaguardas", "PVH chuva (B)", "#8E44AD"),
    ("C_seca_120m_salvaguardas", "PVH 120 m (C)", "#E4572E"),
    ("vilhena_salvaguardas", "Vilhena", "#1B998B"),
]


def ler_imagem(caminho, cor=True):
    buf = np.fromfile(caminho, np.uint8)                   # caminhos com acento no Windows
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR if cor else cv2.IMREAD_GRAYSCALE)
    return img[:, :, ::-1] if cor else img


def ler_csv(pasta):
    with open(os.path.join(RES, pasta, "avaliacao_por_imagem.csv"), encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    for r in linhas:
        for k in ("t", "x", "y", "est_x", "est_y", "map_x", "map_y", "top1_x", "top1_y", "raio", "q"):
            r[k] = float(r[k])
        r["seed"] = int(r["seed"])
        r["com"] = r["estado"] in COMPROMETIDO
        r["e_est"] = np.hypot(r["est_x"] - r["x"], r["est_y"] - r["y"])
        r["e_map"] = np.hypot(r["map_x"] - r["x"], r["map_y"] - r["y"])
        r["e_top"] = np.hypot(r["top1_x"] - r["x"], r["top1_y"] - r["y"])
    return linhas


def ler_json(*partes):
    with open(os.path.join(*partes), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- Fig. 1: arquitetura
def fig_arquitetura():
    fig, ax = plt.subplots(figsize=(PAG, 1.9))
    ax.set_xlim(0, 100), ax.set_ylim(0, 30), ax.axis("off")
    caixas = [
        (1, 15, 14, "Câmera nadir\n1 Hz", "imagem $I_k$\n+ rumo $\\psi_k$", "#E3EEF9"),
        (18, 15, 14, "Retificação", "norte p/ cima,\n10 m/px", "#E3EEF9"),
        (35, 15, 15, "Verossimilhança\nNCC", "$\\ell_k(c)$ sobre\no mapa inteiro", "#FDF1DC"),
        (53, 15, 15, "Filtro de Bayes\nem grade", "$b_k(c)$, células\nde 20 m", "#E6F4EA"),
        (71, 15, 13, "Conjunto\nconformal", "$C_k=\\mathrm{HPD}(\\hat q_k)$", "#ECE6F7"),
        (87, 15, 12, "Decisão", "localizar ou\nabster-se", "#ECE6F7"),
    ]
    for x, y, w, tit, sub, cor in caixas:
        ax.add_patch(FancyBboxPatch((x, y), w, 12, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc=cor, ec="#444", lw=0.8))
        ax.text(x + w / 2, y + 8.3, tit, ha="center", va="center", fontsize=7.2, weight="bold")
        ax.text(x + w / 2, y + 3.0, sub, ha="center", va="center", fontsize=6.4)
    for x0, x1 in [(15.4, 17.6), (32.4, 34.6), (50.4, 52.6), (68.4, 70.6), (84.4, 86.6)]:
        ax.add_patch(FancyArrowPatch((x0, 21), (x1, 21), arrowstyle="-|>", mutation_scale=8, lw=0.9, color="#333"))
    # entradas inferiores
    baixo = [
        (35, 1, 15, "Mapa de satélite\n(Sentinel-2, data A)", "#FDF1DC", 42.5),
        (53, 1, 15, "VIO / fluxo óptico\n$\\Delta\\mathbf{p}_k$ (predição)", "#E6F4EA", 60.5),
        (71, 1, 13, "$\\hat q_k$ calibrado\n(100 voos)", "#ECE6F7", 77.5),
        (87, 1, 12, "KF6 (IMU 10 Hz)\n+ viés", "#E3EEF9", 93),
    ]
    for x, y, w, tit, cor, xa in baixo:
        ax.add_patch(FancyBboxPatch((x, y), w, 8, boxstyle="round,pad=0.3,rounding_size=1.0",
                                    fc="white", ec=cor.replace("#", "#") if False else "#888", lw=0.7, ls="--"))
        ax.text(x + w / 2, y + 4, tit, ha="center", va="center", fontsize=6.3)
        ax.add_patch(FancyArrowPatch((xa, 9.6), (xa, 14.4), arrowstyle="-|>", mutation_scale=7, lw=0.8, color="#555"))
    ax.text(1, 6.5, "Estados: PROCURANDO → AMBÍGUO →\nLOCALIZADO ↔ RASTREANDO (KF6)\nA verdade (GNSS) só entra no avaliador.",
            fontsize=6.3, va="center", color="#333")
    fig.savefig(os.path.join(FIG, "fig_arquitetura.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 2: mapas e datas
def fig_mapas():
    paineis = [
        ("pvh_s2_seca2024_seca2025", "referencia_rgb.png", "(a) Porto Velho — mapa\n31/07/2024"),
        ("pvh_s2_seca2024_seca2025", "camera_rgb.png", "(b) Porto Velho — câmera\n27/08/2025 (seca)"),
        ("pvh_s2_seca2024_chuva2023", "camera_rgb.png", "(c) Porto Velho — câmera\n16/11/2023 (chuva)"),
        ("vilhena_seca2024_seca2025", "referencia_rgb.png", "(d) Vilhena — mapa\n10/07/2024"),
        ("vilhena_seca2024_seca2025", "camera_rgb.png", "(e) Vilhena — câmera\n25/07/2025"),
    ]
    fig, axs = plt.subplots(1, 5, figsize=(PAG, 1.72))
    for ax, (pasta, arq, tit) in zip(axs, paineis):
        img = ler_imagem(os.path.join(MAPAS, pasta, arq))
        ax.imshow(img)
        ax.set_title(tit, fontsize=6.8, pad=2)
        ax.set_xticks([]), ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(True), s.set_linewidth(0.4)
    # barra de escala de 2 km (200 px a 10 m/px) no primeiro painel
    axs[0].plot([560, 760], [770, 770], color="white", lw=2)
    axs[0].text(660, 750, "2 km", color="white", ha="center", va="bottom", fontsize=6)
    fig.subplots_adjust(wspace=0.04)
    fig.savefig(os.path.join(FIG, "fig_mapas.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 3: o que a câmera vê (300 m x 120 m)
def fig_camera():
    m = MapaGeo.carregar(os.path.join(MAPAS, "pvh_s2_seca2024_seca2025"))
    x, y, yaw = 4300.0, 3900.0, 0.6
    rng = np.random.default_rng(1)
    fig, axs = plt.subplots(1, 4, figsize=(COL, 1.08))
    for j, alt in enumerate((300.0, 120.0)):
        larg = footprint_m(alt, 60.0)
        img = renderizar(m.textura, m.res_m, x, y, yaw, larg, 128, rng, ruido=0.03)
        pat = retificar(img, yaw, larg, m.res_m)
        axs[2 * j].imshow(img, cmap="gray", vmin=0, vmax=1)
        axs[2 * j].set_title(f"{alt:.0f} m: câmera\n({larg:.0f} m de chão)", fontsize=6.2, pad=2)
        axs[2 * j + 1].imshow(pat, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        axs[2 * j + 1].set_title(f"retificada\n{pat.shape[0]}×{pat.shape[1]} px", fontsize=6.2, pad=2)
    for ax in axs:
        ax.set_xticks([]), ax.set_yticks([])
    fig.subplots_adjust(wspace=0.08)
    fig.savefig(os.path.join(FIG, "fig_camera.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 4: q̂_k
def fig_qhat():
    fig, ax = plt.subplots(figsize=(COL, 1.75))
    for pasta, rot, cor in CENARIOS:
        q = np.array(ler_json(RES, pasta, "qhat.json")["qhat"])
        ax.plot(np.arange(1, len(q) + 1), q, color=cor, lw=1.1, label=rot)
    ax.axhline(0.9, color=COR["cinza"], lw=0.6, ls=":", label="$1-\\alpha=0{,}9$")
    ax.yaxis.set_major_formatter(VIRGULA)
    ax.set_xlabel("índice da imagem $k$ desde o início da busca (1 Hz)")
    ax.set_ylabel("$\\hat q_k$ (massa do conjunto)")
    ax.set_xlim(0, 121), ax.set_ylim(0, 1.02)
    ax.legend(loc="lower right", ncol=2, frameon=False, fontsize=6.3)
    fig.savefig(os.path.join(FIG, "fig_qhat.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 5: falso compromisso com IC
def fig_falso_compromisso():
    fig, ax = plt.subplots(figsize=(COL, 1.85))
    larg = 0.26
    for j, (pasta, rot, _) in enumerate(CENARIOS):
        ic = ler_json(RES, pasta, "intervalos_confianca.json")
        for i, (chave, nome, cor) in enumerate([("fc_top1", "Top-1", COR["top1"]), ("fc_map", "MAP", COR["map"]),
                                                ("fc_csbl", "CSBL", COR["csbl"])]):
            v, (lo, hi) = 100 * ic[chave]["valor"], (100 * ic[chave]["ic95"][0], 100 * ic[chave]["ic95"][1])
            xb = j + (i - 1) * larg
            ax.bar(xb, v, larg, color=cor, label=nome if j == 0 else None, zorder=2)
            ax.errorbar(xb, v, yerr=[[v - lo], [hi - v]], color="#222", lw=0.7, capsize=1.5, zorder=3)
            if chave == "fc_csbl":
                ax.text(xb, hi + 1.5, f"{v:.1f}".replace(".", ","), ha="center", fontsize=6, color=cor)
    ax.set_yscale("symlog", linthresh=1)
    ax.set_yticks([0, 1, 5, 10, 50, 100])
    ax.set_yticklabels(["0", "1", "5", "10", "50", "100"])
    ax.set_ylabel("falso compromisso (%)")
    ax.set_xticks(range(len(CENARIOS)), [c[1] for c in CENARIOS])
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.set_ylim(0, 120)
    fig.savefig(os.path.join(FIG, "fig_falso_compromisso.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 6: evolução no tempo
def fig_tempo(dados):
    fig, axs = plt.subplots(1, 2, figsize=(COL, 1.7), sharex=True)
    for pasta, rot, cor in CENARIOS:
        L = dados[pasta]
        ks = sorted({r["t"] for r in L})
        t = np.array(ks)
        por_t = {}
        for r in L:
            por_t.setdefault(r["t"], []).append(r)
        disp = np.array([np.mean([r["com"] for r in por_t[k]]) for k in ks])
        fc = np.array([np.mean([r["com"] and r["e_est"] > R_OK for r in por_t[k]]) for k in ks])
        axs[0].plot(t, 100 * disp, color=cor, lw=1.0, label=rot)
        axs[1].plot(t, 100 * fc, color=cor, lw=1.0)
    axs[0].set_ylabel("voos comprometidos (%)")
    axs[1].set_ylabel("falso compromisso (%)")
    for ax in axs:
        ax.set_xlabel("tempo sem GNSS (s)")
    axs[1].set_ylim(0, 5)
    axs[0].legend(frameon=False, loc="lower right", fontsize=5.8)
    fig.subplots_adjust(wspace=0.45)
    fig.savefig(os.path.join(FIG, "fig_tempo.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 7: CDF do erro
def fig_erro(dados):
    fig, ax = plt.subplots(figsize=(COL, 1.75))
    for pasta, rot, cor in [CENARIOS[0], CENARIOS[3]]:
        L = dados[pasta]
        e_csbl = np.sort([r["e_est"] for r in L if r["com"]])
        e_map = np.sort([r["e_map"] for r in L])
        ax.plot(e_csbl, np.linspace(0, 1, len(e_csbl)), color=cor, lw=1.2, label=f"CSBL comprometido — {rot}")
        ax.plot(e_map, np.linspace(0, 1, len(e_map)), color=cor, lw=0.9, ls="--", label=f"MAP (todas as imagens) — {rot}")
    ax.axvline(R_OK, color=COR["cinza"], lw=0.6, ls=":")
    ax.text(R_OK * 1.08, 0.62, "$r=60$ m", fontsize=6.5, color=COR["cinza"])
    ax.yaxis.set_major_formatter(VIRGULA)
    ax.set_xscale("log")
    ax.set_xlim(0.5, 1.2e4)
    ax.set_xlabel("erro de posição (m)")
    ax.set_ylabel("fração das imagens")
    ax.legend(frameon=False, loc="lower right", fontsize=5.8)
    fig.savefig(os.path.join(FIG, "fig_erro_cdf.pdf"))
    plt.close(fig)


# ---------------------------------------------------------------- figuras de voo já geradas
def copiar_voos():
    for orig, dest in [(os.path.join(RES, "figuras", "voo_seed10.png"), "fig_voo_pvh_seed10.png"),
                       (os.path.join(RES, "figuras_vilhena", "voo_seed43.png"), "fig_voo_vilhena_seed43.png"),
                       (os.path.join(RES, "figuras_vilhena", "voo_seed7.png"), "fig_voo_vilhena_seed7.png")]:
        with open(orig, "rb") as f, open(os.path.join(FIG, dest), "wb") as g:
            g.write(f.read())


# ---------------------------------------------------------------- números auxiliares
def numeros(dados):
    out = {}
    for pasta, rot, _ in CENARIOS:
        L = dados[pasta]
        seeds = sorted({r["seed"] for r in L})
        t_loc, fc_voo = [], 0
        for s in seeds:
            rs = [r for r in L if r["seed"] == s]
            t = next((r["t"] for r in rs if r["estado"] == "LOCALIZADO" and r["e_est"] <= R_OK), None)
            if t is not None:
                t_loc.append(t)
            fc_voo += any(r["com"] and r["e_est"] > R_OK for r in rs)
        e_fc = [r["e_est"] for r in L if r["com"] and r["e_est"] > R_OK]
        out[pasta] = dict(rotulo=rot, t_loc_p25_p50_p75=[float(v) for v in np.percentile(t_loc, [25, 50, 75])],
                          t_loc_max=float(max(t_loc)), voos_com_falso_compromisso=fc_voo,
                          erro_max_falso_compromisso_m=float(max(e_fc)) if e_fc else None,
                          imagens_falso_compromisso=len(e_fc))
    with open(os.path.join(FIG, "numeros_auxiliares.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    return out


def tempo_processamento():
    """Tempo do passo por imagem (predição + NCC + atualização + HPD + decisão) num voo de 120 s."""
    m = MapaGeo.carregar(os.path.join(MAPAS, "pvh_s2_seca2024_seca2025"))
    q = TabelaQhat.carregar(os.path.join(RES, "A_seca_300m_salvaguardas", "qhat.json"))
    sim = Simulador(m, ParamsSim(), seed=3)
    est = EstimadorCSBL(m, q, ParamsEst(n_reloc=3, raio_max_rastreio=180.0))
    ts = []
    for _ in range(1200):
        o = sim.passo()
        est.on_imu(o["imu"])
        est.on_vio(o["vio"])
        if "imagem" in o:
            t0 = time.perf_counter()
            est.on_imagem(o["imagem"], o["yaw_medido"], o["t"])
            ts.append(1000 * (time.perf_counter() - t0))
    ts = np.array(ts[1:])
    res = dict(imagens=len(ts), mediana_ms=float(np.median(ts)), p95_ms=float(np.percentile(ts, 95)),
               grade=list(est.grid.shape), mapa_px=[m.H, m.W], cpu=platform.processor(),
               python=platform.python_version(), opencv=cv2.__version__, numpy=np.__version__)
    with open(os.path.join(FIG, "tempo_processamento.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    return res


if __name__ == "__main__":
    dados = {p: ler_csv(p) for p, _, _ in CENARIOS}
    fig_arquitetura()
    fig_mapas()
    fig_camera()
    fig_qhat()
    fig_falso_compromisso()
    fig_tempo(dados)
    fig_erro(dados)
    copiar_voos()
    print(json.dumps(numeros(dados), indent=1, ensure_ascii=False))
    print(json.dumps(tempo_processamento(), indent=1, ensure_ascii=False))
    print("figuras em", FIG)
