# Instruções para o Claude Code — finalizar o projeto CSBL

Leia primeiro `README.md` (raiz) e `ros2_ws/src/csbl_ros/README.md`.

## Contexto
- `artigo/`: experimentos do artigo (Tabelas 1 e 2). **Não alterar os resultados.**
- `ros2_ws/src/csbl_ros/`: pacote ROS 2 da demo de relocalização global por imagem de satélite.
  - `csbl_ros/core/`: toda a lógica, sem ROS (testada com pytest).
  - `csbl_ros/nodes/`: só conversão de mensagens (`sim_node.py` usa `tempo_msg(self.sim.t)` -> `builtin_interfaces/msg/Time`).
  - `launch/demo.launch.py`: inclui `duracao_s:=120.0` e `OnProcessExit` ligado ao `sim_node` para encerrar e salvar o resumo JSON automaticamente.
  - `resultados_ros/`: contém `demo_seed43.mp4`, `voo_seed{7,20,43}.csv`, `resumo_seed{7,20,43}.json` e `comparacao_ros_vs_offline.json`.

## Regras
- O estimador (`csbl_node`, `core/estimador.py`) nunca pode ler `/ground_truth`; só o avaliador lê.
- Mantenha a interface `likelihood(patch) -> array (G_lin, G_col)` para depois trocar NCC por descritores aprendidos.
- Qualquer mudança no núcleo exige rodar de novo `pytest`, `tools/calibrar.py` e `tools/avaliar.py`, e atualizar as tabelas dos READMEs com os novos números (nunca inventar números).
- Comentários e mensagens em português.

## Tarefas Concluídas e Verificadas
1. ✅ **Ambiente e Dependências:** `package.xml` atualizado com `builtin_interfaces`.
2. ✅ **Testes do núcleo:** `pytest -q` com 13/13 testes passando (inclui regressão da seed 7; em 18/11/2026 eram 9).
3. ✅ **Build:** `colcon build --symlink-install` validado sem erros.
4. ✅ **Execução (`demo.launch.py`):** `/csbl/pose` a 10,00 Hz, `/csbl/estado` a 1,00 Hz e transição `PROCURANDO` -> `AMBIGUO` -> `LOCALIZADO` em `t = 51,0 s` (seed 43).
5. ✅ **RViz:** todos os 8 displays de `rviz/csbl.rviz` verificados (incluindo QoS `Transient Local` em `/mapa/satelite`).
6. ✅ **Vídeo da demo:** `resultados_ros/demo_seed43.mp4` gerado a partir dos 120 quadros da `seed=43`.
7. ✅ **Mais voos via ROS:** seeds 7 (`t_loc = 69,0 s`), 20 (`t_loc = 44,0 s`) e 43 (`t_loc = 51,0 s`) executadas e confrontadas com `resultados/avaliacao_por_imagem.csv` (`0,0%` de falso compromisso e `100%` de concordância de compromisso).
8. ✅ **Documentação:** `README.md` (raiz) e `ros2_ws/src/csbl_ros/README.md` atualizados com os números medidos e seção redigida para o artigo.
