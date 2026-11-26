# Histórico de mudanças

Formato inspirado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); datas no formato AAAA-MM-DD.

## 2026-11-26

### Adicionado
- Artigo IEEE em rascunho (`artigos/ieee/`, IEEEtran) com figuras geradas dos resultados gravados.
- Teste de generalização em Vilhena (RO): 48/50 voos localizados e 0 % de falso compromisso.
- `docs/MAPA_IMAGENS.md` (origem de cada figura e vídeo), `docs/ESTRUTURA.md`, `CITATION.cff` e este histórico.
- README reescrito como página de entrada; modelagem e resultados detalhados em `docs/MODELAGEM.md` e `docs/RESULTADOS.md`.
- `operacao_real.launch.py` (MAVROS + câmera + CSBL + rosbridge) e salvaguardas do estimador (`n_reloc`, `raio_max_rastreio`).

### Alterado
- Estrutura do repositório: `artigo/` → `artigos/disciplina/`, `artigo_ieee/` → `artigos/ieee/`, documentação em `docs/`.
- Figuras e vídeos feitos no mapa sintético agora trazem o rótulo "MAPA SINTÉTICO"; títulos das figuras de voo dizem a origem do mapa.
- Nós ROS 2 com temporizadores em relógio monotônico e avaliador comparando com a verdade do mesmo instante.

### Corrigido
- `baixar_sentinel2.py` recusa recortes que saem do tile (antes devolvia mapa cortado sem avisar).
- Figura de arquitetura do artigo da disciplina citava CoppeliaSim, que o projeto não usa.

## 2026-11-18

### Adicionado
- Validação em mapa real Sentinel-2 de Porto Velho (experimentos base e A–E, com IC 95 % por voo).
- Estação web com o núcleo real no navegador (Pyodide), publicada no GitHub Pages.
- Testes automatizados do núcleo e da parte web.

### Corrigido
- Números do estudo de Porto Velho no artigo da disciplina que não tinham lastro em dados.
- Declaração explícita de que o mapa "Porto Velho" do artigo da disciplina é sintético.

## 2026-11-18 — versão inicial
- Estrutura inicial do projeto (núcleo, pacote ROS 2, artigo da disciplina) e primeira publicação.
