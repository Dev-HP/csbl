"""Cenários II e III do estudo de caso de Porto Velho (mapa SINTÉTICO com topônimos de Porto Velho).

Reproduz, sem ROS, as trajetórias gravadas em resultados_ros/voo_rio_madeira_pvh.csv e
voo_gnss15s_pvh.csv (seed 21, início em (520, 2250) m, rumo inicial −0,22 rad) e calcula todas as
métricas das tabelas do artigo, com definições explícitas:

  * Top-1: célula de maior NCC da imagem atual;  MAP: célula de maior crença (sempre se compromete);
  * CSBL: estimativa publicada, contada só quando comprometida (LOCALIZADO, RASTREANDO ou GNSS);
  * falso compromisso = fração das 120 imagens com compromisso e erro > r (60 m);
  * "só IMU": KF6 iniciado e corrigido pelo GNSS enquanto ele existe; depois, só predição pela IMU.

O Cenário I (rota guiada Nova PVH → Shopping → IFRO) não é reproduzível com este simulador;
suas métricas vêm do CSV gravado pelo avaliador ROS 2 (resultados_ros/voo_porto_velho.csv).

Uso: python tools/cenarios_pvh.py [--saida resultados_porto_velho/cenarios_pvh.json]
"""
import argparse
import csv
import json
import os

import numpy as np

from _comum import RAIZ, carregar_mapa, carregar_qhat
from csbl_ros.core import KF6, EstimadorCSBL, ParamsEst, ParamsSim, Simulador

R_OK = 60.0
COMPROMETIDO = ("LOCALIZADO", "RASTREANDO", "GNSS")
CENARIOS = {
    "II_rio_madeira": dict(seed=21, x0=520.0, y0=2250.0, yaw0=-0.22, janelas_gnss=[]),
    "III_gnss15s": dict(seed=21, x0=520.0, y0=2250.0, yaw0=-0.22, janelas_gnss=[[0.0, 15.0]]),
}


def med_p95_max(e):
    e = np.asarray(e, float)
    if e.size == 0:
        return None
    return dict(mediana=round(float(np.median(e)), 2), p95=round(float(np.percentile(e, 95)), 2),
                max=round(float(e.max()), 2), n=int(e.size))


def rodar(mapa, qhat, cfg, duracao_s=120.0):
    p = ParamsSim(x0=cfg["x0"], y0=cfg["y0"], yaw0=cfg["yaw0"], janelas_gnss=cfg["janelas_gnss"])
    sim = Simulador(mapa, p, seed=cfg["seed"])
    est = EstimadorCSBL(mapa, qhat, ParamsEst())
    imu_pura = KF6(dt=p.dt)
    regs = []
    for _ in range(int(round(duracao_s / p.dt))):
        o = sim.passo()
        est.on_imu(o["imu"])
        est.on_vio(o["vio"])
        imu_pura.predict(o["imu"])
        if o["gnss"] is not None:
            est.on_gnss(o["gnss"], p.sigma_gnss)
            if not imu_pura.ativo:
                imu_pura.iniciar(*o["gnss"], sigma_p=p.sigma_gnss)
            else:
                imu_pura.update(o["gnss"], np.eye(2) * p.sigma_gnss ** 2, gate=None)
        if "imagem" not in o:
            continue
        r = est.on_imagem(o["imagem"], o["yaw_medido"], o["t"])
        g = o["verdade"]
        pe, _ = est.pose()
        S = est.ver.ultimo_score
        tx, ty = est.grid.xy_de_celula(*np.unravel_index(int(np.argmax(S)), S.shape))
        dist = lambda x, y: float(np.hypot(x - g["x"], y - g["y"]))
        regs.append(dict(t=round(o["t"], 2), estado=r["estado"], raio=round(r["raio"], 1),
                         n_hip=len(r["hipoteses"]), x=g["x"], y=g["y"],
                         e_csbl=dist(*pe), e_map=dist(*r["map_xy"]), e_top1=dist(tx, ty),
                         e_imu=dist(*imu_pura.pos) if imu_pura.ativo else None))
    return regs


