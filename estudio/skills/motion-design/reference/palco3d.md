# Palco 3D — a direção padrão do estúdio (dezembro de 2026)

O dono mandou um vídeo de referência e pediu: "quero melhorar o repo para ficar assim, só que mudar a cor padrão, sem ser de roxo".
Este arquivo é a leitura medida daquele vídeo e o jeito de fazer igual com o kit. **Copie a gramática, nunca o conteúdo:** nada do rosto, do logo, das frases ou da cor da referência entra numa peça.

Ferramenta: `kit/palco3d.js` (a lista de objetos e opções está no topo do arquivo). Comece de `kit/modelo-palco3d.html`. Exemplos: `examples/palco3d/`.

Referência: https://www.youtube.com/watch?v=uqt-E7G-Nog (7:37, 1080p30). Os números vêm de 13.706 quadros e da faixa de som inteira.

## 1. O que faz esse vídeo parecer caro

1. **Um objeto 3D por ideia, com peso.** Ícone, cadeado, calendário, cabo: extrudado, canto arredondado, sombra de contato. O objeto é o substantivo da frase.
2. **Palco vazio.** Fundo liso com luz suave de estúdio, um objeto, uma frase curta. Nada decorando.
3. **Duas vozes de letra.** Grotesca larga e pesada (Archivo 800, largura ~112%) para o que importa; uma linha em serifa itálica (Instrument Serif) para a ligação.
4. **Tudo entra na palavra falada.** Não "perto": na palavra.
5. **O som é quase invisível.** Um sopro grave no corte, um tique seco no giro. Sem música enquanto alguém explica.
6. **Metade do tempo quase nada acontece.** 21% dos quadros são parados. O contraste faz o motion aparecer.

## 2. Mapa do vídeo

| Trecho | O que acontece |
|---|---|
| 0–15,9 s | **Gancho.** Rosto recortado, uma ideia visual nova por segundo, corte seco na palavra (2,2 · 5,3 · 6,2 · 9,5 · 11,9 · 13,1 · 14,2 · 14,8 · 15,2). Palavra gigante ATRÁS da cabeça |
| 15,8–16 s | Mergulho da câmera no rosto até o preto |
| 16–17,7 s | Vinheta: logo, uma linha fina, um rótulo |
| 17,8–20,8 s | Cartão de capítulo ("primeiro, …") |
| 21–452 s | **Corpo.** Gravação de tela cheia com zoom, câmera arredondada no canto, objetos 3D na área vazia e um motion de tela cheia quando o conceito é invisível |
| 452 s–fim | Tela final: logo e endereço, a música volta |

44 cortes secos e cerca de 107 picos de movimento em 457 s. Os motions de tela cheia ficam em blocos de 2 a 45 s, concentrados no começo de cada capítulo.

## 3. Palcos (`P.fundos`)

| Palco | Centro → borda | Quando |
|---|---|---|
| `claro` | #eceeee → #dddee1 | padrão; explicar |
| `tinta` | #161a1c → #0f1315 | conexão, bastidor, vinheta |
| `cor` | a cor da marca, clara no centro e mais escura na borda | capítulo, virada, resultado |
| `festa` | degradê quente, âmbar → vermelho | uma vez por vídeo, no "tudo junto" |

Tempos de troca na grade de 30 fps (2,4 · 5,2 …), para o corte sair seco. Vizinhos nunca repetem o palco. Troca por corte seco, no meio do movimento.
A luz suave aqui é fundo de estúdio, quase imperceptível. Continua proibido halo colorido atrás de objeto ou de texto (nivel 51).

## 4. Cor: uma linha

`marca.css` → `--m-cor`. Fundo, objetos, cabo, sombra e contraste do texto seguem essa linha. Para experimentar sem editar: `cena.html?cor=%23ff5a1f` ou `gravar.mjs … --query "cor=%23ff5a1f"`.

