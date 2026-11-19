"""Reprocessa um VOO REAL GRAVADO com o CSBL (sem ROS) e compara com o GNSS gravado.

É o primeiro teste de campo recomendado: o drone voa normalmente com GNSS; gravam-se a câmera nadir e a
telemetria; depois este script roda o CSBL só com IMU/odometria + imagens e usa o GNSS como verdade.
O CSBL não comanda nada, então o voo não depende dele.

Pasta do voo:
  telemetria.csv   t, ax, ay, yaw, odom_x, odom_y, alt_agl [, lat, lon]
                   t em s; ax, ay = aceleração horizontal em ENU (m/s², leste/norte, sem gravidade);
                   yaw = rumo em rad a partir do LESTE, anti-horário (ENU); odom_x/odom_y = posição relativa
                   da odometria (VIO/fluxo óptico) em m, ENU, origem qualquer; alt_agl = altura sobre o solo (m);
                   lat/lon = GNSS (só para avaliação e, opcionalmente, para os primeiros --gnss_ate s).
  imagens.csv      t, arquivo     (arquivo relativo à pasta do voo; câmera apontada para baixo, nadir)
  camera.json      opcional: {"fov_lado_menor_deg": 49.0, "K": [[fx,0,cx],[0,fy,cy],[0,0,1]], "D": [k1,k2,p1,p2,k3]}

Uso:
  python tools/replay_voo.py --voo voos/voo01 --mapa mapas_reais/pvh --qhat mapas_reais/pvh/qhat.json \\
      [--fov_deg 49] [--gnss_ate 0] [--saida resultados_replay/voo01]
"""
import argparse
import csv
import json
import math
import os

import cv2
import numpy as np

from _comum import RAIZ
from csbl_ros.core import (GNSS, LOCALIZADO, RASTREANDO, EstimadorCSBL, MapaGeo, ParamsEst, TabelaQhat,
                           footprint_m)

COMPROMETIDO = (LOCALIZADO, RASTREANDO, GNSS)


def ler_csv(caminho):
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def preparar_imagem(caminho, n_px, cam):
    """Lê, corrige distorção (se houver calibração), recorta o quadrado central e reduz para n_px."""
    img = cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise IOError(f"não foi possível ler {caminho}")
    if cam.get("K") and cam.get("D"):
        img = cv2.undistort(img, np.array(cam["K"], float), np.array(cam["D"], float))
    h, w = img.shape
    lado = min(h, w)
    y0, x0 = (h - lado) // 2, (w - lado) // 2
    img = cv2.resize(img[y0:y0 + lado, x0:x0 + lado], (n_px, n_px), interpolation=cv2.INTER_AREA)
    return img.astype(np.float32) / 255.0


def replay(voo, mapa, qhat, fov_deg, gnss_ate=0.0, n_px=128, p_est=None, r_ok=60.0):
    tel = ler_csv(os.path.join(voo, "telemetria.csv"))
    imgs = ler_csv(os.path.join(voo, "imagens.csv"))
    cam = {}
    if os.path.exists(os.path.join(voo, "camera.json")):
        with open(os.path.join(voo, "camera.json"), encoding="utf-8") as f:
            cam = json.load(f)
    fov = float(cam.get("fov_lado_menor_deg", fov_deg))
    f = lambda r, k: float(r[k]) if r.get(k) not in (None, "", "nan") else None
    est = EstimadorCSBL(mapa, qhat, p_est or ParamsEst(fov_deg=fov))
    eventos = [(f(r, "t"), 0, r) for r in tel] + [(f(r, "t"), 1, r) for r in imgs]
    eventos.sort(key=lambda e: (e[0], e[1]))           # telemetria antes da imagem no mesmo instante
    ult, regs = None, []
    for t, tipo, r in eventos:
        if tipo == 0:
            ult = r
            est.on_imu([f(r, "ax"), f(r, "ay")])
            est.on_vio([f(r, "odom_x"), f(r, "odom_y")])
            if t < gnss_ate and f(r, "lat") is not None:
                est.on_gnss(mapa.xy_de_latlon(f(r, "lat"), f(r, "lon")), 2.0)
            continue
        if ult is None:
            continue
        est.largura_cam = footprint_m(f(ult, "alt_agl"), fov)   # altura medida a cada imagem
        img = preparar_imagem(os.path.join(voo, r["arquivo"]), n_px, cam)
        res = est.on_imagem(img, f(ult, "yaw"), t)
        pe, cov = est.pose()
        reg = dict(t=t, estado=res["estado"], raio=round(res["raio"], 1), n_hip=len(res["hipoteses"]),
                   est_x=float(pe[0]), est_y=float(pe[1]), map_x=res["map_xy"][0], map_y=res["map_xy"][1],
                   lat_est=res["lat"], lon_est=res["lon"], score_max=round(res["score_max"], 4))
        if f(ult, "lat") is not None:
            gx, gy = mapa.xy_de_latlon(f(ult, "lat"), f(ult, "lon"))
            reg.update(gnss_x=gx, gnss_y=gy, erro=float(math.hypot(pe[0] - gx, pe[1] - gy)),
                       erro_map=float(math.hypot(res["map_xy"][0] - gx, res["map_xy"][1] - gy)))
        regs.append(reg)
    return regs, resumo(regs, r_ok)


