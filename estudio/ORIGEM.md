# De onde veio este estúdio

Esta pasta é uma cópia do Motion Studio (estilo Palco 3D), trazida para dentro da Agency Machine para a esteira funcionar em qualquer máquina sem depender de outro repositório.

- **Repositório:** `github.com/RafaellFlorindo/motion-studio-palco3d`
- **Branch:** `main`
- **Commit:** `c8158b5358e4d379f7fcbe39added2a8f5768645` (2026-12-31)
- **Trazido em:** 2026-12-31

Veio inteiro, inclusive o projeto de exemplo `projetos/2026-12-exemplo-demo-ghl` (só as fontes), que serve de referência de montagem.

## O que foi acrescentado aqui
- Os atalhos `skill`, `skill-edicao`, `skill-arte` etc. (links para `skills/…`), que na origem são criados pelo `instalar.sh`.
- Por marca: `marcas/<marca>/heygen.json` (avatar e voz) e `marcas/<marca>/copy.md` (voz e oferta para a copy; modelo em `marcas/exemplo/copy.md`).
- Projetos novos em `projetos/`, um por produção.
- `--use-mock-keychain` em todo Chrome aberto pelos scripts (`gravar.mjs`, `fotos-telas.mjs`, `fotografar-cena.mjs`, `conferir_hierarquia.mjs`): sem isso o Mac pode abrir a janela "Chaves Não Encontradas" durante a gravação. Os mesmos scripts (e o `simular_queda.mjs`) também devolvem a HOME verdadeira antes de abrir o Chrome. Ao trazer versão nova da origem, confira se continua.
- `skills/motion-design/kit/recortar.py` procura o modelo em `.ferramentas/modelos/` desta pasta antes do `~/motion-studio`.

## Conferir e atualizar
```bash
bash scripts/atualizar-estudio.sh            # compara com a origem
bash scripts/atualizar-estudio.sh --aplicar  # traz a versão nova (não mexe em projetos/, heygen.json nem copy.md)
```

O `instalar.sh` desta pasta é o da origem e liga as skills em `~/.claude/skills` da máquina inteira. Nesta esteira use `bash scripts/preparar.sh`, que instala só as ferramentas e não mexe fora do projeto.

O que o estúdio aprende aqui (histórico, nível, `aprendizado/reacoes.md`) fica nesta cópia. Para levar de volta ao `motion-studio-palco3d`, copie à mão os arquivos que mudaram.
