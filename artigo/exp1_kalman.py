"""Experimento 1 — filtro de Kalman com falha do GNSS (Tabela 1 do artigo).

Modelo: cinemática 2D discreta (dt = 0,1 s), IMU com viés + ruído, GNSS com sigma = 2 m
indisponível entre 20 s e 45 s, medição visual sigma = 3 m a 1 Hz com 10% de outliers de 30 m.
Compara KF de 4 estados, KF de 6 estados (viés no estado), correção visual com e sem gating chi^2.
200 execuções de Monte Carlo. Saída: RMSE médio e erro máximo médio na janela sem GNSS.

Uso:  python exp1_kalman.py
Legenda: A = IMU+GNSS contínuo | B4 = só IMU, KF 4 estados | B = só IMU, KF 6 estados
         C = IMU + visual com gating | Cng = IMU + visual sem gating
"""
import numpy as np
dt=0.1;T=60;t=np.arange(0,T+dt/2,dt);N=len(t)
out=(t>=20)&(t<45)
A=np.array([[1,0,dt,0],[0,1,0,dt],[0,0,1,0],[0,0,0,1]]);B=np.array([[dt**2/2,0],[0,dt**2/2],[dt,0],[0,dt]])
F=np.block([[A,-B],[np.zeros((2,4)),np.eye(2)]]);G=np.vstack([B,np.zeros((2,2))])
sa=0.05;sb=1e-4;sg=2.0;sv=3.0
Q6=np.zeros((6,6));Q6[:4,:4]=B@B.T*sa**2;Q6[4:,4:]=np.eye(2)*sb**2*dt
H6=np.zeros((2,6));H6[0,0]=H6[1,1]=1
H4=H6[:,:4];Q4=Q6[:4,:4]
def run(seed):
    r=np.random.default_rng(seed)
    u=np.vstack([0.5*np.sin(0.2*t),0.3*np.cos(0.15*t)])
    x=np.zeros((4,N));x[:,0]=[0,0,5,2]
    for k in range(N-1): x[:,k+1]=A@x[:,k]+B@u[:,k]
    b=np.array([0.03,-0.02])
    am=u+b[:,None]+sa*r.standard_normal((2,N))
    zg=x[:2]+sg*r.standard_normal((2,N))
    zv=x[:2]+sv*r.standard_normal((2,N))
    bad=r.random(N)<0.10; zv[:,bad]+=30*np.sign(r.standard_normal((2,bad.sum())))
    visok=(np.round(t*10)%10==0)
    res={}
    for name,nx,mode in [('A',6,'gnss'),('B4',4,'none'),('B',6,'none'),('C',6,'vis'),('Cng',6,'visnogate')]:
        F_=F if nx==6 else A; G_=G if nx==6 else B; Q=Q6 if nx==6 else Q4; H=H6 if nx==6 else H4
        xh=np.zeros(nx);xh[:4]=[0,0,5,2];P=np.diag([4,4,1,1,0.01,0.01][:nx])
        est=np.zeros((2,N));est[:,0]=xh[:2];nrej=0
        for k in range(N-1):
            xh=F_@xh+G_@am[:,k];P=F_@P@F_.T+Q
            j=k+1;z=None;R=None
            if not out[j] or mode=='gnss': z=zg[:,j];R=np.eye(2)*sg**2
            elif mode in('vis','visnogate') and visok[j]: z=zv[:,j];R=np.eye(2)*sv**2
            if z is not None:
                y=z-H@xh;S=H@P@H.T+R
                if mode=='vis' and out[j] and y@np.linalg.solve(S,y)>9.21: nrej+=1
                else:
                    K=P@H.T@np.linalg.inv(S);xh=xh+K@y;P=(np.eye(nx)-K@H)@P
            est[:,j]=xh[:2]
        e=np.linalg.norm(est-x[:2],axis=0)
        res[name]=(np.sqrt(np.mean(e[out]**2)),e[out].max())
    return res
M=[run(s) for s in range(200)]
for n in ['A','B4','B','C','Cng']:
    print(n, np.mean([m[n][0] for m in M]).round(2), np.mean([m[n][1] for m in M]).round(2))
