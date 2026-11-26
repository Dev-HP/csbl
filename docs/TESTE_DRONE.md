# CSBL — validação em mapa real e plano de teste com drone

Situação em 26/11/2026. Este documento separa o que **já foi validado**, o que **ainda é simulação** e o
que falta para um teste de campo.

## 1. Estação web (`web/index.html`)

A página antiga (hoje `web/demo.html`, rotulada como demonstração) prometia coisas que não fazia: satélite só
decorativo, webcam que não chegava ao estimador e foto que "localizava" movendo o drone verdadeiro.
A Estação atual roda **o mesmo núcleo Python do projeto** no navegador (Pyodide) sobre imagens reais de
Porto Velho e foi conferida assim:

| Aba | O que faz | Verificação |
|---|---|---|
| Simulação | drone simulado sem GNSS sobre Sentinel-2 real; cenários, waypoint, sequestro, GNSS manual, reinício da crença, crença/Cₖ/hipóteses, câmera, gráficos, critérios e caixa-preta | rio → AMBÍGUO e localização ao entrar na cidade (t = 64 s); sequestro → falso compromisso registrado e recuperação |
| Validação | tabela dos experimentos e botão "Conferir 3 voos" | navegador = Python nativo nas sementes 3, 7 e 10 (inclusive a falha da 10) |
| Analisar voo | lê `replay_web.json` de `tools/replay_voo.py` e dá o veredito | métricas recalculadas em JS = resumo do Python |
| Ao vivo | assina `/csbl/estado`, `/csbl/crenca` e a verdade via rosbridge | com ROS 2 Jazzy real: erro por instante idêntico ao do `avaliador_node` |
| Checklist | lista do teste de campo (salva no navegador) | — |

Limitação: a câmera da simulação é uma **outra data do Sentinel-2 (10 m/px)**, não uma câmera de drone.

## 2. Validação em mapa real (Sentinel-2, Porto Velho)

`tools/baixar_sentinel2.py` monta um mapa real com duas datas do mesmo tile (20LLR, 10 m/px, 8×8 km,
canto SW −8,79805, −63,92154): a data de referência é o "mapa de satélite"; a outra data é o que a câmera vê.

| Par | Referência | Câmera | Diferença |
|---|---|---|---|
| `pvh_s2_seca2024_seca2025` | 31/07/2024 | 27/08/2025 | mesma estação, um ano depois |
| `pvh_s2_seca2024_chuva2023` | 31/07/2024 | 16/11/2023 | outra estação, com nuvens e sombras |

**Resultados** (calibração em 100 voos, avaliação em 50 voos novos de 120 s; IC 95 % por bootstrap de voos;
`resultados_mapa_real/`):

| Exp. | Câmera | Altura | α | Salvaguardas | Falso compr. CSBL | MAP | Disponib. | Cobertura | Localizados · t mediano | Erro med. |
|---|---|---|---|---|---|---|---|---|---|---|
| base | ago/2025 | 300 m | 0,10 | não | 1,2 % [0,2–2,7] | 6,9 % | 90,0 % | 94,4 % | 50/50 · 7 s | 5,0 m |
| base | nov/2023 | 300 m | 0,10 | não | 2,4 % [0,6–4,6] | 11,1 % | 87,0 % | 92,0 % | 50/50 · 7 s | 5,9 m |
| A | ago/2025 | 300 m | 0,10 | sim | **0,2 %** | 6,9 % | 88,5 % | 94,4 % | 50/50 · 7 s | 5,0 m |
| B | nov/2023 | 300 m | 0,10 | sim | **0,4 %** | 11,1 % | 83,1 % | 92,0 % | 50/50 · 7 s | 5,7 m |
| C | ago/2025 | **120 m** | 0,10 | sim | 0,6 % | 18,4 % | 66,3 % | 92,0 % | 46/50 · 24,5 s | 5,4 m |
| D | ago/2025 | 300 m | **0,02** | sim | 0 % | 6,9 % | **0 %** | 99,5 % | 0/50 | — |
| E | nov/2023 | 300 m | **0,02** | sim | 0 % | 11,1 % | **0 %** | 99,2 % | 0/50 | — |

Salvaguardas = `n_reloc = 3` (saltar para longe do KF exige 3 imagens) e `raio_max_rastreio = 180 m`
(RASTREANDO só com conjunto pequeno). Sem elas, um falso compromisso dura até 30 s a 1–6 km do lugar certo.

