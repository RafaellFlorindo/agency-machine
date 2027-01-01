// Percorre o painel no Chrome como o dono faria e fotografa cada tela, no computador e no celular.
// PARTE=fotos só fotografa e mede; PARTE=fluxo só usa o painel. As duas podem rodar ao mesmo tempo.
// uso: NODE_PATH=estudio/.ferramentas/node_modules node tests/painel_tela.mjs [pasta das fotos]
import {createRequire} from 'module'; import {spawn, execFileSync} from 'child_process'; import fs from 'fs'; import os from 'os'; import path from 'path';
const req = createRequire(path.resolve(process.env.NODE_PATH || 'estudio/.ferramentas/node_modules', 'x.js'));
const pp = req(fs.existsSync(path.join(process.env.NODE_PATH || 'estudio/.ferramentas/node_modules', 'puppeteer')) ? 'puppeteer' : 'puppeteer-core');
const REPO = path.resolve(import.meta.dirname, '..'), FOTOS = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), 'painel-fotos-'));
fs.mkdirSync(FOTOS, {recursive: true});
const RAIZ = fs.mkdtempSync(path.join(os.tmpdir(), 'painel-')), env = {...process.env, AGENCY_RAIZ: RAIZ, AGENCY_ABRIR: `python3 -c "import sys;open('${RAIZ}/abriu','w').write(sys.argv[1])"`};
fs.cpSync(REPO + '/empresa', RAIZ + '/empresa', {recursive: true}); fs.copyFileSync(REPO + '/equipe/modelo/perfil.md', RAIZ + '/empresa/perfil.md'); fs.copyFileSync(REPO + '/config.json', RAIZ + '/config.json');
const py = (...a) => execFileSync('python3', a, {env, cwd: REPO, encoding: 'utf8'}), M = REPO + '/maquina.py', Q = REPO + '/quadro.py';
const COPY = `# Copy: Demora

## Ganchos (escolha um)
1. Nove da manhã. O cliente chamou. — recomendo: abre numa cena que o dono reconhece
2. Quanto custa responder só amanhã?
3. Olha a hora desta mensagem.

## Copy
Nove da manhã. O cliente chamou.

Três da tarde e ninguém respondeu. Nesse meio tempo ele falou com outro, que custa [CONFIRMAR: preço do plano].

## Chamada para ação
Comente AGENDA e eu te mostro.

## Para o dono decidir
- [CONFIRMAR: preço do plano]

## Sobrou
- O que responder fora do horário
`;
const CONF = '\n## Conferência\n' + ['Promessa', 'Credibilidade', 'Caminho', 'Suspense', 'Enrolação'].map(x => `- ${x}: sim, "Três da tarde e ninguém respondeu"\n`).join('') + '- Fim: não, a chamada chega tarde\n';
const nova = (t, ...x) => py(M, 'nova', t, ...x).match(/producoes\/(\S+)/)[1];
const p1 = nova('Venda perdida na demora', '--marca', 'exemplo'), pasta = i => `${RAIZ}/producoes/${i}/`;
const andar = (i, ate) => { const f = {briefing: ['01-briefing.md'], copy: ['02-copy.md'], roteiro: ['03-roteiro.md', 'fala.txt'], revisao: ['06-revisao.md', '07-youtube.md', 'capa.jpg']};
  for (const e of ['briefing', 'copy', 'roteiro', 'avatar', 'edicao', 'revisao']) {
    for (const a of f[e] || []) fs.writeFileSync(pasta(i) + a, a === '02-copy.md' ? COPY + CONF : '# Texto\n\nNove da manhã. O cliente chamou.\n');
    if (e === 'avatar') { py(M, 'anotar', 'heygen_video_id=teste', '-p', i); fs.copyFileSync(REPO + '/estilos/previas/limpo.mp4', pasta(i) + 'avatar/avatar.mp4'); }
    if (e === 'edicao') { py(M, 'anotar', 'projeto_estudio=x', '-p', i); fs.copyFileSync(REPO + '/estilos/previas/painel-editorial.mp4', pasta(i) + 'final.mp4'); }
    py(M, 'concluir', e, '-p', i); if (e === ate) return; if (e === 'copy') { fs.writeFileSync(pasta(i) + '02-copy.md', COPY.replaceAll('[CONFIRMAR: preço do plano]', 'pouco') + CONF); py(M, 'aprovar', 'copy', '-p', i); } } };
andar(p1, 'copy'); const p2 = nova('Três perguntas antes de contratar'); andar(p2, 'roteiro'); const p3 = nova('Como funciona a visita'); andar(p3, 'revisao'); fs.rmSync(pasta(p3) + 'capa.jpg');
const p4 = nova('Por que a agenda esvazia em janeiro', '--formato', 'longo', '--duracao', '300'), p5 = nova('Agenda de janeiro, parte dois', '--formato', 'longo', '--duracao', '300'); andar(p5, 'copy'); andar(p4, 'revisao');
const tr = py(Q, 'novo', 'Lançamento da mentoria').match(/trabalhos\/(\S+)/)[1];
fs.writeFileSync(`${RAIZ}/trabalhos/${tr}/anuncios.md`, '# Anúncios\n\n| Título | Texto |\n|---|---|\n| <img src=x onerror=alert(1)> | **Oi** |\n'); py(Q, 'registrar', tr, 'copywriter-de-anuncios', '5 anúncios', '--arquivo', 'anuncios.md'); py(Q, 'perguntar', tr, 'copywriter-de-anuncios', 'Qual o preço da mentoria?');

