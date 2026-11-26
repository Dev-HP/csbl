# Desenha o diagrama ilustrativo de como o modelo ficaria no Simulink (simulink_modelo.png).
# Apenas ilustração: o projeto é modelado e simulado em Python.
# Uso:  python diagrama_simulink.py
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon

FS = 7.2
fig, ax = plt.subplots(figsize=(19, 12.2))
ax.set_xlim(0, 124); ax.set_ylim(-2, 78); ax.axis("off")
fig.patch.set_facecolor("white")

INK = "#1a1a1a"; LINE = "#202020"; LAB = "#303030"
BLUE_BG = "#f2f6fb"; AREA_EDGE = "#9fb3cc"

# ---------- moldura tipo janela de modelo ----------
ax.add_patch(Rectangle((0, -2), 124, 80, fc="#ececec", ec="#888", lw=1.0, zorder=0.1))
ax.add_patch(Rectangle((0, 74.2), 124, 3.8, fc="#dcdcdc", ec="#888", lw=1.0))
ax.text(1.2, 76.1, "Diagrama ilustrativo (estilo Simulink) de exp1_kalman.py  ·  não existe arquivo .slx", fontsize=10, weight="bold", va="center", color=INK)
ax.text(122.8, 76.1, "Solver: Fixed-step discrete  ·  Ts = 0,1 s  ·  Stop time = 60 s", fontsize=8.5,
        va="center", ha="right", color="#444")
ax.add_patch(Rectangle((0.6, -1.4), 122.8, 75.2, fc="white", ec="#bbb", lw=0.8, zorder=0.2))


def area(x, y, w, h, title, color=AREA_EDGE, fc=BLUE_BG):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6",
                                fc=fc, ec=color, lw=1.0, ls="--", zorder=0.5))
    ax.text(x + 0.8, y + h - 0.9, title, fontsize=8.2, weight="bold", color="#3b5578", va="top", zorder=1)


def block(x, y, w, h, text, label=None, kind="rect", fs=FS, fc="white", bold=False, lab_dy=1.3):
    """x,y = centro"""
    if kind == "rect":
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=fc, ec=INK, lw=1.2, zorder=3))
        # sombra leve
        ax.add_patch(Rectangle((x - w / 2 + 0.25, y - h / 2 - 0.25), w, h, fc="#d0d0d0", ec="none", zorder=2))
    elif kind == "gain":
        ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x - w / 2, y + h / 2), (x + w / 2, y)], closed=True,
                             fc=fc, ec=INK, lw=1.2, zorder=3))
    elif kind == "sum":
        ax.add_patch(Circle((x, y), w / 2, fc=fc, ec=INK, lw=1.2, zorder=3))
    ax.text(x - (w * 0.12 if kind == "gain" else 0), y, text, ha="center", va="center", fontsize=fs,
            zorder=4, color=INK, weight="bold" if bold else "normal", linespacing=1.15)
    if label:
        ax.text(x, y - h / 2 - lab_dy, label, ha="center", va="top", fontsize=6.9, color=LAB, zorder=4,
                linespacing=1.1)


def wire(pts, label=None, lpos=0, ldx=0, ldy=0.6, arrow=True, dot=None, color=LINE, lw=1.0, ls="-"):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    ax.plot(xs[:-1] + [xs[-1]], ys, color=color, lw=lw, zorder=1.5, ls=ls, solid_capstyle="butt")
    if arrow:
        ax.annotate("", xy=pts[-1], xytext=pts[-2],
                    arrowprops=dict(arrowstyle="-|>", lw=lw, color=color, mutation_scale=9, shrinkA=0, shrinkB=0),
                    zorder=5)
    if dot:
        ax.plot(*dot, "o", ms=3.2, color=color, zorder=5)
    if label:
        (x0, y0), (x1, y1) = pts[lpos], pts[lpos + 1]
        ax.text((x0 + x1) / 2 + ldx, (y0 + y1) / 2 + ldy, label, ha="center", va="bottom",
                fontsize=6.6, color="#1f4e8c", style="italic", zorder=6)



