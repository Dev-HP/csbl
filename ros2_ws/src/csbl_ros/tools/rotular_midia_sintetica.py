"""Rotula as figuras e vídeos antigos feitos sobre mapas SINTÉTICOS.

Essas mídias vieram prontas no projeto (o script que as desenhou não está no repositório) e algumas
diziam "Mosaico Satélite Porto Velho", embora o mapa seja procedural (mapas/porto_velho, 4 m/px)
e não uma imagem de satélite. Este script:
  * acrescenta uma faixa no topo: "MAPA SINTÉTICO ... não é imagem de satélite";
  * no painel/vídeo de registro, troca o subtítulo "Mosaico Satélite Porto Velho" por
    "Mosaico SINTÉTICO (PVH)".
O conteúdo (trajetórias, números) não é alterado. É idempotente: mídias já rotuladas são puladas.

Uso: python tools/rotular_midia_sintetica.py
Requer: Pillow e imageio-ffmpeg (pip install pillow imageio-ffmpeg)
"""
import os
import shutil
import subprocess
import tempfile

import cv2
import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from _comum import RAIZ

FONTE = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
FAIXA_RGB = (176, 32, 32)          # vermelho escuro: marca a faixa e torna o script idempotente
TXT_PVH = "MAPA SINTÉTICO — feições inspiradas em Porto Velho; não é imagem de satélite (ver TESTE_DRONE.md)"
TXT_SINT = "MAPA SINTÉTICO de teste — não é imagem de satélite (a validação em imagem real está em resultados_mapa_real/)"

PNGS = [("resultados_porto_velho/painel_autolocalizacao_pvh.png", TXT_PVH, True),
        ("resultados_porto_velho/voo_porto_velho.png", TXT_PVH, False),
        ("resultados_porto_velho/voo_rio_madeira_pvh.png", TXT_PVH, False),
        ("resultados_porto_velho/voo_gnss15s_pvh.png", TXT_PVH, False)]
VIDEOS = [("resultados_ros/registro_autolocalizacao_pvh.mp4", TXT_PVH, True),
          ("resultados_ros/demo_porto_velho.mp4", TXT_PVH, False),
          ("resultados_ros/demo_rio_madeira_pvh.mp4", TXT_PVH, False),
          ("resultados_ros/demo_gnss15s_pvh.mp4", TXT_PVH, False),
          ("resultados_ros/demo_seed43.mp4", TXT_SINT, False)]


def _fonte_que_cabe(texto, largura, maximo):
    for tam in range(maximo, 6, -1):
        f = ImageFont.truetype(FONTE, tam)
        if f.getlength(texto) <= largura:
            return f
    return ImageFont.truetype(FONTE, 7)


def com_faixa(rgb: np.ndarray, texto: str) -> np.ndarray:
    """Imagem RGB com uma faixa vermelha acima (a altura total fica par, para o H.264)."""
    h, w = rgb.shape[:2]
    alt = max(18, int(round(0.035 * h)))
    alt += (h + alt) % 2
    img = Image.new("RGB", (w, h + alt), FAIXA_RGB)
    img.paste(Image.fromarray(rgb), (0, alt))
    d = ImageDraw.Draw(img)
    f = _fonte_que_cabe(texto, w - 16, int(alt * 0.62))
    d.text((w / 2, alt / 2), texto, font=f, fill="white", anchor="mm")
    return np.asarray(img)


def corrigir_subtitulo(rgb: np.ndarray) -> np.ndarray:
    """Painel de registro (2048x1152 ou 1280x720): troca 'Mosaico Satélite Porto Velho'."""
    s = rgb.shape[1] / 2048.0
    y0, y1 = int(76 * s), int(104 * s)
    x0, x1 = int(80 * s), int(453 * s)                 # só o trecho "Mosaico Satélite Porto Velho + "
    img = Image.fromarray(rgb.copy())
    d = ImageDraw.Draw(img)
    fundo = tuple(int(v) for v in rgb[(y0 + y1) // 2, int(40 * s)])
    d.rectangle([x0, y0, x1, y1], fill=fundo)
    f = _fonte_que_cabe("Mosaico SINTÉTICO (PVH) +", x1 - x0 - 4, int(22 * s))
    d.text((x0 + 2, (y0 + y1) / 2), "Mosaico SINTÉTICO (PVH) +", font=f, fill=(255, 196, 0), anchor="lm")
    return np.asarray(img)


def ja_rotulada(rgb: np.ndarray) -> bool:
    return bool(np.all(np.abs(rgb[2, :8].astype(int) - FAIXA_RGB) <= 3))


def ler_png(caminho):
    return cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_COLOR)[:, :, ::-1]


def gravar_png(caminho, rgb):
    ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgb[:, :, ::-1]))
    buf.tofile(caminho)


def rotular_png(rel, texto, subtitulo):
    caminho = os.path.join(RAIZ, rel)
    rgb = ler_png(caminho)
    if ja_rotulada(rgb):
        print("já rotulada:", rel)
        return
    if subtitulo:
        rgb = corrigir_subtitulo(rgb)
    gravar_png(caminho, com_faixa(rgb, texto))
    print("rotulada:", rel)


def rotular_video(rel, texto, subtitulo):
    import imageio_ffmpeg
    caminho = os.path.join(RAIZ, rel)
    cap = cv2.VideoCapture(caminho)
    fps = cap.get(cv2.CAP_PROP_FPS) or 8.0
    quadros = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        quadros.append(f[:, :, ::-1])
    cap.release()
    if not quadros:
        raise SystemExit(f"não consegui ler {rel}")
    if ja_rotulada(quadros[0]):
        print("já rotulado:", rel)
        return
    with tempfile.TemporaryDirectory() as tmp:
        for i, q in enumerate(quadros):
            if subtitulo:
                q = corrigir_subtitulo(q)
            gravar_png(os.path.join(tmp, f"q_{i:04d}.png"), com_faixa(q, texto))
        saida = os.path.join(tmp, "saida.mp4")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-framerate", f"{fps:g}",
                        "-i", os.path.join(tmp, "q_%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "20", saida], check=True)
        shutil.copyfile(saida, caminho)
    print(f"rotulado: {rel} ({len(quadros)} quadros a {fps:g} fps)")


if __name__ == "__main__":
    for rel, txt, sub in PNGS:
        rotular_png(rel, txt, sub)
    for rel, txt, sub in VIDEOS:
        rotular_video(rel, txt, sub)
