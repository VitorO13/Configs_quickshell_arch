# Wallpapers por workspace — registro histórico

> **Registro histórico — 22/10/2026.** Este documento descreve a entrega e a
> instalação inspecionadas naquela data. Resultados, versões, bibliotecas e
> backups citados não representam uma validação atual nem arquivos
> distribuídos no repositório. Consulte o [guia atual](../README.md), o
> [comportamento](COMPORTAMENTO.md) e os [testes](../tests/README.md).

## Configurar os 10 workspaces

Abra o seletor com Super+Alt+W e o menu ··· (ou M). Os destinos 1 a 10
ficam disponíveis mesmo antes de abrir os workspaces no Hyprland.
Escolha o wallpaper no carrossel, clique no número do workspace e em
“Atribuir ao workspace”. Repita para cada destino. A atribuição ativa o modo
por workspace e persiste após reiniciar. ● indica uma atribuição salva;
○ indica uso do padrão. O contador mostra quantos dos 10 destinos já foram
configurados. A prévia de um workspace oculto só aparece quando ele fica
visível. Deixe a preferência de monitor desmarcada para o wallpaper acompanhar
o workspace entre monitores.

## Implementação original — Tarefa 2

Estado final após a Tarefa 3: veja [AUDIT.md](AUDIT.md). Este arquivo registra a entrega anterior.

Implementação sobre o seletor existente, em 22/10/2026.

## Como usar

Reinicie somente o seletor para carregar o backend atualizado:

```sh
~/.local/bin/wallpaper-picker stop
~/.local/bin/wallpaper-picker start
~/.local/bin/wallpaper-picker toggle
```

Selecione um wallpaper no carrossel e abra o menu ··· (ou M).

- Escolha o monitor na primeira linha.
- Escolha “Atual” ou um workspace disponível na lista horizontal.
- “Atribuir ao workspace” salva a associação e ativa o modo por workspace.
  Para um workspace que não está visível, a atribuição fica salva sem mudar
  o workspace do usuário e será aplicada quando ele ficar visível.
- “Preferência deste monitor para o workspace” cria uma exceção para esse par.
  Desmarcar essa opção e atribuir novamente salva a associação portátil e
  remove a exceção do monitor selecionado.
- “Atribuir ao monitor” salva seu wallpaper padrão. Se o modo atual for por
  workspace, ele permanece ativo; workspaces com associação própria continuam
  usando-a. Nos outros modos, esse botão ativa o modo por monitor.
- “Atribuir global” salva e ativa um wallpaper para todas as saídas.
- As opções Wallpaper global / Por monitor / Por workspace mudam o comportamento
  sem apagar associações e sem reiniciar um wallpaper que já esteja correto.

Enter atribui ao escopo do modo atual. No modo workspace, usa o workspace
selecionado no menu, ou o atual do monitor quando a opção “Atual” estiver ativa.
O menu permanece aberto após atribuir para mostrar o resultado.
O rodapé mostra monitor, workspace ativo e wallpaper desejado; o menu mostra
explicitamente o workspace selecionado e sua associação efetiva. Erros/fallback
aparecem na linha de status inferior.

## Roteamento e persistência

O JSON existente ~/.local/state/wallpaper-picker/state.json migra para versão 2
no próximo início do serviço, preservando modo, favoritos e associações anteriores.

Campos:

```json
{
  "version": 2,
  "mode": "workspace",
  "global": "/caminho/padrao.png",
  "monitors": {"MONITOR_A": "/caminho/padrao-monitor.png"},
  "workspaces": {"1": "/caminho/A.png", "2": "/biblioteca/B/project.json"},
  "workspace_monitors": {"MONITOR_A": {"2": "/biblioteca/C/project.json"}},
  "favorites": []
}
```

MONITOR_A é apenas ilustrativo. O código consulta os nomes reais pelo Hyprland.
IDs numéricos de workspace são globais na instância Hyprland, portanto a
associação portátil usa o ID, sem inventar uma numeração local por monitor.
Preferências por monitor usam mapas separados e não colidem com esse ID.
Para workspaces nomeados com IDs negativos gerados por sessão, a chave estável
é name:NOME; comandos da interface continuam transportando o ID real e uma
chave de confirmação. Workspaces especiais/scratchpads não são alvos; abrir
um deles mantém o fundo do workspace normal da saída. Renomear um workspace
nomeado equivale a uma nova identidade persistente; a associação antiga permanece
salva e pode ser reatribuída pelo seletor.

Prioridade no modo por workspace:

1. Preferência do par monitor + workspace.
2. Associação portátil do workspace.
3. Wallpaper padrão do monitor.
4. Wallpaper global, initial_wallpaper ou fallback_wallpaper.

Ao criar uma preferência específica sem associação portátil anterior, o sistema
salva também uma associação portátil inicial. Assim o workspace leva um wallpaper
quando é movido para outra saída. Uma preferência já configurada na saída de
destino tem prioridade. Nenhuma associação é removida no hotplug ou no unmount.

A persistência valida tipos, IDs/chaves e caminhos absolutos, descarta entradas
inválidas e preserva as válidas. Cada escrita usa arquivo temporário exclusivo,
flush/fsync, os.replace e fsync do diretório; o arquivo antigo permanece íntegro
se a substituição falhar. O serviço mantém seu flock para impedir duas instâncias.

## Eventos e execução

Hyprland instalado: pacote 0.56.2-4, consultado via pacman -Q hyprland.
O socket gráfico não está acessível neste ambiente; hyprctl version/monitors
retornaram “Couldn't set socket timeout (2)”. A lista de eventos foi conferida
na documentação oficial e nos nomes presentes no binário instalado.