// uma pesquisa pronta, com miniaturas, e um vídeo com duas capas (cores lisas: nada de terceiros no teste)
const PQ = '2026-12-31-clinicas-que-vendem', pp2 = `${RAIZ}/pesquisas/${PQ}/`; fs.mkdirSync(pp2 + 'capas', {recursive: true}); fs.mkdirSync(pp2 + 'falas');
const cor = (c, t, f) => execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', `color=c=${c}:s=${t}`, '-frames:v', '1', f]);
const vids = ['teal', 'maroon', 'navy', 'olive', 'purple', 'gray'].map((c, n) => { const id = `video00000${n}`; cor(c, '320x480', `${pp2}capas/${id}.jpg`); return {id, rede: 'youtube', conta: '@clinicas', titulo: ['Ele esperou três horas pela resposta', 'O erro que esvazia a agenda', 'Quanto custa um paciente perdido', 'A mensagem que traz o paciente de volta', 'Três frases para a recepção', 'Agenda cheia em janeiro'][n], views: 90000 - n * 9000, nota: n === 5 ? 140 : 9 - n, anuncio: n === 5, duracao: 40, url: 'https://www.youtube.com/shorts/' + id, fala: n !== 4, capa: true}; });
fs.writeFileSync(pp2 + 'analise.md', '## O que se repete\n- Abre com a cena do paciente esperando.\n'); fs.writeFileSync(pp2 + 'pesquisa.json', JSON.stringify({id: PQ, nome: '@clinicas', tema: '', perfis: [{rede: 'youtube', conta: '@clinicas', url: 'https://www.youtube.com/@clinicas', lidos: 48, mediana: 10000}], formato: 'reel', quantos: 10, situacao: 'pronta', passo: '', erro: '', avisos: [], videos: vids, criado: new Date().toISOString(), atualizado: new Date().toISOString(),
  ideias: [['Três horas sem resposta', 'O paciente chamou às nove. Você viu ao meio-dia.'], ['O paciente que voltou', 'Uma mensagem trouxe ela de volta.'], ['A recepção que vende', 'Troque uma frase na recepção.']].map(([titulo, gancho], i) => ({n: i + 1, titulo, gancho, porque: 'O original abre numa cena que o dono vive toda semana, e isso vale para qualquer clínica.', pedido: 'Mostrar que demora perde paciente e pedir para comentar AGENDA.', referencias: [vids[i].id], producao: null}))}));
const PA = '2026-12-31-atendimento-no-whatsapp', ppa = `${RAIZ}/pesquisas/${PA}/`; fs.cpSync(pp2, ppa, {recursive: true}); fs.rmSync(ppa + 'analise.md');
fs.writeFileSync(ppa + 'pesquisa.json', JSON.stringify({...JSON.parse(fs.readFileSync(pp2 + 'pesquisa.json')), id: PA, nome: 'atendimento no WhatsApp', tema: 'atendimento no WhatsApp', modo: 'assunto', periodo: 'ano', outras: false, perfis: [], situacao: 'lida', ideias: [], videos: vids.map((v, n) => ({...v, rede: ['youtube', 'instagram', 'tiktok'][n % 3], nota: n === 2 ? null : v.nota}))}));
// depois de pronto: cortes no vídeo longo, cinco vídeos postados há dias e um estilo copiado
cor('gray', '1280x720', pasta(p4) + 'capa.jpg'); fs.mkdirSync(pasta(p4) + 'cortes'); [1, 2].forEach(n => fs.copyFileSync(REPO + '/estilos/previas/limpo.mp4', `${pasta(p4)}cortes/corte-${n}.mp4`));
fs.writeFileSync(pasta(p4) + 'cortes/prontos.json', JSON.stringify([1, 2].map(n => ({n, titulo: ['Janeiro não esvazia sozinho', 'A frase que traz de volta'][n - 1], topo: 'x', motivo: 'Abre com a dor e fecha com a resposta.', post: 'Texto do post', duracao: 41, fala_confere: n === 1 ? .97 : .7, versao: 1}))));
const postar = (i, p) => { const f = pasta(i) + 'estado.json', e = JSON.parse(fs.readFileSync(f)); e.publicado = [p]; fs.writeFileSync(f, JSON.stringify(e)); }, antes = d => new Date(Date.now() - d * 864e5).toISOString().slice(0, 19);
const postados = ['Recepção de manhã', 'Espera no balcão', 'Retorno em sete dias', 'Agenda de sexta', 'Mensagem de retorno'].map((t, n) => { const i = nova(t); andar(i, 'revisao'); fs.rmSync(pasta(i) + 'capa.jpg'); postar(i, {rede: 'tiktok', url: 'https://www.tiktok.com/@x/video/' + (n + 1), em: antes(9 + n), views: [1000, 1200, 900, 1100, 5200][n], lido: antes(1)}); return i; });
fs.mkdirSync(RAIZ + '/entrada', {recursive: true}); fs.copyFileSync(REPO + '/estilos/previas/painel-editorial.mp4', RAIZ + '/entrada/referencia.mp4'); fs.mkdirSync(RAIZ + '/lixeira'); env.AGENCY_LIXEIRA = RAIZ + '/lixeira';
fs.writeFileSync(ppa + 'lidos.json', JSON.stringify(vids.map(v => ({...v, tema: 1, conta: '@c' + v.id}))));
fs.mkdirSync(pasta(p3) + 'capas'); ['teal', 'maroon'].forEach((c, n) => cor(c, '1080x1920', `${pasta(p3)}capas/capa-${n + 1}.jpg`)); fs.writeFileSync(pasta(p3) + 'capas/capas.json', JSON.stringify({opcoes: [1, 2].map(n => ({n, arquivo: `capa-${n}.jpg`, ia: n === 1 ? 'antigravity' : 'chatgpt', texto: 'VEJA ANTES'})), escolhida: 1, gerando: null, erro: ''}));
fs.writeFileSync(RAIZ + '/yt', '#!/bin/sh\nsleep 4\n'); fs.chmodSync(RAIZ + '/yt', 0o755); env.AGENCY_YTDLP = RAIZ + '/yt';

