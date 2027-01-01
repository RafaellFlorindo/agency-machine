'use strict';
const $ = (s, r = document) => r.querySelector(s);
const NOMES = {briefing: 'Briefing', copy: 'Copy', roteiro: 'Roteiro', avatar: 'Avatar', edicao: 'Edição', revisao: 'Revisão'};
const ORDEM = Object.keys(NOMES);
let D = null;            // o que veio de /api/tudo
const pend = new Map();  // partes da tela com coisa não salva: nome -> como dizer
let guardado = '';       // texto da pessoa que ficou de fora quando a copy mudou por baixo
let caiu = false;        // a última atualização automática falhou
let ultimo = '';         // retrato dos dados da tela atual, para só redesenhar quando algo muda
let vez = 0;             // descarta resposta que chega depois de trocar de tela
let novo = null;         // o rascunho do vídeo novo sobrevive a uma troca de aba
let comeco = null;       // o começo guiado: em que passo está e o que já foi respondido

// ---------- utilidades
function h(sel, props, ...filhos) {
  const [tag, ...cls] = sel.split('.');
  const e = document.createElement(tag || 'div');
  if (cls.length) e.className = cls.join(' ');
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e && !['list', 'form', 'type'].includes(k)) e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...filhos.flat(9).filter(f => f != null && f !== false));
  return e;
}
async function api(caminho, corpo) {
  let r;
  try {
    r = await fetch('/api/' + caminho, corpo === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Painel': '1'}, body: JSON.stringify(corpo)});
  } catch { throw new Error('O painel não respondeu. Veja se a janela em que ele roda continua aberta.'); }
  const d = await r.json().catch(() => ({erro: 'Resposta estranha do painel.'}));
  if (!r.ok) throw Object.assign(new Error(d.erro || 'Não deu certo.'), {codigo: r.status});
  return d;
}
let relogio;
function recado(t, ruim) {
  const r = $('#recado'); r.textContent = t; r.className = ruim ? 'ruim' : '';
  clearTimeout(relogio); relogio = setTimeout(() => { r.textContent = ''; }, ruim ? 9000 : 4500);
}
/** Botão que trava enquanto trabalha e mostra o erro em vez de sumir com ele. */
function botao(txt, cls, f) {
  const b = h('button.botao' + (cls ? '.' + cls : ''), {type: 'button', onclick: async () => {
    b.disabled = true;
    try { await f(); } catch (e) { recado(e.message, true); } finally { b.disabled = false; }
  }}, txt, /cta/.test(cls) && orbe());
  return b;
}
/** Uma parte foi salva. Só redesenha se nada mais estiver pendente; senão, as outras partes sumiriam. */
async function salvou(parte, txt) {
  pend.delete(parte);
  if (pend.size) return recado(`${txt} Ainda falta salvar: ${[...pend.values()].join(' e ')}.`);
  recado(txt); await redesenhar();
}
function barrar(menos) {
  const outras = [...pend].filter(([k]) => !menos.includes(k)).map(([, v]) => v);
  if (outras.length) throw new Error(`Antes, salve ou desfaça: ${outras.join(' e ')}.`);
}
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
function quando(iso) {
  if (!iso) return '';
  const d = new Date(iso), min = Math.round((Date.now() - d) / 60000);
  if (min < 1) return 'agora';
  if (min < 60) return `há ${min} min`;
  if (min < 1440 && d.getDate() === new Date().getDate()) return 'hoje às ' + d.toLocaleTimeString('pt-BR', {hour: '2-digit', minute: '2-digit'});
  return 'em ' + d.toLocaleDateString('pt-BR', {day: 'numeric', month: 'long'});
}
/** Markdown simples, montado nó por nó: nada do arquivo vira HTML. */
function md(t) {
  const raiz = h('div.md'); let lista = null, tab = null, par = null;
  const linha = s => { const f = []; let i = 0;
    for (const m of s.matchAll(/\*\*(.+?)\*\*|`([^`]+)`/g)) { f.push(s.slice(i, m.index), m[1] != null ? h('strong', {}, m[1]) : h('code', {}, m[2])); i = m.index + m[0].length; }
    f.push(s.slice(i)); return f; };
  for (const l of (t || '').replace(/<!--[\s\S]*?-->/g, '').split('\n')) {
    let m;
    if (!l.trim() || /^-{3,}$/.test(l.trim())) { lista = tab = par = null; continue; }
    if ((m = l.match(/^(#{1,6})\s+(.*)/))) { lista = tab = par = null; raiz.append(h(m[1].length < 2 ? 'h2' : m[1].length < 3 ? 'h3' : 'h4', {}, linha(m[2]))); continue; }
    if (/^\s*\|.*\|\s*$/.test(l)) {
      if (/^[\s|:-]+$/.test(l)) continue;
      const cel = l.trim().slice(1, -1).split('|').map(c => c.trim());
      if (!tab) { tab = h('tbody'); raiz.append(h('div.tabela', {}, h('table', {}, h('thead', {}, h('tr', {}, cel.map(c => h('th', {}, linha(c))))), tab))); } else tab.append(h('tr', {}, cel.map(c => h('td', {}, linha(c)))));
      lista = par = null; continue;
    }
    tab = null;
    if ((m = l.match(/^\s*(?:[-*]|(\d+)[.)])\s+(.*)/))) {
      const tipo = m[1] ? 'ol' : 'ul';
      if (!lista || lista.localName !== tipo) { lista = h(tipo, m[1] ? {start: +m[1]} : {}); raiz.append(lista); }
      lista.append(h('li', {}, linha(m[2]))); par = null; continue;
    }
    if ((m = l.match(/^>\s?(.*)/))) { raiz.append(h('blockquote', {}, linha(m[1]))); lista = par = null; continue; }
    if (lista && /^\s/.test(l)) { lista.lastChild.append(' ', ...linha(l.trim())); continue; }
    lista = null;
    if (par) par.append(h('br'), ...linha(l)); else { par = h('p', {}, linha(l)); raiz.append(par); }
  }
  return raiz;
}
async function abrirClaude(oque, id, soComando, qual) {
  const r = await api('abrir', {oque, id, ia: qual, so_comando: !!soComando});
  if (r.aberto) return recado(oque.startsWith('ia-') ? 'Abri o Terminal. Siga por lá; esta página percebe quando terminar.' : `Abri o ${nomeIA(r.ia)} no Terminal. Ele segue de lá e esta página acompanha.`);
  let copiou = false;
  try { await navigator.clipboard.writeText(r.comando); copiou = true; } catch { /* sem permissão: mostra na tela */ }
  if (!copiou) { const dlg = h('dialog.busca', {'aria-label': 'Comando', onclose: () => dlg.remove()}, h('h2', {}, 'Cole isto num terminal'), h('code.comando', {}, r.comando), h('div.acoes.folga', {}, botao('Fechar', '', () => dlg.close()))); document.body.append(dlg); dlg.showModal(); return; }
  const alvo = $('#comando');
  if (alvo) { alvo.textContent = r.comando; alvo.hidden = false; }
  recado('Comando copiado. Cole num terminal.');
}
const caixaComando = () => h('code.comando', {id: 'comando', hidden: true});
const botoesClaude = (txt, oque, id, forte) => [
  D.abre_claude && botao(txt, forte ? 'forte.cta' : '', () => abrirClaude(oque, id)),
  botao('Copiar comando', D.abre_claude ? 'leve' : (forte ? 'forte' : ''), () => abrirClaude(oque, id, true))];

const nomeIA = id => (D.ias.find(i => i.id === id) || D.ias[0]).nome;
const PARTES = [{id: 'copy', nome: 'Texto', faz: 'Escreve a copy que você aprova'}, {id: 'roteiro', nome: 'Roteiro', faz: 'Transforma a copy em fala e cenas'},
  {id: 'capa', nome: 'Capa (thumbnail)', faz: 'Cria a arte da capa', so: [['antigravity', 'Gemini'], ['chatgpt', 'ChatGPT']]},
  {id: 'pesquisa', nome: 'Ideias de vídeo', faz: 'Estuda os virais e sugere vídeos'}, {id: 'equipe', nome: 'Equipe de marketing', faz: 'Anúncios, páginas, posts, e-mails e estratégia'}];
const FIXAS = [{nome: 'Avatar no HeyGen', faz: 'Gera quem fala no vídeo'}, {nome: 'Edição e revisão', faz: 'Monta e confere o vídeo'}];
const TODAS = PARTES.map(p => p.id);
/** Uma linha por parte, com as IAs que podem fazê-la lado a lado. HeyGen e edição aparecem, mas são sempre do Claude. */
function quemFaz(ias, partes, mudou) {
  const cx = h('div.quem');
  const pinta = foco => {
    cx.replaceChildren(...PARTES.filter(p => partes.includes(p.id)).map(p => {
      const m = M && M.ias.find(i => i.id === ias[p.id]), falta = m && (!m.instalada ? 'ainda não está neste computador' : !m.conectada ? 'está sem conta conectada' : '');
      return h('div.parte', {}, h('div', {}, h('b', {}, p.nome), h('small', {}, p.faz)),
        h('div.pares', {role: 'radiogroup', 'aria-label': 'Quem faz: ' + p.nome}, (p.so || D.ias.map(i => [i.id, i.nome])).map(([id, n]) => h('label', {}, h('input', {type: 'radio', name: 'ia-' + p.id, value: id, checked: ias[p.id] === id, onchange: () => { ias[p.id] = id; pinta(p.id); mudou(p.id); }}), h('span', {}, n)))),
        falta && h('p.falta', {}, `O ${m.nome} ${falta}. `, h('button.botao.leve', {type: 'button', onclick: () => abrirClaude('ia-instalar', null, !D.abre_claude, m.id).catch(e => recado(e.message, true))}, m.instalada ? 'Entrar na conta' : 'Instalar agora')));
    }), ...FIXAS.map(p => h('div.parte.fixa', {}, h('div', {}, h('b', {}, p.nome), h('small', {}, p.faz)), h('span.sempre', {}, 'Sempre o Claude'))));
    if (foco) cx.querySelector(`input[name=ia-${foco}]:checked`).focus();
  };
  pinta(); return cx;
}
const tempo = s => s < 120 ? `${s} s` : s % 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s / 60} min`;

// ---------- o caminho do vídeo: as mesmas sete paradas em toda tela
const CAMINHO = [['ideia', 'Ideia'], ['texto', 'Texto'], ['quem', 'Quem fala'], ['edicao', 'Edição'], ['capa', 'Capa'], ['postar', 'Postar'], ['resultado', 'Resultado']];
/** Em que parada o vídeo está. Sem parada no endereço, a página abre nesta e anda junto com ele. */
const parada = v => v.situacao === 'concluida' ? (v.publicado.length ? 'resultado' : 'edicao') : v.etapa === 'avatar' ? 'quem' : ['edicao', 'revisao'].includes(v.etapa) ? 'edicao' : 'texto';
const irPara = (v, k) => `#/video/${v.id}` + (k === parada(v) ? '' : '/' + k);
/** Cor e recado de cada parada: o que já saiu, o que anda, o que espera a pessoa e o que já está escolhido para depois. */
function ponto(v, k) {
  const fim = v.situacao === 'concluida', anda = v.situacao === 'em_andamento' && parada(v) === k, e = v.etapas, av = D.heygen.avatares.find(x => x.id === v.escolhas.avatar_id);
  if (k === 'texto' && pedeCopy(v)) return ['espera', 'Esperando você'];
  if (anda) return ['vez', v.ajustando ? 'Fazendo os ajustes' : `Com o ${nomeIA(v.ias[v.etapa])}`];
  return {ideia: () => ['feito', 'Pronta'], texto: () => e.roteiro === 'feito' ? ['feito', 'Aprovado'] : ['falta', 'Parado'],
    quem: () => e.avatar === 'feito' ? ['feito', 'Gravado'] : ['falta', v.escolhas.avatar_nome || (av && av.nome) || (D.heygen.avatares.length ? 'Falta escolher' : 'Avatar da marca')],
    edicao: () => e.revisao === 'feito' ? ['feito', 'Pronta'] : ['falta', estilo(v.escolhas.estilo).nome],
    capa: () => v.tem_capa ? ['feito', 'Pronta'] : fim ? ['espera', 'Falta criar'] : ['falta', 'Depois'],
    postar: () => v.publicado.length ? ['feito', v.publicado.map(p => REDE[p.rede]).join(', ')] : fim ? ['espera', 'Falta postar'] : ['falta', 'Depois'],
    resultado: () => v.publicado.some(p => p.views != null) ? ['feito', `${numeroBr(v.publicado.reduce((s, p) => s + (p.views || 0), 0))} visualizações`] : v.publicado.length ? ['vez', 'Acompanhando'] : ['falta', 'Depois']}[k]();
}
const faixa = (v, qual) => h('nav.caminho', {'aria-label': 'Etapas do vídeo'}, h('ol.faixa', {}, CAMINHO.map(([k, nome]) => { const [est, diz] = ponto(v, k);
  return h('li', {}, h(`a.clipe.${est}`, {href: irPara(v, k), 'aria-current': k === qual ? 'step' : null}, h('span', {}, nome), h('small', {}, diz))); })));
const pedeCopy = v => v.situacao === 'em_andamento' && v.etapas.copy === 'aguardando_aprovacao';
const ficha = v => [v.formato === 'reel' ? 'Curto' : 'YouTube', tempo(v.duracao), v.marca].filter(Boolean).join(', ');
const estilo = id => D.estilos.find(e => e.id === id) || {nome: id};
/** O kit que monta: o próprio estilo, ou a base de um estilo copiado. */
const daCasa = id => { const e = estilo(id); return e.base || (e.id ? id : 'palco3d'); };
const paleta = s => h('span.paleta', {'aria-hidden': 'true'}, (s.cores || []).map(c => { const i = h('i'); i.style.background = c.hex; return i; }));
/** Miniatura: o vídeo pronto, ou quem vai falar, já no corte do formato. */
function mini(v) {
  const a = D.heygen.avatares.find(x => x.id === v.escolhas.avatar_id);
  return h('span.mini' + (v.formato === 'longo' ? '.longo' : ''), {'aria-hidden': 'true'}, v.tem_final ? h('video', {src: `/midia/video/${v.id}/final.mp4#t=1`, muted: true, preload: 'metadata', playsInline: true}) : a && a.foto ? fotoDe(a) : v.formato === 'longo' ? h('i') : h('video', {src: `/midia/previa/${daCasa(v.escolhas.estilo)}.mp4#t=1.5`, muted: true, preload: 'metadata', playsInline: true}));
}
const selo = v => { const [c, n] = v.situacao === 'concluida' ? ['pronto', 'Pronto'] : v.situacao === 'cancelada' ? ['parado', 'Cancelado'] : pedeCopy(v) ? ['espera', 'Esperando você'] : ['anda', v.ajustando ? 'Ajustes' : NOMES[v.etapa]]; return h('span.selo.' + c, {}, n); };

// ---------- telas
const quadroVert = () => previa('palco3d', true);
/** O formato longo desenhado como a pessoa conhece: quadro deitado com a barra do tocador. */
function quadroLongo() {
  const a = D.heygen.avatares.find(x => x.foto);
  return [a ? fotoDe(a) : h('i'), h('span.barra-yt', {}, h('i'))];
}
const TIPOS = [{id: 'reel', nome: 'Vídeo curto', diz: 'Em pé, até 90 segundos. Reels, TikTok, Shorts e anúncio.', tempos: [30, 45, 60, 90], padrao: 45},
  {id: 'longo', nome: 'Vídeo longo para YouTube', diz: 'Deitado, de 5 a 20 minutos. Sai com título, descrição, capítulos e ideia de capa.', tempos: [300, 480, 600, 900], padrao: 480}];
const tipo = id => TIPOS.find(x => x.id === id);
const quadroTipo = x => h('span.quadro.q-' + x.id, {'aria-hidden': 'true'}, x.id === 'reel' ? quadroVert() : quadroLongo());

const avisoVersao = () => D.versao_nova && h('div.aviso', {role: 'status'}, h('p', {}, 'Saiu uma versão nova da Agency Machine. Seus vídeos, perfil e ajustes não mudam.'), h('div.acoes.folga', {}, botao('Atualizar agora', '', async () => {
  const vez = async () => (await (await fetch('/api/quem')).json()).vez, era = await vez(), r = await api('atualizar', {}); if (!r.mudou) { await buscar(); return redesenhar(); }
  recado('Atualizando. O painel volta em alguns segundos.'); 
  for (let i = 0; i < 80; i++) { try { if (await vez() !== era) return location.reload(); } catch { /* ainda reabrindo */ } await new Promise(f => setTimeout(f, 500)); }
  recado('O painel não voltou. Abra de novo pelo atalho.', true); })));
function telaVideos() {
  const abertos = D.videos.filter(v => v.situacao === 'em_andamento'), sua = abertos.filter(pedeCopy), resto = abertos.filter(v => !pedeCopy(v)), prontos = D.videos.filter(v => v.situacao === 'concluida');
  const avisos = [avisoVersao(), D.problemas.length ? h('div.aviso.grave', {}, 'Não consegui ler estes arquivos, então eles não aparecem aqui. Peça para o Claude consertar:', h('ul', {}, D.problemas.map(p => h('li', {}, p)))) : null,
    falta().length ? h('div.aviso', {}, 'Falta preparar este computador: ', falta().join(', '), '. ', h('a', {href: '#/ajustes'}, 'Resolver em Ajustes'), '.') : null];
  const postar = prontos.find(x => x.tem_final && !x.publicado.length), v = sua[0] || resto[0] || postar;
  const [olho, tit, sub, para, faz] = sua[0] ? ['Esperando você', v.titulo, 'O texto está pronto. Leia e aprove para o vídeo seguir.', '#/video/' + v.id, 'Ler o texto']
    : resto[0] ? ['Em andamento', v.titulo, `${NOMES[v.etapa]} com o ${nomeIA(v.ias[v.etapa])}.`, '#/video/' + v.id, 'Abrir o vídeo']
    : postar ? ['Pronto para postar', v.titulo, 'Baixe, poste e cole o link para acompanhar o resultado.', irPara(v, 'postar'), 'Postar'] : ['Tudo em dia', D.videos.length ? 'Pronto para o próximo vídeo' : 'Faça o seu primeiro vídeo', 'Você conta o assunto e aprova o texto. A equipe faz o roteiro, o avatar e a edição.', '#/novo', 'Criar vídeo'];
  const heroi = h('section.heroi.estrutura', {'aria-label': 'O próximo passo'}, topografia(), h('div.heroi-topo', {}, h('div', {}, h('p.olho.ponto', {}, olho), h('h1', {}, tit), h('p.sub', {}, sub)), h('a.botao.forte.cta', {href: para}, faz, orbe())));
  const criar = h('div.tipos.pequenos', {}, TIPOS.map(x => h('button.tipo', {type: 'button', onclick: () => { rascunho(); mudarTipo(x.id); novo.passo = 1; location.hash = '#/novo'; }}, quadroTipo(x), h('span', {}, h('b', {}, x.nome), h('small', {}, x.diz)))));
  const vivos = D.trabalhos.filter(t => ['em_andamento', 'esperando_dono'].includes(t.situacao)), bloquinho = (n, rot) => h('div', {}, h('b', {}, String(n)), h('span', {}, rot)), ligacao = (t, para) => h('a.ligacao', {href: para}, t, icone('seta'));
  const equipe = h('section.cartao', {}, h('h2', {}, 'Sua equipe'), h('div.bloquinhos', {}, bloquinho(vivos.length, 'Trabalhos abertos'), bloquinho(vivos.reduce((s, t) => s + t.perguntas.length, 0), 'Perguntas para você'), bloquinho(D.heygen.avatares.length, 'Avatares'), bloquinho(D.empresa_faltam, 'Campos da empresa em branco')), h('p.ligacoes', {}, ligacao('Pedir um trabalho', '#/equipe'), D.empresa_faltam ? ligacao('Completar a empresa', '#/empresa') : null));
  const fora = D.videos.filter(x => x.situacao === 'cancelada');
  return [...avisos, heroi, D.videos.length ? quadro() : criar, fora.length ? h('details', {}, h('summary', {}, `Cancelados (${fora.length})`), h('div.quadro-etapas.folga', {}, fora.map(x => fichaV(x, 'Cancelado')))) : null, equipe];
}

let tocando = null;
function ouvir(id) {
  if (tocando) { tocando.pause(); const era = tocando.dataset.id; tocando = null; if (era === id) return; }
  tocando = new Audio(`/midia/foto/${id}.mp3`); tocando.dataset.id = id; tocando.play().catch(() => recado('Não consegui tocar essa voz.', true));
}
const fotoDe = a => a.foto ? h('img', {src: `/midia/foto/${a.id}.jpg`, alt: '', loading: 'lazy'}) : h('span.iniciais', {}, a.nome.split(' ').map(p => p[0]).slice(0, 2).join(''));
// ---------- este computador
let M = null, vendo = null;
/** A checagem conversa com os três programas e leva uns 3 s: roda à parte e a tela não espera. */
function checar() {
  vendo = vendo || api('maquina').then(m => { const era = JSON.stringify(M); M = m; if (era !== JSON.stringify(m)) { ultimo = ''; desenhar(); } }, () => {}).finally(() => { vendo = null; });
  return vendo;
}
/** O que impede de trabalhar com as IAs escolhidas. O Claude entra sempre: avatar e edição são dele. */
function falta() {
  if (!M) return [];
  const usa = new Set(['claude', ...Object.values(D.partes)]);
  return [...M.ias.filter(i => usa.has(i.id)).map(i => !i.instalada ? `instalar o ${i.nome}` : !i.conectada ? `entrar na sua conta do ${i.nome}` : i.id === 'claude' && !i.heygen ? 'ligar o HeyGen no Claude' : null),
    M.ferramentas.some(f => !f.ok) ? 'instalar as ferramentas de edição' : null].filter(Boolean);
}
const conferencia = () => { const usa = new Set(['claude', ...Object.values(D.partes)]), li = (ok, t) => h('li', {}, h('span.' + (ok ? 'sim' : 'nao'), {}, t));
  return h('ul.confere', {}, M.ias.filter(i => usa.has(i.id)).map(i => li(i.instalada && i.conectada, i.nome + (!i.instalada ? ': falta instalar' : !i.conectada ? ': falta entrar na conta' : ''))), li(M.ias[0].heygen, M.ias[0].heygen ? 'HeyGen ligado no Claude' : 'HeyGen: falta ligar no Claude'), M.ferramentas.map(f => li(f.ok, `${f.nome}, para ${f.para}`))); };
function blocoMaquina() {
  const ias = {...D.partes};
  return h('div.grade', {}, h('section.cartao', {}, h('h2', {}, 'Quem faz cada parte'), h('p.dica', {}, 'Vale para os próximos vídeos. Em cada vídeo dá para trocar.'),
      quemFaz(ias, TODAS, () => api('config', {ias}).then(async () => { await buscar(); recado('Anotado.'); checar(); }, e => recado(e.message, true)))),
    h('section.cartao', {}, h('h2', {}, 'Este computador'), !M ? h('p.vazio', {}, 'Conferindo…') : [conferencia(), falta().length ? h('div.acoes.folga', {}, botoesClaude('Instalar o que falta', 'ia-tudo', null, true)) : null, caixaComando()]));
}

const parado = matchMedia('(prefers-reduced-motion: reduce)');

/** Quem fala e a voz. Serve para o começo, o vídeo novo e a troca num vídeo aberto. `e` é mudado no lugar. */
function quemFala(e, formato, mudou, trava = {}, semTitulo) {
  const nome = 'g' + Math.random().toString(36).slice(2, 7), vozes = D.heygen.vozes;
  const sel = h('select', {id: nome + 'v', disabled: trava.avatar, onchange: () => { e.voice_id = sel.value; amostra(); mudou(); }},
    h('option', {value: ''}, 'A voz do avatar'), vozes.map(v => h('option', {value: v.id}, v.nome)));
  sel.value = e.voice_id || '';
  const toca = h('button.botao', {type: 'button', onclick: () => ouvir(sel.value)}, 'Ouvir');
  const amostra = () => { const v = vozes.find(x => x.id === sel.value); toca.disabled = !v || !v.amostra; };
  amostra();
  const semLista = !D.heygen.avatares.length;
  return h('fieldset', {}, h('legend' + (semTitulo ? '.so-leitor' : ''), {}, 'Quem fala'),
      semLista ? h('div', {}, h('p.dica', {}, 'A lista de avatares ainda não foi buscada. O Claude busca pela sua conta do HeyGen.'), h('div.acoes', {}, botoesClaude('Buscar avatares', 'avatares')), caixaComando())
      : h('div.opcoes.gente' + (formato === 'longo' ? '.deitada' : ''), {role: 'radiogroup', 'aria-label': 'Avatar'}, D.heygen.avatares.map(a => h('label.opcao', {},
          h('input', {type: 'radio', name: nome + 'a', checked: e.avatar_id === a.id, disabled: trava.avatar, onchange: () => {
            e.avatar_id = a.id; e.voice_id = vozes.some(v => v.id === a.voz_padrao) ? a.voz_padrao : ''; sel.value = e.voice_id; amostra(); mudou(); }}),
          h('span.quadro', {}, fotoDe(a)), h('b', {}, a.nome), h('small', {}, a.tipo === 'foto' ? 'de uma foto' : 'de um vídeo')))),
      vozes.length ? h('div.voz', {}, h('label', {htmlFor: nome + 'v'}, 'Voz'), sel, toca) : null);
}
/** Edição e legenda. */
function comoEdita(e, formato, mudou, trava = {}, semTitulo) {
  const nome = 'e' + Math.random().toString(36).slice(2, 7); let leg;
  return h('fieldset', {}, h('legend' + (semTitulo ? '.so-leitor' : ''), {}, 'Edição'),
      h('div.opcoes.estilos', {role: 'radiogroup', 'aria-label': 'Edição'}, D.estilos.map(s => {
        const cabe = s.formatos.includes(formato);
        return h('label.opcao', {title: s.descricao}, h('input', {type: 'radio', name: nome + 'e', checked: e.estilo === s.id, disabled: !cabe || trava.edicao, onchange: () => {
          e.estilo = s.id; e.legenda = s.legenda_padrao; leg.checked = e.legenda; mudou(); }}),
          h('span.quadro', {}, s.proprio ? paleta(s) : previa(s.id, cabe)), h('span.fala', {}, h('b', {}, s.nome), h('small', {}, cabe ? s.bom_para : formato === 'longo' ? 'Só para vídeo vertical' : 'Só para vídeo longo')));
      })),
      h('label.liga', {}, leg = h('input', {type: 'checkbox', checked: e.legenda, disabled: trava.edicao, onchange: () => { e.legenda = leg.checked; mudou(); }}), 'Legenda na tela'), !trava.edicao && h('p.dica.folga', {}, h('a', {href: '#/estilos'}, 'Copiar o estilo de outro vídeo'), ', a partir de um link.'));
}
const previa = (id, toca) => h('video', {src: `/midia/previa/${id}.mp4`, muted: true, loop: true, playsInline: true, preload: 'metadata', autoplay: !parado.matches && toca});
/** O vídeo como vai sair: o avatar no corte do formato, alternando com o que a edição escolhida põe na tela. */
function tela(n) {
  const a = D.heygen.avatares.find(x => x.id === n.avatar_id), longo = n.formato === 'longo', kit = daCasa(n.estilo);
  if (!a) return h('div.tela' + (longo ? '.longo' : ''), {}, longo ? null : previa(kit, true), h('div.sem', {}, h('span', {}, 'Quem fala aparece aqui')));
  const rosto = () => a.foto ? fotoDe(a) : h('div.sem', {}, a.nome);
  return h('div.tela' + (longo ? '.longo' : ''), {}, rosto(),
    kit === 'limpo' && h('div.titulo-t', {}, 'Um título curto'),
    kit === 'palco3d' && !longo && h('div.troca', {}, previa('palco3d', true)),
    kit === 'painel-editorial' && h('div.troca.painel-t', {}, h('b', {}, 'O painel'), h('i'), h('i'), h('i'), h('i'), h('span', {}, rosto())),
    n.legenda && h('div.legendada', {}, 'a legenda ', h('em', {}, 'fica'), ' aqui'));
}

function rascunho() {
  if (novo) return;
  const f = D.config.formato_padrao, est = f === 'longo' ? 'palco3d' : D.config.estilo_reel || 'palco3d';
  const existe = id => D.heygen.avatares.some(a => a.id === id), ant = D.videos.map(v => v.escolhas).find(e => existe(e.avatar_id)) || {};
  const av = existe(D.config.avatar_padrao) ? {avatar_id: D.config.avatar_padrao, voice_id: D.config.voz_padrao} : ant, temVoz = D.heygen.vozes.some(x => x.id === av.voice_id);
  novo = {passo: 0, visto: 0, fonte: 'minha', ideia: null, origem: '', pedido: '', titulo: '', formato: f, duracao: D.config.duracao_padrao_s, marca: D.config.marca_padrao || '', estilo: est, legenda: estilo(est).legenda_padrao,
    avatar_id: av.avatar_id || '', voice_id: temVoz ? av.voice_id : '', ias: {copy: D.partes.copy, roteiro: D.partes.roteiro, capa: D.partes.capa}};
}
function mudarTipo(id) {
  const n = novo; if (n.formato !== id || !n.visto) n.duracao = id === D.config.formato_padrao ? D.config.duracao_padrao_s : tipo(id).padrao;
  if (n.formato !== id) { n.estilo = id === 'longo' ? 'palco3d' : D.config.estilo_reel || 'palco3d'; n.legenda = estilo(n.estilo).legenda_padrao; }
  n.formato = id;
}
/** As ideias das pesquisas que ainda não viraram vídeo. Usar uma leva ao mesmo passo a passo, já preenchido. */
const ideiasLivres = formato => D.pesquisas.filter(p => !formato || p.formato === formato).flatMap(p => p.livres.map(i => ({...i, pesquisa: p.id, formato: p.formato, de: p.nome})));
function partirDe(d, formato) {
  rascunho(); if (formato && novo.formato !== formato) mudarTipo(formato);
  Object.assign(novo, {ideia: null, origem: '', titulo: '', fonte: 'minha', passo: 1, visto: Math.max(novo.visto, 1)}, d);
}
const usarIdeia = i => partirDe({ideia: {pesquisa: i.pesquisa, n: i.n, de: i.de}, titulo: i.titulo, pedido: `${i.pedido}\n\nGancho sugerido: ${i.gancho}`}, i.formato);
const repetir = v => partirDe({origem: v.id, pedido: `Fazer outro vídeo a partir de “${v.titulo}”: o mesmo tipo de começo e a mesma ordem, com um assunto novo: `}, v.formato);
const listaIdeias = (l, usar) => h('ul.lista.escolher', {}, l.map(i => h('li', {}, h('div', {}, h('b', {}, i.titulo), h('p.sub', {}, `“${i.gancho}”`), h('small', {}, 'Da pesquisa ' + i.de)), botao('Usar esta ideia', '', async () => usar(i)))));
/** A moldura dos passos: onde está, uma pergunta por vez, voltar e continuar sempre no mesmo lugar. */
function guia({nomes, passo, visto, ir, titulo, diz, corpo, lado, voltar, seguir, rotulo, mais, leve}) {
  const erro = h('p.erro', {role: 'alert'});
  const b = botao(rotulo || 'Continuar', leve ? '' : 'forte.cta', async () => { erro.textContent = ''; try { await seguir(); } catch (e) { erro.textContent = e.message; } });
  return h('div.guia' + (lado ? '.com-lado' : ''), {},
    h('ol.passos', {'aria-label': 'Passos'}, nomes.map((n, i) => h('li' + (i === passo ? '.aqui' : i < passo ? '.foi' : ''), {'aria-current': i === passo ? 'step' : null}, h('button', {type: 'button', disabled: i === passo || i > visto, onclick: () => ir(i)}, h('span.num', {}, i < passo ? icone('feito') : i + 1), h('span', {}, n))))),
    h('div.pergunta', {}, h('h1', {tabIndex: -1}, titulo), diz && h('p.sub', {}, diz), h('div.resposta', {}, corpo), erro,
      h('div.pe', {}, voltar && h('button.botao', {type: 'button', onclick: voltar}, 'Voltar'), b, mais)), lado && h('aside.monitor', {'aria-label': 'Como vai ficar'}, lado));
}
const IDEIAS = {reel: ['Vender um produto', 'Quebrar uma objeção', 'Dar uma dica rápida'], longo: ['Ensinar o passo a passo de', 'Responder a dúvida mais comum sobre', 'Comparar duas formas de']};

function telaNovo() {
  rascunho();
  const cx = h('div'), n = novo;
  const pinta = foco => {
    const curto = n.formato === 'reel', temEdicao = curto || D.estilos.filter(s => s.formatos.includes('longo')).length > 1, passos = ['Formato', 'Assunto', 'Quem fala', temEdicao && 'Edição', 'Conferir'].filter(Boolean), aqui = passos[Math.min(n.passo, passos.length - 1)];
    const ir = i => { n.passo = i; n.visto = Math.max(n.visto, i); if (tocando) { tocando.pause(); tocando = null; } pinta(true); };
    const lado = h('div'), monitor = () => lado.replaceChildren(tela(n), h('p.medida', {}, `${tempo(n.duracao || 0)}, cerca de ${Math.round((n.duracao || 0) * 2.5)} palavras`));
    const base = {nomes: passos, passo: n.passo, visto: n.visto, ir, voltar: n.passo ? () => ir(n.passo - 1) : null, seguir: () => ir(n.passo + 1)};
    let g;
    if (aqui === 'Formato') {
      const chips = h('div.tempos'), pintaTempos = () => {
        const x = tipo(n.formato), longo = x.id === 'longo', outra = h('input', {id: 'dur', type: 'number', min: longo ? 2 : 5, max: longo ? 30 : 180, value: longo ? Math.round(n.duracao / 6) / 10 : n.duracao, oninput: () => { n.duracao = Math.round(+outra.value * (longo ? 60 : 1)); chips.querySelectorAll('input[type=radio]').forEach(r => { r.checked = +r.value === n.duracao; }); }});
        chips.replaceChildren(h('h2', {}, 'Quanto tempo?'), h('div.linha-t', {}, h('div.pares', {role: 'radiogroup', 'aria-label': 'Duração'}, x.tempos.map(s => h('label', {}, h('input', {type: 'radio', name: 'tempo', value: s, checked: s === n.duracao, onchange: () => { n.duracao = s; outra.value = longo ? s / 60 : s; }}), h('span', {}, tempo(s))))),
          h('label.outra', {}, 'ou', outra, longo ? 'minutos' : 'segundos')));
      };
      pintaTempos();
      g = {titulo: 'Que vídeo você quer fazer?', corpo: [h('div.tipos', {role: 'radiogroup', 'aria-label': 'Formato'}, TIPOS.map(x => h('label.tipo', {}, h('input', {type: 'radio', name: 'tipo', value: x.id, checked: n.formato === x.id, onchange: () => { mudarTipo(x.id); pinta(); $(`input[name=tipo][value=${x.id}]`).focus({preventScroll: true}); }}), quadroTipo(x), h('span', {}, h('b', {}, x.nome), h('small', {}, x.diz))))), chips],
        seguir: () => { const [a, b] = curto ? [5, 180] : [120, 1800]; if (!(n.duracao >= a && n.duracao <= b)) throw new Error(curto ? 'Vídeo curto vai de 5 a 180 segundos.' : 'Vídeo longo vai de 2 a 30 minutos.'); ir(1); }};
    } else if (aqui === 'Assunto') {
      const ta = h('textarea.pedido', {id: 'pedido', value: n.pedido, rows: 5, 'aria-label': 'Sobre o que é o vídeo', placeholder: curto ? 'Ex.: vender a mentoria para dono de clínica que perde paciente por demorar a responder. No fim, pedir para comentar AGENDA.' : 'Ex.: ensinar dono de clínica a responder paciente em 5 minutos sem contratar ninguém. No fim, convidar para a mentoria.', oninput: () => { n.pedido = ta.value; }});
      const feitos = D.videos.filter(v => v.situacao === 'concluida'), pai = feitos.find(v => v.id === n.origem), prontas = ideiasLivres(n.formato);
      const fontes = [['minha', 'Já sei o assunto'], ['alta', 'Ver o que está em alta'], feitos.length && ['repetir', 'Partir de um vídeo meu']].filter(Boolean);
      const ligada = n.ideia || pai ? h('p.ligada', {}, n.ideia ? `Ideia da pesquisa “${n.ideia.de}”. As referências vão junto.` : `Parte de “${pai.titulo}”. A equipe lê aquele texto antes de escrever.`, botao('Soltar', 'leve', () => { n.ideia = null; n.origem = ''; n.titulo = ''; pinta(); })) : null;
      const tema = h('input', {id: 'tema-novo', type: 'text', maxLength: 200, placeholder: 'Ex.: atendimento no WhatsApp', 'aria-label': 'Assunto para procurar'});
      const procurar = botao('Procurar', '', async () => { const r = await api('pesquisas', {tema: tema.value, periodo: 'ano', outras: false, formato: n.formato, quantos: 10}); await buscar(); location.hash = '#/concorrentes/' + r.id; });
      tema.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); procurar.click(); } };
      const corpos = {minha: () => [ligada, ta, h('div.ideias', {}, IDEIAS[n.formato].map(i => h('button', {type: 'button', onclick: () => { ta.value = n.pedido = i + ' ' + n.pedido; ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); }}, i)))],
        alta: () => [prontas.length ? listaIdeias(prontas.slice(0, 8), i => { usarIdeia(i); pinta(true); }) : h('p.sub', {}, 'Nenhuma ideia guardada para este formato. Procure um assunto e escolha entre o que deu certo.'), h('h2', {}, 'Procurar um assunto'), h('div.marcar', {}, tema, procurar), h('p.dica.folga', {}, 'O YouTube é lido sem custo. O que você já escolheu aqui fica guardado.')],
        repetir: () => [h('div.meus', {}, feitos.slice(0, 12).map(v => h('button.ficha', {type: 'button', onclick: () => { repetir(v); pinta(true); }}, mini(v), h('span', {}, h('b', {}, v.titulo), h('small', {}, ponto(v, 'resultado')[0] === 'feito' ? ponto(v, 'resultado')[1] : ficha(v))))))]};
      g = {titulo: 'Sobre o que é?', diz: n.fonte !== 'minha' ? null : curto ? 'O que vende, para quem, e o que a pessoa faz depois de ver. Pode colar um texto pronto.' : 'O que a pessoa aprende, para quem é, e o que você quer que ela faça no fim. Pode colar um roteiro pronto.',
        corpo: [h('div.pares.fontes', {role: 'radiogroup', 'aria-label': 'De onde vem a ideia'}, fontes.map(([k, t]) => h('label', {}, h('input', {type: 'radio', name: 'fonte', value: k, checked: n.fonte === k, onchange: () => { n.fonte = k; pinta(); $(`input[name=fonte][value=${k}]`).focus({preventScroll: true}); }}), h('span', {}, t)))), ...corpos[n.fonte]()],
        seguir: () => { if (n.pedido.trim().length < 8) { if (n.fonte === 'minha') ta.focus(); throw new Error(n.fonte === 'minha' ? 'Conte em uma frase o que o vídeo precisa dizer.' : 'Escolha de onde o vídeo parte, ou escreva o assunto.'); } ir(2); }};
    } else if (aqui === 'Quem fala') {
      monitor(); g = {titulo: 'Quem fala?', corpo: quemFala(n, n.formato, monitor, {}, true), lado,
        seguir: () => { if (!n.avatar_id && D.heygen.avatares.length) throw new Error('Escolha quem vai falar.'); ir(3); }};
    } else if (aqui === 'Edição') {
      monitor(); g = {titulo: 'Como ele é editado?', corpo: comoEdita(n, n.formato, monitor, {}, true), lado};
    } else {
      monitor();
      const a = D.heygen.avatares.find(x => x.id === n.avatar_id), mar = h('select', {id: 'mar', onchange: () => { n.marca = mar.value; }}, h('option', {value: ''}, 'Decidir na copy'), D.marcas.map(m => h('option', {value: m}, m))); mar.value = n.marca;
      const criar = async abre => { const r = await api('videos', n); novo = null; await buscar(); location.hash = '#/video/' + r.id; if (abre) await abrirClaude('video', r.id); };
      g = {titulo: 'Tudo certo?', lado, corpo: [h('dl.resumo', {}, [['Assunto', n.pedido, 1], ['Quem fala', a ? a.nome : 'O avatar da marca', 2], ['Edição', estilo(n.estilo).nome + (n.legenda ? ', com legenda' : ', sem legenda'), temEdicao ? 3 : null]].map(([k, v, p]) => h('div', {}, h('dt', {}, k), h('dd', {}, v), p && h('button.botao.leve', {type: 'button', 'aria-label': 'Mudar ' + k, onclick: () => ir(p)}, 'Mudar')))),
          h('h2', {}, 'Quem faz cada parte'), quemFaz(n.ias, ['copy', 'roteiro', 'capa'], () => { const q = nomeIA(n.ias.copy); cx.querySelectorAll('.quem-copy').forEach(x => { x.textContent = q; }); const b = cx.querySelector('.pe .forte'); if (D.abre_claude) b.firstChild.data = `Criar e começar no ${q}`; }),
          h('details', {}, h('summary', {}, 'Mais opções'), h('div.lado', {}, h('div.campo.largo', {}, h('label', {htmlFor: 'tit'}, 'Nome do vídeo'), h('input', {id: 'tit', type: 'text', maxLength: 90, value: n.titulo, placeholder: 'Sai do assunto', oninput: e => { n.titulo = e.target.value; }})), h('div.campo', {}, h('label', {htmlFor: 'mar'}, 'Marca'), mar)),
            !curto && h('label.liga', {}, h('input', {type: 'checkbox', checked: n.legenda, onchange: e => { n.legenda = e.target.checked; monitor(); }}), 'Legenda na tela')),
          h('p.sub.folga', {}, 'Agora o ', h('span.quem-copy', {}, nomeIA(n.ias.copy)), ' escreve o texto e devolve para você ler. O HeyGen só gasta crédito depois que você aprovar.')],
        rotulo: D.abre_claude ? `Criar e começar no ${nomeIA(n.ias.copy)}` : 'Criar vídeo', seguir: () => criar(D.abre_claude), mais: D.abre_claude && botao('Só criar', 'leve', () => criar(false))};
    }
    cx.replaceChildren(guia({...base, ...g}));
    if (foco === true) { scrollTo(0, 0); (aqui === 'Assunto' && $('#pedido') || $('.pergunta h1')).focus({preventScroll: true}); }
  };
  pinta();
  return [cx];
}

