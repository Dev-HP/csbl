"""Gera o mapa sintético de teste (4 km x 4 km, 4 m/px) em mapas/sintetico/.

Uso: python tools/gerar_mapa.py [--seed 3]
Para usar um mapa real, veja tools/preparar_mapa_geotiff.py.
"""
import argparse
import os

from _comum import RAIZ
from csbl_ros.core import gerar_mapa_sintetico

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--saida", default=os.path.join(RAIZ, "mapas", "sintetico"))
    a = ap.parse_args()
    m = gerar_mapa_sintetico(seed=a.seed)
    m.salvar(a.saida)
    print(f"mapa salvo em {a.saida}: {m.W}x{m.H} px, {m.res_m} m/px, regiões: {list(m.regioes)}")
