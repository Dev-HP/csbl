# Resultados no mapa sintético e no artigo da disciplina

> Detalhes que antes ficavam no README. Visão geral no [README](../README.md); mapa das pastas em [ESTRUTURA.md](ESTRUTURA.md).

Os resultados em **imagem de satélite real** (Porto Velho e Vilhena) estão em [TESTE_DRONE.md](TESTE_DRONE.md).
Aqui ficam os resultados anteriores: o artigo da disciplina (verossimilhança sintética) e a demo ROS 2 no **mapa sintético**.

## Resultados do artigo da disciplina (`artigos/disciplina/`)

**Tabela 1 — erro de posição na janela sem GNSS (20–45 s), média de 200 execuções**

| Configuração | RMSE (m) | Erro máx. (m) |
|---|---|---|
| IMU + GNSS contínuo (referência) | 0,50 | 0,97 |
| Só IMU, KF 4 estados (sem viés) | 10,51 | 20,35 |
| Só IMU, KF 6 estados (com viés) | 3,81 | 7,30 |
| IMU + visual, sem gating | 4,01 | 8,22 |
| IMU + visual, com gating χ² | **1,54** | **2,76** |

**Tabela 2 — cenário de ambiguidade (`TWIN = 1,0`), 200 trajetórias de teste**

| Método | Falso compromisso | Disponibilidade | Cobertura de Cₖ | Erro mediano |
|---|---|---|---|---|
| Cross-view Top-1 | 34,1% | 100% | – | 20,3 m |
| Filtro MAP (sem conjunto) | 13,9% | 100% | – | 9,0 m |
| CSBL sem movimento (ablação) | 0,0% | 0,0% | 98,9% | – |
| **CSBL** | **0,4%** | **74,5%** | **93,8%** (alvo 90%) | **7,9 m** |

Com `TWIN = 0,95`, o filtro MAP cai para 1,5% e o CSBL fica em 0,4%. O tempo mediano de desambiguação é 15 s.

**Limitações:** a verossimilhança do Exp. 2 é sintética, as regiões gêmeas são idealizadas, e altitude e orientação são assumidas conhecidas.

## Demo de relocalização global (ROS 2)

A crença começa **uniforme sobre o mapa inteiro** e a posição verdadeira é desconhecida.

1. **A cada imagem (1 Hz):**
   - a crença é deslocada pela VIO;
   - a imagem é retificada pelo rumo da bússola e casada por NCC (FFT) com o mapa de referência;
   - a crença é atualizada por `ℓ = ε + exp((s − s_max)/τ)`;
   - o sistema monta o conjunto `C_k = HPD(q̂_k)` e decide.
2. **Compromisso:** exige o raio ≤ 60 m em 3 imagens seguidas. Depois do compromisso, um KF6 (o mesmo do artigo) rastreia com a IMU a 10 Hz.
3. **Estados:** `PROCURANDO`, `AMBIGUO`, `LOCALIZADO`, `RASTREANDO`.

**Resultados agregados (mapa sintético 4 km × 4 km com dois bairros idênticos; 100 voos de calibração; 50 voos de teste, 6.000 imagens):**

| Método | Falso compromisso | Disponibilidade | Cobertura de Cₖ | Erro mediano |
|---|---|---|---|---|
| Top-1 cross-view | 24,6% | 100% | – | 11,9 m |
| Filtro MAP pontual | 9,5% | 100% | – | 10,7 m |
| **CSBL** | **0,4%** | **73,3%** | **95,3%** (alvo 90%) | **5,9 m** (p95: 23,8 m) |

*Revalidação em 26/11/2026* (regra do `CLAUDE.md` após vetorizar `grid.descrever_conjunto` e acrescentar as
salvaguardas desligadas por padrão): recalibração e reavaliação reproduzem esta tabela na precisão mostrada;
só o p95 passa a 23,9 m. As diferenças (16 de 6.000 imagens) vêm das versões das bibliotecas: o Top-1, que
não usa o código alterado, também varia na 4ª casa. No mapa real, gerado nesta máquina, a versão vetorizada
dá 0 de 720 imagens diferentes.

**Intervalos de confiança de 95% por voo** (bootstrap sobre os 50 voos, `tools/intervalos.py`; as imagens de um
mesmo voo são correlacionadas, então a unidade independente é o voo): falso compromisso CSBL 0,4% [0,0; 1,1]%,
concentrado em **2 dos 50 voos**; MAP 9,5% [5,4; 14,1]%; Top-1 24,6% [19,6; 29,9]%; disponibilidade 73,3%
[66,7; 79,4]%; cobertura 95,3% [92,6; 97,6]%. No mapa "Porto Velho": CSBL 0,9% [0,0; 2,5]% (3 voos), MAP 9,5%
[4,3; 15,6]%, disponibilidade 57,0% [50,3; 63,5]%, cobertura 93,7% [89,2; 97,7]%.