// ---------- começo guiado
const PERGUNTAS = [['Negócio', 'Nome', 'Como se chama a sua empresa?', 'Ex.: Clínica Aurora'], ['Negócio', 'O que vende', 'O que ela vende?', 'Ex.: fisioterapia para dor nas costas, com avaliação e pacote de sessões'],
  ['Negócio', 'Para quem', 'Quem compra?', 'Ex.: adulto que trabalha sentado e já tentou resolver a dor sozinho'], ['Oferta', 'Oferta principal', 'Qual é a oferta principal, e quanto custa?', 'Ex.: avaliação por R$ 120, abatida no pacote de 10 sessões']];
async function telaInicio() {
  const perfil = await api('empresa');
  const valor = (sec, nome) => perfil.secoes.filter(x => x.titulo === sec).flatMap(x => x.campos).find(c => c.nome === nome);
  if (!comeco) comeco = {passo: 0, visto: 0, q: 0, ias: {...D.partes}, resp: {}, av: {avatar_id: D.config.avatar_padrao || '', voice_id: D.config.voz_padrao || ''}};
  const c = comeco, cx = h('div'), palco = h('div.entrada-palco'), nomes = ['Quem trabalha', 'Computador', 'Sua empresa', 'Seu avatar'];
  const fim = async () => { await api('config', {comecou: true}); comeco = null; await buscar(); };
  const conta = (n, t) => h('div', {}, h('b', {}, String(n)), h('span', {}, t));
  const frase = [h('h2.texto-cromo', {}, 'Um pedido seu, um vídeo pronto.'), h('p', {}, 'Você aprova a copy. A equipe escreve o roteiro, gera o avatar no HeyGen e edita.'), h('div.entrada-numeros', {}, conta(D.equipe.length + 1, 'agentes de marketing'), conta(D.ias.length, 'IAs para escrever'), conta(D.estilos.length, 'estilos de edição'))];
  const pular = botao('Pular o começo', 'leve', async () => { await fim(); location.hash === '#/inicio' ? location.hash = '#/' : await desenhar('navegou'); });
  const pinta = foco => {
    const ir = i => { c.passo = i; c.visto = Math.max(c.visto, i); pinta(true); };
    const base = {nomes, passo: c.passo, visto: c.visto, ir, voltar: c.passo ? () => ir(c.passo - 1) : null, mais: pular};
    let g;
    if (c.passo === 0) g = {titulo: 'Quem faz cada parte?', diz: 'Já vem escolhido. Se preferir outra IA, troque aqui.', corpo: quemFaz(c.ias, TODAS, () => {}),
      seguir: async () => { await api('config', {ias: c.ias}); await buscar(); ir(M && !falta().length ? 2 : 1); }};
    else if (c.passo === 1) { const f = falta(); g = {titulo: !M ? 'Conferindo este computador' : f.length ? 'Falta instalar umas coisas' : 'Este computador está pronto',
      diz: f.length ? 'Um clique abre o Terminal, que faz tudo em ordem. Ele pode pedir a senha do Mac e abrir o navegador para você entrar nas contas. Esta página percebe quando terminar.' : null,
      corpo: [M ? conferencia() : h('p.vazio', {}, 'Leva alguns segundos…'), f.length ? h('div.acoes.folga', {}, botoesClaude('Instalar o que falta', 'ia-tudo', null, true)) : null, caixaComando()], rotulo: f.length ? 'Fazer isso depois' : 'Continuar', leve: f.length > 0, seguir: () => ir(2)}; }
    else if (c.passo === 2) {
      const [sec, nome, titulo, ex] = PERGUNTAS[c.q], campo = valor(sec, nome) || {valor: ''}, k = sec + nome;
      const ta = h('textarea.pedido', {id: 'resp', rows: 3, value: k in c.resp ? c.resp[k] : campo.valor, placeholder: ex, 'aria-label': titulo, oninput: () => { c.resp[k] = ta.value; }, onkeydown: e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); cx.querySelector('.pe .forte').click(); } }});
      const prox = () => { if (c.q < PERGUNTAS.length - 1) { c.q++; pinta(true); } else ir(3); };
      g = {titulo, diz: `Pergunta ${c.q + 1} de ${PERGUNTAS.length}. O que não souber, deixe em branco.`, corpo: [ta, c.q === 0 && h('p.sub.folga', {}, 'Prefere responder conversando? ', h('button.botao.leve', {type: 'button', onclick: () => abrirClaude('instalar', null, !D.abre_claude).catch(e => recado(e.message, true))}, `Fazer a entrevista no ${nomeIA(D.partes.equipe)}`)), caixaComando()],
        voltar: () => { if (c.q) { c.q--; pinta(true); } else ir(M && !falta().length ? 0 : 1); },
        seguir: async () => { const v = ta.value.trim(), novo = await api('empresa'); perfil.versao = novo.versao; perfil.secoes = novo.secoes;  // a entrevista na IA pode ter gravado o perfil nesse meio-tempo
          if (v !== campo.valor) { const r = await api('empresa', {versao: perfil.versao, campos: [{secao: sec, nome, dica: campo.dica, valor: v}]}); perfil.versao = r.versao; perfil.secoes = r.secoes; } delete c.resp[k]; prox(); }};
    } else { const lado = h('div'), mon = () => lado.replaceChildren(tela({formato: 'reel', estilo: 'limpo', legenda: false, avatar_id: c.av.avatar_id})); mon();
      g = {titulo: 'Quem aparece nos seus vídeos?', diz: 'Fica marcado para os próximos. Em cada vídeo dá para trocar.', corpo: quemFala(c.av, 'reel', mon, {}, true), lado, rotulo: 'Criar o primeiro vídeo',
        voltar: () => { c.q = PERGUNTAS.length - 1; ir(2); }, seguir: async () => { await api('config', {avatar_padrao: c.av.avatar_id, voz_padrao: c.av.voice_id}); await fim(); novo = null; location.hash = '#/novo'; }}; }
    palco.replaceChildren(...(g.lado ? [g.lado] : frase)); delete g.lado;
    cx.replaceChildren(guia({...base, ...g}));
    if (foco === true) { scrollTo(0, 0); (c.passo === 2 ? $('#resp') : $('.pergunta h1')).focus({preventScroll: true}); }
  };
  pinta();
  return {dado: [D.heygen.atualizado, M, D.partes], nos: [h('div.entrada', {}, h('div.entrada-form', {}, h('p.entrada-marca', {}, marca(), h('b.texto-cromo', {}, 'Agency Machine'), D.empresas.length > 1 && botao(`${D.empresa.nome}: trocar de empresa`, 'leve', async () => abrirEmpresas())), cx), h('aside.entrada-luz.estrutura', {}, palco))], secao: '', titulo: 'Começo'};
}

