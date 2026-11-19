"""Gera um "voo gravado" no formato de tools/replay_voo.py a partir do simulador.

Serve para (1) mostrar exatamente o formato que o drone real precisa gravar e (2) testar o replay
de ponta a ponta: o resultado do replay deve bater com o da avaliação offline do mesmo voo.

Uso: python tools/exportar_voo_simulado.py --mapa mapas_reais/pvh --seed 7 --saida voos/sim_seed7 [--altitude 300]
"""
import argparse
import csv
import json
import math
import os

import cv2
import numpy as np

from _comum import carregar_mapa
from csbl_ros.core import ParamsSim, Simulador

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapa", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--duracao", type=float, default=120.0)
    ap.add_argument("--altitude", type=float, default=300.0)
    ap.add_argument("--fov_deg", type=float, default=60.0)
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    mapa = carregar_mapa(a.mapa)
    p = ParamsSim(altitude=a.altitude, fov_deg=a.fov_deg)
    sim = Simulador(mapa, p, seed=a.seed)
    os.makedirs(os.path.join(a.saida, "img"), exist_ok=True)
    tel, imgs = [], []
    for _ in range(int(round(a.duracao / p.dt))):
        o = sim.passo()
        v = o["verdade"]
        lat, lon = mapa.latlon(v["x"], v["y"])          # faz o papel do GNSS gravado (verdade)
        tel.append(dict(t=round(o["t"], 3), ax=o["imu"][0], ay=o["imu"][1], yaw=o["yaw_medido"],
                        odom_x=o["vio"][0], odom_y=o["vio"][1], alt_agl=a.altitude, lat=lat, lon=lon))
        if "imagem" in o:
            nome = f"img/{len(imgs):04d}.png"
            ok, buf = cv2.imencode(".png", (np.clip(o["imagem"], 0, 1) * 255).astype(np.uint8))
            buf.tofile(os.path.join(a.saida, nome))
            imgs.append(dict(t=round(o["t"], 3), arquivo=nome))
    for nome, linhas in (("telemetria.csv", tel), ("imagens.csv", imgs)):
        with open(os.path.join(a.saida, nome), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0]))
            w.writeheader()
            w.writerows(linhas)
    with open(os.path.join(a.saida, "camera.json"), "w", encoding="utf-8") as f:
        json.dump(dict(fov_lado_menor_deg=a.fov_deg), f, indent=1)
    print(f"{a.saida}: {len(tel)} linhas de telemetria, {len(imgs)} imagens "
          f"(altitude {a.altitude} m, FOV {a.fov_deg}°, footprint {2 * a.altitude * math.tan(math.radians(a.fov_deg) / 2):.0f} m)")
