"""Testes do núcleo (rodam sem ROS):  python -m pytest test/ -q"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from csbl_ros.core import (GridBelief, KF6, MapaGeo, footprint_m, gerar_mapa_sintetico, quantis,  # noqa: E402
                           renderizar, retificar)


@pytest.fixture(scope="module")
def mapa():
    return gerar_mapa_sintetico(seed=3, n_px=500, res_m=8.0)


def test_conversoes_mapa(mapa):
    for x, y in [(100.0, 200.0), (3000.0, 50.0)]:
        lin, col = mapa.mundo_para_pixel(x, y)
        assert np.allclose(mapa.pixel_para_mundo(lin, col), (x, y))
        lat, lon = mapa.latlon(x, y)
        assert np.allclose(mapa.xy_de_latlon(lat, lon), (x, y), atol=1e-6)


@pytest.mark.parametrize("yaw", [0.0, 0.9, -2.2, 3.1])
def test_camera_retificada_bate_com_o_mapa(mapa, yaw):
    w = footprint_m(300, 60)
    x, y = 2000.0, 1800.0
    img = renderizar(mapa.referencia, mapa.res_m, x, y, yaw, w, 128, None, 0, 0)
    p = retificar(img, yaw, w, mapa.res_m)
    lin, col = (int(round(v)) for v in mapa.mundo_para_pixel(x, y))
    h = p.shape[0] // 2
    crop = mapa.referencia[lin - h:lin + h + 1, col - h:col + h + 1]
    assert np.corrcoef(p.ravel(), crop.ravel())[0, 1] > 0.95


def test_crenca_soma_um_e_hpd():
    g = GridBelief((50, 60), 20.0, 1000.0)
    g.gaussiana(300, 400, 40)
    g.predict(35.0, -10.0, 8.0)
    assert abs(g.b.sum() - 1) < 1e-9
    assert g.hpd_set(1.0).all()
    C = g.hpd_set(0.9)
    assert 0.9 - 1e-9 <= g.b[C].sum() < 0.9 + g.b.max() + 1e-9
    x, y = g.map_xy()
    assert abs(x - 335) <= 30 and abs(y - 390) <= 30


def test_kf_reduz_erro():
    r = np.random.default_rng(0)
    kf = KF6()
    kf.iniciar(0, 0, 5, 2, sigma_p=10)
    p, v = np.zeros(2), np.array([5.0, 2.0])
    for k in range(300):
        a = np.array([0.5 * np.sin(0.02 * k), 0.3])
        p = p + v * 0.1 + 0.5 * a * 0.01; v = v + a * 0.1
        kf.predict(a + [0.03, -0.02] + r.normal(0, 0.05, 2))
        if k % 10 == 0:
            kf.update(p + r.normal(0, 3, 2), np.eye(2) * 9)
    assert np.linalg.norm(kf.pos - p) < 5


def test_quantil_conformal():
    S = np.random.default_rng(1).random((99, 4))
    q = quantis(S, 0.1)
    assert q.shape == (4,)
    assert np.all((S <= q).mean(0) >= 0.9)


def test_salvar_carregar(tmp_path, mapa):
    mapa.salvar(tmp_path)
    m2 = MapaGeo.carregar(tmp_path)
    assert m2.referencia.shape == mapa.referencia.shape and m2.res_m == mapa.res_m