function avisosCopy(c) {
  if (!c) return null;
  const passa = c.alvo && c.segundos > c.alvo * 1.15;
  return h('div', {}, h('p.medida', {}, h('span', {}, plural(c.palavras, 'palavra', 'palavras')), h('span' + (passa ? '.passa' : ''), {}, `cerca de ${tempo(c.segundos)} falados, alvo de ${tempo(c.alvo)}`)),
    c.avisos.length ? h('details', {}, h('summary', {}, plural(c.avisos.length, 'ponto para olhar na escrita', 'pontos para olhar na escrita')),
      h('ul', {}, c.avisos.map(a => h('li', {}, h('strong', {}, `“${a.trecho}”`), ` ${a.tipo}: ${a.dica}.`)))) : null);
}

const ITENS = {promessa: 'Entrega o que o título promete', credibilidade: 'Diz por que ouvir você', caminho: 'Um capítulo leva ao outro', suspense: 'O problema vem antes da resposta', 'enrolação': 'Sem trecho que sobra', fim: 'Acaba sem avisar que acabou'};
const conferenciaLonga = c => c.itens.length || c.avisos.length ? h('details', {open: c.avisos.length > 0 || c.itens.some(i => !i.passou)}, h('summary', {}, 'O que a equipe conferiu no roteiro'), c.avisos.length ? h('div.aviso.folga', {}, c.avisos.join(' ')) : null,
  h('ul.confere.folga', {}, c.itens.map(i => h('li', {}, h('span.' + (i.passou ? 'sim' : 'nao'), {}, h('b', {}, ITENS[i.item]), ' ', i.nota))))) : null;

