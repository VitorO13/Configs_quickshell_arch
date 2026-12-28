# Auditoria final — 22/10/2026

> **Registro histórico — 22/10/2026.** Este documento descreve a entrega e a
> instalação inspecionadas naquela data. Resultados, versões, bibliotecas e
> backups citados não representam uma validação atual nem arquivos
> distribuídos no repositório. Consulte o [guia atual](../README.md), o
> [comportamento](COMPORTAMENTO.md) e os [testes](../tests/README.md).

Este documento descreve a arquitetura final e substitui, nos pontos alterados,
os registros históricos INTEGRATION.md e WORKSPACES.md.

## Resultado e arquitetura

Existe um único ponto de decisão: backend/service.py. Ele recebe as ações do
seletor, do seletor legado do II e os eventos do Hyprland, e serializa as aplicações.
O launcher conserva --no-duplicate e o serviço conserva flock exclusivo. A
recuperação de processos e o único listener de wallpaper só começam após o flock.

O processo Python contém três threads auxiliares: leitura do stdin, indexação
incremental e socket2 Hyprland. Elas não decidem nem aplicam wallpapers; enviam
trabalho para a fila do controlador. Listeners do próprio II para barra/janelas
continuam necessários e não foram removidos.

Roteamento: preferência monitor+workspace → associação portátil do workspace →
padrão do monitor → global/initial_wallpaper → fallback local. O modo escolhido
controla quais dessas associações são usadas. IDs numéricos de workspace são
globais no Hyprland; workspaces nomeados usam também uma chave estável pelo nome.
Não há superfícies Wayland vinculadas artificialmente a workspaces: apenas a saída
cujo workspace ativo mudou recebe o wallpaper correspondente.

awww-daemon é o renderizador estático, compartilhado se já existir. Há até um
processo linux-wallpaperengine próprio por saída animada visível; o engine web
pode ter helpers Chromium, necessários à reprodução. Workspaces ocultos não
mantêm engines. WE Manager não é usado como API ou controlador.

## Problemas corrigidos

- Varredura a cada três segundos e releitura integral dos project.json: agora há
  cache compartilhado limitado a 1024 metadados, inclusive erros de parsing,
  invalidado pela assinatura do arquivo. Itens de catálogo inalterados são
  reutilizados. A varredura padrão é de 15 s; alterar a configuração força nova
  varredura. Trocar workspace não dispara varredura nem parseia os 150 projetos.
- --help do engine repetido em cada troca: cache por assinatura do executável
  e, no pacote portátil, também do linux-wallpaperengine.bin.
- Miniaturas com nome temporário concorrente: geração sincronizada por chave,
  mantendo os JPEGs persistentes de 384×216 no cache Linux. Um erro por arquivo
  não derruba o catálogo; permissões e diretórios ilegíveis são informados.
- Rotina antiga de conversão de vídeo para GIF removida. Vídeos usam o original,
  com pequeno JSON e symlink no cache quando precisam de um projeto wrapper.
- Metadados completos e lista inteira enviados em todo evento: dados completos
  ficam no backend; a interface recebe itens sem metadata apenas ao mudar a
  revisão do catálogo. Status posteriores são incrementais. Estado idêntico não
  gera emissão ou escrita; applied.json é escrito apenas quando muda.
- fsync de telemetria transitória: removido de status/applied/cache; a substituição
  continua atômica. Associações e registros de posse continuam duráveis, com fsync.
  Falhar ao escrever status não interrompe o fluxo da interface.
- 150 conjuntos de cartões/imagens no carrossel: janela de no máximo oito, com
  mesmos índices, geometria, cores e animações. Fechado, o seletor libera os cartões.
- Espera fixa de 700 ms na partida do engine: substituída por verificação inicial
  de 100 ms. Isso reduz a espera imposta pelo controlador, sem afirmar que a
  renderização estará pronta em 100 ms. Falhas posteriores são detectadas na
  reconciliação de 2 s; a checagem do daemon estático continua espaçada em 8 s.
