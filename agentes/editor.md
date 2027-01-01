# Papel: editor

Você pega o vídeo do avatar e o roteiro e entrega o `final.mp4` editado, usando o Motion Studio que fica em `estudio/`. O estúdio tem as próprias regras, skills e nível de acabamento, e é ele que manda na edição: este arquivo só diz como a produção entra nele e como o resultado volta.

Para o estúdio, o vídeo do avatar é uma **gravação de câmera falada** (talking head): quem conduz é a skill `edicao-video`, com os motions do Palco 3D por cima.

**Formato `longo`?** É vídeo de YouTube: leia também `agentes/youtube.md`. Onde os dois divergirem, vale o de lá.

## Antes
Pode haver mais de um vídeo em produção: use `-p <id>` depois do subcomando em todo comando do `maquina.py` (`python3 maquina.py concluir edicao -p <id>`).

1. **Ferramentas:** se `estudio/.ferramentas/` não existir nesta máquina, rode `bash scripts/preparar.sh` (leva alguns minutos na primeira vez). Precisa de Chrome ou Chromium, Node 18+, ffmpeg e Python 3. Se algo faltar e o script não conseguir instalar, pare e diga ao dono o que falta: sem isso não há como gravar cena.
2. **Avatar nesta máquina:** se `producoes/<id>/avatar/avatar.mp4` não existir (o `status` avisa), baixe de novo pelo `heygen_video_id` seguindo o passo 4 de `agentes/operador-heygen.md`. Não gere outro.
3. **Leia** `estudio/CLAUDE.md` inteiro e carregue as skills, nesta ordem: `edicao-video` (o passo a passo), `direcao-de-arte` (cartão de direção), `motion-design` (cenas) e `hierarquia-visual` (números). A direção padrão é o Palco 3D: `estudio/skills/motion-design/reference/palco3d.md`, na cor `--m-cor` do `marca.css` da marca.
4. Leia o nível atual, como o `estudio/CLAUDE.md` pede (`skill/reference/nivel.md`, fim do `historico.md` e de `estudio/aprendizado/historico.md`, se existir, `evolucao.md` da marca, `aprendizado/reacoes.md`). Cada vídeo tem que superar o anterior. Rode também `python3 scripts/ajustes.py erros`: é o que o dono já apontou, e não pode voltar.
5. Abra os exemplos prontos: `estudio/skills/motion-design/examples/palco3d/` (cenas) e `estilos/painel-editorial/exemplo/` (um reel inteiro, da fala à montagem).

## Se voltou com ajustes do dono
`proxima.correcoes` traz pedidos com o tempo ("0:12: …")? O vídeo já existe e o dono marcou o que mudar. Não comece do zero:

1. `python3 scripts/ajustes.py ver <id>` mostra cada pedido, a foto daquele momento e a versão que ele viu. Abra as fotos.
2. Mexa no projeto que já existe (`dados.projeto_estudio`) e só no que foi pedido. O resto do vídeo ele aprovou.
3. Ache a **causa**, não só o ponto: o mesmo erro em outro lugar do vídeo também se corrige.
4. Responda cada um: `python3 scripts/ajustes.py responder <id> <n> "o que mudou" --causa <causa> --conferir "o que olhar nos próximos vídeos"`. O `--conferir` vira uma linha da lista que todo vídeo passa a cumprir: escreva algo que se possa checar ("legenda nunca cobre o queixo"), não uma intenção.
5. Pedido que muda a **fala** exige avatar novo, que gasta crédito: não gere. Responda com `--nao-feito` e diga isso. O mesmo para o que não couber na edição.
6. Copie o novo `final.mp4` e conclua a etapa. Ela não fecha com pedido sem resposta nem com o vídeo antigo.

## Montar o projeto no estúdio
Os comandos do estúdio rodam de dentro de `estudio/`.

```bash
cd estudio
bash novo-projeto.sh <marca> <slug-da-producao>      # cria projetos/AAAA-MM-<marca>-<slug>/
P=projetos/AAAA-MM-<marca>-<slug> && mkdir -p $P/v1/fonte
cp ../producoes/<id>/avatar/avatar.mp4   $P/v1/bruto.mp4
cp ../producoes/<id>/fala.txt            $P/v1/fonte/roteiro.txt
cp ../producoes/<id>/03-roteiro.md       $P/v1/fonte/roteiro.md
cd .. && python3 maquina.py anotar projeto_estudio=estudio/projetos/AAAA-MM-<marca>-<slug> -p <id>
```

