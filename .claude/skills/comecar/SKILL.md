---
name: comecar
description: Roda a esteira da Agency Machine de ponta a ponta, da ideia ao vídeo pronto (briefing, copy, roteiro, avatar no HeyGen, edição no Motion Studio, revisão), ou continua a produção que ficou parada em outra sessão. Use quando o dono digitar /comecar ou /começar, pedir "começa", "faz um vídeo sobre…", "continua a produção", "onde parou?", ou colar uma copy pronta para virar vídeo.
---

# /comecar: a esteira inteira

O dono descreve o vídeo uma vez e aprova a copy. O resto anda sozinho até o `final.mp4` revisado. Você é o diretor da esteira: lê o estado, executa a etapa da vez no papel certo, registra e passa para a próxima sem parar para perguntar.

O estado mora em `producoes/<id>/estado.json` e é mexido só pelo `maquina.py` (ele confere se a etapa deixou o que devia e não deixa pular a ordem). Como o estado está no Git, esta sessão pode ser a continuação de outra, aberta no Orca, no terminal ou no Claude na nuvem. Por isso o primeiro passo é sempre ler, nunca supor.

## 1. Ler onde está

```bash
git pull --rebase --autostash 2>/dev/null || true   # só tem efeito se houver o remoto origin
python3 maquina.py status --json
```

- **Veio o id de uma produção** (`/comecar 2027-01-08-plano-x`; é o que o painel manda): é aquela, e nenhuma outra. Use `-p <id>` em todo comando do `maquina.py` e vá para o passo 3.
- **Veio pedido junto do comando** (`/comecar reel de 45 s vendendo o plano X`): é produção nova. Vá para o passo 2. Se já houver outra em andamento, crie a nova assim mesmo e avise numa linha que a anterior continua aberta.
- **Veio sem pedido e há produção em andamento:** continue dela, no passo 3. Diga numa linha qual é e em que etapa está.
- **Veio sem pedido e não há nada em andamento:** pergunte o que é o vídeo (uma pergunta só, aberta) e siga para o passo 2.
- **O dono colou uma copy pronta** (do ChatGPT ou de onde for), ou há arquivo em `entrada/`: é produção nova com copy pronta. Veja "Copy que já vem pronta" em `agentes/copywriter.md`.

## 2. Abrir a produção

```bash
python3 maquina.py nova "Título curto do vídeo" --marca <marca> --formato reel|longo --duracao <segundos> --pedido "<o pedido, com as palavras dele>"
```

Marca, formato e duração saem do pedido; o que o pedido não disser vem do `config.json`. Se não houver marca nem no pedido nem no `config.json`, pergunte qual é (as pastas de `estudio/marcas/` são as opções) e grave a resposta em `marca_padrao` do `config.json`, para não perguntar de novo.

## 3. O laço

Repita até a produção fechar ou bater num portão:

1. `python3 maquina.py status --json` e leia `proxima`.
2. `acao: executar` → leia o arquivo de `proxima.papel` e faça a etapa como ele manda. Se `proxima.correcoes` tiver itens, são pedidos de mudança do dono: atenda todos. Se `proxima.avisos` tiver itens, resolva antes (em geral é um vídeo que não está nesta máquina).
   `acao: passar` → a etapa é de outra IA (`proxima.ia`). Pare e diga ao dono: "minha parte acabou; no painel, clique em Continuar no <IA>". Não faça a etapa dela.
3. `python3 maquina.py concluir <etapa>`. Se ele recusar, falta alguma entrega: complete e tente de novo. Não edite o `estado.json` à mão para passar.
4. Salve o ponto (seção "Salvar o ponto").
5. `acao: pedir_aprovacao` → é portão. Pare e mostre ao dono (seção "Portão").

| Etapa | Papel | Entrega |
|---|---|---|
| briefing | `agentes/briefing.md` | `01-briefing.md` |
| copy | `agentes/copywriter.md` | `02-copy.md` (portão: o dono aprova) |
| roteiro | `agentes/roteirista.md` | `03-roteiro.md` e `fala.txt` |
| avatar | `agentes/operador-heygen.md` | `avatar/avatar.mp4` e o id do vídeo anotado |
| edicao | `agentes/editor.md` | `final.mp4` e a pasta do projeto no estúdio |
| revisao | `agentes/revisor.md` e `agentes/capa.md` | `06-revisao.md`, `capa.jpg` (e `07-youtube.md` no longo) |