- Quatro pgrep por aplicação: substituídos por inspeção de /proc, com reutilização
  curta do resultado. Engine externo ou scripts antigos são informados, nunca
  encerrados por esse mecanismo de detecção.
- Queda inesperada do controlador: Quickshell tenta reiniciar seu filho após 2 s.
  Engines próprios são registrados com PID, início do processo e token herdado
  no ambiente. Sob flock, a nova instância só recupera grupos cuja posse possa
  verificar. PID reaproveitado ou token incorreto não autoriza sinal algum.
  Helpers órfãos no mesmo grupo também exigem verificação de posse.
- Pedidos durante a inicialização podiam se perder: fila limitada no QML aguarda
  a primeira resposta do backend. Um monitor desconectado é substituído na
  seleção por uma saída real disponível.
- Configuração inválida podia desativar fontes silenciosamente: o worker preserva
  a última configuração válida e informa o erro. Em partida com configuração
  inválida, usa defaults seguros e informa o erro, sem reescrever config.json.
- state.json inválido podia ser sobrescrito: agora fica preservado; a interface
  informa o erro e bloqueia mutações persistentes até corrigir e reiniciar.
  Commit de associações que falha restaura também o estado anterior em memória.
- Nome do conector alterado: preferências são copiadas usando serial, make e
  model inequívocos. Sem serial confiável, não há adivinhação; associações antigas
  ficam salvas e é possível atribuir novamente pelo menu. Renomes consecutivos
  seguem a preferência mais recente, preservando os mapas antigos.
- switchwall.sh do II podia matar/iniciar mpvpaper e recriar um autostart concorrente:
  removidas essas ações. Ele encaminha a reprodução ao mesmo controlador via
  wallpaper-picker apply e preserva suas rotinas de tema e extração de prévia.
  --noswitch não solicita alteração da reprodução.
- A tela de bloqueio do II podia tentar abrir project.json como imagem: usa a
  prévia do projeto ou thumbnail. A imagem oculta do II também deixa de ser
  decodificada enquanto o controlador gerencia o fundo desbloqueado; continua
  disponível durante bloqueio e sua animação de desbloqueio.

## Serviços e inicialização

Não foi adicionado serviço systemd nem um segundo daemon controlador.

| Componente | Função |
| --- | --- |
| quickshell -c wallpaper-picker | Interface e ciclo de vida do filho Python |
| backend/service.py | Único controlador de decisões, fila e persistência |
| awww-daemon | Renderização estática; aproveitado se já existir |
| linux-wallpaperengine | Renderização animada, uma raiz de processo por saída |
| Quickshell II / dock Windows | Componentes independentes preservados |

hyprland.lua carrega custom.execs uma vez via require. O autostart já presente
em ~/.config/hypr/custom/execs.lua chama wallpaper-picker start. O restore de
vídeo atualmente contém somente comentários e o fluxo de tema não o regenera.
workspace-wallpaper.sh e wallpaper.sh antigos não estão ligados ao autostart
inspecionado. Se forem iniciados manualmente, a detecção de conflito os informa;
eles não são encerrados automaticamente. O mesmo vale para um engine iniciado
manualmente pelo WE Manager. A inspeção é de configuração; não foi possível
confirmar a lista completa de processos da sessão gráfica a partir deste sandbox.

## Biblioteca e dados originais

A biblioteca Windows é acessada diretamente por caminhos absolutos com espaços.
Não foi copiado, movido, baixado ou modificado nenhum wallpaper original pelo código.
As escritas de projeto/miniaturas/estado ficam no Linux. A rotina de reprodução não
usa shell para interpolar caminhos. O teste do launcher usa espaços, apóstrofo,
Unicode e texto literal $(...) e confirma a preservação do argumento.