def resumo(regs, r_ok):
    com = np.array([r["estado"] in COMPROMETIDO for r in regs])
    out = dict(imagens=len(regs), disponibilidade=float(com.mean()) if regs else None)
    if regs and "erro" in regs[0]:
        e = np.array([r["erro"] for r in regs])
        em = np.array([r["erro_map"] for r in regs])
        out.update(falso_compromisso=float(np.mean(com & (e > r_ok))), falso_compromisso_map=float(np.mean(em > r_ok)),
                   erro_mediano_comprometido=float(np.median(e[com])) if com.any() else None,
                   erro_p95_comprometido=float(np.percentile(e[com], 95)) if com.any() else None,
                   t_primeira_localizacao=next((r["t"] for r in regs if r["estado"] == LOCALIZADO and r["erro"] <= r_ok), None))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--voo", required=True)
    ap.add_argument("--mapa", required=True)
    ap.add_argument("--qhat", default=None)
    ap.add_argument("--fov_deg", type=float, default=60.0, help="FOV do LADO MENOR da imagem (se não houver camera.json)")
    ap.add_argument("--gnss_ate", type=float, default=0.0, help="usa o GNSS gravado até este instante (s); 0 = nunca")
    ap.add_argument("--r_ok", type=float, default=60.0)
    ap.add_argument("--est", nargs="*", default=[], metavar="CHAVE=VALOR",
                    help="parâmetros do estimador, ex.: --est n_reloc=3 raio_max_rastreio=180")
    ap.add_argument("--saida", default=None)
    a = ap.parse_args()
    mapa = MapaGeo.carregar(a.mapa)
    qhat = TabelaQhat.carregar(a.qhat) if a.qhat else None
    extra = {k: (int(v) if v.lstrip("-").isdigit() else float(v)) for k, v in (e.split("=", 1) for e in a.est)}
    cam_json = os.path.join(a.voo, "camera.json")
    fov = a.fov_deg
    if os.path.exists(cam_json):
        with open(cam_json, encoding="utf-8") as fh:
            fov = float(json.load(fh).get("fov_lado_menor_deg", fov))
    p_est = ParamsEst(fov_deg=fov, **extra)
    regs, res = replay(a.voo, mapa, qhat, a.fov_deg, a.gnss_ate, p_est=p_est, r_ok=a.r_ok)
    saida = a.saida or os.path.join(RAIZ, "resultados_replay", os.path.basename(a.voo.rstrip("/\\")))
    os.makedirs(saida, exist_ok=True)
    with open(os.path.join(saida, "replay_por_imagem.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(regs[0]))
        w.writeheader()
        w.writerows(regs)
    with open(os.path.join(saida, "replay_resumo.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
    # pacote único para a estação web (web/index.html -> "Analisar voo")
    from _web import VERSAO, criterios, mapa_para_web, salvar_json
    arred = lambda v: round(v, 2) if isinstance(v, float) else v
    salvar_json(os.path.join(saida, "replay_web.json"), dict(
        tipo="csbl_replay", versao=VERSAO, voo=os.path.basename(a.voo.rstrip("/\\")),
        mapa=mapa_para_web(mapa, a.mapa),
        config=dict(r_ok=a.r_ok, fov_deg=fov, gnss_ate=a.gnss_ate, qhat=a.qhat and os.path.basename(a.qhat),
                    alpha=qhat.alpha if qhat else None, estimador=dict(p_est.__dict__)),
        resumo=res, criterios=criterios(res),
        regs=[{k: arred(v) for k, v in r.items()} for r in regs]))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    print("veredito:", "APTO" if criterios(res)["apto"] else "NÃO APTO", "->", os.path.join(saida, "replay_web.json"))