def goto(x, y, tag, label=None):
    ax.add_patch(Polygon([(x - 2.6, y - 1.5), (x + 1.6, y - 1.5), (x + 2.6, y), (x + 1.6, y + 1.5), (x - 2.6, y + 1.5)],
                         closed=True, fc="#fff8e1", ec=INK, lw=1.1, zorder=3))
    ax.text(x - 0.3, y, f"[{tag}]", ha="center", va="center", fontsize=6.6, zorder=4, family="monospace")
    if label: ax.text(x, y - 2.3, label, ha="center", va="top", fontsize=6.4, color=LAB)

def frm(x, y, tag, label=None):
    ax.add_patch(Polygon([(x - 2.6, y), (x - 1.6, y - 1.5), (x + 2.6, y - 1.5), (x + 2.6, y + 1.5), (x - 1.6, y + 1.5)],
                         closed=True, fc="#fff8e1", ec=INK, lw=1.1, zorder=3))
    ax.text(x + 0.4, y, f"[{tag}]", ha="center", va="center", fontsize=6.6, zorder=4, family="monospace")
    if label: ax.text(x, y - 2.3, label, ha="center", va="top", fontsize=6.4, color=LAB)

# ================== AREAS ==================
area(1.5, 50.5, 38, 22.5, "① PLANTA — cinemática do drone")
area(1.5, 24.5, 38, 24.5, "② MODELO DA IMU")
ax.text(38.6, 26, "aₘ = a + bₐ + nₐ", ha="right", fontsize=7.5, style="italic", color="#3b5578")
area(41, 50.5, 31, 22.5, "③ GNSS com falha programada")
area(41, 24.5, 31, 24.5, "④ LOCALIZAÇÃO VISUAL (cross-view simulada)")
area(73.5, 24.5, 22.5, 48.5, "⑤ ESTIMADOR", fc="#f6f2fb", color="#a99bd0")
area(97.5, 24.5, 25.4, 48.5, "⑥ AVALIAÇÃO E GRÁFICOS", fc="#f2f9f5", color="#93c4a8")

# ================== ① PLANTA ==================
block(7.5, 63, 8, 6.5, "∿\nSine Wave", "Aceleração real u(t)\n[0,5·sin(0,2t);\n 0,3·cos(0,15t)]")
block(22, 63, 12.5, 8, "x(k+1) = Ax(k) + Bu(k)\ny(k) = Cx(k) + Du(k)", "Discrete State-Space\nDrone (Δt = 0,1 s)\nx₀ = [0; 0; 5; 2]")
block(33, 63, 4.4, 4.6, "H", None, kind="gain")
goto(36.6, 57, "p", "posição real")
wire([(11.5, 63), (15.75, 63)], "u (2×1)")
wire([(28.25, 63), (30.8, 63)], "x")
wire([(35.2, 63), (35.9, 63), (35.9, 59.6), (33.2, 59.6), (33.2, 57), (34, 57)], arrow=True)

# ================== ② IMU ==================
block(8, 41, 9, 5, "[0,03; −0,02]", "Constant  ·  viés bₐ (m/s²)", lab_dy=0.8)
block(8, 32, 9, 5, "Random\nNumber", "Ruído nₐ  σ = 0,05 m/s²\n(seed i)", lab_dy=0.8)
block(22, 36.5, 4.2, 4.2, "+\n+ +", kind="sum", fs=6.5)
block(29.5, 36.5, 6, 5, "ZOH", "Zero-Order\nHold 0,1 s", lab_dy=0.9)
goto(36.3, 36.5, "a_m", "IMU medida")
wire([(14.2, 63), (14.2, 44.5), (22, 44.5), (22, 38.6)], "u", lpos=1, ldx=-2, dot=(14.2, 63))
wire([(12.5, 41), (16.5, 41), (16.5, 37.1), (19.9, 37.1)])
wire([(12.5, 32), (16.5, 32), (16.5, 35.9), (19.9, 35.9)])
wire([(24.1, 36.5), (26.5, 36.5)])
wire([(32.5, 36.5), (33.7, 36.5)])

