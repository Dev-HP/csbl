# Experimento 2 — protótipo do CSBL (Tabela 2 e Figuras 4 e 5 do artigo).
# Uso:  TWIN=1.0  python csbl.py    (ambiguidade total; gera res_CSBL_1.0.npy, usado pelo figs.py)
#       TWIN=0.95 python csbl.py    (segundo pico com 95% da intensidade)
# No Windows (PowerShell):  $env:TWIN="1.0"; python csbl.py
"""Prototipo CSBL: filtro bayesiano em grade + conjunto conformal calibrado por trajetoria.
Cenario sintetico 2D com duas regioes de aparencia identica (ambiguidade) e falsos matches."""
import numpy as np
from scipy.ndimage import shift as ndshift, gaussian_filter

L = 1000.0; cell = 10.0; G = int(L / cell)
xs = (np.arange(G) + 0.5) * cell
XX, YY = np.meshgrid(xs, xs, indexing="ij")
R1 = np.array([250.0, 300.0]); D = np.array([500.0, 400.0])  # regiao gemea R2 = R1 + D
RAD = 150.0
import os
S_OBS = 25.0; P_OUT = 0.15; EPS = 0.02; TWIN = float(os.environ.get("TWIN", "0.95"))
S_ODO = 3.0; T = 60; V = 10.0
R_COMMIT = 30.0; ALPHA = 0.10

def in_twin(p):
    if np.linalg.norm(p - R1) < RAD: return +1
    if np.linalg.norm(p - (R1 + D)) < RAD: return -1
    return 0

def peak(c, s=S_OBS):
    return np.exp(-((XX - c[0])**2 + (YY - c[1])**2) / (2 * s * s))

def trajectory(r):
    base = R1 if r.random() < 0.5 else R1 + D
    p = base + r.uniform(-60, 60, 2)
    h = r.uniform(0, 2 * np.pi); P = [p.copy()]
    for _ in range(T - 1):
        h += r.normal(0, 0.15)
        p = p + V * np.array([np.cos(h), np.sin(h)])
        p = np.clip(p, 30, L - 30); P.append(p.copy())
    return np.array(P)

def likelihood(p, r):
    if r.random() < P_OUT:  # falso match: pico em local aleatorio
        return EPS + peak(r.uniform(0, L, 2)), True
    pm = p + r.normal(0, S_OBS / 2, 2)  # erro de registro da correspondencia
    l = EPS + peak(pm)
    t = in_twin(p)
    if t: l += TWIN * peak(pm + t * D)  # regiao gemea com aparencia quase identica
    return l, False

def hpd_mass_of_truth(post, p):
    """escore de nao-conformidade: massa acumulada (ordem decrescente) ate incluir a celula verdadeira"""
    i, j = min(int(p[0] // cell), G - 1), min(int(p[1] // cell), G - 1)
    v = post[i, j]
    return post[post >= v].sum()

def hpd_set(post, q):
    f = post.ravel(); o = np.argsort(-f); c = np.cumsum(f[o])
    n = np.searchsorted(c, q) + 1
    m = np.zeros(f.size, bool); m[o[:n]] = True
    return m.reshape(post.shape)

def run(r, temporal=True):
    P = trajectory(r)
    post = np.ones((G, G)) / G**2
    out = []
    for k in range(T):
        if k > 0 and temporal:
            d = P[k] - P[k - 1] + r.normal(0, S_ODO, 2)  # odometria (VIO) ruidosa
            post = ndshift(post, d / cell, order=1, mode="constant", cval=0)
            post = gaussian_filter(post, S_ODO / cell + 0.5) + 1e-12
        l, outl = likelihood(P[k], r)
        post = (post * l) if temporal else l.copy()
        post /= post.sum()
        i, j = np.unravel_index(np.argmax(l), l.shape)
        top1 = np.array([xs[i], xs[j]])
        i, j = np.unravel_index(np.argmax(post), post.shape)
        mapp = np.array([xs[i], xs[j]])
        out.append(dict(p=P[k], post=post.copy(), top1=top1, map=mapp,
                        score=hpd_mass_of_truth(post, P[k])))
    return out

def calibrate(n, seed, temporal=True):
    r = np.random.default_rng(seed)
    S = np.array([[o["score"] for o in run(r, temporal)] for _ in range(n)])  # n x T
    # quantil conformal por instante, com n calibracoes independentes (trajetorias trocaveis)
    lvl = min(1.0, np.ceil((n + 1) * (1 - ALPHA)) / n)
    return np.quantile(S, lvl, axis=0, method="higher")

def evaluate(n, seed, qhat, temporal=True):
    r = np.random.default_rng(seed)
    res = {k: [] for k in ["e_top1", "e_map", "fc_top1", "fc_map", "fc_set", "commit", "cov", "area", "tdis"]}
    for _ in range(n):
        o = run(r, temporal); tdis = T
        for k, st in enumerate(o):
            e1 = np.linalg.norm(st["top1"] - st["p"]); em = np.linalg.norm(st["map"] - st["p"])
            C = hpd_set(st["post"], qhat[k])
            ci = np.argwhere(C) * cell + cell / 2
            radius = np.max(np.linalg.norm(ci - st["map"], axis=1))
            commit = radius <= R_COMMIT
            i, j = min(int(st["p"][0] // cell), G - 1), min(int(st["p"][1] // cell), G - 1)
            res["e_top1"].append(e1); res["e_map"].append(em)
            res["fc_top1"].append(e1 > R_COMMIT); res["fc_map"].append(em > R_COMMIT)
            res["commit"].append(commit); res["fc_set"].append(commit and em > R_COMMIT)
            res["cov"].append(C[i, j]); res["area"].append(C.sum() * cell * cell)
            if commit and em <= R_COMMIT and tdis == T: tdis = k
        res["tdis"].append(tdis)
    return {k: np.array(v) for k, v in res.items()}

if __name__ == "__main__":
    import json
    out = {}
    for name, temporal in [("CSBL", True), ("SemMovimento", False)]:
        q = calibrate(100, 1, temporal)
        r = evaluate(200, 2, q, temporal)
        ncom = r["commit"].sum()
        out[name] = dict(
            rmse_top1=float(np.sqrt(np.mean(r["e_top1"]**2))),
            rmse_map=float(np.sqrt(np.mean(r["e_map"]**2))),
            fc_top1=float(r["fc_top1"].mean()), fc_map=float(r["fc_map"].mean()),
            commit_rate=float(r["commit"].mean()),
            fc_given_commit=float(r["fc_set"].sum() / max(ncom, 1)),
            coverage=float(r["cov"].mean()),
            area_med=float(np.median(r["area"])),
            tdis_med=float(np.median(r["tdis"])),
            rmse_committed=float(np.sqrt(np.mean(r["e_map"][r["commit"]]**2))) if ncom else None,
        )
        np.save(f"res_{name}_{TWIN}.npy", r, allow_pickle=True)
    print(json.dumps(out, indent=1))
    json.dump(out, open(f"csbl_results_{TWIN}.json", "w"), indent=1)
