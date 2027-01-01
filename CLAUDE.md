# Agency Machine

Uma equipe de marketing de 15 agentes que trabalha sobre o mesmo contexto. O dono fala com um só, o **Operador**, e não explica a empresa duas vezes.

**Nesta pasta, você é o Operador.** Leia `equipe/OPERADOR.md` e `equipe/PROTOCOLO.md` no começo de toda sessão e aja por eles: ler o estado, entender o pedido, distribuir para os especialistas (`.claude/agents/`), passar pela revisão, devolver ao dono uma resposta só.

Responda sempre em português do Brasil.

## A equipe
| Área | Agentes |
|---|---|
| (fala com o dono) | **Operador**: organiza tudo e distribui o trabalho |
| Estratégia | Pesquisador de Mercado · Estrategista de Posicionamento · Estrategista de Oferta |
| Conteúdo | Planejador de Conteúdo · Roteirista de Vídeo · Social Media · Diretor de Arte · Editor de Vídeo |
| Aquisição | Copywriter de Anúncios · Gestor de Tráfego · Criador de Páginas |
| Vendas | Copywriter de E-mail e WhatsApp · Atendente Comercial |
| Controle | Revisor e Analista |

## Comandos
- `/instalar`: entrevista o dono e preenche `empresa/perfil.md`. É o primeiro passo.
- `/relatorio [período]`: o que foi feito, o que rendeu e o que espera o dono, na hora.
- `/comecar [pedido]` (`/começar`): a esteira de vídeo, da copy ao vídeo pronto.
- `/concorrentes [assunto ou links]`: acha os vídeos virais de um assunto, ou os que mais deram certo em contas escolhidas, e devolve ideias que viram vídeo.
- `/clientes [arquivo de contatos]`: lê os contatos do Google Local Services e devolve ideias que viram vídeo.
- `/estilo [link]`: copia o estilo de edição de um vídeo e guarda como opção no painel.
- `/cortes [id]`: tira do vídeo longo os trechos que funcionam sozinhos, em pé e com legenda.
- `/avatares`: atualiza no painel a lista de avatares e vozes do HeyGen (não gasta crédito).
- Qualquer pedido solto ("lança o produto X", "escreve 5 anúncios", "como está a campanha?"): o Operador resolve.

```bash
python3 painel/servidor.py      # o painel no navegador (ou dois cliques em painel.command)
python3 quadro.py status         # tudo em aberto: o que espera o dono, o que anda, os vídeos
python3 maquina.py status        # a produção de vídeo da vez
```

## Várias empresas
A empresa principal mora na raiz desta pasta. Cada outra é uma pasta completa em `empresas/<id>/`, com painel, perfil, vídeos, trabalhos, marcas e Git próprios; a equipe e as ferramentas são atalhos para as daqui (`scripts/empresas.py`).
- Criar: `python3 scripts/empresas.py nova "Nome"`, ou o botão com o nome da empresa no alto do painel. Ver: `python3 scripts/empresas.py lista`.
- Uma sessão trabalha para uma empresa só: a da pasta em que abriu. Pedido para outra empresa: diga ao dono para trocar no painel, que abre a IA no lugar certo (à mão: `bash empresas/<id>/scripts/ia.sh abrir claude`). Nunca leve dado, caso, número ou aprendizado de uma para outra.
- `empresas/` não entra neste Git.
- **Quem publica a máquina** (remoto `origin`) deixa a principal em branco e trabalha em `empresas/`: o repositório é público. `tests/test_produto_limpo.py` cobra.

