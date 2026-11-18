"""Funções comuns às ferramentas offline (rodam sem ROS)."""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import numpy as np  # noqa: E402

from csbl_ros.core import (EstimadorCSBL, MapaGeo, ParamsEst, ParamsSim, Simulador,  # noqa: E402
                           TabelaQhat)


def voar(mapa, seed, qhat=None, duracao_s=120.0, p_sim=None, p_est=None, guardar_crenca=False):
    """Um voo completo. Retorna uma lista de registros por imagem (verdade só para métricas)."""
    sim = Simulador(mapa, p_sim or ParamsSim(), seed=seed)
    est = EstimadorCSBL(mapa, qhat, p_est or ParamsEst())
    regs = []
    n = int(round(duracao_s / sim.p.dt))
    for _ in range(n):
        o = sim.passo()
        est.on_imu(o["imu"])
        est.on_vio(o["vio"])
        if o["gnss"] is not None:
            est.on_gnss(o["gnss"], sim.p.sigma_gnss)
        if "imagem" not in o:
            continue
        r = est.on_imagem(o["imagem"], o["yaw_medido"], o["t"])
        g = o["verdade"]
        pe, _ = est.pose()
        S = est.ver.ultimo_score
        top = np.unravel_index(int(np.argmax(S)), S.shape)
        tx, ty = est.grid.xy_de_celula(*top)
        reg = dict(t=o["t"], k=r["k_img"] - 1, x=g["x"], y=g["y"], estado=r["estado"],
                   compromisso=r["compromisso"], raio=r["raio"], area=r["area"], q=r["q"],
                   n_hip=len(r["hipoteses"]), map_x=r["map_xy"][0], map_y=r["map_xy"][1],
                   est_x=pe[0], est_y=pe[1], top1_x=tx, top1_y=ty,
                   score_verdade=est.grid.score_da_verdade(g["x"], g["y"]),
                   cobre=bool(r["conjunto"][est.grid.celula_de_xy(g["x"], g["y"])]),
                   score_max=r["score_max"])
        if guardar_crenca:
            reg["crenca"] = est.grid.b.copy()
            reg["conjunto"] = r["conjunto"].copy()
            reg["imagem"] = o["imagem"]
        regs.append(reg)
    return regs


def carregar_mapa(pasta=None):
    pasta = pasta or os.path.join(RAIZ, "mapas", "sintetico")
    return MapaGeo.carregar(pasta)


def carregar_qhat(caminho=None):
    caminho = caminho or os.path.join(RAIZ, "config", "qhat_sintetico.json")
    return TabelaQhat.carregar(caminho) if os.path.exists(caminho) else None