# ================== ③ GNSS ==================
frm(45.5, 61, "p")
block(53.5, 68, 8, 4.4, "Random\nNumber", None, fs=6.6)
ax.text(58.2, 68, "ruído\nσ = 2 m", fontsize=6.4, va="center", color=LAB)
block(53.5, 61, 3.8, 3.8, "+\n+", kind="sum", fs=6.5)
block(62.5, 61, 6, 4.6, "ZOH", "0,1 s", lab_dy=0.6)
block(50, 54.5, 9, 4.4, "Signal\nBuilder", None, fs=6.6)
ax.text(55.2, 54.5, "1 → 0 → 1\n(sem GNSS em 20–45 s)", fontsize=6.4, va="center", color=LAB)
wire([(48.1, 61), (51.6, 61)])
wire([(53.5, 65.8), (53.5, 62.9)])
wire([(55.4, 61), (59.5, 61)])
wire([(65.5, 61), (80, 61)], "z_gnss", ldx=3)
wire([(54.5, 52.3), (54.5, 51.6), (77, 51.6), (77, 56), (80, 56)], "gnss_ok", lpos=1, ldx=4)

# ================== ④ VISUAL ==================
frm(45.5, 45.5, "p")
block(52, 42.2, 8, 4, "Random\nNumber", None, fs=6.6)
ax.text(56.4, 43.6, "σ = 3 m", fontsize=6.3, color=LAB)
block(66, 41, 4, 4, "+\n+ +", kind="sum", fs=6.2)
block(47.5, 33, 7, 4.4, "Uniform\nRandom", "U(0, 1)", fs=6.6, lab_dy=0.6)
block(55.5, 33, 6, 4.4, "< 0,1", "Compare To\nConstant", fs=6.8, lab_dy=0.6)
block(62, 33, 4, 4, "×", kind="sum", fs=9)
block(62, 38.3, 6.4, 3.2, "[30; 30]", None, fs=6.4)
ax.text(57.6, 38.3, "outlier\n30 m", fontsize=6.2, va="center", ha="right", color=LAB)
block(48.5, 26.9, 8, 3.4, "Pulse\nGenerator", None, fs=6.4)
ax.text(53.2, 25.2, "1 Hz", fontsize=6.4, color=LAB)
wire([(48.1, 45.5), (66, 45.5), (66, 43)])
wire([(56, 42.2), (60, 42.2), (60, 41), (64, 41)])
wire([(51, 33), (52.5, 33)])
wire([(58.5, 33), (60, 33)])
wire([(62, 36.7), (62, 35)])
wire([(64, 33), (66, 33), (66, 39)])
wire([(68, 41), (71, 41), (71, 46), (80, 46)], "z_vis", lpos=2, ldx=2)
wire([(52.5, 26.9), (78, 26.9), (78, 41), (80, 41)], "vis_ok", lpos=0, ldx=10)

# ================== ⑤ KF ==================
frm(76.5, 66, "a_m")
kx, ky, kw, kh = 87, 51.5, 14, 34
block(kx, ky, kw, kh, "", None, fc="#fbfaff")
ax.text(kx, ky + 12.6, "MATLAB Function", ha="center", fontsize=7.8, weight="bold", zorder=6)
ax.text(kx, ky + 10.2, "kf6_gating", ha="center", fontsize=8.2, family="monospace", zorder=6, color="#5a3fb5")
ax.text(kx + 0.6, ky + 6.5, "estado\n[pₓ pᵧ vₓ vᵧ bₓ bᵧ]\n\npredição pela IMU\ncorreção GNSS (R = 4·I)\ncorreção visual (R = 9·I)\ngating χ²₂ > 9,21",
        ha="center", va="top", fontsize=6.3, zorder=6, linespacing=1.25, color="#333")
