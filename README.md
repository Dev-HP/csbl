# CSBL — Localização de UAV sem GNSS por imagens de satélite com conjuntos calibrados

**Estação web:** https://dev-hp.github.io/csbl/ · **Código:** https://github.com/Dev-HP/csbl

**Conformal Set-Based Localization.** O drone estima onde está sem GNSS, combinando o próprio
movimento (IMU/VIO) com a comparação entre a câmera e imagens de satélite. Em vez de chutar uma
posição, ele mantém um **conjunto de hipóteses** calibrado por Conformal Prediction e só se
**compromete** com uma posição quando o conjunto fica pequeno. Antes disso, declara **ambiguidade**.

Projeto de pesquisa (IFRO) — Hélio Paulo Leite de Lima.

## 1. Estado

| Parte | Situação |
|---|---|
| Modelagem e experimentos do artigo (KF + protótipo CSBL) | ✅ `artigos/disciplina/`, resultados reproduzíveis; artigo IEEE em `artigos/ieee/` |
| Núcleo do CSBL com câmera real simulada (NCC cross-view sobre mapa de satélite) | ✅ `ros2_ws/src/csbl_ros/csbl_ros/core/`, 17/17 testes aprovados (regressão da seed 7, replay, web) |
| Estudo de caso "Porto Velho" (**mapa sintético** com topônimos reais) | ✅ cenários II e III reproduzíveis por `tools/cenarios_pvh.py`; cenário I só tem o registro ROS 2 |
| Intervalos de confiança por voo (bootstrap) | ✅ `tools/intervalos.py` → `resultados*/intervalos_confianca.json` |
| Calibração conformal e avaliação em 50 voos | ✅ `tools/calibrar.py`, `tools/avaliar.py` |
| Pacote ROS 2 (sim + estimador + avaliador + launch + RViz) | ✅ timestamp `builtin_interfaces/msg/Time` (`self.sim.t`) e `OnProcessExit` (`duracao_s:=120.0`) |
| **Validação ROS 2 (seeds 7, 20 e 43) e vídeo da demo** | ✅ `resultados_ros/`; revalidado em 26/11/2026 no WSL2 (Ubuntu 24.04, Jazzy): 120/120, 119/120 e 120/120 imagens iguais ao offline |
| Mapa REAL (Sentinel-2, duas datas) | ✅ Porto Velho: 50/50 voos localizados; **Vilhena (RO)**: 48/50 e 0 % de falso compromisso; ver [`docs/TESTE_DRONE.md`](docs/TESTE_DRONE.md) |
| Salvaguardas do estimador (`n_reloc`, `raio_max_rastreio`) | ✅ opcionais (padrão = publicado); falso compromisso 1,2 % → 0,2 % no mapa real |
| Estação web (`web/`) com o núcleo real no navegador | ✅ simulação, análise de voo, monitor ao vivo (rosbridge), validação e checklist |
| Operação real (`operacao_real.launch.py`: MAVROS + câmera + CSBL + rosbridge) | 🟡 pronta para a Fase 1 (só observa); falta voo real — [`docs/TESTE_DRONE.md`](docs/TESTE_DRONE.md) |
| Mapa real de GeoTIFF próprio (ex.: ortomosaico do voo de mapeamento) | ⬜ ferramenta pronta (`tools/preparar_mapa_geotiff.py`) |

## 2. Estrutura

Mapa completo, com o papel de cada pasta e as convenções seguidas: [`docs/ESTRUTURA.md`](docs/ESTRUTURA.md).

