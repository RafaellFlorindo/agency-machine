# Limpo

Só o apresentador em tela cheia, a legenda e, de vez em quando, um título curto no alto. Serve para vídeo em que a pessoa é o assunto: opinião, recado, história. Se a fala tem lista, número ou processo para mostrar, o estilo certo é outro.

## Como montar
Usa o kit do Painel Editorial (`estilos/painel-editorial/`), sempre no modo cheio. Siga o "Como montar um reel neste estilo" da `REFERENCIA.md` de lá, com estas diferenças:

- `modos.json` é sempre `{"modos": [[0, "cheio"]]}`.
- Peças permitidas: `titulo`, `chip`, `contador` e `comentario`. Nenhuma do modo painel.
- `cena.html` já vem com `estilo: 'limpo'` (letra maior, com sombra, na zona segura) e um modelo comentado de cada peça.
- Preço no `contador` não conta: `de` igual a `a`.
- Roteiro escrito para outro estilo: aproveite a fala e troque cada cena por título, pílula ou nada. Anote no `ENTREGA.txt`.

## Regras
- **Título no gancho** (0 a 3 s) e em mais 1 ou 2 momentos por 30 s. Entre eles, só rosto e legenda.
- **Cada título fica de 1,5 a 4 s** e sai antes de a ideia mudar.
- **Movimento vem do enquadramento:** aproximação lenta de até 6% por bloco e corte de volta no começo do bloco seguinte, no `compor.py` com `--zoom`.
- **Chamada no fim:** `comentario` ou `chip`, nunca os dois.
