"""Exportação para a estação web (web/index.html): mapa, voos reprocessados e critérios de campo.

Os critérios aqui e em web/index.html (função criterios) têm de ser os mesmos; o teste
test/test_web.py confere isso.
"""
import base64
import json
import os

import cv2
import numpy as np

VERSAO = 1

# Critérios para avançar de fase no teste de campo (docs/TESTE_DRONE.md, Seção 4)
CRITERIOS = dict(
    falso_compromisso_max=0.0,      # por voo: nenhuma imagem comprometida com erro > r
    erro_mediano_max_m=10.0,        # erro mediano das imagens comprometidas
    disponibilidade_min=0.5,        # fração de imagens com posição comprometida
    exige_localizacao=True,         # o voo precisa ter pelo menos uma localização correta
)


def criterios(resumo, c=CRITERIOS):
    """Lista de (nome, ok, valor, limite) e o veredito do voo."""
    itens = []
    fc = resumo.get("falso_compromisso")
    itens.append(("falso_compromisso", fc is not None and fc <= c["falso_compromisso_max"], fc, c["falso_compromisso_max"]))
    em = resumo.get("erro_mediano_comprometido")
    itens.append(("erro_mediano_comprometido", em is not None and em <= c["erro_mediano_max_m"], em, c["erro_mediano_max_m"]))
    disp = resumo.get("disponibilidade")
    itens.append(("disponibilidade", disp is not None and disp >= c["disponibilidade_min"], disp, c["disponibilidade_min"]))
    tl = resumo.get("t_primeira_localizacao")
    itens.append(("localizou", (tl is not None) or not c["exige_localizacao"], tl, None))
    return dict(itens=[dict(nome=n, ok=bool(o), valor=v, limite=l) for n, o, v, l in itens],
                apto=all(o for _, o, _, _ in itens))


def mapa_para_web(mapa, pasta_mapa=None, lado_px=800, qualidade=82):
    """Mapa (referência) reduzido em JPEG base64 + geometria para desenhar e converter coordenadas."""
    img = (np.clip(mapa.referencia, 0, 1) * 255).astype(np.uint8)
    rgb_path = os.path.join(pasta_mapa, "referencia_rgb.png") if pasta_mapa else None
    if rgb_path and os.path.exists(rgb_path):
        rgb = cv2.imdecode(np.fromfile(rgb_path, np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
        img = cv2.convertScaleAbs(rgb, alpha=255.0 / max(1.0, float(np.percentile(rgb, 99))))
    esc = lado_px / max(img.shape[:2])
    if esc < 1:
        img = cv2.resize(img, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, qualidade])
    fonte = None
    if pasta_mapa and os.path.exists(os.path.join(pasta_mapa, "fonte.json")):
        with open(os.path.join(pasta_mapa, "fonte.json"), encoding="utf-8") as f:
            fonte = json.load(f)
    return dict(nome=mapa.nome, res_m=mapa.res_m, W=mapa.W, H=mapa.H, largura_m=mapa.largura_m,
                altura_m=mapa.altura_m, lat0=mapa.lat0, lon0=mapa.lon0, fonte=fonte,
                sintetico=fonte is None,       # só mapas com fonte.json (ex.: Sentinel-2) contam como reais
                imagem="data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode())


def salvar_json(caminho, dados):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, separators=(",", ":"))
