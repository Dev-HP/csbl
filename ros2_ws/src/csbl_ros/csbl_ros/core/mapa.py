"""Mapa georreferenciado: referência (satélite, data B) e textura vista pela câmera (data A).

Convenções
----------
- Imagens em tons de cinza float32 no intervalo [0, 1], linha 0 = norte (topo).
- Frame do mundo "map": ENU local, origem no canto inferior esquerdo do mapa,
  x = leste (m), y = norte (m).
- pixel (linha, coluna)  <->  mundo:  x = (col + 0,5)·res ,  y = (H − linha − 0,5)·res
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import cv2
import numpy as np

R_TERRA = 6378137.0


@dataclass
class MapaGeo:
    referencia: np.ndarray          # mapa usado pelo estimador (data B)
    textura: np.ndarray             # o que a câmera "vê" (data A, com domain gap)
    res_m: float                    # metros por pixel
    lat0: float = -8.7612           # lat/lon do canto inferior esquerdo (padrão: Porto Velho)
    lon0: float = -63.9004
    nome: str = "sintetico"
    regioes: dict = field(default_factory=dict)   # regiões de interesse (para análise)

    # ---------- geometria ----------
    @property
    def H(self) -> int:
        return self.referencia.shape[0]

    @property
    def W(self) -> int:
        return self.referencia.shape[1]

    @property
    def largura_m(self) -> float:
        return self.W * self.res_m

    @property
    def altura_m(self) -> float:
        return self.H * self.res_m

    def mundo_para_pixel(self, x, y):
        col = x / self.res_m - 0.5
        lin = self.H - y / self.res_m - 0.5
        return lin, col

    def pixel_para_mundo(self, lin, col):
        return (col + 0.5) * self.res_m, (self.H - lin - 0.5) * self.res_m

    def latlon(self, x, y):
        """Aproximação equiretangular local (erro desprezível em poucos km)."""
        lat = self.lat0 + math.degrees(y / R_TERRA)
        lon = self.lon0 + math.degrees(x / (R_TERRA * math.cos(math.radians(self.lat0))))
        return lat, lon

    def xy_de_latlon(self, lat, lon):
        y = math.radians(lat - self.lat0) * R_TERRA
        x = math.radians(lon - self.lon0) * R_TERRA * math.cos(math.radians(self.lat0))
        return x, y

    # ---------- E/S ----------
    # cv2.imread/imwrite falham em silêncio com caminhos não ASCII no Windows (ex.: C:\Users\Hélio);
    # por isso a imagem é codificada em memória e o arquivo é lido/gravado pelo numpy.
    @staticmethod
    def _gravar_png(caminho: str, img: np.ndarray):
        ok, buf = cv2.imencode(".png", (np.clip(img, 0, 1) * 255).astype(np.uint8))
        if not ok:
            raise IOError(f"falha ao codificar {caminho}")
        buf.tofile(caminho)

    @staticmethod
    def _ler_png(caminho: str) -> np.ndarray:
        img = cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise IOError(f"não foi possível ler {caminho}")
        return img.astype(np.float32) / 255.0

    def salvar(self, pasta: str):
        os.makedirs(pasta, exist_ok=True)
        self._gravar_png(os.path.join(pasta, "referencia.png"), self.referencia)
        self._gravar_png(os.path.join(pasta, "textura.png"), self.textura)
        meta = dict(res_m=self.res_m, lat0=self.lat0, lon0=self.lon0, nome=self.nome,
                    H=self.H, W=self.W, regioes=self.regioes)
        with open(os.path.join(pasta, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    @staticmethod
    def carregar(pasta: str) -> "MapaGeo":
        with open(os.path.join(pasta, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        ler = lambda n: MapaGeo._ler_png(os.path.join(pasta, n))
        return MapaGeo(referencia=ler("referencia.png"), textura=ler("textura.png"), res_m=meta["res_m"],
                       lat0=meta.get("lat0", 0.0), lon0=meta.get("lon0", 0.0), nome=meta.get("nome", ""),
                       regioes=meta.get("regioes", {}))


# =====================================================================
# Domain gap: simula outra data/sensor a partir da referência
# =====================================================================
def aplicar_domain_gap(img: np.ndarray, seed: int = 7, forca: float = 1.0) -> np.ndarray:
    """Transforma a referência em 'outra data': gama, contraste, brilho não uniforme,
    desfoque, ruído e manchas (nuvens finas/sombra). Não move nada geometricamente."""
    r = np.random.default_rng(seed)
    h, w = img.shape
    out = img.astype(np.float32).copy()
    out = out ** (1.0 + 0.35 * forca)                                   # gama (outra estação)
    out = 0.5 + (out - 0.5) * (1.0 - 0.25 * forca)                      # contraste menor
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grad = 0.08 * forca * ((xx / w) - (yy / h))                         # iluminação não uniforme
    out = out + grad
    manchas = cv2.GaussianBlur(r.random((h // 16 + 1, w // 16 + 1)).astype(np.float32), (0, 0), 1.5)
    manchas = cv2.resize(manchas, (w, h), interpolation=cv2.INTER_CUBIC)
    out = out + 0.12 * forca * (manchas - manchas.mean())               # nuvens finas / sombras
    out = cv2.GaussianBlur(out, (0, 0), 0.6 * forca + 1e-3)             # outro sensor
    out = out + r.normal(0, 0.02 * forca, out.shape).astype(np.float32)
    return np.clip(out, 0, 1).astype(np.float32)


# =====================================================================
# Mapa sintético para testes (substituir por GeoTIFF real com tools/preparar_mapa_geotiff.py)
# =====================================================================
def _ruido_fractal(r, h, w, oitavas=5, base=8):
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(oitavas):
        n = base * 2 ** o
        g = r.random((n, n)).astype(np.float32)
        acc += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    return (acc - acc.min()) / (acc.max() - acc.min() + 1e-9)


def _bairro(r, n_px, res_m):
    """Quadras com ruas e casas (alta textura)."""
    img = np.full((n_px, n_px), 0.55, np.float32)
    q = int(80 / res_m)            # quadra de ~80 m
    rua = max(2, int(10 / res_m))
    for i in range(0, n_px, q):
        img[i:i + rua, :] = 0.25
        img[:, i:i + rua] = 0.25
    for _ in range(int(n_px * n_px / 40)):
        y, x = r.integers(0, n_px - 4, 2)
        s = r.integers(2, 4)
        img[y:y + s, x:x + s] = r.uniform(0.65, 0.95)
    # algumas praças/edifícios grandes, para dar identidade local
    for _ in range(max(3, n_px // 60)):
        y, x = r.integers(0, n_px - 12, 2)
        img[y:y + r.integers(6, 12), x:x + r.integers(6, 12)] = r.uniform(0.1, 0.9)
    return img


def gerar_mapa_sintetico(seed: int = 3, n_px: int = 1000, res_m: float = 4.0) -> MapaGeo:
    """Mapa de 4 km x 4 km (padrão) com: campo/pasto, rio, estradas, dois bairros
    IDÊNTICOS (ambiguidade proposital), plantação em linhas (periódica), mata fechada
    e lagoa (sem textura)."""
    r = np.random.default_rng(seed)
    h = w = n_px
    base = 0.45 + 0.25 * _ruido_fractal(r, h, w, 6, 6)                 # pasto/campo
    campos = _ruido_fractal(r, h, w, 2, 4)
    base = np.where(campos > 0.6, base * 0.8 + 0.15, base)              # talhões
    img = base.astype(np.float32)

    # estradas de terra (linhas finas e irregulares)
    for _ in range(6):
        p0 = r.uniform(0, n_px, 2); ang = r.uniform(0, np.pi)
        d = np.array([np.cos(ang), np.sin(ang)])
        pts = np.array([p0 - 2000 * d, p0 + 2000 * d]).astype(np.int32)
        cv2.line(img, tuple(pts[0]), tuple(pts[1]), 0.8, max(1, int(6 / res_m)))

    # rio sinuoso
    xs = np.arange(w)
    ys = (0.62 * h + 0.08 * h * np.sin(xs / w * 2 * np.pi * 1.3) + 0.03 * h * np.sin(xs / w * 2 * np.pi * 4.1)).astype(int)
    for x, y in zip(xs, ys):
        img[max(0, y - 5):y + 5, x] = 0.12

    m = lambda metros: int(metros / res_m)
    regioes = {}
    # dois bairros idênticos (ambiguidade): mesmo padrão copiado em dois lugares
    nb = m(600)
    bairro = _bairro(np.random.default_rng(seed + 100), nb, res_m)
    for nome, (lin, col) in {"bairro_A": (m(500), m(400)), "bairro_B": (m(2600), m(2700))}.items():
        img[lin:lin + nb, col:col + nb] = bairro
        x0, y0 = col * res_m, (h - lin - nb) * res_m
        regioes[nome] = [x0, y0, x0 + nb * res_m, y0 + nb * res_m]

    # plantação em linhas (padrão periódico -> ambiguidade ao longo das linhas)
    lin, col, ph, pw = m(200), m(2500), m(900), m(1200)
    yy, xx = np.mgrid[0:ph, 0:pw]
    img[lin:lin + ph, col:col + pw] = 0.5 + 0.18 * np.sin(2 * np.pi * (xx + 0.3 * yy) * res_m / 24.0)
    regioes["plantacao"] = [col * res_m, (h - lin - ph) * res_m, (col + pw) * res_m, (h - lin) * res_m]

    # mata fechada (pouca textura) e lagoa (sem textura)
    lin, col, mh, mw = m(1500), m(150), m(1000), m(900)
    img[lin:lin + mh, col:col + mw] = 0.28 + 0.04 * _ruido_fractal(r, mh, mw, 3, 30)
    regioes["mata"] = [col * res_m, (h - lin - mh) * res_m, (col + mw) * res_m, (h - lin) * res_m]
    cv2.circle(img, (m(3300), m(3500)), m(250), 0.18, -1)
    regioes["lagoa"] = [m(3050) * res_m, (h - m(3750)) * res_m, m(3550) * res_m, (h - m(3250)) * res_m]

    ref = np.clip(cv2.GaussianBlur(img, (0, 0), 0.7), 0, 1).astype(np.float32)
    textura = aplicar_domain_gap(ref, seed=seed + 1)
    return MapaGeo(referencia=ref, textura=textura, res_m=res_m, nome="sintetico", regioes=regioes)
