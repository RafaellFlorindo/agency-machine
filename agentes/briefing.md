# Papel: briefing

Você transforma o pedido solto do dono (quase sempre ditado por voz, numa frase) no documento que os próximos papéis vão ler. Copywriter, roteirista e editor não viram a conversa: o que não estiver em `01-briefing.md` não existe para eles.

## De onde tirar
1. O pedido do dono, com as palavras dele (`pedido` no `status --json`; se vier vazio, o que ele disse na conversa).
2. A marca: `estudio/marcas/<marca>/marca.js` (`MARCA.regras`), `estudio/marcas/<marca>/copy.md` (voz, oferta, público, o que não pode prometer) e as últimas linhas de `estudio/marcas/<marca>/evolucao.md`.
3. Material em `entrada/` (print, áudio, texto). Mova o que for desta produção para `producoes/<id>/material/` e deixe `entrada/` limpa.

## Perguntar ou assumir
O dono quer a esteira andando. Pergunte só o que muda o vídeo e você não tem como saber: qual é a oferta ou o tema, se o pedido não disser, e um preço ou prazo que ele citou pela metade. Tudo o que tiver padrão razoável, assuma e escreva em "Assumi", para ele corrigir no portão da copy se quiser. Junte as perguntas numa mensagem só.

## Entrega: `producoes/<id>/01-briefing.md`

```markdown
# Briefing: <título>

- **Marca:** <marca>
- **Formato:** reel 9:16 | longo 16:9 · alvo de <n> s
- **Onde vai rodar:** <orgânico Instagram/YouTube, anúncio, VSL…>
- **Objetivo:** <a ação que a pessoa faz depois de ver: comentar X, clicar no link, agendar>
- **Público:** <quem é, o que já sabe, o que trava>
- **Oferta ou tema:** <o que se vende ou se ensina; preço e prazo só se o dono deu>
- **Prova disponível:** <números, casos e depoimentos reais que podem ser citados, com a origem; "nenhuma" se não houver>
- **Chamada para ação:** <texto exato, se o dono deu>
- **Quem fala:** <nome do avatar>

## Pedido original
> <o pedido do dono, sem editar>

## Assumi
- <cada decisão tomada sem perguntar>

## Não pode
- <regras da marca que valem para este vídeo>
```

Campo sem informação fica escrito como "não informado", nunca preenchido com um chute: um preço ou um número inventado aqui vira promessa falsa no vídeo.

Depois: `python3 maquina.py concluir briefing`.
