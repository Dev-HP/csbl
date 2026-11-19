/* Worker da Estação CSBL: roda o núcleo Python do projeto (csbl_ros.core) via Pyodide, fora da
 * thread da interface. Protocolo: {id, cmd, args} -> {id, ok, dados, buffers} */
importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');

let py = null;
const BASE = new URL('../', self.location.href);          // raiz do site (o worker fica em js/)
const MANIFESTO = new URL('py/manifesto.json', BASE);      // arquivos Python e de dados para o FS do Pyodide

function progresso(etapa, frac) { postMessage({ progresso: { etapa, frac } }); }

async function iniciar() {
  progresso('Carregando Python (Pyodide)…', 0.05);
  py = await loadPyodide();
  progresso('Carregando NumPy, SciPy e OpenCV…', 0.35);
  await py.loadPackage(['numpy', 'scipy', 'opencv-python']);
  progresso('Instalando o núcleo CSBL e os mapas…', 0.75);
  const man = await (await fetch(MANIFESTO, { cache: 'no-cache' })).json();
  for (const arq of man.arquivos) {
    const resp = await fetch(new URL(arq.url, BASE), { cache: 'no-cache' });   // sempre o núcleo atual
    if (!resp.ok) throw new Error(`não encontrei ${arq.url} (${resp.status})`);
    const dados = new Uint8Array(await resp.arrayBuffer());
    const dir = arq.destino.split('/').slice(0, -1).join('/');
    py.FS.mkdirTree(dir);
    py.FS.writeFile(arq.destino, dados);
  }
  py.runPython(`import sys; sys.path.insert(0, '/home/pyodide')`);
  py.runPython(`import sessao`);
  progresso('Pronto', 1);
  return { versao_python: py.runPython('import sys; sys.version.split()[0]'), nucleo: man.nucleo };
}

const bytesDe = (proxy) => {
  if (proxy === undefined || proxy === null) return null;
  const u8 = proxy.toJs();
  proxy.destroy && proxy.destroy();
  return u8 ? new Uint8Array(u8) : null;
};

const cmds = {
  iniciar,
  async criar(a) {
    py.globals.set('_aj', JSON.stringify(a));
    py.runPython(`
import json, sessao
_d = json.loads(_aj)
S = sessao.Sessao(_d['pasta_mapa'], _d['textura'], _d['qhat_json'], _d['cenario'], _d.get('est_extra') or {},
                  seed=int(_d['seed']), velocidade=float(_d['velocidade']), altitude=float(_d['altitude']),
                  duracao=float(_d['duracao']))
`);
    return JSON.parse(py.runPython('S.grade()'));
  },
  async avancar(a) {
    const est = JSON.parse(py.runPython(`S.avancar(${Math.max(0, a.n | 0)})`));
    const buffers = {};
    if (est.nova_imagem || a.forcar_buffers) {
      buffers.crenca = bytesDe(py.runPython('S.crenca_u8()'));
      buffers.conjunto = bytesDe(py.runPython('S.conjunto_u8()'));
      buffers.camera = bytesDe(py.runPython('S.camera_u8()'));
      buffers.patch = bytesDe(py.runPython('S.patch_u8()'));
      est.trilhas = JSON.parse(py.runPython('S.trilhas()'));
    }
    return { estado: est, buffers };
  },
  async comando(a) {
    py.globals.set('_cj', JSON.stringify(a.args || []));
    py.runPython(`S.${a.nome}(*json.loads(_cj))`);
    return JSON.parse(py.runPython('json.dumps(S.estado_atual(False))'));
  },
  async registro() { return JSON.parse(py.runPython('S.registro()')); },
  async foto(a) {
    py.globals.set('_foto', a.bytes);   // JsProxy de Uint8Array
    return JSON.parse(py.runPython(
      `sessao.localizar_foto(S.mapa, bytes(_foto.to_py()), ${+a.altitude}, ${+a.fov}, ${+a.yaw})`));
  },
  async validar(a) {
    py.globals.set('_aj', JSON.stringify(a));
    return JSON.parse(py.runPython(`
import json, sessao
_d = json.loads(_aj)
sessao.voo_validacao(_d['pasta_mapa'], _d['textura'], _d['qhat_json'], int(_d['seed']), float(_d['duracao']),
                     _d.get('est_extra') or {}, float(_d.get('altitude', 300.0)))`));
  },
};

onmessage = async (ev) => {
  const { id, cmd, args } = ev.data;
  try {
    const dados = await cmds[cmd](args || {});
    const transf = [];
    if (dados && dados.buffers) for (const b of Object.values(dados.buffers)) if (b) transf.push(b.buffer);
    postMessage({ id, ok: true, dados }, transf);
  } catch (e) {
    postMessage({ id, ok: false, erro: String(e && e.message || e) });
  }
};
