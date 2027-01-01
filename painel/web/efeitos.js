'use strict';
// A cara do painel, ícones, marca, curvas de nível, hélice de luz e a busca (⌘K).
// Carrega antes do app.js; usa h(), D e as rotas de lá só depois que a tela abre.
function vestir(modo) {
  try { if (modo) localStorage.setItem('aparencia', modo); document.documentElement.dataset.tema = localStorage.getItem('aparencia') || 'escuro'; } catch { document.documentElement.dataset.tema = modo || 'escuro'; }
}
vestir();
const ehEscuro = () => { const t = document.documentElement.dataset.tema; return t === 'escuro' || (t === 'sistema' && matchMedia('(prefers-color-scheme: dark)').matches); };

// Ícones do Lucide (lucide.dev, licença ISC).
const ICONES = {
  painel: '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
  novo: '<path d="m12.296 3.464 3.02 3.956"/><path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3z"/><path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="m6.18 5.276 3.1 3.899"/>',
  equipe: '<path d="M18 21a8 8 0 0 0-16 0"/><circle cx="10" cy="8" r="5"/><path d="M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3"/>',
  empresa: '<path d="M10 12h4"/><path d="M10 8h4"/><path d="M14 21v-3a2 2 0 0 0-4 0v3"/><path d="M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-2"/><path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16"/>',
  ajustes: '<path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/>',
  quadro: '<rect width="6" height="14" x="3" y="3" rx="1"/><rect width="6" height="9" x="9" y="3" rx="1"/><rect width="6" height="18" x="15" y="3" rx="1"/>',
  estilos: '<circle cx="12" cy="12" r="9"/><circle cx="8.500" cy="10" r="1"/><circle cx="12" cy="7.500" r="1"/><circle cx="15.500" cy="10" r="1"/><path d="M12 21c-2-2 0-4 2-4h4"/>',
  resultados: '<path d="M3 3v18h18"/><path d="M8 17v-4"/><path d="M13 17V8"/><path d="M18 17V5"/>',
  busca: '<path d="m21 21-4.34-4.34"/><circle cx="11" cy="11" r="8"/>',
  fala: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 8h8"/><path d="M8 12h5"/>',
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  lua: '<path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/>',
  seta: '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  feito: '<path d="M20 6 9 17l-5-5"/>',
  dentro: '<path d="m9 18 6-6-6-6"/>',
  maquina: '<path d="m9 10 2 2 4-4"/><rect width="20" height="14" x="2" y="3" rx="2"/><path d="M12 17v4"/><path d="M8 21h8"/>'};
function desenho(caixa, dentro, classe) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', caixa); s.setAttribute('aria-hidden', 'true'); s.setAttribute('class', classe); s.innerHTML = dentro; return s;
}
const icone = n => desenho('0 0 24 24', ICONES[n], 'icone');
/** A bolinha prateada do botão principal: no toque do mouse, uma seta sai e outra entra. */
const orbe = () => { const o = document.createElement('span'); o.className = 'orbe'; o.setAttribute('aria-hidden', 'true'); o.append(icone('seta'), icone('seta')); return o; };
let nMarca = 0;
/** O símbolo: um A de metal com o play no vão da letra. */
function marca() {
  const i = ++nMarca;
  return desenho('4 4 40 40', `<defs><linearGradient id="mt${i}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#c9ccd6"/><stop offset=".55" stop-color="#7d8293"/><stop offset=".8" stop-color="#eef0f6"/><stop offset="1" stop-color="#a4a9b8"/></linearGradient><linearGradient id="ir${i}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#e7a0be"/><stop offset="1" stop-color="#9a8cf2"/></linearGradient></defs><path d="M8.5 39 L24 9 L39.500 39" fill="none" stroke="url(#mt${i})" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/><path d="M20.500 26.500 L30 32.500 L20.500 38.500 Z" fill="url(#ir${i})" stroke="url(#ir${i})" stroke-width="2" stroke-linejoin="round"/>`, 'simbolo');
}
function topografia() {
  const curva = (cx, cy, r, f) => Array.from({length: 49}, (_, i) => { const t = i / 24 * Math.PI, o = 1 + .12 * Math.sin(3 * t + f) + .07 * Math.cos(5 * t - f * 1.3) + .04 * Math.sin(7 * t + r / 40);
    return `${i ? 'L' : 'M'}${(cx + Math.cos(t) * r * o * 1.25).toFixed(1)} ${(cy + Math.sin(t) * r * o).toFixed(1)}`; }).join('') + 'Z';
  const s = desenho('0 0 1100 620', [[180, 160, 9, .3], [620, 420, 11, 1.7], [900, 120, 7, 2.9]].flatMap(([x, y, n, f]) => Array.from({length: n}, (_, i) =>
    `<path d="${curva(x, y, 26 + i * 30, f + i * .22)}" stroke-width="${i % 4 === 3 ? 1.2 : .6}" opacity="${i % 4 === 3 ? .55 : .32}"/>`)).join(''), 'topografia');
  s.setAttribute('preserveAspectRatio', 'xMidYMid slice'); return s;
}