const srv = spawn('python3', [REPO + '/painel/servidor.py', '--porta', '0', '--sem-abrir'], {env});
const url = await new Promise(r => srv.stdout.on('data', d => { const m = String(d).match(/http:\S+/); if (m) r(m[0]); }));
const chrome = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/chromium', '/usr/bin/google-chrome'].find(fs.existsSync);
process.env.HOME = os.userInfo().homedir; // com HOME trocada o Mac abre "Chaves Não Encontradas"
const abrir = () => pp.launch({executablePath: chrome, headless: true, args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required']});
const nav = await abrir(); const erros = [], ruim = []; const ok = (c, t) => { console.log((c ? 'ok    ' : 'FALHA ') + t); if (!c) ruim.push(t); };
const pg = await nav.newPage(); await pg.setViewport({width: 1360, height: 900}); await pg.emulateMediaFeatures([{name: 'prefers-color-scheme', value: 'light'}]);
const ouvir = a => { a.on('console', m => m.type() === 'error' && erros.push(m.text())); a.on('pageerror', e => erros.push(e.message)); a.on('dialog', d => { erros.push('dialogo: ' + d.message()); d.accept(); }); }; ouvir(pg);
fs.writeFileSync(RAIZ + '/config.json', JSON.stringify({...JSON.parse(fs.readFileSync(RAIZ + '/config.json')), comecou: false}));
const espera = ms => new Promise(r => setTimeout(r, ms)), tem = t => pg.waitForFunction(x => document.querySelector('main').innerText.includes(x), {timeout: 6000}, t).then(() => true, () => false);
const ir = async (h, a = pg) => { await a.goto('about:blank'); await a.goto(url + '/' + h, {waitUntil: 'load'}); await a.waitForFunction(() => document.querySelector('main h1, main h2'), {timeout: 6000}); await espera(350); };
const midia = a => a.waitForFunction(() => [...document.querySelectorAll('main video')].every(v => v.readyState >= 2 && !v.error || !v.offsetParent), {timeout: 6000}).then(() => true, () => false);
const foto = async (n, a = pg) => { await a.screenshot({path: `${FOTOS}/${n}.png`, fullPage: true}); };
const clicar = async (t, denovo = true) => { const b = await pg.evaluateHandle(x => [...document.querySelectorAll('main button, main a, main summary')].find(e => e.textContent.trim().startsWith(x) && e.offsetParent), t); if (!b.asElement()) throw new Error('não achei: ' + t); try { await b.asElement().click(); } catch (e) { if (!denovo || !/detached/.test(e.message)) throw e; return clicar(t, false); } await espera(250); };  // a tela pode se redesenhar entre achar e clicar
const sobra = async (n, l, a = pg) => { const s = await a.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); ok(s <= 0, `${n} cabe em ${l}px${s > 0 ? ` (sobram ${s}px)` : ''}`); };
const TELAS = [['videos', '#/'], ['inicio', '#/inicio'], ['novo', '#/novo'], ['copy', '#/video/' + p1], ['roteiro', '#/video/' + p2], ['pronto', '#/video/' + p3], ['ideia', '#/video/' + p3 + '/ideia'], ['texto-feito', '#/video/' + p3 + '/texto'], ['quem', '#/video/' + p2], ['escolher', '#/video/' + p1 + '/quem'], ['capa', '#/video/' + p3 + '/capa'], ['longo', '#/video/' + p4], ['longo-postar', '#/video/' + p4 + '/postar'], ['resultado', '#/video/' + postados[4]], ['longo-copy', '#/video/' + p5], ['resultados', '#/resultados'], ['estilos', '#/estilos'], ['concorrentes', '#/concorrentes'], ['pesquisa', '#/concorrentes/' + PQ], ['assunto', '#/concorrentes/' + PA], ['equipe', '#/equipe'], ['trabalho', '#/equipe/' + tr], ['empresa', '#/empresa'], ['ajustes', '#/ajustes']];
try {
  // as três rodadas só leem o painel: um navegador para cada, ao mesmo tempo (em aba de fundo o Chrome não carrega vídeo)
  const rodada = async (pre, tema, vista) => {
    const n2 = pre ? await abrir() : null, ab = n2 ? await n2.newPage() : pg; if (n2) ouvir(ab);
    await ab.setViewport(vista); await ab.evaluateOnNewDocument(m => { try { localStorage.setItem('aparencia', m); } catch { /* about:blank */ } }, tema === 'dark' ? 'escuro' : 'claro'); await ab.emulateMediaFeatures([{name: 'prefers-color-scheme', value: tema}]);
    for (const [n, h] of TELAS) { await ir(h, ab); ok(await midia(ab), `${pre + n}: miniaturas e prévias carregam`); await foto(pre + n, ab); await sobra(pre + n, vista.width, ab); }
    if (n2) await n2.close();
  };
  if (process.env.PARTE !== 'fluxo') await Promise.all([rodada('', 'light', {width: 1360, height: 900}), rodada('esc-', 'dark', {width: 1360, height: 900}), rodada('cel-', 'light', {width: 390, height: 844, deviceScaleFactor: 1.5})]);

  if (process.env.PARTE === 'fluxo') await pg.evaluateOnNewDocument(() => { try { localStorage.setItem('aparencia', 'claro'); } catch { /* about:blank */ } });
  if (process.env.PARTE !== 'fotos') {
  // barra lateral, busca e tema
  await ir('#/'); ok(await pg.$$eval('.lateral nav a', l => l.every(a => a.scrollWidth <= a.clientWidth + 1 && a.getBoundingClientRect().right <= 232)), 'nada vaza da barra lateral');
  await pg.keyboard.down('Meta'); await pg.keyboard.press('k'); await pg.keyboard.up('Meta'); await pg.waitForSelector('dialog[open]'); await foto('busca'); await pg.keyboard.type('tres perg'); await pg.keyboard.press('Enter'); await espera(500);
  ok(pg.url().endsWith(p2) && !(await pg.$('dialog')), 'busca acha sem acento e abre com Enter'); ok(await pg.$eval('.trilho', e => e.innerText.includes('Três perguntas')), 'o topo mostra onde a pessoa está');
  await pg.click('.lateral-pe .tema'); ok(await pg.evaluate(() => document.documentElement.dataset.tema === 'escuro' && getComputedStyle(document.body).backgroundColor === 'rgb(11, 12, 16)'), 'botão da barra troca o tema');
  const cfg = () => JSON.parse(fs.readFileSync(RAIZ + '/config.json')), seguir = async () => { await (await pg.$('.pe .forte') ? pg.click('.pe .forte') : clicar('Fazer isso depois')); await espera(450); }, abriu = () => fs.readFileSync(RAIZ + '/abriu', 'utf8');
  // a hélice fica: a página se atualiza a cada 4 s e não pode levar a luz embora
  await ir('#/inicio'); await espera(9500); ok(await pg.evaluate(() => { const c = document.querySelector('.entrada-luz canvas'); return !!c && c.clientWidth > 100 && !c.getContext('webgl').isContextLost(); }), 'a hélice do começo continua na tela depois de duas atualizações'); await foto('inicio-parado');
  await pg.evaluate(() => document.querySelector('.entrada-luz canvas').getContext('webgl').getExtension('WEBGL_lose_context').loseContext()); await espera(1800); ok(await pg.evaluate(() => { const c = document.querySelectorAll('.entrada-luz canvas'); return c.length === 1 && !c[0].getContext('webgl').isContextLost(); }), 'a hélice volta se a placa de vídeo derrubar o desenho');
  // começo guiado
  await ir('#/inicio'); await pg.click('input[name=ia-copy][value=chatgpt]'); ok(!(await pg.$('input[name=ia-avatar],input[name=ia-edicao]')) && (await pg.$$('.parte.fixa')).length === 2, 'HeyGen e edição não trocam de IA');
  await seguir(); ok(cfg().ias.copy === 'chatgpt', 'começo: a IA da copy fica gravada'); if (!(await pg.$('#resp'))) { await foto('inicio-computador'); await seguir(); }
  await pg.type('#resp', 'Clínica Aurora'); await pg.keyboard.press('Enter'); await espera(500); ok(fs.readFileSync(RAIZ + '/empresa/perfil.md', 'utf8').includes('**Nome:** Clínica Aurora') && await tem('O que ela vende?'), 'começo: Enter grava a resposta e vai para a próxima'); await foto('inicio-empresa');
  await clicar('Voltar'); ok((await pg.$eval('#resp', e => e.value)) === 'Clínica Aurora', 'começo: voltar mostra o que já foi respondido'); for (let i = 0; i < 4; i++) await seguir();
  const temAvatar = await pg.$('.gente input'); if (temAvatar) await pg.click('.gente .opcao:nth-child(2)'); await foto('inicio-avatar'); await seguir(); ok(cfg().comecou && (!temAvatar || !!cfg().avatar_padrao) && await tem('Que vídeo você quer fazer?'), 'começo termina no primeiro vídeo, com o avatar marcado');
  // vídeo longo
  ok(await pg.$$eval('.tipos .quadro', l => l.length === 2 && l.every(q => !q.querySelector('img,video')) && l[0].clientHeight > l[0].clientWidth && l[1].clientWidth > l[1].clientHeight), 'formato: só a forma, em pé e deitada, sem foto');
  await pg.click('input[name=tipo][value=longo]'); await espera(300); ok(await tem('8 min') && !(await pg.$eval('.passos', e => e.innerText.includes('Edição'))), 'YouTube: minutos no lugar de segundos e um passo a menos'); await foto('novo-longo');
  await pg.$eval('#dur', e => { e.value = 45; e.dispatchEvent(new Event('input')); }); await seguir(); ok(await tem('de 2 a 30 minutos'), 'duração fora do limite avisa');
  await pg.click('.tempos label:nth-child(3)'); await seguir(); await pg.type('#pedido', 'Ensinar dono de clínica a responder em cinco minutos'); await seguir(); await foto('novo-longo-quem'); await seguir(); await foto('novo-longo-conferir');
  await clicar('Só criar'); await espera(700); const lg = (await pg.url()).split('/').pop(), le = JSON.parse(fs.readFileSync(pasta(lg) + 'estado.json')); ok(le.formato === 'longo' && le.duracao_alvo_s === 600 && le.ias.copy === 'chatgpt', 'vídeo longo criado com 10 min e a copy no ChatGPT');
  // vídeo curto
  await ir('#/novo'); await pg.click('input[name=tipo][value=reel]'); await espera(200); await seguir(); await seguir(); ok(await tem('Conte em uma frase'), 'sem assunto, avisa e não passa');
  await pg.type('#pedido', 'Vender a mentoria para dono de clínica. Pedir para comentar AGENDA.'); await seguir();
  if (temAvatar) { await pg.click('.gente .opcao:nth-child(3)'); ok(await pg.$('.tela img'), 'monitor mostra o avatar escolhido'); } await seguir();
  await pg.click('.estilos .opcao:nth-child(3)'); ok(await pg.$eval('main input[type=checkbox]', e => e.checked), 'estilo Limpo liga a legenda');
  ok(await pg.$$eval('.estilos video', v => v.every(x => x.readyState >= 2 && !x.error)), 'as três prévias tocam');
  await seguir(); await pg.$eval('.resposta details', e => { e.open = true; }); await pg.click('input[name=ia-copy][value=antigravity]'); ok(await pg.$eval('.resposta details', e => e.open) && await pg.$eval('.pe .forte', e => e.textContent.includes('no Antigravity')) && await pg.evaluate(() => document.activeElement.name === 'ia-copy'), 'conferir: trocar a IA muda o botão sem fechar as opções nem perder o foco');
  await pg.click('input[name=ia-copy][value=claude]'); await foto('novo-conferir'); await seguir(); ok(await tem('Pronto para começar'), 'cria e abre a página do vídeo');
  const id = (await pg.url()).split('/').pop(), est = () => JSON.parse(fs.readFileSync(pasta(id) + 'estado.json'));
  ok(est().escolhas.estilo === 'limpo' && (!temAvatar || !!est().escolhas.avatar_id), 'avatar e edição gravados no estado');
  await espera(500); ok(abriu().endsWith(`ia.sh abrir claude '/comecar ${id}'`), 'criar já abre a IA da copy na produção certa');
  await clicar('Edição'); await espera(400); await pg.click('.estilos .opcao:nth-child(2)'); await clicar('Salvar escolha'); await espera(500); ok(est().escolhas.estilo === 'painel-editorial' && pg.url().endsWith('/edicao'), 'troca a edição na parada dela, depois de criado'); await clicar('Texto'); await espera(400); ok(pg.url().endsWith(id), 'a parada de agora volta a seguir o vídeo');
  fs.writeFileSync(pasta(id) + '01-briefing.md', '# B\n\ntexto'); py(M, 'concluir', 'briefing', '-p', id); ok(await tem('Agora: copy'), 'a página acompanha sozinha quando o Claude avança');

  // só trocar o começo não pode prender ninguém: dá para voltar atrás e dá para pedir mudança
  const reserva = fs.mkdtempSync(path.join(os.tmpdir(), 'copia-')); fs.cpSync(pasta(p1), reserva, {recursive: true}); await ir('#/video/' + p1);
  await pg.click('#g2'); await clicar('Pedir mudança'); await pg.type('#mot', 'Mais curto'); await clicar('Enviar pedido'); await espera(600); ok(JSON.parse(fs.readFileSync(pasta(p1) + 'estado.json')).etapas.copy.status === 'pendente', 'trocar o começo não impede de pedir mudança');
  fs.cpSync(reserva, pasta(p1), {recursive: true}); fs.rmSync(reserva, {recursive: true}); await ir('#/inicio'); await ir('#/video/' + p1); await tem('Leia o texto e aprove');
  await ir('#/ajustes'); await pg.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('sem permissão')); }); await clicar('Copiar comando'); ok(await pg.waitForSelector('dialog[open] .comando', {timeout: 4000}).then(e => e.evaluate(x => x.textContent.includes('scripts/ia.sh')), () => false), 'sem área de transferência, o comando aparece para copiar'); await foto('comando'); await pg.keyboard.press('Escape');
  await ir('#/video/' + p1); await clicar('Aprovar e continuar'); await espera(400); ok(await pg.$eval('#recado', e => e.textContent.includes('preço do plano')), 'dado em aberto trava a aprovação e diz qual');
  ok(await tem('a edição sai em') || await tem('Falta escolher quem fala'), 'antes de aprovar, diz quem fala e como sai'); await pg.$eval('#cp', e => { e.value += ' MEU TEXTO'; e.dispatchEvent(new Event('input')); });
  await pg.click('#g3'); await clicar('Salvar texto'); await espera(600); ok(await pg.$eval('#g3', e => e.checked), 'o começo escolhido continua marcado depois de salvar');
  await pg.$eval('#cp', e => { e.value += ' DE NOVO'; e.dispatchEvent(new Event('input')); }); fs.appendFileSync(pasta(p1) + '02-copy.md', '\n- ideia nova\n'); await clicar('Salvar texto'); await clicar('Ver a versão nova'); ok(await tem('O que você tinha escrito'), 'copy trocada por baixo: mostra a nova e guarda o que foi escrito');
  await pg.$eval('#cp', e => { e.value = e.value.replace(/\[CONFIRMAR[^\]]*\]/, 'noventa reais'); e.dispatchEvent(new Event('input')); });
  await pg.click('#g2'); await espera(4500); ok((await pg.$eval('#cp', e => e.value)).includes('noventa'), 'o texto digitado não some com a atualização automática');
  await clicar('Salvar, aprovar'); ok(await tem('Agora: roteiro'), 'edita e aprova num clique'); ok(JSON.parse(fs.readFileSync(pasta(p1) + 'estado.json')).escolhas.gancho === 2, 'gancho escolhido foi gravado'); ok(abriu().includes(`abrir claude '/comecar ${p1}'`), 'aprovar já abre a IA do roteiro');
  // com a conversa aberta esperando, a aprovação segue nela e nenhuma janela nova abre
  { const q = nova('Conversa que espera'); andar(q, 'copy'); fs.writeFileSync(pasta(q) + '02-copy.md', COPY.replaceAll('[CONFIRMAR: preço do plano]', 'pouco')); const esp = spawn('python3', [M, 'esperar', '-p', q], {env: {...env, AGENCY_IA: 'claude'}}); let saiu = ''; esp.stdout.on('data', d => { saiu += d; }); await ir('#/video/' + q); await espera(1200); fs.writeFileSync(RAIZ + '/abriu', 'nada');
    await clicar('Aprovar e continuar'); ok(await pg.waitForFunction(() => document.querySelector('#recado').textContent.includes('já está seguindo'), {timeout: 5000}).then(() => true, () => false), 'aprovar avisa que a conversa aberta já segue'); await espera(1800); ok(abriu() === 'nada' && saiu.includes('"roteiro"') && !fs.existsSync(pasta(q) + '.esperando'), 'a conversa recebe a resposta e nenhum Terminal novo abre'); py(M, 'cancelar', '-p', q); await ir('#/video/' + p1); }
  await clicar('Quem faz cada parte'); await pg.click('input[name=ia-roteiro][value=antigravity]'); ok(await tem('Continuar no Antigravity'), 'troca a IA do roteiro num vídeo aberto');

  // concorrentes: recusa, lê, mostra que parou; e da ideia ao vídeo
  await ir('#/concorrentes'); await clicar('Procurar vídeos'); ok(await tem('Escreva o assunto'), 'virais: sem assunto, avisa'); await foto('virais-assunto');
  await pg.type('#tema', 'atendimento no WhatsApp'); await pg.click('input[name=pf][value=longo]'); ok(await pg.$eval('#outras', e => !e.offsetParent), 'virais: vídeo longo não oferece Instagram e TikTok'); await pg.click('input[name=pf][value=reel]'); await pg.click('#outras'); await espera(4500); ok(await pg.$eval('#tema', e => e.value) === 'atendimento no WhatsApp' && await pg.$eval('#outras', e => e.checked), 'virais: o que foi preenchido não some com a atualização automática');
  await pg.click('input[name=pm][value=perfis]'); ok(await pg.$eval('#tema', e => !e.offsetParent) && await pg.$eval('#perfil0', e => !!e.offsetParent), 'virais: troca de assunto para concorrentes'); await clicar('Adicionar perfil'); ok(await pg.$$eval('.perfis input', l => l.length) === 4, 'concorrentes: aceita mais de três perfis');
  await pg.type('#perfil0', 'https://www.youtube.com/@canal'); await clicar('Procurar vídeos'); ok(await tem('Lendo os perfis'), 'concorrentes: começa a ler sozinho'); await foto('pesquisa-lendo'); ok(await pg.waitForFunction(() => document.querySelector('main').innerText.includes('Tentar de novo'), {timeout: 25000}).then(() => true, () => false), 'concorrentes: leitura que falha avisa e deixa repetir');
  await ir('#/concorrentes/' + PQ); ok(await pg.$$eval('.ref img', l => l.length === 6 && l.every(i => i.naturalWidth > 0)), 'pesquisa mostra as miniaturas'); ok(await tem('Parece anúncio pago'), 'pesquisa marca o que parece anúncio');
  await pg.click('.ideia:nth-child(1) input'); await pg.click('.ideia:nth-child(3) input'); await espera(4500); ok(await pg.$$eval('.ideia input:checked', l => l.length) === 2, 'ideias marcadas ficam marcadas com a atualização automática'); await clicar('Criar 2 vídeos'); await espera(900);
  ok(await pg.$$eval('.ideia.feita', l => l.length) === 2 && await tem('Abrir o vídeo'), 'duas ideias viram dois vídeos');
  await pg.click('.ideia input'); await clicar('Seguir com esta ideia'); await espera(500); ok(pg.url().endsWith('#/novo') && (await pg.$eval('#pedido', e => e.value)).includes('Uma mensagem trouxe') && await tem('Ideia da pesquisa'), 'uma ideia entra no passo a passo já preenchida'); await foto('novo-da-ideia');
  await pg.click('input[name=fonte][value=alta]'); await espera(300); ok(await tem('Procurar um assunto'), 'vídeo novo: mostra o que está em alta'); await foto('novo-em-alta'); await pg.click('input[name=fonte][value=repetir]'); await espera(300); await pg.click('.meus .ficha'); await espera(300); ok(await tem('Parte de “'), 'vídeo novo: parte de um vídeo pronto'); await foto('novo-de-outro');
  await pg.evaluate(h => { location.hash = h; }, '#/concorrentes/' + PQ); await espera(700); await pg.click('.ideia input'); await clicar('Seguir com esta ideia'); await espera(400); for (let i = 0; i < 2; i++) await seguir(); await seguir(); await espera(300); if (await pg.$('.resumo')) { await clicar('Só criar'); await espera(800); } const di = pg.url().split('/').pop(), ei = JSON.parse(fs.readFileSync(pasta(di) + 'estado.json')); ok(ei.dados.pesquisa === PQ && fs.existsSync(pasta(di) + 'material/referencias.md') && JSON.parse(fs.readFileSync(pp2 + 'pesquisa.json')).ideias[1].producao === di, 'o vídeo criado leva as referências e a ideia fica marcada');
  await ir('#/concorrentes/' + PQ); await foto('pesquisa-criada'); await clicar('Abrir o vídeo'); await espera(500); await clicar('Ideia'); await espera(400); ok(await tem('Nasceu de um vídeo que deu certo'), 'o vídeo aponta a pesquisa de onde veio');
  await ir('#/concorrentes/' + PA); ok(await tem('Os mais vistos') && await tem('TikTok, @clinicas'), 'assunto: mostra a rede e as visualizações'); await clicar('Tirar da lista'); ok(await pg.waitForFunction(() => document.querySelectorAll('.ref').length === 5, {timeout: 20000}).then(() => true, () => false), 'assunto: tira o vídeo que não serve');
  await tem('Buscar também no Instagram'); await foto('assunto-tirado');
  await clicar('Buscar também no Instagram'); ok(await tem('Falta buscar no Instagram e no TikTok') && await tem('no Claude'), 'assunto: pede Instagram e TikTok ao Claude');
  await ir('#/video/' + p3 + '/capa'); await pg.click('.capas .opcao:nth-child(2) input'); await espera(500); ok(JSON.parse(fs.readFileSync(pasta(p3) + 'capas/capas.json')).escolhida === 2 && fs.existsSync(pasta(p3) + 'capa.jpg'), 'clicar na outra capa troca a capa do vídeo');

  await ir('#/video/' + p3); ok(await pg.$eval('.saida video', v => v.duration > 5), 'vídeo final toca na página');
  // ajuste no vídeo pronto: marca no segundo certo, não some sozinho, e o pedido volta só para a edição
  await pg.$eval('#final', v => { v.currentTime = 3; }); await espera(400); ok(await pg.$eval('#quando-ajuste', e => e.textContent) === '0:03', 'ajuste: o relógio segue o vídeo'); await pg.type('#ajuste', 'O título cobre o rosto'); await espera(4500); ok(await pg.$eval('#ajuste', e => e.value) === 'O título cobre o rosto', 'ajuste: o texto não some com a atualização automática');
  await clicar('Marcar'); await espera(500); ok(await tem('O título cobre o rosto') && await pg.$eval('#final', v => Math.abs(v.currentTime - 3) < .5), 'ajuste: marcado, e o vídeo fica onde estava'); await pg.$eval('#final', v => { v.currentTime = 1; }); await espera(300); await pg.type('#ajuste', '<img src=x onerror=alert(1)>'); await pg.keyboard.press('Enter'); await espera(500); await foto('ajuste-marcado');
  await clicar('Fazer 2 ajustes'); await espera(700); ok(JSON.parse(fs.readFileSync(pasta(p3) + 'estado.json')).etapas.edicao.status === 'pendente' && fs.existsSync(pasta(p3) + 'versoes/final-v1.mp4') && abriu().endsWith(`abrir claude '/comecar ${p3}'`), 'ajuste: volta para a edição, guarda a versão e abre o Claude'); await foto('ajuste-pedido');
  // postar: link recusado, link aceito, visualizações, link rastreado
  await ir('#/video/' + p4); await clicar('Postar'); await espera(400); ok(await pg.$$eval('.cortes video', l => l.length) === 2 && await tem('Ouça antes de postar'), 'cortes: aparecem, com aviso no que pode ter emenda ruim'); await pg.type('#post', 'https://golpe.com/x'); await clicar('Marcar como postado'); await espera(400); ok(!JSON.parse(fs.readFileSync(pasta(p4) + 'estado.json')).publicado, 'postado: recusa link de outro site');
  await pg.$eval('#post', e => { e.value = ''; }); await pg.type('#post', 'https://youtu.be/abcdefghijk'); await clicar('Marcar como postado'); ok(await tem('Onde está postado'), 'postado: aceita o link'); await clicar('Próximo: resultado'); await espera(400); await pg.type('[aria-label="Visualizações no YouTube"]', '1.500'); await pg.evaluate(() => [...document.querySelectorAll('main li button')].find(b => b.textContent === 'Salvar').click()); await espera(500); ok(JSON.parse(fs.readFileSync(pasta(p4) + 'estado.json')).publicado[0].views === 1500, 'postado: visualização anotada à mão');
  await clicar('Fazer outro a partir deste'); await espera(500); ok(pg.url().endsWith('#/novo') && (await pg.$eval('#pedido', e => e.value)).includes('Por que a agenda'), 'resultado: o que deu certo vira o próximo vídeo'); await pg.$eval('#pedido', e => { e.value = ''; e.dispatchEvent(new Event('input')); }); await clicar('Soltar'); await ir('#/video/' + p4 + '/postar');
  await clicar('Achar cortes').catch(() => clicar('Refazer no Claude')); await espera(400); ok(abriu().endsWith(`abrir claude '/cortes ${p4}'`), 'cortes: abre o Claude no vídeo certo');
  await ir('#/'); ok(await pg.$$eval('.quadro-etapas section', l => l.length === 5 && l[4].querySelectorAll('.ficha').length === 6 && l[2].innerText.includes('Ajustes')), 'quadro: postados e ajustes na coluna certa');
  await ir('#/resultados'); ok(await pg.$$eval('.resultados tbody tr', l => l.length === 6 && l.some(t => t.innerText.includes('Mensagem de retorno') && t.innerText.includes('×'))), 'resultados: mostra o que passou do normal');
  // estilo copiado: sem link avisa, com arquivo estuda e chama o Claude, e dá para apagar
  await ir('#/estilos'); await clicar('Estudar este vídeo'); await espera(300); ok(await pg.$eval('main .erro', e => !!e.textContent), 'estilos: vazio, avisa'); await pg.type('#e-origem', 'referencia.mp4'); await pg.type('#e-nome', 'Painel da rua'); await clicar('Estudar este vídeo'); ok(await pg.waitForFunction(() => document.querySelector('main').innerText.includes('Terminar no Claude'), {timeout: 30000}).then(() => true, () => false), 'estilos: estuda e pede a ficha'); await foto('estilos-estudado');
  await clicar('Terminar no Claude'); await espera(400); ok(abriu().endsWith("abrir claude '/estilo painel-da-rua'"), 'estilos: abre o Claude no estilo certo'); await clicar('Apagar'); await clicar('Sim, apagar'); ok(await tem('Nenhum estilo copiado ainda'), 'estilos: apaga depois de confirmar');
  // espaço em disco: só o que foi postado há dias, e só depois do sim
  await ir('#/ajustes'); ok(await pg.waitForFunction(() => [...document.querySelectorAll('main button')].some(b => b.textContent.startsWith('Liberar ')), {timeout: 8000}).then(() => true, () => false), 'disco: diz quanto dá para liberar'); await clicar('Liberar'); ok(fs.readdirSync(RAIZ + '/lixeira').length === 0, 'disco: o primeiro clique não mexe em nada'); await foto('disco'); await clicar('Sim, mandar'); ok(await tem('Nada para liberar agora') && fs.existsSync(pasta(postados[0]) + 'final.mp4') && !fs.existsSync(pasta(postados[0]) + 'avatar/avatar.mp4'), 'disco: sai o avatar, fica o vídeo pronto');
  await ir('#/equipe/' + tr); await clicar('anuncios.md'); fs.writeFileSync(`${RAIZ}/trabalhos/${tr}/pagina.html`, '<p>oi</p>'); ok(await pg.waitForFunction(() => [...document.querySelectorAll('main a')].some(a => a.href.endsWith('pagina.html')), {timeout: 6000}).then(() => true, () => false), 'página do trabalho ganha link'); ok(!(await pg.$('main .md img')) && await tem('<img src=x'), 'HTML num arquivo aparece como texto'); await pg.type('.agora textarea', 'Noventa por mês'); await clicar('Responder'); await espera(500);
  ok(fs.readFileSync(`${RAIZ}/trabalhos/${tr}/trabalho.md`, 'utf8').includes('**Dono:** Noventa por mês'), 'resposta vai para o trabalho');
  await ir('#/ajustes'); ok(await pg.waitForSelector('.confere', {timeout: 15000}).then(() => true, () => false), 'ajustes mostra o que este computador tem'); await foto('ajustes-pronto');
  await pg.click('input[name=ia-equipe][value=antigravity]'); await espera(500); ok(cfg().ias.equipe === 'antigravity', 'ajustes troca a IA da equipe'); await ir('#/equipe/' + tr); await clicar('Continuar no Antigravity'); await espera(400); ok(abriu().includes('ia.sh abrir antigravity'), 'a equipe abre na IA dela');
  // outra empresa: cria pelo alto da barra, cai no painel dela e volta
  await ir('#/'); const casa1 = url; await pg.click('#qual-empresa'); await espera(300); await foto('empresas'); await pg.click('.nova-empresa .botao'); await espera(400); ok(await pg.$eval('.nova-empresa .erro', e => e.textContent.includes('nome')), 'empresa sem nome avisa');
  await pg.type('#nova-empresa', 'Padaria Sol'); await Promise.all([pg.waitForNavigation({timeout: 20000}), pg.keyboard.press('Enter')]); await pg.waitForSelector('main h1', {timeout: 8000}); await espera(500);
  ok(!pg.url().startsWith(casa1) && await tem('Quem faz cada parte?'), 'empresa nova tem endereço próprio e abre no começo guiado'); await foto('empresa-nova'); ok(await tem('Padaria Sol: trocar de empresa'), 'do começo guiado dá para voltar à outra empresa');
  await clicar('Pular o começo'); await pg.waitForFunction(() => !document.body.classList.contains('guiado'), {timeout: 6000}); await espera(400); ok(!(await pg.$eval('main', e => e.innerText)).includes('Venda perdida') && (await pg.$eval('#qual-empresa', e => e.innerText)).includes('Padaria Sol'), 'a empresa nova não mostra nada da outra'); await foto('empresa-painel');
  await pg.click('#qual-empresa'); await espera(300); await foto('empresas-duas'); await Promise.all([pg.waitForNavigation({timeout: 20000}), pg.evaluate(() => document.querySelector('.empresas .achados button:not([aria-current])').click())]); await pg.waitForSelector('main h1', {timeout: 8000}); ok(new URL(pg.url()).port === new URL(casa1).port, 'volta para a primeira empresa');
  await ir('#/empresa'); await pg.type('#f0-1', 'Fisioterapia'); await clicar('Salvar perfil'); await espera(500); ok(fs.readFileSync(RAIZ + '/empresa/perfil.md', 'utf8').includes('**O que vende:** Fisioterapia'), 'perfil salvo no arquivo');
  await ir('#/novo'); await seguir(); await pg.type('#pedido', 'rascunho guardado'); await pg.click('[data-secao=ajustes]'); await espera(500); await pg.select('#a1', 'limpo'); await clicar('Salvar ajustes'); await espera(400); ok(JSON.parse(fs.readFileSync(RAIZ + '/config.json')).estilo_reel === 'limpo', 'ajustes salvos'); await pg.click('.topo .botao'); await espera(500); ok((await pg.$eval('#pedido', e => e.value)) === 'rascunho guardado', 'rascunho do vídeo novo sobrevive aos ajustes');
  }
  ok(!erros.filter(e => !/status of 40/.test(e)).length, 'sem erro no console ' + erros.filter(e => !/status of 40/.test(e)).join(' | '));
} catch (e) { ok(false, 'o roteiro parou: ' + e.message); await foto('falha'); }
finally { await nav.close(); srv.kill(); await espera(2500); fs.rmSync(RAIZ, {recursive: true, force: true}); }
console.log(`${ruim.length ? ruim.length + ' falha(s)' : 'tudo ok'}; fotos em ${FOTOS}`); process.exit(ruim.length ? 1 : 0);
