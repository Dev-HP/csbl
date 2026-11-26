/* Estação CSBL — interface. O cálculo da simulação e do estimador acontece no worker (Pyodide),
 * com o núcleo Python do projeto; aqui só há desenho, controles, registro e critérios. */
(() => {
  'use strict';
  const M = window.CSBLMetricas;
  const $ = (id) => document.getElementById(id);
  const fmt = (v, d = 1, suf = '') => (v == null || Number.isNaN(v) ? '—' : `${(+v).toFixed(d)}${suf}`);
  const pct = (v, d = 1) => (v == null ? '—' : `${(100 * v).toFixed(d)}%`);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const COR = { PROCURANDO: '#94a3b8', AMBIGUO: '#f59e0b', LOCALIZADO: '#10b981', RASTREANDO: '#3b82f6', GNSS: '#8b5cf6' };
  const PASTA_PY = '/home/pyodide/dados/mapas/pvh_s2';
  const DT = 0.1;

  // ------------------------------------------------------------------ abas
  document.querySelectorAll('.aba').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('.aba').forEach((x) => x.setAttribute('aria-selected', String(x === b)));
    document.querySelectorAll('[data-painel]').forEach((p) => p.classList.toggle('hidden', p.dataset.painel !== b.dataset.aba));
  }));

  // ------------------------------------------------------------------ dados estáticos
  let CFG = null;              // dados/configuracoes.json
  const imgMapa = new Image();
  const pronto = { dados: false, nucleo: false };

  // ------------------------------------------------------------------ worker (Pyodide)
  const worker = new Worker('js/worker.js?v=5');
  let seq = 0;
  const pend = new Map();
  worker.onmessage = (ev) => {
    const m = ev.data;
    if (m.progresso) return progresso(m.progresso.etapa, m.progresso.frac);
    const p = pend.get(m.id);
    if (!p) return;
    pend.delete(m.id);
    m.ok ? p.res(m.dados) : p.rej(new Error(m.erro));
  };
  const rpc = (cmd, args) => new Promise((res, rej) => { const id = ++seq; pend.set(id, { res, rej }); worker.postMessage({ id, cmd, args }); });

  function progresso(txt, frac) {
    $('cargaTexto').textContent = txt;
    $('cargaBarra').style.width = `${Math.round(100 * frac)}%`;
    if (frac >= 1) setTimeout(() => $('barraCarga').classList.add('hidden'), 600);
  }

  // ------------------------------------------------------------------ desenho do mapa (compartilhado)
  function mundoParaPx(meta, cv, x, y) {
    return [(x / meta.largura_m) * cv.width, (1 - y / meta.altura_m) * cv.height];
  }
  function corCrenca(v) {          // v 0..255 (escala log de 3 décadas) -> cor tipo "magma"
    const t = v / 255;
    return [Math.round(255 * Math.min(1, 0.2 + 1.3 * t)), Math.round(255 * Math.max(0, t * t * 0.95)), Math.round(255 * (0.35 + 0.3 * (1 - t)) * (t > 0.85 ? 0.6 : 1))];
  }
  function camadaCrenca(G, crenca, conjunto) {
    const cv = document.createElement('canvas');
    cv.width = G[1]; cv.height = G[0];
    const ctx = cv.getContext('2d');
    const im = ctx.createImageData(G[1], G[0]);
    const n = G[0] * G[1];
    for (let i = 0; i < n; i++) {
      const v = crenca ? crenca[i] : 0;
      let r = 0, g = 0, b = 0, a = 0;
      if (v > 8) { [r, g, b] = corCrenca(v); a = Math.round(30 + 180 * (v / 255)); }
      if (conjunto && conjunto[i]) {
        const l = Math.floor(i / G[1]), c = i % G[1];
        const borda = l === 0 || c === 0 || l === G[0] - 1 || c === G[1] - 1 ||
          !conjunto[i - 1] || !conjunto[i + 1] || !conjunto[i - G[1]] || !conjunto[i + G[1]];
        if (borda) { r = 34; g = 230; b = 245; a = 255; }
      }
      im.data[4 * i] = r; im.data[4 * i + 1] = g; im.data[4 * i + 2] = b; im.data[4 * i + 3] = a;
    }
    ctx.putImageData(im, 0, 0);
    return cv;
  }
  function linha(ctx, meta, cv, pts, cor, larg) {
    if (!pts || pts.length < 2) return;
    ctx.strokeStyle = cor; ctx.lineWidth = larg; ctx.beginPath();
    let novo = true;
    for (const p of pts) {
      if (!p) { novo = true; continue; }                 // null = quebra (teleporte)
      const [x, y] = mundoParaPx(meta, cv, p[0], p[1]);
      if (novo) { ctx.moveTo(x, y); novo = false; } else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  function desenharMapa(cv, meta, base, d, cam) {
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = true;
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, cv.width, cv.height);
    if (base && base.complete && base.naturalWidth) ctx.drawImage(base, 0, 0, cv.width, cv.height);
    if (d.overlay && cam.crenca !== false) { ctx.imageSmoothingEnabled = false; ctx.globalAlpha = 0.85; ctx.drawImage(d.overlay, 0, 0, cv.width, cv.height); ctx.globalAlpha = 1; ctx.imageSmoothingEnabled = true; }
    if (cam.trilhas !== false) {
      linha(ctx, meta, cv, d.trilhaReal, 'rgba(255,255,255,.9)', 2);
      linha(ctx, meta, cv, d.trilhaEst, 'rgba(52,211,153,.95)', 2);
    }
    if (d.pontos) for (const p of d.pontos) {       // análise: estimativas coloridas por estado
      const [x, y] = mundoParaPx(meta, cv, p.x, p.y);
      ctx.fillStyle = p.falso ? '#ef4444' : COR[p.estado] || '#94a3b8';
      ctx.beginPath(); ctx.arc(x, y, p.falso ? 4 : 2.5, 0, 2 * Math.PI); ctx.fill();
    }
    if (d.footprint && cam.camera !== false) {
      const [x, y] = mundoParaPx(meta, cv, d.footprint.x, d.footprint.y);
      const lado = (d.footprint.lado / meta.largura_m) * cv.width;
      ctx.save(); ctx.translate(x, y); ctx.rotate(-d.footprint.yaw + Math.PI / 2);
      ctx.strokeStyle = 'rgba(250,204,21,.8)'; ctx.setLineDash([4, 3]); ctx.lineWidth = 1.2;
      ctx.strokeRect(-lado / 2, -lado / 2, lado, lado); ctx.restore(); ctx.setLineDash([]);
    }
    if (d.hipoteses && cam.hipoteses !== false) d.hipoteses.forEach((h, i) => {
      const [x, y] = mundoParaPx(meta, cv, h[1], h[2]);
      const r = 8 + 26 * Math.sqrt(Math.max(h[0], 0));
      ctx.strokeStyle = i === 0 ? '#fde047' : '#fb923c'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.font = 'bold 13px Inter, sans-serif';
      ctx.fillText(`H${i + 1} ${(100 * h[0]).toFixed(0)}%`, x + r + 3, y + 4);
    });
    if (cam.top1 !== false) {
      if (d.top1) { const [x, y] = mundoParaPx(meta, cv, d.top1[0], d.top1[1]); ctx.fillStyle = '#fb923c'; ctx.beginPath(); ctx.arc(x, y, 5, 0, 2 * Math.PI); ctx.fill(); }
      if (d.map) { const [x, y] = mundoParaPx(meta, cv, d.map[0], d.map[1]); ctx.fillStyle = '#d946ef'; ctx.save(); ctx.translate(x, y); ctx.rotate(Math.PI / 4); ctx.fillRect(-5, -5, 10, 10); ctx.restore(); }
    }
    if (d.alvo) {
      const [x, y] = mundoParaPx(meta, cv, d.alvo[0], d.alvo[1]);
      ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 9, 0, 2 * Math.PI); ctx.moveTo(x - 13, y); ctx.lineTo(x + 13, y); ctx.moveTo(x, y - 13); ctx.lineTo(x, y + 13); ctx.stroke();
    }
    if (d.fotos) d.fotos.forEach((f, i) => {
      const [x, y] = mundoParaPx(meta, cv, f.x, f.y);
      ctx.fillStyle = i === 0 ? '#f472b6' : 'rgba(244,114,182,.6)'; ctx.beginPath(); ctx.arc(x, y, 7, 0, 2 * Math.PI); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.font = 'bold 12px Inter'; ctx.fillText(`F${i + 1}`, x + 9, y + 4);
    });
    if (d.est) {
      const [x, y] = mundoParaPx(meta, cv, d.est[0], d.est[1]);
      ctx.strokeStyle = d.estComprometido ? '#34d399' : '#94a3b8'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(x - 8, y - 8); ctx.lineTo(x + 8, y + 8); ctx.moveTo(x + 8, y - 8); ctx.lineTo(x - 8, y + 8); ctx.stroke();
    }
    if (d.drone) {
      const [x, y] = mundoParaPx(meta, cv, d.drone.x, d.drone.y);
      ctx.save(); ctx.translate(x, y); ctx.rotate(-d.drone.yaw);
      ctx.fillStyle = '#fff'; ctx.strokeStyle = '#000'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(11, 0); ctx.lineTo(-7, 6); ctx.lineTo(-4, 0); ctx.lineTo(-7, -6); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
    }
  }

  // ------------------------------------------------------------------ gráfico
  function novoGrafico(canvas) {
    return new Chart(canvas, {
      type: 'line',
      data: { labels: [], datasets: [
        { label: 'raio Cₖ', data: [], borderColor: '#a78bfa', borderDash: [5, 4], borderWidth: 1.5, pointRadius: 0 },
        { label: 'erro CSBL', data: [], borderColor: '#38bdf8', borderWidth: 2, pointRadius: 0 },
        { label: 'erro MAP', data: [], borderColor: '#d946ef', borderWidth: 1, pointRadius: 0 },
        { label: 'erro Top-1', data: [], borderColor: '#fb923c', borderWidth: 1, pointRadius: 0 },
        { label: 'r = 60 m', data: [], borderColor: '#64748b', borderWidth: 1, borderDash: [2, 3], pointRadius: 0 },
      ] },
      options: { animation: false, maintainAspectRatio: false, spanGaps: true,
        scales: { y: { type: 'logarithmic', min: 1, max: 20000, ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } },
                  x: { ticks: { color: '#94a3b8', maxTicksLimit: 8 }, grid: { color: '#1e293b' } } },
        plugins: { legend: { labels: { color: '#cbd5e1', boxWidth: 12, font: { size: 10 } } } } },
    });
  }
  function graficoAdd(g, f) {
    const cl = (v) => (v == null ? null : Math.max(1, v));
    g.data.labels.push(f.t);
    g.data.datasets[0].data.push(cl(f.raio));
    g.data.datasets[1].data.push(M.comprometido(f.estado) ? cl(f.erro) : null);
    g.data.datasets[2].data.push(cl(f.erro_map));
    g.data.datasets[3].data.push(cl(f.erro_top1));
    g.data.datasets[4].data.push(60);
  }
  function graficoLimpar(g) { g.data.labels = []; g.data.datasets.forEach((d) => (d.data = [])); g.update(); }

  // ------------------------------------------------------------------ critérios (render)
  const NOMES = { falso_compromisso: 'Falso compromisso (erro > 60 m com posição comprometida)', erro_mediano_comprometido: 'Erro mediano comprometido',
    disponibilidade: 'Disponibilidade (imagens com posição comprometida)', localizou: 'Localizou corretamente ao menos uma vez' };
  function renderCriterios(ul, badge, crit) {
    ul.innerHTML = crit.itens.map((i) => {
      let v = i.valor;
      if (i.nome === 'falso_compromisso' || i.nome === 'disponibilidade') v = `${pct(v)} (limite ${i.nome === 'disponibilidade' ? '≥' : '≤'} ${pct(i.limite, 0)})`;
      else if (i.nome === 'erro_mediano_comprometido') v = `${fmt(v, 2, ' m')} (limite ≤ ${i.limite} m)`;
      else v = v == null ? 'ainda não' : `em t = ${fmt(v, 0, ' s')}`;
      return `<li class="${i.ok ? 'text-emerald-300' : 'text-rose-300'}">${i.ok ? '✔' : '✘'} ${NOMES[i.nome]}: <span class="mono">${esc(v)}</span></li>`;
    }).join('');
    badge.textContent = crit.apto ? 'APTO' : 'NÃO APTO';
    badge.className = `text-[11px] font-bold px-2 py-0.5 rounded ${crit.apto ? 'bg-emerald-600/30 text-emerald-200 border border-emerald-500/50' : 'bg-rose-600/25 text-rose-200 border border-rose-500/50'}`;
  }
  function cartaoMetrica(rot, val, cor) { return `<div class="bg-slate-950/60 border border-slate-800 rounded p-1.5"><div class="rot">${rot}</div><div class="mono text-sm ${cor || ''}">${val}</div></div>`; }

  // ------------------------------------------------------------------ caixa-preta (texto de cada evento)
  const TIPO_COR = { FALSO_COMPROMISSO_INICIO: 'text-rose-300', FALSO_COMPROMISSO_FIM: 'text-rose-200', PRIMEIRA_LOCALIZACAO_CORRETA: 'text-emerald-300',
    SEQUESTRO: 'text-amber-300', CRENCA_REINICIADA: 'text-amber-300', GNSS_INDISPONIVEL: 'text-violet-300', GNSS_DISPONIVEL: 'text-violet-300', FIM: 'text-cyan-300' };
  function textoEvento(e) {
    switch (e.tipo) {
      case 'INICIO': return `cenário "${e.cenario}", semente ${e.seed}, ${e.velocidade} m/s, ${e.altitude} m, α = ${e.alpha}, salvaguardas: ${e.estimador && e.estimador.n_reloc > 1 ? 'sim' : 'não'}`;
      case 'TRANSICAO': return `${e.de} → ${e.para} · raio ${fmt(e.raio, 0)} m · ${e.n_hip} hipótese(s) · erro ${fmt(e.erro, 1)} m (avaliador)`;
      case 'PRIMEIRA_LOCALIZACAO_CORRETA': return `estimado ${fmt(e.lat_est, 5)}, ${fmt(e.lon_est, 5)} · real ${fmt(e.lat, 5)}, ${fmt(e.lon, 5)} · erro ${fmt(e.erro, 1)} m · raio ${fmt(e.raio, 0)} m`;
      case 'FALSO_COMPROMISSO_INICIO': return `posição comprometida ERRADA (${e.estado}): erro ${fmt(e.erro, 0)} m, raio ${fmt(e.raio, 0)} m`;
      case 'FALSO_COMPROMISSO_FIM': return `fim do falso compromisso após ${fmt(e.duracao_s, 0)} s`;
      case 'GNSS_DISPONIVEL': return 'GNSS disponível: crença ancorada no fix';
      case 'GNSS_INDISPONIVEL': return 'GNSS perdido: só IMU, odometria e câmera';
      case 'GNSS_MANUAL': return `modo GNSS: ${e.modo}`;
      case 'WAYPOINT': return `rumo a ${fmt(e.lat, 5)}, ${fmt(e.lon, 5)}`;
      case 'WAYPOINT_ALCANCADO': return 'waypoint alcançado; volta ao piloto automático';
      case 'PILOTO_AUTOMATICO': return 'piloto automático';
      case 'GIRO': return `giro de ${e.graus}°`;
      case 'SEQUESTRO': return `drone movido para (${e.x}, ${e.y}) m; o estimador NÃO foi informado`;
      case 'CRENCA_REINICIADA': return 'crença uniforme no mapa inteiro; KF desligado';
      case 'FIM': return `fim do voo · falso compr. ${pct(e.resumo.falso_compromisso)} · disp. ${pct(e.resumo.disponibilidade)} · erro med. ${fmt(e.resumo.erro_mediano_comprometido, 2, ' m')}`;
      default: return JSON.stringify(e);
    }
  }
  function linhaEvento(e) {
    return `<tr class="border-t border-slate-800 ${TIPO_COR[e.tipo] || ''}"><td class="px-2 py-0.5 align-top">${fmt(e.t, 1)}</td><td class="px-2 py-0.5 align-top">${e.tipo}</td><td class="px-2 py-0.5">${esc(textoEvento(e))}</td></tr>`;
  }

  // ================================================================== SIMULAÇÃO
  const S = { config: null, cenario: null, G: null, celula: 20, rodando: false, ocupado: false, velocidade: 1, acum: 0,
    ultimoT: 0, est: null, overlay: null, frame: null, trilhas: { real: [], est: [] }, fotos: null, clique: 'waypoint',
    camadas: {}, eventos: [], grafico: null, tReal0: 0, tSim0: 0 };
  const VELS = [1, 2, 5, 10, 30];

  function montarControles() {
    $('selCenario').innerHTML = CFG.cenarios.map((c) => `<option value="${c.id}">${esc(c.nome)}</option>`).join('');
    $('selConfig').innerHTML = CFG.configuracoes.map((c) => `<option value="${c.id}" ${c.recomendada ? 'selected' : ''}>${esc(rotuloConfig(c))}</option>`).join('');
    $('grpVel').innerHTML = VELS.map((v) => `<button class="btn ${v === 1 ? 'btn-on' : ''}" data-vel="${v}">${v}×</button>`).join('');
    document.querySelectorAll('[data-vel]').forEach((b) => b.addEventListener('click', () => {
      S.velocidade = +b.dataset.vel; document.querySelectorAll('[data-vel]').forEach((x) => x.classList.toggle('btn-on', x === b));
      S.tReal0 = performance.now(); S.tSim0 = S.est ? S.est.t : 0;
    }));
    $('txtAtribuicao').textContent = `${CFG.mapa.atribuicao}. Mapa de referência: 31/07/2024 (tile 20LLR, 10 m/px).`;
  }
  function rotuloConfig(c) {
    return `Câmera ${c.camera_rotulo.split(' (')[0]} · ${c.altitude} m · α=${c.alpha.toFixed(2)} · ${c.salvaguardas ? 'com' : 'sem'} salvaguardas${c.recomendada ? ' (recomendada)' : ''}`;
  }

  async function criarSessao() {
    pararLoop();
    S.config = CFG.configuracoes.find((c) => c.id === $('selConfig').value);
    S.cenario = CFG.cenarios.find((c) => c.id === $('selCenario').value);
    const qj = await (await fetch(S.config.qhat)).text();
    const r = await rpc('criar', { pasta_mapa: PASTA_PY, textura: S.config.textura, qhat_json: qj, cenario: S.cenario,
      est_extra: S.config.est_extra, seed: +$('inSeed').value || 0, velocidade: 12, altitude: S.config.altitude, duracao: +$('selDuracao').value });
    S.G = r.G; S.celula = r.celula_m;
    S.overlay = null; S.frame = null; S.fotos = null; S.trilhas = { real: [], est: [] }; S.eventos = [];
    $('tbEventos').innerHTML = '';
    graficoLimpar(S.grafico);
    $('resFoto').textContent = '';
    $('avisoConfig').classList.toggle('hidden', S.config.altitude !== 120);
    $('avisoConfig').textContent = S.config.altitude === 120 ? 'A 120 m a câmera cobre ~140 m: cada imagem quase não identifica o lugar; a localização depende da fusão de várias imagens.' : '';
    const d = await rpc('avancar', { n: 0, forcar_buffers: true });
    aplicarEstado(d);
    ['btnPlay', 'btnPasso', 'btnExpJson', 'btnExpCsv', 'btnParaAnalise', 'btnFoto'].forEach((id) => ($(id).disabled = false));
    $('btnPlay').textContent = '▶ Iniciar';
  }

  function aplicarEstado(d) {
    const e = d.estado;
    S.est = e;
    if (e.eventos && e.eventos.length) {
      S.eventos.push(...e.eventos);
      $('tbEventos').insertAdjacentHTML('afterbegin', e.eventos.slice().reverse().map(linhaEvento).join(''));
    }
    if (e.frame) { S.frame = e.frame; graficoAdd(S.grafico, e.frame); S.grafico.update('none'); }
    if (e.trilhas) S.trilhas = e.trilhas;
    const b = d.buffers || {};
    if (b.crenca) S.overlay = camadaCrenca(S.G, b.crenca, b.conjunto);
    if (b.camera) pintarCinza($('cvCamera'), b.camera, 128);
    if (b.patch) pintarCinza($('cvPatch'), b.patch, 96);
    painelSim();
    if (e.fim) { pararLoop(); $('btnPlay').textContent = '✔ Voo concluído'; }
  }
  function pintarCinza(cv, u8, n) {
    const ctx = cv.getContext('2d'); const im = ctx.createImageData(n, n);
    for (let i = 0; i < n * n; i++) { im.data[4 * i] = im.data[4 * i + 1] = im.data[4 * i + 2] = u8[i]; im.data[4 * i + 3] = 255; }
    ctx.putImageData(im, 0, 0);
  }

  function painelSim() {
    const e = S.est, f = S.frame, meta = CFG.mapa.meta;
    const metaM = { largura_m: meta.W * meta.res_m, altura_m: meta.H * meta.res_m };
    const com = M.comprometido(e.estado);
    desenharMapa($('cvMapa'), metaM, imgMapa, {
      overlay: S.camadas.conjunto === false && S.camadas.crenca === false ? null : S.overlay,
      trilhaReal: S.trilhas.real, trilhaEst: S.trilhas.est,
      footprint: { x: e.verdade.x, y: e.verdade.y, yaw: e.verdade.yaw, lado: 2 * S.config.altitude * Math.tan(Math.PI / 6) },
      hipoteses: f && f.hipoteses, top1: f && [f.top1_x, f.top1_y], map: f && [f.map_x, f.map_y],
      est: f && [f.est_x, f.est_y], estComprometido: com, drone: e.verdade, alvo: e.alvo, fotos: S.fotos,
    }, S.camadas);
    $('badgeEstado').textContent = e.estado; $('badgeEstado').style.color = COR[e.estado]; $('badgeEstado').style.borderColor = COR[e.estado];
    const seg = f ? f.seguidas : 0;
    $('badgeTrava').textContent = `trava ${'●'.repeat(Math.min(seg, 3))}${'○'.repeat(Math.max(0, 3 - seg))} (${Math.min(seg, 3)}/3)`;
    $('badgeGnss').textContent = `GNSS ${e.gnss ? 'DISPONÍVEL' : 'AUSENTE'}`;
    $('badgeGnss').style.color = e.gnss ? '#c4b5fd' : '#94a3b8';
    document.querySelectorAll('[data-gnss]').forEach((x) => x.classList.toggle('btn-on', x.dataset.gnss === e.modo_gnss));
    $('vT').textContent = `${fmt(e.t, 1)} s`;
    $('vEstado').textContent = e.estado; $('vEstado').style.color = COR[e.estado];
    $('vVies').textContent = e.kf.ativo ? `[${e.kf.vies.map((v) => v.toFixed(3)).join(', ')}]` : 'KF inativo';
    $('vReal').textContent = `${e.verdade.lat.toFixed(5)}, ${e.verdade.lon.toFixed(5)}`;
    $('vVel').textContent = `${fmt(e.verdade.vel, 1)} m/s`;
    if (f) {
      $('vRaio').textContent = `${fmt(f.raio, 0)} m`; $('vArea').textContent = `${fmt(f.area / 1e4, 2)} ha`;
      $('vQ').textContent = fmt(f.q, 3); $('vHip').textContent = String(f.n_hip); $('vNcc').textContent = fmt(f.score_max, 3);
      $('vEst').textContent = com ? `${f.lat_est.toFixed(5)}, ${f.lon_est.toFixed(5)}` : 'abstendo-se (sem posição confiável)';
      $('vSigma').textContent = com ? `${fmt(f.sigma_m, 1)} m` : '—';
      $('vErro').textContent = `${fmt(f.erro, 1)} m${com ? '' : ' (não comprometido)'}`;
      $('vErro').className = com && f.erro > 60 ? 'text-rose-300' : '';
      $('vErroMap').textContent = `${fmt(f.erro_map, 1)} m`; $('vErroTop').textContent = `${fmt(f.erro_top1, 1)} m`;
      $('vCobre').textContent = f.cobre ? 'sim' : 'NÃO';
    }
    const r = e.resumo;
    $('metricas').innerHTML = [
      cartaoMetrica('imagens', r.imagens),
      cartaoMetrica('falso compr. CSBL', pct(r.falso_compromisso), r.falso_compromisso > 0 ? 'text-rose-300' : 'text-emerald-300'),
      cartaoMetrica('falso compr. MAP', pct(r.falso_compromisso_map)),
      cartaoMetrica('falso compr. Top-1', pct(r.falso_compromisso_top1)),
      cartaoMetrica('disponibilidade', pct(r.disponibilidade)),
      cartaoMetrica('erro med. / p95', `${fmt(r.erro_mediano_comprometido, 1)} / ${fmt(r.erro_p95_comprometido, 1)} m`),
      cartaoMetrica('1ª localização', r.t_primeira_localizacao == null ? '—' : `${fmt(r.t_primeira_localizacao, 0)} s`),
    ].join('');
    renderCriterios($('criterios'), $('veredito'), M.criterios(r, CFG.criterios));
    const dtR = (performance.now() - S.tReal0) / 1000;
    $('txtRitmo').textContent = S.rodando && dtR > 1 ? `ritmo real ${((e.t - S.tSim0) / dtR).toFixed(1)}× ` : '';
  }

  function loop() {
    if (!S.rodando) return;
    const ts = performance.now();
    const dt = Math.min(1.0, (ts - (S.ultimoT || ts)) / 1000);
    S.ultimoT = ts;
    S.acum += dt * S.velocidade;
    if (!S.ocupado && S.acum >= DT) {
      const n = Math.min(Math.floor(S.acum / DT), 50);
      S.acum -= n * DT;
      S.ocupado = true;
      rpc('avancar', { n }).then(aplicarEstado).catch(erroSim).finally(() => (S.ocupado = false));
    }
    if (S.acum > 3) S.acum = 3;                 // não acumula atraso quando o núcleo não acompanha
    setTimeout(loop, 16);                       // temporizador (rAF para quando a aba fica oculta)
  }
  function iniciarLoop() { S.rodando = true; S.ultimoT = 0; S.acum = 0; S.tReal0 = performance.now(); S.tSim0 = S.est.t; $('btnPlay').textContent = '⏸ Pausar'; loop(); }
  function pararLoop() { S.rodando = false; $('btnPlay').textContent = '▶ Continuar'; }
  function erroSim(e) { pararLoop(); $('cargaTexto').textContent = `Erro no núcleo: ${e.message}`; $('barraCarga').classList.remove('hidden'); console.error(e); }
  async function comando(nome, args) { const est = await rpc('comando', { nome, args }); aplicarEstado({ estado: est }); }

  function ligarSim() {
    $('btnAplicar').addEventListener('click', () => criarSessao().catch(erroSim));
    $('btnPlay').addEventListener('click', () => (S.est && S.est.fim ? null : S.rodando ? pararLoop() : iniciarLoop()));
    $('btnPasso').addEventListener('click', () => { if (!S.ocupado) { S.ocupado = true; rpc('avancar', { n: 10 }).then(aplicarEstado).catch(erroSim).finally(() => (S.ocupado = false)); } });
    document.querySelectorAll('[data-camada]').forEach((c) => c.addEventListener('change', () => { S.camadas[c.dataset.camada] = c.checked; if (S.est) painelSim(); }));
    document.querySelectorAll('[data-clique]').forEach((b) => b.addEventListener('click', () => { S.clique = b.dataset.clique; document.querySelectorAll('[data-clique]').forEach((x) => x.classList.toggle('btn-on', x === b)); }));
    document.querySelectorAll('[data-gnss]').forEach((b) => b.addEventListener('click', () => S.est && comando('gnss', [b.dataset.gnss])));
    $('btnGiroE').addEventListener('click', () => S.est && comando('girar', [15]));
    $('btnGiroD').addEventListener('click', () => S.est && comando('girar', [-15]));
    $('btnAuto').addEventListener('click', () => S.est && comando('piloto_automatico', []));
    $('btnReiniciarCrenca').addEventListener('click', () => S.est && comando('reiniciar_crenca', []));
    const cv = $('cvMapa');
    const xy = (ev) => { const r = cv.getBoundingClientRect(); const m = CFG.mapa.meta; return [((ev.clientX - r.left) / r.width) * m.W * m.res_m, (1 - (ev.clientY - r.top) / r.height) * m.H * m.res_m]; };
    cv.addEventListener('mousemove', (ev) => { if (!CFG) return; const [x, y] = xy(ev); const [la, lo] = M.latLonDeXy(CFG.mapa.meta, x, y); $('txtCursor').textContent = `${la.toFixed(5)}, ${lo.toFixed(5)} · (${x.toFixed(0)}, ${y.toFixed(0)}) m`; });
    cv.addEventListener('click', (ev) => {
      if (!S.est || S.clique === 'nenhum') return;
      const [x, y] = xy(ev);
      comando(S.clique === 'waypoint' ? 'waypoint' : 'teleportar', [x, y]);
    });
    $('btnExpJson').addEventListener('click', async () => baixar(`registro_csbl_${S.cenario.id}_seed${$('inSeed').value}.json`, JSON.stringify(await registroCompleto(), null, 1), 'application/json'));
    $('btnExpCsv').addEventListener('click', async () => {
      const reg = await registroCompleto();
      const cols = ['t', 'estado', 'raio', 'area', 'q', 'n_hip', 'seguidas', 'score_max', 'est_x', 'est_y', 'lat_est', 'lon_est', 'sigma_m', 'gnss_x', 'gnss_y', 'lat', 'lon', 'erro', 'erro_map', 'erro_top1', 'cobre'];
      baixar(`registro_csbl_${S.cenario.id}.csv`, [cols.join(',')].concat(reg.regs.map((r) => cols.map((c) => r[c]).join(','))).join('\n'), 'text/csv');
    });
    $('btnParaAnalise').addEventListener('click', async () => { carregarAnalise(await registroCompleto(), 'registro da simulação atual'); document.querySelector('[data-aba="analise"]').click(); });
    $('btnFoto').addEventListener('click', localizarFoto);
  }
  async function registroCompleto() {
    const reg = await rpc('registro');
    reg.mapa = { ...CFG.mapa.meta, largura_m: CFG.mapa.meta.W * CFG.mapa.meta.res_m, altura_m: CFG.mapa.meta.H * CFG.mapa.meta.res_m, url: `${CFG.mapa.pasta}/referencia_rgb.jpg` };
    reg.configuracao = S.config.id;
    return reg;
  }
  function baixar(nome, texto, tipo) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([texto], { type: tipo })); a.download = nome; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  async function localizarFoto() {
    const arq = $('inFoto').files[0];
    if (!arq) { $('resFoto').textContent = 'Escolha uma foto.'; return; }
    $('resFoto').textContent = 'Casando com o mapa…';
    const bytes = new Uint8Array(await arq.arrayBuffer());
    const r = await rpc('foto', { bytes, altitude: +$('inFotoAlt').value, fov: +$('inFotoFov').value, yaw: +$('inFotoYaw').value });
    if (r.erro) { $('resFoto').textContent = r.erro; return; }
    S.fotos = r.candidatos;
    const m = r.margem;
    $('resFoto').innerHTML = `Recorte de ${r.recorte_px} px (${r.largura_m} m). ` +
      (m != null && m < 0.05 ? '<span class="text-amber-300">Candidatos quase empatados: a foto sozinha é ambígua.</span>' : '') +
      '<br>' + r.candidatos.map((c, i) => `F${i + 1}: ${c.lat.toFixed(5)}, ${c.lon.toFixed(5)} · NCC ${c.ncc.toFixed(3)}`).join('<br>');
    if (S.est) painelSim();
  }

  // ================================================================== ANALISAR VOO
  let grafAn = null;
  const imgAn = new Image();
  function carregarAnalise(reg, origem) {
    const regs = reg.regs || [];
    if (!regs.length) { $('txtAnalise').textContent = 'Arquivo sem registros (regs).'; return; }
    const rOk = (reg.config && reg.config.r_ok) || 60;
    const res = M.resumoVoo(regs, rOk);
    const crit = M.criterios(res, CFG && CFG.criterios);
    $('analiseCorpo').classList.remove('hidden');
    $('txtAnalise').textContent = `${origem}: ${regs.length} imagens.`;
    renderCriterios($('anCriterios'), $('anVeredito'), crit);
    // conferência com o resumo gravado pelo Python
    if (reg.resumo) {
      const chaves = ['falso_compromisso', 'disponibilidade', 'erro_mediano_comprometido', 't_primeira_localizacao'];
      const dif = chaves.filter((k) => !(reg.resumo[k] == null && res[k] == null) && Math.abs((reg.resumo[k] ?? NaN) - (res[k] ?? NaN)) > 0.011);
      $('anConferencia').innerHTML = dif.length
        ? `<span class="text-rose-300">Diverge do resumo gravado em: ${dif.join(', ')}</span>`
        : '<span class="text-emerald-300">✔ Métricas recalculadas aqui conferem com o resumo gravado pelo Python.</span>';
    }
    const mapa = reg.mapa || {};
    const meta = { largura_m: mapa.largura_m || mapa.W * mapa.res_m, altura_m: mapa.altura_m || mapa.H * mapa.res_m };
    const pontos = regs.filter((r) => M.comprometido(r.estado)).map((r) => ({ x: r.est_x, y: r.est_y, estado: r.estado, falso: r.erro > rOk }));
    const trilha = regs.filter((r) => r.gnss_x != null).map((r) => [r.gnss_x, r.gnss_y]);
    const pinta = () => desenharMapa($('cvAnalise'), meta, imgAn, { trilhaReal: trilha, pontos }, {});
    imgAn.onload = pinta; imgAn.src = mapa.imagem || mapa.url || '';
    pinta();
    if (!grafAn) grafAn = novoGrafico($('grafAnalise'));
    graficoLimpar(grafAn);
    regs.forEach((f) => graficoAdd(grafAn, f));
    grafAn.update();
    const ev = reg.eventos || [];
    $('anEventos').innerHTML = ev.length ? ev.map((e) => `<div class="${TIPO_COR[e.tipo] || ''}">${fmt(e.t, 1)} s · ${e.tipo} · ${esc(textoEvento(e))}</div>`).join('')
      : eventosDeRegs(regs, rOk).map((t) => `<div>${esc(t)}</div>`).join('');
  }
  function eventosDeRegs(regs, rOk) {
    const out = []; let ant = null, falso = false;
    for (const r of regs) {
      if (r.estado !== ant) { out.push(`${fmt(r.t, 1)} s · ${ant || 'INÍCIO'} → ${r.estado} · raio ${fmt(r.raio, 0)} m`); ant = r.estado; }
      const f = M.comprometido(r.estado) && r.erro > rOk;
      if (f && !falso) out.push(`${fmt(r.t, 1)} s · FALSO COMPROMISSO · erro ${fmt(r.erro, 0)} m`);
      falso = f;
    }
    return out;
  }
  $('btnExemplo').addEventListener('click', async () => {
    try { carregarAnalise(await (await fetch('dados/exemplo_replay_web.json')).json(), 'exemplo (voo simulado gravado, mapa real)'); }
    catch (e) { $('txtAnalise').textContent = `Não foi possível abrir o exemplo: ${e.message}`; }
  });
  $('inAnalise').addEventListener('change', async (ev) => {
    const f = ev.target.files[0]; if (!f) return;
    try { carregarAnalise(JSON.parse(await f.text()), f.name); } catch (e) { $('txtAnalise').textContent = `Não foi possível ler: ${e.message}`; }
  });

  // ================================================================== AO VIVO (rosbridge)
  const V = { ws: null, frames: [], eventos: [], verdade: null, hist: [], overlay: null, mapa: null, img: new Image(), ant: null, falso: false, tloc: null };
  const stampS = (h) => (h && h.stamp ? h.stamp.sec + h.stamp.nanosec * 1e-9 : null);
  function guardarVerdade(t, xy) {           // histórico por instante: o erro usa a verdade do MESMO instante da imagem
    V.verdade = xy;
    if (t == null) return;
    if (V.hist.length && t < V.hist[V.hist.length - 1][0]) V.hist = [];
    V.hist.push([t, xy]); if (V.hist.length > 6000) V.hist.splice(0, 1000);
  }
  function verdadeEm(t) {
    if (!V.hist.length || t == null) return V.verdade;
    let lo = 0, hi = V.hist.length - 1;
    while (lo < hi) { const m = (lo + hi) >> 1; if (V.hist[m][0] < t) lo = m + 1; else hi = m; }
    const c = [lo - 1, lo].filter((i) => i >= 0 && i < V.hist.length);
    const i = c.reduce((a, b) => (Math.abs(V.hist[a][0] - t) <= Math.abs(V.hist[b][0] - t) ? a : b));
    return Math.abs(V.hist[i][0] - t) < 1.0 ? V.hist[i][1] : V.verdade;
  }
  function mapaVivo() { return V.mapa || (CFG && { ...CFG.mapa.meta, largura_m: CFG.mapa.meta.W * CFG.mapa.meta.res_m, altura_m: CFG.mapa.meta.H * CFG.mapa.meta.res_m }); }
  function eventoVivo(t, tipo, txt, cls) { V.eventos.push({ t, tipo, txt }); $('vivoEventos').insertAdjacentHTML('afterbegin', `<div class="${cls || ''}">${fmt(t, 1)} s · ${tipo} · ${esc(txt)}</div>`); }
  function painelVivo() {
    const meta = mapaVivo(); if (!meta) return;
    const f = V.frames[V.frames.length - 1];
    desenharMapa($('cvVivo'), meta, V.img, {
      overlay: V.overlay, trilhaReal: V.frames.filter((x) => x.gnss_x != null).map((x) => [x.gnss_x, x.gnss_y]),
      trilhaEst: V.frames.filter((x) => M.comprometido(x.estado)).map((x) => [x.est_x, x.est_y]),
      hipoteses: f && f.hipoteses, map: f && [f.map_x, f.map_y], est: f && [f.est_x, f.est_y], estComprometido: f && M.comprometido(f.estado),
      drone: V.verdade && { x: V.verdade[0], y: V.verdade[1], yaw: 0 },
    }, {});
    const comVerdade = V.frames.filter((x) => x.erro != null);
    const r = M.resumoVoo(comVerdade.length === V.frames.length ? V.frames : comVerdade, 60);
    $('vivoMetricas').innerHTML = [cartaoMetrica('imagens', V.frames.length), cartaoMetrica('estado', f ? f.estado : '—'),
      cartaoMetrica('falso compr.', pct(r.falso_compromisso)), cartaoMetrica('disponibilidade', pct(r.disponibilidade)),
      cartaoMetrica('erro atual', f && f.erro != null ? fmt(f.erro, 1, ' m') : 'sem verdade'), cartaoMetrica('raio Cₖ', f ? fmt(f.raio, 0, ' m') : '—')].join('');
    if (comVerdade.length) renderCriterios($('vivoCriterios'), $('vivoVeredito'), M.criterios(r, CFG && CFG.criterios));
  }
  function aoEstado(d) {
    const meta = mapaVivo();
    const f = { t: d.t, estado: d.estado, raio: d.raio, area: d.area, q: d.q, seguidas: d.seguidas, n_hip: (d.hipoteses || []).length,
      hipoteses: d.hipoteses, est_x: d.est_xy[0], est_y: d.est_xy[1], map_x: d.map_xy[0], map_y: d.map_xy[1],
      lat_est: d.est_latlon ? d.est_latlon[0] : d.lat, lon_est: d.est_latlon ? d.est_latlon[1] : d.lon, score_max: d.score_max };
    const vd = verdadeEm(d.t);
    if (vd) {
      f.gnss_x = vd[0]; f.gnss_y = vd[1];
      f.erro = Math.hypot(f.est_x - f.gnss_x, f.est_y - f.gnss_y); f.erro_map = Math.hypot(f.map_x - f.gnss_x, f.map_y - f.gnss_y);
    }
    V.frames.push(f);
    if (f.estado !== V.ant) { eventoVivo(f.t, 'TRANSICAO', `${V.ant || 'INICIO'} → ${f.estado} · raio ${fmt(f.raio, 0)} m${f.erro != null ? ` · erro ${fmt(f.erro, 1)} m` : ''}`); V.ant = f.estado; }
    if (f.erro != null) {
      if (V.tloc == null && f.estado === 'LOCALIZADO' && f.erro <= 60) { V.tloc = f.t; eventoVivo(f.t, 'PRIMEIRA_LOCALIZACAO_CORRETA', `erro ${fmt(f.erro, 1)} m`, 'text-emerald-300'); }
      const falso = M.comprometido(f.estado) && f.erro > 60;
      if (falso && !V.falso) eventoVivo(f.t, 'FALSO_COMPROMISSO_INICIO', `erro ${fmt(f.erro, 0)} m`, 'text-rose-300');
      if (!falso && V.falso) eventoVivo(f.t, 'FALSO_COMPROMISSO_FIM', '', 'text-rose-200');
      V.falso = falso;
    }
    if (meta) painelVivo();
  }
  function aoCrenca(msg) {
    const w = msg.info.width, h = msg.info.height, src = msg.data;
    const u8 = new Uint8Array(w * h);
    for (let l = 0; l < h; l++) for (let c = 0; c < w; c++) u8[(h - 1 - l) * w + c] = Math.round(2.55 * Math.max(0, src[l * w + c]));
    V.overlay = camadaCrenca([h, w], u8, null);
  }
  function conectar() {
    if (V.ws) { V.ws.close(); return; }
    const url = $('inWs').value.trim();
    if (location.protocol === 'https:' && url.startsWith('ws://') && !/^ws:\/\/(localhost|127\.0\.0\.1)/.test(url)) {
      $('txtVivo').textContent = 'Bloqueado: página em HTTPS não pode abrir ws:// de outra máquina. Abra a página localmente ou use wss://.'; return;
    }
    Object.assign(V, { frames: [], eventos: [], verdade: null, hist: [], overlay: null, ant: null, falso: false, tloc: null });
    $('vivoEventos').innerHTML = '';
    const ws = new WebSocket(url);
    V.ws = ws;
    $('txtVivo').textContent = `conectando a ${url}…`;
    ws.onopen = () => {
      $('txtVivo').textContent = `conectado a ${url}`; $('btnConectar').textContent = 'Desconectar'; $('btnExpVivo').disabled = false;
      const sub = (topic, type) => ws.send(JSON.stringify({ op: 'subscribe', topic, type }));
      sub('/csbl/estado', 'std_msgs/msg/String');
      sub('/csbl/crenca', 'nav_msgs/msg/OccupancyGrid');
      const v = $('selVerdade').value;
      if (v) { const [t, ty] = v.split('|'); sub(t, ty); }
    };
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.op !== 'publish') return;
      if (m.topic === '/csbl/estado') aoEstado(JSON.parse(m.msg.data));
      else if (m.topic === '/csbl/crenca') aoCrenca(m.msg);
      else if (m.msg.latitude != null) { if (m.msg.status && m.msg.status.status >= 0) guardarVerdade(stampS(m.msg.header), M.xyDeLatLon(mapaVivo(), m.msg.latitude, m.msg.longitude)); }
      else if (m.msg.pose) guardarVerdade(stampS(m.msg.header), [m.msg.pose.position.x, m.msg.pose.position.y]);
    };
    ws.onerror = () => { $('txtVivo').textContent = `falha na conexão com ${url}`; };
    ws.onclose = () => { V.ws = null; $('btnConectar').textContent = 'Conectar'; $('txtVivo').textContent += ' · desconectado'; };
  }
  $('btnConectar').addEventListener('click', conectar);
  $('btnExpVivo').addEventListener('click', () => {
    const regs = V.frames.filter((f) => f.erro != null);
    baixar('registro_csbl_ao_vivo.json', JSON.stringify({ tipo: 'csbl_registro_ao_vivo', versao: 1, config: { r_ok: 60 }, mapa: mapaVivo(),
      resumo: M.resumoVoo(regs, 60), eventos: V.eventos, regs }, null, 1), 'application/json');
  });
  $('selMapaVivo').addEventListener('change', (e) => { if (e.target.value === 'arquivo') $('inMapaVivo').click(); else { V.mapa = null; V.img.src = imgMapa.src; painelVivo(); } });
  $('inMapaVivo').addEventListener('change', async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const j = JSON.parse(await f.text()); V.mapa = j.mapa || j; V.img.src = V.mapa.imagem; V.img.onload = painelVivo;
  });

  // ================================================================== VALIDAÇÃO
  function montarValidacao() {
    const ic = (c, k) => `${pct(c.ic95[k].valor)} <span class="text-slate-500">[${(100 * c.ic95[k].ic95[0]).toFixed(1)}–${(100 * c.ic95[k].ic95[1]).toFixed(1)}]</span>`;
    $('tbValidacao').innerHTML = CFG.configuracoes.map((c) => `<tr class="border-b border-slate-800 ${c.recomendada ? 'bg-cyan-500/10' : ''}">
      <td class="p-1.5 font-sans">${esc(rotuloConfig(c))}</td><td class="p-1.5">${ic(c, 'fc_csbl')}</td><td class="p-1.5">${ic(c, 'fc_map')}</td><td class="p-1.5">${ic(c, 'fc_top1')}</td>
      <td class="p-1.5">${ic(c, 'disponibilidade')}</td><td class="p-1.5">${ic(c, 'cobertura')}</td><td class="p-1.5">${fmt(c.avaliacao.erro_mediano_csbl, 1)} m</td>
      <td class="p-1.5">${c.avaliacao.voos_localizados} · ${fmt(c.avaliacao.tempo_mediano_ate_localizar_s, 0)} s</td></tr>`).join('');
    $('txtValidacao').innerHTML = [
      'As salvaguardas (relocalização exige 3 imagens; RASTREANDO só com raio ≤ 180 m) reduzem o falso compromisso em ~5× nos dois pares de datas, com pouca perda de disponibilidade.',
      'Os erros que sobram vêm do primeiro compromisso (ex.: voo semente 10): três conjuntos pequenos seguidos no lugar errado. α menor reduz esse risco à custa de disponibilidade.',
      'A 120 m (limite legal geral), uma imagem sozinha quase nunca identifica o lugar (Top-1 erra ~78%); a fusão temporal ainda localiza a maioria dos voos, mais devagar.',
      '<span class="text-amber-300">Limitação: a câmera é simulada a partir de outra imagem de satélite (10 m/px); a câmera real de um drone tem outra resolução, perspectiva e iluminação. A validação final exige voos reais (aba Checklist e docs/TESTE_DRONE.md).</span>',
    ].map((t) => `<p>• ${t}</p>`).join('');
  }
  async function conferir() {
    $('resConferir').textContent = 'Rodando 3 voos de 120 s no navegador…';
    const rec = CFG.configuracoes.find((c) => c.recomendada);
    const qj = await (await fetch(rec.qhat)).text();
    const linhas = [];
    let ok = true;
    for (const ref of CFG.referencia_nativa) {
      const r = await rpc('validar', { pasta_mapa: PASTA_PY, textura: rec.textura, qhat_json: qj, seed: ref.seed, duracao: ref.duracao, est_extra: rec.est_extra, altitude: rec.altitude });
      const ks = ['falso_compromisso', 'disponibilidade', 'erro_mediano_comprometido', 't_primeira_localizacao', 'falso_compromisso_map'];
      const igual = ks.every((k) => (r[k] == null && ref.resumo[k] == null) || Math.abs(r[k] - ref.resumo[k]) < 0.02);
      ok = ok && igual;
      linhas.push(`<div class="${igual ? 'text-emerald-300' : 'text-rose-300'}">${igual ? '✔' : '✘'} semente ${ref.seed}: navegador FC ${pct(r.falso_compromisso)}, disp ${pct(r.disponibilidade)}, erro med ${fmt(r.erro_mediano_comprometido, 2)} m, 1ª loc ${fmt(r.t_primeira_localizacao, 0)} s · Python nativo FC ${pct(ref.resumo.falso_compromisso)}, disp ${pct(ref.resumo.disponibilidade)}, erro med ${fmt(ref.resumo.erro_mediano_comprometido, 2)} m, 1ª loc ${fmt(ref.resumo.t_primeira_localizacao, 0)} s</div>`);
      $('resConferir').innerHTML = linhas.join('');
    }
    $('resConferir').insertAdjacentHTML('beforeend', `<div class="mt-1 font-bold ${ok ? 'text-emerald-300' : 'text-amber-300'}">${ok ? 'Navegador reproduz o Python nativo.' : 'Há diferenças (versões de NumPy/SciPy/OpenCV diferentes no Pyodide); veja os voos acima.'}</div>`);
    window.__conferencia = { ok, linhas: linhas.length };
  }
  $('btnConferir').addEventListener('click', () => conferir().catch((e) => ($('resConferir').textContent = `Erro: ${e.message}`)));

  // ================================================================== CHECKLIST
  const CHECK = [
    ['Documentação e segurança', ['Drone cadastrado na ANAC (SISANT) e piloto habilitado', 'Acesso ao espaço aéreo solicitado no SARPAS (atenção ao SBPV)', 'Área de voo sem pessoas e com linha de visada', 'Piloto de segurança e plano de emergência definidos']],
    ['Equipamento', ['Câmera fixa apontando para baixo (gimbal −90°)', 'Calibração da câmera (FOV do lado menor; K e D, se possível) em camera.json', 'Medida de altura sobre o solo (telêmetro ou barômetro − terreno)', 'Odometria independente do GNSS (fluxo óptico ou VIO)', 'Relógio único para imagens e telemetria']],
    ['Mapa e calibração', ['Mapa de referência da área com resolução compatível com a altitude', 'Mapa de data diferente do voo (para haver diferença real)', 'q̂ calibrado para o mapa, a altitude e a câmera usados', 'Salvaguardas ligadas (n_reloc = 3, raio_max_rastreio = 180 m)']],
    ['Durante o voo', ['GNSS ligado (é a verdade para avaliar)', 'Altitude constante na faixa calibrada', 'Gravação ativa: imagens ≥ 1 Hz, IMU/rumo/odometria ≥ 10 Hz, GNSS', 'Monitor ao vivo conectado (opcional)']],
    ['Depois do voo', ['Converter para telemetria.csv + imagens.csv (formato de tools/replay_voo.py)', 'Rodar tools/replay_voo.py e abrir replay_web.json na aba Analisar voo', 'Veredito APTO em vários voos antes de qualquer teste em malha fechada']],
  ];
  const CHAVE = 'csbl_checklist_v1';
  const lerCheck = () => { try { return JSON.parse(localStorage.getItem(CHAVE) || '{}'); } catch { return {}; } };
  const gravarCheck = (o) => { try { localStorage.setItem(CHAVE, JSON.stringify(o)); } catch { /* armazenamento indisponível */ } };
  function montarChecklist() {
    const est = lerCheck();
    let total = 0, feitos = 0;
    $('checklist').innerHTML = CHECK.map(([grupo, itens], gi) => `<div class="bg-slate-950/60 border border-slate-800 rounded p-2"><div class="rot mb-1">${esc(grupo)}</div>${itens.map((t, ii) => {
      const k = `${gi}.${ii}`; total++; if (est[k]) feitos++;
      return `<label class="flex gap-2 text-[12px] py-0.5"><input type="checkbox" data-check="${k}" ${est[k] ? 'checked' : ''}> <span>${esc(t)}</span></label>`;
    }).join('')}</div>`).join('');
    $('txtProgresso').textContent = `${feitos}/${total} itens`;
    document.querySelectorAll('[data-check]').forEach((c) => c.addEventListener('change', () => { const e = lerCheck(); e[c.dataset.check] = c.checked; gravarCheck(e); montarChecklist(); }));
  }
  $('btnLimparCheck').addEventListener('click', () => { gravarCheck({}); montarChecklist(); });

  // ================================================================== início
  async function iniciar() {
    S.grafico = novoGrafico($('grafico'));
    montarChecklist();
    CFG = await (await fetch('dados/configuracoes.json')).json();
    imgMapa.src = `${CFG.mapa.pasta}/referencia_rgb.jpg`;
    V.img.src = imgMapa.src;
    imgMapa.onload = () => { if (S.est) painelSim(); };
    montarControles(); ligarSim(); montarValidacao();
    pronto.dados = true;
    const info = await rpc('iniciar');
    pronto.nucleo = true;
    $('btnAplicar').disabled = false; $('btnAplicar').textContent = 'Aplicar e reiniciar voo';
    $('btnConferir').disabled = false;
    window.__estacao = { info, pronto };
    await criarSessao();
  }
  iniciar().catch((e) => { $('cargaTexto').textContent = `Erro ao iniciar: ${e.message}`; console.error(e); });
  window.__S = S; window.__V = V; window.__rpc = rpc;   // diagnóstico pelo console
})();
