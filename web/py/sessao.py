"""Sessão da Estação CSBL no navegador (Pyodide): drone simulado + estimador CSBL REAL do projeto.

Usa sem alterações csbl_ros.core (Simulador, EstimadorCSBL, KF6, conjunto conformal) sobre um mapa
real (Sentinel-2). Esta camada só acrescenta os controles da interface (waypoint, teleporte, GNSS
manual, reinício da crença), o avaliador (que compara com a verdade e NUNCA alimenta o estimador)
e o registro de caixa-preta.
"""
import json
import math

import cv2
import numpy as np

from csbl_ros.core import (AMBIGUO, GNSS, LOCALIZADO, PROCURANDO, RASTREANDO, EstimadorCSBL, MapaGeo,
                           ParamsEst, ParamsSim, Simulador, TabelaQhat, footprint_m, retificar)

COMPROMETIDO = (LOCALIZADO, RASTREANDO, GNSS)
R_OK = 60.0


def ler_cinza(caminho):
    img = cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_GRAYSCALE)
    return img.astype(np.float32) / 255.0


def resumo_voo(frames, r_ok=R_OK):
    """Mesmas definições de tools/replay_voo.resumo (conferido em test/test_web.py)."""
    n = len(frames)
    com = np.array([f["estado"] in COMPROMETIDO for f in frames], bool)
    out = dict(imagens=n, disponibilidade=float(com.mean()) if n else None)
    if n:
        e = np.array([f["erro"] for f in frames])
        em = np.array([f["erro_map"] for f in frames])
        out.update(falso_compromisso=float(np.mean(com & (e > r_ok))), falso_compromisso_map=float(np.mean(em > r_ok)),
                   erro_mediano_comprometido=float(np.median(e[com])) if com.any() else None,
                   erro_p95_comprometido=float(np.percentile(e[com], 95)) if com.any() else None,
                   t_primeira_localizacao=next((f["t"] for f in frames if f["estado"] == LOCALIZADO and f["erro"] <= r_ok), None))
        et = np.array([f["erro_top1"] for f in frames])
        out["falso_compromisso_top1"] = float(np.mean(et > r_ok))
    return out


