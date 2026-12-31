# Agency Machine

Este arquivo é a entrada para o ChatGPT (Codex) e o Antigravity. O Claude entra pelo `CLAUDE.md`. O projeto é o mesmo para os três: **leia `CLAUDE.md` inteiro agora, depois `equipe/OPERADOR.md` e `equipe/PROTOCOLO.md`, e aja por eles.** Responda sempre em português do Brasil.

Onde aqueles arquivos falam "Claude", leia "você". O resto muda pouco:

| Lá diz | Você faz |
|---|---|
| `/comecar`, `/instalar`, `/relatorio`, `/avatares` | Lê e segue `.claude/skills/comecar/SKILL.md` ou `.claude/commands/<nome>.md`. |
| "carregue a skill X" | Lê `.claude/skills/X/SKILL.md` e os arquivos que ela citar (também está em `.agents/skills/`). |
| "chame o agente X" | Usa o seu subagente de mesmo nome (`.codex/agents/` ou `.agents/agents/`). Se não der para usar subagente, leia `.claude/agents/X.md` e faça você o papel, um de cada vez. |
| ferramentas `mcp__claude_ai_HeyGen__*` | As ferramentas do servidor MCP `heygen`, com os mesmos nomes no fim. Não apareceram? Peça ao dono para clicar em "Ligar HeyGen" no painel (ou `bash scripts/ia.sh heygen chatgpt` / `antigravity`) e não siga por outro caminho. |
| ToolSearch, conectores do claude.ai | Não existem aqui. Conector que faltar: faça o que dá e diga qual falta. |

O que não muda, por mais que a sua ferramenta permita: a copy só é aprovada pelo dono, um roteiro gera um vídeo só no HeyGen, nada é publicado sem pedido, e o estado se mexe pelo `maquina.py` e pelo `quadro.py`. Outra IA pode ter começado o trabalho que você vai continuar: leia o estado antes.
