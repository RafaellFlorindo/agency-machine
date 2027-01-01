# Vídeo longo para YouTube

Vale para toda produção com `formato: longo`: 16:9, de 5 a 20 minutos. Quem abre um vídeo do YouTube escolheu clicar, e decide no primeiro meio minuto se fica. Por isso a ordem muda: **título e capa vêm antes do texto**, porque são a promessa que o vídeo precisa cumprir.

## Briefing
Acrescente ao `01-briefing.md`:
- **A pergunta que a pessoa digitaria** na busca do YouTube.
- **O que ela sabe fazer no fim** que não sabia no começo.
- **O que fica de fora**, para o vídeo não virar aula de tudo.

## Copy
Fala em português rende perto de 150 palavras por minuto: 5 min ≈ 750, 8 min ≈ 1.200, 10 min ≈ 1.500, 15 min ≈ 2.250. Nesse formato a copy é o texto inteiro, não um resumo: é ela que o dono aprova.

| Trecho | O que faz |
|---|---|
| 0 a 30 s | Confirma o título na primeira frase, mostra o que a pessoa leva e por que ouvir de você. Sem "olá, pessoal", sem pedir inscrição. |
| Capítulos (3 a 6) | Um passo ou uma ideia por capítulo. Cada um abre com o problema dele, mostra um exemplo concreto e fecha puxando o próximo. |
| Meio | Um motivo para continuar: o erro mais comum, a parte que quase ninguém faz. |
| Fim | Fecha o que o título prometeu e pede uma ação só. Sem recapitular e sem avisar que acabou. Se for venda, a oferta entra aqui, ligada ao que foi ensinado. |

- **Exemplo em todo capítulo.** Conceito sem caso faz a pessoa sair. Sem exemplo real na marca, use um inventado e diga "imagine".
- **Uma chamada no fim.** No meio, no máximo uma menção curta à oferta, e só se couber no assunto.
- Os 3 ganchos são três aberturas de até 30 palavras.
- Parágrafos de até 600 caracteres, uma linha em branco entre eles: é ali que a geração do avatar pode ser dividida.

### A conferência
Escreva a copy, releia como quem clicou no título e responda às seis perguntas. "Não" numa delas é motivo para reescrever antes de mostrar. A etapa não fecha sem as respostas, e o `maquina.py` confere se o trecho citado existe mesmo na copy.

| Item | Pergunta |
|---|---|
| promessa | O vídeo entrega exatamente o que o título promete? |
| credibilidade | No primeiro meio minuto, uma frase diz por que ouvir você? Só com fato que está na marca. |
| caminho | Um capítulo leva ao outro, ou são dicas soltas que daria para embaralhar? |
| suspense | Cada capítulo abre com o problema, e a resposta vem depois? |
| enrolação | Todo parágrafo faz falta? Tirou o que podia sair sem mudar nada? |
| fim | Acaba sem resumo e sem "é isso, pessoal"? |

Duas seções a mais no `02-copy.md`, logo depois de "Chamada para ação":

```markdown
## Títulos e capa
- <título de até 60 caracteres>. Capa: <até 4 palavras, que completam o título em vez de repetir> (recomendo: <por quê>)
- <título>. Capa: <…>
- <título>. Capa: <…>

## Capítulos
- <nome do capítulo>: <o que a pessoa aprende nele>
```

E uma no fim do arquivo, com os seis itens nesta forma:

```markdown
## Conferência
- promessa: sim, "<trecho da copy que cumpre o título>"
- credibilidade: sim, "<trecho>"
- caminho: sim, "<a frase que puxa de um capítulo para o outro>"
- suspense: sim, "<a abertura de um capítulo>"
- enrolação: não, <o que ficou e por que ficou>
- fim: sim, "<a última frase>"
```

Copy colada pelo dono não se reescreve: responda a conferência com honestidade e leve cada "não" para "Para o dono decidir".

O título promete só o que o vídeo entrega. Número, prazo e resultado seguem a regra da copy: sem fonte, `[CONFIRMAR: …]`.

## Roteiro
- A tabela ganha a coluna **Capítulo**.
- Nunca mais de 20 s com a mesma imagem. Alterne rosto, cena em tela cheia e rosto com destaque ao lado.
- Cada capítulo abre com o nome dele na tela por uns 2 s.
- O que for passo a passo aparece escrito e vai se acumulando na tela.

## Avatar
Quase sempre passa de uma geração: siga "Fala com mais de 4.800 caracteres" em `agentes/operador-heygen.md`. Avatar gravado deitado já está no formato certo.

## Edição
Siga o caminho 16:9 do estúdio (`edicao-video` e Palco 3D). Grave e confira **um capítulo por vez**: um erro no fim não obriga a refazer tudo. Na emenda entre duas partes do avatar, cubra com uma cena ou mude o enquadramento: o corpo dá um pequeno salto ali.

## Capa
Siga `agentes/capa.md` depois do vídeo pronto. A etapa `revisao` não fecha sem `capa.jpg`.

## Revisão e publicação
Além da revisão normal, escreva `producoes/<id>/07-youtube.md`, pronto para colar. A etapa não fecha sem ele.

```markdown
## Título
<o recomendado; as outras duas opções embaixo>

## Descrição
<2 linhas que repetem a promessa com a palavra que a pessoa buscaria: só elas aparecem antes do "mais". Depois, um parágrafo e a chamada com o link: use `links.youtube` do `status --json`, que marca os cliques deste vídeo. Vazio lá: [CONFIRMAR: link]>

## Capítulos
00:00 <nome>
01:12 <nome>

## Capa
"<texto da capa>". Arquivo: capa.jpg

## Primeiro comentário
<pergunta que puxa resposta, ou a chamada>
```

Voltou da edição por ajuste do dono? Refaça os tempos dos capítulos: eles podem ter mudado.

Tire os tempos dos capítulos do vídeo pronto, pela transcrição, nunca do roteiro. O YouTube só mostra capítulos se o primeiro for 00:00, houver pelo menos 3, em ordem, e cada um durar 10 s ou mais.

## Depois de pronto
O dono pode pedir os cortes em pé na página do vídeo: `/cortes <id>`.
