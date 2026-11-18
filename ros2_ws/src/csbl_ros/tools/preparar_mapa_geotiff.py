"""Prepara um mapa REAL a partir de dois GeoTIFFs da mesma área em datas diferentes
(ex.: Sentinel-2 de meses diferentes, ou ortofotos públicas). Requer: pip install rasterio

  data_ref  -> referencia.png  (o que o estimador conhece)
  data_cam  -> textura.png     (o que a câmera "vê"); sem ela, usa domain gap sintético

Uso:
  python tools/preparar_mapa_geotiff.py --ref ref.tif [--cam cam.tif] --res 4 --saida mapas/porto_velho
  Depois:  python tools/calibrar.py --mapa mapas/porto_velho --saida config/qhat_porto_velho.json

Atenção à licença das imagens: use fontes abertas (Copernicus/Sentinel-2, ortofotos públicas).
Não use tiles do Google Maps/Bing.
"""
import argparse
import os

import numpy as np

import _comum  # noqa: F401  (ajusta o sys.path)
from csbl_ros.core import MapaGeo, aplicar_domain_gap


def ler_cinza_metros(caminho, res_m, bounds=None):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import calculate_default_transform, reproject
    with rasterio.open(caminho) as src:
        # reprojeta para UTM local (metros) para que 1 px = res_m em x e y
        lon_c = (src.bounds.left + src.bounds.right) / 2 if src.crs.is_geographic else None
        if src.crs.is_geographic:
            zona = int((lon_c + 180) // 6) + 1
            sul = src.bounds.bottom < 0
            dst_crs = f"EPSG:{32700 + zona if sul else 32600 + zona}"
        else:
            dst_crs = src.crs
        tr, w, h = calculate_default_transform(src.crs, dst_crs, src.width, src.height, *src.bounds,
                                               resolution=res_m)
        bandas = min(3, src.count)
        out = np.zeros((bandas, h, w), np.float32)
        for b in range(bandas):
            reproject(rasterio.band(src, b + 1), out[b], src_transform=src.transform, src_crs=src.crs,
                      dst_transform=tr, dst_crs=dst_crs, resampling=Resampling.average)
        cinza = out.mean(axis=0)
        lo, hi = np.percentile(cinza[cinza > 0], [2, 98])
        cinza = np.clip((cinza - lo) / (hi - lo + 1e-9), 0, 1).astype(np.float32)
        # canto inferior esquerdo em lat/lon
        from rasterio.warp import transform as tr_pts
        x0, y0 = tr * (0, h)
        lon0, lat0 = tr_pts(dst_crs, "EPSG:4326", [x0], [y0])
        return cinza, float(lat0[0]), float(lon0[0])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--cam", default=None)
    ap.add_argument("--res", type=float, default=4.0)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--nome", default=None)
    a = ap.parse_args()
    ref, lat0, lon0 = ler_cinza_metros(a.ref, a.res)
    if a.cam:
        cam, _, _ = ler_cinza_metros(a.cam, a.res)
        h, w = min(ref.shape[0], cam.shape[0]), min(ref.shape[1], cam.shape[1])
        ref, cam = ref[:h, :w], cam[:h, :w]   # mesmo grid: confira o alinhamento visualmente!
    else:
        cam = aplicar_domain_gap(ref, seed=1)
    m = MapaGeo(referencia=ref, textura=cam, res_m=a.res, lat0=lat0, lon0=lon0,
                nome=a.nome or os.path.basename(a.saida.rstrip("/")))
    m.salvar(a.saida)
    print(f"{a.saida}: {m.W}x{m.H} px ({m.largura_m / 1000:.1f} x {m.altura_m / 1000:.1f} km), "
          f"canto SW = ({lat0:.5f}, {lon0:.5f})")