/** Depois da resposta da pessoa: se a conversa da IA estava esperando, ela segue sozinha; se não, abre a IA da próxima etapa. */
async function seguir(r, parte, txt) {
  await salvou(parte, r.segue ? `${txt} O ${nomeIA(r.espera || r.ias[r.etapa])} já está seguindo.` : txt);
  if (!r.segue && D.abre_claude) await abrirClaude('video', r.id);
}
/** O que já está escolhido para depois do texto, com o caminho para trocar antes de aprovar. */
function depoisDoOk(v) {
  const a = D.heygen.avatares.find(x => x.id === v.escolhas.avatar_id), nome = v.escolhas.avatar_nome || (a && a.nome), trocar = (k, t) => h('a', {href: irPara(v, k)}, t);
  if (!nome && D.heygen.avatares.length) return h('div.aviso', {}, 'Falta escolher quem fala neste vídeo. ', trocar('quem', 'Escolher agora'), '.');
  return h('p.depois', {}, `Depois: ${nome || 'o avatar da marca'} fala (`, trocar('quem', 'trocar'), `) e a edição sai em ${estilo(v.escolhas.estilo).nome} (`, trocar('edicao', 'trocar'), ').');
}

function blocoCopy(v) {
  const c = v.copy; let gancho = v.escolhas.gancho || (c.ganchos.find(g => g.recomendado) || c.ganchos[0] || {}).n, versao = c.versao, editou = false; const inicial = gancho;
  const motivo = h('textarea', {id: 'mot', rows: 3, placeholder: 'Ex.: o gancho está fraco, começa pela cena do cliente esperando resposta', oninput: () => motivo.value.trim() ? pend.set('motivo', 'o pedido de mudança') : pend.delete('motivo')});
  const pedir = h('div', {hidden: true}, h('div.campo', {}, h('label', {htmlFor: 'mot'}, 'O que precisa mudar'), motivo), botao('Enviar pedido', 'forte', async () => {
    barrar(editou ? ['motivo'] : ['motivo', 'copy']); const r = await api(`videos/${v.id}/reprovar`, {motivo: motivo.value}); pend.delete('copy'); await seguir(r, 'motivo', 'Pedido anotado.'); }));
  const abrePedir = botao('Pedir mudança', '', async () => { pedir.hidden = !pedir.hidden; if (!pedir.hidden) motivo.focus(); });
  if (!c.texto) return h('section.agora', {}, h('h2', {}, 'A copy veio num formato que não reconheço'), h('p', {}, `Leia abaixo o arquivo como está. Para aprovar por aqui, peça para o ${nomeIA(v.ias.copy)} reescrever no formato certo.`), md(c.bruto), h('div.acoes', {}, abrePedir), pedir);

  const mudou = h('div.aviso.grave', {hidden: true, role: 'alert'}, h('p', {}, `O ${nomeIA(v.ias.copy)} reescreveu a copy enquanto esta página estava aberta.`), h('div.acoes.folga', {}, botao('Ver a versão nova', '', async () => { if (editou) guardado = ta.value; pend.delete('copy'); await redesenhar(); })));
  const mexeu = () => { editou = true; pend.set('copy', 'o texto da copy'); salvar.hidden = false; aprovar.firstChild.data = 'Salvar, aprovar e continuar'; };
  const ta = h('textarea.fala', {id: 'cp', value: c.texto, oninput: mexeu}), ch = h('textarea', {id: 'ch', value: c.chamada, rows: 2, oninput: mexeu});
  const ganchos = c.ganchos.map(g => ({n: g.n, campo: h('textarea', {value: g.texto, rows: 1, 'aria-label': `Texto do começo ${g.n}`, oninput: mexeu}), g}));
  const tentar = async f => { try { return await f(); } catch (e) { if (e.codigo === 409) { mudou.hidden = false; mudou.scrollIntoView({block: 'center'}); } throw e; } };
  const gravar = () => tentar(async () => { const r = await api(`videos/${v.id}/copy`, {texto: ta.value, chamada: ch.value, versao, gancho, ganchos: ganchos.map(x => ({n: x.n, texto: x.campo.value}))}); versao = r.copy.versao; editou = false; });
  const salvar = botao('Salvar texto', '', async () => { await gravar(); salvar.hidden = true; aprovar.firstChild.data = 'Aprovar e continuar'; await salvou('copy', 'Texto salvo.'); }); salvar.hidden = true;
  const aprovar = botao('Aprovar e continuar', 'forte.cta', async () => {
    barrar(['copy']); if (editou) await gravar();
    await seguir(await tentar(() => api(`videos/${v.id}/aprovar`, {versao, gancho})), 'copy', 'Texto aprovado.');
  });
  const meu = guardado; guardado = '';
  return h('section.agora', {}, h('h2', {}, 'Leia o texto e aprove'), h('p.sub', {}, v.ias.roteiro === 'claude' ? 'Com o seu ok, o Claude abre, escreve o roteiro, gera o avatar no HeyGen (aí gasta crédito) e edita, sem parar de novo.' : `Com o seu ok, o ${nomeIA(v.ias.roteiro)} abre e escreve o roteiro. Depois o Claude gera o avatar no HeyGen (aí gasta crédito) e edita.`), mudou,
    meu && h('details', {open: true}, h('summary', {}, 'O que você tinha escrito na versão anterior'), h('textarea', {value: meu, rows: 8, readOnly: true, 'aria-label': 'Seu texto anterior'})),
    c.abertos.length ? h('div.aviso.grave', {}, 'Falta um dado seu para aprovar. Troque o [CONFIRMAR] no começo escolhido ou no texto:', h('ul', {}, c.abertos.map(a => h('li', {}, a || 'dado sem descrição')))) : null,
    ganchos.length ? h('div', {}, h('h3', {}, 'Como o vídeo começa'), h('div.ganchos', {role: 'radiogroup', 'aria-label': 'Gancho'}, ganchos.map(({n, campo, g}) => h('div.gancho', {}, h('input', {type: 'radio', name: 'gancho', id: 'g' + n, 'aria-label': g.texto, checked: n === gancho, onchange: () => { gancho = n; if (editou) return; n === inicial ? pend.delete('copy') : pend.set('copy', 'o começo do vídeo'); }}), campo, g.recomendado && h('small', {}, 'Recomendado' + (g.motivo ? ': ' + g.motivo : '')))))) : null,
    h('div.campo', {}, h('label', {htmlFor: 'cp'}, 'Texto do vídeo'), h('p.dica', {}, 'Pode mexer direto. Se escolher outro começo, o roteirista troca a abertura.'), ta, avisosCopy(c.conferencia)),
    h('div.campo', {}, h('label', {htmlFor: 'ch'}, 'Chamada para ação'), ch),
    c.titulos ? h('details', {open: true}, h('summary', {}, 'Títulos e capa para o YouTube'), md(c.titulos)) : null, c.capitulos ? h('details', {open: true}, h('summary', {}, 'Capítulos'), md(c.capitulos)) : null,
    c.longo ? conferenciaLonga(c.longo) : null,
    c.decidir && !/^-?\s*nada\.?$/i.test(c.decidir) ? h('details', {open: true}, h('summary', {}, 'Para você decidir'), md(c.decidir)) : null,
    c.sobrou ? h('details', {}, h('summary', {}, 'Ideias que sobraram para outros vídeos'), md(c.sobrou)) : null,
    depoisDoOk(v), h('div.acoes', {}, aprovar, salvar, abrePedir), pedir);
}

/** O vídeo montado, com os ajustes do lado. */
function blocoFinal(v) {
  return h('section.agora', {}, h('div.saida' + (v.formato === 'longo' ? '.deitado' : ''), {}, playerFinal(v),
    h('div', {}, h('h2', {}, v.situacao === 'concluida' ? 'Vídeo pronto' : 'Editado, falta a revisão'), h('p.sub', {}, v.situacao === 'concluida' ? 'Assista até o fim. Se algo incomodar, marque aqui e só a edição é refeita.' : 'O Claude confere o vídeo antes de fechar.'),
      h('div.acoes', {}, v.situacao === 'concluida' ? baixar(v, '') : v.situacao === 'em_andamento' && botoesClaude('Revisar no Claude', 'video', v.id)), caixaComando(), blocoAjustes(v), v.textos.revisao && h('details', {}, h('summary', {}, 'O que a revisão conferiu'), md(v.textos.revisao)))));
}
const baixar = (v, cls) => h('a.botao' + cls, {href: `/midia/video/${v.id}/final.mp4`, download: v.id + '.mp4'}, 'Baixar vídeo');

function blocoAgora(v) {
  if (v.situacao === 'cancelada') return h('section.agora', {}, h('h2', {}, 'Vídeo cancelado'), h('p', {}, 'Os textos continuam guardados abaixo.'));
  if (v.situacao === 'concluida') return h('section.agora', {}, h('h2', {}, 'Vídeo pronto em outro computador'), h('p', {}, 'O arquivo do vídeo não vai para o Git. Ele está na máquina em que foi editado.'));
  if (pedeCopy(v) && v.copy) return blocoCopy(v);
  const e = v.etapa, comecou = v.historico.length > 2 || e !== 'briefing';
  const q = nomeIA(v.ias[e]), depois = v.ias.roteiro === 'claude' ? ', gera o avatar no HeyGen, edita e revisa, sem parar de novo.' : '. Depois o Claude gera o avatar e edita.';
  const diz = {briefing: `O ${q} lê o seu pedido, escreve a copy e devolve para você aprovar aqui.`, copy: v.correcoes.length ? `O ${q} vai reescrever a copy com o seu pedido e devolver para você aprovar.` : `O ${q} vai escrever a copy e devolver para você aprovar aqui.`,
    roteiro: `O ${q} escreve o roteiro${depois}`, avatar: v.dados.heygen_video_id ? 'O HeyGen já recebeu o pedido. O Claude acompanha e baixa quando ficar pronto.' : 'O Claude gera o avatar no HeyGen, edita e revisa. É aqui que gasta crédito.',
    edicao: v.ajustando ? `O Claude faz ${v.ajustando === 1 ? 'o ajuste que você pediu' : `os ${v.ajustando} ajustes que você pediu`} e devolve uma versão nova. Copy e avatar ficam como estão.` : `O Claude monta o vídeo no estilo ${estilo(v.escolhas.estilo).nome}.`, revisao: 'O Claude confere o vídeo pronto.'}[e];
  return h('section.agora', {}, h('h2', {}, comecou ? `Agora: ${NOMES[e].toLowerCase()}` : 'Pronto para começar'), h('p', {}, diz),
    e === 'copy' && v.correcoes.length ? h('div.aviso', {}, 'Você pediu: ', v.correcoes[v.correcoes.length - 1]) : null,
    v.ajustando ? listaAjustes(v.ajustes.comentarios.filter(c => c.versao === v.ajustes.versao)) : null,
    (v.proxima.avisos || []).length ? h('div.aviso', {}, v.proxima.avisos.join(' ')) : null,
    h('div.acoes', {}, botoesClaude(comecou ? `Continuar no ${q}` : `Começar no ${q}`, 'video', v.id, true)), caixaComando(),
    comecou && h('p.dica', {}, `Se a conversa do ${q} deste vídeo ainda está aberta, basta escrever “continua” nela.`));
}

/** Quem fala ou a edição, na parada dela. Dá para trocar até a etapa ser feita. */
function blocoEscolha(v, parte) {
  const av = parte === 'avatar', e = Object.assign({}, v.escolhas), feita = av ? !!v.dados.heygen_video_id : v.etapas.edicao === 'feito' || !!v.ajustando;
  const a = D.heygen.avatares.find(x => x.id === e.avatar_id), voz = D.heygen.vozes.find(x => x.id === e.voice_id);
  if (feita || v.situacao !== 'em_andamento') return h('section.cartao', {}, h('h2', {}, av ? 'Quem fala' : 'Edição'), h('p', {}, av ? `${e.avatar_nome || (a && a.nome) || 'O avatar da marca'}${voz ? `, com a voz ${voz.nome}` : ''}.` : `${estilo(e.estilo).nome}, ${e.legenda ? 'com legenda' : 'sem legenda'}.`),
    h('p.dica', {}, av ? 'O avatar já foi gravado no HeyGen. Para trocar quem fala, crie outro vídeo.' : 'Para mudar algo no vídeo, marque o ponto e peça o ajuste.'));
  const salvar = botao('Salvar escolha', 'forte', async () => { await api(`videos/${v.id}/escolher`, av ? {...(e.avatar_id ? {avatar_id: e.avatar_id} : {}), voice_id: e.voice_id || ''} : {estilo: e.estilo, legenda: e.legenda}); await salvou('escolhas', 'Escolha salva.'); }); salvar.hidden = true;
  return h('section.cartao', {}, (av ? quemFala : comoEdita)(e, v.formato, () => { pend.set('escolhas', av ? 'quem fala' : 'a edição'); salvar.hidden = false; }), h('div.acoes.folga', {}, salvar));
}

