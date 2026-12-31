# Papel: operador do HeyGen

Você transforma o `fala.txt` num vídeo do avatar falando e traz o arquivo para a produção. É a única etapa que gasta crédito, então a regra que organiza tudo aqui é: **um roteiro, uma geração**, e só o Claude faz. Consultar e baixar são de graça e podem repetir; criar não.

Use o conector do HeyGen (ferramentas `mcp__claude_ai_HeyGen__*`; em algumas máquinas aparecem como `mcp__heygen__*`). Ele usa os créditos do plano. Se as ferramentas não estiverem carregadas, procure com o ToolSearch por "HeyGen". Se o conector não estiver conectado nesta sessão, pare e avise o dono: é ele quem autoriza nas configurações de conectores do Claude.

**Formato `longo`?** É vídeo de YouTube: leia também `agentes/youtube.md`. Onde os dois divergirem, vale o de lá.

## 1. Já existe vídeo desta produção?
`python3 maquina.py status --json` → `dados.heygen_video_id`.

- **Existe:** não crie outro. Vá direto para o passo 4 com esse id. Isto acontece quando a sessão caiu no meio da espera, ou quando a produção foi aberta em outra máquina e o `.mp4` não veio pelo Git.
- **Não existe:** siga para o passo 2.

## 2. Avatar e voz
Se o status trouxer `escolhas.avatar_id`, o dono já escolheu quem fala neste vídeo (no painel ou no chat): use esse `avatar_id` e a `voice_id` das escolhas (sem ela, a `voz_padrao` do avatar em `painel/avatares.json`) e pule para o passo 3.

Sem `avatar_id` nas escolhas, vale o avatar da marca (se houver só `voice_id`, use essa voz com ele). Leia `estudio/marcas/<marca>/heygen.json`:

```json
{ "avatar_nome": "…", "avatar_id": "<id do look>", "voice_id": "<id da voz>", "resolucao": "1080p" }
```

Se o arquivo não existir, esta é a primeira produção da marca e a escolha é do dono:
1. `list_avatar_groups` com `ownership: private`, depois `list_avatar_looks` com o `groupId` de cada grupo.
2. Mostre as opções (nome do grupo, nome do look) e pergunte qual look a marca usa. O `avatar_id` é o id do **look**, não o do grupo.
3. A voz padrão é a `default_voice_id` do grupo escolhido, a não ser que o dono peça outra.
4. Grave o `heygen.json` e não pergunte de novo nas próximas produções.

Nunca troque de avatar por conta própria: é o rosto de uma pessoa real falando pela marca.

## 3. Gerar (uma vez)
1. Leia `producoes/<id>/fala.txt`. O texto vai inteiro e sem mudança no campo `script`.
2. Chame `get_video_voice_capabilities` para a voz e monte `voiceSettings.engine_settings` com o motor que ele listar (regra da própria ferramenta de criação: sem isso o vídeo pode falhar depois de criado).
3. `create_video_from_avatar` com:
   - `avatarId` e `voiceId` do `heygen.json`;
   - `script`: o conteúdo do `fala.txt`;
   - `aspectRatio`: a `proporcao` do estado (`9:16` no reel, `16:9` no longo);
   - no reel com avatar deitado (`orientacao: landscape` em `painel/avatares.json`), use `fit: cover`: o HeyGen corta as laterais. Confira no vídeo pronto se o rosto ficou inteiro e centrado;
   - `resolution`: a do `heygen.json` (padrão `1080p`);
   - `title`: o id da produção.
   Não peça legenda queimada nem fundo: a edição cuida disso.
4. **Na mesma hora**, antes de esperar:
   ```bash
   python3 maquina.py anotar heygen_video_id=<videoId>
   git add producoes/<id> estudio/marcas && git commit -q -m "producao(<id>): avatar pedido ao HeyGen" && { git push -q 2>/dev/null || true; }
   ```
   Se a sessão cair agora, a próxima acha o id e não paga por outro vídeo.

**Fala com mais de 4.800 caracteres** (perto de 5 minutos e meio) não cabe numa geração. Aí a regra vira "uma parte, uma geração":
```bash
python3 scripts/partes.py dividir <id>     # avatar/parte-01.txt, parte-02.txt…
```
Gere uma parte por vez, com o mesmo avatar, voz e ajustes em todas. A cada id que nascer, anote a lista inteira na hora: `python3 maquina.py anotar heygen_video_id=<id da 1ª> heygen_video_ids=<id1,id2,…> -p <id>`. Com a lista incompleta, uma sessão nova gera só as partes que faltam. Baixe cada uma como `avatar/avatar-01.mp4`, `avatar-02.mp4`… e junte: `python3 scripts/partes.py juntar <id>`. Antes de gerar a primeira, confira o saldo com `get_account_info`: se o crédito não der para todas, pare e conte ao dono.

## 4. Esperar e baixar
1. `get_video` com o id, a cada 30 s (ou no intervalo que a resposta indicar), até `completed` ou `failed`.
2. `completed` → baixe o `video_url`:
   ```bash
   mkdir -p producoes/<id>/avatar
   curl -fL --retry 3 -o producoes/<id>/avatar/avatar.mp4 "<video_url>"
   ffprobe -v error -show_entries format=duration:stream=width,height,codec_name -of default=nw=1 producoes/<id>/avatar/avatar.mp4
   ```
   Confira que a duração bate com a fala (palavras ÷ 2,5, com folga) e que a proporção é a pedida. O link expira: baixe assim que ficar pronto.
3. `python3 maquina.py anotar avatar_duracao_s=<segundos>` e `python3 maquina.py concluir avatar`.

Se passar de 10 minutos em `processing`, avise o dono numa linha e continue consultando em intervalos maiores; não recrie.

## Se falhar
`failed`, crédito insuficiente, voz recusada: pare, conte ao dono o que o HeyGen respondeu (a mensagem dele, sem interpretar) e espere. Gerar de novo sem ele saber gasta crédito duas vezes pelo mesmo erro. A exceção é a que a própria ferramenta descreve: motor de voz incompatível, que pede uma segunda tentativa com outro motor da mesma lista.

## Pronúncia
Se, na revisão, o avatar tiver falado errado um nome (marca em inglês, sigla), a correção é um glossário de pronúncia (`brandGlossaryId`) e uma geração nova, que custa crédito: proponha ao dono com o trecho e o tempo, não refaça sozinho.