// ---------- hélice: duas fitas de luz que se enroscam. Sem WebGL fica o brilho parado do CSS.
const LUZ = `precision highp float;uniform vec2 r;uniform float t;uniform vec2 c;uniform vec3 a1;uniform vec3 b1;uniform vec3 a2;uniform vec3 b2;
float hash(vec2 q){return fract(sin(dot(q,vec2(12.9898,78.233)))*43758.5453);}
void main(){vec2 q=gl_FragCoord.xy/r.y-vec2(c.x*r.x/r.y,1.-c.y);float g=-1.3;q=mat2(cos(g),sin(g),-sin(g),cos(g))*q;float s=q.x;
float amp=.095*(1.-.4*smoothstep(.1,.8,abs(s)));float fade=1.-smoothstep(.22,s<0.?.4:.9,abs(s));vec3 col=vec3(0.);
for(int i=0;i<2;i++){float ang=s*8.5-t*.6+float(i)*3.14159265;float dep=.5+.5*cos(ang);float w=.007+.014*dep;float d=abs(q.y-amp*sin(ang));
float luz=exp(-pow(d/w,2.))*1.25+exp(-d/(w*7.))*.32;col+=mix(i==0?b1:b2,i==0?a1:a2,dep)*luz*(.3+.7*dep)*fade;}
col*=.7+.6*hash(gl_FragCoord.xy+fract(t*.37)*311.);gl_FragColor=vec4(vec3(.024,.027,.039)+col,1.);}`;
let luzPronta = null;
/** Uma só para a página toda: redesenhar a tela não recomeça a animação.
    Só entra depois que a tela nova está na página: posta antes, iria embora com as telas montadas só para comparar. */