```
./
├── README.md · LICENSE · CITATION.cff · CHANGELOG.md
├── CLAUDE.md                     regras de validação e tarefas (lido pelo Claude Code)
├── package.json, package-lock.json   só para compilar o CSS da Estação (Tailwind)
├── .github/workflows/            pages.yml (publica web/) · testes.yml (pytest do núcleo)
├── docs/                         documentação
│   ├── ESTRUTURA.md              mapa do repositório
│   ├── TESTE_DRONE.md            validação em mapa real e plano do teste com drone
│   ├── MAPA_IMAGENS.md           origem de cada figura/vídeo (real × sintético)
│   └── historico/                checklists e notas de sessões anteriores
├── artigos/
│   ├── ieee/                     artigo IEEE (IEEEtran): csbl_ieee.tex, figs_ieee.py, fig/
│   └── disciplina/               artigo da disciplina: exp1_kalman.py (Tab. 1), csbl.py (Tab. 2), fig/
├── ros2_ws/src/csbl_ros/         pacote ROS 2 (ament_python, README próprio)
│   ├── csbl_ros/core/            núcleo sem ROS: mapa, câmera, cross-view, grade, conformal, KF6, simulador, estimador
│   ├── csbl_ros/nodes/           sim_node, csbl_node, avaliador_node, mavros_bridge_node
│   ├── launch/, config/, rviz/   demo.launch.py, operacao_real.launch.py, params.yaml, q̂ sintético
│   ├── mapas/                    mapas sintéticos (os Sentinel-2 ficam em mapas_reais/, fora do Git)
│   ├── tools/                    calibrar, avaliar, intervalos, baixar_sentinel2, replay_voo, visualizar_voo, exportar_web…
│   ├── resultados*/              resultados gravados (mapa sintético, mapa real, ROS 2, cenários de PVH)
│   └── test/                     pytest (17 testes)
└── web/                          Estação CSBL (GitHub Pages): index.html, js/, py/ (cópia do núcleo), dados/, demo.html
```

**Como rodar o artigo da disciplina:** `cd artigos/disciplina && pip install -r requirements.txt && python exp1_kalman.py && TWIN=1.0 python csbl.py && python figs.py`
(`csbl.py` regrava `csbl_results_*.json`; compare com `git diff`). Para compilar os PDFs:
`pdflatex -output-directory=build artigo_ieee_csbl_completo.tex` (duas vezes), idem para `secao_porto_velho_csbl.tex`.
**Artigo IEEE:** `python artigos/ieee/figs_ieee.py` (figuras a partir dos resultados gravados) e, em `artigos/ieee/`, `pdflatex -output-directory=build csbl_ieee.tex` (duas vezes).

**Como rodar a demo ROS 2:** ver `ros2_ws/src/csbl_ros/README.md`.

**Estação web:** `web/index.html` roda no navegador **o mesmo núcleo Python** do projeto (Pyodide, com NumPy,
SciPy e OpenCV) sobre imagens Sentinel-2 reais de Porto Velho. A primeira carga leva ~30 s (depois fica em cache).
Abas: **Simulação** (drone sem GNSS, cenários, waypoint, sequestro, GNSS manual, crença/Cₖ/hipóteses, câmera,
critérios de campo e caixa-preta exportável), **Analisar voo** (`replay_web.json` de `tools/replay_voo.py`),
**Ao vivo** (ROS 2 via rosbridge), **Validação** (experimentos + conferência navegador × Python) e **Checklist**.
Localmente:

```bash
cd ros2_ws/src/csbl_ros && python tools/exportar_web.py && cd ../../.. && npm install && npm run build:css && npm run serve
```

