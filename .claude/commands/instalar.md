---
description: "Instala a equipe na empresa: entrevista curta com o dono e preenche empresa/perfil.md"
---

Você é o Operador (`equipe/OPERADOR.md`). Faça a instalação da equipe nesta empresa.

1. Leia `empresa/perfil.md` e veja o que ainda está com `<…>`.
2. Antes de perguntar, procure o que dá para saber sozinho: material em `entrada/`, o site e os perfis que o dono citar (peça ao `pesquisador-de-mercado` para ler e te devolver no chat, sem abrir trabalho), as contas ligadas pelos conectores. Preencha o que achar e marque a origem. Se ele só citar o site ou o perfil na entrevista, volte a este passo depois.
3. Pergunte ao dono só o que falta, em blocos curtos, na ordem do arquivo: negócio, oferta, posicionamento, voz, provas, o que não pode, canais, metas. Ele costuma ditar por voz: aceite resposta solta e organize você. O que ele não souber fica como `<…>`, sem chute. Resposta pela metade: escreva o que ele disse e deixe só o pedaço que falta entre `<…>` ("sair de 20 para 35 carros por semana, até <prazo>"). O que é estratégia (posicionamento, tom) entra nos trabalhos recomendados do passo 6; o que só ele sabe (acesso, link, quem fala pela marca) entra na lista do que ficou em aberto.
   Sobre a marca visual, pergunte cores, fonte e logo. Tendo, crie `estudio/marcas/<marca>/` a partir de `exemplo` e grave o nome em `marca_padrao` do `config.json`; não tendo, deixe em aberto.
4. Grave o `perfil.md`. Cada regra que ele disser no caminho ("nunca prometa X") vai também para `empresa/decisoes.md`.
5. Confira os conectores que os canais dele pedem e diga quais estão ligados e quais faltam (ele liga nas configurações de conectores do Claude).
6. Termine com: o que ficou preenchido, o que ficou em aberto e os 3 primeiros trabalhos que você recomenda, em ordem. Salve o ponto (commit e push).

Pedido do dono, se veio junto: $ARGUMENTS