/** Trocar a IA de copy e roteiro enquanto a etapa não foi feita. */
function blocoIAs(v) {
  const abertas = ['copy', 'roteiro'].filter(p => v.etapas[p] !== 'feito'); if (v.situacao !== 'em_andamento' || !abertas.length) return null;
  const ias = {copy: v.ias.copy, roteiro: v.ias.roteiro};
  return h('details', {}, h('summary', {}, 'Quem faz cada parte'), h('br'), quemFaz(ias, abertas, p => api(`videos/${v.id}/escolher`, {ias: {[p]: ias[p]}}).then(() => { recado(`${NOMES[p]} fica com o ${nomeIA(ias[p])}.`); if (!pend.size) redesenhar(); }, e => recado(e.message, true))));
}

async function telaVideo(id, pedida) {
  const v = await api('videos/' + id), aqui = parada(v), qual = CAMINHO.some(([k]) => k === pedida) ? pedida : aqui, t = v.textos, res = qual === 'resultado' && v.publicado.length ? await api('resultados') : null;
  const doc = (nome, txt, extra) => txt && txt.trim() ? h('details', {}, h('summary', {}, nome), extra, md(txt)) : null, vazio = (tit, txt) => h('section.cartao', {}, h('h2', {}, tit), h('p.vazio', {}, txt)), agora = () => qual === aqui && (v.situacao !== 'concluida' || !v.tem_final) ? blocoAgora(v) : null;
  const corpo = {
    ideia: () => { const pq = D.pesquisas.find(p => p.id === v.dados.pesquisa), pai = D.videos.find(x => x.id === v.dados.origem);
      return [h('section.cartao', {}, h('h2', {}, 'O que você pediu'), v.pedido ? md(v.pedido) : h('p.vazio', {}, 'O pedido foi feito na conversa.'), pq && v.referencias && h('p.sub.folga', {}, 'Nasceu de um vídeo que deu certo: ', h('a', {href: '#/concorrentes/' + pq.id}, 'ver a pesquisa')), pai && h('p.sub.folga', {}, 'Parte de ', h('a', {href: '#/video/' + pai.id}, pai.titulo))),
        t.briefing.trim() ? h('section.cartao', {}, h('h2', {}, 'O que a equipe entendeu'), md(t.briefing)) : vazio('O que a equipe entendeu', `O ${nomeIA(v.ias.briefing)} escreve isto antes do texto.`)]; },
    texto: () => [agora(), v.copy && !pedeCopy(v) ? h('section.cartao', {}, h('h2', {}, v.etapas.copy === 'feito' ? 'Texto aprovado' : 'Versão anterior'), md(v.copy.texto), v.copy.chamada && md('**Chamada:** ' + v.copy.chamada)) : null,
      doc('Roteiro', t.roteiro), t.fala.trim() ? h('details', {}, h('summary', {}, 'O que o avatar fala'), v.conferencia_fala && v.conferencia_fala.erros.length ? h('div.aviso.grave', {}, v.conferencia_fala.erros.join('. ')) : null, md(t.fala)) : null, blocoIAs(v)],
    quem: () => [agora(), v.tem_avatar ? h('section.cartao', {}, h('h2', {}, 'A gravação'), h('div.saida' + (v.formato === 'longo' ? '.deitado' : ''), {}, h('video', {controls: true, playsInline: true, preload: 'metadata', src: `/midia/video/${id}/avatar.mp4`}))) : null, blocoEscolha(v, 'avatar')],
    edicao: () => [v.tem_final && v.etapa !== 'edicao' ? blocoFinal(v) : agora(), blocoEscolha(v, 'edicao')],
    capa: () => [blocoCapa(v) || vazio('Capa', v.situacao === 'cancelada' ? 'Este vídeo foi cancelado.' : 'Dá para criar assim que você aprovar o texto.')],
    postar: () => v.situacao !== 'concluida' ? [vazio('Postar', 'O vídeo ainda não está pronto. Quando a edição fechar, ele aparece aqui para baixar.')] : [h('section.cartao', {}, h('h2', {}, 'Leve o vídeo'), h('p.dica', {}, v.tem_final ? 'A máquina não posta por você.' : 'O arquivo está no computador em que foi editado.'),
        h('div.acoes', {}, v.tem_final && baixar(v, '.forte'), v.capas.escolhida && h('a.botao', {href: `/midia/capa/${v.id}/${v.capas.escolhida}.jpg`, download: v.id + '-capa.jpg'}, 'Baixar capa')), t.youtube.trim() && h('details.folga', {open: true}, h('summary', {}, 'Para colar no YouTube'), h('div.acoes.folga', {}, botao('Copiar tudo', '', () => copiar(t.youtube.trim(), 'Copiado.'))), md(t.youtube))), blocoPostado(v), blocoCortes(v)],
    resultado: () => [blocoResultado(v, res)]};
  const cancela = h('div.acoes.folga', {hidden: true}, h('span', {}, 'Cancelar para a produção. Os arquivos ficam.'), botao('Sim, cancelar', '', async () => { await api(`videos/${id}/cancelar`, {}); pend.clear(); recado('Vídeo cancelado.'); await redesenhar(); }));
  const n = CAMINHO.findIndex(([k]) => k === qual), vizinho = (d, txt) => CAMINHO[n + d] && h('a.botao', {href: irPara(v, CAMINHO[n + d][0])}, `${txt}: ${CAMINHO[n + d][1].toLowerCase()}`);
  return {dado: [{...v, espera: 0}, qual, res], titulo: v.titulo, nos: () => [h('div.cabeca.com-mini', {}, mini(v), h('div', {}, h('h1', {}, v.titulo), h('p.sub', {}, `${ficha(v)}, ${estilo(v.escolhas.estilo).nome}`)), selo(v)), faixa(v, qual), ...corpo[qual](),
    h('div.vizinhos', {}, vizinho(-1, 'Voltar') || h('span'), vizinho(1, 'Próximo') || null),
    h('details', {}, h('summary', {}, 'Histórico'), h('ul', {}, v.historico.slice().reverse().map(x => h('li', {}, `${x.evento} (${quando(x.quando)})`))), v.situacao === 'em_andamento' && h('div', {}, botao('Cancelar este vídeo', 'leve', async () => { cancela.hidden = !cancela.hidden; }), cancela))]};
}

// ---------- ajustes no vídeo pronto
const relogioV = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const parou = {id: null, t: 0};  // a tela se redesenha quando algo muda: o vídeo volta ao ponto em que estava
function playerFinal(v) {
  const x = h('video', {id: 'final', controls: true, playsInline: true, preload: 'metadata', src: `/midia/video/${v.id}/final.mp4?v=${v.ajustes.versao}`, ontimeupdate: () => { parou.id = v.id; parou.t = x.currentTime; const r = $('#quando-ajuste'); if (r) r.textContent = relogioV(x.currentTime); }});
  if (parou.id === v.id && parou.t) { const t = parou.t; x.addEventListener('loadedmetadata', () => { x.currentTime = Math.min(t, x.duration || t); }, {once: true}); }
  return x;
}
const DEU = {rascunho: '', pedido: 'Pedido', feito: 'Feito', nao_feito: 'Não deu'};
const listaAjustes = (l, v) => h('ul.lista.ajustes', {}, [...l].sort((a, b) => a.t - b.t).map(c => h('li', {}, v ? h('button.hora', {type: 'button', 'aria-label': `Ir para ${relogioV(c.t)}`, onclick: () => { const x = $('#final'); x.currentTime = c.t; x.pause(); }}, relogioV(c.t)) : h('span.hora', {}, relogioV(c.t)),
  h('div', {}, h('p', {}, c.texto), c.resposta && h('p.sub', {}, `${DEU[c.situacao]}: ${c.resposta}`)), v && c.situacao === 'rascunho' && botao('Tirar', 'leve', async () => { await api(`videos/${v.id}/tirarajuste`, {n: c.n}); await redesenhar(); }))));
function blocoAjustes(v) {
  const a = v.ajustes, novos = a.comentarios.filter(c => c.situacao === 'rascunho'), feitos = a.comentarios.filter(c => c.resposta);
  const campo = h('input', {type: 'text', id: 'ajuste', maxLength: 600, 'aria-label': 'O que mudar neste ponto', placeholder: 'Ex.: o título cobre o rosto', onfocus: () => $('#final').pause(), oninput: () => campo.value.trim() ? pend.set('ajuste', 'o ajuste que você escreveu') : pend.delete('ajuste'), onkeydown: e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); marca1.click(); } }});
  const marca1 = botao('Marcar', '', async () => { await api(`videos/${v.id}/ajuste`, {t: $('#final').currentTime, texto: campo.value}); await salvou('ajuste', 'Marcado.'); });
  return h('div.ajustar', {}, h('h3', {}, 'Quer mudar algo?'), h('p.dica', {}, 'Pare o vídeo no ponto e escreva o que mudar. Marque quantos quiser.'),
    h('div.marcar', {}, h('span.hora', {id: 'quando-ajuste'}, relogioV(parou.id === v.id ? parou.t : 0)), campo, marca1),
    novos.length ? [listaAjustes(novos, v), h('div.acoes.folga', {}, botao(`Fazer ${plural(novos.length, 'ajuste', 'ajustes')}`, 'forte.cta', async () => { barrar([]); await api(`videos/${v.id}/ajustar`, {}); recado('Pedido feito.'); await redesenhar(); if (D.abre_claude) await abrirClaude('video', v.id); }), h('span.sub', {}, 'Só a edição é refeita. Não gasta crédito do HeyGen.'))] : null,
    feitos.length ? h('details', {}, h('summary', {}, 'Ajustes anteriores'), listaAjustes(feitos), v.versoes.length ? h('p.sub.folga', {}, 'Versões antigas: ', v.versoes.map((n, i) => [i ? ', ' : '', h('a', {href: `/midia/versao/${v.id}/${n}.mp4`, target: '_blank', rel: 'noopener'}, `versão ${n}`)])) : null) : null);
}

// ---------- postado, link e cortes
const copiar = (txt, diz) => navigator.clipboard.writeText(txt).then(() => recado(diz), () => { const dlg = h('dialog.busca', {'aria-label': 'Copiar', onclose: () => dlg.remove()}, h('h2', {}, 'Copie daqui'), h('code.comando', {}, txt), h('div.acoes.folga', {}, botao('Fechar', '', () => dlg.close()))); document.body.append(dlg); dlg.showModal(); });
function blocoPostado(v) {
  const url = h('input', {type: 'text', id: 'post', autocomplete: 'off', spellcheck: false, placeholder: 'https://', oninput: () => url.value.trim() ? pend.set('post', 'o link do post') : pend.delete('post')});
  const linha = p => h('li', {}, h('div.linha', {}, h('a', {href: p.url, target: '_blank', rel: 'noopener'}, REDE[p.rede]), botao('Desmarcar', 'leve', async () => { await api(`videos/${v.id}/tirarpost`, {rede: p.rede}); pend.delete('views' + p.rede); await redesenhar(); })));
  return h('section.cartao', {}, h('h2', {}, v.publicado.length ? 'Onde está postado' : 'Já postou?'), v.publicado.length ? h('ul.lista', {}, v.publicado.map(linha)) : h('p.dica', {}, 'Cole o link do post para acompanhar o resultado.'),
    h('div.campo.folga', {}, h('label', {htmlFor: 'post'}, v.publicado.length ? 'Link em outra rede' : 'Link do post'), h('div.marcar', {}, url, botao('Marcar como postado', '', async () => { await api(`videos/${v.id}/publicado`, {url: url.value}); await salvou('post', 'Anotado.'); }))),
    h('h3', {}, 'Link deste vídeo'), Object.keys(v.links).length ? [h('p.dica', {}, 'Leva ao seu link principal e marca os cliques com o nome deste vídeo. Eles aparecem no Google Analytics ou no checkout da página.'), h('div.acoes', {}, Object.entries(v.links).map(([r, l]) => botao(`Copiar para o ${REDE[r]}`, '', () => copiar(l, 'Link copiado.'))))]
      : h('p.dica', {}, 'Coloque o seu link principal em ', h('a', {href: '#/ajustes'}, 'Ajustes'), ' para saber qual vídeo trouxe cada clique.'));
}
/** Como foi, e o botão que fecha a volta: o que deu certo vira o próximo vídeo. */
function blocoResultado(v, r) {
  if (!v.publicado.length) return h('section.cartao', {}, h('h2', {}, 'Resultado'), h('p.vazio', {}, 'Aparece aqui depois que você colar o link do post em ', h('a', {href: irPara(v, 'postar')}, 'Postar'), '.'));
  const linha = p => { const q = r.posts.find(x => x.id === v.id && x.rede === p.rede) || {nota: null, dias: 0}, n = h('input', {type: 'text', inputMode: 'numeric', 'aria-label': `Visualizações no ${REDE[p.rede]}`, value: p.views ?? '', oninput: () => pend.set('views' + p.rede, 'as visualizações')});
    return h('li', {}, h('div.linha', {}, h('div', {}, h('a', {href: p.url, target: '_blank', rel: 'noopener'}, REDE[p.rede]), h('p.sub', {}, q.nota != null ? `${vezes(q)} o normal da sua conta` : q.dias < r.dias ? 'Ainda é cedo para comparar' : 'Falta vídeo parecido para comparar')), h('div.acoes', {}, h('span.sub', {}, 'Visualizações'), h('span.numero', {}, n), botao('Salvar', '', async () => { await api(`videos/${v.id}/views`, {rede: p.rede, n: n.value}); await salvou('views' + p.rede, 'Anotado.'); })))); };
  return h('section.agora', {}, h('h2', {}, 'Como foi'), h('ul.lista.folga', {}, v.publicado.map(linha)), h('div.acoes', {}, botao('Fazer outro a partir deste', 'forte.cta', async () => { barrar([]); repetir(v); location.hash = '#/novo'; }), r.lendo ? h('p.trabalhando', {role: 'status'}, 'Lendo as visualizações') : botao('Atualizar visualizações', '', async () => { await api('resultados', {}); await redesenhar(); })),
    h('p.dica', {}, 'YouTube e TikTok são lidos pelo link. No Instagram, anote o número à mão.'));
}
function blocoCortes(v) {
  if (v.formato !== 'longo' || v.situacao !== 'concluida' || !v.tem_final) return null;
  return h('section.cartao', {}, h('h2', {}, 'Cortes'), h('p.dica', {}, v.cortes.length ? 'Cada um funciona sozinho, em pé e com legenda.' : 'O Claude lê a fala e tira os trechos que funcionam sozinhos, em pé e com legenda. Se nenhum for bom, ele diz.'),
    v.cortes.some(c => c.velho) ? h('div.aviso', {}, 'Estes cortes são da versão anterior do vídeo.') : null,
    v.cortes.length ? h('div.cortes', {}, v.cortes.map(c => h('div', {}, h('video', {controls: true, playsInline: true, preload: 'metadata', src: `/midia/corte/${v.id}/${c.n}.mp4?v=${c.versao}-${c.duracao}`}), h('h3', {}, c.titulo), h('p.sub', {}, `${Math.round(c.duracao)} s. ${c.motivo}`), c.fala_confere < .85 && h('p.alerta', {}, 'Ouça antes de postar: uma emenda pode ter comido uma palavra.'),
      h('div.acoes.folga', {}, h('a.botao', {href: `/midia/corte/${v.id}/${c.n}.mp4`, download: `${v.id}-corte-${c.n}.mp4`}, 'Baixar'), c.post && botao('Copiar texto', 'leve', () => copiar(c.post, 'Texto copiado.')))))) : null,
    h('div.acoes.folga', {}, botoesClaude(v.cortes.length ? 'Refazer no Claude' : 'Achar cortes no Claude', 'cortes', v.id)), caixaComando());
}