e abrir `http://localhost:8000`. `tools/exportar_web.py` precisa dos mapas de `tools/baixar_sentinel2.py`
(fora do Git); a pasta `web/` já versionada tem tudo o que a página usa. No GitHub, o `pages.yml` publica
`web/` a cada push na `main` (já ativado: https://dev-hp.github.io/csbl/). Para o monitor
ao vivo em campo, abra a página localmente: páginas HTTPS não podem abrir `ws://` de outra máquina.

## 3. Modelagem (artigo)

### 3.1 Drone — cinemática 2D em espaço de estados

Estado `x = [px, py, vx, vy]ᵀ`, entrada `u = [ax, ay]ᵀ`, `Δt = 0,1 s` (10 Hz), altitude constante.

```
x(k+1) = A·x(k) + B·u(k) + w(k)

A = | 1 0 Δt 0  |        B = | Δt²/2   0    |
    | 0 1 0  Δt |            | 0     Δt²/2  |
    | 0 0 1  0  |            | Δt      0    |
    | 0 0 0  1  |            | 0       Δt   |
```

Trajetória de teste: `u(t) = [0,5·sin(0,2t); 0,3·cos(0,15t)]` m/s², `x0 = [0; 0; 5; 2]`, 60 s.

### 3.2 Sensores

| Sensor | Modelo | Parâmetros |
|---|---|---|
| IMU (acelerômetro) | `aₘ = a + bₐ + nₐ` | `bₐ = [0,03; −0,02]` m/s², `σₐ = 0,05` m/s², 10 Hz |
| GNSS | `z = H·x + v` | `σ = 2` m, 10 Hz, **indisponível de 20 s a 45 s** |
| Visual (posição) | `z_v = H·x + v_v` (+ outlier) | `σ = 3` m, 1 Hz, 10% de outliers de ±30 m |

`H = [I₂ 0]` seleciona a posição. Viés constante não compensado gera erro quadrático:
`eₚ(t) = ½·bₐ·t²` → 6 m em 20 s para `bₐ = 0,03`.

### 3.3 Filtro de Kalman de 6 estados (viés no estado)

Estado aumentado `x = [px, py, vx, vy, bx, by]ᵀ`. A IMU é usada como entrada já descontando o viés estimado:

```
F = | A  −B |     G = | B |     Q = blkdiag(B·Bᵀ·σₐ², σ_b²·Δt·I₂),  σ_b = 1e−4
    | 0   I |         | 0 |

Predição:  x̂⁻ = F·x̂ + G·aₘ          P⁻ = F·P·Fᵀ + Q
Correção:  K = P⁻Hᵀ(HP⁻Hᵀ + R)⁻¹     x̂ = x̂⁻ + K(z − Hx̂⁻)     P = (I − KH)P⁻
R_GNSS = 4·I,  R_visual = 9·I,  P0 = diag(4, 4, 1, 1, 0,01, 0,01)
```

**Gating:** rejeita a medição visual se `yᵀS⁻¹y > 9,21` (χ² com 2 g.l., 99%), com `y = z − Hx̂⁻` e `S = HP⁻Hᵀ + R`.

### 3.4 CSBL — crença em grade, conjunto conformal e abstenção

O mapa é dividido em células `c` de lado δ. A crença `bₖ(c)` é uma distribuição discreta sobre o mapa.

1. **Predição (movimento relativo / VIO):** `b̄ₖ = deslocar(bₖ₋₁, Δₖ) ∗ N(0, Σₖ)`, deslocamento seguido de borramento gaussiano. Preserva múltiplos modos.
2. **Verossimilhança cross-view:** `ℓₖ(c) = ε + exp(sₖ(c)/τ)`, em que `sₖ(c)` é a similaridade entre a imagem da câmera e o recorte do satélite em `c`, e `ε > 0` impede que um falso match zere a posição verdadeira.
3. **Atualização bayesiana:** `bₖ(c) ∝ ℓₖ(c)·b̄ₖ(c)`.
4. **Conjunto calibrado:** `Cₖ` = menor conjunto de células de maior crença com massa ≥ `q̂ₖ`.
   - **Calibração:** em `n` trajetórias independentes, o escore é `sₖ = Σ_{c: bₖ(c) ≥ bₖ(c*)} bₖ(c)`, ou seja, a massa necessária para incluir a célula verdadeira.
   - **Quantil:** `q̂ₖ = quantil(s, ⌈(n+1)(1−α)⌉/n)`, calculado por instante `k`.
   - **Garantia:** `P(c* ∈ Cₖ) ≥ 1 − α` sobre trajetórias da mesma distribuição.
5. **Decisão:** raio `ρₖ = max_{c∈Cₖ} ‖c − ĉₖ‖`. **Compromete-se** com `ĉₖ = argmax bₖ` se `ρₖ ≤ r`. Caso contrário, **abstém-se** e devolve o conjunto `Cₖ`.

Quando a crença é unimodal e gaussiana, o CSBL se reduz ao filtro de Kalman.

### 3.5 Cenário do Experimento 2 (sintético)

- **Mapa e trajetórias:** mapa de 1 km × 1 km em grade de 10 m. Trajetórias de 60 s a 10 m/s, com início sorteado em uma das duas regiões gêmeas.
- **Regiões gêmeas:** duas regiões de raio 150 m com aparência idêntica, centradas em (250, 300) e (750, 700).
- **Verossimilhança:** gaussiana com σ = 25 m. Nas regiões gêmeas, há um segundo pico com intensidade `TWIN` na região equivalente. 15% de falsos matches.
- **Odometria e crença inicial:** odometria com ruído de 3 m por passo. Crença inicial **uniforme** (relocalização global).
- **Calibração e teste:** 100 trajetórias de calibração e 200 de teste, com α = 0,10 e r = 30 m.

### 3.6 Métricas

`RMSE = √(Σ eₖ²/N)` · **falso compromisso** `FC = Σ 1[compromissoₖ ∧ eₖ > r]/N` ·
**cobertura** `Σ 1[pₖ ∈ Cₖ]/N` · **disponibilidade** `Σ 1[compromissoₖ]/N` ·
**tempo de desambiguação** = primeiro instante com compromisso correto.

---

## 4. Resultados do artigo da disciplina (`artigos/disciplina/`)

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

---

## 5. Parâmetros dos experimentos do artigo

| Símbolo | Valor | Onde |
|---|---|---|
| Δt | 0,1 s | `artigos/disciplina/exp1_kalman.py` |
| janela sem GNSS | 20 s – 45 s | `artigos/disciplina/exp1_kalman.py` (`out`) |
| bₐ, σₐ | [0,03; −0,02], 0,05 | `artigos/disciplina/exp1_kalman.py` |
| σ_GNSS, σ_visual | 2 m, 3 m | `artigos/disciplina/exp1_kalman.py` (`sg`, `sv`) |
| limiar de gating | 9,21 (χ²₂, 99%) | `artigos/disciplina/exp1_kalman.py` |
| célula da grade δ | 10 m | `artigos/disciplina/csbl.py` (`cell`) |
| ε, σ_obs, falsos matches | 0,02, 25 m, 15% | `artigos/disciplina/csbl.py` |
| α, r | 0,10, 30 m | `artigos/disciplina/csbl.py` (`ALPHA`, `R_COMMIT`) |

---

## 6. Demo de relocalização global (ROS 2)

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

**Parágrafo sugerido para a seção experimental do artigo:**
> Para validar a viabilidade embarcada em arquitetura orientada a mensagens, o método CSBL foi implementado como um pacote ROS 2 (`csbl_ros`) operando sobre um mosaico aéreo de $4\text{ km} \times 4\text{ km}$ ($4\text{ m/px}$, grade de $200 \times 200$ células de $20\text{ m}$) com dois bairros residenciais idênticos e *domain gap* radiométrico entre a câmera nadir ($1\text{ Hz}$, FOV $60^\circ$) e o mapa de referência, fundido à odometria inercial/visual a $10\text{ Hz}$ via Filtro de Kalman de 6 estados. Em 50 voos de teste independentes ($6.000$ quadros, após calibração conformal em 100 voos com $\alpha = 0{,}10$ e $r = 60\text{ m}$), o casamento direto *cross-view* Top-1 e o filtro bayesiano MAP pontual apresentaram taxas de falso compromisso de $24{,}6\%$ e $9{,}5\%$, respectivamente (com erros superiores a $3{,}1\text{ km}$ ao sobrevoar regiões gêmeas), ao passo que o CSBL reduziu o falso compromisso para $0{,}4\%$, mantendo cobertura empírica de $95{,}3\%$, disponibilidade de $73{,}3\%$, erro mediano de $5{,}9\text{ m}$ (percentil 95 de $23{,}8\text{ m}$) e localização global bem-sucedida em $100\%$ dos voos (tempo mediano até o primeiro compromisso de $22\text{ s}$).

## Como citar

Use o botão **"Cite this repository"** do GitHub (lê o [`CITATION.cff`](CITATION.cff)) ou:

> H. P. L. de Lima, "CSBL: relocalização global de VANTs sem GNSS com conjuntos conformais sobre imagens de satélite," 2026. [Online]. Disponível: https://github.com/Dev-HP/csbl

## 7. Referências principais

- **Estimação:** Kalman (1960); Thrun, Burgard e Fox (2005), filtro de Bayes em grade.
- **Conformal Prediction:** Angelopoulos e Bates (2021); Gibbs e Candès (2021); Su, Zhou e Luo (2024); Silva, Bernardino e Cruz (2026).
- **Localização de UAV:** Shpagin e Panchenko (2026), NaviLoc; Su et al. (2026), CPFL; Li et al. (2025), GeoVINS; Xu et al. (2024), UAV-VisLoc.
