# Configurações e utilitários para Quickshell e Hyprland

Este repositório reúne um shell de desktop e três painéis auxiliares. Cada pasta
possui seu próprio `shell.qml` e é identificada pelo nome usado em
`quickshell -c NOME`. Os painéis têm processos próprios; suas integrações e
recursos compartilhados estão descritos abaixo.

| Configuração | Função | Documentação |
| --- | --- | --- |
| `ii` | Shell principal: famílias Illogical Impulse e Waffle, barras, menus e serviços | [Guia do shell](ii/README.md) |
| `quick-notes` | Notas persistentes e terminal Kitty dedicado | [Guia de notas](quick-notes/README.md) |
| `wallpaper-picker` | Wallpapers estáticos e animados, prévia e associações por monitor/workspace | [Guia de wallpapers](wallpaper-picker/README.md) |
| `login-picker` | Personalização do tema de login SDDM `hyprlock-glass` | [Guia do seletor de login](login-picker/README.md) |

## Dependências entre configurações

| Configuração | Relação com as demais |
| --- | --- |
| `quick-notes` | Não importa componentes nem executa scripts do `ii` ou dos outros painéis |
| `login-picker` | Não depende do `ii`; precisa do tema SDDM externo já instalado |
| `wallpaper-picker` | Usa uma imagem do `ii` como fallback padrão; um verificador QML também lê um componente do `ii` |
| `ii` | O fluxo de troca de wallpaper de `scripts/colors/switchwall.sh` chama o launcher externo `wallpaper-picker` |

O `wallpaper-picker` não exige que o processo `ii` esteja em execução. Remover a
pasta `ii`, porém, exige ajustar seu fallback e o verificador que testa essa
integração. O `ii` também contém a interface principal do desktop da instalação
original.

## Estrutura

Os QML de entrada e os componentes locais ficam na raiz de cada configuração.
O `ii` possui sua própria organização interna de módulos, serviços e recursos.

| Pasta dentro de uma configuração | Conteúdo |
| --- | --- |
| `backend/` | Controladores Python e auxiliares Lua usados em execução |
| `tests/` | Testes e verificadores daquela configuração, quando existentes |
| `scripts/` | Scripts auxiliares e, nos três painéis, o launcher distribuído |
| `docs/` | Guias técnicos adicionais, quando existentes |
| `docs/reports/` | Relatórios históricos documentados, sem leitura pelo runtime |

As cópias dos launchers em `scripts/` não são instaladas automaticamente em
`~/.local/bin`. Os nomes das quatro pastas fazem parte dos comandos e caminhos
existentes; preserve-os ao usar os launchers atuais.

## Ambiente e instalação

O uso dos painéis pressupõe Linux com sessão Hyprland e Quickshell/Qt compatíveis.
Os backends dos três painéis usam a biblioteca padrão Python e o comando `python`
no PATH. As funções de cliques externos usam a API Lua de `hyprctl eval`; o
`quick-notes` também usa essa API para controlar seu Kitty. Há dependências
adicionais descritas no README de cada configuração.

O repositório ainda não fornece um instalador completo do desktop. Na instalação
existente, as configurações ficam em `~/.config/quickshell/` e há arquivos externos:

| Local usual | Função |
| --- | --- |
| `~/.local/bin/{quick-notes,wallpaper-picker,login-picker}` | Launchers disponíveis no PATH |
| `~/.config/hypr/custom/{execs,keybinds,rules}.lua` | Inicialização, atalhos e regras de janela/layer |
| `~/.config/illogical-impulse/config.json` | Preferências do `ii` |
| `~/.config/wallpaper-picker/config.json` | Fontes e opções do seletor de wallpapers |
| Diretórios XDG de estado e cache | Estado persistido e arquivos gerados |
| `/usr/share/sddm/themes/hyprlock-glass/` | Tema SDDM instalado, personalizado pelo `login-picker` |

O projeto-fonte do tema SDDM é mantido separadamente e não está neste repositório.
O `login-picker` não instala o tema nem seleciona o gerenciador de login.

Os atalhos Super+Alt+N e Super+Alt+W pertencem à configuração Hyprland original.
Copiar este repositório não cria esses atalhos nem ativa o autostart.

## Uso

Com os launchers já instalados e a sessão configurada:

```sh
quick-notes toggle
wallpaper-picker toggle
login-picker toggle
```

Esses comandos abrem os painéis e podem iniciá-los quando ainda não estiverem
ativos. O `ii` é iniciado separadamente, conforme o autostart da sessão.
Encerrar `quick-notes` mantém as notas salvas em disco e encerra o terminal dedicado.

## Desenvolvimento e validação

Execute os testes na raiz deste repositório, em processos separados:

```sh
python -B -m unittest discover -s quick-notes/tests -v
python -B -m unittest discover -s wallpaper-picker/tests -v
```

Os testes usam integrações simuladas e não abrem os painéis da sessão.
O teste de recuperação cria e encerra um filho de teste; os testes Lua exigem
`lua` no PATH. Os verificadores QML possuem requisitos e limites próprios.

Consulte [o guia de desenvolvimento](docs/DESENVOLVIMENTO.md),
[os testes de notas](quick-notes/tests/README.md) e
[os testes de wallpapers](wallpaper-picker/tests/README.md).

## Dados locais e documentação histórica

Preferências, notas persistentes do `ii`, conversas de IA e credenciais são
consultadas fora desta árvore, conforme [o guia do shell](ii/README.md).
As notas do painel `quick-notes` são salvas automaticamente em
`$XDG_STATE_HOME/quick-notes/notes.json` (padrão: `~/.local/state/quick-notes/notes.json`).
Relatórios de diagnóstico podem conter caminhos locais e informações da máquina.

Os documentos técnicos históricos do wallpaper são identificados como tal e
mantêm os resultados das respectivas datas. Eles não comprovam o funcionamento
na instalação de quem clonar este repositório. Os componentes incorporados
mantêm seus próprios arquivos de origem e licença junto ao código.