for yy, nm in [(66, "a_m"), (61, "z_gnss"), (56, "gnss_ok"), (46, "z_vis"), (41, "vis_ok")]:
    ax.text(kx - kw / 2 + 0.4, yy - 1.1, nm, fontsize=5.8, va="center", zorder=6, family="monospace", color="#555")
for yy, nm in [(63, "x_hat"), (53, "P"), (43, "rej")]:
    ax.text(kx + kw / 2 - 0.4, yy - 1.1, nm, fontsize=5.8, va="center", ha="right", zorder=6, family="monospace", color="#555")
ax.text(kx, ky - kh / 2 - 1.2, "Kalman de 6 estados\n(viés no estado)\nalt.: bloco Kalman Filter",
        ha="center", va="top", fontsize=6.6, color=LAB)
wire([(79.1, 66), (80, 66)])

# ================== ⑥ AVALIAÇÃO ==================
frm(101, 68, "p")
block(106.5, 66, 4, 5.5, "+\n\n−", None, fs=6.6)
ax.text(106.5, 62.4, "Subtract", ha="center", va="top", fontsize=6.3, color=LAB)
block(112, 66, 4, 4, "‖u‖", None, fs=7.5)
ax.text(112, 63.2, "Norm", ha="center", va="top", fontsize=6.3, color=LAB)
block(119.5, 69.3, 6, 4, "Scope", None, fs=6.8)
ax.text(119.5, 66.9, "erro e(t)", ha="center", va="top", fontsize=6.3, color=LAB)
block(119.5, 61.5, 6, 4, "To\nWorkspace", None, fs=6.2)
ax.text(119.5, 59.1, "e_log", ha="center", va="top", fontsize=6.3, color=LAB, family="monospace")
block(101, 58, 4, 4, "Sel", None, fs=6.6)
ax.text(101, 55.6, "p̂ = x̂(1:2)", ha="center", va="top", fontsize=6.2, color=LAB)
block(100, 52.6, 3, 2.6, "⊣", None, fs=7)
ax.text(100, 50.9, "Terminator (P)", ha="center", va="top", fontsize=5.9, color=LAB)
frm(110, 51.6, "p")
block(119.5, 52.4, 6, 5, "XY\nGraph", None, fs=6.6)
ax.text(119.5, 49.5, "real × estimada", ha="center", va="top", fontsize=6.3, color=LAB)
block(101, 44, 4, 4, "Sel", None, fs=6.6)
ax.text(101, 41.6, "b̂ = x̂(5:6)", ha="center", va="top", fontsize=6.2, color=LAB)
block(119.5, 44, 6, 4, "Scope", None, fs=6.8)
ax.text(119.5, 41.6, "viés estimado", ha="center", va="top", fontsize=6.3, color=LAB)
block(119.5, 34, 6, 4, "Scope", None, fs=6.8)
ax.text(119.3, 31.6, "medições\nrejeitadas", ha="center", va="top", fontsize=6.3, color=LAB)

wire([(103.6, 68), (103.6, 67.2), (104.5, 67.2)], arrow=True)
wire([(94, 63), (96.5, 63), (96.5, 58), (99, 58)])
wire([(96.5, 58), (96.5, 44), (99, 44)], dot=(96.5, 58))
wire([(103, 58), (103.8, 58), (103.8, 64.8), (104.5, 64.8)])
wire([(103.8, 58), (115, 58), (115, 53.3), (116.5, 53.3)], dot=(103.8, 58))
wire([(112.6, 51.6), (116.5, 51.6)])
wire([(108.5, 66), (110, 66)])
wire([(114, 66), (115, 66), (115, 69.3), (116.5, 69.3)])
wire([(115, 66), (115, 61.5), (116.5, 61.5)], dot=(115, 66))
wire([(94, 53), (98.5, 53)])
wire([(103, 44), (116.5, 44)])
wire([(94, 43), (95.3, 43), (95.3, 34), (116.5, 34)], "rej", lpos=2, ldx=-6)

