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
  }}, txt);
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
  if (r.aberto) return recado(oque.startsWith('ia-') ? 'Abri o Terminal. Siga por lá; esta página percebe quando terminar.' : `Abri o ${ia()} no Terminal. Ele segue de lá e esta página acompanha.`);
  let copiou = false;
  try { await navigator.clipboard.writeText(r.comando); copiou = true; } catch { /* sem permissão: mostra na tela */ }
  const alvo = $('#comando');
  if (alvo) { alvo.textContent = r.comando; alvo.hidden = false; }
  recado(copiou ? 'Comando copiado. Cole num terminal.' : 'Copie o comando que apareceu na página e cole num terminal.');
}
const caixaComando = () => h('code.comando', {id: 'comando', hidden: true});
const botoesClaude = (txt, oque, id, forte) => [
  D.abre_claude && botao(txt, forte ? 'forte' : '', () => abrirClaude(oque, id)),
  botao('Copiar comando', D.abre_claude ? 'leve' : (forte ? 'forte' : ''), () => abrirClaude(oque, id, true))];

const ia = () => (D.ias.find(i => i.id === D.ia) || D.ias[0]).nome;

// ---------- linha do tempo
function faixa(v, grande) {
  const parada = v.situacao !== 'em_andamento';
  return h('ol.faixa' + (grande ? '.grande' : '') + (parada ? '.parada' : ''), {'aria-label': 'Etapas do vídeo'}, ORDEM.map(n => {
    const s = v.etapas[n], est = s === 'feito' ? 'feito' : s === 'aguardando_aprovacao' ? 'espera' : (n === v.etapa && !parada ? 'vez' : 'falta');
    const diz = {feito: 'pronta', espera: 'esperando você', vez: 'é a etapa de agora', falta: 'ainda não começou'}[est];
    return h(`li.clipe.c-${n}.${est}`, {title: `${NOMES[n]}: ${diz}`, 'aria-label': `${NOMES[n]}: ${diz}`}, h('span', {}, NOMES[n]));
  }));
}
const pedeCopy = v => v.situacao === 'em_andamento' && v.etapas.copy === 'aguardando_aprovacao';
const ficha = v => [v.formato === 'reel' ? 'Vertical' : 'Horizontal', `${v.duracao} s`, v.marca].filter(Boolean).join(', ');
const estilo = id => D.estilos.find(e => e.id === id) || {nome: id};
/** Miniatura: o vídeo pronto, ou quem vai falar, já no corte do formato. */
function mini(v) {
  const a = D.heygen.avatares.find(x => x.id === v.escolhas.avatar_id);
  return h('span.mini' + (v.formato === 'longo' ? '.longo' : ''), {'aria-hidden': 'true'}, v.tem_final ? h('video', {src: `/midia/video/${v.id}/final.mp4#t=1`, muted: true, preload: 'metadata', playsInline: true}) : a && a.foto ? fotoDe(a) : v.formato === 'longo' ? h('i') : h('video', {src: `/midia/previa/${v.escolhas.estilo}.mp4#t=1.5`, muted: true, preload: 'metadata', playsInline: true}));
}
const trilha = v => h('a.trilha', {href: '#/video/' + v.id}, mini(v),
  h('div', {}, h('h3', {}, v.titulo), h('p.sub', {}, `${ficha(v)}, ${estilo(v.escolhas.estilo).nome}`)),
  h('div', {}, faixa(v), pedeCopy(v) && h('p.pede', {}, 'A copy está pronta. Leia e aprove para seguir.')));

