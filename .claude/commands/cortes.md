---
description: "Acha no vídeo longo os trechos que funcionam sozinhos e entrega cada um em pé, com título e legenda"
---

Você tira cortes de um vídeo longo pronto. $ARGUMENTS traz o id da produção. Sem id, use a última produção `longo` concluída (`python3 maquina.py lista`).

1. **Leia a fala inteira:** `python3 scripts/cortes.py ouvir <id>`. Cada linha é uma frase com o começo e o fim em segundos. Na primeira vez ele ouve o vídeo nesta máquina e leva alguns minutos.
2. **Escolha.** Todo trecho precisa de "sim" nas cinco:
   - A primeira frase prende sozinha e diz o que está em jogo?
   - Traz uma cena, um passo concreto, um número com fonte ou uma ideia que contraria o comum? Conceito solto não entra.
   - Quem nunca viu o vídeo entende? Nada de "como eu falei" nem "esse segundo ponto".
   - Termina numa frase que fecha a ideia?
   - Tem de 30 a 90 segundos sem esticar?

   **Não há número certo.** Saem os que passam: pode ser um, cinco ou nenhum. Se nenhum passar, diga isso ao dono e pare.
3. **Pode mudar a ordem** quando a frase mais forte está no meio: até 4 partes por corte. O sentido tem que ser o mesmo do vídeo. Nunca junte pedaços para a pessoa dizer algo que ela não disse.
4. **Escreva `producoes/<id>/cortes/cortes.json`**, do mais forte para o mais fraco:

```json
[{"titulo": "nome curto, para o dono reconhecer", "topo": "o texto no alto, até 60 letras: completa a fala, sem repetir",
  "motivo": "por que esse trecho funciona sozinho, em uma frase", "quadro": "inteiro",
  "partes": [[132.4, 151.9], [98.0, 117.2]], "post": "a legenda do post, pronta para colar"}]
```

   - `quadro`: `inteiro` mostra o vídeo todo sobre o fundo desfocado, e serve sempre. `rosto` corta no centro e enche a tela: só quando o trecho é a pessoa no meio do quadro, sem texto nem cena dos lados.
   - `topo` e `post` seguem `equipe/REDACAO.md`. Número só o que o vídeo diz.
5. `python3 scripts/cortes.py conferir <id>` e acerte o que ele apontar. Depois `python3 scripts/cortes.py montar <id>` (refazer um só: `--so 2`).
6. **Olhe antes de entregar:** tire uma foto do começo, do meio e do fim de cada corte (`ffmpeg -ss <s> -i … -frames:v 1`). O texto do alto cobre algo? A legenda se lê? Em `rosto`, a pessoa está inteira? Onde a fala conferiu em menos de 85%, ouça as emendas.
7. Diga ao dono quantos saíram e por quê, em até cinco linhas. Eles aparecem no painel, na página do vídeo. Não publique.
