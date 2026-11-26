# Mapeamento das imagens e vídeos do projeto

Situação em 26/11/2026. Para cada mídia do repositório: de onde vem, que mapa usa e se o que mostra
bate com o que o sistema faz. Regra seguida: **nenhuma figura pode sugerir imagem de satélite real quando
o mapa é sintético, nem citar ferramenta que o projeto não usa.** Os números e trajetórias não foram
alterados; só rótulos e títulos.

Legenda: ✅ compatível · 🔧 corrigida nesta revisão · ℹ️ dado de entrada (não é ilustração)

## Artigo IEEE (`artigos/ieee/fig/`) — geradas por `artigos/ieee/figs_ieee.py`

| Arquivo | Conteúdo | Origem dos dados | Situação |
|---|---|---|---|
| `fig_arquitetura.pdf` | pipeline real do `EstimadorCSBL` | código do núcleo | ✅ nova |
| `fig_mapas.pdf` | pares Sentinel-2 de Porto Velho e Vilhena | `mapas_reais/*/…_rgb.png` | ✅ nova |
| `fig_camera.pdf` | imagem da câmera a 300 m e 120 m e o recorte retificado (23×23 e 9×9 px) | `camera.py` sobre o mapa real | ✅ nova |
| `fig_qhat.pdf` | q̂ₖ calibrado por imagem | `resultados_mapa_real/*/qhat.json` | ✅ nova |
| `fig_falso_compromisso.pdf` | Top-1 × MAP × CSBL com IC 95 % | `intervalos_confianca.json` | ✅ nova |
| `fig_tempo.pdf` | voos comprometidos e falso compromisso no tempo | `avaliacao_por_imagem.csv` | ✅ nova |
| `fig_erro_cdf.pdf` | distribuição do erro (CSBL comprometido × MAP) | `avaliacao_por_imagem.csv` | ✅ nova |
| `fig_voo_*.png` | cópias das figuras de voo abaixo | — | ✅ |

## Artigo da disciplina (`artigos/disciplina/fig/`)

| Arquivo | Problema encontrado | Ação |
|---|---|---|
| `fig1_arquitetura.png` | dizia "CoppeliaSim + ROS 2": o projeto **não usa CoppeliaSim** (o simulador é o duplo integrador em Python, `core/simulador.py`, publicado pelo `sim_node`) | 🔧 texto trocado em `figs.py` e figura regenerada |
| `simulink_modelo.png` | cabeçalho "csbl_kf_gnss_falha.slx ▸ Modelo principal" sugeria um modelo Simulink existente; **não há `.slx`** no projeto | 🔧 cabeçalho agora diz "diagrama ilustrativo (estilo Simulink) de `exp1_kalman.py` · não existe arquivo .slx". Conferido: x₀, P₀, Q, R, gating 9,21 e os valores esperados (1,5 / 3,8 / 4,0 m) batem com `exp1_kalman.py` (rodado de novo: 1,54 / 3,81 / 4,01 m) |
| `fig2_fluxo.png` | — | ✅ descreve o filtro como implementado |
| `fig3_hipoteses.png` | — | ✅ benchmark de regiões gêmeas de `csbl.py` (cenário de brinquedo, rotulado "regiões gêmeas") |
| `fig5_resultados.png` | — | ✅ gerada de `res_CSBL_1.0.npy` (benchmark sintético de `csbl.py`) |

## Pacote ROS (`ros2_ws/src/csbl_ros/`)

| Arquivo | Mapa | Problema | Ação |
|---|---|---|---|
| `resultados_mapa_real/figuras/voo_seed10.png` | Sentinel-2 real, Porto Velho | título não dizia o mapa nem a configuração | 🔧 regenerada com salvaguardas (config. A); título diz "Sentinel-2 real, mapa 31/07/2024, câmera de 27/08/2025" |
| `resultados_mapa_real/figuras_vilhena/voo_seed7.png`, `voo_seed43.png` | Sentinel-2 real, Vilhena | idem | 🔧 regeneradas com salvaguardas e título com a origem |
| `resultados_mapa_real/figuras_vilhena/datas_mapa_camera.png` | Sentinel-2 real | — | ✅ |
| `resultados/voo_seed43.png` | **sintético** (`mapas/sintetico`) | título não dizia que o mapa é sintético | 🔧 regenerada; título "mapa SINTÉTICO: não é imagem de satélite" |
| `resultados_porto_velho/painel_autolocalizacao_pvh.png` | **sintético** (`mapas/porto_velho`, 4 m/px) | subtítulo dizia **"Mosaico Satélite Porto Velho"** | 🔧 subtítulo trocado por "Mosaico SINTÉTICO (PVH)" + faixa vermelha "MAPA SINTÉTICO — não é imagem de satélite" |
| `resultados_porto_velho/voo_porto_velho.png`, `voo_rio_madeira_pvh.png`, `voo_gnss15s_pvh.png` | **sintético** | título "…em Porto Velho, RO" sem dizer que o mapa é procedural | 🔧 faixa "MAPA SINTÉTICO" |
| `resultados_ros/registro_autolocalizacao_pvh.mp4` | **sintético** | mesmo subtítulo "Mosaico Satélite" em todos os quadros | 🔧 subtítulo trocado e faixa em todos os 120 quadros |
| `resultados_ros/demo_porto_velho.mp4`, `demo_rio_madeira_pvh.mp4`, `demo_gnss15s_pvh.mp4` | **sintético** | sem indicação de mapa sintético | 🔧 faixa em todos os quadros |
| `resultados_ros/demo_seed43.mp4` | **sintético** (`mapas/sintetico`) | idem | 🔧 faixa "MAPA SINTÉTICO de teste" |
| `mapas/porto_velho/*.png`, `mapas/sintetico/*.png` | sintéticos | ℹ️ dados de entrada; o README e o `docs/TESTE_DRONE.md` já declaram que são procedurais | — |
| `mapas_reais/*` (local, fora do git) | Sentinel-2 real | ℹ️ | — |

As figuras e vídeos de `resultados_porto_velho/` e os vídeos de `resultados_ros/` vieram prontos (o script
que os desenhou não está no repositório). Por isso foram **rotulados**, não redesenhados:
`tools/rotular_midia_sintetica.py` (idempotente) aplica a faixa e a troca de subtítulo, e os vídeos foram
recodificados em H.264 com os mesmos 120 quadros a 8 fps.

## Estação web (`web/`)

| Arquivo | Situação |
|---|---|
| `web/index.html` (Estação) | ✅ mapa Sentinel-2 real (`web/dados/mapas/pvh_s2/`), núcleo real via Pyodide |
| `web/demo.html` (página antiga) | ✅ já traz o aviso "Demonstração didática… mapa sintético… números não valem como validação" |
| `web/dados/mapas/pvh_s2/*` | ℹ️ recortes Sentinel-2 reais (mapa 2024, câmera 2025 e 2023) |

## Como regenerar

```
python artigos/ieee/figs_ieee.py                                   # figuras do artigo IEEE
cd ros2_ws/src/csbl_ros/tools
python visualizar_voo.py --seed 43                                # sintético
python visualizar_voo.py --seed 10 --mapa ../mapas_reais/pvh_s2_seca2024_seca2025 \
    --qhat ../resultados_mapa_real/A_seca_300m_salvaguardas/qhat.json \
    --est n_reloc=3 raio_max_rastreio=180 --saida ../resultados_mapa_real/figuras
python rotular_midia_sintetica.py                                 # rótulos das mídias antigas
```
