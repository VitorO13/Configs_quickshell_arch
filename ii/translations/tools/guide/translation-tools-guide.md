# Translation tools — repository guide

[Portuguese reference](../README.md) · [Shell guide](../../../README.md)

Run the examples from the repository root, which contains `ii/` and the other
Quickshell configurations. Translation files are in `ii/translations/` and the
source to scan is `ii/`.

## Tools

- `translation-manager.py`: extraction and interactive translation updates.
- `translation-cleaner.py`: unused-key cleanup and reference-language sync.
- `manage-translations.sh`: Bash wrapper; `status` uses `jq` to count keys.

Python scripts use the standard library. Their legacy default directories and
the wrapper's calculated source root do not consistently match this layout.
Always provide explicit translation and source directories.

## Help and extraction

```sh
python3 -B ii/translations/tools/translation-manager.py --help
python3 -B ii/translations/tools/translation-cleaner.py --help
bash ii/translations/tools/manage-translations.sh --help

python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --extract-only --show-temp
```

Extraction creates a temporary file but does not update the translation JSON.
The extractor recognizes static `Translation.tr(...)` calls. Review dynamic text
manually. This shell exposes the translation service through `import qs.services`.

To inspect status with the wrapper:

```sh
bash ii/translations/tools/manage-translations.sh \
  --trans-dir ii/translations --source-dir ii status
```

## Editing translations

The following commands can write translation files:

```sh
python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --language pt_BR

python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --clean

python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --sync --source-lang en_US
```

Updates ask before adding/removing keys. Cleanup asks before deleting unused
keys. Sync adds source-language values as placeholders and can remove extra keys
after confirmation. `--yes` accepts prompts automatically.

The manager and cleanup create `<language>.json.bak` as documented by their code;
`--no-backup` disables cleanup backups. Sync does not create the same backup.
Keep a separate copy or inspect Git changes before broad edits. The `/*keep*/`
marker is honored by cleanup; do not assume it protects extras during sync.

Wrapper flags are `--trans-dir` and `--lang`; Python flags are
`--translations-dir` and `--language`. For paths containing spaces, use the Python
scripts directly with quoted arguments, since the wrapper expands a string of
base arguments without quoting.

## Restoring and formatting

Use UTF-8 JSON and preserve message placeholders such as `%1`. If the relevant
backup exists and contains the intended version:

```sh
cp ii/translations/pt_BR.json.bak ii/translations/pt_BR.json
```

This replaces the current file. No translation update or restore is required to
validate documentation. See the Portuguese reference for the maintained workflow.
