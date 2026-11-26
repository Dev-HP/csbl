# Retomar daqui

Atualizado em 26/11/2026: **a finalização técnica foi concluída** (checklist em `FINALIZACAO.md`).

O que falta depende de você ou de campo:

1. **Publicar no GitHub:** escolher público/privado, `gh auth login`, criar o repositório e fazer o push; depois
   ativar **Settings → Pages → Source: GitHub Actions**.
2. **Voo real da Fase 1** (`TESTE_DRONE.md`, Seção 4): gravar câmera + telemetria com GNSS ligado,
   reprocessar com `tools/replay_voo.py` e abrir o `replay_web.json` na aba "Analisar voo".
3. **Mapa da área do voo** com resolução compatível com a altitude (ortomosaico próprio, ~1 m/px) e
   recalibração do q̂ com voos reais.

Ambiente: WSL2 Ubuntu 24.04 com ROS 2 Jazzy, rosbridge e MAVROS; workspace em `~/csbl_ws` (link para o pacote).
