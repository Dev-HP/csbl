/* Métricas e critérios de campo do CSBL — MESMAS definições de tools/replay_voo.py e tools/_web.py.
 * Funciona no navegador (window.CSBLMetricas) e no Node (module.exports), para o teste automático
 * test/test_web.py comparar estes resultados com os do Python. */
(function (raiz, fabrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabrica();
  else raiz.CSBLMetricas = fabrica();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const COMPROMETIDO = ['LOCALIZADO', 'RASTREANDO', 'GNSS'];
  const CRITERIOS = {
    falso_compromisso_max: 0.0,
    erro_mediano_max_m: 10.0,
    disponibilidade_min: 0.5,
    exige_localizacao: true,
  };
  const R_TERRA = 6378137.0;

  const comprometido = (estado) => COMPROMETIDO.includes(estado);

  /* Igual a numpy.percentile (interpolação linear). */
  function percentil(valores, p) {
    if (!valores.length) return null;
    const v = [...valores].sort((a, b) => a - b);
    const pos = (v.length - 1) * (p / 100);
    const i = Math.floor(pos), f = pos - i;
    return i + 1 < v.length ? v[i] + f * (v[i + 1] - v[i]) : v[i];
  }
  const mediana = (valores) => percentil(valores, 50);

  /* regs: [{t, estado, erro?, erro_map?}] -> mesmo dicionário de replay_voo.resumo() */
  function resumoVoo(regs, rOk) {
    rOk = rOk == null ? 60 : rOk;
    const n = regs.length;
    const com = regs.map((r) => comprometido(r.estado));
    const out = { imagens: n, disponibilidade: n ? com.filter(Boolean).length / n : null };
    if (n && regs[0].erro != null) {
      let fc = 0, fcMap = 0;
      const eCom = [];
      regs.forEach((r, i) => {
        if (com[i] && r.erro > rOk) fc++;
        if (r.erro_map > rOk) fcMap++;
        if (com[i]) eCom.push(r.erro);
      });
      out.falso_compromisso = fc / n;
      out.falso_compromisso_map = fcMap / n;
      out.erro_mediano_comprometido = eCom.length ? mediana(eCom) : null;
      out.erro_p95_comprometido = eCom.length ? percentil(eCom, 95) : null;
      const loc = regs.find((r) => r.estado === 'LOCALIZADO' && r.erro <= rOk);
      out.t_primeira_localizacao = loc ? loc.t : null;
    }
    return out;
  }

  function criterios(resumo, c) {
    c = c || CRITERIOS;
    const fc = resumo.falso_compromisso, em = resumo.erro_mediano_comprometido;
    const disp = resumo.disponibilidade, tl = resumo.t_primeira_localizacao;
    const itens = [
      { nome: 'falso_compromisso', ok: fc != null && fc <= c.falso_compromisso_max, valor: fc, limite: c.falso_compromisso_max },
      { nome: 'erro_mediano_comprometido', ok: em != null && em <= c.erro_mediano_max_m, valor: em, limite: c.erro_mediano_max_m },
      { nome: 'disponibilidade', ok: disp != null && disp >= c.disponibilidade_min, valor: disp, limite: c.disponibilidade_min },
      { nome: 'localizou', ok: tl != null || !c.exige_localizacao, valor: tl, limite: null },
    ];
    return { itens, apto: itens.every((i) => i.ok) };
  }

  /* Mesma aproximação equiretangular de MapaGeo.latlon / xy_de_latlon. */
  function xyDeLatLon(mapa, lat, lon) {
    const rad = Math.PI / 180;
    return [(lon - mapa.lon0) * rad * R_TERRA * Math.cos(mapa.lat0 * rad), (lat - mapa.lat0) * rad * R_TERRA];
  }
  function latLonDeXy(mapa, x, y) {
    const grau = 180 / Math.PI;
    return [mapa.lat0 + (y / R_TERRA) * grau, mapa.lon0 + (x / (R_TERRA * Math.cos(mapa.lat0 * Math.PI / 180))) * grau];
  }

  return { COMPROMETIDO, CRITERIOS, comprometido, percentil, mediana, resumoVoo, criterios, xyDeLatLon, latLonDeXy };
});
