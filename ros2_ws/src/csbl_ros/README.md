# csbl_ros — relocalização global de UAV sem GNSS (ROS 2)

O drone começa **sem saber onde está** sobre um mapa de satélite. A cada segundo, ele compara a
imagem da câmera nadir com o mapa e combina isso com o próprio movimento (VIO/IMU). Enquanto
existirem vários lugares plausíveis, ele declara **AMBÍGUO** e mostra as hipóteses. Quando o conjunto
calibrado (Conformal Prediction) fica pequeno, declara **LOCALIZADO: lat, lon** e passa a rastrear
com um filtro de Kalman.

## Nós

| Nó | Função |
|---|---|
| `sim_node` | Voo do drone sobre o mapa + sensores (IMU, bússola, VIO com deriva, GNSS com janelas, câmera nadir) com carimbo `builtin_interfaces/msg/Time` a partir de `self.sim.t` |
| `csbl_node` | Estimador: crença em grade → NCC cross-view → conjunto conformal → decisão → KF6 |
| `avaliador_node` | Compara com a verdade, publica o erro e grava CSV + resumo JSON automaticamente ao término do voo |

## Tópicos

| Tópico | Tipo | Taxa | Quem publica |
|---|---|---|---|
| `/imu/data` | `sensor_msgs/Imu` | 10 Hz | sim (aceleração em ENU + rumo em `orientation`) |
| `/vio/odom` | `nav_msgs/Odometry` | 10 Hz | sim (frame `odom`, com deriva) |
| `/gnss/fix` | `sensor_msgs/NavSatFix` | 1 Hz | sim (`STATUS_NO_FIX` fora das janelas) |
| `/camera/image_raw` | `sensor_msgs/Image` (`mono8`) | 1 Hz | sim |
| `/ground_truth/pose`, `/ground_truth/path` | `PoseStamped`, `Path` | 10 Hz / 1 Hz | sim (**só o avaliador lê**) |
| `/mapa/satelite` | `nav_msgs/OccupancyGrid` (transient local) | Transient | sim |
| `/csbl/pose` | `PoseWithCovarianceStamped` | 10 Hz | csbl |
| `/csbl/fix` | `NavSatFix` | 10 Hz | csbl (lat/lon estimados) |
| `/csbl/estado` | `std_msgs/String` (JSON) | 1 Hz | csbl |
| `/csbl/crenca` | `OccupancyGrid` | 1 Hz | csbl (crença em escala log) |
| `/csbl/hipoteses` | `MarkerArray` | 1 Hz | csbl (esferas por hipótese + texto de estado) |
| `/csbl/caminho` | `Path` | 1 Hz | csbl (publicado quando comprometido) |
| `/csbl/erro` | `std_msgs/Float64` | 1 Hz | avaliador |

Estados: `PROCURANDO` → `AMBIGUO` → `LOCALIZADO` ⇄ `RASTREANDO` (e `GNSS` quando houver fix).

## Instalar e rodar

Validado em 26/11/2026 com ROS 2 **Jazzy** no WSL2 (Ubuntu 24.04); também pensado para **Humble** (Ubuntu 22.04).

```bash
sudo apt install python3-opencv python3-scipy python3-numpy python3-matplotlib python3-pytest                  ros-jazzy-rosbridge-suite ros-jazzy-mavros ros-jazzy-mavros-extras
sudo /opt/ros/jazzy/lib/mavros/install_geographiclib_datasets.sh    # dados exigidos pelo MAVROS
cd ros2_ws
rosdep install --from-paths src -y --ignore-src     # opcional
colcon build --symlink-install
source install/setup.bash
ros2 launch csbl_ros demo.launch.py                    # seed 43, duracao_s:=120.0 (encerra e salva JSON automaticamente)
ros2 launch csbl_ros demo.launch.py seed:=7 fator_tempo:=3.0 duracao_s:=120.0
ros2 launch csbl_ros demo.launch.py rviz:=false rosbridge:=true n_reloc:=3 raio_max_rastreio:=180.0     mapa_dir:=/caminho/web/dados/mapas/pvh_s2 qhat_arquivo:=/caminho/web/dados/qhat/seca2025_300m_a010_salv.json
```