// ---------- quadro: cada vídeo na etapa em que está. É o corpo da tela inicial
const fichaV = (v, diz) => h('a.ficha', {href: '#/video/' + v.id}, mini(v), h('span', {}, h('b', {}, v.titulo), h('small', {}, diz)));
function quadro() {
  const vivos = D.videos.filter(v => v.situacao === 'em_andamento'), prontos = D.videos.filter(v => v.situacao === 'concluida');
  const cols = [['Esperando você', vivos.filter(pedeCopy), 'Nenhum texto para ler.'], ['Escrevendo', vivos.filter(v => !pedeCopy(v) && ['briefing', 'copy', 'roteiro'].includes(v.etapa)), 'Nada sendo escrito.'], ['Produzindo', vivos.filter(v => ['avatar', 'edicao', 'revisao'].includes(v.etapa)), 'Nada em produção.'],
    ['Pronto para postar', prontos.filter(v => !v.publicado.length), 'Nenhum vídeo parado aqui.'], ['Postado', prontos.filter(v => v.publicado.length), 'Cole o link do post no vídeo pronto.']];
  const diz = v => pedeCopy(v) ? 'Ler o texto' : v.situacao === 'em_andamento' ? `${v.ajustando ? 'Ajustes' : NOMES[v.etapa]}, com o ${nomeIA(v.ias[v.etapa])}` : v.publicado.length ? v.publicado.map(p => REDE[p.rede]).join(', ') : v.tem_final ? 'Baixar e postar' : 'Está em outro computador';
  const ficha1 = v => fichaV(v, diz(v));
  return h('div.quadro-etapas', {}, cols.map(([nome, l, vazio]) => h('section', {'aria-label': nome}, h('h2', {}, nome, h('span', {}, String(l.length))), l.length ? l.slice(0, 6).map(ficha1) : h('p.vazio', {}, vazio),
    l.length > 6 ? h('details', {}, h('summary', {}, `${nome}: mais ${l.length - 6}`), h('div.mais', {}, l.slice(6).map(ficha1))) : null)));
}

// ---------- resultados
async function telaResultados() {
  const r = await api('resultados'), com = r.posts.filter(p => p.nota != null), maior = Math.max(1, ...com.map(p => p.nota));
  const linha = p => { const b = h('i'); b.style.width = p.nota == null ? '0' : Math.max(2, p.nota / maior * 100) + '%';
    return h('tr', {}, h('td', {}, h('a', {href: `#/video/${p.id}/resultado`}, p.titulo), h('small', {}, `${estilo(p.estilo).nome}, ${tempo(p.duracao)}`)), h('td', {}, h('a', {href: p.url, target: '_blank', rel: 'noopener'}, REDE[p.rede])), h('td.num-t', {}, p.views == null ? 'falta ler' : p.views.toLocaleString('pt-BR')),
      h('td.vezes', {}, p.nota == null ? h('span.sub', {}, p.dias < r.dias ? 'Ainda é cedo' : 'Falta comparação') : [h('b', {}, vezes(p)), h('span.trilho-v', {'aria-hidden': 'true'}, b)])); };
  return {dado: r, secao: 'resultados', titulo: 'Resultados', nos: [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Resultados'), h('p.sub', {}, 'O que rendeu acima do normal da sua conta. A equipe lê isto antes de escrever o próximo vídeo.')),
      r.posts.length ? (r.lendo ? h('p.trabalhando', {role: 'status'}, 'Lendo as visualizações') : botao('Atualizar visualizações', '', async () => { await api('resultados', {}); await redesenhar(); })) : null),
    r.aviso && !r.lendo ? h('div.aviso', {}, r.aviso) : null,
    r.posts.length ? h('section.cartao', {}, h('div.tabela', {}, h('table.resultados', {}, h('thead', {}, h('tr', {}, ['Vídeo', 'Rede', 'Visualizações', 'Perto do normal'].map(t => h('th', {}, t)))), h('tbody', {}, r.posts.map(linha)))),
      h('p.dica.folga', {}, `2× quer dizer o dobro do normal. Compara vídeos da mesma rede e formato, com ${r.dias} dias ou mais, e precisa de pelo menos ${r.outros} outros. O Instagram não mostra o número a quem está de fora: anote na página do vídeo.`))
      : h('section.cartao', {}, h('p.vazio', {}, 'Nenhum vídeo marcado como postado. Abra um vídeo pronto e cole o link do post.'))]};
}

// ---------- estilos copiados
let copia = null;
function telaEstilos() {
  const c = copia = copia || {origem: '', nome: '', de: ''}, erro = h('p.erro', {role: 'alert'});
  const campo = (id, rot, chave, ph, max) => h('div.campo' + (chave === 'origem' ? '.largo' : ''), {}, h('label', {htmlFor: id}, rot), h('input', {type: 'text', id, value: c[chave], maxLength: max, autocomplete: 'off', spellcheck: false, placeholder: ph, oninput: e => { c[chave] = e.target.value; }}));
  const SE = {novo: ['anda', 'Estudando'], estudando: ['anda', 'Estudando'], estudado: ['espera', 'Falta a ficha'], pronto: ['pronto', 'Pronto'], parou: ['espera', 'Parou']};
  const cartao = e => { const apaga = h('span.acoes', {hidden: true}, h('span.sub', {}, 'Apagar de vez?'), botao('Sim, apagar', '', async () => { await api(`estilos/${e.id}/apagar`, {}); recado('Estilo apagado.'); await redesenhar(); }));
    return h('li', {}, h('div.linha', {}, h('h3', {}, e.nome), h('span.selo.' + SE[e.situacao][0], {}, SE[e.situacao][1])), e.cores && paleta(e), h('p.sub', {}, e.situacao === 'pronto' ? e.descricao : e.situacao === 'parou' ? e.erro : e.situacao === 'estudado' ? 'Medi os cortes e as cores. Agora o Claude olha os quadros e escreve como esse estilo funciona.' : e.passo || 'Começando'),
      e.movimentos && h('ul', {}, e.movimentos.map(m => h('li', {}, h('b', {}, m.nome), ': ' + m.oque))),
      h('div.acoes.folga', {}, e.situacao === 'pronto' && botao('Usar num vídeo novo', '', async () => { rascunho(); const s = estilo(e.id); if (!s.formatos.includes(novo.formato)) mudarTipo(s.formatos[0]); novo.estilo = s.id; novo.legenda = s.legenda_padrao; location.hash = '#/novo'; }), e.situacao === 'estudado' && botoesClaude('Terminar no Claude', 'estilo', e.id, true), e.situacao === 'parou' && botao('Tentar de novo', 'forte', async () => { await api(`estilos/${e.id}/estudar`, {}); await redesenhar(); }), !['novo', 'estudando'].includes(e.situacao) && botao('Apagar', 'leve', async () => { apaga.hidden = !apaga.hidden; }), apaga)); };
  return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Estilos'), h('p.sub', {}, 'Viu uma edição de que gostou? Cole o link e os seus vídeos podem seguir aquele jeito.'))),
    h('section.cartao.iris', {}, h('div.lado', {}, campo('e-origem', 'Link do vídeo', 'origem', 'YouTube, Instagram ou TikTok', 500), campo('e-nome', 'Nome do estilo', 'nome', 'Ex.: Papel rasgado', 40), campo('e-de', 'Começar em', 'de', '0:00', 7)),
      h('p.dica', {}, 'Estudo um minuto a partir desse ponto. Copio o jeito de editar, nunca o conteúdo. Se a rede bloquear o download, salve o vídeo na pasta entrada e escreva aqui o nome do arquivo.'), erro,
      h('div.acoes', {}, botao('Estudar este vídeo', 'forte.cta', async () => { erro.textContent = ''; try { await api('estilos', c); copia = null; await redesenhar(); } catch (e) { erro.textContent = e.message; } }))),
    h('section.cartao', {}, h('h2', {}, 'Os seus'), D.meus_estilos.length ? h('ul.lista', {}, D.meus_estilos.map(cartao)) : h('p.vazio', {}, 'Nenhum estilo copiado ainda.'), caixaComando()),
    h('section.cartao', {}, h('h2', {}, 'Os da casa'), h('ul.lista', {}, D.estilos.filter(e => !e.proprio).map(e => h('li', {}, h('h3', {}, e.nome), h('p.sub', {}, e.descricao)))))];
}

// ---------- espaço em disco
function blocoDisco() {
  const cx = h('div', {}, h('p.vazio', {}, 'Conferindo…'));
  const poe = () => api('limpeza').then(l => { const sim = h('div.acoes.folga', {hidden: true}, h('span', {}, `Mandar ${l.total} para a Lixeira?`), botao('Sim, mandar', 'forte', async () => { const r = await api('limpeza', {}); recado(`${r.foi} na Lixeira.`); await poe(); }));
    cx.replaceChildren(...(l.videos.length ? [h('ul.lista', {}, l.videos.map(v => h('li', {}, h('div.linha', {}, h('span', {}, v.titulo), h('b', {}, v.tamanho))))), h('div.acoes.folga', {}, botao(`Liberar ${l.total}`, '', async () => { sim.hidden = !sim.hidden; })), sim] : [h('p.vazio', {}, 'Nada para liberar agora.')])); }, e => cx.replaceChildren(h('p.erro', {}, e.message)));
  poe();
  return h('section.cartao', {}, h('h2', {}, 'Espaço em disco'), h('p.dica', {}, 'Vídeo postado há 3 dias ou mais larga o que dá para refazer: avatar, versões antigas e arquivos da montagem. O vídeo pronto, a capa, os cortes e os textos ficam.'), cx);
}

/** A capa: o que já foi criado, qual vale e mais uma opção num clique. Roda sem abrir o Terminal. */
function blocoCapa(v) {
  const c = v.capas, podeJa = v.etapas.copy === 'feito' || c.opcoes.length; if (v.situacao === 'cancelada' || !podeJa) return null;
  const nome = ia => ia === 'antigravity' ? 'Gemini' : ia ? nomeIA(ia) : 'Do próprio vídeo', ias = {capa: v.ias.capa}, g = c.gerando;
  const texto0 = (c.opcoes.length ? c.opcoes[c.opcoes.length - 1].texto : v.texto_capa || '').trim(), tx = h('input', {id: 'txcapa', type: 'text', maxLength: 40, value: texto0, oninput: () => tx.value.trim() === texto0 ? pend.delete('capa') : pend.set('capa', 'o texto da capa')});
  return h('section.cartao.capa', {}, h('h2', {}, 'Capa'), !c.opcoes.length && !g && h('p.dica', {}, 'A IA cria a arte. O rosto de quem fala e o texto entram por cima.'),
    c.opcoes.length ? h('div.capas' + (v.formato === 'longo' ? '.deitada' : ''), {role: 'radiogroup', 'aria-label': 'Qual capa usar'}, c.opcoes.map(o => h('label.opcao', {}, h('input', {type: 'radio', name: 'qualcapa', checked: o.n === c.escolhida, onchange: () => api(`videos/${v.id}/usarcapa`, {n: o.n}).then(() => recado('Capa trocada.'), e => recado(e.message, true))}),
      h('span.quadro', {}, h('img', {src: `/midia/capa/${v.id}/${o.n}.jpg`, alt: o.texto})), h('small', {}, nome(o.ia))))) : null,
    g ? h('p.trabalhando', {role: 'status'}, `O ${nome(g.ia)} está criando a arte. Leva cerca de um minuto.`) : [c.erro && h('div.aviso.grave', {}, c.erro),
      h('div.lado.folga', {}, h('div.campo.largo', {}, h('label', {htmlFor: 'txcapa'}, 'Texto da capa'), tx), h('div.campo', {}, h('label', {}, 'Quem cria'), h('div.pares', {role: 'radiogroup', 'aria-label': 'Quem cria a capa'}, PARTES.find(p => p.id === 'capa').so.map(([id, n]) => h('label', {}, h('input', {type: 'radio', name: 'iacapa', value: id, checked: ias.capa === id, onchange: () => { ias.capa = id; }}), h('span', {}, n)))))),
      h('div.acoes', {}, botao(c.opcoes.length ? 'Criar outra opção' : 'Criar capa', c.opcoes.length ? '' : 'forte', async () => { await api(`videos/${v.id}/capa`, {ia: ias.capa, texto: tx.value}); await salvou('capa', 'Pedi a capa.'); }),
        c.escolhida && h('a.botao', {href: `/midia/capa/${v.id}/${c.escolhida}.jpg`, download: v.id + '-capa.jpg'}, 'Baixar capa'))]);
}

