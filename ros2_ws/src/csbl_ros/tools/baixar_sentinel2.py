"""Monta um mapa REAL para o CSBL a partir de imagens Sentinel-2 de duas datas (licença aberta Copernicus).

  data de referência -> referencia.png  (o "mapa de satélite" que o estimador conhece)
  data da câmera     -> textura.png     (o que a câmera "vê" no dia do voo: outra data, outra estação)

Lê só o recorte necessário do produto L2A "visual" (cor real, 10 m/px) em COG público na AWS
(catálogo STAC Earth Search, sem conta). As duas datas vêm do mesmo tile MGRS, então ficam na
mesma grade UTM, alinhadas pixel a pixel, sem reprojeção.

Requer: pip install rasterio
Uso:
  python tools/baixar_sentinel2.py --centro -8.762 -63.885 --lado_km 8 --tile 20LLR \\
      --ref 2024-07-31 --cam 2025-08-27 --saida mapas/pvh_s2_2024_2025
"""
import argparse
import json
import math
import os
import urllib.request

import cv2
import numpy as np

import _comum  # noqa: F401  (ajusta o sys.path)
from csbl_ros.core import MapaGeo

STAC = "https://earth-search.aws.element84.com/v1/search"


def achar_item(data, tile, lat, lon):
    corpo = {"collections": ["sentinel-2-l2a"], "datetime": f"{data}T00:00:00Z/{data}T23:59:59Z",
             "intersects": {"type": "Point", "coordinates": [lon, lat]}, "limit": 20}
    req = urllib.request.Request(STAC, data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
    itens = json.load(urllib.request.urlopen(req, timeout=60))["features"]
    itens = [f for f in itens if tile in f["properties"].get("grid:code", "")] or itens
    if not itens:
        raise SystemExit(f"nenhuma cena Sentinel-2 em {data} cobrindo ({lat}, {lon})")
    itens.sort(key=lambda f: f["properties"].get("eo:cloud_cover", 100))
    return itens[0]


def ler_recorte(item, lat, lon, lado_m):
    """Recorte quadrado (lado_m) centrado em (lat, lon), em tons de cinza [0, 1], na grade UTM do tile."""
    import rasterio
    from rasterio.warp import transform as tr_pts
    from rasterio.windows import from_bounds
    href = item["assets"]["visual"]["href"]
    if os.name == "nt":
        # O curl embutido no rasterio para Windows aborta o processo (0xC0000409) em HTTPS;
        # o bucket público sentinel-cogs também responde em HTTP. No Linux, usa HTTPS normalmente.
        href = href.replace("https://", "http://")
    with rasterio.Env(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(href) as src:
            (x,), (y,) = tr_pts("EPSG:4326", src.crs, [lon], [lat])
            res = src.res[0]
            # alinha o canto à grade de pixels do tile
            x0 = src.transform.c + math.floor((x - lado_m / 2 - src.transform.c) / res) * res
            y1 = src.transform.f - math.floor((src.transform.f - (y + lado_m / 2)) / res) * res
            n = int(round(lado_m / res))
            win = from_bounds(x0, y1 - n * res, x0 + n * res, y1, src.transform).round_offsets().round_lengths()
            rgb = src.read([1, 2, 3], window=win, boundless=True, fill_value=0).astype(np.float32)
            if rgb.shape[1:] != (n, n) or win.col_off < 0 or win.row_off < 0 or \
                    win.col_off + n > src.width or win.row_off + n > src.height:
                raise SystemExit(f"o recorte de {lado_m / 1000:.1f} km sai do tile {item['id']}: "
                                 "mude o centro, o tamanho ou o --tile")
            (lon0,), (lat0,) = tr_pts(src.crs, "EPSG:4326", [x0], [y1 - n * res])
            return rgb, res, lat0, lon0, str(src.crs), href


def cinza(rgb):
    g = rgb.mean(axis=0)
    valido = g > 0
    if valido.mean() < 0.99:
        raise SystemExit("o recorte tem área sem dados (borda do tile); mude o centro ou o tile")
    lo, hi = np.percentile(g[valido], [2, 98])
    return np.clip((g - lo) / (hi - lo + 1e-9), 0, 1).astype(np.float32)


def salvar_rgb(caminho, rgb):
    img = np.clip(rgb.transpose(1, 2, 0)[:, :, ::-1], 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".png", img)
    buf.tofile(caminho)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--centro", nargs=2, type=float, required=True, metavar=("LAT", "LON"))
    ap.add_argument("--lado_km", type=float, default=8.0)
    ap.add_argument("--tile", default="20LLR")
    ap.add_argument("--ref", required=True, help="data AAAA-MM-DD da imagem de referência (mapa)")
    ap.add_argument("--cam", required=True, help="data AAAA-MM-DD da imagem vista pela câmera")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    lat, lon = a.centro
    lado = a.lado_km * 1000.0
    it_ref, it_cam = achar_item(a.ref, a.tile, lat, lon), achar_item(a.cam, a.tile, lat, lon)
    rgb_ref, res, lat0, lon0, crs, href_ref = ler_recorte(it_ref, lat, lon, lado)
    rgb_cam, res_c, _, _, crs_c, href_cam = ler_recorte(it_cam, lat, lon, lado)
    if crs != crs_c or res != res_c or rgb_ref.shape != rgb_cam.shape:
        raise SystemExit("as duas datas não estão na mesma grade; use o mesmo --tile")
    m = MapaGeo(referencia=cinza(rgb_ref), textura=cinza(rgb_cam), res_m=float(res), lat0=lat0, lon0=lon0,
                nome=os.path.basename(a.saida.rstrip("/\\")))
    m.salvar(a.saida)
    salvar_rgb(os.path.join(a.saida, "referencia_rgb.png"), rgb_ref)
    salvar_rgb(os.path.join(a.saida, "camera_rgb.png"), rgb_cam)
    fonte = dict(fonte="Copernicus Sentinel-2 L2A (produto 'visual', cor real), via AWS Open Data / Earth Search",
                 licenca="Copernicus Sentinel data, uso livre com atribuição: 'Contains modified Copernicus Sentinel data'",
                 referencia=dict(data=a.ref, item=it_ref["id"], nuvens=it_ref["properties"].get("eo:cloud_cover"), href=href_ref),
                 camera=dict(data=a.cam, item=it_cam["id"], nuvens=it_cam["properties"].get("eo:cloud_cover"), href=href_cam),
                 crs=crs, centro=[lat, lon], lado_km=a.lado_km)
    with open(os.path.join(a.saida, "fonte.json"), "w", encoding="utf-8") as f:
        json.dump(fonte, f, indent=1, ensure_ascii=False)
    print(f"{a.saida}: {m.W}x{m.H} px a {res} m/px ({m.largura_m / 1000:.1f} km), canto SW = ({lat0:.5f}, {lon0:.5f})")
    print(f"ref {it_ref['id']}  |  cam {it_cam['id']}")
