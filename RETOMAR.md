# Retomar daqui

Pausado em 18/11/2026. Histórico completo e checklist em `FINALIZACAO.md` (seções F e G).

## 1. Passo do usuário (pendente)

Instalar no WSL2 (Ubuntu 24.04, ROS 2 Jazzy já instalado) os dois pacotes que faltam. Pede a senha do sudo:

```bash
wsl -d Ubuntu-24.04 -- sudo apt update
wsl -d Ubuntu-24.04 -- sudo apt install -y ros-jazzy-rosbridge-suite ros-jazzy-mavros ros-jazzy-mavros-extras
wsl -d Ubuntu-24.04 -- sudo /opt/ros/jazzy/lib/mavros/install_geographiclib_datasets.sh
```

## 2. Próximos passos (na ordem)

1. **Compilar no WSL:** `colcon build --symlink-install` do `ros2_ws`, `pytest` e `ros2 launch csbl_ros demo.launch.py` com RViz (WSLg).
2. **`operacao_real.launch.py`:** adicionar `rosbridge:=true` (sobe o `rosbridge_websocket`).
3. **Estação web — testar as abas que faltam:**
   - "Ao vivo" com `tools/rosbridge_simulado.py` e depois com o rosbridge real;
   - "Validação" → botão "Conferir 3 voos" (navegador × Python nativo);
   - "Analisar voo" com um `replay_web.json` (`tools/replay_voo.py`) e com o registro exportado da simulação.
4. **`TESTE_DRONE.md`:** substituir os marcadores `RESULTADOS_MAPA_REAL` pela tabela dos experimentos (abaixo).
5. **`test/test_web.py`:** métricas do `web/js/metricas.js` (via Node) = Python; `web/py/csbl_ros` idêntico ao núcleo.
6. **Workflow do Pages:** confirmar que `web/py` e `web/dados` vão no artefato; depois `git push` (repositório ainda não criado no GitHub; `gh auth login` pendente).

## 3. Como subir a Estação web localmente

```bash
cd ros2_ws/src/csbl_ros && python tools/exportar_web.py   # copia o núcleo e os dados para web/ (precisa de mapas_reais/)
cd ../../.. && npm run build:css && npm run serve          # http://localhost:8000
```

`mapas_reais/` fica fora do Git; recriar com `tools/baixar_sentinel2.py` (comandos em `TESTE_DRONE.md`).

## 4. Resultados em mapa real (Sentinel-2 Porto Velho, 50 voos de teste cada)

| Exp. | Câmera | Altura | α | Salvaguardas | Falso compr. CSBL | Disponib. | Localizados | Erro med. |
|---|---|---|---|---|---|---|---|---|
| base | seca 2025 | 300 m | 0,10 | não | 1,2 % [0,2–2,7] | 90,0 % | 50/50 · 7 s | 5,0 m |
| base | chuva 2023 | 300 m | 0,10 | não | 2,4 % [0,6–4,6] | 87,0 % | 50/50 · 7 s | 5,9 m |
| A | seca 2025 | 300 m | 0,10 | sim | **0,2 %** | 88,5 % | 50/50 · 7 s | 5,0 m |
| B | chuva 2023 | 300 m | 0,10 | sim | **0,4 %** | 83,1 % | 50/50 · 7 s | 5,7 m |
| C | seca 2025 | **120 m** | 0,10 | sim | 0,6 % | 66,3 % | 46/50 · 24,5 s | 5,4 m |
| D | seca 2025 | 300 m | 0,02 | sim | 0 % | **0 %** (nunca se compromete) | 0/50 | — |
| E | chuva 2023 | 300 m | 0,02 | sim | 0 % | **0 %** | 0/50 | — |

Salvaguardas = `ParamsEst(n_reloc=3, raio_max_rastreio=180)` (desligadas por padrão para não mudar os resultados publicados).
O falso compromisso que sobra vem do **primeiro** compromisso (ex.: semente 10, a ~3,6 km).