// ---------- concorrentes
const SITP = p => p.situacao === 'coletando' ? ['anda', 'Procurando'] : p.situacao === 'parou' ? ['espera', 'Parou'] : p.falta_vidiq.length ? ['espera', p.modo === 'assunto' ? 'Falta Instagram e TikTok' : 'Falta o Instagram'] : p.situacao === 'pronta' ? ['pronto', plural(p.ideias.length ?? p.ideias, 'ideia', 'ideias')] : ['anda', 'Pronta para analisar'];
const seloP = p => { const [c, n] = SITP(p); return h('span.selo.' + c, {}, n); };
let busca = null;  // o que está sendo preenchido sobrevive à troca de tela
function telaConcorrentes() {
  const livres = ideiasLivres();
  const b = busca = busca || {modo: 'assunto', perfis: ['', '', ''], tema: '', periodo: 'ano', outras: false, formato: D.config.formato_padrao, quantos: 10};
  const opcoes = (nome, rot, ops, chave, mudou) => h('div.campo', {}, h('label', {}, rot), h('div.pares', {role: 'radiogroup', 'aria-label': rot}, ops.map(([v, t]) => h('label', {}, h('input', {type: 'radio', name: nome, value: v, checked: b[chave] === v, onchange: () => { b[chave] = v; if (mudou) mudou(); }}), h('span', {}, t)))));
  const dica = h('p.dica'), porAssunto = h('div'), porPerfil = h('div'), redes = h('label.marca-op', {}, h('input', {type: 'checkbox', id: 'outras', checked: b.outras, onchange: e => { b.outras = e.target.checked; }}), h('span', {}, h('b', {}, 'Buscar também no Instagram e no TikTok'), h('small', {}, 'O Claude busca pelo vidIQ e gasta 5 créditos de lá. O YouTube não gasta nada.')));
  const diz = () => { porAssunto.hidden = b.modo !== 'assunto'; porPerfil.hidden = !porAssunto.hidden; redes.hidden = b.formato === 'longo'; dica.textContent = b.formato === 'longo' ? 'Link do canal do YouTube. O Instagram só tem vídeo curto.' : 'Link do canal do YouTube ou do perfil do Instagram. Pode misturar.'; }; diz();
  const erro = h('p.erro', {role: 'alert'});
  const caixas = h('div.perfis'), mais = botao('Adicionar perfil', 'leve', () => { b.perfis.push(''); poe(); $('#perfil' + (b.perfis.length - 1)).focus(); });
  const poe = () => { mais.hidden = b.perfis.length >= 5; caixas.replaceChildren(...b.perfis.map((x, i) => h('input', {type: 'text', id: 'perfil' + i, value: x, autocomplete: 'off', spellcheck: false, 'aria-label': `Perfil ${i + 1}`, placeholder: ['https://www.youtube.com/@canal', 'https://www.instagram.com/perfil', 'Mais um, se quiser'][Math.min(i, 2)], oninput: e => { b.perfis[i] = e.target.value; }}))); }; poe();
  porPerfil.append(dica, caixas, h('div.acoes', {}, mais));
  porAssunto.append(h('div.campo', {}, h('label', {htmlFor: 'tema'}, 'Qual assunto?'), h('input', {type: 'text', id: 'tema', maxLength: 200, value: b.tema, placeholder: 'Ex.: atendimento no WhatsApp', oninput: e => { b.tema = e.target.value; }}), h('p.dica', {}, 'Escreva como alguém pesquisaria. Eu busco também as variações que as pessoas mais digitam.')),
    opcoes('pt', 'Publicados', [['mes', 'No último mês'], ['ano', 'No último ano'], ['sempre', 'Em qualquer data']], 'periodo'), redes);
  const enviar = () => ({formato: b.formato, quantos: b.quantos, ...(b.modo === 'assunto' ? {tema: b.tema, periodo: b.periodo, outras: b.outras && b.formato === 'reel'} : {perfis: b.perfis})});
  return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Ideias'), h('p.sub', {}, 'O que mais deu certo num assunto, ou em contas que você escolhe, vira ideia para o seu próximo vídeo.'))),
    livres.length ? h('section.cartao', {}, h('h2', {}, 'Prontas para virar vídeo'), listaIdeias(livres.slice(0, 8), i => { usarIdeia(i); location.hash = '#/novo'; }), livres.length > 8 ? h('p.sub.folga', {}, `Mais ${livres.length - 8} dentro das pesquisas.`) : null) : null,
    h('section.cartao.iris', {}, opcoes('pm', 'Onde procurar', [['assunto', 'Em um assunto'], ['perfis', 'Em concorrentes']], 'modo', diz), porAssunto, porPerfil,
      h('div.lado', {}, opcoes('pf', 'Que vídeo você vai fazer', [['reel', 'Curto'], ['longo', 'YouTube longo']], 'formato', diz), opcoes('pq', 'Quantos vídeos estudar', [[10, '10'], [20, '20'], [30, '30']], 'quantos')), erro,
      h('div.acoes', {}, botao('Procurar vídeos', 'forte.cta', async () => { erro.textContent = ''; try { const r = await api('pesquisas', enviar()); busca = null; await buscar(); location.hash = '#/concorrentes/' + r.id; } catch (e) { erro.textContent = e.message; } }))),
    h('section.cartao', {}, h('h2', {}, 'Pesquisas'), D.pesquisas.length ? h('ul.lista', {}, D.pesquisas.map(p => h('li', {}, h('div.linha', {}, h('h3', {}, h('a', {href: '#/concorrentes/' + p.id}, p.nome)), seloP(p)), h('p.sub', {}, `${p.modo === 'assunto' ? 'Assunto' : 'Concorrentes'}, ${p.formato === 'longo' ? 'vídeo longo' : 'vídeo curto'}, ${plural(p.videos, 'vídeo', 'vídeos')}, ${quando(p.atualizado)}`)))) : h('p.vazio', {}, 'Nenhuma pesquisa ainda.'))];
}
const PERIODO = {mes: 'no último mês', ano: 'no último ano', sempre: 'em qualquer data'}, REDE = {youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok'}, vezes = v => v.nota.toLocaleString('pt-BR') + '×';
const numeroBr = n => new Intl.NumberFormat('pt-BR', {notation: 'compact', maximumFractionDigits: 1}).format(n);
function ideiasDe(p, id, quem, cita) {
  const marcadas = new Set(), livres = p.ideias.filter(i => !i.producao);
  const cria = botao('Marque as ideias que você quer', 'forte.cta', async () => {
    if (marcadas.size === 1) { const i = p.ideias.find(x => marcadas.has(x.n)); pend.clear(); usarIdeia({...i, pesquisa: id, formato: p.formato, de: p.nome}); location.hash = '#/novo'; return; }
    const r = await api(`pesquisas/${id}/criar`, {ideias: [...marcadas]}); pend.clear(); await buscar(); if (r.criados.length) { recado(`${r.criados.length} vídeos criados. Estão em Vídeos.`); await redesenhar(); } });
  const conta = () => { cria.disabled = !marcadas.size; cria.firstChild.data = marcadas.size === 1 ? 'Seguir com esta ideia' : marcadas.size ? `Criar ${marcadas.size} vídeos` : 'Marque as ideias que você quer'; }; conta();
  return p.ideias.length ? h('section.cartao', {}, h('h2', {}, 'Ideias para você'), h('p.dica', {}, 'Cada uma vira um vídeo na esteira, com texto próprio. Nada gasta crédito até você aprovar a copy.'),
      h('div.ideias-lista', {}, p.ideias.map(i => h('label.ideia' + (i.producao ? '.feita' : ''), {}, i.producao ? icone('feito') : h('input', {type: 'checkbox', onchange: e => { e.target.checked ? marcadas.add(i.n) : marcadas.delete(i.n); marcadas.size ? pend.set('ideias', 'as ideias marcadas') : pend.delete('ideias'); conta(); }}),
        h('div', {}, h('b', {}, i.titulo), h('p.gancho-i', {}, `“${i.gancho}”`), h('p.sub', {}, i.porque), h('p.sub', {}, 'Baseado em: ', i.referencias.map(cita).filter(Boolean).map((x, k) => [k ? ', ' : '', x])), i.producao && h('a.ligacao', {href: '#/video/' + i.producao}, 'Abrir o vídeo', icone('seta')))))),
      livres.length ? h('div.acoes.folga', {}, cria) : null, h('div.acoes.folga', {}, botoesClaude(`Pedir mais ideias no ${nomeIA(quem)}`, 'pesquisa', id)), caixaComando()) : null;
}
async function telaPesquisa(id) {
  const p = await api('pesquisas/' + id);
  const lendo = p.situacao === 'coletando', ig = p.falta_vidiq, assunto = p.modo === 'assunto', usados = new Set(p.ideias.flatMap(i => i.referencias)), por = new Map(p.videos.map(v => [v.id, v])), quem = ig.length ? 'claude' : D.partes.pesquisa;
  const ref = v => h('div.ref-caixa', {}, h('a.ref', {href: v.url, target: '_blank', rel: 'noopener'}, h('span.quadro', {}, v.capa ? h('img', {src: `/midia/pesquisa/${id}/${v.id}.jpg`, alt: '', loading: 'lazy'}) : null), h('b', {}, assunto ? numeroBr(v.views) : vezes(v)), h('span', {}, v.titulo || 'Sem título'), h('small', {}, assunto ? `${REDE[v.rede]}, ${v.conta}` : `${numeroBr(v.views)} visualizações, ${v.conta}`), assunto && v.nota != null && h('small', {}, vezes(v) + ' o normal da conta'), v.anuncio && h('small.alerta', {}, 'Parece anúncio pago'), lendo ? null : !v.fala && h('small', {}, 'Sem fala para ler')),
    assunto && !lendo && !usados.has(v.id) && botao('Tirar da lista', 'leve', async () => { await api(`pesquisas/${id}/tirar`, {video: v.id}); recado('Tirei. Se houver outro na fila, ele entra no lugar.'); await redesenhar(); }));
  const agora = lendo ? h('section.agora', {}, h('h2', {}, assunto ? 'Procurando os mais vistos' : 'Lendo os perfis'), h('p.trabalhando', {role: 'status'}, p.passo || 'Um momento'), h('p.dica', {}, 'Leva de um a três minutos. Pode sair desta página.'))
    : p.situacao === 'parou' ? h('section.agora', {}, h('h2', {}, 'A busca parou'), h('p', {}, p.erro), h('div.acoes', {}, botao('Tentar de novo', 'forte', async () => { await api(`pesquisas/${id}/coletar`, {}); await redesenhar(); })))
    : p.ideias.length && !ig.length ? null : h('section.agora', {}, h('h2', {}, ig.length ? (assunto ? 'Falta buscar no Instagram e no TikTok' : 'Falta ler o Instagram') : 'Agora a IA estuda estes vídeos'),
      h('p', {}, ig.length ? assunto ? 'O Claude busca o assunto nas duas redes pelo vidIQ, que precisa estar ligado na sua conta do Claude e gasta 5 créditos de lá. Junta com o YouTube e já devolve as ideias.' : `O Claude lê ${ig.join(' e ')} pelo vidIQ, que precisa estar ligado na sua conta do Claude e gasta 5 créditos do vidIQ por página de 12 reels. Depois já devolve as ideias.` : `O ${nomeIA(quem)} lê a fala de cada um, explica por que funcionou e devolve ideias para o seu negócio aqui.`),
      h('div.acoes', {}, botoesClaude(`${ig.length ? (assunto ? 'Buscar e achar ideias' : 'Ler e achar ideias') : 'Achar ideias'} no ${nomeIA(quem)}`, 'pesquisa', id, true)), caixaComando());
  return {dado: p, secao: 'concorrentes', titulo: p.nome, pai: ['Ideias', '#/concorrentes'], nos: [
    h('div.cabeca', {}, h('div', {}, h('h1', {}, p.nome), h('p.sub', {}, `${p.formato === 'longo' ? 'Vídeo longo' : 'Vídeo curto'}, ${assunto ? `${plural(p.videos.length, 'vídeo', 'vídeos')} desse assunto ${PERIODO[p.periodo || 'ano']}` : plural(p.videos.length, 'vídeo que passou do normal', 'vídeos que passaram do normal')}`)), seloP(p)), agora,
    p.avisos.length ? h('div.aviso', {}, p.avisos.join(' ')) : null,
    ideiasDe(p, id, quem, r => { const v = por.get(r); return v && h('a', {href: v.url, target: '_blank', rel: 'noopener'}, `${v.titulo.slice(0, 60) || v.conta} (${v.nota != null ? vezes(v) : numeroBr(v.views)})`); }),
    p.analise.trim() ? h('details.cartao', {}, h('summary', {}, 'O que os vídeos têm em comum'), md(p.analise)) : null,
    p.videos.length ? h('section.cartao', {}, h('h2', {}, assunto ? 'Os mais vistos' : 'O que mais deu certo'), h('p.dica', {}, (assunto ? 'O número grande é o de visualizações. ' : '') + '3× quer dizer três vezes o número normal de visualizações daquela conta.'), h('div.refs' + (p.formato === 'longo' ? '.deitada' : ''), {}, p.videos.map(ref)),
      assunto && p.formato === 'reel' && !p.outras && !lendo && h('div.acoes.folga', {}, botao('Buscar também no Instagram e no TikTok', '', async () => { await api(`pesquisas/${id}/outras`, {}); await redesenhar(); scrollTo(0, 0); }), h('span.sub', {}, 'Gasta 5 créditos do vidIQ.'))) : null]};
}

const SIT = {em_andamento: 'em andamento', esperando_dono: 'esperando você', concluido: 'concluído', cancelado: 'cancelado'};
function telaEquipe() {
  const ta = h('textarea', {id: 'ped', rows: 3, placeholder: 'Ex.: preparar a campanha de lançamento da mentoria, do posicionamento aos anúncios', oninput: () => { ta.value.trim() ? pend.set('tela', 'o pedido') : pend.delete('tela'); }});
  const areas = [...new Set(D.equipe.map(a => a.area))];
  const vivos = D.trabalhos.filter(t => ['em_andamento', 'esperando_dono'].includes(t.situacao)), fim = D.trabalhos.filter(t => !vivos.includes(t));
  const item = t => h('li', {}, h('div.linha', {}, h('h3', {}, h('a', {href: '#/equipe/' + t.id}, t.titulo)), h('span.sub', {}, `${SIT[t.situacao]}, atualizado ${quando(t.atualizado)}`)), t.espera && h('p', {}, t.espera), t.perguntas.length ? h('p', {}, plural(t.perguntas.length, 'pergunta para você', 'perguntas para você')) : null);
  return [h('div.cabeca', {}, h('h1', {}, 'Equipe')),
    h('div.cartao.iris', {}, h('label', {htmlFor: 'ped'}, h('h2', {}, 'Pedir um trabalho')), h('p.dica', {}, 'Peça o resultado. O Operador decide quem da equipe faz cada parte.'), ta, h('div.acoes.folga', {}, botao('Abrir trabalho', 'forte.cta', async () => { const r = await api('trabalhos', {pedido: ta.value}); pend.clear(); location.hash = '#/equipe/' + r.id; }))),
    h('section.cartao', {}, h('h2', {}, 'Trabalhos abertos'), vivos.length ? h('ul.lista', {}, vivos.map(item)) : h('p.vazio', {}, 'Nenhum trabalho aberto.')),
    fim.length ? h('details.cartao', {}, h('summary', {}, `Encerrados (${fim.length})`), h('ul.lista', {}, fim.map(item))) : null,
    h('section.cartao', {}, h('h2', {}, 'Quem faz o quê'), h('p.dica', {}, 'Você fala com o Operador. Ele distribui para estes 14.'), h('div.areas', {}, areas.map(ar => h('div', {}, h('h3.olho', {}, ar), h('dl', {}, D.equipe.filter(a => a.area === ar).map(a => [h('dt', {}, a.nome), h('dd', {}, resumoAgente(a.quando))]))))))];
}
const resumoAgente = q => { const t = q.replace(/^quando\s+(for preciso|houver|o assunto for)?\s*/i, '').split(/[:.]/)[0].trim(); return t[0].toUpperCase() + t.slice(1) + '.'; };

async function telaTrabalho(id) {
  const t = await api('trabalhos/' + id), vivo = ['em_andamento', 'esperando_dono'].includes(t.situacao);
  const marcar = (s, txt) => botao(txt, 'leve', async () => { await api(`trabalhos/${id}/marcar`, {situacao: s}); recado('Trabalho ' + SIT[s] + '.'); await redesenhar(); });
  return {dado: t, nos: [h('div.cabeca', {}, h('div', {}, h('h1', {}, t.titulo), h('p.sub', {}, SIT[t.situacao]))),
    t.espera && h('div.aviso', {}, t.espera),
    t.perguntas.length ? h('section.agora', {}, h('h2', {}, 'A equipe precisa saber'), t.perguntas.map((p, i) => { const ta = h('textarea', {id: 'r' + i, rows: 2, oninput: () => { pend.set('tela', 'o que você escreveu'); }});
      return h('div.campo', {}, h('label', {htmlFor: 'r' + i}, p), ta, h('div.acoes.folga', {}, botao('Responder', '', async () => { if ([...document.querySelectorAll('.agora textarea')].some(x => x !== ta && x.value.trim())) { await api(`trabalhos/${id}/responder`, {pergunta: p, resposta: ta.value}); recado('Resposta anotada. As outras continuam na tela.'); ta.closest('.campo').remove(); return; } await api(`trabalhos/${id}/responder`, {pergunta: p, resposta: ta.value}); pend.clear(); recado('Resposta anotada.'); await redesenhar(); }))); })) : null,
    vivo && h('div.acoes', {}, botoesClaude(`Continuar no ${nomeIA(D.partes.equipe)}`, 'trabalho', id, true), marcar('concluido', 'Marcar como concluído'), marcar('cancelado', 'Cancelar trabalho')), !vivo && h('div.acoes', {}, marcar('em_andamento', 'Reabrir trabalho')), caixaComando(), h('br'),
    t.arquivos.map(a => h('details', {}, h('summary', {}, a.nome), a.texto != null ? md(a.texto) : /\.(png|jpe?g|webp)$/.test(a.nome) ? h('img.arte', {src: `/midia/trabalho/${id}/${encodeURIComponent(a.nome)}`, alt: a.nome, loading: 'lazy'}) : /\.(html|pdf|mp4)$/.test(a.nome) ? h('p', {}, h('a', {href: `/midia/trabalho/${id}/${encodeURIComponent(a.nome)}`, target: '_blank', rel: 'noopener'}, 'Abrir em outra aba')) : h('p.sub', {}, `Está em trabalhos/${id}/${a.nome}`))), h('details', {open: !t.arquivos.length}, h('summary', {}, 'Pedido, plano e andamento'), md(t.corpo))]};
}

async function telaEmpresa() {
  const p = await api('empresa'), campos = [];
  const cont = h('span.sub'), salvar = botao('Salvar perfil', 'forte', async () => {
    const m = campos.filter(c => c.ta.value.trim() !== c.valor).map(c => ({secao: c.secao, nome: c.nome, dica: c.dica, valor: c.ta.value}));
    if (!m.length) return recado('Nada mudou.');
    await api('empresa', {versao: p.versao, campos: m}); pend.clear(); recado('Perfil salvo.'); await redesenhar(); });
  const nos = p.secoes.map((s, i) => { const vazios = s.campos.filter(c => c.pendente).length;
    return h('details.secao', {open: i === 0}, h('summary', {}, s.titulo, h('small', {}, vazios ? `${s.campos.length - vazios} de ${s.campos.length}` : 'completo')), h('div', {}, s.campos.map((c, j) => {
    const id = `f${i}-${j}`, ta = h('textarea', {id, value: c.valor, placeholder: c.dica, rows: c.nome ? 1 : 4, 'aria-label': c.nome ? null : s.titulo, oninput: () => { pend.set('tela', 'o que você escreveu'); }});
    campos.push({secao: s.titulo, nome: c.nome, dica: c.dica, valor: c.valor, pendente: c.pendente, ta});
    return h('div.campo', {}, c.nome && h('label', {htmlFor: id}, c.nome), ta, c.valor && c.pendente && h('p.dica', {}, 'Falta completar o que está entre < >.')); }))); });
  const faltam = campos.filter(c => c.pendente).length; cont.textContent = faltam ? plural(faltam, 'campo para completar', 'campos para completar') : 'Tudo respondido';
  return {dado: p, nos: [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Empresa'), h('p.sub', {}, 'Todo agente lê isto antes de trabalhar. Deixe em branco o que não souber: a equipe pergunta em vez de inventar.'))),
    faltam > 8 && h('div.bloco', {}, h('p', {}, `Prefere responder conversando? O ${nomeIA(D.partes.equipe)} faz a entrevista e preenche para você.`), h('div.acoes.folga', {}, botoesClaude(`Fazer a entrevista no ${nomeIA(D.partes.equipe)}`, 'instalar')), caixaComando()),
    ...nos, h('div.barra', {}, salvar, cont)]};
}

function telaAjustes() {
  const c = D.config, m = {};
  const sel = (id, rot, val, ops, chave, num) => { const s = h('select', {id, onchange: () => { m[chave] = s.value; pend.set('tela', 'o que você escreveu'); }}, ops.map(([v, t]) => h('option', {value: v}, t))); s.value = val || ''; return h('div.campo', {}, h('label', {htmlFor: id}, rot), s); };
  return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Ajustes'), h('p.sub', {}, h('a', {href: '#/inicio'}, 'Refazer o começo guiado')))),
    blocoMaquina(), h('div.grade', {}, h('section.cartao', {}, h('h2', {}, 'Padrão do vídeo novo'), sel('a1', 'Edição do vídeo vertical', c.estilo_reel, D.estilos.filter(e => e.formatos.includes('reel')).map(e => [e.id, e.nome]), 'estilo_reel'),
      sel('a2', 'Formato', c.formato_padrao, [['reel', 'Vídeo curto'], ['longo', 'Vídeo longo para YouTube']], 'formato_padrao'),
      h('div.campo', {}, h('label', {htmlFor: 'a3'}, 'Duração em segundos'), h('input', {id: 'a3', type: 'number', min: 5, max: 3600, value: c.duracao_padrao_s, oninput: e => { m.duracao_padrao_s = e.target.value; pend.set('tela', 'o que você escreveu'); }})),
      sel('a4', 'Marca', c.marca_padrao, [['', 'Decidir em cada vídeo'], ...D.marcas.map(x => [x, x])], 'marca_padrao'),
      h('div.campo', {}, h('label', {htmlFor: 'a5'}, 'Seu link principal'), h('input', {id: 'a5', type: 'text', value: c.link_principal || '', placeholder: 'https://', autocomplete: 'off', spellcheck: false, oninput: e => { m.link_principal = e.target.value; pend.set('tela', 'o que você escreveu'); }}), h('p.dica', {}, 'Página, checkout ou WhatsApp. Cada vídeo ganha uma versão dele que marca os cliques.')),
      botao('Salvar ajustes', 'forte', async () => { await api('config', m); if (novo && !novo.pedido.trim()) novo = null; pend.clear(); recado('Ajustes salvos.'); await redesenhar(); })),
      h('section.cartao', {}, h('h2', {}, 'Aparência'), h('div.pares', {role: 'radiogroup', 'aria-label': 'Aparência'}, [['escuro', 'Escura'], ['claro', 'Clara'], ['sistema', 'Igual ao Mac']].map(([v, t]) => h('label', {}, h('input', {type: 'radio', name: 'tema', checked: document.documentElement.dataset.tema === v, onchange: () => { vestir(v); lateral(true); }}), h('span', {}, t)))),
      h('h2.folga-g', {}, 'Avatares do HeyGen'), h('p.dica', {}, D.heygen.atualizado ? `${plural(D.heygen.avatares.length, 'avatar', 'avatares')} e ${plural(D.heygen.vozes.length, 'voz', 'vozes')}, buscados ${quando(D.heygen.atualizado)}. Criou um avatar novo no HeyGen? Atualize a lista.` : 'A lista ainda não foi buscada.'),
      h('div.acoes', {}, botoesClaude('Atualizar lista no Claude', 'avatares')))), blocoDisco()];
}