// ---------- telas
function telaVideos() {
  const abertos = D.videos.filter(v => v.situacao === 'em_andamento'), fim = D.videos.filter(v => v.situacao !== 'em_andamento');
  const sua = abertos.filter(pedeCopy), resto = abertos.filter(v => !pedeCopy(v));
  const grupo = (t, l) => l.length ? h('section', {}, h('h2', {}, t), h('div.trilhas', {}, l.map(trilha))) : null;
  const andam = resto.length, conta = [sua.length && `${sua.length} esperando você`, andam && `${andam} em andamento`, fim.length && plural(fim.length, 'encerrado', 'encerrados')].filter(Boolean).join(', ');
  const avisos = [D.problemas.length ? h('div.aviso.grave', {}, `Não consegui ler estes arquivos, então eles não aparecem aqui. Peça para o ${ia()} consertar:`, h('ul', {}, D.problemas.map(p => h('li', {}, p)))) : null, avisoPreparo(),
    D.empresa_faltam > 8 && h('div.aviso', {}, 'A equipe ainda não conhece a sua empresa, então a copy sai genérica. ', h('a', {href: '#/empresa'}, 'Preencha o perfil'), '.')];
  if (!D.videos.length) return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Faça o primeiro vídeo'), h('p.sub', {}, 'Diga o que ele precisa vender, escolha quem fala e como é editado. A copy volta para você aprovar antes de gastar crédito.'))), ...avisos, ...estudio()];
  return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Vídeos'), h('p.sub', {}, conta))), ...avisos, grupo('Esperando você', sua), grupo('Em andamento', resto), grupo('Encerrados', fim)];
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
const daVez = () => M && M.ias.find(i => i.id === D.ia);
function falta() {
  const i = daVez(); if (!i) return [];
  return [!i.instalada ? `instalar o ${i.nome}` : !i.conectada ? `entrar na sua conta do ${i.nome}` : null, M.ferramentas.some(f => !f.ok) ? 'instalar as ferramentas de edição' : null,
    i.instalada && i.conectada && i.heygen === false ? 'ligar o HeyGen' : null].filter(Boolean);
}
function avisoPreparo() {
  const f = falta(); if (!f.length) return null;
  return h('section.agora', {}, h('h2', {}, 'Falta preparar este computador'), h('p', {}, 'O Terminal abre e faz em ordem, pulando o que já existe. Ele pode pedir a senha do Mac e abrir o navegador para você entrar nas contas.'),
    h('ul', {}, f.map(x => h('li', {}, x[0].toUpperCase() + x.slice(1)))), h('div.acoes', {}, botoesClaude('Preparar tudo', 'ia-tudo', null, true), h('a', {href: '#/ajustes'}, 'Ver item por item')), caixaComando());
}
async function trocarIA(id) { await api('config', {ia: id}); await buscar(); recado(`Agora quem trabalha é o ${ia()}.`); pintarIA(); if (!pend.size) { ultimo = ''; await desenhar(); } }
function pintarIA() {
  const s = $('#ia'); if (!s || !D) return;
  if (s.options.length !== D.ias.length) s.replaceChildren(...D.ias.map(i => h('option', {value: i.id}, i.nome)));
  if (document.activeElement !== s || s.value !== D.ia) s.value = D.ia;
}
function blocoMaquina() {
  const passo = (ok, sim, nao, bt) => h('li', {}, h('span.' + (ok ? 'sim' : ok === null ? 'talvez' : 'nao'), {}, ok ? sim : nao), !ok && bt);
  const bt = (txt, oque, qual) => h('button.botao.leve', {type: 'button', onclick: () => abrirClaude(oque, null, !D.abre_claude, qual).catch(e => recado(e.message, true))}, txt);
  return h('section.bloco', {}, h('h2', {}, 'Quem trabalha'), h('p.dica', {}, 'As três leem o mesmo projeto. Dá para começar um vídeo com uma e continuar com outra.'),
    !M ? h('p.vazio', {}, 'Conferindo este computador…') : h('div.ias', {role: 'radiogroup', 'aria-label': 'IA'}, M.ias.map(i => h('div.ia' + (i.id === D.ia ? '.dela' : ''), {},
      h('label', {}, h('input', {type: 'radio', name: 'ia', checked: i.id === D.ia, onchange: () => trocarIA(i.id).catch(e => recado(e.message, true))}), h('b', {}, i.nome), h('small', {}, i.sobre)),
      h('ul', {}, passo(i.instalada, 'Instalado', 'Não instalado', bt('Instalar', 'ia-instalar', i.id)),
        i.instalada && passo(i.conectada, 'Conta conectada', 'Sem conta', bt('Entrar', 'ia-instalar', i.id)),
        i.conectada && passo(i.heygen, 'HeyGen ligado', i.heygen === null ? 'HeyGen configurado, conta não conferida' : 'HeyGen desligado', bt('Ligar HeyGen', 'ia-heygen', i.id))))) ),
    M && h('div', {}, h('br'), h('h2', {}, 'Ferramentas de edição'), h('ul.ferramentas', {}, M.ferramentas.map(f => h('li', {}, h('span.' + (f.ok ? 'sim' : 'nao'), {}, f.nome), h('small', {}, f.para)))),
      M.ferramentas.some(f => !f.ok) ? h('div.acoes.folga', {}, botoesClaude('Instalar ferramentas', 'ia-ferramentas', null, true)) : null), caixaComando());
}

const parado = matchMedia('(prefers-reduced-motion: reduce)');

/** Quem fala, voz, edição e legenda. Serve para o vídeo novo e para trocar num vídeo aberto. `e` é mudado no lugar. */
function escolhasForm(e, formato, mudou, trava = {}) {
  const nome = 'g' + Math.random().toString(36).slice(2, 7), vozes = D.heygen.vozes;
  const sel = h('select', {id: nome + 'v', disabled: trava.avatar, onchange: () => { e.voice_id = sel.value; amostra(); mudou(); }},
    h('option', {value: ''}, 'A voz do avatar'), vozes.map(v => h('option', {value: v.id}, v.nome)));
  sel.value = e.voice_id || '';
  const toca = h('button.botao', {type: 'button', onclick: () => ouvir(sel.value)}, 'Ouvir');
  const amostra = () => { const v = vozes.find(x => x.id === sel.value); toca.disabled = !v || !v.amostra; };
  amostra();
  const semLista = !D.heygen.avatares.length;
  return [
    h('fieldset', {}, h('legend', {}, 'Quem fala'),
      semLista ? h('div', {}, h('p.dica', {}, `A lista de avatares do HeyGen ainda não foi buscada. É o ${ia()} que busca, pela sua conexão.`), h('div.acoes', {}, botoesClaude('Buscar avatares', 'avatares')), caixaComando())
      : h('div.opcoes.gente' + (formato === 'longo' ? '.deitada' : ''), {role: 'radiogroup', 'aria-label': 'Avatar'}, D.heygen.avatares.map(a => h('label.opcao', {},
          h('input', {type: 'radio', name: nome + 'a', checked: e.avatar_id === a.id, disabled: trava.avatar, onchange: () => {
            e.avatar_id = a.id; e.voice_id = vozes.some(v => v.id === a.voz_padrao) ? a.voz_padrao : ''; sel.value = e.voice_id; amostra(); mudou(); }}),
          h('span.quadro', {}, fotoDe(a)), h('b', {}, a.nome), h('small', {}, a.tipo === 'foto' ? 'de uma foto' : 'de um vídeo')))),
      vozes.length ? h('div.voz', {}, h('label', {htmlFor: nome + 'v'}, 'Voz'), sel, toca) : null),
    h('fieldset', {}, h('legend', {}, 'Edição'),
      h('div.opcoes.estilos', {role: 'radiogroup', 'aria-label': 'Edição'}, D.estilos.map(s => {
        const cabe = s.formatos.includes(formato);
        return h('label.opcao', {title: s.descricao}, h('input', {type: 'radio', name: nome + 'e', checked: e.estilo === s.id, disabled: !cabe || trava.edicao, onchange: () => {
          e.estilo = s.id; e.legenda = s.legenda_padrao; leg.checked = e.legenda; mudou(); }}),
          h('span.quadro', {}, previa(s.id, cabe)), h('span.fala', {}, h('b', {}, s.nome), h('small', {}, cabe ? s.bom_para : 'Só para vídeo vertical')));
      })),
      h('label.liga', {}, leg = h('input', {type: 'checkbox', checked: e.legenda, disabled: trava.edicao, onchange: () => { e.legenda = leg.checked; mudou(); }}), 'Legenda na tela')),
  ];
}
const previa = (id, toca) => h('video', {src: `/midia/previa/${id}.mp4`, muted: true, loop: true, playsInline: true, preload: 'metadata', autoplay: !parado.matches && toca});
let leg;

const telaNovo = () => [h('div.cabeca', {}, h('h1', {}, 'Novo vídeo')), ...estudio()];

/** O vídeo como vai sair: o avatar no corte do formato, alternando com o que a edição escolhida põe na tela. */
function tela(n) {
  const a = D.heygen.avatares.find(x => x.id === n.avatar_id), longo = n.formato === 'longo';
  if (!a) return h('div.tela' + (longo ? '.longo' : ''), {}, longo ? null : previa(n.estilo, true), h('div.sem', {}, h('span', {}, 'Escolha quem fala')));
  const rosto = () => a.foto ? fotoDe(a) : h('div.sem', {}, a.nome);
  return h('div.tela' + (longo ? '.longo' : ''), {}, rosto(),
    n.estilo === 'limpo' && h('div.titulo-t', {}, 'Um título curto'),
    n.estilo === 'palco3d' && !longo && h('div.troca', {}, previa('palco3d', true)),
    n.estilo === 'painel-editorial' && h('div.troca.painel-t', {}, h('b', {}, 'O painel'), h('i'), h('i'), h('i'), h('i'), h('span', {}, rosto())),
    n.legenda && h('div.legendada', {}, 'a legenda ', h('em', {}, 'fica'), ' aqui'));
}

function estudio() {
  if (!novo) {
    const est = D.config.formato_padrao === 'longo' ? 'palco3d' : D.config.estilo_reel || 'palco3d';
    const ant = D.videos.map(v => v.escolhas).find(e => D.heygen.avatares.some(a => a.id === e.avatar_id)) || {};
    novo = {pedido: '', titulo: '', formato: D.config.formato_padrao, duracao: D.config.duracao_padrao_s, marca: D.config.marca_padrao || '',
      estilo: est, legenda: estilo(est).legenda_padrao, avatar_id: ant.avatar_id || '', voice_id: ant.voice_id || ''};
  }
  const n = novo, mon = h('aside.monitor', {'aria-label': 'Como vai ficar'}), form = h('div'), erro = h('p.erro', {role: 'alert'});
  const criar = botao('Criar vídeo', 'forte', async () => {
    erro.textContent = '';
    if (n.pedido.trim().length < 8) { erro.textContent = 'Conte em uma frase o que o vídeo precisa dizer.'; $('#pedido').focus(); return; }
    try { const r = await api('videos', n); novo = null; await buscar(); location.hash = '#/video/' + r.id; } catch (e) { erro.textContent = e.message; }
  });
  const monitor = () => {
    const a = D.heygen.avatares.find(x => x.id === n.avatar_id);
    mon.replaceChildren(tela(n), h('div', {},
      h('p.medida', {}, `${n.duracao || '?'} s, cerca de ${Math.round((n.duracao || 0) * 2.5)} palavras`),
      a && a.orientacao === 'landscape' && n.formato === 'reel' ? h('p.dica', {}, 'Gravado deitado: no vertical as laterais são cortadas, como acima.') : '', erro, criar,
      h('p.dica', {}, 'Criar não gasta crédito. O HeyGen só gera depois que você aprovar a copy.')));
  };
  const campos = () => {
    const pares = (nome, valor, ops, f) => h('div.pares', {role: 'radiogroup', 'aria-label': nome}, ops.map(([v, t]) => h('label', {}, h('input', {type: 'radio', name: nome, checked: v === valor, onchange: () => f(v)}), h('span', {}, t))));
    const dur = h('input', {id: 'dur', type: 'number', min: 5, max: 3600, value: n.duracao, oninput: () => { n.duracao = +dur.value; monitor(); }});
    form.replaceChildren(
      h('div.bloco', {}, h('label', {htmlFor: 'pedido'}, h('h2', {}, 'O que o vídeo precisa dizer')),
        h('textarea.pedido', {id: 'pedido', value: n.pedido, rows: 4, placeholder: 'O que vende, para quem, e o que a pessoa faz depois de ver. Copy pronta também serve.', oninput: e => { n.pedido = e.target.value; erro.textContent = ''; }})),
      ...escolhasForm(n, n.formato, monitor),
      h('div.lado', {}, h('div.campo', {}, h('span.legenda-campo', {}, 'Formato'), pares('Formato', n.formato, [['reel', 'Vertical'], ['longo', 'Horizontal']], v => {
          n.formato = v; if (!estilo(n.estilo).formatos.includes(v)) { n.estilo = 'palco3d'; n.legenda = estilo('palco3d').legenda_padrao; } campos(); monitor(); $(`input[name=Formato]:checked`).focus(); })),
        h('div.campo.curto', {}, h('label', {htmlFor: 'dur'}, 'Segundos'), dur),
        h('div.campo', {}, h('label', {htmlFor: 'mar'}, 'Marca'), (() => { const s = h('select', {id: 'mar', onchange: () => { n.marca = s.value; }}, h('option', {value: ''}, `Decidir com o ${ia()}`), D.marcas.map(m => h('option', {value: m}, m))); s.value = n.marca; return s; })()),
        h('div.campo.largo', {}, h('label', {htmlFor: 'tit'}, 'Nome do vídeo (opcional)'), h('input', {id: 'tit', type: 'text', maxLength: 90, value: n.titulo, placeholder: 'Sai do pedido', oninput: e => { n.titulo = e.target.value; }}))));
  };
  campos(); monitor();
  return [h('div.dupla', {}, form, mon)];
}

function avisosCopy(c) {
  if (!c) return null;
  const passa = c.alvo && c.segundos > c.alvo * 1.15;
  return h('div', {}, h('p.medida', {}, h('span', {}, plural(c.palavras, 'palavra', 'palavras')), h('span' + (passa ? '.passa' : ''), {}, `cerca de ${c.segundos} s falados, alvo de ${c.alvo} s`)),
    c.avisos.length ? h('details', {}, h('summary', {}, plural(c.avisos.length, 'ponto para olhar na escrita', 'pontos para olhar na escrita')),
      h('ul', {}, c.avisos.map(a => h('li', {}, h('strong', {}, `“${a.trecho}”`), ` ${a.tipo}: ${a.dica}.`)))) : null);
}

function blocoCopy(v) {
  const c = v.copy; let gancho = v.escolhas.gancho || (c.ganchos.find(g => g.recomendado) || c.ganchos[0] || {}).n, versao = c.versao, editou = false;
  const motivo = h('textarea', {id: 'mot', rows: 3, placeholder: 'Ex.: o gancho está fraco, começa pela cena do cliente esperando resposta', oninput: () => motivo.value.trim() ? pend.set('motivo', 'o pedido de mudança') : pend.delete('motivo')});
  const pedir = h('div', {hidden: true}, h('div.campo', {}, h('label', {htmlFor: 'mot'}, 'O que precisa mudar'), motivo), botao('Enviar pedido', 'forte', async () => {
    barrar(['motivo']); await api(`videos/${v.id}/reprovar`, {motivo: motivo.value}); await salvou('motivo', 'Pedido anotado.'); }));
  const abrePedir = botao('Pedir mudança', '', async () => { pedir.hidden = !pedir.hidden; if (!pedir.hidden) motivo.focus(); });
  if (!c.texto) return h('section.agora', {}, h('h2', {}, 'A copy veio num formato que não reconheço'), h('p', {}, `Leia abaixo o arquivo como está. Para aprovar por aqui, peça para o ${ia()} reescrever no formato certo.`), md(c.bruto), h('div.acoes', {}, abrePedir), pedir);

  const mudou = h('div.aviso.grave', {hidden: true, role: 'alert'}, h('p', {}, `O ${ia()} reescreveu a copy enquanto esta página estava aberta.`), h('div.acoes.folga', {}, botao('Ver a versão nova', '', async () => { if (editou) guardado = ta.value; pend.delete('copy'); await redesenhar(); })));
  const mexeu = () => { editou = true; pend.set('copy', 'o texto da copy'); salvar.hidden = false; aprovar.textContent = 'Salvar e aprovar'; };
  const ta = h('textarea.fala', {id: 'cp', value: c.texto, oninput: mexeu}), ch = h('textarea', {id: 'ch', value: c.chamada, rows: 2, oninput: mexeu});
  const ganchos = c.ganchos.map(g => ({n: g.n, campo: h('textarea', {value: g.texto, rows: 1, 'aria-label': `Texto do começo ${g.n}`, oninput: mexeu}), g}));
  const tentar = async f => { try { return await f(); } catch (e) { if (e.codigo === 409) { mudou.hidden = false; mudou.scrollIntoView({block: 'center'}); } throw e; } };
  const gravar = () => tentar(async () => { const r = await api(`videos/${v.id}/copy`, {texto: ta.value, chamada: ch.value, versao, gancho, ganchos: ganchos.map(x => ({n: x.n, texto: x.campo.value}))}); versao = r.copy.versao; editou = false; });
  const salvar = botao('Salvar texto', '', async () => { await gravar(); salvar.hidden = true; aprovar.textContent = 'Aprovar copy'; await salvou('copy', 'Texto salvo.'); }); salvar.hidden = true;
  const aprovar = botao('Aprovar copy', 'forte', async () => {
    barrar(['copy']); if (editou) await gravar();
    await tentar(() => api(`videos/${v.id}/aprovar`, {versao, gancho})); await salvou('copy', 'Copy aprovada.');
  });
  const meu = guardado; guardado = '';
  return h('section.agora', {}, h('h2', {}, 'Leia a copy e aprove'), h('p.sub', {}, `Depois do seu ok, o ${ia()} escreve o roteiro, gera o avatar no HeyGen (aí gasta crédito) e edita, sem parar de novo.`), mudou,
    meu && h('details', {open: true}, h('summary', {}, 'O que você tinha escrito na versão anterior'), h('textarea', {value: meu, rows: 8, readOnly: true, 'aria-label': 'Seu texto anterior'})),
    c.abertos.length ? h('div.aviso.grave', {}, 'Falta um dado seu para aprovar. Troque o [CONFIRMAR] no começo escolhido ou no texto:', h('ul', {}, c.abertos.map(a => h('li', {}, a || 'dado sem descrição')))) : null,
    ganchos.length ? h('div', {}, h('h3', {}, 'Como o vídeo começa'), h('div.ganchos', {role: 'radiogroup', 'aria-label': 'Gancho'}, ganchos.map(({n, campo, g}) => h('div.gancho', {}, h('input', {type: 'radio', name: 'gancho', id: 'g' + n, 'aria-label': g.texto, checked: n === gancho, onchange: () => { gancho = n; pend.set('copy', 'o começo do vídeo'); }}), campo, g.recomendado && h('small', {}, 'Recomendado' + (g.motivo ? ': ' + g.motivo : '')))))) : null,
    h('div.campo', {}, h('label', {htmlFor: 'cp'}, 'Texto do vídeo'), h('p.dica', {}, 'Pode mexer direto. Se escolher outro começo, o roteirista troca a abertura.'), ta, avisosCopy(c.conferencia)),
    h('div.campo', {}, h('label', {htmlFor: 'ch'}, 'Chamada para ação'), ch),
    c.decidir && !/^-?\s*nada\.?$/i.test(c.decidir) ? h('details', {open: true}, h('summary', {}, 'Para você decidir'), md(c.decidir)) : null,
    c.sobrou ? h('details', {}, h('summary', {}, 'Ideias que sobraram para outros vídeos'), md(c.sobrou)) : null,
    h('div.acoes', {}, aprovar, salvar, abrePedir), pedir);
}

function blocoAgora(v) {
  if (v.situacao === 'cancelada') return h('section.agora', {}, h('h2', {}, 'Vídeo cancelado'), h('p', {}, 'Os textos continuam guardados abaixo.'));
  if (v.tem_final) {
    return h('section.agora', {}, h('div.saida' + (v.formato === 'longo' ? '.deitado' : ''), {}, h('video', {controls: true, playsInline: true, preload: 'metadata', src: `/midia/video/${v.id}/final.mp4`}),
      h('div', {}, h('h2', {}, v.situacao === 'concluida' ? 'Vídeo pronto' : 'Editado, falta a revisão'), h('p.sub', {}, `O arquivo está em ${v.pasta}/final.mp4. Nada foi publicado.`),
        h('div.acoes', {}, h('a.botao.forte', {href: `/midia/video/${v.id}/final.mp4`, download: v.id + '.mp4'}, 'Baixar vídeo'), v.situacao !== 'concluida' && botoesClaude(`Revisar no ${ia()}`, 'video', v.id)), caixaComando(), v.textos.revisao && md(v.textos.revisao))));
  }
  if (v.situacao === 'concluida') return h('section.agora', {}, h('h2', {}, 'Vídeo pronto em outro computador'), h('p', {}, 'O arquivo do vídeo não vai para o Git. Ele está na máquina em que foi editado.'));
  if (pedeCopy(v) && v.copy) return blocoCopy(v);
  const e = v.etapa, comecou = v.historico.length > 2 || e !== 'briefing';
  const diz = {briefing: `O ${ia()} lê o seu pedido, escreve o briefing e a copy, e devolve a copy para você aprovar aqui.`, copy: v.correcoes.length ? `O ${ia()} vai reescrever a copy com o seu pedido e devolver para você aprovar.` : `O ${ia()} vai escrever a copy e devolver para você aprovar aqui.`,
    roteiro: `O ${ia()} escreve o roteiro, gera o avatar no HeyGen, edita e revisa, sem parar de novo.`, avatar: v.dados.heygen_video_id ? `O HeyGen já recebeu o pedido. O ${ia()} acompanha e baixa quando ficar pronto.` : `O ${ia()} gera o avatar no HeyGen. É aqui que gasta crédito.`,
    edicao: `O ${ia()} monta o vídeo no estilo ${estilo(v.escolhas.estilo).nome}.`, revisao: `O ${ia()} confere o vídeo pronto.`}[e];
  return h('section.agora', {}, h('h2', {}, comecou ? `Agora: ${NOMES[e].toLowerCase()}` : 'Pronto para começar'), h('p', {}, diz),
    e === 'copy' && v.correcoes.length ? h('div.aviso', {}, 'Você pediu: ', v.correcoes[v.correcoes.length - 1]) : null,
    (v.proxima.avisos || []).length ? h('div.aviso', {}, v.proxima.avisos.join(' ')) : null,
    h('div.acoes', {}, botoesClaude(comecou ? `Continuar no ${ia()}` : `Começar no ${ia()}`, 'video', v.id, true)), caixaComando(),
    comecou && h('p.dica', {}, `Se a conversa do ${ia()} deste vídeo ainda está aberta, basta escrever “continua” nela.`));
}

function blocoEscolhas(v) {
  const e = Object.assign({}, v.escolhas), trava = {avatar: !!v.dados.heygen_video_id, edicao: v.etapas.edicao === 'feito'};
  const a = D.heygen.avatares.find(x => x.id === e.avatar_id), voz = D.heygen.vozes.find(x => x.id === e.voice_id);
  const resumo = [e.avatar_nome || (a && a.nome) || 'avatar da marca', estilo(e.estilo).nome, e.legenda ? 'com legenda' : 'sem legenda'].join(', ');
  if (v.situacao !== 'em_andamento' || (trava.avatar && trava.edicao)) return h('details', {}, h('summary', {}, 'Avatar e edição: ' + resumo), h('p.sub', {}, 'Este vídeo já foi feito com essas escolhas.', voz ? ` Voz: ${voz.nome}.` : ''));
  const corpo = h('div'), det = h('details', {ontoggle: () => {
    if (!det.open || corpo.firstChild) return;
    const salvar = botao('Salvar escolhas', 'forte', async () => {
      const d = {}; if (!trava.avatar) { if (e.avatar_id) d.avatar_id = e.avatar_id; d.voice_id = e.voice_id || ''; } if (!trava.edicao) { d.estilo = e.estilo; d.legenda = e.legenda; }
      await api(`videos/${v.id}/escolher`, d); await salvou('escolhas', 'Escolhas salvas.'); });
    corpo.append(...[h('br'), trava.avatar && h('div.aviso', {}, 'O avatar já foi gerado no HeyGen. Para trocar quem fala, crie outro vídeo.'), ...escolhasForm(e, v.formato, () => pend.set('escolhas', 'o avatar e a edição'), trava), salvar].filter(Boolean));
  }}, h('summary', {}, 'Avatar e edição: ' + resumo), corpo);
  return det;
}

async function telaVideo(id) {
  const v = await api('videos/' + id), t = v.textos;
  const doc = (nome, txt, extra) => txt && txt.trim() ? h('details', {}, h('summary', {}, nome), extra, md(txt)) : null;
  const cancela = h('div.acoes', {hidden: true}, h('span', {}, 'Cancelar para a produção. Os arquivos ficam.'), botao('Sim, cancelar', '', async () => { await api(`videos/${id}/cancelar`, {}); pend.clear(); recado('Vídeo cancelado.'); await redesenhar(); }));
  return {dado: [v, D.ia], nos: [h('div.cabeca.com-mini', {}, mini(v), h('div', {}, h('p', {}, h('a', {href: '#/'}, 'Vídeos')), h('h1', {}, v.titulo), h('p.sub', {}, `${ficha(v)}, ${estilo(v.escolhas.estilo).nome}`))), faixa(v, true), blocoAgora(v), blocoEscolhas(v),
    doc('O seu pedido', v.pedido), doc('Briefing', t.briefing),
    v.copy && !pedeCopy(v) ? h('details', {}, h('summary', {}, 'Copy' + (v.etapas.copy === 'feito' ? ' aprovada' : ', versão anterior')), md(v.copy.texto), v.copy.chamada && md('**Chamada:** ' + v.copy.chamada)) : null,
    doc('Roteiro', t.roteiro), t.fala.trim() ? h('details', {}, h('summary', {}, 'O que o avatar fala'), v.conferencia_fala && v.conferencia_fala.erros.length ? h('div.aviso.grave', {}, v.conferencia_fala.erros.join('. ')) : null, md(t.fala)) : null,
    v.tem_avatar && !v.tem_final ? h('details', {}, h('summary', {}, 'Avatar gerado, sem edição'), h('div.saida' + (v.formato === 'longo' ? '.deitado' : ''), {}, h('video', {controls: true, playsInline: true, preload: 'none', src: `/midia/video/${id}/avatar.mp4`}))) : null,
    h('details', {}, h('summary', {}, 'Histórico'), h('ul', {}, v.historico.slice().reverse().map(x => h('li', {}, `${x.evento} (${quando(x.quando)})`)))),
    v.situacao === 'em_andamento' && h('div', {}, h('br'), botao('Cancelar este vídeo', 'leve', async () => { cancela.hidden = !cancela.hidden; }), cancela)]};
}

const SIT = {em_andamento: 'em andamento', esperando_dono: 'esperando você', concluido: 'concluído', cancelado: 'cancelado'};
function telaEquipe() {
  const ta = h('textarea', {id: 'ped', rows: 3, placeholder: 'Ex.: preparar a campanha de lançamento da mentoria, do posicionamento aos anúncios', oninput: () => { ta.value.trim() ? pend.set('tela', 'o pedido') : pend.delete('tela'); }});
  const areas = [...new Set(D.equipe.map(a => a.area))];
  const vivos = D.trabalhos.filter(t => ['em_andamento', 'esperando_dono'].includes(t.situacao)), fim = D.trabalhos.filter(t => !vivos.includes(t));
  const item = t => h('li', {}, h('div.linha', {}, h('h3', {}, h('a', {href: '#/equipe/' + t.id}, t.titulo)), h('span.sub', {}, `${SIT[t.situacao]}, mexido ${quando(t.atualizado)}`)), t.espera && h('p', {}, t.espera), t.perguntas.length ? h('p', {}, plural(t.perguntas.length, 'pergunta para você', 'perguntas para você')) : null);
  return [h('div.cabeca', {}, h('h1', {}, 'Equipe')),
    h('div.estreita.bloco', {}, h('label', {htmlFor: 'ped'}, h('h2', {}, 'Pedir um trabalho')), h('p.dica', {}, 'Peça o resultado. O Operador decide quem da equipe faz cada parte.'), ta, h('div.acoes.folga', {}, botao('Abrir trabalho', 'forte', async () => { const r = await api('trabalhos', {pedido: ta.value}); pend.clear(); location.hash = '#/equipe/' + r.id; }))),
    h('section.bloco', {}, h('h2', {}, 'Trabalhos abertos'), vivos.length ? h('ul.lista', {}, vivos.map(item)) : h('p.vazio', {}, 'Nenhum trabalho aberto.')),
    fim.length ? h('details.bloco', {}, h('summary', {}, `Encerrados (${fim.length})`), h('ul.lista', {}, fim.map(item))) : null,
    h('section', {}, h('h2', {}, 'Quem faz o quê'), h('p.dica', {}, 'Você fala com o Operador. Ele distribui para estes 14.'), h('div.areas', {}, areas.map(ar => h('div', {}, h('h3', {}, ar), h('dl', {}, D.equipe.filter(a => a.area === ar).map(a => [h('dt', {}, a.nome), h('dd', {}, resumoAgente(a.quando))]))))))];
}
const resumoAgente = q => { const t = q.replace(/^quando\s+(for preciso|houver|o assunto for)?\s*/i, '').split(/[:.]/)[0].trim(); return t[0].toUpperCase() + t.slice(1) + '.'; };

async function telaTrabalho(id) {
  const t = await api('trabalhos/' + id), vivo = ['em_andamento', 'esperando_dono'].includes(t.situacao);
  const marcar = (s, txt) => botao(txt, 'leve', async () => { await api(`trabalhos/${id}/marcar`, {situacao: s}); recado('Trabalho ' + SIT[s] + '.'); await redesenhar(); });
  return {dado: t, nos: [h('div.cabeca', {}, h('div', {}, h('p', {}, h('a', {href: '#/equipe'}, 'Equipe')), h('h1', {}, t.titulo), h('p.sub', {}, SIT[t.situacao]))),
    t.espera && h('div.aviso', {}, t.espera),
    t.perguntas.length ? h('section.agora', {}, h('h2', {}, 'A equipe precisa saber'), t.perguntas.map((p, i) => { const ta = h('textarea', {id: 'r' + i, rows: 2, oninput: () => { pend.set('tela', 'o que você escreveu'); }});
      return h('div.campo', {}, h('label', {htmlFor: 'r' + i}, p), ta, h('div.acoes.folga', {}, botao('Responder', '', async () => { if ([...document.querySelectorAll('.agora textarea')].some(x => x !== ta && x.value.trim())) { await api(`trabalhos/${id}/responder`, {pergunta: p, resposta: ta.value}); recado('Resposta anotada. As outras continuam na tela.'); ta.closest('.campo').remove(); return; } await api(`trabalhos/${id}/responder`, {pergunta: p, resposta: ta.value}); pend.clear(); recado('Resposta anotada.'); await redesenhar(); }))); })) : null,
    vivo && h('div.acoes', {}, botoesClaude(`Continuar no ${ia()}`, 'trabalho', id, true), marcar('concluido', 'Marcar como concluído'), marcar('cancelado', 'Cancelar trabalho')), !vivo && h('div.acoes', {}, marcar('em_andamento', 'Reabrir trabalho')), caixaComando(), h('br'),
    t.arquivos.map(a => h('details', {}, h('summary', {}, a.nome), a.texto != null ? md(a.texto) : /\.(png|jpe?g|webp)$/.test(a.nome) ? h('img.arte', {src: `/midia/trabalho/${id}/${encodeURIComponent(a.nome)}`, alt: a.nome, loading: 'lazy'}) : /\.(html|pdf|mp4)$/.test(a.nome) ? h('p', {}, h('a', {href: `/midia/trabalho/${id}/${encodeURIComponent(a.nome)}`, target: '_blank', rel: 'noopener'}, 'Abrir em outra aba')) : h('p.sub', {}, `Está em trabalhos/${id}/${a.nome}`))), h('details', {open: !t.arquivos.length}, h('summary', {}, 'Pedido, plano e andamento'), md(t.corpo))]};
}

async function telaEmpresa() {
  const p = await api('empresa'), campos = [];
  const cont = h('span.sub'), salvar = botao('Salvar perfil', 'forte', async () => {
    const m = campos.filter(c => c.ta.value.trim() !== c.valor).map(c => ({secao: c.secao, nome: c.nome, dica: c.dica, valor: c.ta.value}));
    if (!m.length) return recado('Nada mudou.');
    await api('empresa', {versao: p.versao, campos: m}); pend.clear(); recado('Perfil salvo.'); await redesenhar(); });
  const nos = p.secoes.map((s, i) => h('section.perfil', {}, h('h2', {}, s.titulo), h('div', {}, s.campos.map((c, j) => {
    const id = `f${i}-${j}`, ta = h('textarea', {id, value: c.valor, placeholder: c.dica, rows: c.nome ? 1 : 4, 'aria-label': c.nome ? null : s.titulo, oninput: () => { pend.set('tela', 'o que você escreveu'); }});
    campos.push({secao: s.titulo, nome: c.nome, dica: c.dica, valor: c.valor, pendente: c.pendente, ta});
    return h('div.campo', {}, c.nome && h('label', {htmlFor: id}, c.nome), ta, c.valor && c.pendente && h('p.dica', {}, 'Falta completar o que está entre < >.')); }))));
  const faltam = campos.filter(c => c.pendente).length; cont.textContent = faltam ? plural(faltam, 'campo para completar', 'campos para completar') : 'Tudo respondido';
  return {dado: p, nos: [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Empresa'), h('p.sub', {}, 'Todo agente lê isto antes de trabalhar. Deixe em branco o que não souber: a equipe pergunta em vez de inventar.'))),
    faltam > 8 && h('div.bloco', {}, h('p', {}, `Prefere responder conversando? O ${ia()} faz a entrevista e preenche para você.`), h('div.acoes.folga', {}, botoesClaude(`Fazer a entrevista no ${ia()}`, 'instalar')), caixaComando()),
    ...nos, h('div.barra', {}, salvar, cont)]};
}

function telaAjustes() {
  const c = D.config, m = {};
  const sel = (id, rot, val, ops, chave, num) => { const s = h('select', {id, onchange: () => { m[chave] = s.value; pend.set('tela', 'o que você escreveu'); }}, ops.map(([v, t]) => h('option', {value: v}, t))); s.value = val || ''; return h('div.campo', {}, h('label', {htmlFor: id}, rot), s); };
  return [h('div.cabeca', {}, h('div', {}, h('h1', {}, 'Ajustes'), h('p.sub', {}, 'Quem trabalha, o que este computador tem e o que já vem marcado num vídeo novo.'))),
    blocoMaquina(), h('div.estreita', {}, h('h2', {}, 'Vídeo novo'), h('br'), sel('a1', 'Edição do vídeo vertical', c.estilo_reel, D.estilos.filter(e => e.formatos.includes('reel')).map(e => [e.id, e.nome]), 'estilo_reel'),
      sel('a2', 'Formato', c.formato_padrao, [['reel', 'Vertical 9:16'], ['longo', 'Horizontal 16:9']], 'formato_padrao'),
      h('div.campo', {}, h('label', {htmlFor: 'a3'}, 'Duração em segundos'), h('input', {id: 'a3', type: 'number', min: 5, max: 3600, value: c.duracao_padrao_s, oninput: e => { m.duracao_padrao_s = e.target.value; pend.set('tela', 'o que você escreveu'); }})),
      sel('a4', 'Marca', c.marca_padrao, [['', 'Decidir em cada vídeo'], ...D.marcas.map(x => [x, x])], 'marca_padrao'),
      botao('Salvar ajustes', 'forte', async () => { await api('config', m); if (novo && !novo.pedido.trim()) novo = null; pend.clear(); recado('Ajustes salvos.'); await redesenhar(); }),
      h('br'), h('br'), h('h2', {}, 'Aparência'), h('br'), h('div.pares', {role: 'radiogroup', 'aria-label': 'Aparência'}, [['sistema', 'Igual ao Mac'], ['claro', 'Clara'], ['escuro', 'Escura']].map(([v, t]) => h('label', {}, h('input', {type: 'radio', name: 'tema', checked: document.documentElement.dataset.tema === v, onchange: () => vestir(v)}), h('span', {}, t)))),
      h('br'), h('br'), h('h2', {}, 'Avatares do HeyGen'), h('p.dica', {}, D.heygen.atualizado ? `${plural(D.heygen.avatares.length, 'avatar', 'avatares')} e ${plural(D.heygen.vozes.length, 'voz', 'vozes')}, buscados ${quando(D.heygen.atualizado)}. Criou um avatar novo no HeyGen? Atualize a lista.` : 'A lista ainda não foi buscada.'),
      h('div.acoes', {}, botoesClaude(`Atualizar lista no ${ia()}`, 'avatares')), caixaComando())];
}

// ---------- navegação
const buscar = async () => { D = await api('tudo'); };
const rota = () => { const p = location.hash.replace(/^#\/?/, '').split('/'); return {nome: p[0] || 'videos', id: p[1]}; };
async function montar() {
  const {nome, id} = rota(), ok = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$/.test(id || '');
  if (nome === 'novo') return {dado: D.heygen.atualizado || '', nos: telaNovo(), secao: 'videos', titulo: 'Novo vídeo'};
  if (nome === 'video' && ok) { const r = await telaVideo(id); return {...r, secao: 'videos', titulo: r.dado[0].titulo}; }
  if (nome === 'equipe') { if (ok) { const r = await telaTrabalho(id); return {...r, secao: 'equipe', titulo: r.dado.titulo}; } return {dado: [D.trabalhos, D.equipe], nos: telaEquipe(), secao: 'equipe', titulo: 'Equipe'}; }
  if (nome === 'empresa') return {...await telaEmpresa(), secao: 'empresa', titulo: 'Empresa'};
  if (nome === 'ajustes') return {dado: [D.config, D.heygen, M], nos: telaAjustes(), secao: 'ajustes', titulo: 'Ajustes'};
  return {dado: [D.videos, D.empresa_faltam, D.problemas, D.ia, M && falta()], nos: telaVideos(), secao: 'videos', titulo: 'Vídeos'};
}
async function desenhar(entrou) {
  const minha = ++vez;
  try {
    await buscar(); pintarIA();
    const r = await montar(); if (minha !== vez) return;
    if (caiu) { caiu = false; recado('O painel voltou.'); }
    const retrato = JSON.stringify(r.dado); if (!entrou && retrato === ultimo) return;
    if (!entrou && (pend.size || $('main').contains(document.activeElement) && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && $('#pedido'))) return;
    ultimo = retrato;
    const abertos = entrou ? [] : [...document.querySelectorAll('main details[open]>summary')].map(s => s.textContent);
    $('main').replaceChildren(...r.nos.flat(3).filter(Boolean));
    document.querySelectorAll('main details>summary').forEach(s => { if (abertos.includes(s.textContent)) s.parentNode.open = true; });
    document.title = r.titulo + ' | Agency Machine';
    document.querySelectorAll('.topo nav a').forEach(a => a.dataset.secao === r.secao ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
    if (entrou === 'navegou') { scrollTo(0, 0); $('main').focus({preventScroll: true}); }
  } catch (e) {
    if (minha !== vez) return;
    if (!entrou && !caiu) { caiu = true; recado('Parei de atualizar: ' + e.message, true); }
    if (entrou) $('main').replaceChildren(h('div.agora', {}, h('h2', {}, 'Não consegui abrir'), h('p', {}, e.message), h('div.acoes', {}, botao('Tentar de novo', '', () => desenhar('navegou')), h('a', {href: '#/'}, 'Voltar para os vídeos'))));
  }
}
function vestir(modo) { if (modo) localStorage.setItem('aparencia', modo); document.documentElement.dataset.tema = localStorage.getItem('aparencia') || 'sistema'; }
vestir();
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
setInterval(() => { if (!document.hidden && (falta().length || rota().nome === 'ajustes')) checar(); }, 8000);
$('#ia').addEventListener('change', e => trocarIA(e.target.value).catch(x => { recado(x.message, true); pintarIA(); }));
desenhar('primeira').then(checar);