Leituras:
* O CSBL funciona em imagem real: localiza todos os voos em ~7 s a 300 m, com erro mediano de 5–6 m.
* O falso compromisso que sobra vem do **primeiro** compromisso (ex.: semente 10, a ~3,6 km).
* α = 0,02 com 100 voos de calibração deixa o conjunto grande demais: o CSBL **nunca** se compromete.
  Reduzir o risco exige mais voos de calibração ou um casamento de imagens mais forte, não só α menor.
* A 120 m (limite legal geral), uma imagem sozinha quase não identifica o lugar (Top-1 erra 78 %); a fusão
  temporal ainda localiza 46/50 voos, mais devagar.

## 2b. Segunda cidade: Vilhena (RO) — generalização

Para ver se o método vale fora de Porto Velho, o mesmo protocolo foi repetido em **Vilhena (RO)**: malha
urbana cortada pela BR-364 e cercada de **talhões agrícolas grandes e uniformes**, sem rio grande. Mapa de
10/07/2024 e câmera de 25/07/2025 (tile 20LRL, 8×8 km, canto SW −12,77147, −60,17148). Entre as datas, 6 % dos
blocos de 250 m mudaram muito (lavouras colhidas/plantadas), contra 2 % em Porto Velho.

| Vilhena, 300 m, α = 0,10 | Falso compr. CSBL | MAP | Top-1 | Disponib. | Cobertura | Localizados · t mediano | Erro med. (p95) |
|---|---|---|---|---|---|---|---|
| sem salvaguardas | **0,0 %** | 8,5 % | 12,4 % | 77,9 % | 94,2 % | 48/50 · 7 s | 3,4 m (8,7 m) |
| com salvaguardas | **0,0 %** [0,0–0,0] | 8,5 % [3,5–14,4] | 12,4 % [7,2–18,7] | 75,3 % [66,5–83,4] | 94,2 % [89,3–98,2] | 48/50 · 7 s | 3,3 m (8,3 m) |

Leituras (`resultados_mapa_real/vilhena_*`, figuras em `resultados_mapa_real/figuras_vilhena/`):
* Generaliza: localiza em ~7 s com erro mediano de ~3 m, e **nenhuma** imagem comprometida em lugar errado.
* Os 2 voos não localizados (sementes 13 e 43) passaram o tempo todo sobre talhões uniformes (textura média
  5,0 e 12,7 contra 15,7 do mapa): o CSBL ficou em PROCURANDO/AMBÍGUO, como deve, enquanto o MAP errava 0,4–2 km.
* O q̂ chegou a ≥ 0,9999 em 49 instantes: em ~10 % dos voos de calibração o drone ainda estava "perdido"
  ali, e o método alarga o conjunto para manter a garantia — custo em disponibilidade, não em segurança.
* Limite do método: em áreas grandes e homogêneas (lavoura, água, mata), uma câmera a 300 m não tem o que casar.

## 3. Teste de reprocessamento (replay) — pronto

`tools/replay_voo.py` reprocessa um voo gravado (imagens + telemetria) e compara com o GNSS gravado.
`tools/exportar_voo_simulado.py` gera um voo no mesmo formato a partir do simulador. Verificado: o replay da
seed 7 reproduz exatamente o resultado publicado (t_loc 69 s, 0 % de falso compromisso, erro mediano 5,25 m).
O `replay_web.json` gerado abre direto na aba "Analisar voo" da Estação.

## 3b. ROS 2 validado nesta máquina (WSL2, Ubuntu 24.04, Jazzy)

* `colcon build` sem erros; 16 testes aprovados e 1 pulado (o de JavaScript precisa do Node, instalado só no Windows, onde passa) com as bibliotecas do Ubuntu (NumPy 1.26, SciPy 1.11, OpenCV 4.6).
* `demo.launch.py` a 3×: `/csbl/pose` 30,0 Hz e `/csbl/estado` 3,0 Hz; sementes 7, 20 e 43 iguais ao offline
  imagem a imagem (120/120, 119/120, 120/120; `resultados_ros/comparacao_ros_vs_offline_wsl_jazzy.json`).
* Corrigido no caminho: temporizadores no relógio do sistema congelavam quando a hora do WSL era ajustada
  (agora relógio monotônico, o que também protege o computador de bordo); o avaliador comparava a estimativa
  com a verdade mais recente em vez da verdade do mesmo instante; nós encerravam com erro no Jazzy.