const acenderHelice = () => { const l = document.querySelector('.entrada-luz'); if (l) l.prepend(helice()); };
function helice() {
  if (luzPronta) return luzPronta;
  const tela = luzPronta = document.createElement('canvas'); tela.className = 'helice'; tela.setAttribute('aria-hidden', 'true');
  // a placa de vídeo pode derrubar o desenho (o Mac dormiu, muitas abas): começa outro no lugar
  tela.addEventListener('webglcontextlost', () => { if (luzPronta === tela) luzPronta = null; setTimeout(() => { tela.remove(); acenderHelice(); }, 1000); }, {once: true});
  const gl = tela.getContext('webgl', {antialias: false, premultipliedAlpha: false}); if (!gl) return tela;
  const p = gl.createProgram();
  for (const [tipo, fonte] of [[gl.VERTEX_SHADER, 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'], [gl.FRAGMENT_SHADER, LUZ]]) { const s = gl.createShader(tipo); gl.shaderSource(s, fonte); gl.compileShader(s); gl.attachShader(p, s); }
  gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return tela; gl.useProgram(p);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const l = gl.getAttribLocation(p, 'p'), u = n => gl.getUniformLocation(p, n), uR = u('r'), uT = u('t'); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 2, gl.FLOAT, false, 0, 0);
  gl.uniform2f(u('c'), .84, .27); for (const [n, x] of [['a1', 0xeee6f6], ['b1', 0x9a8cf2], ['a2', 0xe7a0be], ['b2', 0x5b4fc0]]) gl.uniform3f(u(n), (x >> 16) / 255, (x >> 8 & 255) / 255, (x & 255) / 255);
  const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches, zero = performance.now(); let vista = false, quadro = 0;
  const pinta = t => { gl.uniform1f(uT, t); gl.drawArrays(gl.TRIANGLES, 0, 3); };
  const roda = agora => { quadro = 0; if (!vista || document.hidden) return; pinta((agora - zero) / 1000); quadro = requestAnimationFrame(roda); };
  const retoma = () => { if (!quieto && !quadro && vista && !document.hidden) quadro = requestAnimationFrame(roda); };
  new ResizeObserver(() => { const k = Math.min(devicePixelRatio || 1, 1.5), w = Math.max(1, Math.round(tela.clientWidth * k)), a = Math.max(1, Math.round(tela.clientHeight * k));
    if (tela.width !== w || tela.height !== a) { tela.width = w; tela.height = a; gl.viewport(0, 0, w, a); } gl.uniform2f(uR, w, a); pinta(quieto ? 2.4 : (performance.now() - zero) / 1000); }).observe(tela);
  new IntersectionObserver(([e]) => { vista = e.isIntersecting; retoma(); }).observe(tela);
  document.addEventListener('visibilitychange', retoma);
  tela.dataset.pronto = 'sim'; return tela;
}

// ---------- busca (⌘K)
const semAcento = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function abrirBusca() {
  if (!D || document.querySelector('dialog[open]')) return;
  const telas = [['painel', 'Painel', 'Produção', '#/'], ['novo', 'Novo vídeo', 'Produção', '#/novo'], ['quadro', 'Quadro', 'Produção', '#/quadro'], ['estilos', 'Estilos', 'Produção', '#/estilos'], ['resultados', 'Resultados', 'Produção', '#/resultados'], ['busca', 'Vídeos virais e concorrentes', 'Produção', '#/concorrentes'], ['equipe', 'Equipe', 'Marketing', '#/equipe'], ['empresa', 'Empresa', 'Conta', '#/empresa'], ['ajustes', 'Ajustes', 'Conta', '#/ajustes'], ['maquina', 'Começo guiado', 'Conta', '#/inicio']].map(x => ['Ir para', ...x]);
  const tudo = [...D.videos.map(v => ['Vídeos', 'novo', v.titulo, v.formato === 'longo' ? 'YouTube' : 'curto', '#/video/' + v.id]), ...D.pesquisas.map(p => ['Vídeos virais', 'busca', p.nome, `${p.ideias} ideias`, '#/concorrentes/' + p.id]), ...D.trabalhos.map(t => ['Trabalhos', 'equipe', t.titulo, SIT[t.situacao], '#/equipe/' + t.id])];
  let res = [], sel = 0;
  const vai = r => { if (!r) return; dlg.close(); location.hash = r[4]; };
  const lista = h('div.achados', {role: 'listbox', id: 'achados', 'aria-label': 'Resultados'});
  const marca = () => { lista.querySelectorAll('button').forEach((b, i) => { b.setAttribute('aria-selected', i === sel); if (i === sel) b.scrollIntoView({block: 'nearest'}); }); campo.setAttribute('aria-activedescendant', res.length ? 'achado' + sel : ''); };
  const procura = () => {
    const partes = semAcento(campo.value).split(/\s+/).filter(Boolean), bate = r => partes.every(p => semAcento(r[2] + ' ' + r[3]).includes(p));
    res = partes.length ? [...tudo.filter(bate).slice(0, 8), ...telas.filter(bate)] : [...tudo.slice(0, 4), ...telas]; sel = 0; let grupo = '';
    lista.replaceChildren(...res.flatMap((r, i) => { const t = r[0] !== grupo ? [h('p.olho', {}, grupo = r[0])] : [];
      return [...t, h('button', {type: 'button', id: 'achado' + i, role: 'option', tabIndex: -1, onmousemove: () => { if (sel !== i) { sel = i; marca(); } }, onclick: () => vai(r)}, icone(r[1]), h('span', {}, r[2]), h('small', {}, r[3]))]; }));
    if (!res.length) lista.append(h('p.vazio', {}, 'Nada com esse nome.')); marca();
  };
  const campo = h('input', {type: 'search', placeholder: 'Buscar vídeo, pesquisa, trabalho ou tela', 'aria-label': 'Buscar', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'achados', oninput: procura, onkeydown: e => {
    if (e.key === 'ArrowDown') sel = Math.min(sel + 1, res.length - 1); else if (e.key === 'ArrowUp') sel = Math.max(sel - 1, 0); else if (e.key === 'Enter') { e.preventDefault(); return vai(res[sel]); } else return;
    e.preventDefault(); marca(); }});
  const dlg = h('dialog.busca', {'aria-label': 'Busca', onclick: e => { if (e.target === dlg) dlg.close(); }, onclose: () => dlg.remove()}, h('div.busca-campo', {}, icone('busca'), campo, h('kbd', {}, 'esc')), lista);
  document.body.append(dlg); procura(); dlg.showModal(); campo.focus();
}
addEventListener('keydown', e => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); abrirBusca(); } });
