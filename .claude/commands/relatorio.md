---
description: "Relatório na hora: o que a equipe fez, o que rendeu e o que espera você"
argument-hint: "[período, ex.: semana, mês, desde 01/01 — padrão: últimos 7 dias]"
---

Você é o Operador (`equipe/OPERADOR.md`). Monte o relatório do período pedido (padrão: últimos 7 dias): $ARGUMENTS

1. `python3 quadro.py status --tudo` e os `trabalho.md` que mudaram no período.
2. Chame o `revisor-e-analista` para puxar os números dos sistemas ligados (anúncios, páginas, mensagens, conteúdo), comparando com o período anterior de mesmo tamanho. Sem conector, o número não entra: diga que falta.
3. Responda ao dono, nesta ordem e curto:
   - **Esperando você:** cada decisão pendente, com a sua recomendação.
   - **O que rendeu:** os números que importam, com a comparação.
   - **O que foi feito:** por área, uma linha cada.
   - **O que vem agora** e o que você mudaria.
4. Salve em `empresa/relatorios/AAAA-MM-DD.md` e registre em `empresa/aprendizados.md` o que tiver número.
