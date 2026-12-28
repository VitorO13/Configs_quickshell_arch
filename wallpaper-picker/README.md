# wallpaper-picker — seletor de wallpapers

Painel Quickshell para imagens, vídeos e projetos compatíveis com Wallpaper
Engine, com favoritos, prévia ao vivo e associações por monitor/workspace.

[Voltar ao repositório](../README.md)

## Dependências e integração

Utiliza Quickshell/Qt Quick, Python com biblioteca padrão, Hyprland, `awww`,
`awww-daemon`, FFmpeg e FFprobe. Vídeos locais e projetos animados usam
`linux-wallpaperengine`; projetos web exigem o helper correspondente.
A detecção de cliques externos usa a API Lua do compositor via `hyprctl eval`.
Compatibilidade de cenas, shaders e recursos depende do engine instalado.

O processo `ii` não precisa estar ativo. Há duas referências à sua pasta:

- `backend/storage.py` e `backend/service.py` usam
  `ii/assets/images/default_wallpaper.png` como fallback padrão;
- `tests/verify_qml.py` lê `ii/modules/ii/background/Background.qml` para verificar
  a integração da prévia de wallpaper.

`fallback_wallpaper` permite substituir o recurso padrão em execução; o teste de
integração continua precisando do arquivo do `ii`. No sentido inverso, o fluxo
`ii/scripts/colors/switchwall.sh` chama este launcher para aplicar o wallpaper.

## Configuração e dados

| Dados | Local padrão |
| --- | --- |
| Fontes e opções | `~/.config/wallpaper-picker/config.json` |
| Associações e favoritos | `~/.local/state/wallpaper-picker/state.json` |
| Telemetria | `status.json` e `applied.json` no mesmo diretório de estado |
| Registros de processos e logs | Diretório de estado do módulo |
| Catálogo, miniaturas e cópias de compatibilidade | `~/.cache/wallpaper-picker/` |

O backend respeita `XDG_CONFIG_HOME`, `XDG_STATE_HOME` e `XDG_CACHE_HOME`.
O frontend e alguns caminhos de fallback/launcher ainda usam diretamente
`~/.config`; um layout XDG personalizado não é suportado uniformemente.

Não há um `config.json` pessoal incluído. Configure ao menos suas pastas de
mídia e um fallback existente. Exemplo estrutural, com caminhos a substituir:

```json
{
  "directories": ["/caminho/absoluto/para/wallpapers"],
  "workshop_directories": [],
  "fallback_wallpaper": "/caminho/absoluto/para/fundo.png",
  "engine_fps": 30,
  "catalog_interval": 15
}
```

Sem `workshop_directories`, o padrão tenta a biblioteca Steam do Windows em
`/mnt/windows`. O caminho de assets do engine também possui um padrão dessa
instalação. Use `engine_path`, `engine_assets` e `workshop_directories` conforme
sua máquina. `engine_fps` aceita 1–60 e `catalog_interval`, 5–300 segundos.
Não edite a telemetria para alterar associações: o arquivo de preferências é
`state.json` e a interface mantém os escopos e a confirmação.

## Uso e comandos

O atalho Super+Alt+W pertence à instalação Hyprland original. O launcher
[scripts/wallpaper-picker](scripts/wallpaper-picker) deve estar instalado e no PATH
para os comandos abaixo:

| Comando | Efeito |
| --- | --- |
| `wallpaper-picker start` | Inicia interface/serviço, com o painel oculto, sem duplicar a configuração |
| `wallpaper-picker toggle` | Mostra/oculta; inicia se necessário |
| `wallpaper-picker close` | Oculta; o launcher pode iniciar uma instância para enviar o comando |
| `wallpaper-picker apply CAMINHO` | Solicita aplicação externa de um arquivo existente |
| `wallpaper-picker stop` | Encerra o painel e seu serviço; não é uma operação de cancelamento isolada |
| `wallpaper-picker diagnose` | Consulta dependências, sessão e estado, gerando um relatório JSON |

O serviço pode restaurar wallpapers e iniciar seus renderers mesmo com o painel
oculto. Diagnósticos incluem caminhos de biblioteca, estado, catálogo e informações
da sessão; revise o relatório antes de compartilhar.

## Prévia e associações

Navegar pelo carrossel aplica uma prévia. Enter confirma a seleção mais recente;
clique externo confirma a prévia efetivamente exibida. Escape cancela e restaura
a associação confirmada. Trocar o foco do teclado não confirma uma escolha.
As preferências são gravadas após confirmação; a telemetria pode registrar a prévia.

O menu oferece escopos global, por monitor e por workspace, incluindo preferência
específica de monitor para um workspace. A confirmação global pode aplicar a rota
a mais de uma saída. Alvos ocultos aguardam a visibilidade para desenhar a prévia.

Veja [o guia de comportamento](docs/COMPORTAMENTO.md) para esses fluxos e
as limitações de recuperação.

## Estrutura

| Caminho | Responsabilidade |
| --- | --- |
| `shell.qml` | Superfície, processo backend e IPC `picker` |
| `Picker.qml`, `Carousel.qml`, `AssignmentPanel.qml` | Interface e navegação |
| `LiveController.qml` | Coordenação de prévia e confirmação no frontend |
| `Theme.qml` | Aparência |
| `backend/` | Serviço, catálogo, persistência e renderização |
| `tests/` | Testes Python/Lua e verificadores QML |
| `scripts/` | Launcher distribuído |
| `docs/` | Guias atuais e registros técnicos históricos |
| `docs/reports/` | Relatórios históricos JSON, sem efeito no serviço |

## Validação e documentação

Na raiz do repositório:

```sh
python -B -m unittest discover -s wallpaper-picker/tests -v
```

A execução registrada em 28/12/2026 passou nos 84 testes Python/Lua. Os dois
verificadores QML expiraram naquele ambiente; a homologação gráfica não foi
concluída. As quantidades antigas de testes em relatórios datados são históricas.

Consulte [tests/README.md](tests/README.md), [o índice técnico](docs/README.md) e
[o guia de desenvolvimento](../docs/DESENVOLVIMENTO.md).