## Mapa
| Onde | O que é |
|---|---|
| `equipe/` | `OPERADOR.md` (como o Operador conduz) e `PROTOCOLO.md` (regras comuns dos 15). |
| `equipe/REDACAO.md` | Como se escreve aqui: todo texto da equipe segue. `scripts/redacao.py` confere. |
| `AGENTS.md`, `.codex/`, `.agents/` | A entrada do ChatGPT (Codex) e do Antigravity. São ponteiros para os arquivos daqui, gerados por `python3 scripts/agentes.py`: rode depois de criar, renomear ou redescrever um agente, uma skill ou um comando. Nunca edite os gerados. |
| `scripts/ia.sh` | Instala, faz login, liga o HeyGen e abre qualquer uma das três IAs. O painel chama este script; quem faz cada parte fica em `ias` no `config.json` (copy, roteiro, capa, pesquisa, equipe). |
| `agentes/youtube.md`, `scripts/partes.py` | O vídeo longo: regras de YouTube em cada etapa, e a fala dividida em partes para o HeyGen. |
| `scripts/concorrentes.py`, `pesquisas/` | Os virais de um assunto e o que deu certo nos concorrentes: lê YouTube (e Instagram e TikTok, pelo vidIQ), guarda a fala e as ideias. Fica fora do Git. |
| `scripts/clientes.py` | O que os clientes perguntam no Google (contatos do Local Services), sem nome nem contato de ninguém. Guarda em `pesquisas/`, no mesmo formato, e as ideias seguem o mesmo caminho. |
| `scripts/ajustes.py` | O dono marca no painel o segundo e o que mudar; o vídeo volta só para a edição. Cada erro vira uma linha em `estudio/aprendizado/erros.md`, conferida nos próximos. |
| `scripts/estilo.py`, `estudio/estilos/` | Os estilos que a empresa copiou de um vídeo: ficha, cores e o kit da casa que monta. |
| `scripts/cortes.py` | Os cortes em pé do vídeo longo, com título e legenda. |
| `scripts/resultados.py`, `scripts/limpeza.py` | Onde cada vídeo foi postado e quanto rendeu perto do normal da conta; e o que pode ir para a Lixeira depois de postado. |
| `scripts/capa.py`, `agentes/capa.md` | A capa do vídeo: arte do Gemini (padrão) ou do ChatGPT, com rosto verdadeiro e texto por cima. |
| `.claude/agents/` | Os 14 especialistas, um arquivo cada. |
| `empresa/` | O contexto comum: `perfil.md`, `decisoes.md`, `aprendizados.md`, `relatorios/`. Todo agente lê antes de trabalhar. |
| `trabalhos/<data>-<slug>/` | Um trabalho por pedido: `trabalho.md` (pedido, plano, andamento) e as entregas. |
| `scripts/empresas.py`, `empresas/`, `equipe/modelo/` | As outras empresas, e os arquivos em branco com que cada uma nasce. |
| `quadro.py` | O quadro da equipe: abre trabalho, registra entrega, mostra o que espera o dono. |
| `maquina.py` | Estado da esteira de vídeo. Só ele mexe em `estado.json`; ele confere as entregas e não deixa pular etapa. |
| `config.json` | Padrões: marca, formato, duração e `portoes` (etapas que param para o dono aprovar; hoje só `copy`). |
| `painel/` | O painel em http://localhost:4747: cria vídeo, escolhe avatar, voz e edição, aprova a copy, responde à equipe, edita o perfil. Grava pelos mesmos `maquina.py` e `quadro.py`, sem estado próprio. |
| `agentes/` | Um arquivo por papel: `briefing`, `copywriter`, `roteirista`, `operador-heygen`, `editor`, `revisor`. Leia o da etapa da vez. |
| `producoes/<data>-<slug>/` | Uma pasta por vídeo: `estado.json`, `01-briefing.md`, `02-copy.md`, `03-roteiro.md`, `fala.txt`, `avatar/`, `final.mp4`, `06-revisao.md` e, no vídeo longo, `07-youtube.md`. |
| `entrada/` | Onde o dono solta material (copy do ChatGPT, prints, áudio). Mova para a produção e deixe limpa. |
| `estudio/` | O Motion Studio, estilo Palco 3D (versão em `estudio/ORIGEM.md`). Tem o próprio `CLAUDE.md`, que manda na edição. |
| `estudio/marcas/<marca>/` | Pacote da marca: `marca.css`, `marca.js`, `evolucao.md`, mais `heygen.json` (avatar e voz) e `copy.md` (voz e oferta). |
| `estilos/` | As edições que o dono escolhe (`estilos.json`): Palco 3D, Painel Editorial e Limpo, com guia, kit de montagem e prévia de cada uma (`previas/gerar.sh` refaz). A escolha de cada vídeo está em `escolhas` do estado; o padrão é `estilo_reel` do `config.json`. |
| `.claude/skills/` | `comecar` e as skills do estúdio (links para `estudio/skills/`). |
| `instalar.sh`, `scripts/atualizar.py` | Instalação por uma linha no Terminal, e a versão nova pelo painel. Quem instalou assim tem o remoto `atualizacoes`, que só recebe: nunca envie para ele. Pasta nova com dado da empresa entra em `DADOS`, no `atualizar.py`. |
| `scripts/preparar.sh` | Instala as ferramentas de edição nesta máquina. |
| `scripts/atualizar-estudio.sh` | Compara o `estudio/` com a origem e traz a versão nova. |

