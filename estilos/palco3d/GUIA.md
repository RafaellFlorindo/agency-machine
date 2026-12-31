# Palco 3D

Objetos 3D num palco liso, título que entra na palavra falada, e o apresentador dividindo o vídeo com as cenas. O desenho dos objetos, as cores e o som estão em `estudio/skills/motion-design/reference/palco3d.md`: leia antes de desenhar.

**Vídeo `longo` (16:9):** siga só aquele guia e a skill `edicao-video`. O que vem abaixo é para `reel` (9:16).

## Como montar o reel
Com o projeto criado, o avatar em `v1/bruto.mp4` e a fala em `v1/fonte/roteiro.txt`:

```bash
bash estilos/palco3d/iniciar.sh estudio/projetos/<projeto>      # copia o kit e mostra o tempo de cada palavra
F=estudio/projetos/<projeto>/v1/fonte
bash $F/exportar.sh foto S1:1.2 S2:.8     # fotos já com o apresentador: v1/fotos/pronta-*.jpg
bash $F/exportar.sh                       # grava tudo e monta v1/final.mp4
bash $F/exportar.sh cenas S2 && bash $F/exportar.sh montar      # refaz só a S2
```

1. **Divida a fala em `cenas.js`.** Cada cena vai de `de` (segundos) até o começo da próxima. Corte onde uma palavra começa.
2. **Desenhe cada cena em `cena.html`,** uma função por id. `F('palavra')` devolve quando ela é dita, em segundos da cena; use isso em todo texto e objeto, nunca um tempo chutado.
3. **Olhe as fotos antes de gravar:** uma no meio de cada cena, uma logo depois do começo e uma no momento mais cheio.
4. **Exporte.** O som sai do avatar, com os efeitos (`P.som`) 24 dB abaixo, em -14 LUFS.

| Tipo | O que é | Opções |
|---|---|---|
| `atras` | Texto entre a parede e a pessoa. É o gancho do estilo. | `zoom` |
| `sobre` | Apresentador em tela cheia, com placa, pílula ou frase por cima. | `zoom`, `dy` (sobe ou desce, em px), `base: true` (escurece embaixo, para texto claro) |
| `palco` | Cena em tela cheia, sem o apresentador. | |
| `cartao` | Cena em tela cheia, com o apresentador num cartão no canto de baixo, à esquerda. | |

## Regras do reel
- **Metade do tempo é rosto.** Até 3 palcos em 30 s (`palco` e `cartao` somados). O limite de um por minuto da `edicao-video` é para vídeo longo.
- **Alterne o enquadramento:** mude o `zoom` de uma cena de rosto para a outra (1, depois 1.1, depois 1.2).
- **`atras`, uma vez por vídeo.** A cabeça cobre só um pedaço da última linha, e a palavra continua legível. Se mais de um terço dela sumiu na foto, suba o texto, diminua a letra ou troque para `sobre`. Olhe também `v1/recorte/<cena>/folha.jpg`: borda comendo o cabelo ou a orelha é motivo para `sobre`.
- **Palco não abre vazio.** Alguma coisa já está lá no primeiro quadro (`t` negativo) e nada fica parado por mais de 1 s antes do objeto seguinte.
- **Zona segura:** texto e objeto entre 220 e 1500 px de altura. No `cartao`, x de 80 a 400 e y de 1110 a 1540 são do apresentador.
- **Preço e número** falados aparecem escritos, parados, sem contar.
- **Fecho:** o comentário pedido na copy vira campo ou pílula na última cena de rosto.
- **Sem legenda corrida,** salvo se `escolhas.legenda` pedir: aí use `base/legenda.js` nas cenas de rosto.