class SimuladorWeb(Simulador):
    """Simulador do projeto + comandos da interface. A física e os sensores são os do núcleo."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.alvo = None
        self.modo_gnss = "auto"            # auto (janelas do cenário) | on | off

    def _gnss_ok(self):
        if self.modo_gnss == "on":
            return True
        if self.modo_gnss == "off":
            return False
        return super()._gnss_ok()

    def _comando_rumo(self):
        if self.alvo is None:
            return super()._comando_rumo()
        x, y = self.pos
        err = (math.atan2(self.alvo[1] - y, self.alvo[0] - x) - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.omega = float(np.clip(0.8 * err, -0.15, 0.15))
        return self.yaw + self.omega * self.p.dt


class Sessao:
    def __init__(self, pasta_mapa, textura, qhat_json, cenario, est_extra=None, seed=7, velocidade=12.0,
                 altitude=300.0, duracao=0.0):
        self.mapa = MapaGeo.carregar(pasta_mapa)
        self.mapa.textura = ler_cinza(f"{pasta_mapa}/{textura}")
        self.qhat = TabelaQhat(**{k: v for k, v in json.loads(qhat_json).items() if k in ("qhat", "alpha", "info")})
        self.cenario = cenario
        self.duracao = float(duracao)
        c = cenario
        ps = ParamsSim(velocidade=velocidade, altitude=altitude, janelas_gnss=c.get("janelas_gnss", []),
                       x0=c.get("x0"), y0=c.get("y0"), yaw0=c.get("yaw0"))
        self.sim = SimuladorWeb(self.mapa, ps, seed=seed)
        self.p_est = ParamsEst(altitude=altitude, **(est_extra or {}))
        self.est = EstimadorCSBL(self.mapa, self.qhat, self.p_est)
        self.frames, self.eventos, self.novos = [], [], []
        self.ult = {}
        self.estado_ant = None
        self.gnss_ant = None
        self.t_loc = None
        self.em_falso = None
        self.camera = None
        self.patch = None
        self.trilha_real, self.trilha_est = [], []
        self._evento("INICIO", cenario=c.get("nome"), seed=seed, velocidade=velocidade, altitude=altitude,
                     alpha=self.qhat.alpha, estimador={k: v for k, v in self.p_est.__dict__.items()})

    # ------------------------------------------------------------------ registro
    def _evento(self, tipo, **dados):
        e = dict(t=round(self.sim.t, 1), tipo=tipo, **dados)
        self.eventos.append(e)
        self.novos.append(e)

    # ------------------------------------------------------------------ comandos
    def waypoint(self, x, y):
        self.sim.alvo = (float(x), float(y))
        lat, lon = self.mapa.latlon(x, y)
        self._evento("WAYPOINT", x=round(x), y=round(y), lat=round(lat, 6), lon=round(lon, 6))

    def piloto_automatico(self):
        self.sim.alvo = None
        self._evento("PILOTO_AUTOMATICO")

    def girar(self, graus):
        self.sim.alvo = None
        self.sim.yaw += math.radians(graus)
        self._evento("GIRO", graus=graus)

    def teleportar(self, x, y):
        """Sequestro: a posição verdadeira muda; o estimador não é avisado (teste de robustez)."""
        self.sim.pos = np.array([float(x), float(y)])
        self.sim.alvo = None
        self.trilha_real.append(None)          # quebra a linha no mapa (não houve voo entre os pontos)
        self.trilha_est.append(None)
        self._evento("SEQUESTRO", x=round(x), y=round(y), aviso="estimador não foi informado")

    def gnss(self, modo):
        self.sim.modo_gnss = modo
        self._evento("GNSS_MANUAL", modo=modo)

    def reiniciar_crenca(self):
        self.est.reiniciar()
        self.estado_ant = None
        self._evento("CRENCA_REINICIADA", aviso="crença uniforme no mapa inteiro; KF desligado")

    # ------------------------------------------------------------------ passo
    def avancar(self, n_passos):
        """Avança n passos de 0,1 s. Retorna JSON com o estado atual e os eventos novos."""
        nova_img = False
        for _ in range(int(n_passos)):
            if self.duracao and self.sim.t >= self.duracao - 1e-9:
                if not any(e["tipo"] == "FIM" for e in self.eventos):
                    self._evento("FIM", resumo=resumo_voo(self.frames))
                break
            o = self.sim.passo()
            self.est.on_imu(o["imu"])
            self.est.on_vio(o["vio"])
            ok = o["gnss"] is not None
            if ok:
                self.est.on_gnss(o["gnss"], self.sim.p.sigma_gnss)
            if ok != self.gnss_ant:
                self._evento("GNSS_DISPONIVEL" if ok else "GNSS_INDISPONIVEL")
                self.gnss_ant = ok
            if self.sim.alvo is not None and math.hypot(*(self.sim.pos - np.array(self.sim.alvo))) < 60:
                self._evento("WAYPOINT_ALCANCADO")
                self.sim.alvo = None
            if (self.sim.k % 2) == 0:
                self.trilha_real.append((round(float(self.sim.pos[0]), 1), round(float(self.sim.pos[1]), 1)))
            if "imagem" in o:
                self._imagem(o)
                nova_img = True
        return json.dumps(self.estado_atual(nova_img))

    def _imagem(self, o):
        r = self.est.on_imagem(o["imagem"], o["yaw_medido"], o["t"])
        self.camera = o["imagem"]
        self.patch = retificar(o["imagem"], o["yaw_medido"], self.est.largura_cam, self.mapa.res_m)
        v = o["verdade"]
        pe, cov = self.est.pose()
        S = self.est.ver.ultimo_score
        tx, ty = self.est.grid.xy_de_celula(*np.unravel_index(int(np.argmax(S)), S.shape))
        d = lambda x, y: float(math.hypot(x - v["x"], y - v["y"]))
        lat, lon = self.mapa.latlon(v["x"], v["y"])
        est_lat, est_lon = self.mapa.latlon(float(pe[0]), float(pe[1]))
        f = dict(t=round(o["t"], 1), k_img=r["k_img"], estado=r["estado"], raio=round(r["raio"], 1),
                 area=round(r["area"]), q=round(r["q"], 4), n_hip=len(r["hipoteses"]),
                 hipoteses=[[round(h[0], 3), round(h[1], 1), round(h[2], 1)] for h in r["hipoteses"][:6]],
                 seguidas=int(self.est.seguidas), score_max=round(r["score_max"], 4),
                 est_x=round(float(pe[0]), 2), est_y=round(float(pe[1]), 2),
                 lat_est=round(est_lat, 6), lon_est=round(est_lon, 6),
                 sigma_m=round(float(math.sqrt(max(0.5 * (cov[0, 0] + cov[1, 1]), 0.0))), 2),
                 map_x=round(r["map_xy"][0], 1), map_y=round(r["map_xy"][1], 1), top1_x=round(tx, 1), top1_y=round(ty, 1),
                 gnss_x=round(v["x"], 2), gnss_y=round(v["y"], 2), lat=round(lat, 6), lon=round(lon, 6),
                 erro=round(d(*pe), 2), erro_map=round(d(*r["map_xy"]), 2), erro_top1=round(d(tx, ty), 2),
                 cobre=bool(r["conjunto"][self.est.grid.celula_de_xy(v["x"], v["y"])]))
        self.frames.append(f)
        self.ult = f
        if f["estado"] in COMPROMETIDO:
            self.trilha_est.append((f["est_x"], f["est_y"]))
        # ---- eventos (o estado vem do estimador; erro e "correto/falso" vêm do avaliador)
        if f["estado"] != self.estado_ant:
            self._evento("TRANSICAO", de=self.estado_ant or "INICIO", para=f["estado"], raio=f["raio"],
                         n_hip=f["n_hip"], erro=f["erro"], lat_est=f["lat_est"], lon_est=f["lon_est"])
            self.estado_ant = f["estado"]
        if self.t_loc is None and f["estado"] == LOCALIZADO and f["erro"] <= R_OK:
            self.t_loc = f["t"]
            self._evento("PRIMEIRA_LOCALIZACAO_CORRETA", erro=f["erro"], raio=f["raio"], q=f["q"],
                         lat_est=f["lat_est"], lon_est=f["lon_est"], lat=f["lat"], lon=f["lon"])
        falso = f["estado"] in COMPROMETIDO and f["erro"] > R_OK
        if falso and self.em_falso is None:
            self.em_falso = f["t"]
            self._evento("FALSO_COMPROMISSO_INICIO", estado=f["estado"], erro=f["erro"], raio=f["raio"])
        elif not falso and self.em_falso is not None:
            self._evento("FALSO_COMPROMISSO_FIM", duracao_s=round(f["t"] - self.em_falso, 1))
            self.em_falso = None

    # ------------------------------------------------------------------ leituras
    def estado_atual(self, nova_img=False):
        kf = self.est.kf
        novos, self.novos = self.novos, []
        v = self.sim
        lat, lon = self.mapa.latlon(*v.pos)
        return dict(t=round(v.t, 2), nova_imagem=nova_img, eventos=novos,
                    verdade=dict(x=round(float(v.pos[0]), 1), y=round(float(v.pos[1]), 1), yaw=round(float(v.yaw), 4),
                                 lat=round(lat, 6), lon=round(lon, 6), vel=round(float(np.linalg.norm(v.vel)), 2)),
                    gnss=bool(v._gnss_ok()), modo_gnss=v.modo_gnss, alvo=v.alvo,
                    kf=dict(ativo=bool(kf.ativo), vies=[round(float(b), 4) for b in kf.x[4:]]),
                    estado=self.est.estado, frame=self.ult if nova_img else None,
                    resumo=resumo_voo(self.frames), fim=bool(self.duracao and v.t >= self.duracao - 1e-9))

    def crenca_u8(self):
        """Quanto cada célula é mais provável que a crença uniforme: 0 = 1x (ou menos), 255 = 1000x ou mais."""
        b = self.est.grid.b
        lb = np.log10(b * b.size + 1e-300)
        return np.clip(np.round(255 * lb / 3.0), 0, 255).astype(np.uint8).tobytes()

    def conjunto_u8(self):
        c = self.est.ultimo.get("conjunto")
        return (np.zeros(self.est.grid.shape, np.uint8) if c is None else c.astype(np.uint8)).tobytes()

    def grade(self):
        return json.dumps(dict(G=list(self.est.grid.shape), celula_m=self.est.grid.celula_m))

    def camera_u8(self):
        return None if self.camera is None else (np.clip(self.camera, 0, 1) * 255).astype(np.uint8).tobytes()

    def patch_u8(self):
        if self.patch is None:
            return None
        p = cv2.resize(self.patch, (96, 96), interpolation=cv2.INTER_NEAREST)
        return (np.clip(p, 0, 1) * 255).astype(np.uint8).tobytes()

    def trilhas(self):
        return json.dumps(dict(real=self.trilha_real[-3000:], est=self.trilha_est[-3000:]))

    def registro(self):
        """Registro completo no formato do analisador (mesmo de tools/replay_voo.py -> replay_web.json)."""
        from_ = self.frames
        res = resumo_voo(from_)
        return json.dumps(dict(tipo="csbl_registro_simulacao", versao=1, origem="Estação CSBL (navegador, Pyodide)",
                               cenario=self.cenario, config=dict(r_ok=R_OK, alpha=self.qhat.alpha,
                               estimador={k: v for k, v in self.p_est.__dict__.items()}),
                               resumo=res, eventos=self.eventos, regs=from_), ensure_ascii=False)


# ---------------------------------------------------------------------- foto real
def localizar_foto(mapa, bytes_img, altitude, fov_lado_menor, yaw_graus, top=5):
    """Casa UMA foto nadir real com o mapa real usando a verossimilhança NCC do projeto."""
    from csbl_ros.core import VerossimilhancaNCC
    img = cv2.imdecode(np.frombuffer(bytes_img, np.uint8), cv2.IMREAD_GRAYSCALE)
    h, w = img.shape
    lado = min(h, w)
    img = img[(h - lado) // 2:(h - lado) // 2 + lado, (w - lado) // 2:(w - lado) // 2 + lado]
    img = cv2.resize(img, (128, 128), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    largura = footprint_m(altitude, fov_lado_menor)
    patch = retificar(img, math.radians(yaw_graus), largura, mapa.res_m)
    if patch.shape[0] < 5:
        return json.dumps(dict(erro=f"recorte de {patch.shape[0]} px: altitude/FOV pequenos demais para {mapa.res_m} m/px"))
    ver = VerossimilhancaNCC(mapa.referencia, mapa.res_m, 20.0)
    S = ver.scores(patch)
    ordem = np.argsort(-S.ravel())
    res, usados = [], []
    for i in ordem:
        lin, col = np.unravel_index(int(i), S.shape)
        x, y = (col + 0.5) * 20.0, mapa.altura_m - (lin + 0.5) * 20.0
        if all(math.hypot(x - a, y - b) > 300 for a, b in usados):
            lat, lon = mapa.latlon(x, y)
            res.append(dict(x=x, y=y, lat=round(lat, 6), lon=round(lon, 6), ncc=round(float(S[lin, col]), 3)))
            usados.append((x, y))
        if len(res) >= top:
            break
    return json.dumps(dict(candidatos=res, recorte_px=int(patch.shape[0]), largura_m=round(largura, 1),
                           margem=round(res[0]["ncc"] - res[1]["ncc"], 3) if len(res) > 1 else None))


def voo_validacao(pasta_mapa, textura, qhat_json, seed, duracao, est_extra=None, altitude=300.0):
    """Mesmo laço de tools/_comum.voar (sem waypoint/teleporte) para comparar com o Python nativo."""
    s = Sessao(pasta_mapa, textura, qhat_json, dict(nome="validacao"), est_extra, seed=seed, altitude=altitude)
    s.sim = Simulador(s.mapa, ParamsSim(altitude=altitude), seed=seed)        # sorteio idêntico ao offline
    s.sim.alvo, s.sim.modo_gnss = None, "auto"
    s.duracao = duracao
    while s.sim.t < duracao - 1e-9:
        o = s.sim.passo()
        s.est.on_imu(o["imu"])
        s.est.on_vio(o["vio"])
        if o["gnss"] is not None:
            s.est.on_gnss(o["gnss"], s.sim.p.sigma_gnss)
        if "imagem" in o:
            s._imagem(o)
    return json.dumps(resumo_voo(s.frames))
