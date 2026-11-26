> **Documento histórico** (sessões de 18 a 26/11/2026), mantido como registro. O estado atual está no [README](../../README.md) e em [docs/ESTRUTURA.md](../ESTRUTURA.md); caminhos citados aqui podem ter mudado (ex.: `artigo/` → `artigos/disciplina/`, `TESTE_DRONE.md` → `docs/TESTE_DRONE.md`).

# Retomar daqui

Atualizado em 26/11/2026: **a finalização técnica foi concluída** (checklist em `FINALIZACAO.md`).

O que falta depende de você ou de campo:

1. ~~Publicar no GitHub~~ — feito em 26/11/2026: https://github.com/Dev-HP/csbl (público), página em
   https://dev-hp.github.io/csbl/. Para enviar mudanças: `git push` (no Git Bash use `env -u GITHUB_TOKEN git push`,
   porque há uma variável `GITHUB_TOKEN` antiga e inválida no ambiente).
2. **Voo real da Fase 1** (`TESTE_DRONE.md`, Seção 4): gravar câmera + telemetria com GNSS ligado,
   reprocessar com `tools/replay_voo.py` e abrir o `replay_web.json` na aba "Analisar voo".
3. **Mapa da área do voo** com resolução compatível com a altitude (ortomosaico próprio, ~1 m/px) e
   recalibração do q̂ com voos reais.

Ambiente: WSL2 Ubuntu 24.04 com ROS 2 Jazzy, rosbridge e MAVROS; workspace em `~/csbl_ws` (link para o pacote).
