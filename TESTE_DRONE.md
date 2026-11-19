# CSBL — validação em mapa real e plano de teste com drone

Situação em 18/11/2026. Este documento separa o que **já foi validado**, o que **ainda é simulação** e o
que falta para um teste de campo.

## 1. O que a página web (GCS) faz de verdade

A página `web/index.html` é uma **demonstração didática**, não uma estação de solo funcional:

| Botão / promessa | O que o código faz |
|---|---|
| "Satélite Real (Esri)" | Desenha a imagem Esri com 32 % de opacidade **só como fundo**. O casamento usa um mapa procedural de 250×250 px. |
| "Usar Câmera Real" | Mostra o vídeo da webcam no painel, mas o estimador continua lendo a câmera **simulada**. |
| "Testar Foto Aérea" | Compara a foto com o mapa procedural por 9 números e **move o drone verdadeiro** para a célula escolhida; qualquer foto "localiza". |
| Ambiguidade no rio/mata | É **modelada pelo simulador a partir da posição verdadeira** (`inRiver`/`inForest` usam `state.x`) e injetada como ruído nos escores. Em simulação isso é aceitável, mas não surge da imagem. |
| Garantia conformal | Usa o q̂ do Python com outro modelo de verossimilhança (descritor de 9 valores, células de 40 m): sem garantia. |

**Conclusão:** a página não deve ser apresentada como operação real. O que funciona de verdade é o
**núcleo Python** (`ros2_ws/src/csbl_ros/csbl_ros/core`) e as ferramentas abaixo.

## 2. Validação em mapa real (Sentinel-2, Porto Velho)

`tools/baixar_sentinel2.py` monta um mapa real com duas datas do mesmo tile (20LLR, 10 m/px, 8×8 km,
canto SW −8,79805, −63,92154): a data de referência é o "mapa de satélite"; a outra data é o que a câmera vê.

| Par | Referência | Câmera | Diferença |
|---|---|---|---|
| `pvh_s2_seca2024_seca2025` | 31/07/2024 | 27/08/2025 | mesma estação, um ano depois |
| `pvh_s2_seca2024_chuva2023` | 31/07/2024 | 16/11/2023 | outra estação, com nuvens e sombras |

RESULTADOS_MAPA_REAL

## 3. Teste de reprocessamento (replay) — pronto

`tools/replay_voo.py` reprocessa um voo gravado (imagens + telemetria) e compara com o GNSS gravado.
`tools/exportar_voo_simulado.py` gera um voo no mesmo formato a partir do simulador. Verificado: o replay da
seed 7 reproduz exatamente o resultado publicado (t_loc 69 s, 0 % de falso compromisso, erro mediano 5,25 m).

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