A última linha voa sobre o **mapa real** de Porto Velho com as salvaguardas e liga o rosbridge (porta 9090):
abra a Estação web (`npm run serve` na raiz) → aba **Ao vivo** → verdade `/ground_truth/pose` → Conectar.

**No WSL:** se o caminho do projeto tiver espaço, compile num workspace com link
(`mkdir -p ~/csbl_ws/src && ln -s "/mnt/c/PROJETO DRONE/ros2_ws/src/csbl_ros" ~/csbl_ws/src/`). Os temporizadores
dos nós usam relógio monotônico (`ros_util.timer_estavel`), porque o relógio do WSL é ajustado aos saltos e
congelava a simulação.

O OpenCV e o SciPy precisam estar no **Python do sistema** (apt), não num venv, porque os nós
rodam com o Python do ROS.

Gravar a execução: `ros2 bag record /csbl/estado /csbl/pose /ground_truth/pose /camera/image_raw /csbl/erro`

## Ferramentas offline (sem ROS)

```bash
cd ros2_ws/src/csbl_ros
python3 tools/gerar_mapa.py                  # mapa sintético 4 km x 4 km (já incluído)
python3 tools/calibrar.py --n 100            # q̂ conformal -> config/qhat_sintetico.json (já incluído)
python3 tools/avaliar.py --n 50              # métricas em voos novos -> resultados/avaliacao.json
python3 tools/visualizar_voo.py --seed 43    # figura de um voo -> resultados/voo_seed43.png
python3 tools/visualizar_voo.py --seed 43 --quadros   # quadros para vídeo (resultados_ros/demo_seed43.mp4)
python3 tools/intervalos.py                  # IC 95% por voo (bootstrap) a partir do CSV já gravado
python3 tools/cenarios_pvh.py                # cenários II e III de "Porto Velho" -> resultados_porto_velho/cenarios_pvh.json
python3 tools/baixar_sentinel2.py --centro -8.762 -63.885 --lado_km 8 --tile 20LLR     --ref 2024-07-31 --cam 2025-08-27 --saida mapas_reais/pvh_s2_seca2024_seca2025   # mapa REAL (Sentinel-2)
python3 tools/calibrar.py --n 100 --mapa mapas_reais/pvh_s2_seca2024_seca2025 --saida X/qhat.json --est n_reloc=3 raio_max_rastreio=180
python3 tools/avaliar.py --n 50 --mapa mapas_reais/... --qhat X/qhat.json --saida X --est n_reloc=3 raio_max_rastreio=180 [--altitude 120]
python3 tools/replay_voo.py --voo voos/voo01 --mapa ... --qhat ... --est n_reloc=3 raio_max_rastreio=180   # voo real gravado
python3 tools/exportar_voo_simulado.py --mapa ... --seed 7 --saida voos/exemplo   # exemplo do formato de gravação
python3 tools/exportar_web.py                # atualiza web/ (núcleo + mapas + q̂ + métricas)
python3 tools/rosbridge_simulado.py --mapa ... --qhat ...   # testa a aba "Ao vivo" sem ROS
python3 -m pytest -q                         # 17 testes; pule a regressão lenta com  -m "not lento"
```

Versões verificadas em `requirements.txt` (`pip install -r requirements.txt`). Com outras versões de
NumPy/SciPy/OpenCV a seed 7 se mantém idêntica, mas algumas seeds variam levemente.

**Operação real (Fase 1 do `docs/TESTE_DRONE.md` na raiz: o CSBL só observa):**

```bash
ros2 launch csbl_ros operacao_real.launch.py fcu_url:=/dev/ttyACM0:921600     mapa_dir:=/caminho/mapa_real qhat_arquivo:=/caminho/qhat.json altitude:=120.0 fov_deg:=49.0
ros2 bag record -a        # grave tudo para reprocessar depois com tools/replay_voo.py
```

Sobe MAVROS, `mavros_bridge_node` (câmera USB em thread), `csbl_node` com salvaguardas e rosbridge. Limitações
conhecidas: altitude e FOV fixos por parâmetro, sem compensação de inclinação, sem calibração de lente no nó e
sem enviar a estimativa de volta à controladora (detalhes na docstring de `mavros_bridge_node.py`).

