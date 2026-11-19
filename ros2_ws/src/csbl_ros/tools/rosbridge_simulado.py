"""Servidor rosbridge SIMULADO (WebSocket, protocolo v2) para testar a aba "Ao vivo" da Estação sem ROS.

Roda um voo com o núcleo do projeto e publica, no mesmo formato do csbl_node e da MAVROS:
  /csbl/estado                     std_msgs/msg/String (JSON idêntico ao do csbl_node)
  /csbl/crenca                     nav_msgs/msg/OccupancyGrid (mesma conversão de ros_util.crenca_para_occupancy)
  /mavros/global_position/global   sensor_msgs/msg/NavSatFix (verdade, só para avaliação)
  /ground_truth/pose               geometry_msgs/msg/PoseStamped (verdade, frame map)
Só a biblioteca padrão do Python (sem dependência de websockets).

Uso: python tools/rosbridge_simulado.py --mapa mapas_reais/pvh_s2_seca2024_seca2025 \\
         --qhat resultados_mapa_real/A_seca_300m_salvaguardas/qhat.json --seed 7 [--porta 9090] [--fator 5]
"""
import argparse
import base64
import hashlib
import json
import math
import socket
import struct
import threading
import time

import numpy as np

from _comum import carregar_mapa, carregar_qhat
from csbl_ros.core import EstimadorCSBL, ParamsEst, ParamsSim, Simulador

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def handshake(conn):
    dados = b""
    while b"\r\n\r\n" not in dados:
        bloco = conn.recv(4096)
        if not bloco:
            return False
        dados += bloco
    cab = {l.split(":", 1)[0].strip().lower(): l.split(":", 1)[1].strip()
           for l in dados.decode(errors="replace").split("\r\n")[1:] if ":" in l}
    chave = base64.b64encode(hashlib.sha1((cab["sec-websocket-key"] + GUID).encode()).digest()).decode()
    conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Accept: {chave}\r\n\r\n").encode())
    return True


def enviar(conn, texto):
    p = texto.encode()
    n = len(p)
    cab = bytes([0x81]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack(">H", n) if n < 65536
                          else bytes([127]) + struct.pack(">Q", n))
    conn.sendall(cab + p)


def receber(conn):
    def ler(n):
        b = b""
        while len(b) < n:
            x = conn.recv(n - len(b))
            if not x:
                raise ConnectionError
            b += x
        return b
    b1, b2 = ler(2)
    op, n = b1 & 0x0F, b2 & 0x7F
    if n == 126:
        n = struct.unpack(">H", ler(2))[0]
    elif n == 127:
        n = struct.unpack(">Q", ler(8))[0]
    masc = ler(4) if b2 & 0x80 else b"\0\0\0\0"
    dados = bytes(c ^ masc[i % 4] for i, c in enumerate(ler(n)))
    return op, dados.decode(errors="replace")


def crenca_occupancy(b, celula_m, t):
    lb = np.log10(b / b.max() + 1e-12)
    v = np.clip(np.round(100.0 * (lb + 3.0) / 3.0), 0, 100).astype(int)
    return dict(header=dict(stamp=dict(sec=int(t), nanosec=0), frame_id="map"),
                info=dict(resolution=float(celula_m), width=int(v.shape[1]), height=int(v.shape[0]),
                          origin=dict(position=dict(x=0.0, y=0.0, z=0.0), orientation=dict(w=1.0))),
                data=np.flipud(v).ravel().tolist())


def atender(conn, a, mapa, qhat):
    if not handshake(conn):
        return
    assinados = set()
    viva = [True]

    def leitor():
        try:
            while viva[0]:
                op, txt = receber(conn)
                if op == 8:
                    break
                if op == 1:
                    m = json.loads(txt)
                    if m.get("op") == "subscribe":
                        assinados.add(m["topic"])
                        print("assinou", m["topic"])
        except (ConnectionError, OSError):
            pass
        viva[0] = False
    threading.Thread(target=leitor, daemon=True).start()
    sim = Simulador(mapa, ParamsSim(), seed=a.seed)
    est = EstimadorCSBL(mapa, qhat, ParamsEst(n_reloc=3, raio_max_rastreio=180.0))
    pub = lambda topico, msg: topico in assinados and enviar(conn, json.dumps(dict(op="publish", topic=topico, msg=msg)))
    try:
        while viva[0] and sim.t < a.duracao - 1e-9:
            o = sim.passo()
            est.on_imu(o["imu"])
            est.on_vio(o["vio"])
            v = o["verdade"]
            lat, lon = mapa.latlon(v["x"], v["y"])
            pub("/mavros/global_position/global", dict(latitude=lat, longitude=lon, altitude=300.0, status=dict(status=0, service=1)))
            pub("/ground_truth/pose", dict(header=dict(frame_id="map"), pose=dict(position=dict(x=v["x"], y=v["y"], z=300.0),
                                                                                  orientation=dict(w=1.0))))
            if "imagem" in o:
                r = est.on_imagem(o["imagem"], o["yaw_medido"], o["t"])
                pe, cov = est.pose()
                elat, elon = mapa.latlon(float(pe[0]), float(pe[1]))
                info = {k: r[k] for k in ("t", "estado", "k_img", "q", "raio", "area", "lat", "lon", "compromisso", "score_max")}
                info.update(seguidas=int(est.seguidas), n_consecutivos=int(est.p.n_consecutivos),
                            map_xy=list(map(float, r["map_xy"])), est_xy=[float(pe[0]), float(pe[1])], est_latlon=[elat, elon],
                            sigma_pos_m=float(math.sqrt(max(0.5 * (cov[0, 0] + cov[1, 1]), 0.0))),
                            hipoteses=[[round(h[0], 3), round(h[1], 1), round(h[2], 1)] for h in r["hipoteses"][:5]])
                pub("/csbl/estado", dict(data=json.dumps(info)))
                pub("/csbl/crenca", crenca_occupancy(est.grid.b, est.grid.celula_m, o["t"]))
            time.sleep(sim.p.dt / a.fator)
        print("voo terminado em t =", round(sim.t, 1))
    except (ConnectionError, OSError):
        print("cliente desconectou")
    viva[0] = False
    conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapa", required=True)
    ap.add_argument("--qhat", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--duracao", type=float, default=120.0)
    ap.add_argument("--porta", type=int, default=9090)
    ap.add_argument("--fator", type=float, default=5.0, help="velocidade em relação ao tempo real")
    a = ap.parse_args()
    mapa, qhat = carregar_mapa(a.mapa), carregar_qhat(a.qhat)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", a.porta))
    s.listen(1)
    print(f"rosbridge simulado em ws://127.0.0.1:{a.porta} (seed {a.seed}, {a.fator}x)", flush=True)
    while True:
        c, _ = s.accept()
        threading.Thread(target=atender, args=(c, a, mapa, qhat), daemon=True).start()