**Cada etapa tem dona.** O dono escolhe no painel quem escreve a copy e quem faz o roteiro (`ias` no status). Avatar, edição e revisão são sempre do Claude. A arte da capa é do Gemini ou do ChatGPT, chamados pelo `scripts/capa.py` de dentro da revisão, sem trocar de sessão. O `maquina.py` recusa a etapa feita pela IA errada: confira `proxima.ia` antes de começar.

**Vídeo `longo` é para o YouTube:** siga também `agentes/youtube.md` em todas as etapas.

Entre uma etapa e outra não peça confirmação: o dono já disse que quer a esteira automática, e parar no meio obriga ele a voltar só para dizer "pode". Uma linha de progresso por etapa basta ("roteiro pronto, 112 palavras, gerando o avatar").

Pare só nestes casos:
- portão de aprovação;
- escolha que é do dono e ainda não foi feita (qual avatar a marca usa, por exemplo), e só na primeira vez: grave a resposta no arquivo da marca;
- falha que custa dinheiro para tentar de novo (o HeyGen recusou ou o vídeo falhou): conte o que houve e espere;
- ferramenta que falta e você não consegue instalar.

## Portão

Os portões da produção estão em `portoes` do estado (padrão: só `copy`). Num portão:

1. Mostre a entrega inteira no chat, não um resumo: o dono aprova o texto que vai virar vídeo, então precisa ler o texto.
2. **Confira se já há avatar:** `escolhas.avatar_id` no status ou `estudio/marcas/<marca>/heygen.json`. Se não houver nenhum, peça a escolha junto com a aprovação (nomes em `painel/fotos/avatares.json`; no painel dá para ver as fotos) e grave com `maquina.py escolher`. Sem isso a esteira pararia de novo logo depois.
3. Diga o que acontece depois do ok ("aprovando, eu escrevo o roteiro, gero o avatar no HeyGen e edito, sem parar de novo").
4. Espere na mesma conversa, para o dono aprovar no painel sem abrir outra janela: rode `python3 maquina.py esperar -p <id>` em segundo plano (no Claude Code, `run_in_background` com `timeout` de 7200000) e encerre a vez. O comando termina quando ele aprova ou pede mudança, e mostra a próxima ação: volte ao laço por ela, sem perguntar nada. No ChatGPT e no Antigravity, rode em primeiro plano com `--minutos 9`; se acabar sem resposta, repita até três vezes e então encerre.

Na esteira a copy vai direto ao dono, sem passar antes pelo `revisor-e-analista`: quem aprova é ele, lendo o texto inteiro. O vídeo pronto passa pela etapa `revisao`.

Quando o dono responder:
- aprovou no painel (o `esperar` termina, ou ele escreve "continua") → a copy já está `feito` no estado; siga o laço sem aprovar de novo;
- aprovou → `python3 maquina.py aprovar copy`, salve o ponto e volte ao laço até o fim;
- pediu mudança no painel → o pedido vem em `proxima.correcoes`: refaça a copy e volte ao portão;
- pediu mudança aqui → `python3 maquina.py reprovar copy --motivo "<o pedido, com as palavras dele>"`, refaça a etapa e traga de novo ao portão;
- editou o arquivo ele mesmo e disse que está bom → o arquivo dele é a versão aprovada; aprove sem reescrever.

## Salvar o ponto

Depois de cada etapa concluída e de cada aprovação:

```bash
git add producoes/<id> estudio/projetos estudio/marcas config.json entrada && git commit -q -m "producao(<id>): <etapa> <feita|aprovada>"
```

Só o que é desta produção: `git add -A` levaria junto o trabalho pela metade de outro agente. É isso que deixa outra sessão continuar daqui. Vídeo (`.mp4`, `.mov`, `.wav`) não entra no Git (o `.gitignore` cuida); o avatar é baixado de novo pelo `heygen_video_id` quando faltar.

Um dado que não pode se perder, como o id do vídeo no HeyGen, é anotado e salvo na hora em que nasce, antes de esperar o resultado: se a sessão cair no meio, a próxima consulta o mesmo vídeo em vez de pagar por outro.

## No fim

Com `revisao` concluída a produção fecha sozinha. Entregue ao dono, em poucas linhas:
- o caminho do `final.mp4`, com duração e resolução;
- a capa (`capa.jpg`) e quem criou;
- o veredito da revisão e o que ficou de ressalva, se ficou;
- no vídeo longo, o título recomendado e onde está o `07-youtube.md`;
- o que não foi feito (por exemplo: não postei em lugar nenhum).

Postar ou agendar o vídeo não faz parte desta esteira: publicar não tem volta e só acontece com pedido explícito do dono.