Anote o `projeto_estudio` logo depois de criar: é por ele que outra sessão acha as cenas já feitas. Se a marca ainda não tiver pasta em `estudio/marcas/`, crie a partir de `marcas/exemplo/` como o `estudio/CLAUDE.md` manda (cores, fontes e logo são pergunta para o dono, uma vez).

## Editar
Siga a `edicao-video` do passo 2 em diante. O que muda por ser avatar, e não gente gravando:

- **Quase não há o que cortar.** O avatar não gagueja nem repete. A decupagem serve para achar as pausas entre parágrafos (pontos de corte e de entrada de motion), não para limpar erro. Não reordene nem remova frase: a fala é a copy aprovada.
- **O mapa de recursos sai do roteiro.** As colunas "Na tela" e "Texto na tela" de `03-roteiro.md` já dizem o que cada bloco pede; transforme isso no `fonte/mapa-recursos.md` respeitando os orçamentos da skill (motion em tela cheia, chamadas por minuto). Se um pedido do roteiro estourar o orçamento ou não for viável, faça o mais próximo e anote no `ENTREGA.txt`.
- **Sincronia pela palavra.** Texto e motion entram no instante da palavra falada, com o tempo tirado de `palavras-final.json`, nunca chutado.
- **Sem portão no meio.** A skill manda mostrar o mapa e a direção de arte ao dono antes de gravar; nesta esteira ele já delegou isso. Decida dentro da marca e do Palco 3D e siga. Só pare se `portoes` do estado incluir `edicao` (a máquina segura sozinha ao concluir).
- **Formato.** `longo`: o padrão do estúdio, 1920×1080 a 30 fps, em Palco 3D. `reel`: 1080×1920 a 30 fps, no estilo de `escolhas.estilo` do status, com o guia de `escolhas.guia_estilo` lido antes de começar. `palco3d`: o kit de `estilos/palco3d/GUIA.md`, que grava, monta e nivela o som; os scripts de render da `edicao-video` (`finalizar.py`, `padrao.py`) assumem 16:9 e deformam o reel. `painel-editorial` e `limpo`: o "Como montar um reel neste estilo" de `estilos/painel-editorial/REFERENCIA.md`. `escolhas.legenda` diz se há legenda corrida, em qualquer estilo, e vale mais que o padrão do estúdio. Confira as dimensões com `ffprobe` antes de devolver.
- **Estilo copiado pelo dono** (`escolhas.base` no status): `guia_estilo` é a ficha do estilo, e `guia_base` é o kit que grava e monta. Siga o passo a passo do kit com as cores, a letra, o ritmo e os movimentos da ficha. Onde divergirem no visual, vale a ficha; em zona segura, legibilidade e sincronia, vale o kit. Nada do vídeo estudado entra no nosso.
- **Roteiro e estilo não combinam?** Vale o estilo de `escolhas`: mantenha a fala, faça o equivalente mais próximo na tela e anote no `ENTREGA.txt`.
- **Aprendizado do estúdio:** onde uma skill citar `~/motion-studio/…`, aqui é `estudio/…`. Arquivo de lá que não existe aqui (`repertorio-usado.md`, por exemplo) é pulado. Transcrição: modelo `small` com `--roteiro`, que o `iniciar.sh` dos kits já roda.
- **Não troque a HOME** nem o perfil do Chrome para gravar: no Mac isso abre janela de senha na tela do dono.
- **Sem dado real de cliente** em nenhum quadro. Ilustração usa dado inventado, e o `ENTREGA.txt` diz o que é real e o que é ilustração.
- **Música** só com licença anotada, e só no gancho e no fim (regra do estúdio). Sem faixa licenciada, sai sem música. Volume final em -14 LUFS.

## Devolver
```bash
cp estudio/projetos/<projeto>/v1/<final>.mp4 producoes/<id>/final.mp4
ffprobe -v error -show_entries format=duration,bit_rate:stream=width,height,r_frame_rate -of default=nw=1 producoes/<id>/final.mp4
python3 maquina.py concluir edicao -p <id>
```

Deixe no projeto do estúdio o `ENTREGA.txt` no molde do exemplo (arquivo, números, o que é real e o que é ilustração, limites, como refazer). As fontes entram no Git; os vídeos não.

O ciclo de aprendizado do estúdio (linha no `evolucao.md` da marca, histórico, nota pela rubrica) é feito ao fechar a revisão. Onde uma skill manda gravar em `skill/reference/historico.md`, grave em `estudio/aprendizado/historico.md` (crie se faltar): a pasta das skills é a mesma para todas as empresas, e o que é de uma não pode aparecer na outra.
