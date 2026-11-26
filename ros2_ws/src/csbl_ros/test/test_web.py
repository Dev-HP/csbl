"""Testes da Estação web (web/): mesmo núcleo, mesmas métricas e mesmos critérios do Python.

  * web/py/csbl_ros/core é cópia exata de csbl_ros/core (o navegador roda o MESMO código);
  * web/js/metricas.js (via Node) dá o mesmo resumo e o mesmo veredito que tools/replay_voo.py e tools/_web.py;
  * a sessão do navegador (web/py/sessao.py) reproduz o laço offline de tools/_comum.voar.
"""
import filecmp
import glob
import json
import os
import shutil
import subprocess
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.abspath(os.path.join(RAIZ, "..", "..", "..", "web"))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tools"))


def test_nucleo_do_navegador_e_copia_exata():
    orig = sorted(glob.glob(os.path.join(RAIZ, "csbl_ros", "core", "*.py")))
    assert orig
    for f in orig:
        copia = os.path.join(WEB, "py", "csbl_ros", "core", os.path.basename(f))
        assert os.path.exists(copia), f"falta {copia}: rode tools/exportar_web.py"
        assert filecmp.cmp(f, copia, shallow=False), f"{os.path.basename(f)} difere: rode tools/exportar_web.py"


def _regs_exemplo():
    import random
    r = random.Random(4)
    estados = ["PROCURANDO", "AMBIGUO", "LOCALIZADO", "RASTREANDO", "GNSS"]
    return [dict(t=float(i + 1), estado=r.choice(estados), erro=r.choice([r.uniform(0, 30), r.uniform(60, 3000)]),
                 erro_map=r.uniform(0, 200)) for i in range(97)]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js não instalado")
def test_metricas_js_iguais_ao_python(tmp_path):
    from _web import criterios
    from replay_voo import resumo
    regs = _regs_exemplo()
    arq = tmp_path / "regs.json"
    arq.write_text(json.dumps(regs))
    js = ("const M=require(process.argv[1]);const r=JSON.parse(require('fs').readFileSync(process.argv[2]));"
          "const s=M.resumoVoo(r,60);console.log(JSON.stringify({s,c:M.criterios(s)}));")
    out = json.loads(subprocess.run(["node", "-e", js, os.path.join(WEB, "js", "metricas.js"), str(arq)],
                                    capture_output=True, text=True, check=True).stdout)
    py = resumo(regs, 60.0)
    for k, v in py.items():
        assert out["s"][k] == pytest.approx(v, abs=1e-9), k
    assert out["c"]["apto"] == criterios(py)["apto"]
    assert [i["ok"] for i in out["c"]["itens"]] == [i["ok"] for i in criterios(py)["itens"]]


def test_sessao_do_navegador_igual_ao_laco_offline():
    """voo_validacao (navegador) e voar (ferramentas) dão o mesmo voo no mapa sintético."""
    sys.path.insert(0, os.path.join(WEB, "py"))
    import sessao
    from _comum import carregar_mapa, voar
    import numpy as np
    pasta = os.path.join(RAIZ, "mapas", "sintetico")
    qj = json.dumps(dict(qhat=json.load(open(os.path.join(RAIZ, "config", "qhat_sintetico.json")))["qhat"], alpha=0.1))
    r_web = json.loads(sessao.voo_validacao(pasta, "textura.png", qj, 7, 30.0))
    regs = voar(carregar_mapa(pasta), 7, __import__("_comum").carregar_qhat(), 30.0)
    com = np.array([r["estado"] in ("LOCALIZADO", "RASTREANDO") for r in regs])
    assert r_web["imagens"] == len(regs)
    assert r_web["disponibilidade"] == pytest.approx(float(com.mean()))
