"""Prepara web/ para a Estação CSBL: núcleo Python, mapas reais, tabelas q̂ calibradas e métricas medidas.

  web/py/csbl_ros/core/*.py      cópia do núcleo (o navegador roda ESTE código via Pyodide)
  web/py/manifesto.json          arquivos que o worker instala no sistema de arquivos do Pyodide
  web/dados/mapas/pvh_s2/        referência 2024 + câmera de 2025 (seca) e 2023 (chuva), Sentinel-2
  web/dados/qhat/*.json          tabelas q̂ calibradas em 100 voos (tools/calibrar.py)
  web/dados/configuracoes.json   configurações, métricas de 50 voos (tools/avaliar.py) com IC 95 % por voo,
                                 e voos de referência do Python nativo para conferir o navegador

Requer os mapas de tools/baixar_sentinel2.py e os resultados em resultados_mapa_real/.
Uso: python tools/exportar_web.py
"""
import glob
import json
import os
import shutil
import sys

from _comum import RAIZ

WEB = os.path.abspath(os.path.join(RAIZ, "..", "..", "..", "web"))
MR = os.path.join(RAIZ, "mapas_reais")
RES = os.path.join(RAIZ, "resultados_mapa_real")
SALV = dict(n_reloc=3, raio_max_rastreio=180.0)

CAMERAS = {
    "seca2025": dict(pasta="pvh_s2_seca2024_seca2025", rotulo="27/08/2025 (seca, um ano depois)"),
    "chuva2023": dict(pasta="pvh_s2_seca2024_chuva2023", rotulo="16/11/2023 (chuvas, com nuvens e sombras)"),
}
# (id, câmera, altitude, alfa, salvaguardas, pasta do q̂ e das métricas, recomendada)
CONFIGS = [
    ("seca2025_300m_a010_salv", "seca2025", 300, 0.10, True, os.path.join(RES, "A_seca_300m_salvaguardas"), True),
    ("seca2025_300m_a002_salv", "seca2025", 300, 0.02, True, os.path.join(RES, "D_seca_300m_alfa002_salvaguardas"), False),
    ("seca2025_300m_a010", "seca2025", 300, 0.10, False, None, False),
    ("chuva2023_300m_a010_salv", "chuva2023", 300, 0.10, True, os.path.join(RES, "B_chuva_300m_salvaguardas"), False),
    ("chuva2023_300m_a002_salv", "chuva2023", 300, 0.02, True, os.path.join(RES, "E_chuva_300m_alfa002_salvaguardas"), False),
    ("chuva2023_300m_a010", "chuva2023", 300, 0.10, False, None, False),
    ("seca2025_120m_a010_salv", "seca2025", 120, 0.10, True, os.path.join(RES, "C_seca_120m_salvaguardas"), False),
]
CENARIOS = [
    dict(id="urbano", nome="Partida fria sobre a malha urbana (centro)", x0=4500.0, y0=4500.0, yaw0=0.6, janelas_gnss=[]),
    dict(id="rio", nome="Partida fria sobre o Rio Madeira, rumo leste", x0=550.0, y0=3600.0, yaw0=0.0, janelas_gnss=[]),
    dict(id="gnss15", nome="GNSS nos primeiros 15 s e depois perda total", x0=2600.0, y0=2600.0, yaw0=0.8,
         janelas_gnss=[[0.0, 15.0]]),
    dict(id="livre", nome="Patrulha livre: posição e rumo sorteados pela semente", x0=None, y0=None, yaw0=None, janelas_gnss=[]),
]


