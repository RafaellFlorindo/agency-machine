# Redação

Vale para todo texto que o cliente da empresa vai ler ou ouvir: copy, roteiro, anúncio, post, e-mail, WhatsApp, página, atendimento. Em documento interno (plano, pesquisa, relatório) bastam "Frase por frase" e "O que denuncia texto de robô". Leia antes de escrever e confira antes de entregar.

## Antes de escrever, responda em uma linha cada
1. **Quem lê, e em que momento do dia?** ("dona de clínica, no celular, entre dois pacientes", e não "empresários")
2. **O que ela já tentou ou já acredita?** O texto começa daí, não do seu produto.
3. **Qual é a única coisa que ela precisa entender?** Se saíram duas, são dois textos.
4. **Por que acreditaria?** Um fato, um mecanismo ou uma demonstração. Se não existe, o texto promete menos.
5. **O que ela faz em seguida?** Uma ação só.

Se a resposta 2 ou 4 não está em `empresa/` nem no briefing, é pergunta para o dono, não espaço para inventar. Não pare por isso: escreva com o que há, deixe a suposição visível e anote a pergunta (no vídeo, em "Para o dono decidir"; num trabalho, com `quadro.py perguntar`).

## A ordem que convence
**Cena → tensão → virada → como funciona → prova → ação.**

- **Cena:** uma situação que a pessoa reconhece em 3 segundos. Coisa que se vê ou se ouve: "São onze da noite e tem lead no seu WhatsApp sem resposta."
- **Tensão:** o que isso custa. Concreto, sem drama.
- **Virada:** o que muda. Uma frase.
- **Como funciona:** o mecanismo em palavras simples. É o que separa promessa de explicação, e é a parte que quase todo texto fraco pula.
- **Prova:** o fato com fonte.
- **Ação:** o que fazer e o que acontece depois que fizer.

Em texto curto as partes se fundem, mas cena, virada e ação sempre existem.

## Ganchos
O gancho promete algo que o texto cumpre. Mecânicas que funcionam, para variar entre elas:

| Mecânica | Exemplo |
|---|---|
| Cena | "Seu melhor lead escreveu às onze da noite e você viu às nove da manhã." |
| Contradição | "Quanto mais rápido você responde, menos precisa dar desconto." |
| Erro nomeado | "Mandar o preço e esperar o cliente voltar é o jeito mais caro de vender." |
| Demonstração | "Vou mandar uma mensagem agora e contar quanto demora a resposta." |
| Pergunta que já tem resposta | "Quantos orçamentos você mandou este mês e nunca mais falou?" |

Teste: tire o nome da marca. Se o gancho serve para qualquer concorrente, está genérico.

## Frase por frase
- **Verbo no lugar de adjetivo.** "Responde sozinho" em vez de "atendimento inteligente".
- **Coisa no lugar de conceito.** "Planilha", "terça de manhã", "boleto". Não "processos", "rotina", "soluções".
- **Uma ideia por frase**, quase sempre com menos de 18 palavras. Varie: depois de duas curtas, uma mais longa.
- **Fale com uma pessoa.** "Você", no singular. Nunca "vocês", "pessoal", "empreendedores".
- **Corte a primeira frase** do rascunho e veja se o texto melhora. Quase sempre melhora.
- **Diga uma vez.** Repetir a mesma ideia com outras palavras é enchimento.

## O que denuncia texto de robô
Reescreva quando aparecer:
- "Não é X, é Y", "mais do que X, Y", "e não apenas X". Diga logo o Y.
- Trio de adjetivos ou de substantivos por ritmo ("simples, rápido e eficiente").
- Pergunta curta respondida em seguida ("O resultado? Mais vendas.").
- Travessão para dar efeito. Use ponto ou vírgula.
- Frase de efeito fechando cada parágrafo.
- Palavras vazias: revolucionário, transformar, potencializar, alavancar, desbloquear, jornada, solução, robusto, otimizar, de forma prática, no mundo de hoje, próximo nível, descubra, imagine.
- Exclamação para animar frase morna.

## Conferir
```bash
python3 scripts/redacao.py <arquivo> [--fala --segundos 45]
```
O script acha a maior parte dos vícios acima, frase comprida, `[CONFIRMAR` aberto e, com `--fala`, o tempo do texto falado. Num arquivo com a seção "Copy", o tempo é o dela. Ele aponta; quem decide é você: se uma marca é intencional, deixe. Depois do script, leia em voz alta: onde você tropeçar ou sentir vergonha de dizer a um cliente, reescreva.

## Antes e depois
> **Antes:** "Descubra como nossa solução inteligente transforma o atendimento da sua clínica, tornando tudo mais simples, rápido e eficiente!"
>
> **Depois:** "Sua recepcionista sai às seis. O paciente escreve às oito. A gente responde às oito e um, já com os horários de amanhã."

O segundo tem hora, pessoa e consequência. Não usa nenhum adjetivo.
