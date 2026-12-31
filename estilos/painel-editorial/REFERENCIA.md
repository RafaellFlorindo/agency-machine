# Painel Editorial

Estilo de reel 9:16 com apresentador falando e painéis de informação, tirado de uma referência que o dono mandou em 31/12/2026 (reel de 91 s, `instagram.com/p/DhjYcQagnlb`). Copiamos a **mecânica** (ritmo, estrutura, tipos de peça). A fala, a marca, as cores e os textos da referência não são nossos e não entram em vídeo nenhum: cor e logo saem do `marca.css` e do `marca.js` da marca.

Este é o estilo padrão dos reels da esteira (`estilo_reel` no `config.json`). O Palco 3D do estúdio continua valendo para os vídeos longos e para quando o dono pedir.

## O que a referência faz (lido quadro a quadro, 2 quadros por segundo)

**Dois modos, e só dois.** O vídeo inteiro alterna entre eles:

| Modo | O que se vê | Quando usa |
|---|---|---|
| **Cheio** | O apresentador ocupa a tela. Por cima: um título grande no alto, ou um cartão pequeno no alto, ou pílulas. Embaixo, a legenda. | Gancho, opinião, história pessoal, prova, chamada para ação. É onde ele olha no olho. |
| **Painel** | Fundo liso da marca com grade fina cobre tudo. O apresentador encolhe para um cartão de cantos redondos no canto inferior direito (cerca de 27% da largura). O resto da tela é a informação. | Explicar o que é, como funciona, comparar, mostrar número. É onde ele ensina. |

**Ritmo dos modos na referência:** cheio 0–9 s · painel 9–32 s · cheio 32–43 s · painel 43–53 s · cheio 53–65 s · painel 65–76 s · cheio 76–89 s · painel (fecho) 89–91 s. Nenhum bloco passa de 23 s, e o vídeo abre e fecha a venda no cheio. A troca é rápida (menos de meio segundo): o apresentador encolhe até o cartão, sem corte.

**Nada fica parado.** Dentro de cada bloco entra uma peça nova a cada 1 a 3 segundos, sempre puxada pela palavra falada: o cartão da grade aparece quando ele diz o nome, a linha é riscada quando ele diz que acabou, o número conta enquanto ele fala o número.

**Legenda sempre no mesmo lugar** (a 83% da altura), em trechos de 2 a 4 palavras, branca e em negrito, com a palavra que está sendo dita na cor de destaque. Ela não muda de lugar quando o modo troca.

**Duas famílias de letra:** serifada de alto contraste para o que é título, número e frase de efeito; grotesca para rótulo, cartão e legenda. Rótulos pequenos em caixa alta com espaçamento largo acima de cada bloco ("o marketing os reúne").

**Uma cor de destaque** (na referência, dourado sobre verde-escuro) e o vermelho só para o que é negado: risco, carimbo, gráfico caindo.

**Peças que aparecem, na ordem da referência:**
1. Título serifado no alto com um rótulo pequeno em cima; a primeira linha é riscada em vermelho quando a fala nega ("acabou de matar").
2. Pílula no alto com a virada.
3. Cartão com barra de progresso que enche de 0 a 100% e troca o rótulo ("instalando…" → "instalado").
4. Cabeça do painel com número que conta (3 → 15) e grade de cartões entrando em sequência, o principal preenchido na cor de destaque.
5. Anel de porcentagem enchendo, com texto serifado ao lado.
6. Árvore: nó principal, ramos e folhas ligados por linhas que se desenham; depois um nó "você" entra por cima.
7. Cartões de citação empilhados que são riscados e somem.
8. Frase serifada de duas linhas ao lado do cartão do apresentador ("1 conversa. 15 especialistas.").
9. Cartão de lista no alto: itens com ✓ entrando um por um; em outra passagem, itens que entram e são riscados.
10. Calendário e gráfico de linha caindo, com carimbo inclinado; barra de verba enchendo em vermelho.
11. Tabela com etiquetas ("pago") estalando linha por linha e carimbo por cima ("retrabalho").
12. Número grande que conta até o resultado e vira texto ("1 milhão").
13. Pílulas com ✓ empilhando, botão de chamada e campo de comentário sendo digitado.
14. Fecho no painel: logo, nome e a chamada.

Na referência o título do modo cheio passa **atrás** da cabeça do apresentador. Isso exige o apresentador recortado do fundo. Aqui o título fica no alto, acima da cabeça; se um dia o avatar vier com fundo transparente (o HeyGen entrega em `webm` para avatares treinados com recorte), dá para pôr atrás.

## O que tem nesta pasta

| Arquivo | O que faz |
|---|---|
| `painel.js`, `painel.css` | O motor das peças. Cena no formato do estúdio (`frame(t)`), cores do `marca.css`. |
| `plano.py` | Gera o `plano.js`: tempo de cada palavra + os modos. É lido pela cena e pelo compositor. |
| `compor.py` | Junta apresentador + camada: encolhe o apresentador para o cartão no modo painel, normaliza o áudio, entrega 1080×1920 a 30 fps. |
| `exemplo/` | Um reel de 35 s montado com o kit (`cena.html`, `fala.txt`, `modos.json`). Copie daqui. |

