"""Conversões entre o núcleo (numpy) e mensagens ROS 2."""
from __future__ import annotations

import math
import os

import numpy as np
from builtin_interfaces.msg import Time
from nav_msgs.msg import OccupancyGrid
from rclpy.clock import Clock, ClockType
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

QOS_MAPA = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                      reliability=ReliabilityPolicy.RELIABLE)


def timer_estavel(node, periodo_s: float, callback):
    """Temporizador no relógio MONOTÔNICO: não congela quando a hora do sistema é ajustada para trás
    (WSL sincronizando com o Windows, NTP ou GPS no computador de bordo)."""
    return node.create_timer(periodo_s, callback, clock=Clock(clock_type=ClockType.STEADY_TIME))


def stamp_s(stamp) -> float:
    return stamp.sec + stamp.nanosec * 1e-9


def tempo_msg(t: float) -> Time:
    """Converte o tempo de simulação (s) para builtin_interfaces/msg/Time."""
    ns = max(0, int(round(float(t) * 1_000_000_000)))
    sec, nanosec = divmod(ns, 1_000_000_000)
    return Time(sec=sec, nanosec=nanosec)


def quat_de_yaw(q, yaw: float):
    q.x, q.y, q.z, q.w = 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def yaw_de_quat(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def imagem_para_msg(img: np.ndarray, stamp, frame: str = "camera") -> Image:
    m = Image()
    m.header.stamp = stamp
    m.header.frame_id = frame
    u8 = (np.clip(img, 0, 1) * 255).astype(np.uint8)
    m.height, m.width = int(u8.shape[0]), int(u8.shape[1])
    m.encoding = "mono8"
    m.is_bigendian = 0
    m.step = int(u8.shape[1])
    m.data = u8.tobytes()
    return m


def msg_para_imagem(m: Image) -> np.ndarray:
    buf = np.frombuffer(bytes(m.data), np.uint8)
    if m.encoding in ("mono8", "8UC1"):
        img = buf.reshape(m.height, m.step)[:, :m.width]
    elif m.encoding in ("rgb8", "bgr8"):
        img = buf.reshape(m.height, m.step // 3, 3)[:, :m.width].mean(axis=2)
    else:
        raise ValueError(f"encoding não suportado: {m.encoding}")
    return img.astype(np.float32) / 255.0


def grade_para_occupancy(valores_0a100: np.ndarray, res_m: float, stamp, frame: str = "map") -> OccupancyGrid:
    """Converte uma matriz com linha 0 = norte para OccupancyGrid (linha 0 = sul, origem (0,0))."""
    g = OccupancyGrid()
    g.header.stamp = stamp
    g.header.frame_id = frame
    g.info.resolution = float(res_m)
    g.info.height, g.info.width = int(valores_0a100.shape[0]), int(valores_0a100.shape[1])
    g.info.origin.position.x = 0.0
    g.info.origin.position.y = 0.0
    g.info.origin.orientation.w = 1.0
    g.data = np.flipud(valores_0a100).astype(np.int8).ravel().tolist()
    return g


def satelite_para_occupancy(ref: np.ndarray, res_m: float, stamp, max_px: int = 1000) -> OccupancyGrid:
    """Mapa de satélite em tons de cinza como OccupancyGrid (no RViz: esquema 'map', 100 = escuro)."""
    passo = max(1, int(math.ceil(max(ref.shape) / max_px)))
    r = ref[::passo, ::passo]
    return grade_para_occupancy(np.round(100.0 * (1.0 - np.clip(r, 0, 1))), res_m * passo, stamp)


def crenca_para_occupancy(b: np.ndarray, celula_m: float, stamp) -> OccupancyGrid:
    """Crença em escala log (3 décadas abaixo do máximo = 0, máximo = 100)."""
    lb = np.log10(b / b.max() + 1e-12)
    return grade_para_occupancy(np.clip(np.round(100.0 * (lb + 3.0) / 3.0), 0, 100), celula_m, stamp)


def pasta_share(*partes) -> str:
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory("csbl_ros"), *partes)
    except Exception:  # rodando direto do código-fonte
        return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), *partes)
