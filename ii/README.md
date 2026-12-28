# ii — shell de desktop

Configuração baseada no Illogical Impulse, com as famílias de painéis `ii` e
`waffle`. O ponto de entrada é [shell.qml](shell.qml). Este módulo fornece a
interface principal: barras, menus, notificações, bloqueio e serviços do desktop.

[Voltar ao repositório](../README.md)

## Estrutura

| Caminho | Responsabilidade |
| --- | --- |
| `shell.qml` | Inicialização dos serviços e seleção da família |
| `settings.qml`, `welcome.qml`, `killDialog.qml` | Entradas auxiliares de interface |
| `panelFamilies/` | Composição e carregamento condicional dos painéis |
| `modules/common/` | Preferências, aparência, funções e componentes comuns |
| `modules/ii/`, `modules/waffle/` | Componentes de cada família visual |
| `modules/settings/` | Páginas de configuração |
| `services/` | Estado e integrações com serviços do desktop |
| `scripts/` | Cores, imagens, captura e outras integrações |
| `assets/`, `defaults/` | Recursos e valores distribuídos com o shell |
| `translations/` | Traduções, scripts e guias de manutenção |

## Ambiente e dependências

Requer Quickshell e seus módulos Qt compatíveis, em uma sessão Hyprland.
As funcionalidades habilitadas determinam as dependências adicionais: PipeWire
para áudio, NetworkManager/`nmcli` para rede e BlueZ para Bluetooth são exemplos
das integrações presentes no código. Os scripts de aparência usam ferramentas
como `jq`, ImageMagick e componentes da instalação Illogical Impulse.

Alguns wrappers Python ativam o ambiente indicado por
`ILLOGICAL_IMPULSE_VIRTUAL_ENV`. Esse ambiente e as configurações externas de
cores não são criados automaticamente por este repositório. Não há um manifesto
único com todas as dependências opcionais do shell.

## Inicialização e famílias de painéis

Quando esta pasta estiver instalada como `~/.config/quickshell/ii`, a entrada é:

```sh
qs -c ii
```

O comando inicia o shell; não é uma verificação isolada. Para alternar a família
em uma instância que já está em execução:

```sh
qs -c ii ipc call panelFamily cycle
```

A preferência `panelFamily` fica no JSON de configuração. O atalho físico depende
do Hyprland; nesta instalação, Super+Alt+W abre o `wallpaper-picker`, portanto
não é documentado como atalho universal da família Waffle.
Veja [a documentação da família Waffle](modules/waffle/README.md).

## Preferências e dados pessoais

[Config.qml](modules/common/Config.qml) usa o caminho montado por
[Directories.qml](modules/common/Directories.qml):

| Dados | Local padrão ou serviço |
| --- | --- |
| Preferências do shell | `~/.config/illogical-impulse/config.json` |
| Notas e tarefas do `ii` | `$STATE/user/notes.txt` e `$STATE/user/todo.json` |
| Conversas de IA | `$STATE/user/ai/chats/` |
| Estado da sessão | `$STATE/states.json` |
| Cache, imagens de mídia e notificações | Diretório XDG de cache |
| Chaves de API e credenciais Google Cloud | Chaveiro do sistema, via `secret-tool` |

`STATE` representa `Directories.state`, resolvido pelo Qt. Os caminhos seguem
os diretórios XDG correspondentes. O nome do usuário
é consultado durante a execução; a localização do clima também pode ser obtida
em execução quando o recurso estiver habilitado. Esses valores não devem ser
confundidos com os defaults distribuídos em `Config.qml`.

O painel de notas do `ii` é diferente de `quick-notes`: o primeiro grava em disco;
o segundo guarda documentos somente em memória. Os prompts Markdown em
`defaults/ai/prompts/` são recursos de configuração, não guias operacionais.

## Integração com os outros painéis

O fluxo [switchwall.sh](scripts/colors/switchwall.sh) chama
`~/.local/bin/wallpaper-picker apply CAMINHO` para a reprodução e mantém seu
fluxo de cores. Esse script pode alterar temas de outras aplicações conforme
as opções habilitadas.

A imagem `assets/images/default_wallpaper.png` é o fallback padrão do backend
`wallpaper-picker`. O teste QML de integração desse painel também lê
`modules/ii/background/Background.qml`. Os painéis `quick-notes` e `login-picker`
não importam componentes deste módulo.

## Manutenção e validação

- [Traduções](translations/tools/README.md): comandos com caminhos explícitos
  para limitar o trabalho ao `ii`.
- [Prompts de IA](defaults/ai/README.md): organização e origem dos recursos.
- [Ícones Fluent](assets/icons/fluent/README.md): atribuições dos recursos.
- [Biblioteca de formas](modules/common/widgets/shapes/README.md): origem e uso.

Não há uma suíte automatizada geral para o `ii` neste repositório. Iniciar o
shell executa serviços reais; isso não equivale a um teste sem efeitos na sessão.
O guia de [desenvolvimento](../docs/DESENVOLVIMENTO.md) descreve a cobertura atual.
