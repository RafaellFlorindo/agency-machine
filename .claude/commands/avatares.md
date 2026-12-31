---
description: "Atualiza no painel a lista de avatares e vozes do HeyGen"
---

1. Chame, no conector do HeyGen, `list_avatar_looks` com `ownership: private` e `limit: 50`, e `list_voices` com `type: private` e `limit: 50`. Nenhuma das duas gasta crédito.
2. Rode `python3 painel/avatares.py --da-sessao`: ele lê as respostas na própria conversa e baixa fotos e amostras de voz. Não copie os links à mão. (No Antigravity as conversas não são legíveis: grave as duas respostas, como vieram, num arquivo temporário `{"avatares": {...}, "vozes": {...}}` e passe o caminho dele no lugar de `--da-sessao`.)
3. Diga quantos avatares e vozes entraram e se algum ficou de fora por ainda estar em processamento no HeyGen.
