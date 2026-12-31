# Agency Machine

Da ideia ao vídeo pronto, com uma aprovação só: **briefing → copy → roteiro → avatar (HeyGen) → edição (Motion Studio) → revisão**.

## Usar
Abra a pasta no Claude Code (Orca, terminal ou nuvem) e digite:

```
/comecar reel de 45 s sobre <o que é o vídeo>
```

O Claude escreve a copy e para para você aprovar. Com o seu ok, ele escreve o roteiro, gera o avatar no HeyGen, baixa, edita no Motion Studio, revisa e entrega o `final.mp4` em `producoes/<data>-<nome>/`.

- `/comecar` sem nada: continua a produção que ficou parada, de onde parou, em qualquer máquina.
- Colar uma copy pronta (do ChatGPT, por exemplo): ela vira a copy da produção, sem reescrita.
- `python3 maquina.py status`: onde cada produção está.

## Antes da primeira vez
1. `bash scripts/preparar.sh` (instala as ferramentas de edição; precisa de Chrome, Node, ffmpeg e Python).
2. Conector do HeyGen ligado no Claude.
3. Na primeira produção de cada marca o Claude pergunta qual avatar usar e guarda em `estudio/marcas/<marca>/heygen.json`.
4. Opcional, e melhora muito a copy: preencha `estudio/marcas/<marca>/copy.md` (modelo em `estudio/marcas/exemplo/copy.md`) e cole o seu prompt do ChatGPT em `agentes/copywriter.md`.

## Ajustar
- `config.json`: marca, formato e duração padrão; `portoes` são as etapas que param para você aprovar (`["copy"]`; acrescente `"roteiro"` ou `"edicao"` se quiser ver antes de seguir).
- `agentes/`: as instruções de cada papel.
- `estilos/painel-editorial/`: o estilo dos reels (apresentador + painéis). Veja `exemplo/exemplo-final.mp4` depois de montar, ou leia `REFERENCIA.md`.
- `estudio/`: o Motion Studio. Versão e origem em `estudio/ORIGEM.md`; `bash scripts/atualizar-estudio.sh` compara com a origem.

Regras e mapa completo: `CLAUDE.md`.