150 entradas: 123 scene, 26 video e um preset dependente, ainda identificado como
não integrado na atribuição pelo seletor. Todas as 150 prévias estão disponíveis.
scene/3D/video/web são encaminhados ao engine conforme o tipo e suas limitações;
compatibilidade real de shaders, scripts e web continua dependente do engine.
Nenhum projeto web ou cena 3D foi renderizado nesta auditoria.

Na medição executada com miniaturas existentes, a varredura inicial levou 0,043 s
com 150 leituras de project.json; a incremental levou 0,026 s com zero leituras
adicionais. Esses tempos medem indexação neste ambiente, não o início gráfico.
SHA-256 dos 150 project.json antes e depois da varredura permaneceu igual.
Não houve benchmark real de CPU/GPU ou medição de memória residente; a redução de
objetos QML foi verificada por contagem efetiva em instância isolada.

## Operação

Reinicie somente o seletor/controlador, sem reiniciar barra, dock ou Hyprland:

```sh
~/.local/bin/wallpaper-picker stop
~/.local/bin/wallpaper-picker start
~/.local/bin/wallpaper-picker toggle
```

No menu ···, escolha o monitor, escolha “Atual” ou outro workspace e pressione
“Atribuir ao workspace”. Isso ativa o modo por workspace. Enter usa o modo atual.

Para padrões independentes, escolha o monitor, o wallpaper e “Atribuir ao monitor”.
Repita no outro monitor e escolha “Por monitor”. Se estiver em “Por workspace”,
esses padrões servem como fallback para workspaces sem associação própria.

A opção “Preferência deste monitor para o workspace” cria uma exceção desse par.
Sem ela, a associação acompanha o workspace quando ele muda de monitor.
“Wallpaper global” / “Por monitor” / “Por workspace” preservam as associações dos
outros modos. “Atribuir global” aplica o mesmo wallpaper às saídas.

Configuração opcional em ~/.config/wallpaper-picker/config.json:
engine_fps (1–60, atual 30), catalog_interval (5–300 s, padrão 15), engine_path,
engine_assets, directories, workshop_directories e fallback_wallpaper.

Associações: ~/.local/state/wallpaper-picker/state.json.
Diagnóstico: wallpaper-picker diagnose. Logs: ~/.local/state/wallpaper-picker/engine-*.log.
players.json é registro de posse transitório; não deve ser editado para atribuições.

## Verificação efetivamente executada

Os comandos de código/testes abaixo partem da raiz do repositório atual.
Os resultados descritos pertencem à data deste registro; `compileall` gera cache
Python e não executa os testes. Comandos de reinício atuam na sessão real.

- 48 testes Python passaram, incluindo os das duas tarefas anteriores.
- Cache incremental/negativo, concorrência de miniaturas, caminhos especiais,
  corrupção/permissão de JSON, rollback de commit e stream sem escrita de status.
- Coordenação com Hyprland simulado: 1→2→3→1, dois monitores, retorno rápido,
  hotplug, workspace movido, persistência, origem removida/restaurada e falha do engine.
- Recuperação de posse com um subprocesso Python real criado pelo teste, sem
  usar engine gráfico: encerramento do filho registrado e recusa de token forjado.
- Instância Quickshell offscreen: atribuição ao workspace escolhido, índice 149,
  máximo de oito cartões para 150 itens, zero cartões fechado e expressão real
  de escolha da prévia de bloqueio do II.
- compileall Python, bash -n dos dois scripts alterados, JSON dos três arquivos
  de configuração existentes e luac -p dos autostarts Lua inspecionados.
- Catálogo real com 150 projetos/150 prévias e verificação de hash dos JSONs.

Reprodução:

```sh
python -B -m unittest discover -s wallpaper-picker/tests -v
python -B wallpaper-picker/tests/verify_qml.py
python -m compileall -q wallpaper-picker/backend
bash -n wallpaper-picker/scripts/wallpaper-picker
bash -n ii/scripts/colors/switchwall.sh
~/.local/bin/wallpaper-picker diagnose
```