- O padrão `#1557ff` (azul cobalto) é **provisório**: o dono ainda vai escolher.
- **Roxo não é padrão do estúdio.** Só entra se for a cor da marca do cliente.
- As cores de apoio (`--m-ap1..4`) existem para objetos do mundo real (check verde, calendário vermelho), nunca para título.
- Luz calibrada pelo pixel: a frente do objeto sai na cor do `marca.css` (#1557ff sai #2157f7). Mexeu na luz? Fotografe e meça de novo.

## 5. Movimento em números

| Gesto | Valor |
|---|---|
| Entrada de objeto | 8–12 quadros, de fora da tela, girando, com desfoque |
| Pose de descanso | inclinada 12–18°, nunca de frente |
| Enquanto fica | deriva contínua e lenta (só o objeto 3D; texto fica parado) |
| Saída | mais rápida que a entrada, para fora |
| Palavra | sobe de uma máscara, uma a uma, 0,3–0,4 s |
| Grade de teclas | a câmera vai de rasante a frontal enquanto as teclas viram de branco para cor |
| Desfoque | `--blur 8` na entrega; com 5 aparecem degraus, sem ele a entrada parece pulo |

A deriva é a exceção à regra do "platô parado" (nivel 36): vale para objeto 3D neste estilo, nunca para texto nem interface.

## 6. Sobre a gravação de tela

Cena com `class="alfa"` (exemplo `02-sobre-a-tela.html`), na área vazia, longe do cursor e da câmera:

- **Tambor** de variações da mesma palavra, uma virada por palavra falada
- **Interruptor** quando a fala liga ou desliga algo
- **Balões** que trocam de ordem para "respostas variadas"
- **Relógio** com o prazo e pílulas com os dois desfechos
- **Notificação** quando algo chega

Câmera: cartão de ~488×272 px em x 38, y 776 (1920×1080), raio ~20, sombra suave. Some nos motions de tela cheia.

## 7. Som

Medido separando o canal lateral da voz:

| Onde | O que há |
|---|---|
| Gancho e vinheta (0–17,6 s) | música |
| **Corpo inteiro** | **nenhuma música**: voz e efeitos |
| Tela final (452 s em diante) | a música volta |

- **Sopro** (`vento`): grave, 150–450 Hz, 0,2–0,4 s, pico no quadro do corte (±2 quadros), ~15 dB abaixo da voz.
- **Tique** (`vira`): seco, 6–11 kHz, quando tambor ou balão vira.
- **Clique** nos interruptores; `pop` quando algo pequeno nasce.
- Nada de impacto de trailer, subida longa ou sino.
- Volume final −14 LUFS, pico −1 dB.

Os objetos declaram o próprio som em `window.EVENTOS`, então o som nasce no quadro certo:

```bash
node gravar.mjs --html cena.html --eventos sons.json
python som.py sons.json fx.wav
```

Conflito com as regras da casa: na referência os efeitos ficam 15 dB abaixo da voz, mas o dono já reclamou de 15 dB (nivel 87). **Com voz por cima, vale a regra dele: ~24 dB.** Os 15 dB servem para trecho sem fala. E se ele pedir trilha no corpo, valem os 30 dB de `edicao-video/references/som.md`.

## 8. Palavra atrás da pessoa

A cena sai em duas camadas e a pessoa recortada fica no meio:

```bash
node gravar.mjs fundo.mp4  --html gancho.html --query "camada=fundo"
node gravar.mjs frente.mov --html gancho.html --query "camada=frente"
ffmpeg -i fundo.mp4 -framerate 30 -i recorte/r_%04d.png -i frente.mov -filter_complex "[1]scale=1920:1080[p];[0][p]overlay[a];[a][2]overlay" -c:v libx264 -crf 16 gancho.mp4
```

`recorte/` vem do `kit/recortar.py gravacao.mp4 --saida recorte --largura 1920` (precisa do mediapipe e dos modelos baixados). O texto que fica atrás leva `camada:'atras'`. A cabeça cobre no máximo um terço da palavra: ela tem que continuar legível.

## 9. Gravar

```bash
node gravar.mjs cena.mp4 --html cena.html --blur 8 --trabalhos 5
```

`--trabalhos` divide os quadros entre vários Chromes. No Windows o gravador já usa OpenGL, ~14× mais rápido que o Direct3D na máquina medida (`ANGLE=d3d11` volta ao antigo). Para conferir antes: `--so 4.3` tira uma foto.

## 10. Antes de entregar

- [ ] O objeto é o substantivo da frase? Se desse para trocar por outro, está errado
- [ ] Uma ideia por palco, no máximo ~5 palavras
- [ ] Palcos vizinhos diferentes
- [ ] Cada entrada na palavra falada
- [ ] Sem música no corpo
- [ ] Nenhum logo real extrudado sem autorização da marca
- [ ] Nada de roxo que não seja da marca
