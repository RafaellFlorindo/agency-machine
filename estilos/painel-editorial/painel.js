// Painel Editorial: reel com apresentador + painéis, tudo dirigido pelo tempo (frame(t)), no formato das cenas do Motion Studio.
// Depende de comum.js (C, p, eo, eio, back, $, cena) e das variáveis do marca.css. Guia: REFERENCIA.md e modelo.html.
//
//   const E = PAINEL({ palavras: PE_PLANO.palavras, modos: PE_PLANO.modos });
//   E.titulo({ t: 0, ate: 5.6, sobre: 'Se você paga', linhas: ['Agência', 'de marketing'], risco: 3.4 });
//   cena(PE_PLANO.dur, t => E.quadro(t));
//
// modos: [[segundo, 'cheio' | 'painel'], ...]. No 'cheio' a camada fica transparente (o apresentador ocupa a tela);
// no 'painel' ela desenha o fundo e o compor.py encolhe o apresentador para o cartão do canto.
// Cada peça recebe t (entra) e ate (sai). Posição: x, y, w em pixels de 1080×1920 (cada peça tem um padrão).
function PAINEL(o = {}) {
  const st = $('st'); st.classList.add('v', 'pe'); if (o.estilo) st.classList.add(o.estilo);   // estilo: 'limpo' usa as letras maiores
  const Y0 = o.estilo === 'limpo' ? 222 : null;
  const TRANS = o.trans ?? .42;                     // duração da troca cheio <-> painel (igual no compor.py)
  const modos = o.modos || [[0, 'cheio']];
  const pecas = [];
  const novo = (cls, html, css = {}) => { const e = document.createElement('div'); e.className = 'pe-c ' + cls; e.innerHTML = html; Object.assign(e.style, css); st.appendChild(e); return e; };
  const px = v => v == null ? '' : v + 'px';
  const vis = (e, v, dy = 0, s = 1) => { e.style.opacity = C(v).toFixed(3); e.style.visibility = v <= .002 ? 'hidden' : 'visible'; e.style.transform = `translateY(${dy.toFixed(1)}px) scale(${s.toFixed(4)})`; };
  // presença 0..1 de uma peça: entra em .32 s, sai em .2 s
  const pres = (t, a, b = 1e9, din = .32, dout = .2) => Math.min(eo(p(t, a, a + din)), 1 - p(t, b - dout, b));
  const entra = (e, t, a, b, o2 = {}) => { const k = pres(t, a, b, o2.d || .32); vis(e, k, (1 - eo(p(t, a, a + (o2.d || .32)))) * (o2.y ?? 22)); return k; };
  const conta = (t, a, b, de, ate) => de + (ate - de) * eio(p(t, a, b));
  const num = v => Math.round(v).toLocaleString('pt-BR');
  const reg = (e, fn) => { pecas.push(fn); return e; };

  // fundo do painel e sombras de leitura do modo cheio
  const fundo = novo('pe-fundo', ''), topo = novo('pe-topo', ''), sombra = novo('pe-sombra', '');
  const kPainel = t => { let k = 0; for (let i = 0; i < modos.length; i++) { const [a, m] = modos[i]; if (t < a) break; const alvo = m === 'painel' ? 1 : 0, ant = i ? (modos[i - 1][1] === 'painel' ? 1 : 0) : alvo; k = ant + (alvo - ant) * eio(p(t, a, a + TRANS)); } return k; };

  const E = { kPainel };

  // ---- legenda: trechos de 2 a 4 palavras, a palavra falada na cor de destaque -------------------------------
  // palavras: [[texto, inicio, fim], ...]
  const W = (o.palavras || []).map(([w, a, b]) => ({ w, a, b }));
  const trechos = []; { let cur = [];
    // a quebra não separa a palavrinha do que ela puxa ("e eu | vejo", nunca "dói e | eu vejo")
    const LIGA = new Set('e o a os as um uma de do da dos das no na nos nas em com sem por para pra que se eu você seu sua meu minha ao à às ou mas não'.split(' '));
    const fecha = corte => { let resto = []; if (corte) while (cur.length > 1 && LIGA.has(cur[cur.length - 1].w.toLowerCase())) resto.unshift(cur.pop()); if (cur.length) trechos.push(cur); cur = resto; };
    W.forEach((x, i) => { const ant = W[i - 1]; if (cur.length && x.a - ant.b > .45) fecha(); else if (cur.length >= (o.porTrecho || 3) || (cur.length && cur.map(c => c.w).join(' ').length + x.w.length > 22)) fecha(true);
      cur.push(x); if (/[.!?…:,;]$/.test(x.w)) fecha(); }); fecha();
    if (o.trechos) { let i = 0; trechos.length = 0; o.trechos.forEach(n => { trechos.push(W.slice(i, i + n)); i += n; }); if (i !== W.length) throw new Error('trechos somam ' + i + ', a fala tem ' + W.length); } }   // trechos: [3, 2, ...] fixa a quebra à mão
  // zona segura do Reels: até 1540. No painel a legenda fica embaixo do cartão do apresentador.
  const LEG = o.legendaY != null ? [o.legendaY, o.legendaY] : [1425, 1525];
  const leg = novo('pe-leg', '');
  let legAtual = -1;
  const legenda = t => { let i = trechos.findIndex((tr, k) => t >= tr[0].a - .04 && t < (trechos[k + 1] ? Math.min(trechos[k + 1][0].a - .04, tr[tr.length - 1].b + .9) : tr[tr.length - 1].b + .5));
    if (i < 0) { leg.style.visibility = 'hidden'; legAtual = -1; return; }
    const tr = trechos[i]; let at = 0; tr.forEach((x, k) => { if (t >= x.a - .04) at = k; });
    const chave = i * 100 + at; if (chave !== legAtual) { legAtual = chave; leg.innerHTML = tr.map((x, k) => k === at ? `<b>${x.w.replace(/[.,!?…:]+$/, '')}</b>` : x.w.replace(/[.,!?…:]+$/, '')).join(' '); }
    leg.style.top = px(Math.round(LEG[0] + (LEG[1] - LEG[0]) * kPainel(t))); leg.style.visibility = 'visible'; };

  // ---- modo cheio -----------------------------------------------------------------------------------------
  // título serifado no alto, linha por linha; risco: segundo em que um traço vermelho corta a 1ª linha
  E.titulo = c => reg(null, (() => { const e = novo('pe-tit', (c.sobre ? `<div class="s">${c.sobre}</div>` : '') + c.linhas.map((l, i) => `<span class="l${i ? ' m' : ''}">${l}</span>`).join(''), { top: px(c.y ?? Y0 ?? 190) });
    const ls = [...e.querySelectorAll('.l')]; let risco, cabe = false;
    const ajusta = () => { cabe = true; ls.forEach(l => { l.style.display = 'inline-block'; const w = l.offsetWidth; if (w > (c.larg ?? 960)) l.style.fontSize = (parseFloat(getComputedStyle(l).fontSize) * (c.larg ?? 960) / w).toFixed(1) + 'px'; l.style.display = 'block'; }); };
    if (c.risco != null) { risco = document.createElement('div'); risco.className = 'pe-risco'; e.appendChild(risco); }
    return t => { if (!cabe) ajusta(); const k = pres(t, c.t, c.ate, .5, .3); vis(e, k, 0, 1 + .02 * (1 - eo(p(t, c.t, c.t + .9))));
      ls.forEach((l, i) => { const a = c.t + i * .18; l.style.opacity = eo(p(t, a, a + .5)).toFixed(3); l.style.filter = `blur(${((1 - eo(p(t, a, a + .5))) * 10).toFixed(1)}px)`; });
      if (risco) { const l0 = ls[0], w = l0.offsetWidth * .86; Object.assign(risco.style, { left: px((1080 - w) / 2), top: px(l0.offsetTop + l0.offsetHeight * .52), width: px(w), transform: `scaleX(${eo(p(t, c.risco, c.risco + .28)).toFixed(3)})` }); } }; })());

  // pílulas empilhadas no alto: itens [{txt, t, ok}] (ok = bolinha com ✓)
  E.chips = c => reg(null, (() => { const e = novo('pe-pilha', c.itens.map(i => `<div class="pe-chip">${i.ok ? '<i>✓</i>' : (c.icone ? `<i>${c.icone}</i>` : '')}${i.txt}</div>`).join(''), { top: px(c.y ?? Y0 ?? 110) });
    const cs = [...e.children];
    return t => { vis(e, pres(t, c.t, c.ate)); cs.forEach((el, i) => { const a = c.itens[i].t ?? c.t; el.style.opacity = eo(p(t, a, a + .25)).toFixed(3); el.style.transform = `translateY(${((1 - eo(p(t, a, a + .25))) * -14).toFixed(1)}px)`; }); }; })());
  E.chip = c => E.chips({ ...c, itens: [{ txt: c.txt, t: c.t, ok: c.ok }] });

  // cartão com barra de progresso: rotulo enquanto enche (de..a), fim quando chega em 100%
  E.barra = c => reg(null, (() => { const e = novo('pe-card', `<div class="cab"><b>${c.titulo || ''}</b><span class="pe-sobre">${c.sobre || ''}</span></div><div class="pe-rot"><span></span><span></span></div><div class="pe-trilho"><u></u></div>`, { left: px(c.x ?? 110), top: px(c.y ?? 80), width: px(c.w ?? 860) });
    const [r, pc] = e.querySelectorAll('.pe-rot span'), u = e.querySelector('u');
    return t => { entra(e, t, c.t, c.ate, { y: -18 }); const v = conta(t, c.de, c.a, 0, 100); r.textContent = v >= 100 ? (c.fim || c.rotulo) : c.rotulo; pc.textContent = Math.round(v) + '%'; u.style.width = v.toFixed(1) + '%'; }; })());

  // lista em cartão no alto: itens [{txt, t, risco}] — ok:true põe ✓; risco = segundo em que a linha é cortada
  E.lista = c => reg(null, (() => { const e = novo('pe-card pe-lista', `<h4>${c.sobre || ''}</h4><ul>${c.itens.map(i => `<li>${c.ok ? '<i>✓</i>' : ''}<span>${i.txt}</span>${i.risco != null ? '<s></s>' : ''}</li>`).join('')}</ul>`, { left: px(c.x ?? 110), top: px(c.y ?? 80), width: px(c.w ?? 860) });
    const ls = [...e.querySelectorAll('li')];
    return t => { entra(e, t, c.t, c.ate, { y: -18 }); ls.forEach((l, i) => { const it = c.itens[i]; const k = eo(p(t, it.t, it.t + .22)); l.style.opacity = k.toFixed(3); l.style.transform = `translateX(${((1 - k) * -14).toFixed(1)}px)`;
      const s = l.querySelector('s'); if (s) { const r = eo(p(t, it.risco, it.risco + .2)); s.style.transform = `scaleX(${r.toFixed(3)})`; l.classList.toggle('x', r > .5); l.style.opacity = (k * (1 - .35 * r)).toFixed(3); } }); }; })());

  // número grande que conta: sobre, de -> a entre conta[0] e conta[1], depois vira o texto 'fim'; sub embaixo.
  // PREÇO não conta: use de = a, senão a tela mostra preços errados no caminho
  E.contador = c => reg(null, (() => { const e = novo('pe-cont', `<div class="s">${c.sobre || ''}</div><div class="n"></div><div class="b">${c.sub || ''}</div>`, { top: px(c.y ?? Y0 ?? 190) }); const n = e.querySelector('.n');
    return t => { vis(e, pres(t, c.t, c.ate, .4, .3)); n.textContent = t >= (c.conta || [c.t, c.t])[1] && c.fim ? c.fim : num(conta(t, (c.conta || [c.t, c.t])[0], (c.conta || [c.t, c.t])[1], c.de || 0, c.a)); }; })());

  // botão de chamada e campo de comentário sendo digitado
  E.botao = c => reg(null, (() => { const e = novo('pe-btn', `<span>${c.txt}</span>`, { top: px(c.y ?? 1240) }); return t => { const k = pres(t, c.t, c.ate); vis(e, k, 0, .86 + .14 * back(p(t, c.t, c.t + .4))); }; })());
  E.comentario = c => reg(null, (() => { const e = novo('pe-com', `<i></i><div><small>${c.sobre || 'COMENTÁRIO'}</small><b></b></div>`, { left: px(c.x ?? 160), top: px(c.y ?? 1225) }); const b = e.querySelector('b');
    return t => { entra(e, t, c.t, c.ate); b.textContent = c.txt.slice(0, Math.round(c.txt.length * p(t, c.digita[0], c.digita[1]))); }; })());

  // ---- modo painel ----------------------------------------------------------------------------------------
  // cabeça: rótulo pequeno + frase serifada. {n} na frase vira número contando (n:[de, ate], conta:[t0, t1])
  E.cabeca = c => reg(null, (() => { const e = novo('pe-cab', `<div class="pe-sobre">${c.sobre || ''}</div><div class="t"></div>`, { left: px(c.x ?? 56), top: px(c.y ?? 150), width: px(c.w ?? 968) }); const tt = e.querySelector('.t');
    return t => { entra(e, t, c.t, c.ate); const a = c.tTxt ?? c.t; tt.style.opacity = eo(p(t, a, a + .4)).toFixed(3);
      tt.innerHTML = c.n ? c.txt.replace('{n}', `<em>${num(conta(t, c.conta[0], c.conta[1], c.n[0], c.n[1]))}</em>`) : c.txt; }; })());

  // grade de cartões que entram em sequência: itens [{txt, sub, p}] (p = cartão principal, cheio da cor de destaque)
  E.grade = c => reg(null, (() => { const e = novo('pe-grade', c.itens.map(i => `<div class="${i.p ? 'p' : ''}">${i.txt}${i.sub ? `<small>${i.sub}</small>` : ''}</div>`).join(''), { left: px(c.x ?? 56), top: px(c.y ?? 400), width: px(c.w ?? 968), gridTemplateColumns: `repeat(${c.cols || 3},1fr)` });
    const ds = [...e.children], passo = c.passo ?? .16;
    return t => { vis(e, pres(t, c.t, c.ate)); ds.forEach((d, i) => { const a = c.t + i * passo, k = eo(p(t, a, a + .28)); d.style.opacity = k.toFixed(3); d.style.transform = `translateY(${((1 - k) * 14).toFixed(1)}px)`; }); }; })());

  // anel de porcentagem que enche + texto ao lado
  E.anel = c => reg(null, (() => { const R = 118, L = 2 * Math.PI * R;
    const e = novo('pe-anel', `<div class="a"><svg viewBox="0 0 270 270"><circle cx="135" cy="135" r="${R}" fill="none" stroke="var(--pe-linha)" stroke-width="7"/><circle class="v" cx="135" cy="135" r="${R}" fill="none" stroke="var(--pe-acento)" stroke-width="7" stroke-linecap="round" stroke-dasharray="${L}"/></svg><div class="n"></div></div><div class="x">${c.txt || ''}</div>`, { left: px(c.x ?? 70), top: px(c.y ?? 1090) });
    const v = e.querySelector('.v'), n = e.querySelector('.n'), x = e.querySelector('.x');
    return t => { entra(e, t, c.t, c.ate); const val = conta(t, c.conta[0], c.conta[1], c.de || 0, c.a); v.style.strokeDashoffset = (L * (1 - val / 100)).toFixed(1); n.textContent = Math.round(val) + '%'; x.style.opacity = eo(p(t, c.conta[0] + .2, c.conta[0] + .6)).toFixed(3); }; })());

  // árvore: nó raiz, ramos e folhas ligados por linhas que se desenham. topo: {txt, t} = nó acima da raiz (entra depois)
  E.arvore = c => reg(null, (() => { const x0 = c.x ?? 56, w = c.w ?? 968, y0 = c.y ?? 420, n = c.ramos.length, col = w / n, yR = c.topo ? 110 : 0, yG = yR + 200, yF = yG + 84;
    const cx = i => col * (i + .5); let h = `<svg width="${w}" height="700">`;
    c.ramos.forEach((_, i) => h += `<path class="ln" d="M${w / 2} ${yR + 86} C ${w / 2} ${yG - 50}, ${cx(i)} ${yR + 120}, ${cx(i)} ${yG}" fill="none" stroke="var(--pe-acento)" stroke-opacity=".55" stroke-width="2" pathLength="1" stroke-dasharray="1"/>`);
    if (c.topo) h += `<path class="lt" d="M${w / 2} 46 L ${w / 2} ${yR}" stroke="var(--pe-acento)" stroke-opacity=".7" stroke-width="2" pathLength="1" stroke-dasharray="1"/>`;
    h += `</svg><div class="pe-no r" style="left:${w / 2}px;top:${yR}px">${c.raiz}</div>` + (c.topo ? `<div class="pe-no v" style="left:${w / 2}px;top:0">${c.topo.txt}</div>` : '');
    c.ramos.forEach((r, i) => { h += `<div class="pe-no g" style="left:${cx(i)}px;top:${yG}px">${r.txt}</div>`; (r.folhas || []).forEach((f, k) => h += `<div class="pe-no f" data-i="${i}" data-k="${k}" style="left:${cx(i)}px;top:${yF + k * 54}px">${f}</div>`); });
    const e = novo('pe-arv', h, { left: px(x0), top: px(y0), width: px(w), height: '700px' });
    const raiz = e.querySelector('.r'), lns = [...e.querySelectorAll('.ln')], gs = [...e.querySelectorAll('.g')], fs = [...e.querySelectorAll('.f')], tp = e.querySelector('.v'), lt = e.querySelector('.lt');
    return t => { vis(e, pres(t, c.t, c.ate)); const k0 = eo(p(t, c.t, c.t + .35)); raiz.style.opacity = k0.toFixed(3); raiz.style.transform = `translate(-50%,0) scale(${(.9 + .1 * k0).toFixed(3)})`;
      const brilho = c.brilho != null ? eo(p(t, c.brilho, c.brilho + .4)) : 0; raiz.style.boxShadow = `0 0 ${60 * brilho}px color-mix(in srgb,var(--pe-acento) ${Math.round(70 * brilho)}%,transparent)`;
      lns.forEach((l, i) => { const a = c.t + .3 + i * .1; l.style.strokeDashoffset = (1 - eio(p(t, a, a + .45))).toFixed(3); gs[i].style.opacity = eo(p(t, a + .3, a + .55)).toFixed(3); });
      fs.forEach(f => { const a = c.t + .9 + (+f.dataset.i) * .1 + (+f.dataset.k) * .08; f.style.opacity = eo(p(t, a, a + .3)).toFixed(3); });
      if (tp) { tp.style.opacity = eo(p(t, c.topo.t, c.topo.t + .3)).toFixed(3); lt.style.strokeDashoffset = (1 - eio(p(t, c.topo.t + .15, c.topo.t + .5))).toFixed(3); } }; })());

  // cartões de citação empilhados; risco = segundo em que todos são cortados e somem
  E.citacoes = c => reg(null, (() => { const e = novo('pe-cit', c.itens.map(i => `<div><small>${i.sobre || ''}</small>${i.txt}<s></s></div>`).join(''), { left: px(c.x ?? 56), top: px(c.y ?? 1010), width: px(c.w ?? 640) });
    const ds = [...e.children];
    return t => { vis(e, pres(t, c.t, c.ate)); const r = c.risco != null ? eo(p(t, c.risco, c.risco + .22)) : 0, fora = c.risco != null ? p(t, c.risco + .35, c.risco + .65) : 0;
      ds.forEach((d, i) => { const it = c.itens[i], k = eo(p(t, it.t, it.t + .25)); d.style.opacity = (k * (1 - fora)).toFixed(3); d.style.transform = `translateX(${((1 - k) * -16).toFixed(1)}px)`; d.querySelector('s').style.transform = `scaleX(${r.toFixed(3)})`; }); }; })());

  // frase serifada de 1 a 3 linhas, ao lado do cartão do apresentador
  E.frase = c => reg(null, (() => { const e = novo('pe-frase', c.linhas.map(l => `<div>${l}</div>`).join(''), { left: px(c.x ?? 56), top: px(c.y ?? 1150), width: px(c.w ?? 650) }); const ls = [...e.children];
    return t => { vis(e, pres(t, c.t, c.ate)); ls.forEach((l, i) => { const a = c.t + i * .22, k = eo(p(t, a, a + .4)); l.style.opacity = k.toFixed(3); l.style.transform = `translateY(${((1 - k) * 16).toFixed(1)}px)`; }); }; })());

  // tabela em cartão: linhas [{txt, selo, t}] (selo = etiqueta à direita que estala no segundo t)
  E.tabela = c => reg(null, (() => { const e = novo('pe-card pe-tab', `<h4>${c.sobre || ''}</h4>${c.linhas.map(l => `<div class="r"><span>${l.txt}</span>${l.selo ? `<b>${l.selo}</b>` : ''}</div>`).join('')}`, { left: px(c.x ?? 56), top: px(c.y ?? 430), width: px(c.w ?? 968) });
    const rs = [...e.querySelectorAll('.r')];
    return t => { entra(e, t, c.t, c.ate); const ap = c.apaga != null ? eo(p(t, c.apaga, c.apaga + .3)) : 0; e.style.filter = `saturate(${1 - .6 * ap}) brightness(${1 - .35 * ap})`;
      rs.forEach((r, i) => { const b = r.querySelector('b'); if (b) { const a = c.linhas[i].t ?? c.t, k = p(t, a, a + .25); b.style.opacity = C(k * 3).toFixed(3); b.style.transform = `scale(${(.6 + .4 * back(k)).toFixed(3)})`; } }); }; })());

  // gráfico de linha em cartão: pontos [0..1] de cima para baixo (1 = alto); a linha se desenha entre desenha[0] e desenha[1]
  E.grafico = c => reg(null, (() => { const W2 = 400, H2 = 220, pts = c.pontos.map((v, i) => `${(i / (c.pontos.length - 1) * W2).toFixed(1)},${((1 - v) * H2).toFixed(1)}`).join(' ');
    const e = novo('pe-card pe-graf', `<h4>${c.sobre || ''}</h4><svg viewBox="0 0 ${W2} ${H2}"><line x1="0" y1="${H2}" x2="${W2}" y2="${H2}" stroke="var(--pe-linha)"/><polyline points="${pts}" fill="none" stroke="${c.cor || 'var(--m-alerta)'}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1"/></svg>`, { left: px(c.x ?? 56), top: px(c.y ?? 430), width: px(c.w ?? 968) });
    const pl = e.querySelector('polyline'); return t => { entra(e, t, c.t, c.ate); pl.style.strokeDashoffset = (1 - eio(p(t, c.desenha[0], c.desenha[1]))).toFixed(3); }; })());

  // carimbo inclinado que estala (para "retrabalho", "só no fim das contas")
  E.carimbo = c => reg(null, (() => { const e = novo('pe-car', c.txt, { left: px(c.x ?? 240), top: px(c.y ?? 560) }); if (c.tam) e.style.fontSize = c.tam + 'px';
    return t => { const k = p(t, c.t, c.t + .22); vis(e, Math.min(C(k * 4), 1 - p(t, (c.ate ?? 1e9) - .2, c.ate ?? 1e9)), 0, 1.5 - .5 * eo(k)); e.style.transform += ` rotate(${c.giro ?? -7}deg)`; }; })());

  // fecho: logo da marca (MARCA.logo), nome grande e linha de chamada
  E.fecho = c => reg(null, (() => { const e = novo('pe-fecho', `<div class="lg">${typeof LOGO === 'function' ? LOGO(c.logoH ?? 190) : ''}</div><div class="n">${c.nome}</div><div class="s">${c.sub || ''}</div>`, { top: px(c.y ?? 330) });
    return t => { vis(e, pres(t, c.t, c.ate, .5), (1 - eo(p(t, c.t, c.t + .5))) * 24); }; })());

  E.quadro = t => { const k = kPainel(t); fundo.style.opacity = k.toFixed(3); sombra.style.opacity = (1 - k).toFixed(3); topo.style.opacity = ((1 - k) * (o.escureceTopo ?? 1)).toFixed(3); pecas.forEach(f => f(t)); legenda(t); };
  return E;
}