Limitações observadas: hyprctl monitors/workspaces/configerrors não acessaram o
socket (“Couldn't set socket timeout (2)”), e awww query retornou “Operation not
permitted”. qmllint retornou 255 sem diagnóstico; não foi contado como sucesso.
O IPC da instância offscreen também não pôde abrir seu socket, mas os componentes
carregaram e terminaram com AUDIT_QML_OK. Nenhuma instância gráfica existente foi
reiniciada ou encerrada nesta auditoria.

Permanecem pendentes na sessão real: reprodução estática/3D/web/vídeo, sobreposição
entre camadas, aparência nos dois monitores, transições, hotplug físico, troca
pela barra/mouse e reinício completo da sessão. A simulação de unmount remove
arquivos temporários; a partição Windows real não foi desmontada.

## Inventário de arquivos desta auditoria

Base ~/.config/quickshell/wallpaper-picker/:

Criados: backend/metadata.py, backend/processes.py, tests/test_audit.py,
tests/verify_qml.py, AUDIT.md e AUDIT_REPORT.json.

Modificados: shell.qml, Picker.qml, Carousel.qml, backend/catalog.py,
backend/engine.py, backend/storage.py, backend/assignments.py, backend/service.py,
backend/apply.py, backend/diagnose.py, tests/test_workspaces.py, tests/test_integration.py,
INTEGRATION.md e WORKSPACES.md.

Fora dessa base:

- ~/.local/bin/wallpaper-picker
- ~/.config/quickshell/ii/scripts/colors/switchwall.sh
- ~/.config/quickshell/ii/modules/ii/background/Background.qml

Autostart, regras/atalhos Hyprland, barra, dock, config.json e associações existentes
não receberam edição manual por esta auditoria. A migração/atualização de estado
continua a cargo do controlador quando ele iniciar.

## Restaurar o estado anterior à auditoria

Backup completo dos arquivos abrangidos, feito antes das alterações:
~/.local/state/wallpaper-picker/backups/audit-20261022-160847/.
Inclui manifest.json e cópias do projeto, dos dois arquivos II, launcher,
configuração e associações.

Os comandos abaixo guardam a instalação auditada antes de restaurar as cópias.
Execute-os somente se decidir desfazer esta auditoria:

```sh
~/.local/bin/wallpaper-picker stop
backup="$HOME/.local/state/wallpaper-picker/backups/audit-20261022-160847"
retained="$HOME/.local/state/wallpaper-picker/retained-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$retained"
cp -a "$HOME/.local/state/wallpaper-picker/state.json" "$retained/state.json"
cp -a "$HOME/.local/bin/wallpaper-picker" "$retained/launcher"
cp -a "$HOME/.config/quickshell/ii/scripts/colors/switchwall.sh" "$retained/switchwall.sh"
cp -a "$HOME/.config/quickshell/ii/modules/ii/background/Background.qml" "$retained/Background.qml"
mv "$HOME/.config/quickshell/wallpaper-picker" "$retained/wallpaper-picker"
cp -a "$backup/.config/quickshell/wallpaper-picker" "$HOME/.config/quickshell/wallpaper-picker"
cp -a "$backup/.local/bin/wallpaper-picker" "$HOME/.local/bin/wallpaper-picker"
cp -a "$backup/.config/quickshell/ii/scripts/colors/switchwall.sh" "$HOME/.config/quickshell/ii/scripts/colors/switchwall.sh"
cp -a "$backup/.config/quickshell/ii/modules/ii/background/Background.qml" "$HOME/.config/quickshell/ii/modules/ii/background/Background.qml"
~/.local/bin/wallpaper-picker start
```

Esses comandos conservam as associações atuais. Para recuperar também exatamente
as associações anteriores, pare o seletor, copie o state.json do mesmo backup para
~/.local/state/wallpaper-picker/state.json e inicie-o novamente. A cópia atual fica
no diretório retained criado acima. Nenhum comando de restauração toca na biblioteca
Windows. A restauração reintroduz o comportamento anterior, inclusive as limitações
corrigidas nesta auditoria.
