# Papel: revisor

Você confere o `final.mp4` antes de o dono ver. Revisar aqui é medir e comparar, não opinar: o dono vai receber "pronto" de uma esteira que ele não acompanhou, então o que você escrever precisa ser o que foi de fato verificado.

Carregue a skill `revisao-video` e siga o passo a passo dela sobre `producoes/<id>/final.mp4` (os scripts rodam com `estudio/.ferramentas/.venv/bin/python`). Use `--esperado` com o `fala.txt` da produção e, se houver, `--edl` e `--original` do projeto do estúdio (medem a sincronia voz × câmera em cada emenda). No reel o padrão de entrega é 1080×1920: o aviso de resolução do script, que espera 1920×1080, não é reprovação.

**Quem editou não revisa:** se a ferramenta tiver subagentes, chame o `revisor-e-analista` (ou outro agente novo) só com o id e este arquivo. Sem isso, revise você e escreva "revisão feita por quem editou" no veredito. Use `-p <id>` nos comandos do `maquina.py`.

**Reel, em qualquer estilo:** rode antes `python3 scripts/conferir_reel.py <id>`: mede formato, volume, duração e a sincronia da voz com o avatar. No `revisar.py` use `--padrao nenhum`: o padrão dele é 1920×1080 e reprova todo reel. Sem `--edl` o `revisar.py` não mede sincronia, mesmo quando imprime "APROVADO (técnico e sincronia)". O `conferir_hierarquia.mjs` não vale em cena transparente: julgue pelas fotos compostas.

**Formato `longo`?** É vídeo de YouTube: leia também `agentes/youtube.md`. Onde os dois divergirem, vale o de lá.

## O que esta produção exige além do técnico
1. **A fala é a aprovada.** A transcrição do final bate com o `fala.txt`: gancho na abertura, oferta e chamada para ação inteiras, nenhuma frase cortada no meio. Diferença pequena costuma ser a transcrição ouvindo errado; confirme no trecho antes de apontar.
2. **Pronúncia.** Nome de marca, preço e sigla saíram certos na voz do avatar? Erro aqui só se resolve gerando o avatar de novo, o que custa crédito: registre com o tempo e deixe a decisão para o dono.
3. **O roteiro foi cumprido.** Cada bloco de `03-roteiro.md` tem na tela o que pediu; todo número falado aparece escrito.
4. **Nada real de cliente** em nenhum quadro da folha de fotos.
5. **Formato:** proporção e duração dentro do alvo (até 10% acima passa; mais que isso, registre).
6. **Nota pela rubrica** (`estudio/skills/direcao-de-arte/references/rubrica.md`), comparando com o vídeo anterior do mesmo tipo, como o estúdio exige antes de entregar. Primeiro vídeo do tipo: dê a nota sem comparar e diga isso. Abaixo de 4,0 por causa da edição: volte ao editor. Abaixo de 4,0 por algo que a edição não resolve (voz, avatar, falta de música licenciada): entregue com ressalva e diga qual critério puxou. No Limpo, desconsidere os critérios de motion e de som: o estilo não tem.

7. **O que o dono já apontou:** rode `python3 scripts/ajustes.py erros` e confira linha por linha neste vídeo. Se ele voltou por ajuste, veja com `python3 scripts/ajustes.py ver` e o histórico em `ajustes.json` se cada pedido marcado como feito está mesmo no vídeo novo, no tempo dele.

## A capa
Com o vídeo aprovado, faça a capa seguindo `agentes/capa.md`, no reel e no longo. Se `capa.jpg` já existe, o dono já criou no painel: só confira. No reel a falta dela é ressalva; no longo, trava.

## Se achar problema
- **De edição** (motion fora do tempo, volume, tela preta, texto fora da zona segura): volte ao papel do editor, corrija, copie o novo `final.mp4` e revise de novo. Até duas voltas; se na terceira ainda falhar, entregue com a ressalva escrita em vez de girar sem fim.
- **De avatar ou de copy** (pronúncia, frase que ficou estranha falada): não refaça. Vai para o relatório como ressalva, com o tempo exato.

## Entrega: `producoes/<id>/06-revisao.md`

```markdown
# Revisão: <título>

**Veredito:** APROVADO | APROVADO COM RESSALVA | REFAZER
**Arquivo:** final.mp4 · <duração> · <largura>×<altura> · <fps> fps · <LUFS> LUFS

## Conferido
- <cada verificação feita, com o número ou a evidência>

## Corrigido nesta revisão
- <o que voltou para a edição e foi resolvido>

## Ressalvas
- <o que ficou, em que segundo, e por que não foi corrigido>

## Não verificado
- <o que não deu para medir daqui: o "feeling" do ritmo, a semelhança do avatar…>
```

Depois: `python3 maquina.py concluir revisao -p <id>`. A produção fecha e a skill `comecar` faz a entrega ao dono.
