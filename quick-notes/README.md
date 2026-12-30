# quick-notes — notas persistentes

Painel independente do Quickshell com salvamento automático local e uma janela Kitty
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
| `quick-notes stop` | Encerra o módulo e seu Kitty; mantém as notas salvas |
| `quick-notes status` | Consulta apenas o estado do painel/terminal |
| `quick-notes diagnose` | Consulta versões e estado; requer a sessão disponível |

Os comandos pressupõem o launcher instalado e disponível no PATH. Use esse
launcher para iniciar o painel: ele desativa core dumps com `ulimit -c 0`.

## Documentos e persistência

Cada nota mantém seu `TextArea` e `ScrollView` vivos, preservando cursor, seleção,
rolagem e histórico ao alternar documentos ou ocultar o painel. Títulos, textos,
ordem e nota selecionada são salvos automaticamente e restaurados ao iniciar o
painel, inclusive depois de sair do Linux ou reiniciar o computador. Cursor,
seleção, rolagem e histórico de desfazer/refazer duram apenas enquanto o processo
estiver em execução.

O arquivo é `$XDG_STATE_HOME/quick-notes/notes.json`, normalmente
`~/.local/state/quick-notes/notes.json`. Valores XDG vazios ou relativos usam o
local padrão. O diretório tem permissão `0700` e cada arquivo gravado, `0600`.
Os textos ficam em JSON local sem criptografia e fora do repositório; não são
enviados ao ai-memory. O processo `backend/notes.py` trata somente da persistência;
o controlador de terminal continua sem receber os textos.

Cada alteração solicita salvamento. A interface mostra “Salvando…” e depois
“Notas salvas”; aguarde essa confirmação antes de encerrar a sessão. A gravação
usa arquivo temporário no mesmo diretório, `fsync` e substituição atômica. Uma
interrupção antes da confirmação pode perder as últimas alterações ainda pendentes.
Falhas de gravação aparecem no painel e são tentadas novamente automaticamente.

Um arquivo ilegível, inválido ou com versão desconhecida é preservado, e a edição
fica bloqueada até que ele possa ser carregado. Faça uma cópia antes de repará-lo
ou movê-lo para começar um novo conjunto. Excluir uma nota também remove seu
conteúdo do próximo estado salvo; não há lixeira ou backups automáticos.

A recarga automática QML continua desativada. Para ativar alterações de código,
reinicie o módulo. **Ao atualizar uma instância antiga que ainda mantém notas
somente em memória, copie primeiro os textos importantes:** o código novo só será
carregado na próxima execução e não consegue recuperar o conteúdo do processo antigo.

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
| `NotesStore.qml`, `backend/notes.py` | Autosave, restauração e gravação atômica local |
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
Em 29/12/2026 passaram os 20 testes Python e os 5 casos reportados pelo runner
QML, incluindo inicialização e limpeza. A cobertura inclui persistência entre
processos, Unicode, exclusão, permissões e preservação do arquivo em falhas.
Os testes isolados não garantem comportamento em outra sessão gráfica.

A detecção de cliques, o foco do Kitty e mudanças físicas de monitores exigem
verificação na sessão Hyprland real. Consulte também
[o guia de desenvolvimento](../docs/DESENVOLVIMENTO.md).

## Desativação na instalação original

Confira “Notas salvas” antes de `quick-notes stop`. Se a intenção for remover
a integração, desative seus blocos `BEGIN quick-notes`/`END quick-notes` nos
arquivos Hyprland de inicialização, regras e atalhos. Remover apenas a pasta não
remove os launchers nem esses blocos externos.