Referência: https://wiki.hypr.land/IPC/
Identidade de workspaces nomeados: https://github.com/hyprwm/Hyprland/discussions/14520

O listener usa .socket2.sock, reconecta após perda do socket e acompanha:
workspace/workspacev2, focusedmon/focusedmonv2, moveworkspace/moveworkspacev2,
monitoradded/monitoraddedv2, monitorremoved, createworkspace/createworkspacev2,
destroyworkspace/destroyworkspacev2, renameworkspace e configreloaded.

Eventos são sinais de atualização; seus payloads não são usados como estado
final. O serviço consulta hyprctl -j monitors e hyprctl -j workspaces. Eventos
consecutivos são agrupados por uma flag pendente; a fila serializa aplicações.
Há reconciliação periódica a cada oito segundos como recuperação adicional.
Isso funciona independentemente de mouse, barra, teclado ou comandos externos.

Cada saída é comparada com o wallpaper já aplicado e com a saúde do seu engine.
Só saídas cujo wallpaper mudou, cujo processo falhou ou que foram reconectadas
recebem aplicação. Foco sozinho não reinicia wallpapers. Desconectar uma saída
encerra apenas seu processo próprio e mantém associações em disco.

Durante a preparação e a inicialização de cenas, o serviço reconsulta o workspace
real. Se ele mudou, cancela o trabalho obsoleto e enfileira reconciliação imediata,
sem impor cooldown ou fallback a um workspace que já não está visível. Se a troca
já alterou a saída, invalida o estado aplicado para restaurar inclusive um retorno
ao wallpaper anterior. Durante a inicialização do engine, essa checagem ocorre
em intervalos de aproximadamente 100 ms, acrescidos do tempo de IPC.

Somente o workspace normal visível de cada saída é renderizado; workspaces ocultos
não mantêm engines. No máximo um processo de renderização próprio por monitor,
com awww transparente na saída animada. A implementação não tenta vincular
superfícies Wayland a workspaces. A coordenação awww/engine da Tarefa 1 é mantida.
Configuração opcional de FPS: engine_fps em ~/.config/wallpaper-picker/config.json,
atualmente 30, limitado a 1–60. O tempo real de início depende do projeto/GPU.

Uma falha preserva a associação solicitada, aplica o fallback local e permite
nova tentativa. A biblioteca indisponível também é indicada no seletor.
A recuperação após remount acontece na reconciliação periódica ou próximo evento.

## Inicialização

O autostart existente ~/.config/hypr/custom/execs.lua já executa
wallpaper-picker start no evento hyprland.start. O launcher usa --no-duplicate.
Não foi criado serviço novo nem alterado o autostart, a barra, o dock ou o Hyprland.

Backup anterior à Tarefa 2:
~/.local/state/wallpaper-picker/backups/workspace-20261022-155716/.
Inclui o projeto anterior e o state.json, que não foi substituído manualmente.

## Arquivos desta tarefa

Base ~/.config/quickshell/wallpaper-picker/:

- Alterados: Picker.qml, shell.qml, backend/service.py, backend/apply.py,
  backend/hypr.py, backend/storage.py, backend/diagnose.py,
  tests/test_integration.py e INTEGRATION.md.
- Adicionados: AssignmentPanel.qml, backend/assignments.py,
  tests/test_workspaces.py e WORKSPACES.md.

## Testes executados

Os comandos de código/testes abaixo partem da raiz do repositório atual.
Os resultados descritos pertencem à data deste registro; `compileall` gera cache
Python e não executa os testes. Comandos de reinício atuam na sessão real.

```sh
python -B -m unittest discover -s wallpaper-picker/tests -v
python -m compileall -q wallpaper-picker/backend
```

28 testes passaram, com Hyprland e processos simulados nos testes de coordenação:

- 1 → 2 → 3 → 1, incluindo estático → animado → estático.
- Trocas independentes em ambas as saídas.
- Foco e eventos repetidos sem reaplicação.
- Mudanças rápidas, incluindo retorno antes de iniciar renderização e cancelamento
  de engine obsoleto durante a inicialização.
- Workspace movido entre monitores, com e sem preferência de destino.
- Hotplug com encerramento apenas do processo da saída desconectada.
- Atribuição a workspace oculto e restauração do estado em nova instância Service.
- Origem removida/restaurada, fallback sem apagar associações.
- Falha de renderização preservando a atribuição recém-salva.
- Defaults por monitor, modo global, favoritos e migração do estado anterior.
- Validação e falha simulada de substituição atômica do JSON.
- Leitura fragmentada de eventos socket2 e agrupamento de eventos consecutivos.

Uma instância Quickshell offscreen isolada carregou Picker, Carousel, Theme e
AssignmentPanel em estado expandido. O teste confirmou o workspace atual,
a associação exibida e o comando enviado ao escolher outro workspace e atribuir.
O IPC dessa instância isolada não pôde criar socket no sandbox, mas o teste de
componentes QML carregou e terminou com WORKSPACE_QML_TEST_OK.

Pendentes na sessão gráfica real: inspeção de layout/cliques nos dois monitores,
reprodução 3D/vídeo/web, ordem de superfícies, transições e latência observada,
hotplug físico e reinício da sessão. O teste de indisponibilidade remove apenas
arquivos temporários; a partição Windows real não foi desmontada. Nenhum processo
da barra/dock nem a instância gráfica do seletor foi interrompido por estes testes.
