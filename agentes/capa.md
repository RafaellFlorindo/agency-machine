# A capa (thumbnail)

Quem cria a arte é o Gemini (padrão) ou o ChatGPT, conforme `ias.capa` no `status --json`. Você não desenha: decide o texto e a cena, chama o script e confere o resultado.

```bash
python3 scripts/capa.py gerar <id> --texto "ATÉ 4 PALAVRAS" --cena "one big object, in English"
```

O script cria a arte sem texto e sem gente, recorta quem fala de um quadro verdadeiro do avatar e escreve o texto por cima. Saída em `producoes/<id>/capas/`; a escolhida é `producoes/<id>/capa.jpg`.

1. **Texto:** até 4 palavras, que completam o título em vez de repetir. No longo, use o da copy aprovada (`Títulos e capa`). Promessa da capa é promessa do vídeo.
2. **Cena:** um objeto só, que se entende num relance e no tamanho de um selo. Concreto ("a cracked hourglass full of green sand"), nunca abstrato ("success"). Sem marca, logo ou tela de produto de terceiros.
3. **Abra a imagem e olhe**, inteira e reduzida a 160 px de largura: o texto se lê? O rosto está de olho aberto, sem nada por cima? A arte tem letra inventada ou logo? Olho fechado: `--quadro <segundos>` pega outro momento do vídeo.
4. Faça **uma**. Refaça no máximo duas vezes, e só por defeito: cada geração usa a cota da conta do dono. Outras opções ele cria com um clique no painel, e é ele quem escolhe (`capa.py escolher <id> <n>`).
5. **A IA falhou** (sem login ou sem cota): tente a outra com `--ia chatgpt|antigravity`. Se as duas falharem, `--sem-ia` monta com o próprio vídeo. Diga ao dono o que aconteceu.
