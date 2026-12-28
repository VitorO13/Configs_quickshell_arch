# Testes de wallpaper-picker

[Guia do painel](../README.md) · [Desenvolvimento](../../docs/DESENVOLVIMENTO.md)

Os testes desta pasta pertencem apenas ao seletor de wallpapers. `_paths.py`
localiza `../backend/` a partir do próprio arquivo. Os exemplos abaixo partem da
raiz do repositório; para executar a partir da configuração, use `-s tests`.

## Python e Lua

```sh
python -B -m unittest discover -s wallpaper-picker/tests -v
```

Para executar somente uma parte:

```sh
python -B -m unittest discover -s wallpaper-picker/tests -p test_outside_clicks.py -v
```

| Arquivo | Cobertura principal |
| --- | --- |
| `test_integration.py` | Catálogo, formatos, engine e fluxo de aplicação |
| `test_workspaces.py` | Rotas, topologia, eventos e persistência |
| `test_live_preview.py` | Prévia, confirmação, cancelamento e concorrência |
| `test_outside_clicks.py` | Callbacks Lua e ciclo de vida do observador |
| `test_audit.py` | Cache, validação, CLI e posse de processos |
| `test_compat.py` | Correção de pacotes em cópias de cache |

As suítes usam dependências simuladas e diretórios temporários. O teste Lua exige
`lua` no PATH; executa o código real com a API de compositor simulada, sem instalar
binds na sessão. O teste de processos cria e encerra somente um filho de teste.
O teste de CLI usa `../scripts/wallpaper-picker`, sem depender de um launcher
instalado. Execute esta suíte em processo separado dos testes de outros painéis.

## QML offscreen

```sh
python -B wallpaper-picker/tests/verify_qml.py
python -B wallpaper-picker/tests/verify_live_qml.py
```

`verify_qml.py` carrega componentes reais e verifica atribuições, prévia do fundo,
limites do carrossel e scroll. Lê um fragmento de
`ii/modules/ii/background/Background.qml`, por isso depende da árvore `ii`.

`verify_live_qml.py` utiliza os componentes, handlers e controlador QML reais,
substituindo a reprodução e a superfície por uma configuração temporária com
backend simulado. Inclui QtTest para teclado e mouse.

Os comandos exigem Quickshell e os módulos Qt correspondentes; possuem limites
internos de 6 e 12 segundos. Sucesso exige término normal e os marcadores
`AUDIT_QML_OK` ou `LIVE_SMART_QML_OK`. Timeout não conta como aprovação.

## Resultado e limites

A execução registrada em 28/12/2026 aprovou 84 testes Python/Lua. Os dois
verificadores QML expiraram naquele ambiente. Esses resultados não são substituídos
pelos números históricos de 48, 78 ou 82 testes nos registros técnicos antigos.

Os verificadores não confirmam primeiro frame da GPU, reprodução de todos os
projetos do Workshop ou interação real com o compositor. Use o
[guia de comportamento](../docs/COMPORTAMENTO.md) para a conferência manual.