def metricas(regs, janelas_gnss):
    t = np.array([r["t"] for r in regs])
    com = np.array([r["estado"] in COMPROMETIDO for r in regs])
    e = {k: np.array([r[k] if r[k] is not None else np.nan for r in regs]) for k in ("e_csbl", "e_map", "e_top1", "e_imu")}
    fim_gnss = max((b for _, b in janelas_gnss), default=0.0)
    pos = t > fim_gnss
    out = dict(
        imagens=len(regs),
        t_primeira_localizacao=next((r["t"] for r in regs if r["estado"] == "LOCALIZADO" and r["e_csbl"] <= R_OK), None),
        top1=dict(falso_compromisso=round(float(np.mean(e["e_top1"] > R_OK)), 4), erro=med_p95_max(e["e_top1"])),
        map=dict(falso_compromisso=round(float(np.mean(e["e_map"] > R_OK)), 4), erro=med_p95_max(e["e_map"])),
        csbl=dict(falso_compromisso=round(float(np.mean(com & (e["e_csbl"] > R_OK))), 4),
                  disponibilidade=round(float(np.mean(com)), 4), erro_comprometido=med_p95_max(e["e_csbl"][com]),
                  erro_final=round(float(e["e_csbl"][-1]), 2)),
    )
    if janelas_gnss:
        mata = (t >= 16) & (t <= 54)
        out["csbl"]["disponibilidade_pos_gnss"] = round(float(np.mean(com[pos])), 4)
        out["csbl"]["erro_pos_gnss"] = med_p95_max(e["e_csbl"][pos & com])
        out["csbl"]["erro_mata_16_54s"] = med_p95_max(e["e_csbl"][mata & com])
        out["so_imu"] = dict(erro_pos_gnss=med_p95_max(e["e_imu"][pos]), erro_mata_16_54s=med_p95_max(e["e_imu"][mata]),
                             erro_final=round(float(e["e_imu"][-1]), 2))
    return out


def cenario_I_gravado():
    arq = os.path.join(RAIZ, "resultados_ros", "voo_porto_velho.csv")
    with open(arq, encoding="utf-8") as f:
        rs = list(csv.DictReader(f))
    est = np.array([r["estado"] for r in rs])
    e = np.array([float(r["erro_est"]) for r in rs])
    em = np.array([float(r["erro_map"]) for r in rs])
    com = np.isin(est, COMPROMETIDO)
    return dict(fonte="resultados_ros/voo_porto_velho.csv (execução ROS 2; trajetória não reproduzível offline)",
                imagens=len(rs),
                t_primeira_localizacao=next((float(r["t"]) for r, ei in zip(rs, e) if r["estado"] == "LOCALIZADO" and ei <= R_OK), None),
                top1=None,
                map=dict(falso_compromisso=round(float(np.mean(em > R_OK)), 4), erro=med_p95_max(em)),
                csbl=dict(falso_compromisso=round(float(np.mean(com & (e > R_OK))), 4),
                          disponibilidade=round(float(np.mean(com)), 4), erro_comprometido=med_p95_max(e[com]),
                          erro_final=round(float(e[-1]), 2)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=os.path.join(RAIZ, "resultados_porto_velho", "cenarios_pvh.json"))
    a = ap.parse_args()
    mapa = carregar_mapa(os.path.join(RAIZ, "mapas", "porto_velho"))
    qhat = carregar_qhat(os.path.join(RAIZ, "config", "qhat_porto_velho.json"))
    res = dict(aviso="Mapa 'porto_velho' é SINTÉTICO (procedural), com topônimos de Porto Velho; não é imagem de satélite.",
               r_ok_m=R_OK, I_malha_urbana=cenario_I_gravado())
    for nome, cfg in CENARIOS.items():
        regs = rodar(mapa, qhat, cfg)
        res[nome] = dict(config=cfg, **metricas(regs, cfg["janelas_gnss"]))
        arq = os.path.join(os.path.dirname(a.saida), f"cenario_{nome}.csv")
        with open(arq, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(regs[0]))
            w.writeheader()
            w.writerows({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()} for r in regs)
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))