// ---------- empresas
const letra = n => ([...(n || '').trim()][0] || '?').toUpperCase();
/** Troca de empresa ou cria outra. Cada uma tem o próprio painel: trocar é ir para o endereço dela. */
function abrirEmpresas() {
  if (!D || $('dialog[open]')) return;
  const ir = async (c, d) => { const r = await api(c, d); location.href = r.url; };
  const erro = h('p.erro', {role: 'alert'}), campo = h('input', {type: 'text', id: 'nova-empresa', maxLength: 60, autocomplete: 'off', placeholder: 'Ex.: Clínica Aurora', onkeydown: e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); cria.click(); } }});
  const cria = botao('Criar empresa', 'forte', async () => { erro.textContent = ''; try { await ir('empresas', {nome: campo.value}); } catch (e) { erro.textContent = e.message; } });
  const dlg = h('dialog.busca.empresas', {'aria-label': 'Empresas', onclick: e => { if (e.target === dlg) dlg.close(); }, onclose: () => dlg.remove()},
    h('h2', {}, 'Empresas'), h('div.achados', {}, D.empresas.map(x => { const aqui = x.id === D.empresa.id;
      return h('button', {type: 'button', 'aria-current': aqui ? 'true' : null, onclick: () => aqui ? dlg.close() : ir('empresas/abrir', {id: x.id}).catch(e => recado(e.message, true))}, h('i.letra', {'aria-hidden': 'true'}, letra(x.nome)), h('span', {}, x.nome), h('small', {}, aqui ? 'Você está aqui' : x.esperando ? plural(x.esperando, 'item esperando você', 'itens esperando você') : '')); })),
    h('div.nova-empresa', {}, h('label', {htmlFor: 'nova-empresa'}, 'Nova empresa'), h('div.lado', {}, campo, cria), erro, h('p.dica', {}, 'Ela ganha um painel só dela, com perfil, vídeos e equipe separados. O HeyGen e as IAs são os mesmos.')));
  document.body.append(dlg); dlg.showModal();
}
$('#qual-empresa').onclick = abrirEmpresas;

// ---------- barra lateral
$('.lateral').prepend(topografia()); $('.lateral .marca').prepend(marca()); $('.lateral .marca b').className = 'texto-cromo';
document.querySelectorAll('.lateral nav a').forEach(a => a.prepend(icone(a.dataset.icone)));
$('.abre-busca').prepend(icone('busca')); $('.abre-busca').onclick = abrirBusca;
document.querySelectorAll('.tema').forEach(b => { b.onclick = () => { vestir(ehEscuro() ? 'claro' : 'escuro'); lateral(true); const r = document.querySelectorAll('input[name=tema]'); if (r.length) r[ehEscuro() ? 0 : 1].checked = true; }; });
let lado = '';
/** Contadores, vídeos em andamento e o estado do computador. Só mexe quando algo mudou. */
function lateral(forca) {
  const f = falta(), abertos = D.videos.filter(v => v.situacao === 'em_andamento'), retrato = JSON.stringify([abertos.map(v => [v.id, v.titulo, v.etapa, v.etapas]), D.trabalhos, D.empresa_faltam, f, !M, D.empresa, D.empresas]);
  if (!forca && retrato === lado) return; lado = retrato;
  const n = {videos: abertos.filter(pedeCopy).length, equipe: D.trabalhos.reduce((s, t) => s + (['em_andamento', 'esperando_dono'].includes(t.situacao) ? t.perguntas.length : 0), 0)};
  for (const [s, q] of Object.entries(n)) { const a = $(`.lateral [data-secao=${s}]`); a.querySelector('.conta')?.remove(); if (q) a.append(h('span.conta', {'aria-label': plural(q, 'item esperando você', 'itens esperando você')}, String(q))); }
  const fora = D.empresas.reduce((s, x) => s + (x.id === D.empresa.id ? 0 : x.esperando), 0), qe = $('#qual-empresa');
  qe.replaceChildren(h('i.letra', {'aria-hidden': 'true'}, letra(D.empresa.nome)), h('span', {}, D.empresa.nome), ...(fora ? [h('span.conta', {'aria-label': `${fora} esperando você em outras empresas`}, String(fora))] : []), icone('dentro')); qe.setAttribute('aria-label', `Empresa: ${D.empresa.nome}. Trocar ou criar outra`);
  const an = $('#andando'); an.hidden = !abertos.length; an.replaceChildren(h('p.olho', {}, 'Em andamento'), ...abertos.slice(0, 5).map(v => h('a.andando' + (pedeCopy(v) ? '.espera' : ''), {href: '#/video/' + v.id, title: v.titulo}, h('span', {}, v.titulo), h('small', {}, pedeCopy(v) ? 'Aprovar' : NOMES[v.etapa]))));
  document.querySelectorAll('.tema').forEach(b => { const t = ehEscuro() ? 'Tema claro' : 'Tema escuro'; b.replaceChildren(icone(ehEscuro() ? 'sol' : 'lua'), ...(b.classList.contains('so-icone') ? [] : [t])); b.setAttribute('aria-label', 'Mudar para ' + t.toLowerCase()); });
  $('#maquina').replaceChildren(icone('maquina'), h('span', {}, h('b', {}, 'Este computador'), h('small', {}, !M ? 'Conferindo' : f.length ? plural(f.length, 'coisa para resolver', 'coisas para resolver') : 'Tudo pronto')));
}

// ---------- navegação
const buscar = async () => { D = await api('tudo'); };
const rota = () => { const p = location.hash.replace(/^#\/?/, '').split('/'); return {nome: p[0] || 'videos', id: p[1], parte: p[2]}; };
async function montar() {
  const {nome, id, parte} = rota(), ok = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$/.test(id || '');
  if (nome === 'inicio' || (nome === 'videos' && !D.config.comecou && !D.videos.length)) return telaInicio();
  if (nome === 'novo') return {dado: D.heygen.atualizado || '', nos: telaNovo(), secao: 'novo', titulo: 'Novo vídeo'};
  if (nome === 'video' && ok) { return {...await telaVideo(id, parte), secao: 'videos', pai: ['Vídeos', '#/']}; }
  if (nome === 'equipe') { if (ok) { const r = await telaTrabalho(id); return {...r, secao: 'equipe', titulo: r.dado.titulo, pai: ['Equipe', '#/equipe']}; } return {dado: [D.trabalhos, D.equipe], nos: telaEquipe(), secao: 'equipe', titulo: 'Equipe'}; }
  if (nome === 'resultados') return telaResultados();
  if (nome === 'estilos') return {dado: [D.meus_estilos, D.estilos], nos: telaEstilos(), secao: 'novo', titulo: 'Estilos', pai: ['Novo vídeo', '#/novo']};
  if (nome === 'concorrentes') return ok ? telaPesquisa(id) : {dado: [D.pesquisas, D.partes], nos: telaConcorrentes(), secao: 'concorrentes', titulo: 'Ideias'};
  if (nome === 'empresa') return {...await telaEmpresa(), secao: 'empresa', titulo: 'Empresa'};
  if (nome === 'ajustes') return {dado: [{...D.config, ias: 0}, D.heygen, M], nos: telaAjustes(), secao: 'ajustes', titulo: 'Ajustes'};
  return {dado: [D.videos, D.trabalhos, D.empresa_faltam, D.problemas, D.partes, D.versao_nova, falta()], nos: telaVideos(), secao: 'videos', titulo: 'Vídeos'};
}
async function desenhar(entrou) {
  const minha = ++vez;
  try {
    await buscar();
    lateral(); const r = await montar(); if (minha !== vez) return;
    if (caiu) { caiu = false; recado('O painel voltou.'); }
    const retrato = JSON.stringify(r.dado); if (!entrou && retrato === ultimo) return;
    if (!entrou && (pend.size || $('main').contains(document.activeElement) && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && $('.guia'))) return;
    ultimo = retrato;
    const abertos = entrou ? [] : [...document.querySelectorAll('main details[open]>summary')].map(s => s.textContent);
    $('main').replaceChildren(...(typeof r.nos === 'function' ? r.nos() : r.nos).flat(3).filter(Boolean));
    acenderHelice();
    const cam = $('.caminho'), pa = cam && cam.querySelector('[aria-current]'); if (pa) cam.scrollLeft = pa.offsetLeft - (cam.clientWidth - pa.offsetWidth) / 2;  // no celular as sete paradas não cabem
    document.querySelectorAll('main details>summary').forEach(s => { if (abertos.includes(s.textContent)) s.parentNode.open = true; });
    document.body.classList.toggle('guiado', r.titulo === 'Começo');
    document.title = `${r.titulo} | ${D.empresa.nome}`;
    $('.trilho').replaceChildren(...[h('a', {href: '#/'}, D.empresa.nome), r.pai && h('a', {href: r.pai[1]}, r.pai[0]), h('span', {'aria-current': 'page'}, r.titulo)].filter(Boolean).flatMap((x, i) => i ? [icone('dentro'), x] : [x]));
    $('.topo .botao').hidden = r.secao === 'novo';
    document.querySelectorAll('.lateral nav a[data-secao]').forEach(a => a.dataset.secao === r.secao ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
    if (entrou === 'navegou') { scrollTo(0, 0); ($('.pergunta h1') || $('main')).focus({preventScroll: true}); }
  } catch (e) {
    if (minha !== vez) return;
    if (!entrou && !caiu) { caiu = true; recado('Parei de atualizar: ' + e.message, true); }
    if (entrou) $('main').replaceChildren(h('div.agora', {}, h('h2', {}, 'Não consegui abrir'), h('p', {}, e.message), h('div.acoes', {}, botao('Tentar de novo', '', () => desenhar('navegou')), h('a', {href: '#/'}, 'Voltar para os vídeos'))));
  }
}
const redesenhar = () => { ultimo = ''; return desenhar(); };
let voltando = false, onde = location.hash;
addEventListener('hashchange', () => {
  if (location.hash === '#conteudo') { history.replaceState(null, '', onde || '#/'); $('main').focus(); return; }
  if (voltando) { voltando = false; return; }
  if (pend.size && !confirm('Sair sem salvar o que você escreveu?')) { voltando = true; location.hash = onde; return; }
  pend.clear(); onde = location.hash; if (tocando) { tocando.pause(); tocando = null; } desenhar('navegou');
});
addEventListener('beforeunload', e => { if (pend.size || (novo && novo.pedido.trim())) e.preventDefault(); });
setInterval(() => { if (!document.hidden) desenhar(); }, 4000);
setInterval(() => { if (!document.hidden && (falta().length || rota().nome === 'ajustes' || comeco)) checar(); }, 8000);
desenhar('primeira').then(checar);
