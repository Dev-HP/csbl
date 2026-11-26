# CSBL — relocalização de drones sem GNSS por imagem de satélite

[![Testes](https://github.com/Dev-HP/csbl/actions/workflows/testes.yml/badge.svg)](https://github.com/Dev-HP/csbl/actions/workflows/testes.yml)
[![Estação web](https://github.com/Dev-HP/csbl/actions/workflows/pages.yml/badge.svg)](https://dev-hp.github.io/csbl/)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

**Conformal Set-Based Localization.** Sem GNSS, o drone compara a câmera apontada para baixo com um mapa de
satélite e soma o próprio movimento (IMU e odometria visual). Em vez de sempre dar um palpite, ele mantém um
**conjunto de posições possíveis** com massa calibrada por *conformal prediction* e só **declara a posição**
quando esse conjunto fica pequeno; antes disso, informa que ainda não sabe.

**Estação web:** https://dev-hp.github.io/csbl/ · **Artigo (rascunho IEEE):** [`artigos/ieee/csbl_ieee.pdf`](artigos/ieee/csbl_ieee.pdf)

Projeto de pesquisa do IFRO, Campus Porto Velho Calama — Hélio Paulo Leite de Lima.

![Voo sem GNSS em Porto Velho sobre imagem Sentinel-2 real](ros2_ws/src/csbl_ros/resultados_mapa_real/figuras/voo_seed10.png)

## Resultados em imagem de satélite real

Mapa e câmera são imagens Sentinel-2 de **datas diferentes**. Cada linha vem de 50 voos de teste de 120 s a
300 m, com o conjunto calibrado em 100 voos e as salvaguardas ligadas. Os intervalos de 95 % vêm de bootstrap por voo.

| Cidade | Falso compromisso CSBL | Falso compromisso MAP | Voos localizados | Tempo mediano | Erro mediano |
|---|---|---|---|---|---|
| Porto Velho (seca) | **0,2 %** [0,0–0,7] | 6,9 % | 50/50 | 7 s | 5,0 m |
| Porto Velho (chuva) | **0,4 %** [0,0–1,2] | 11,1 % | 50/50 | 7 s | 5,7 m |
| Vilhena | **0,0 %** [0,0–0,0] | 8,5 % | 48/50 | 7 s | 3,3 m |

*Falso compromisso* é a fração de imagens em que o sistema afirma estar localizado e erra por mais de 60 m.
Os 2 voos não localizados em Vilhena passaram sobre talhões uniformes, onde o CSBL se absteve.
Detalhes, a 120 m e com α = 0,02, estão em [`docs/TESTE_DRONE.md`](docs/TESTE_DRONE.md).

## Estado

| Parte | Situação |
|---|---|
| Núcleo do estimador (Python, sem ROS) | ✅ 17 testes automatizados |
| Validação em mapa real (Sentinel-2, 2 cidades) | ✅ [`docs/TESTE_DRONE.md`](docs/TESTE_DRONE.md) |
| Pacote ROS 2 (Jazzy): simulação, estimador, avaliador, RViz | ✅ igual ao processamento offline em 359 de 360 imagens |
| Estação web com o núcleo real no navegador | ✅ https://dev-hp.github.io/csbl/ |
| Operação com drone (MAVROS + câmera + CSBL + rosbridge) | 🟡 pronta para a Fase 1 (só observa); **falta o voo real** |
| Artigo IEEE | 🟡 rascunho em [`artigos/ieee/`](artigos/ieee/) |

**Limitação principal:** ainda não houve voo real. Nos experimentos, a câmera é simulada a partir de outra data do
satélite (10 m/px), e não de uma câmera de drone.

## Como usar

**No navegador:** abra a [Estação](https://dev-hp.github.io/csbl/). Ela roda o mesmo núcleo Python via Pyodide;
a primeira carga leva cerca de 30 s.

**Núcleo e experimentos (Python 3.10+):**

```bash
cd ros2_ws/src/csbl_ros
pip install -r requirements.txt
python -m pytest -q                                   # 17 testes
python tools/baixar_sentinel2.py --centro -8.762 -63.885 --tile 20LLR \
    --ref 2024-07-31 --cam 2025-08-27 --saida mapas_reais/pvh_s2_seca2024_seca2025
python tools/calibrar.py --mapa mapas_reais/pvh_s2_seca2024_seca2025 --saida qhat.json
python tools/avaliar.py  --mapa mapas_reais/pvh_s2_seca2024_seca2025 --qhat qhat.json \
    --est n_reloc=3 raio_max_rastreio=180
```

**ROS 2:** `colcon build` e `ros2 launch csbl_ros demo.launch.py` (simulação) ou `operacao_real.launch.py`
(drone). Veja o [README do pacote](ros2_ws/src/csbl_ros/README.md).

**Estação local:** `npm install && npm run build:css && npm run serve`, depois abra http://localhost:8000.

## Estrutura

```
├── artigos/      ieee/ (artigo IEEE) · disciplina/ (artigo da disciplina, resultados congelados)
├── docs/         TESTE_DRONE · RESULTADOS · MODELAGEM · MAPA_IMAGENS · ESTRUTURA · historico/
├── ros2_ws/src/csbl_ros/   núcleo (core/), nós ROS 2, launch, ferramentas, testes e resultados
└── web/          Estação CSBL publicada no GitHub Pages
```

O mapa completo e as convenções estão em [`docs/ESTRUTURA.md`](docs/ESTRUTURA.md).

## Documentação

| Documento | Conteúdo |
|---|---|
| [TESTE_DRONE.md](docs/TESTE_DRONE.md) | validação em mapa real e plano do teste com drone, em fases |
| [RESULTADOS.md](docs/RESULTADOS.md) | artigo da disciplina e demo ROS 2 no mapa sintético |
| [MODELAGEM.md](docs/MODELAGEM.md) | modelo do drone, KF6, filtro em grade e calibração conformal |
| [MAPA_IMAGENS.md](docs/MAPA_IMAGENS.md) | origem de cada figura e vídeo (real ou sintético) |
| [CHANGELOG.md](CHANGELOG.md) | histórico de mudanças |

## Como citar

Use o botão **"Cite this repository"** do GitHub, que lê o [`CITATION.cff`](CITATION.cff), ou cite assim:

> H. P. L. de Lima, "CSBL: relocalização global de VANTs sem GNSS com conjuntos conformais sobre imagens de satélite," 2026. Disponível em: https://github.com/Dev-HP/csbl

## Licença e dados

Código sob licença [MIT](LICENSE). As imagens de satélite contêm dados Copernicus Sentinel modificados (2023–2025),
obtidos via AWS Open Data e Earth Search.
