# Manutenção das traduções do ii

Ferramentas para extrair textos, atualizar traduções e remover ou sincronizar
chaves. Os exemplos partem da raiz deste repositório e limitam a análise ao `ii`.

[Guia do shell](../../README.md) · [English guide](guide/translation-tools-guide.md) ·
[中文指南](guide/translation-tools-guide-zh_CN.md)

## Ferramentas e dependências

| Arquivo | Função |
| --- | --- |
| `translation-manager.py` | Extrai textos e atualiza traduções interativamente |
| `translation-cleaner.py` | Limpa chaves sem uso ou sincroniza com um idioma-base |
| `manage-translations.sh` | Wrapper Bash dos dois scripts |

Os scripts usam Python 3 com biblioteca padrão. O wrapper utiliza `jq` para contar
chaves no comando `status`. As traduções ficam em `ii/translations/*.json`.

Os defaults legados dos scripts Python não correspondem de forma uniforme à
estrutura deste repositório. O wrapper também calcula uma raiz de fonte acima do
`ii`. **Passe os diretórios explicitamente** para não analisar outros painéis.

## Ajuda e extração

```sh
python3 -B ii/translations/tools/translation-manager.py --help
python3 -B ii/translations/tools/translation-cleaner.py --help
bash ii/translations/tools/manage-translations.sh --help
```

Para extrair sem atualizar os JSON:

```sh
python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --extract-only --show-temp
```

A extração cria um arquivo temporário. O gerenciador procura chamadas estáticas
`Translation.tr(...)`; textos construídos dinamicamente exigem revisão manual.
No código QML deste shell, o serviço é disponibilizado por `qs.services`.

Para consultar o estado com o wrapper:

```sh
bash ii/translations/tools/manage-translations.sh \
  --trans-dir ii/translations --source-dir ii status
```

## Operações que modificam arquivos

Atualizar um idioma, com perguntas antes de adicionar/remover chaves:

```sh
python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --language pt_BR
```

Limpar chaves sem uso:

```sh
python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --clean
```

Sincronizar os demais idiomas a partir de `en_US`:

```sh
python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --sync --source-lang en_US
```

A sincronização adiciona traduções da origem como placeholders e pode remover
chaves extras após confirmação. Ela regrava os JSON e não possui a mesma rotina
de backup da limpeza. O modo `--yes` aceita automaticamente as perguntas.

O gerenciador cria `<idioma>.json.bak` antes da primeira modificação confirmada.
A limpeza também cria `.bak`, salvo com `--no-backup`. Para alterações amplas,
use uma cópia ou revisão Git dos JSON antes de executar. O marcador `/*keep*/`
é considerado na limpeza; não pressupõe preservação de extras pela sincronização.

O wrapper aceita `--trans-dir`/`--lang`; os scripts Python usam
`--translations-dir`/`--language`. Para diretórios com espaços, prefira os scripts
Python com argumentos entre aspas: o wrapper constrói parte dos argumentos como
uma string sem aspas.

## Formato e restauração

Use JSON UTF-8 e preserve os placeholders das mensagens, como `%1`. Exemplo QML:

```qml
import qs.services
// Dentro de um componente:
// text: Translation.tr("Hello, %1!").arg(name)
```

Se um `.bak` tiver sido criado para o arquivo desejado, restaure após conferir
seu conteúdo e a data:

```sh
cp ii/translations/pt_BR.json.bak ii/translations/pt_BR.json
```

Esse comando substitui a tradução atual. A revisão documental não executa
`update`, `clean`, `sync` ou restauração de arquivos.
