# Agency Machine

Uma equipe de marketing de 15 agentes que roda no Claude, no ChatGPT ou no Antigravity. Você fala com um só, o Operador; ele distribui o trabalho entre os especialistas, que leem todos o mesmo contexto da sua empresa.

| Área | Agentes |
|---|---|
| | **Operador** (fala com você) |
| Estratégia | Pesquisador de Mercado, Estrategista de Posicionamento, Estrategista de Oferta |
| Conteúdo | Planejador de Conteúdo, Roteirista de Vídeo, Social Media, Diretor de Arte, Editor de Vídeo |
| Aquisição | Copywriter de Anúncios, Gestor de Tráfego, Criador de Páginas |
| Vendas | Copywriter de E-mail e WhatsApp, Atendente Comercial |
| Controle | Revisor e Analista |

## Começar do zero
Precisa de um Mac e de uma conta paga do Claude. Para gerar o avatar, também de uma conta do HeyGen.

1. Abra o **Terminal**, cole esta linha e aperte Enter:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/RafaellFlorindo/agency-machine/main/instalar.sh | bash
   ```

   O painel abre no navegador, com a empresa em branco, e fica um atalho **Agency Machine** na Mesa. Da próxima vez são dois cliques nele.
2. O painel pergunta quem faz cada parte, **instala o que falta** (um clique: IA, login, ferramentas de edição e HeyGen), faz quatro perguntas sobre a empresa e mostra os seus avatares.
3. Crie o primeiro vídeo.

Saiu versão nova? O painel avisa, e **Atualizar agora** traz sem mexer nos seus vídeos, perfil e ajustes. Tudo o que você faz fica no seu computador: nada é enviado para este repositório.

Dá para trocar de IA quando quiser, até no meio de um vídeo: o andamento fica nos arquivos do projeto.

## Usar
Pelo painel, ou abrindo a pasta na IA (no ChatGPT e no Antigravity, peça com palavras em vez da barra: "faça a instalação", "comece um reel sobre…").

1. `/instalar` uma vez: o Operador te entrevista e grava o perfil da empresa. Depois disso ninguém te pergunta de novo o que você vende.
2. Peça o que quiser, do jeito que vier: "lança o plano X", "escreve 5 anúncios", "monta o calendário de janeiro", "por que o custo subiu?".
3. `/relatorio` a qualquer hora: o que foi feito, o que rendeu, o que espera você.
4. `/comecar reel de 45 s sobre …`: a esteira de vídeo (copy → roteiro → avatar no HeyGen → edição → revisão). Você aprova a copy e o resto anda sozinho.

A equipe prepara tudo sozinha e para antes do que gasta dinheiro, fala com cliente ou muda o que está no ar: isso espera o seu ok.

## O painel
Dois cliques no atalho da Mesa (ou em `painel.command`) abrem o painel em http://localhost:4747. Por ele você:

- segue cada vídeo num caminho só: **Ideia, Texto, Quem fala, Edição, Capa, Postar, Resultado**. A tela inicial mostra em que ponto está cada um e qual é o próximo passo;
- cria um vídeo do que você já sabe, do que está em alta ou de um vídeo seu que deu certo, e escolhe **quem fala** (avatares e vozes do seu HeyGen, com foto e amostra) e a **edição** (Palco 3D, Painel Editorial ou Limpo, com prévia tocando);
- lê, edita e aprova o texto, escolhe o gancho ou pede mudança. Se a conversa da IA ainda está aberta, ela segue sozinha depois do seu ok;
- em **Ideias**, escreve um assunto e vê os 10, 20 ou 30 vídeos mais vistos dele no YouTube, no Instagram e no TikTok;
- ou cola até 5 **concorrentes** e vê o que passou do normal de cada conta. Nos dois casos saem ideias, que entram no vídeo novo já preenchidas;
- cria a **capa** do vídeo com o Gemini ou o ChatGPT, compara as opções e baixa a escolhida;
- pede **ajustes** no vídeo pronto: para no segundo, escreve o que mudar, e só a edição é refeita, sem gastar crédito do HeyGen. Cada erro entra na conferência dos próximos vídeos;
- na escolha da edição, **copia o estilo** de um vídeo pelo link, e os seus seguem aquele jeito (o jeito de editar, nunca o conteúdo);
- tira **cortes** em pé, com título e legenda, de um vídeo longo pronto. Se nenhum trecho funcionar sozinho, a equipe diz;
- cola o link do que postou e vê em **Resultados** o que passou do normal da sua conta, e faz outro a partir dele. Cada vídeo ganha um link próprio, que mostra de onde veio o clique;
- libera **espaço em disco**: o que dá para refazer de vídeo já postado vai para a Lixeira;
- cuida de **várias empresas**: o botão com o nome da empresa, no alto, troca ou cria outra, e cada uma tem painel, perfil, vídeos e marca só dela;
- abre trabalho para a equipe, responde às perguntas dela e edita o perfil da empresa.

Você escolhe a IA de cada parte (copy, roteiro, pesquisa e equipe: Claude, ChatGPT ou Antigravity; capa: Gemini ou ChatGPT). HeyGen e edição são sempre do Claude. O YouTube é lido sem custo; Instagram e TikTok precisam do vidIQ ligado no Claude (5 créditos por busca de assunto, ou por página de 12 reels de um perfil). O botão "Começar" abre o Terminal na IA certa, já no vídeo certo, e o painel acompanha sozinho. Há dois formatos: curto (Reels, TikTok, Shorts) e longo para YouTube, com o roteiro conferido em seis pontos antes de você aprovar, que sai com título, descrição, capítulos e capa. Criou um avatar novo no HeyGen? Atualize a lista em Ajustes. O painel só atende este computador.

## Antes da primeira vez
Conectores que a equipe usa, quando ligados no Claude: Meta Ads, HeyGen, Canva, Semrush, vidIQ, Vercel. Sem um deles, o agente faz o que dá e avisa qual falta.

Para vídeo (o "Instalar o que falta" do painel faz os dois primeiros):
1. `bash scripts/ia.sh ferramentas` (instala as ferramentas de edição; precisa de Chrome, Node, ffmpeg e Python).
2. HeyGen ligado no Claude: `bash scripts/ia.sh heygen claude`.
3. Na primeira produção de cada marca o Claude pergunta qual avatar usar e guarda em `estudio/marcas/<marca>/heygen.json`. Se você escolheu no painel, vale a escolha.
4. Opcional, e melhora muito a copy: preencha `estudio/marcas/<marca>/copy.md` (modelo em `estudio/marcas/exemplo/copy.md`) e cole o seu prompt do ChatGPT em `agentes/copywriter.md`.

## Ajustar
- `config.json`: marca, formato e duração padrão; `portoes` são as etapas que param para você aprovar (`["copy"]`; acrescente `"roteiro"` ou `"edicao"` se quiser ver antes de seguir).
- `agentes/`: as instruções de cada papel.
- `estilos/`: as três edições. O padrão do vídeo vertical é `estilo_reel` no `config.json` (ou em Ajustes, no painel).
- `equipe/REDACAO.md`: como a equipe escreve; `python3 scripts/redacao.py <arquivo>` confere um texto.
- `estudio/`: o Motion Studio. Versão e origem em `estudio/ORIGEM.md`; `bash scripts/atualizar-estudio.sh` compara com a origem.

Regras e mapa completo: `CLAUDE.md`.