def ler(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def copiar(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


def main():
    import cv2
    import numpy as np
    sys.path.insert(0, os.path.join(WEB, "py"))
    # 1) núcleo Python
    nucleo = sorted(glob.glob(os.path.join(RAIZ, "csbl_ros", "core", "*.py")))
    destino_py = os.path.join(WEB, "py", "csbl_ros")
    shutil.rmtree(destino_py, ignore_errors=True)
    for f in nucleo:
        copiar(f, os.path.join(destino_py, "core", os.path.basename(f)))
    open(os.path.join(destino_py, "__init__.py"), "w").close()
    # 2) mapas
    dmapa = os.path.join(WEB, "dados", "mapas", "pvh_s2")
    os.makedirs(dmapa, exist_ok=True)
    base = os.path.join(MR, CAMERAS["seca2025"]["pasta"])
    for n in ("referencia.png", "meta.json", "textura.png"):     # textura.png = padrão exigido por MapaGeo.carregar
        copiar(os.path.join(base, n), os.path.join(dmapa, n))
    rgb = cv2.imdecode(np.fromfile(os.path.join(base, "referencia_rgb.png"), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
    ok, buf = cv2.imencode(".jpg", cv2.convertScaleAbs(rgb, alpha=255.0 / np.percentile(rgb, 99)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    buf.tofile(os.path.join(dmapa, "referencia_rgb.jpg"))
    fontes = {}
    for cid, c in CAMERAS.items():
        p = os.path.join(MR, c["pasta"])
        copiar(os.path.join(p, "textura.png"), os.path.join(dmapa, f"textura_{cid}.png"))
        rgb = cv2.imdecode(np.fromfile(os.path.join(p, "camera_rgb.png"), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
        ok, buf = cv2.imencode(".jpg", cv2.convertScaleAbs(rgb, alpha=255.0 / np.percentile(rgb, 99)), [cv2.IMWRITE_JPEG_QUALITY, 85])
        buf.tofile(os.path.join(dmapa, f"camera_{cid}.jpg"))
        fontes[cid] = ler(os.path.join(p, "fonte.json"))
    meta = ler(os.path.join(dmapa, "meta.json"))
    # 3) configurações, q̂ e métricas
    import sessao
    configs = []
    for cid, cam, alt, alfa, salv, pasta, rec in CONFIGS:
        q = os.path.join(pasta, "qhat.json") if pasta else os.path.join(MR, CAMERAS[cam]["pasta"], "qhat.json")
        aval = os.path.join(pasta or os.path.join(RES, CAMERAS[cam]["pasta"]), "avaliacao.json")
        ic = os.path.join(pasta or os.path.join(RES, CAMERAS[cam]["pasta"]), "intervalos_confianca.json")
        if not (os.path.exists(q) and os.path.exists(aval) and os.path.exists(ic)):
            print("pulando (ainda sem resultados):", cid)
            continue
        copiar(q, os.path.join(WEB, "dados", "qhat", f"{cid}.json"))
        configs.append(dict(id=cid, camera=cam, camera_rotulo=CAMERAS[cam]["rotulo"], textura=f"textura_{cam}.png",
                            altitude=alt, alpha=alfa, salvaguardas=salv, est_extra=SALV if salv else {},
                            qhat=f"dados/qhat/{cid}.json", recomendada=rec, avaliacao=ler(aval), ic95=ler(ic)))
    # 4) voos de referência do Python nativo (mesma função do navegador) para a conferência
    rec = next(c for c in configs if c["recomendada"])
    qj = open(os.path.join(WEB, rec["qhat"]), encoding="utf-8").read()
    referencia = []
    for seed in (3, 7, 10):
        r = json.loads(sessao.voo_validacao(dmapa, rec["textura"], qj, seed, 120.0, rec["est_extra"], rec["altitude"]))
        referencia.append(dict(seed=seed, duracao=120.0, config=rec["id"], resumo=r))
        print("referência nativa seed", seed, r)
    saida = dict(versao=1, mapa=dict(pasta="dados/mapas/pvh_s2", meta=meta, fontes=fontes,
                                     atribuicao="Contém dados modificados do Copernicus Sentinel (2023–2025)"),
                 cenarios=CENARIOS, configuracoes=configs, referencia_nativa=referencia,
                 criterios=__import__("_web").CRITERIOS)
    with open(os.path.join(WEB, "dados", "configuracoes.json"), "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)
    # 5) manifesto para o worker
    arquivos = []
    for f in sorted(glob.glob(os.path.join(WEB, "py", "**", "*.py"), recursive=True)):
        rel = os.path.relpath(f, WEB).replace(os.sep, "/")
        arquivos.append(dict(url=rel, destino="/home/pyodide/" + rel[len("py/"):]))
    for n in ["referencia.png", "meta.json", "textura.png"] + [f"textura_{c}.png" for c in CAMERAS]:
        arquivos.append(dict(url=f"dados/mapas/pvh_s2/{n}", destino=f"/home/pyodide/dados/mapas/pvh_s2/{n}"))
    with open(os.path.join(WEB, "py", "manifesto.json"), "w", encoding="utf-8") as f:
        json.dump(dict(nucleo=[os.path.basename(x) for x in nucleo], arquivos=arquivos), f, indent=1)
    print(f"web/ pronto: {len(configs)} configurações, {len(arquivos)} arquivos no manifesto")


if __name__ == "__main__":
    main()