# ================== PAINEL INFERIOR: código + Monte Carlo ==================
ax.add_patch(FancyBboxPatch((1.5, -0.6), 72.5, 23.4, boxstyle="round,pad=0,rounding_size=0.6",
                            fc="#fbfbf7", ec="#c9c39a", lw=1.0, zorder=0))
ax.text(2.4, 21.9, "Conteúdo do bloco MATLAB Function  kf6_gating", fontsize=8.2, weight="bold", color="#6b5a12", va="top")
code = r"""function [x_hat, P_out, rej] = kf6_gating(a_m, z_gnss, gnss_ok, z_vis, vis_ok)
  persistent x P;   dt = 0.1;
  if isempty(x), x = [0;0;5;2;0;0]; P = diag([4 4 1 1 1e-2 1e-2]); end
  A = [1 0 dt 0; 0 1 0 dt; 0 0 1 0; 0 0 0 1];  B = [dt^2/2 0; 0 dt^2/2; dt 0; 0 dt];
  F = [A -B; zeros(2,4) eye(2)];  G = [B; zeros(2)];  H = [eye(2) zeros(2,4)];
  Q = blkdiag(B*B'*0.05^2, 1e-8*dt*eye(2));
  x = F*x + G*a_m;   P = F*P*F' + Q;                          % predição (IMU)
  rej = 0;
  if gnss_ok,  [x,P] = corrige(x,P,H,z_gnss,4*eye(2));         % GNSS disponível
  elseif vis_ok
      y = z_vis - H*x;  S = H*P*H' + 9*eye(2);
      if y'/S*y > 9.21, rej = 1;                                % gating chi-quadrado (99%)
      else, [x,P] = corrige(x,P,H,z_vis,9*eye(2)); end
  end
  x_hat = x;  P_out = P;
end
function [x,P] = corrige(x,P,H,z,R)
  K = P*H'/(H*P*H' + R);  x = x + K*(z - H*x);  P = (eye(6) - K*H)*P;
end"""
ax.text(2.4, 19.8, code, fontsize=6.55, family="monospace", va="top", color="#222", linespacing=1.32)

ax.add_patch(FancyBboxPatch((75.5, -0.6), 47.4, 23.4, boxstyle="round,pad=0,rounding_size=0.6",
                            fc="#fbfbf7", ec="#c9c39a", lw=1.0, zorder=0))
ax.text(76.4, 21.9, "Script de Monte Carlo (fora do diagrama)", fontsize=8.2, weight="bold", color="#6b5a12", va="top")
mc = r"""mdl = 'csbl_kf_gnss_falha';  N = 200;
in(1:N) = Simulink.SimulationInput(mdl);
for i = 1:N
  in(i) = in(i).setBlockParameter( ...
     [mdl '/Ruido IMU'], 'Seed', num2str(i));
end
out = parsim(in);                 % ou sim() em laço
for i = 1:N
  e = out(i).e_log;  t = out(i).tout;
  w = t >= 20 & t < 45;           % janela sem GNSS
  rmse(i) = sqrt(mean(e(w).^2));
end
fprintf('RMSE medio = %.2f m\n', mean(rmse));"""
ax.text(76.4, 19.8, mc, fontsize=6.55, family="monospace", va="top", color="#222", linespacing=1.32)
ax.text(76.4, 1.2, "Esperado (Tabela 1): ≈ 1,5 m com gating · ≈ 3,8 m só IMU · ≈ 4,0 m sem gating",
        fontsize=6.9, color="#1f4e8c", style="italic")

fig.savefig("simulink_modelo.png", dpi=170, bbox_inches="tight", facecolor="white")
print("ok")