Peças do `painel.js` (todas recebem `t`, o segundo em que entram, e `ate`, o segundo em que saem):

| Modo | Peça | Para quê |
|---|---|---|
| cheio | `titulo` (`risco`) | Gancho e virada. 1 ou 2 linhas curtas; ajusta o tamanho sozinho à largura. |
| cheio | `chip`, `chips` (`ok`) | Virada em uma linha; lista curta de "também serve para". |
| cheio | `barra` | Algo sendo instalado, carregado, concluído. |
| cheio | `lista` (`ok` ou `risco`) | História em itens: o que eu já fiz (✓) ou o que dava errado (riscado). |
| cheio | `contador` | O número da prova. |
| cheio | `botao`, `comentario` | Chamada para ação. |
| painel | `cabeca` (`{n}`) | Rótulo + frase do bloco, com número contando se houver. |
| painel | `grade` | Vários itens da mesma família (agentes, etapas, recursos). |
| painel | `anel` | Uma porcentagem. |
| painel | `arvore` (`topo`, `brilho`) | Quem manda em quem, como as partes se ligam. |
| painel | `citacoes` (`risco`) | Falas repetidas que deixam de existir. |
| painel | `frase` | A frase de efeito do bloco, ao lado do apresentador. |
| painel | `tabela`, `grafico`, `carimbo` | A conta que não fecha: linhas pagas, linha caindo, o veredito. |
| painel | `fecho` | Último quadro: logo, nome, chamada. |

## Como montar um reel neste estilo

Dentro do projeto do estúdio (`estudio/projetos/<projeto>/v1/fonte/`), com o avatar já baixado:

1. **Copie o kit** para a pasta `fonte/`: `painel.js`, `painel.css` e o `exemplo/cena.html` como ponto de partida. Troque os caminhos do `<head>` para `../../base/comum.js`, `../../base/comum.css`, `../../base/marca.css` e `../../base/marca.js`.
2. **Transcreva o avatar** com tempo por palavra (passo 2 da `edicao-video`: `ouvir.py`), para ter o `palavras.json`.
3. **Escreva o `modos.json`** a partir da coluna "Na tela" do roteiro: `{"modos": [[0, "cheio"], [9.0, "painel"], ...], "corBorda": "#rrggbb"}`. Cada troca cai no começo de uma frase, uns 0,1 s antes da primeira palavra. `corBorda` é a cor de destaque da marca.
4. **Gere o plano:** `python plano.py fonte/palavras.json fonte/modos.json fonte/plano.js`.
   Para desenhar antes de o avatar existir: `python plano.py --texto fala.txt modos.json plano.js` (tempos estimados; refaça com os reais depois).
5. **Escreva a cena** (`cena.html`): uma peça por ideia, com o tempo tirado da fala por `T('palavra', ocorrência)`, nunca chutado.
6. **Fotografe antes de gravar:** `node base/gravar.mjs foto.mov --html fonte/cena.html --so 12.5` em uns 10 instantes; olhe todas.
7. **Grave a camada** com fundo transparente: `node base/gravar.mjs v1/camada.mov --html fonte/cena.html --fps 30 --prores --trabalhos 4` (com `NODE_PATH=estudio/.ferramentas/node_modules`).
8. **Componha:** `estudio/.ferramentas/.venv/bin/python compor.py v1/bruto.mp4 v1/camada.mov fonte/plano.js v1/final.mp4`.

## Regras do estilo

- **Alterne os modos.** Abra no cheio (gancho), vá ao painel para explicar, volte ao cheio para a dor ou a prova, feche a chamada no cheio e termine no fecho. Nenhum bloco acima de 25 s; nenhum abaixo de 5 s, tirando o fecho.
- **Uma peça nova a cada 1 a 3 segundos**, sempre na palavra. Se um trecho de 4 s não tem nada entrando, falta uma peça ou sobra fala.
- **Painel tem três zonas:** cabeça no alto, a peça principal no meio e, na faixa do cartão do apresentador, só o que cabe à esquerda dele (anel, frase, citações). Nada encosta no cartão.
- **No cheio, só o alto da tela é seu** (até uns 22% da altura) e a faixa entre o peito e a legenda para botão e comentário. O rosto fica limpo.
- **Texto curto.** Título de até 3 palavras por linha; cartão da grade com até 3 palavras; frase de efeito em 2 linhas.
- **Vermelho só para negar.** Risco, carimbo e gráfico caindo. O resto é a cor de destaque e o branco.
- **Todo número falado aparece escrito**, contando se for grande.
- **Dado inventado é ilustração** e não pode parecer print de cliente. Número de resultado só o que está na copy aprovada.
- **Sem música no meio**; efeito sonoro discreto nas entradas, se houver banco licenciado.

## Limites conhecidos
- O exemplo foi montado com um avatar de mentira (um fundo com um boneco) e tempos estimados: prova a mecânica, não o acabamento com gente de verdade. O primeiro reel real é o teste.
- O enquadramento do avatar do HeyGen decide onde o título cabe: se a cabeça ficar alta demais, desça o apresentador no HeyGen ou reduza o título (`y`, `larg`).
- Não há efeitos sonoros nem transição com desfoque: a troca de modo é o encolhimento do apresentador.