**Limitações da simulação:** o mapa "Porto Velho" (`mapas/porto_velho`) é **sintético** (procedural, com
topônimos de Porto Velho), não imagem de satélite; a imagem da câmera difere da referência só radiometricamente
(sem mudanças geométricas ou sazonais); altitude e escala são exatas; o q̂ é reiniciado (`k_img = 0`) quando o GNSS
volta, embora tenha sido calibrado partindo de crença uniforme. Os números são, portanto, um limite superior.

**Confronto entre execução via nós ROS 2 (`resultados_ros/`) e avaliação offline (`resultados/avaliacao_por_imagem.csv`) nas seeds 7, 20 e 43 (`duracao_s = 120 s`):**

| Seed | Falso compr. CSBL (ROS 2 / Offline) | Falso compr. MAP (ROS 2 / Offline) | Disponibilidade CSBL (ROS 2 / Offline) | 1ª Localização $t_{\text{loc}}$ (ROS 2 / Offline) | Erro Mediano CSBL (ROS 2 / Offline) | Concordância de Compromisso |
|---|---|---|---|---|---|---|
| **Seed 7** | **0,0% / 0,0%** | 31,7% / 31,7% | 43,3% / 43,3% (52/120) | **69,0 s / 69,0 s** | 5,25 m / 5,25 m | 120/120 (100,0%) |
| **Seed 20** | **0,0% / 0,0%** | 20,8% / 20,0% | 40,8% / 40,8% (49/120) | **44,0 s / 44,0 s** | 4,78 m / 4,78 m | 120/120 (100,0%) |
| **Seed 43** | **0,0% / 0,0%** | 9,2% / 10,0% | 58,3% / 58,3% (70/120) | **51,0 s / 51,0 s** | 16,24 m / 15,67 m | 120/120 (100,0%) |

*Nota:* A pequena variação de 0,57 m no erro mediano da `seed=43` entre o pipeline ROS 2 e o offline é compatível com a quantização de 8 bits (`mono8`, `0..255`) na serialização de `sensor_msgs/Image`, mas essa causa não foi isolada: a própria avaliação offline varia levemente entre versões de NumPy/SciPy/OpenCV (em 18/11/2026, com NumPy 2.3.5, SciPy 1.17.0 e OpenCV 4.13.0, a seed 43 deu 15,84 m e a seed 20, 40,0% de disponibilidade). O vídeo completo da `seed=43` encontra-se em `ros2_ws/src/csbl_ros/resultados_ros/demo_seed43.mp4`.

*Revalidação ROS 2 em 26/11/2026* (WSL2, Ubuntu 24.04, ROS 2 Jazzy, `fator_tempo:=3`), com o avaliador
corrigido para comparar cada estimativa com a verdade **do mesmo instante** (antes usava a mais recente, que
já está adiantada quando o estimador termina a imagem, o que explica ao menos em parte os 16,24 m da seed 43): seed 7 = 5,25 m e
120/120 estados iguais; seed 20 = 4,78 m e 119/120; seed 43 = 15,60 m (offline 15,57 m) e 120/120
(`resultados_ros/comparacao_ros_vs_offline_wsl_jazzy.json`).

**Parágrafo usado na seção experimental do artigo da disciplina (mapa sintético):**
> Para validar a viabilidade embarcada em arquitetura orientada a mensagens, o método CSBL foi implementado como um pacote ROS 2 (`csbl_ros`) operando sobre um mosaico aéreo de $4\text{ km} \times 4\text{ km}$ ($4\text{ m/px}$, grade de $200 \times 200$ células de $20\text{ m}$) com dois bairros residenciais idênticos e *domain gap* radiométrico entre a câmera nadir ($1\text{ Hz}$, FOV $60^\circ$) e o mapa de referência, fundido à odometria inercial/visual a $10\text{ Hz}$ via Filtro de Kalman de 6 estados. Em 50 voos de teste independentes ($6.000$ quadros, após calibração conformal em 100 voos com $\alpha = 0{,}10$ e $r = 60\text{ m}$), o casamento direto *cross-view* Top-1 e o filtro bayesiano MAP pontual apresentaram taxas de falso compromisso de $24{,}6\%$ e $9{,}5\%$, respectivamente (com erros superiores a $3{,}1\text{ km}$ ao sobrevoar regiões gêmeas), ao passo que o CSBL reduziu o falso compromisso para $0{,}4\%$, mantendo cobertura empírica de $95{,}3\%$, disponibilidade de $73{,}3\%$, erro mediano de $5{,}9\text{ m}$ (percentil 95 de $23{,}8\text{ m}$) e localização global bem-sucedida em $100\%$ dos voos (tempo mediano até o primeiro compromisso de $22\text{ s}$).
