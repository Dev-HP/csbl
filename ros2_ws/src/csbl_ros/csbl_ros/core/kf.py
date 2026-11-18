"""Filtro de Kalman de 6 estados com viés da IMU no estado e gating χ²
(mesmas matrizes do Experimento 1, exp1_kalman.py).

x = [px, py, vx, vy, bx, by]ᵀ
"""
from __future__ import annotations

import numpy as np

CHI2_2_99 = 9.21


class KF6:
    def __init__(self, dt: float = 0.1, sigma_a: float = 0.05, sigma_b: float = 1e-4):
        self.dt = dt
        A = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]], float)
        B = np.array([[dt ** 2 / 2, 0], [0, dt ** 2 / 2], [dt, 0], [0, dt]], float)
        self.F = np.block([[A, -B], [np.zeros((2, 4)), np.eye(2)]])
        self.G = np.vstack([B, np.zeros((2, 2))])
        self.H = np.zeros((2, 6)); self.H[0, 0] = self.H[1, 1] = 1
        self.Q = np.zeros((6, 6))
        self.Q[:4, :4] = B @ B.T * sigma_a ** 2
        self.Q[4:, 4:] = np.eye(2) * sigma_b ** 2 * dt
        self.x = np.zeros(6)
        self.P = np.diag([1e6, 1e6, 1e2, 1e2, 1e-2, 1e-2])
        self.ativo = False

    def iniciar(self, px, py, vx=0.0, vy=0.0, sigma_p=20.0, sigma_v=5.0, manter_vies=True):
        b = self.x[4:].copy() if (manter_vies and self.ativo) else np.zeros(2)
        self.x = np.array([px, py, vx, vy, *b])
        self.P = np.diag([sigma_p ** 2, sigma_p ** 2, sigma_v ** 2, sigma_v ** 2, 1e-2, 1e-2])
        self.ativo = True

    def predict(self, a_m):
        if not self.ativo:
            return
        self.x = self.F @ self.x + self.G @ np.asarray(a_m, float)
        self.P = self.F @ self.P @ self.F.T + self.Q

    def update(self, z, R, gate: float | None = CHI2_2_99) -> bool:
        """Retorna False se a medição foi rejeitada pelo gating."""
        if not self.ativo:
            return False
        y = np.asarray(z, float) - self.H @ self.x
        S = self.H @ self.P @ self.H.T + R
        if gate is not None and float(y @ np.linalg.solve(S, y)) > gate:
            return False
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(6) - K @ self.H) @ self.P
        return True

    def update_velocidade(self, v, sigma_v):
        """Atualiza só a velocidade (a partir da VIO), útil logo após a relocalização."""
        if not self.ativo:
            return
        Hv = np.zeros((2, 6)); Hv[0, 2] = Hv[1, 3] = 1
        y = np.asarray(v, float) - Hv @ self.x
        S = Hv @ self.P @ Hv.T + np.eye(2) * sigma_v ** 2
        K = self.P @ Hv.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(6) - K @ Hv) @ self.P

    @property
    def pos(self):
        return self.x[:2].copy()

    @property
    def cov_pos(self):
        return self.P[:2, :2].copy()