Mapa real (duas datas da mesma área, licença aberta). Use outra pasta para não sobrescrever o mapa
sintético `mapas/porto_velho`:
`pip install rasterio && python3 tools/preparar_mapa_geotiff.py --ref ref.tif --cam cam.tif --res 4 --saida mapas/porto_velho_real`,
depois `calibrar.py --mapa mapas/porto_velho_real --saida config/qhat_porto_velho_real.json` e
`ros2 launch csbl_ros demo.launch.py mapa_dir:=... qhat_arquivo:=...`.

## Resultados (mapa sintético, 50 voos de teste, 6.000 imagens)

Todos partindo sem saber a posição. α = 0,10, r = 60 m.

| Método | Falso compromisso | Erro mediano |
|---|---|---|
| Top-1 cross-view (só a imagem atual) | 24,6% | 11,9 m |
| Filtro MAP pontual (sempre se compromete) | 9,5% | 10,7 m |
| **CSBL** | **0,4%** | **5,9 m** (p95: 23,8 m) |

**CSBL (agregado em 50 voos):**
- **Cobertura do conjunto:** 95,3% (alvo de 90%).
- **Disponibilidade:** 73,3%.
- **Voos localizados:** 50/50, com tempo mediano até localizar de 22 s.

## Confronto ROS 2 (`resultados_ros/`) vs. Offline (`resultados/avaliacao_por_imagem.csv`)

Os arquivos `voo_seed*.csv`, `resumo_seed*.json`, `comparacao_ros_vs_offline.json` e `demo_seed43.mp4` estão salvos em `resultados_ros/`:

| Métrica | Seed 7 (ROS 2 / Offline) | Seed 20 (ROS 2 / Offline) | Seed 43 (ROS 2 / Offline) |
|---|---|---|---|
| **Imagens avaliadas** | 120 / 120 | 120 / 120 | 120 / 120 |
| **Falso compromisso CSBL** | **0,0% / 0,0%** | **0,0% / 0,0%** | **0,0% / 0,0%** |
| **Falso compromisso MAP pontual** | 31,67% / 31,67% | 20,83% / 20,00% | 9,17% / 10,00% |
| **Disponibilidade CSBL** | 43,33% / 43,33% | 40,83% / 40,83% | 58,33% / 58,33% |
| **Tempo até 1ª localização ($t_{\text{loc}}$)** | **69,0 s / 69,0 s** | **44,0 s / 44,0 s** | **51,0 s / 51,0 s** |
| **Erro mediano comprometido** | 5,25 m / 5,25 m | 4,78 m / 4,78 m | 16,24 m / 15,67 m |
| **Erro percentil 95 comprometido** | 6,59 m / 6,59 m | 7,91 m / 7,91 m | 40,31 m / 43,62 m |
| **Erro final ($t = 120\text{ s}$)** | 5,83 m / 5,83 m | 3,14 m / 3,14 m | 6,37 m / 6,64 m |
| **Concordância de estado exato** | 120/120 (100,0%) | 120/120 (100,0%) | 118/120 (98,3%) |
| **Concordância de compromisso** | 120/120 (100,0%) | 120/120 (100,0%) | 120/120 (100,0%) |

*Revalidação em 26/11/2026* (WSL2, Jazzy, 3×, avaliador comparando com a verdade do mesmo instante): erro mediano 5,25 / 4,78 / 15,60 m e 120/120, 119/120, 120/120 estados iguais ao offline nas seeds 7, 20 e 43 (`resultados_ros/comparacao_ros_vs_offline_wsl_jazzy.json`).

## Modelo e hipóteses

| Componente | Configuração |
|---|---|
| Drone | Duplo integrador discreto (Δt = 0,1 s), 12 m/s, 300 m de altitude |
| Câmera | FOV 60° (≈346 m de chão), 128×128 px, 1 Hz |
| IMU | Viés [0,03; −0,02] m/s² e ruído 0,05 m/s² |
| Bússola | σ = 2° |
| VIO | Erro de escala σ = 2% por voo e ruído de 2% por passo |
| Mapa sintético | 4 m/px |

O mapa sintético tem dois **bairros idênticos** (ambiguidade proposital), uma plantação periódica, mata e lagoa sem textura, rio e estradas. A textura vista pela câmera é uma "outra data" da referência: gama, contraste, iluminação, nuvens finas, desfoque e ruído.

Altitude e rumo são assumidos conhecidos (barômetro e bússola), e a aceleração já vem no frame ENU.
