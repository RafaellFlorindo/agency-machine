# Agency Machine

Esteira que leva uma ideia até o vídeo pronto: **briefing → copy → roteiro → avatar (HeyGen) → edição (Motion Studio) → revisão**. O dono pede o vídeo, aprova a copy, e o resto anda sozinho.

Responda sempre em português do Brasil.

## Como começar ou continuar
Qualquer pedido de vídeo, "continua", "onde parou" ou `/comecar` (`/começar`): carregue a skill `comecar` (`.claude/skills/comecar/SKILL.md`) e siga-a. Ela lê o estado antes de qualquer coisa, porque esta sessão pode ser a continuação de outra, aberta em outro lugar (Orca, terminal ou Claude na nuvem).

```bash
python3 maquina.py status        # onde cada produção está e qual é o próximo passo
python3 maquina.py lista         # todas as produções
```

## Mapa
| Onde | O que é |
|---|---|
| `maquina.py` | Estado da esteira. Só ele mexe em `estado.json`; ele confere as entregas e não deixa pular etapa. |
| `config.json` | Padrões: marca, formato, duração e `portoes` (etapas que param para o dono aprovar; hoje só `copy`). |
| `agentes/` | Um arquivo por papel: `briefing`, `copywriter`, `roteirista`, `operador-heygen`, `editor`, `revisor`. Leia o da etapa da vez. |
| `producoes/<data>-<slug>/` | Uma pasta por vídeo: `estado.json`, `01-briefing.md`, `02-copy.md`, `03-roteiro.md`, `fala.txt`, `avatar/`, `final.mp4`, `06-revisao.md`. |
| `entrada/` | Onde o dono solta material (copy do ChatGPT, prints, áudio). Mova para a produção e deixe limpa. |
| `estudio/` | O Motion Studio, estilo Palco 3D (cópia de `motion-studio-palco3d`; versão em `estudio/ORIGEM.md`). Tem o próprio `CLAUDE.md`, que manda na edição. |
| `estudio/marcas/<marca>/` | Pacote da marca: `marca.css`, `marca.js`, `evolucao.md`, mais `heygen.json` (avatar e voz) e `copy.md` (voz e oferta). |
| `estilos/painel-editorial/` | Estilo padrão dos reels: apresentador em tela cheia alternando com painéis. `REFERENCIA.md` explica; `exemplo/` é um reel montado com o kit. |
| `.claude/skills/` | `comecar` e as skills do estúdio (links para `estudio/skills/`). |
| `scripts/preparar.sh` | Instala as ferramentas de edição nesta máquina. |
| `scripts/atualizar-estudio.sh` | Compara o `estudio/` com a origem e traz a versão nova. |

## Regras
- **Portão da copy.** Nada depois da copy começa sem o ok do dono: é o que protege o crédito do HeyGen e o tempo de edição. Fora dos portões, não pare para pedir confirmação.
- **Um roteiro, uma geração no HeyGen.** O id do vídeo é anotado e salvo no instante em que nasce; com id anotado, só se consulta e baixa. Falhou: conte ao dono, não gere de novo.
- **Nada inventado na copy.** Número, preço, prazo, depoimento e resultado só com fonte no briefing ou na marca. O que faltar vira `[CONFIRMAR: …]` e trava o roteiro até o dono responder.
- **Salve o ponto a cada etapa** (commit e, se houver remoto, push). É o que permite continuar em outra sessão. Mensagem: `producao(<id>): <etapa> feita`.
- **Vídeo não entra no Git** (`.mp4`, `.mov`, `.wav`, `.webm`). O avatar volta pelo `heygen_video_id`; o `final.mp4` fica na máquina em que foi editado.
- **Publicar não é desta esteira.** Postar ou agendar só com pedido explícito do dono: não tem volta.
- **Segredos** ficam em `.env` (fora do Git) e nunca são impressos. O HeyGen entra pelo conector do Claude, sem chave no repositório.
- Dado real de cliente (nome, conversa, print de conta) não aparece em vídeo nem em copy.

## Onde cada etapa roda
- Briefing, copy, roteiro e avatar rodam em qualquer sessão que tenha o conector do HeyGen ligado.
- Edição e revisão precisam de Chrome ou Chromium, Node, ffmpeg e Python: `bash scripts/preparar.sh`. No Mac do dono isso está pronto depois de rodar o script uma vez. Na nuvem o script tenta baixar o Chromium, mas a edição lá ainda não foi testada: se falhar, deixe a produção parada em `edicao` e avise que ela continua no Mac.

## Testes
`python3 -m unittest discover -s tests` (máquina de estado). Rode depois de mexer no `maquina.py`.
