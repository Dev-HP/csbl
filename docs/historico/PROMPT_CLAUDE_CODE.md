> **Documento histórico** (sessões de 18 a 26/11/2026), mantido como registro. O estado atual está no [README](../../README.md) e em [docs/ESTRUTURA.md](../ESTRUTURA.md); caminhos citados aqui podem ter mudado (ex.: `artigo/` → `artigos/disciplina/`, `TESTE_DRONE.md` → `docs/TESTE_DRONE.md`).

Cole o texto abaixo no Claude Code, com esta pasta aberta:

---

Este é o projeto CSBL (localização de drone sem GNSS por imagens de satélite com Conformal Prediction).
Leia o CLAUDE.md e os dois README.md antes de começar.

O núcleo em Python e o pacote ROS 2 `csbl_ros` já estão prontos e testados sem ROS. Falta compilar e
rodar a simulação no ROS 2 de verdade. Siga as tarefas do CLAUDE.md em ordem:

1. instale as dependências e rode os testes do núcleo;
2. compile com `colcon build` e corrija o que falhar;
3. rode `ros2 launch csbl_ros demo.launch.py` e confira os tópicos, os logs e o RViz;
4. grave o vídeo da demo e um ros2 bag;
5. rode mais 3 seeds e compare os resumos do avaliador com os resultados offline;
6. atualize os READMEs só com números que você mediu.

Não altere os resultados da pasta `artigo/`. O estimador nunca pode ler `/ground_truth`.
Se algo do núcleo precisar mudar, rode de novo os testes, a calibração e a avaliação, e me mostre a diferença.
Ao final, liste o que foi feito, o que falhou e como reproduzir.
