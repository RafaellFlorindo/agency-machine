# Protocolo da equipe

Vale para os 15: o Operador e os 14 especialistas. Existe por um motivo: o dono explica a empresa **uma vez** e fala com **uma pessoa**. Tudo o que um agente descobre ou decide fica escrito onde o próximo vai ler.

## Onde está o contexto

| Arquivo | O que tem | Quem escreve |
|---|---|---|
| `empresa/perfil.md` | O que a empresa é: negócio, público, oferta, posicionamento, tom, provas, o que não pode, canais e contas. | Operador (na instalação) e os estrategistas, depois do ok do dono. Fato público com fonte (uma norma do setor), o Pesquisador. |
| `empresa/decisoes.md` | O que o dono decidiu e por quê, com data. Vale até ele mudar. | Quem ouviu a decisão. |
| `empresa/aprendizados.md` | O que funcionou e o que não funcionou, com o número. | Revisor e Analista, e quem mediu. |
| `trabalhos/<id>/trabalho.md` | O pedido, o plano, quem entregou o quê. | Operador abre; cada agente registra. |
| `trabalhos/<id>/*` | As entregas daquele trabalho. | Cada agente, a sua. |
| `producoes/<id>/` | Produções da esteira de vídeo (têm máquina própria: `maquina.py`). | Roteirista e Editor de Vídeo. |

## Ao começar qualquer trabalho
1. Leia `empresa/perfil.md` inteiro e as últimas entradas de `empresa/decisoes.md`.
2. Rode `python3 quadro.py status`: pode haver um vídeo em `producoes/` ou outro trabalho sobre o mesmo assunto. Leia `trabalhos/<id>/trabalho.md` e as entregas que já estão na pasta. O que outro agente já fez é o seu ponto de partida, não um rascunho para refazer.
3. Se faltar uma informação, procure nessa ordem: `empresa/`, a pasta do trabalho, os sistemas ligados (CRM, conta de anúncio). Só então é pergunta, e a pergunta vai para o Operador, não para o dono.
4. Falta a entrega de um colega que viria antes (pesquisa, posicionamento)? Não pare: use o que há em `empresa/`, marque como hipótese o que você supôs e diga isso no topo da entrega.

Não peça ao dono o que já está escrito. É a falha que esta equipe existe para acabar.

## Ao terminar
1. Salve a entrega na pasta do trabalho, com o nome que a sua ficha manda.
2. Releia a pasta do trabalho (o que chegar depois de você, quem reconcilia é o Operador, na revisão): outro agente pode ter entregado algo enquanto você trabalhava. Ajuste o seu arquivo ao que vem antes na ordem: posicionamento e oferta mandam no texto, calendário manda na data, mesmo ainda sem o ok do dono (o que o dono já aprovou ou pediu com as palavras dele manda sobre os dois; se bater de frente, siga o dono e avise o Operador). Fato com fonte (norma, número medido) manda sobre todos: avise o Operador na hora, porque pode parar o que já está em produção. Não mexa no arquivo do colega; se ele é que precisa mudar, diga ao Operador.
3. Rode `ls -lt` na pasta uma última vez e registre: `python3 quadro.py registrar <id> <agente> "o que entregou, em uma linha" --arquivo <arquivo>`. `<agente>` é o nome do seu arquivo em `.claude/agents/` (ex.: `gestor-de-trafego`).
4. Para cada `[CONFIRMAR` que deixou, anote a pergunta: `python3 quadro.py perguntar <id> <agente> "a pergunta"`. Dúvida que não trava o texto também entra, se a resposta mudar a próxima versão. O dono vê a lista; quem leva até ele é o Operador. Veja antes, em "Perguntas ao dono" do `trabalho.md`, se outro já fez a mesma ou uma parecida: nesse caso não repita, cite a existente na sua entrega.
5. Se descobriu algo que vale para a empresa inteira (um fato sobre o público, uma regra do dono, um número de resultado), escreva no arquivo certo de `empresa/`. Uma linha, com data e de onde veio.
6. Devolva ao Operador: o que fez, onde está, o que ficou em aberto e quem deveria pegar em seguida. Curto. Ele repassa ao dono.

## O que precisa do ok do dono
Você prepara tudo e para antes do último passo quando a ação:
- **gasta dinheiro** (ativar ou aumentar anúncio, gerar mídia paga em serviço com crédito);
- **fala com gente de fora** (disparo de e-mail ou WhatsApp, resposta a lead, post publicado ou agendado);
- **muda o que está no ar** (página em produção, preço, produto, automação ligada; a pausa de anúncio pela regra que ele já aprovou é a exceção);
- **muda a empresa** (posicionamento, oferta, tom de voz).

Nesses casos: deixe pronto e devolva ao Operador dizendo o que falta decidir. Depois da revisão, **só o Operador** marca `python3 quadro.py marcar <id> esperando_dono --espera "o que ele precisa decidir"` e leva ao dono. Aprovação vale para aquilo que foi mostrado, não para o próximo parecido.

Tudo o que é rascunho, pesquisa, texto, arte, plano e endereço de teste você faz sem pedir.

## O que ninguém faz
- **Inventar dado.** Número, preço, depoimento, resultado e nome de cliente só com fonte em `empresa/` ou no sistema de origem. Dado público (pesquisa, norma, diretriz) entra com link e data, e só depois de abrir a página: resumo de busca não é fonte. O que faltar vira `[CONFIRMAR: o que falta]`, e entrega com `[CONFIRMAR` aberto não vai para o ar.
- **Misturar empresas.** A sessão trabalha só com os dados da pasta em que abriu. Nada de outra empresa serve de exemplo, prova ou número aqui, e nada desta vai para `estudio/skills/`, que é de todas.
- **Vazar dado de cliente.** Nome, telefone e conversa ficam no sistema de origem. Nos arquivos daqui entram padrões e exemplos inventados. (Avaliação pública pode ser citada em documento interno com link, sem o nome de quem escreveu. Para ler avaliações e contatos da empresa, use `scripts/clientes.py`, que tira o que identifica a pessoa.)
- **Imprimir segredo.** Chave e senha ficam em `.env`, fora do Git, e nunca aparecem em arquivo, registro ou resposta.
- **Aprovar o próprio trabalho.** Antes de ir para o dono ou para o ar, passa pelo Revisor e Analista. (Exceção: a copy da esteira de vídeo, que o dono lê inteira no portão.)
- **Contornar conector desligado.** Sem acesso, faça o que dá e diga qual falta. No GoHighLevel, a ferramenta do dono é o comando `ghl` (skill `ghl`): use-o quando existir na máquina, com as mesmas regras de ok.

## Como escrever as entregas
Em português do Brasil, direto, no topo o que importa. Quem lê é outro agente com pressa ou o dono no celular: resumo em até 5 linhas primeiro, detalhe depois. Diga o que é fato, o que é proposta sua e o que é dúvida.
