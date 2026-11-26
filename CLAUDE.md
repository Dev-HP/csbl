# Instruções para o Claude Code — finalizar o projeto CSBL

Leia primeiro `README.md` (raiz), `docs/ESTRUTURA.md` e `ros2_ws/src/csbl_ros/README.md`.

## Contexto
- `artigos/disciplina/`: experimentos do artigo da disciplina (Tabelas 1 e 2). **Não alterar os resultados.**
- `ros2_ws/src/csbl_ros/`: pacote ROS 2 da demo de relocalização global por imagem de satélite.
  - `csbl_ros/core/`: toda a lógica, sem ROS (testada com pytest).
  - `csbl_ros/nodes/`: só conversão de mensagens (`sim_node.py` usa `tempo_msg(self.sim.t)` -> `builtin_interfaces/msg/Time`).
  - `launch/demo.launch.py`: inclui `duracao_s:=120.0` e `OnProcessExit` ligado ao `sim_node` para encerrar e salvar o resumo JSON automaticamente.
  - `resultados_ros/`: contém `demo_seed43.mp4`, `voo_seed{7,20,43}.csv`, `resumo_seed{7,20,43}.json` e `comparacao_ros_vs_offline.json`.

## Regras
- O estimador (`csbl_node`, `core/estimador.py`) nunca pode ler `/ground_truth`; só o avaliador lê.
- Mantenha a interface `likelihood(patch) -> array (G_lin, G_col)` para depois trocar NCC por descritores aprendidos.
- Qualquer mudança no núcleo exige rodar de novo `pytest`, `tools/calibrar.py` e `tools/avaliar.py`, e atualizar as tabelas do README e de `docs/` com os novos números (nunca inventar números).
- Comentários e mensagens em português.

## Tarefas Concluídas e Verificadas
1. ✅ **Ambiente e Dependências:** `package.xml` atualizado com `builtin_interfaces`.
2. ✅ **Testes:** `pytest -q` com 17/17 no Windows; no WSL 16 + 1 pulado (o teste JS precisa do Node).
3. ✅ **Build:** `colcon build --symlink-install` validado sem erros (26/11/2026, WSL2 Ubuntu 24.04, ROS 2 Jazzy, em `~/csbl_ws` com link para o pacote).
4. ✅ **Execução (`demo.launch.py`):** `/csbl/pose` a 10,00 Hz, `/csbl/estado` a 1,00 Hz e transição `PROCURANDO` -> `AMBIGUO` -> `LOCALIZADO` em `t = 51,0 s` (seed 43).
5. ✅ **RViz:** todos os 8 displays de `rviz/csbl.rviz` verificados (incluindo QoS `Transient Local` em `/mapa/satelite`).
6. ✅ **Vídeo da demo:** `resultados_ros/demo_seed43.mp4` gerado a partir dos 120 quadros da `seed=43`.
7. ✅ **Mais voos via ROS:** seeds 7 (`t_loc = 69,0 s`), 20 (`t_loc = 44,0 s`) e 43 (`t_loc = 51,0 s`) executadas e confrontadas com `resultados/avaliacao_por_imagem.csv` (`0,0%` de falso compromisso e `100%` de concordância de compromisso).
8. ✅ **Documentação:** `README.md` (raiz) e `ros2_ws/src/csbl_ros/README.md` atualizados com os números medidos e seção redigida para o artigo.
9. ✅ **Mapa real:** Sentinel-2 de Porto Velho (`tools/baixar_sentinel2.py`); experimentos base e A–E em `resultados_mapa_real/` (ver `docs/TESTE_DRONE.md`).
10. ✅ **Salvaguardas:** `ParamsEst.n_reloc` e `raio_max_rastreio` (desligadas por padrão = resultados publicados).
11. ✅ **ROS revalidado:** temporizadores em relógio monotônico, avaliador com verdade do mesmo instante, encerramento limpo no Jazzy; seeds 7/20/43 = offline.
12. ✅ **Estação web:** `web/` roda o núcleo via Pyodide; cópia do núcleo em `web/py` conferida por `test/test_web.py` (regerar com `tools/exportar_web.py` após mudar o núcleo).
13. ✅ **Mapeamento de imagens:** `docs/MAPA_IMAGENS.md`; mídias em mapa sintético rotuladas (`tools/rotular_midia_sintetica.py`), títulos das figuras de voo dizem a origem do mapa (`tools/visualizar_voo.py`).
14. 🟡 **Artigo IEEE (rascunho):** `artigos/ieee/csbl_ieee.tex` (IEEEtran); figuras por `artigos/ieee/figs_ieee.py` a partir dos resultados gravados.

## Pendente (depende de campo)
- Voo real da Fase 1 (`docs/TESTE_DRONE.md`): gravar, reprocessar com `tools/replay_voo.py`, calibrar q̂ com voos reais.
- (Publicado em https://github.com/Dev-HP/csbl; página em https://dev-hp.github.io/csbl/.)