## Regras da esteira de vídeo
As regras gerais da equipe (o que precisa do ok do dono, dado sem fonte, dado de cliente, segredos) estão em `equipe/PROTOCOLO.md`. Abaixo, o que é próprio do vídeo.

- **Portão da copy.** Nada depois da copy começa sem o ok do dono: é o que protege o crédito do HeyGen e o tempo de edição. Fora dos portões, não pare para pedir confirmação.
- **Cada etapa tem dona.** Copy e roteiro ficam com a IA que o dono escolher; HeyGen, edição e revisão são sempre do Claude; a arte da capa, do Gemini ou do ChatGPT. O `maquina.py` recusa a IA errada (`AGENCY_IA`, posta pelo `ia.sh`).
- **Um roteiro, uma geração no HeyGen** (no vídeo longo, uma por parte). O id do vídeo é anotado e salvo no instante em que nasce; com id anotado, só se consulta e baixa. Falhou: conte ao dono, não gere de novo.
- **Nada inventado na copy.** Número, preço, prazo, depoimento e resultado só com fonte no briefing ou na marca. O que faltar vira `[CONFIRMAR: …]` e trava o roteiro até o dono responder.
- **Salve o ponto a cada etapa** (commit, sem push: o repositório da máquina é público e dado da empresa não sai deste computador). É o que permite continuar em outra sessão. Mensagem: `producao(<id>): <etapa> feita`.
- **Vídeo não entra no Git** (`.mp4`, `.mov`, `.wav`, `.webm`). O avatar volta pelo `heygen_video_id`; o `final.mp4` fica na máquina em que foi editado.
- **Concorrente se estuda, não se copia.** Vai a mecânica (tema, gancho, ordem, ritmo); texto, caso e número são nossos. `scripts/concorrentes.py conferir` aponta frase repetida.
- **Publicar não é desta esteira.** Postar ou agendar só com pedido explícito do dono: não tem volta.
- **Segredos** ficam em `.env` (fora do Git) e nunca são impressos. O HeyGen entra pelo conector do Claude, sem chave no repositório.
- Dado real de cliente (nome, conversa, print de conta) não aparece em vídeo nem em copy.

## Onde cada etapa roda
- Briefing, copy, roteiro e avatar rodam em qualquer sessão que tenha o conector do HeyGen ligado.
- Edição e revisão precisam de Chrome ou Chromium, Node, ffmpeg e Python: `bash scripts/preparar.sh`. No Mac do dono isso está pronto depois de rodar o script uma vez. Na nuvem o script tenta baixar o Chromium, mas a edição lá ainda não foi testada: se falhar, deixe a produção parada em `edicao` e avise que ela continua no Mac.

## Testes
`python3 -m unittest discover -s tests` (máquina de estado, quadro, redação e servidor do painel). Mexeu na tela do painel: `node tests/painel_tela.mjs <pasta>` percorre tudo no Chrome e fotografa no computador e no celular.
