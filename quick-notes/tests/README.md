# Testes de quick-notes

[Guia do painel](../README.md) · [Desenvolvimento](../../docs/DESENVOLVIMENTO.md)

Esta pasta contém apenas os testes de `quick-notes`. Os auxiliares de produção
ficam em `../backend/`; os componentes QML ficam na raiz da configuração.
Todos os comandos abaixo partem da raiz do repositório.

## Python

```sh
python -B -m unittest discover -s quick-notes/tests -v
```

`test_controller.py` verifica geometria, escala/rotação, limites, troca de
workspace, criação tardia do Kitty e identificação do processo filho. As chamadas
ao Hyprland e ao terminal são simuladas. Não abre o painel nem acessa os textos
da sessão em uso. Requer Python com biblioteca padrão.

## QML

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 30s qmltestrunner \
  -input quick-notes/tests/tst_notes.qml -o -,txt
```

Requer Qt Quick Controls e QtTest. Em algumas instalações o runner fica em
`/usr/lib/qt6/bin/qmltestrunner`. O comando `timeout` limita o tempo total.

`tst_notes.qml` cria documentos com texto sintético e verifica retenção de
cursor, seleção, rolagem, desfazer/refazer, exclusão, espera pelo carregamento,
restauração e salvamento de alterações com armazenamento simulado.
Não testa o terminal real nem a superfície Layer Shell.

## Persistência entre processos

```sh
python -B quick-notes/tests/verify_persistence.py
```

Usa o painel real, `NotesStore.qml`/`NotesSession.qml` e o processo Python
de armazenamento em duas execuções Quickshell offscreen. Confere edições rápidas,
restauração de títulos/textos/seleção/IDs e exclusão da última nota. Os diretórios
XDG são temporários; não lê nem altera as notas reais, nem inicia Hyprland ou Kitty.
Requer `qs` no PATH. Cada execução tem timeout de 12 segundos.

`test_notes.py`, incluído na suíte Python, verifica permissões, caminhos XDG,
round-trip Unicode, exclusão, reinício de processos, falha na substituição atômica,
tentativa posterior de salvamento e proteção de arquivos inválidos.

## Resultado e limites

Em 29/12/2026 passaram os 20 testes Python e os 5 casos reportados pelo runner
QML (3 testes funcionais, inicialização e limpeza). O runner precisou de execução
fora do sandbox local; dentro dele, expirou sem saída. Foco, cliques externos e
monitores físicos permanecem sujeitos à validação na sessão Hyprland.
O verificador de persistência também passou nas duas execuções Quickshell isoladas.
