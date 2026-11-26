# Estrutura do repositório

Mapa de pastas do CSBL, o papel de cada uma e as regras que mantêm o repositório limpo.
Situação em 26/11/2026.

## Convenções seguidas

- **Raiz só com metadados e configuração.** Ficam na raiz README, LICENSE, CITATION.cff e CHANGELOG
  (nomes em maiúsculas, como é costume), mais a configuração de ferramentas (`package.json`, `.gitignore`,
  `.gitattributes`, `.github/`). O `CLAUDE.md` também fica, porque o Claude Code o lê da raiz.
  Toda a documentação vai para `docs/` [1][2][3].
- **Código, documentação, artigos e resultados separados** em pastas próprias, para a raiz não acumular arquivos soltos [1][2].
- **Citação:** `CITATION.cff` na raiz ativa o botão "Cite this repository" do GitHub [4].
- **Pacote ROS 2 no layout `ament_python`:** workspace com `src/`, pacote com `package.xml`, `setup.py`/`setup.cfg`,
  `resource/` e a pasta Python homônima. `build/`, `install/` e `log/` são gerados pelo colcon e ficam fora do Git [5].
  A lógica fica separada dos nós: `core/` sem ROS e `nodes/` só com conversão de mensagens.
- **Nada que se recria fica versionado:** downloads do Sentinel-2, voos gravados, `build/` do LaTeX, `node_modules/`
  e caches estão no `.gitignore` e podem ser refeitos com as ferramentas.
- **Toda mídia diz de onde vem:** figura ou vídeo feito em mapa sintético traz o rótulo "MAPA SINTÉTICO"
  (ver [MAPA_IMAGENS.md](MAPA_IMAGENS.md)).

## Árvore

```
./
├── README.md                 página de entrada: o que é, resultados, estado, como usar
├── LICENSE                   MIT
├── CITATION.cff              metadados de citação (GitHub: "Cite this repository")
├── CHANGELOG.md              histórico de mudanças
├── CLAUDE.md                 regras de validação e tarefas (Claude Code)
├── package.json(-lock)       Tailwind, só para compilar o CSS da Estação (npm run build:css)
├── .github/workflows/
│   ├── pages.yml             compila o CSS e publica web/ no GitHub Pages (push que mexe em web/)
│   └── testes.yml            pytest do núcleo e da parte web, sem ROS (todo push)
│
├── docs/
│   ├── ESTRUTURA.md          este arquivo
│   ├── TESTE_DRONE.md        validação em mapa real (Porto Velho, Vilhena) e plano do teste com drone
│   ├── RESULTADOS.md         artigo da disciplina e demo ROS 2 no mapa sintético
│   ├── MODELAGEM.md          modelo do drone, KF6, filtro em grade e calibração conformal
│   ├── MAPA_IMAGENS.md       origem de cada figura e vídeo (real × sintético)
│   └── historico/            FINALIZACAO.md, RETOMAR.md, PROMPT_CLAUDE_CODE.md (registro das sessões)
│
├── artigos/
│   ├── ieee/                 artigo IEEE (IEEEtran)
│   │   ├── csbl_ieee.tex, csbl_ieee.pdf
│   │   ├── figs_ieee.py      gera fig/ a partir dos resultados gravados (não recalibra nada)
│   │   └── fig/              figuras + numeros_auxiliares.json + tempo_processamento.json
│   └── disciplina/           artigo da disciplina (modelagem) — resultados congelados
│       ├── exp1_kalman.py    Tabela 1 (KF com falha do GNSS)
│       ├── csbl.py           Tabela 2 (protótipo de regiões gêmeas)
│       ├── figs.py, diagrama_simulink.py, fig/
│       └── *.tex, csbl_results_*.json
│
├── ros2_ws/src/csbl_ros/     pacote ROS 2 (ament_python) — README próprio
│   ├── package.xml, setup.py, setup.cfg, resource/, pytest.ini, requirements.txt
│   ├── csbl_ros/core/        núcleo sem ROS: mapa, câmera, crossview (NCC), grid, conformal, kf, simulador, estimador
│   ├── csbl_ros/nodes/       sim_node, csbl_node, avaliador_node, mavros_bridge_node, ros_util
│   ├── launch/               demo.launch.py (simulação), operacao_real.launch.py (Fase 1 com drone)
│   ├── config/               params.yaml e tabelas q̂ dos mapas sintéticos
│   ├── rviz/                 csbl.rviz
│   ├── mapas/                mapas SINTÉTICOS (sintetico/, porto_velho/)
│   ├── mapas_reais/          (fora do Git) recortes Sentinel-2 baixados por tools/baixar_sentinel2.py
│   ├── tools/                scripts de linha de comando (calibrar, avaliar, intervalos, baixar_sentinel2,
│   │                         replay_voo, visualizar_voo, exportar_web, rotular_midia_sintetica, ...)
│   ├── test/                 pytest (17 testes)
│   ├── resultados/           50 voos no mapa sintético
│   ├── resultados_mapa_real/ Sentinel-2: Porto Velho (base, A–E) e Vilhena, com IC 95 % e figuras
│   ├── resultados_porto_velho/ cenários II e III no mapa sintético "Porto Velho"
│   └── resultados_ros/       execuções via ROS 2 (CSVs, resumos, comparação com offline, vídeos)
│
└── web/                      Estação CSBL (GitHub Pages)
    ├── index.html            Estação (simulação, analisar voo, ao vivo, validação, checklist)
    ├── demo.html             página antiga, rotulada como demonstração didática
    ├── js/                   app.js, worker.js (Pyodide), metricas.js
    ├── py/                   sessao.py + cópia do núcleo (gerada por tools/exportar_web.py; conferida em test_web.py)
    ├── dados/                mapa Sentinel-2 de Porto Velho, tabelas q̂, configurações, exemplo de replay
    ├── src/tailwind.css → assets/tailwind.css (compilado)
    └── tailwind.config.js, .nojekyll
```

## Arquivos locais que não vão para o GitHub

Ignorados pelo `.gitignore` e recriáveis: `node_modules/`, `.cache/`, `artigos/*/build/`, `ros2_ws/build|install|log/`,
`ros2_ws/src/csbl_ros/mapas_reais/`, `voos/`, `resultados_replay/`, `*.zip` e PDFs pessoais soltos na raiz (`/*.pdf`).

## Regras para manter limpo

1. Documento novo vai para `docs/`; resultado novo vai para a pasta `resultados*/` do experimento, com o JSON das métricas.
2. Figura nova se gera por script versionado; o título ou a legenda dizem o mapa (real ou sintético) e a configuração.
3. Mudou o núcleo: `pytest`, `tools/calibrar.py`, `tools/avaliar.py`, `tools/exportar_web.py` e atualização das tabelas (ver `CLAUDE.md`).
4. Nada de arquivos gerados, dados baixados ou credenciais no Git.

## Referências

1. The Turing Way, "Project repository" — https://book.the-turing-way.org/project-design/pd-overview/project-repo/project-repo-advanced
2. TU Delft DCC, "Project structure" — https://tu-delft-dcc.github.io/docs/software/development_workflow/project_structure.html
3. GitHub Docs, "Creating a default community health file" — https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file
4. Oxford OpenWIN, "What to include in your repository" — https://open.oxcin.ox.ac.uk/pages/open-science/community/Open-WIN-Community/gitlab/repo-include/
5. ROS 2 Docs, "Creating your first ROS 2 package" — https://docs.ros.org/en/kilted/Tutorials/Beginner-Client-Libraries/Creating-Your-First-ROS2-Package.html