* `rosbridge` e `MAVROS` instalados; `operacao_real.launch.py` sobe MAVROS (`fcu_url`), ponte, câmera,
  estimador com salvaguardas e rosbridge.

## 4. Plano de teste com drone (em fases, do mais seguro ao mais arriscado)

### Fase 1 — Gravar e reprocessar (o drone NÃO usa o CSBL)
O drone voa normalmente com GNSS; o CSBL roda depois, no computador, e o GNSS gravado é a verdade.

**O que gravar** (formato exato em `tools/replay_voo.py`; exemplo gerado por `tools/exportar_voo_simulado.py`):

| Dado | Taxa | Observação |
|---|---|---|
| Imagem da câmera, **apontada para baixo** (gimbal −90°) | ≥ 1 Hz | com carimbo de tempo no mesmo relógio da telemetria |
| Rumo (yaw) | ≥ 10 Hz | ENU: radianos a partir do leste, anti-horário |
| Aceleração horizontal em ENU (sem gravidade) | ≥ 10 Hz | da controladora (atitude + acelerômetro) |
| Odometria relativa (fluxo óptico ou VIO) | ≥ 10 Hz | **não pode vir do GNSS**, senão a verdade vaza para o estimador |
| Altura sobre o solo | ≥ 1 Hz | telêmetro (ideal) ou barômetro − altitude do terreno |
| GNSS (lat/lon) | ≥ 1 Hz | só para avaliação |
| Calibração da câmera (`camera.json`) | uma vez | FOV do lado menor e, se possível, K e D do OpenCV |

**Plataforma sugerida:** PX4 ou ArduPilot com computador de bordo (Raspberry Pi 5 / Jetson) rodando ROS 2 +
MAVROS e `ros2 bag record`; fluxo óptico (ex.: sensor de fluxo + telêmetro) para a odometria. Drones fechados
(ex.: DJI) não expõem odometria independente do GNSS; servem para testar só o casamento de imagens, desde
que isso seja declarado.

### Fase 2 — Mapa de referência compatível com a altitude legal
No Brasil, o limite geral é 120 m acima do solo (voo acima disso exige autorização específica do DECEA).
A 120 m, a câmera cobre ~140 m de chão: com Sentinel-2 (10 m/px), isso dá um recorte de ~9×9 pixels,
pouco para casar imagens (ver a Seção 2). Opções:

1. **Ortomosaico próprio** (recomendado): um voo de mapeamento com GNSS sobre a área de teste
   (ex.: 1×1 km no entorno do IFRO Calama), processado no OpenDroneMap (gratuito), reduzido para 0,5–1 m/px
   e convertido com `tools/preparar_mapa_geotiff.py --ref orto.tif --res 1`. O voo de teste é feito **em outro
   dia**, para haver diferença real entre mapa e câmera.
2. Ortofotos oficiais (prefeitura/estado), se a licença permitir.
3. Sentinel-2 só serve com altitude ≥ 300 m (com autorização).

Com mapa de 1 m/px, ajuste `celula_m` (múltiplo de `res_m`, ex.: 5 m) e recalibre.

### Fase 3 — Calibração conformal com dados reais
O q̂ calibrado em simulação **não tem garantia** para a câmera real. A garantia exige calibrar com voos
reais da mesma distribuição: grave ≥ 20–30 trechos de calibração (com GNSS), calcule os escores e o q̂,
e só então avalie em voos **diferentes** dos de calibração.

### Fase 4 — Malha fechada (o drone usa o CSBL)
Somente depois de a Fase 1 atingir os critérios abaixo em voos reais: enviar a estimativa à controladora
(`/mavros/vision_pose/pose`, ainda não implementado), com piloto de segurança, cerca virtual (geofence) e
GNSS ativo como reserva.

**Critérios para avançar** (por voo, com IC 95 % por bootstrap de voos): falso compromisso ≤ 1 %,
erro mediano comprometido ≤ 10 m, disponibilidade ≥ 50 %, nenhuma localização comprometida com erro > r.

### Exigências legais e de segurança
Cadastro do drone (ANAC/SISANT), solicitação de acesso ao espaço aéreo (DECEA/SARPAS), voo em linha de
visada, piloto habilitado, seguro quando exigido. Atenção ao Aeroporto de Porto Velho (SBPV), ao norte
da área do mapa: confirme as restrições no SARPAS antes de planejar.
