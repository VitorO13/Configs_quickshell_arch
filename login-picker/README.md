# login-picker — personalização do login

Painel Quickshell para escolher avatar, fundo e opacidade do tema SDDM
`hyprlock-glass`. Não depende do `ii` nem dos outros painéis.

[Voltar ao repositório](../README.md)

## Pré-requisitos

Requer Quickshell/Qt Quick, Python com biblioteca padrão, Hyprland com a API Lua
usada por `hyprctl eval`, Zenity, ImageMagick (`magick`), Polkit (`pkexec`) e
`/usr/bin/install`. O comando `python` deve estar no PATH.

O tema `hyprlock-glass` precisa estar instalado em
`/usr/share/sddm/themes/hyprlock-glass/` e configurado como tema do SDDM.
O painel não instala o SDDM, não cria o tema e não troca o gerenciador de login.
O projeto-fonte desse tema é mantido separadamente deste repositório.

## Comandos e uso

Com o launcher instalado em `~/.local/bin` e disponível no PATH:

| Comando | Efeito |
| --- | --- |
| `login-picker toggle` | Mostra/oculta o painel; inicia se necessário |
| `login-picker close` | Fecha o painel; o launcher pode iniciar uma instância para enviar o comando |
| `login-picker stop` | Encerra a configuração Quickshell do painel |

O launcher distribuído está em [scripts/login-picker](scripts/login-picker).
Não oferece os subcomandos `start`, `status` ou `diagnose`.

A interface abre o seletor de arquivos para avatar/fundo e permite ajustar a
opacidade. Aplicar solicita autenticação Polkit. **Um clique externo fecha o
painel e inicia a aplicação das escolhas pendentes**, portanto fechar dessa forma
não é uma ação de cancelamento. O botão/IPC de fechamento apenas oculta o painel.

## Imagens e opacidade

| Escolha | Destino instalado |
| --- | --- |
| Avatar | `assets/avatar.png` dentro do tema |
| Fundo | `assets/background.png` dentro do tema |
| Opacidade | Expressão identificada em `Main.qml` |

As imagens são convertidas para PNG, orientadas automaticamente, limitadas a
2560×2560 e têm metadados removidos pelo ImageMagick antes da instalação.
O diretório `assets/` precisa existir no tema instalado. Seu `theme.conf` deve
referenciar esses arquivos para que a próxima tela de login use as escolhas.
O painel copia as imagens; ele não reescreve esses caminhos no `theme.conf`.

O código reconhece a expressão original de opacidade ou o marcador
`// login-picker-opacity`. Se a estrutura esperada não for encontrada, a alteração
é recusada. O backend verifica o tema selecionado e atua somente após autenticação.
O painel não cria backups do tema; os scripts de atualização do projeto SDDM
separado possuem seu próprio procedimento de backup.

Não é necessário distribuir imagens pessoais junto do código: as escolhas são
instaladas localmente. O tema separado foi preparado com um fundo neutro e uma
inicial quando não houver imagem; essa revisão só chega ao login após atualizar
manualmente a instalação do tema.

## Estrutura

| Caminho | Responsabilidade |
| --- | --- |
| `shell.qml` | Interface, seleção de arquivos e IPC `picker` |
| `backend/apply.py` | Conversão e instalação após autenticação |
| `backend/outside.py` | Observação temporária de cliques externos |
| `scripts/login-picker` | Launcher distribuído |

## Validação

Não há suíte automatizada própria deste painel no repositório. A reorganização
conferiu o conteúdo dos scripts movidos e suas referências no QML, sem executar
uma aplicação real contra o SDDM. A validação gráfica permanece pendente.

Para uma conferência manual, mantenha uma cópia dos arquivos instalados, abra o
painel na sessão Hyprland e aplique uma imagem de teste de forma consciente.
Não reinicie o display manager como etapa de teste: isso pode encerrar a sessão.
As alterações serão lidas quando o greeter voltar a carregar o tema.
