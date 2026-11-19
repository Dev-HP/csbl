"""Testes do estimador e da verossimilhança (rodam sem ROS):  python -m pytest test/ -q"""
import inspect
import os
import sys

import numpy as np
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tools"))
from csbl_ros.core import (AMBIGUO, GNSS, LOCALIZADO, PROCURANDO, RASTREANDO, EstimadorCSBL,  # noqa: E402
                           MapaGeo, VerossimilhancaNCC, footprint_m, renderizar, retificar)
from csbl_ros.core import estimador as mod_estimador  # noqa: E402

ESTADOS = {PROCURANDO, AMBIGUO, LOCALIZADO, RASTREANDO, GNSS}


@pytest.fixture(scope="module")
def mapa():
    return MapaGeo.carregar(os.path.join(RAIZ, "mapas", "sintetico"))


def test_ncc_tem_pico_na_celula_verdadeira(mapa):
    """Imagem da câmera (textura com domain gap) casa com a referência na célula certa."""
    ver = VerossimilhancaNCC(mapa.referencia, mapa.res_m, 20.0)
    w = footprint_m(300, 60)
    x, y = 2310.0, 1270.0                       # fora dos bairros gêmeos e das regiões sem textura
    img = renderizar(mapa.textura, mapa.res_m, x, y, 0.7, w, 128, None, 0, 0)
    lik = ver.likelihood(retificar(img, 0.7, w, mapa.res_m))
    assert lik.shape == ver.G and np.all(lik > 0)
    lin, col = np.unravel_index(int(np.argmax(lik)), lik.shape)
    xc, yc = (col + 0.5) * 20.0, mapa.altura_m - (lin + 0.5) * 20.0
    assert np.hypot(xc - x, yc - y) <= 40.0


def test_estimador_nao_recebe_verdade():
    """A interface do estimador não tem nenhuma entrada de posição verdadeira."""
    fonte = inspect.getsource(mod_estimador)
    assert "verdade" not in fonte.replace("A posição verdadeira NUNCA entra aqui", "")
    assert not any("verdade" in p or "ground" in p
                   for nome in ("on_imu", "on_vio", "on_gnss", "on_imagem")
                   for p in inspect.signature(getattr(EstimadorCSBL, nome)).parameters)


def test_voo_curto_crenca_valida(mapa):
    from _comum import voar
    regs = voar(mapa, seed=3, qhat=None, duracao_s=15.0, guardar_crenca=True)
    assert len(regs) == 15
    for r in regs:
        assert r["estado"] in ESTADOS
        assert abs(r["crenca"].sum() - 1.0) < 1e-6 and np.all(r["crenca"] >= 0)
        assert r["raio"] > 0 and r["area"] > 0


def test_replay_de_voo_gravado(tmp_path):
    """Exporta 20 s de voo simulado no formato de campo e reprocessa com tools/replay_voo.py."""
    import subprocess
    pasta = tmp_path / "voo"
    subprocess.run([sys.executable, os.path.join(RAIZ, "tools", "exportar_voo_simulado.py"), "--mapa",
                    os.path.join(RAIZ, "mapas", "sintetico"), "--seed", "3", "--duracao", "20", "--saida", str(pasta)],
                   check=True, capture_output=True)
    from replay_voo import replay
    regs, res = replay(str(pasta), MapaGeo.carregar(os.path.join(RAIZ, "mapas", "sintetico")), None, 60.0)
    assert res["imagens"] == 20 and len(regs) == 20
    assert all(r["estado"] in ESTADOS and "erro" in r for r in regs)


@pytest.mark.lento
def test_regressao_seed7_bate_com_resultado_publicado(mapa):
    """Seed 7 (120 s) reproduz o resultado publicado: 1º compromisso correto em 69 s, 0 falso compromisso."""
    from _comum import carregar_qhat, voar
    regs = voar(mapa, seed=7, qhat=carregar_qhat(), duracao_s=120.0)
    com = np.array([r["estado"] in (LOCALIZADO, RASTREANDO) for r in regs])
    e = np.array([np.hypot(r["est_x"] - r["x"], r["est_y"] - r["y"]) for r in regs])
    t_loc = next(r["t"] for r, ei in zip(regs, e) if r["estado"] == LOCALIZADO and ei <= 60)
    assert abs(t_loc - 69.0) < 1e-6
    assert not np.any(com & (e > 60))
    assert abs(com.mean() - 52 / 120) < 1e-9
