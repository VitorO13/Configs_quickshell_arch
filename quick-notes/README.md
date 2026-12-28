# quick-notes — notas temporárias

Painel independente do Quickshell com documentos em memória e uma janela Kitty
própria. Não depende do `ii` nem dos outros painéis.

[Voltar ao repositório](../README.md)

## Dependências e integração

Utiliza Quickshell/Qt Quick, Python com biblioteca padrão, Kitty e uma sessão
Hyprland. O controlador usa `hyprctl eval` e a API Lua do compositor para regras,
geometria, foco e cliques externos. O comando `python` precisa estar no PATH.

A instalação original possui launcher em `~/.local/bin/quick-notes`, atalho
Super+Alt+N e blocos de configuração em
`~/.config/hypr/custom/{keybinds,rules,execs}.lua`. Esses arquivos externos não
são instalados automaticamente. A cópia do launcher está em
[scripts/quick-notes](scripts/quick-notes).

## Uso

O atalho configurado ou `quick-notes toggle` mostra/oculta o conjunto. O botão ×
oculta; Esc oculta quando o editor de notas tem foco. No Kitty, Esc e os demais
atalhos permanecem disponíveis para os programas do terminal.

Arraste o espaço livre do cabeçalho para mover o painel. As quatro bordas e os
quatro cantos permitem redimensionar. A lista de documentos recolhe abaixo de
720 px e fica acessível por ☰. Cada documento possui título, edição, exclusão e
seu próprio histórico de desfazer/refazer, acessível por Ctrl+Z/Ctrl+Shift+Z.

| Comando do launcher | Efeito |
| --- | --- |
| `quick-notes start` | Inicia oculto; não cria outra instância se já estiver ativo |
| `quick-notes toggle` | Mostra/oculta; inicia se necessário |
| `quick-notes close` | Oculta sem iniciar uma instância |
| `quick-notes stop` | Encerra o módulo, descarta as notas e encerra seu Kitty |
| `quick-notes status` | Consulta apenas o estado do painel/terminal |
| `quick-notes diagnose` | Consulta versões e estado; requer a sessão disponível |

Os comandos pressupõem o launcher instalado e disponível no PATH. Use esse
launcher para iniciar o painel: ele desativa core dumps com `ulimit -c 0`.

## Documentos e privacidade da sessão

Cada nota mantém seu `TextArea` e `ScrollView` vivos, preservando cursor, seleção,
rolagem e histórico ao alternar documentos ou ocultar o painel. Os textos não
são enviados ao backend Python. Não há autosave, arquivos de notas ou backups.

**Encerrar o processo Quickshell, uma falha desse processo ou o fim da sessão
gráfica descarta as notas.** A recarga automática QML fica desativada para evitar
perda de documentos durante edições de configuração. Carregar alterações exige
um reinício consciente do módulo.

O painel não monitora o clipboard. Uma cópia feita pelo usuário pode entrar no
histórico de clipboard já existente no desktop.

## Terminal e geometria

O Kitty inicia no primeiro acesso à aba Terminal, usando sua configuração normal,
shell, fontes, atalhos e histórico. Trocar de aba ou ocultar o painel move apenas
a janela dedicada para `special:quick-notes-hidden`, mantendo comandos em execução.
Se o shell encerrar, o botão “Abrir terminal” permite uma nova abertura.

O terminal é uma janela real sob uma região vazada da superfície Wayland do
painel. O controlador verifica classe, PID do filho e endereço antes de agir.
Não utiliza controle remoto do Kitty nem lê seu conteúdo.

O painel abre no monitor em foco e respeita a área reservada. Trocar de workspace
oculta o conjunto. A geometria é mantida em memória e reconciliada com alterações
de saída, resolução e escala. Um único arraste não atravessa monitores; reabrir
pelo atalho seleciona o monitor em foco.

## Estrutura

| Caminho | Responsabilidade |
| --- | --- |
| `shell.qml` | Superfície Wayland, processo backend e IPC `panel` |
| `QuickNotesPanel.qml` | Layout e navegação |
| `NotesSession.qml`, `NotesEditor.qml` | Documentos e seus estados de edição |
| `PanelButton.qml`, `PanelGeometry.qml`, `Theme.qml` | Componentes e aparência locais |
| `backend/terminal.py` | Coordenação Hyprland/Kitty |
| `backend/geometry.py` | Cálculos de limites e geometria |
| `backend/outside.lua` | Observação temporária de cliques externos |
| `tests/` | Testes Python e QML do painel |
| `scripts/quick-notes` | Launcher distribuído |

## Testes e limitações

Na raiz do repositório:

```sh
python -B -m unittest discover -s quick-notes/tests -v
```

Veja [tests/README.md](tests/README.md) para o teste QML e o escopo da cobertura.
A execução registrada em 28/12/2026 passou nos 11 testes Python. O runner QML
não concluiu naquele ambiente; o resultado atual da interface é inconclusivo.
Relatos anteriores de testes visuais não garantem comportamento em outra máquina.

A detecção de cliques, o foco do Kitty e mudanças físicas de monitores exigem
verificação na sessão Hyprland real. Consulte também
[o guia de desenvolvimento](../docs/DESENVOLVIMENTO.md).

## Desativação na instalação original

Salve o conteúdo importante antes de `quick-notes stop`. Se a intenção for remover
a integração, desative seus blocos `BEGIN quick-notes`/`END quick-notes` nos
arquivos Hyprland de inicialização, regras e atalhos. Remover apenas a pasta não
remove os launchers nem esses blocos externos.
