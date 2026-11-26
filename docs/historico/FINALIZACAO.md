> **Documento histórico** (sessões de 18 a 26/11/2026), mantido como registro. O estado atual está no [README](../../README.md) e em [docs/ESTRUTURA.md](../ESTRUTURA.md); caminhos citados aqui podem ter mudado (ex.: `artigo/` → `artigos/disciplina/`, `TESTE_DRONE.md` → `docs/TESTE_DRONE.md`).

# Finalização técnica do CSBL — checklist

Levantamento e finalização de 18/11/2026. `[x]` = feito e verificado, `[ ]` = pendente, `[?]` = decisão do autor.

## A. Integridade dos resultados

- [x] **A1. Cenário/Missão I (Porto Velho).** Os números do artigo (CSBL 1,24 / 3,28 m; MAP 5,00 %, 7,90 / 18,10 m;
      Top-1 5,83 %) não tinham lastro. Foram substituídos pelos do registro ROS 2 (`resultados_ros/voo_porto_velho.csv`):
      CSBL **2,69 / 4,37 m**, MAP **3,33 %** (8,32 / 13,62 m); a linha Top-1 virou "não registrado". O texto corrido
      também foi corrigido (salto do MAP em t = 13 s com 2.012,2 m; erro de 13,6 m em t_loc; 4,3 m em t = 60 s).
- [x] **A2. Cenário II.** Top-1 10,13 / 2.970,1 m e MAP 11,62 / 863,2 m (antes 8,90 / 2.268,8 e 9,85 / 871,4).
      Faixas de raio e saltos do texto corrigidos. Reproduzível: `seed=21`, `x0=520`, `y0=2250`, `yaw0=-0,22`.
- [x] **A3. Cenário III.** Só IMU p95 = 168,34 m (antes 172,40); faixa de raio na mata 50–211 m (antes 70–150 m).
- [x] **A4. Mapa sintético declarado** nos dois `.tex`, no README e no rodapé da GCS.
- [ ] **A5. Scripts ausentes.** Os cenários II e III agora são reproduzidos por `tools/cenarios_pvh.py` (bate com os
      arquivos salvos). **Ainda faltam** o gerador do mapa `mapas/porto_velho` e a rota guiada do Cenário I.
- [x] **A6.** A nota "exclusivamente quantização mono8" foi reformulada no README.
- [x] **A7.** IC 95 % por voo: `tools/intervalos.py` → `resultados*/intervalos_confianca.json`; no README.
      O falso compromisso do CSBL (0,4 %) vem de 2 dos 50 voos.
- [ ] **A8.** Incluir os IC 95 % por voo nas tabelas do artigo.

## B. Artigo (`artigo/`)

- [x] B1. Os dois `.tex` compilam sem erros após as correções (pdflatex, 2 passadas).
- [x] B2. Tabela 1 reproduz exatamente; Tabela 2 reproduz nas métricas do CSBL (Top-1/MAP variam na 3ª casa).
- [ ] B3. O artigo IEEE não inclui nenhuma figura de `fig/` (fig1, fig2, fig3, fig5, simulink).
- [ ] B4. A Tabela 2 (benchmark de regiões gêmeas, `csbl.py`) não aparece no artigo IEEE.
- [ ] B5. Só 4 referências; GeoVINS, NaviLoc, CPFL, Gibbs & Candès e UAV-VisLoc são citados sem `\bibitem`
      (o autor precisa conferir os dados bibliográficos).
- [ ] B6. Seção de limitações no artigo IEEE (o README já tem): domain gap só radiométrico, altitude exata,
      q̂ reiniciado após GNSS.
- [?] B7. Títulos ainda dizem "Estudo de Caso Georreferenciado" e "Validação Embarcada" (não houve hardware).
- [x] B8. `csbl.py` regrava `csbl_results_*.json`: documentado no README (comparar com `git diff`).

## C. Código e ROS 2 (`ros2_ws/src/csbl_ros/`)

- [x] C1. PNG com caminho acentuado no Windows (`mapa.py`, pixels idênticos).
- [x] C2. Duração padrão 120 s no launch, `params.yaml` e `sim_node`.
- [x] C3. `tools/avaliar.py` conta GNSS como compromisso, igual ao `avaliador_node` (sem efeito nos voos sem GNSS).
- [x] C4. `mavros_bridge_node`: câmera em thread (sempre o quadro mais recente, carimbo da captura), cabeçalho
      copiado em vez de compartilhado, docstring correta sobre a gravidade e aviso de limitações na inicialização.
      **Continuam como limitações conhecidas:** altitude/FOV fixos, sem compensação de inclinação, sem retorno ao FCU.
- [x] C5. Temporização do `sim_node`: em vez de `/clock`, os temporizadores usam relógio monotônico (imune a ajustes de hora); as mensagens continuam com o tempo simulado.
- [x] C6. Testes: 13/13 (novos: NCC com pico na célula certa, estimador sem acesso à verdade, voo curto, regressão seed 7).
- [x] C7. `requirements.txt` com as versões verificadas; CI usa esse arquivo.
- [x] C8. Executado em ROS 2 Jazzy (WSL2) em 26/11/2026: build, testes (16 + 1 pulado sem Node), demo, seeds 7/20/43 = offline, rosbridge com a Estação web.
- [?] C9. E-mail do mantenedor em `package.xml`/`setup.py` é placeholder (`helio@example.com`).
- [x] C10. `resultados_ros/voo_20261118_005505.csv` estava vazio (só cabeçalho): removido em 26/11/2026.

## D. Front-end (`web/`)

- [x] D1. GitHub Pages configurado; testado em 375 px, 575 px e 1280 px sem erros nem rolagem lateral.
- [x] D2. Tailwind compilado (`npm run build:css` → `web/assets/tailwind.css`); estilos idênticos aos do CDN.
- [x] D3. Rodapé avisa que é simulação em JS, que o mapa é sintético e que a camada Esri é ilustrativa.

## F. Estação web reformulada

- [x] `web/index.html` roda o núcleo Python real (Pyodide) sobre Sentinel-2 de Porto Velho; demo antiga em `web/demo.html`.
- [x] Aba "Ao vivo": testada com o rosbridge real (ROS 2 Jazzy) — erro por instante idêntico ao `avaliador_node`.
- [x] Aba "Validação": "Conferir 3 voos" — navegador = Python nativo (sementes 3, 7 e 10).
- [x] Aba "Analisar voo": `replay_web.json` de exemplo; métricas JS = resumo do Python.
- [x] `operacao_real.launch.py`: MAVROS (`fcu_url`), ponte, câmera, CSBL com salvaguardas e rosbridge.
- [x] `TESTE_DRONE.md` completo (tabela A–E, 120 m, α = 0,02, ROS validado).
- [x] `test/test_web.py` (Node × Python; cópia do núcleo idêntica).

## G. ROS 2 nesta máquina

- [x] rosbridge e MAVROS instalados (apt, como root via WSL, com autorização do usuário em 26/11/2026).
- [x] `colcon build` e 16 testes + 1 pulado (sem Node) no WSL; demo a 3× com taxas corretas; seeds 7/20/43 = offline.
- [x] Corrigidos: temporizadores congelando com ajuste de relógio, verdade fora de instante no avaliador,
      `ExternalShutdownException` no encerramento.

## E. Publicação

- [x] E1. Repositório público https://github.com/Dev-HP/csbl e Pages em https://dev-hp.github.io/csbl/ (26/11/2026).
- [?] E2. Manter `CLAUDE.md` e `PROMPT_CLAUDE_CODE.md` no repositório público?
- [ ] E3. Anexar os PDFs do artigo a uma *release*.
