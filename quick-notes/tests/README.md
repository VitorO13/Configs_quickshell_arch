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

`tst_notes.qml` cria documentos novos com texto sintético e verifica retenção de
cursor, seleção, rolagem, desfazer/refazer, exclusão e nova sessão vazia.
Não testa o terminal real nem a superfície Layer Shell.

## Resultado e limites

A execução funcional registrada em 28/12/2026 aprovou 11 testes Python. O runner
QML não concluiu naquela revisão. Resultados anteriores de interface não devem
ser apresentados como uma nova aprovação. Foco, cliques externos e monitores
físicos permanecem sujeitos à validação na sessão Hyprland.
