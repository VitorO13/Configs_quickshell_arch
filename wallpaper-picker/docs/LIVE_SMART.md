# Live Preview e Smart Confirmation — 23/10/2026

> **Registro histórico — 23/10/2026.** Este documento descreve a entrega e a
> instalação inspecionadas naquela data. Resultados, versões, bibliotecas e
> backups citados não representam uma validação atual nem arquivos
> distribuídos no repositório. Consulte o [guia atual](../README.md), o
> [comportamento](COMPORTAMENTO.md) e os [testes](../tests/README.md).

## Estado da entrega

Código implementado sobre o seletor restaurado, sem recriar sua interface.
78 testes Python/Lua passaram, assim como as duas verificações QML offscreen.
A validação gráfica no compositor real está **pendente**, porque os sockets
Wayland e Hyprland retornam `Operation not permitted` neste ambiente.
Não se considera a homologação gráfica concluída com base nas simulações.

Backup anterior às alterações:
`~/Backups/wallpaper-picker-live-smart-20261023-132018/`.
São 136 arquivos com SHA256.json; a integridade foi verificada. Também foram
comparados 98 arquivos protegidos de Hyprland, barra II, taskbar, launchers,
configuração e associações: permaneceram idênticos.

## Inspeção e arquitetura existente

- `~/.local/bin/wallpaper-picker` mantém o IPC, `--no-duplicate` e as operações
  start/stop/toggle/close/apply/diagnose. Atalho existente: SUPER+ALT+W.
- `shell.qml` é um ShellRoot com um PanelWindow na camada Overlay, limitado
  por uma Region arredondada. Sua geometria, máscara, margem, animação reveal
  e a duração de saída de 300 ms foram preservadas.
- `Picker.qml` controla `selected` e `selectedPath`. Setas/A/D, scroll e cliques
  do Carousel continuam modificando a mesma seleção. O Carousel mantém até
  oito cartões vivos e sua animação de 280 ms. Busca, categorias e favoritos
  continuam disponíveis.
- `backend/service.py` continua sendo o único controlador de aplicações.
  Seu flock impede dois controladores. Há threads independentes para stdin,
  catálogo e eventos socket2; renderização e persistência continuam serializadas.
- `backend/apply.py` permanece idêntico ao backup: imagens usam awww com fade
  de 0,6 s; vídeos e projetos scene/video/web usam linux-wallpaperengine.
  Existe até um player próprio por output, com grupo, token de posse e controle
  exclusivo; vídeos locais usam o wrapper/cache já existente. Não se iniciou
  mpvpaper nem outro serviço. A detecção de backends conflitantes foi mantida.
- `state.json` mantém associações monitor/global/workspace, preferências por
  monitor+workspace e favoritos. `config.json` mantém fontes e opções.
  `applied.json` e `status.json` são telemetria de reprodução, não preferências.
- O roteamento existente e a recuperação de processos próprios foram preservados
  em assignments.py e processes.py. Não houve edição de atalhos, monitores,
  workspaces, autostart, barras, fontes, cores, blur ou transparência.

## Funcionamento

Abrir o seletor destaca a associação confirmada do monitor atual. Se um filtro
ocultar esse item, ele é limpo ao reabrir para tornar o confirmado visível.
Navegar pelo carrossel inicia o preview automaticamente; não existe botão de
ativação, miniatura ampliada ou janela extra.

`live_preview.py` separa três estados: confirmedWallpaper (associação salva),
selectedWallpaper (seleção solicitada) e previewWallpaper (aplicação concluída
pelo backend e comunicada ao QML). Nenhuma escolha provisória entra em state.json.
As telemetrias transitórias podem registrar o conteúdo realmente exibido.

Há debounce de 90 ms e uma caixa de entrada que substitui seleções pendentes.
A thread de stdin invalida a geração anterior mesmo durante preparação de
miniatura, cor ou engine. As verificações de destino existentes consultam essa
geração antes/depois das etapas que afetam o desktop. Não há um renderer
concorrente adicional. A interface QML e a animação do carrossel não esperam
subprocessos Python/FFmpeg.

Enter aguarda a seleção mais recente terminar de aplicar e a gravação ser
confirmada. Clique externo confirma o caminho que o backend informou como
exibido, descartando uma seleção posterior ainda na fila. Se o preview mudou
entre o clique e a leitura do comando, a confirmação é rejeitada e o seletor
continua aberto, em vez de salvar outro wallpaper silenciosamente.
Quando o conteúdo já está aplicado e o engine está saudável, confirmar não
reaplica nem reinicia o renderer.

A janela só fecha depois do reconhecimento de persistência. Falhas mantêm
uma mensagem no rodapé e permitem tentar novamente ou cancelar. Escape continua
funcionando durante preparação/confirmação enquanto o commit ainda não ocorreu.
O ponto de confirmação definitiva é o commit atômico das preferências; depois
dele, uma solicitação de cancelamento atrasada não desfaz uma escolha já salva.
Os botões de associação do menu mantêm seus escopos e permanecem com o menu aberto.

## Clique externo real, sem confirmação por foco

Wayland não entrega cliques de outras superfícies a um PanelWindow comum.
HyprlandFocusGrab não foi usado: seu `cleared` não distingue exclusivamente
cliques de outras causas, como substituição do grab ou desaparecimento da
superfície. Não há polling de foco, área fullscreen, leitura de /dev/input,
reprodução artificial de cliques, plugin C++ ou captura de teclado/scroll.

Na versão instalada, Hyprland 0.56.2 com configuração Lua, `hyprctl eval` permite
registrar callbacks temporários de mouse com handles próprios. São observados
os botões 272–279 com `non_consuming`, `transparent`, `ignore_mods` e
`submap_universal`; o evento continua para os clientes e os binds existentes.
Isso é observação de botões no compositor durante a sessão do seletor,
**não** um grab de entrada. Nenhum bind é acrescentado aos arquivos de configuração.
A compatibilidade precisa ser conferida graficamente nesta instalação.

O callback consulta a posição do cursor no próprio evento e a geometria lógica
da layer real, verificando namespace, PID, retângulo e cantos arredondados.
Um clique no outro monitor confirma a sessão do monitor-alvo do seletor.
Um clique interno não chama IPC. O callback só solicita IPC externo via
hl.exec_cmd, sem I/O bloqueante no loop do compositor. O token da sessão evita
que cliques atrasados confirmem uma nova abertura.

Os oito handles são removidos individualmente ao fechar. Não se usa hl.unbind
para remover binds por tecla, o que poderia remover atalhos do usuário. Uma
lease de 15 s elimina os callbacks se o seletor desaparecer. Um único timer
reutilizável fica dormente entre aberturas, evitando acumular timers no Lua.
A detecção é armada após a animação de abertura, com a geometria estabilizada.
Se a API for indisponível, aparece erro no rodapé e Enter/Escape continuam
operacionais; não se instala uma captura global como fallback.

Fontes primárias consultadas:
- https://quickshell.org/docs/v0.2.0/types/Quickshell.Hyprland/HyprlandFocusGrab/
- https://wiki.hypr.land/configuring/core/binds/
- https://raw.githubusercontent.com/hyprwm/Hyprland/v0.56.2/src/config/lua/objects/LuaLayerSurface.cpp
- Stubs instalados: /usr/share/hypr/stubs/hl.meta.lua.

## Monitores, workspaces e falhas

Preview altera somente o output-alvo. A confirmação global continua aplicando
a regra global existente aos dois outputs; isso só ocorre após confirmar.
O destino de uma sessão não segue o monitor que recebeu o clique externo.

Em modo workspace, a associação-alvo usa ID e chave estável. Se o usuário escolher
um workspace oculto no menu, a prévia fica preparada e só é desenhada quando esse
workspace estiver visível no monitor-alvo. Não se troca de workspace nem se
mostra seu wallpaper sobre outro workspace. Enter pode atribuir ao alvo oculto,
como os botões existentes; clique externo não confirma uma prévia inexistente.
O rodapé informa esse estado. Cancelar restaura o roteamento confirmado do
workspace que estiver efetivamente visível.

Desconexão cancela a sessão e a reconexão reaplica o estado persistido. Arquivo
removido ou erro de renderer restaura a rota confirmada/fallback existente.
Falhas não apagam associações. Projetos que já eram marcados como não suportados
(por exemplo presets dependentes) continuam com essa limitação.

Se o frontend desaparecer, a lease do preview expira após 15 s sem renovação;
a reconciliação do serviço ocorre a cada aproximadamente 2 s. Um encerramento
normal tenta restaurar antes de fechar players. Após uma morte forçada, o próximo
início usa state.json, recupera somente grupos próprios verificáveis e reaplica
as associações confirmadas. Não é possível garantir restauração enquanto o
controlador e o compositor estiverem simultaneamente indisponíveis.

A inicialização do engine segue a checagem já existente de 100 ms: ela confirma
que o processo iniciou, mas não é uma confirmação do primeiro frame pelo GPU.
A chegada visual de cenas pesadas/3D/web exige validação real; falhas posteriores
continuam detectadas pela reconciliação. O fade do awww continua em 0,6 s e não
é transformado em uma fila de aplicações concorrentes.

## Validação executada

Os comandos de código/testes abaixo partem da raiz do repositório atual.
Os resultados descritos pertencem à data deste registro; `compileall` gera cache
Python e não executa os testes. Comandos de reinício atuam na sessão real.

    python -B -m unittest discover -s wallpaper-picker/tests -v
    python -B wallpaper-picker/tests/verify_qml.py
    python -B wallpaper-picker/tests/verify_live_qml.py
    python -m compileall -q wallpaper-picker/backend

Foram 78 testes Python aprovados: 48 preexistentes, 24 de transação/concorrência,
2 do pipeline de mídia existente e 4 do observador/código Lua. O código Lua é
executado por lua com API de compositor simulada. A integração QML usa os
componentes e handlers reais, inclusive keyClick/mouseClick do QtTest, substitui
somente a superfície layer-shell por Window offscreen e a reprodução por um
backend simulado. O código de detecção no compositor não foi validado nativamente.

| Teste exigido | Executado automaticamente | Validação gráfica restante |
| --- | --- | --- |
| 1. Navegação com preview | Transações e setas QML | Ver o wallpaper real mudar |
| 2. Enter | QML, persistência e confirmação durante preparação | Ver permanência no desktop |
| 3. Clique externo | Lua real com hl simulado + endpoint QML | Clique em app, desktop, barras e monitor 2 |
| 4. Escape | Tecla QML e invalidação/restauração | Ver A→B→C→Escape→A |
| 5. Fechamento automático | QML e animação de saída | Conferir aparência da saída |
| 6. Reinício/persistência | Novo Service carrega preferências confirmadas | Reiniciar somente o picker |
| 7. Restauração anterior | Transação, fallback e QML | Ver retorno de imagem e animado |
| 8. Navegação rápida | 100 seleções coalescidas, invalidação em preparação | Scroll rápido/setas seguradas e fluidez |
| 9. Imagens/vídeos | Transição estática e pipeline local/scene/video/web | Reproduzir estático, vídeo e WE reais |
| 10. Dois monitores | Topologia simulada e escopo da aplicação | Observar monitor não alvo inalterado |
| 11. Workspaces | Alvos visíveis/ocultos e restauração | Mudar workspace e voltar |
| 12. Foco sem clique | Foco QML não chama confirmação | Alt+Tab e notificações reais |
| 13. Clique interno | mouseClick QtTest e Lua de hit-test | Categorias, miniaturas e menu |
| 14. Barras | 98 arquivos protegidos idênticos; nenhum kill/restart enviado | Usar barras enquanto picker está aberto |
| 15. Falha/recuperação | Lease, disco cheio, remoção, restart, posse e renderer | Encerrar só PID do backend do picker |

## Procedimento objetivo na sessão gráfica

1. Carregue o código com `wallpaper-picker stop` e `wallpaper-picker start`.
   Não use killall nem reinicie o Hyprland ou as barras.
2. Confirme A, abra com SUPER+ALT+W, navegue até B e C; observe o desktop e
   o monitor não alvo. Capture `sha256sum ~/.local/state/wallpaper-picker/state.json`
   antes/depois da navegação: deve ser igual. Escape deve devolver A.
3. Repita e confirme C com Enter. Abra novamente: C deve estar destacado.
   Reinicie só o picker e confira C novamente.
4. Navegue e clique fora sobre um app. O clique deve continuar funcionando no
   app, o picker deve fechar e o conteúdo exibido deve permanecer. Repita no
   desktop, nas barras, em cada monitor e com botão direito/meio.
5. Clique em várias miniaturas, categorias, favoritos e menu: isso não deve
   fechar nem confirmar. Use Alt+Tab e provoque uma notificação sem clique:
   a escolha temporária não deve virar persistente.
6. Segure setas e use scroll rápido. Ao parar, só o último item deve permanecer;
   o carrossel deve continuar fluido. Teste imagens, vídeo local e scene/video/web
   do Workshop. Confira a quantidade de engines por output: no máximo um próprio.
7. Em modo workspace, escolha um alvo visível e depois um oculto. O oculto não
   deve substituir o fundo do workspace atual; exiba o alvo para observar a prévia.
   Escape deve restaurar a associação correta. Teste também preferência de monitor.
8. Durante preview, desconecte o output-alvo e reconecte: a associação salva deve
   voltar, sem preview do monitor removido ser aplicado automaticamente ao outro.
9. Para falha controlada, use uma mídia de teste dentro de ~/Pictures/Wallpapers;
   remova somente esse arquivo durante a prévia. Para queda de serviço, identifique
   o filho backend/service.py da instância wallpaper-picker e envie SIGKILL somente
   a esse PID. O filho deve reiniciar e restaurar o estado salvo. Não sinalize
   engines ou processos Quickshell de outros componentes.
10. Ao terminar, confira `hyprctl configerrors` e o arquivo status.json. Nenhum
    callback com descrição `wallpaper-picker temporary outside click` deve continuar
    ativo após o seletor fechar; um timer Lua dormente é intencional e reutilizável.

## Arquivos e reversão

Modificados: Picker.qml, shell.qml e backend/service.py.
Adicionados: LiveController.qml; backend/live_preview.py;
backend/outside_clicks.py e .lua; testes test_live_preview.py,
test_outside_clicks.py e verify_live_qml.py; este documento e LIVE_SMART_REPORT.json.

O backup inclui `restore.py`. Para verificar sem alterar nada:

    python ~/Backups/wallpaper-picker-live-smart-20261023-132018/restore.py --check

Para reverter na sessão gráfica:

    wallpaper-picker stop
    python ~/Backups/wallpaper-picker-live-smart-20261023-132018/restore.py
    wallpaper-picker start

A reversão restaura apenas os três arquivos de código originais, remove os novos
arquivos desta entrega e seus callbacks próprios, preservando as preferências
atuais e as barras. Os arquivos substituídos também ficam guardados no backup.
As preferências anteriores estão separadamente em
`.local/state/wallpaper-picker/state.json` dentro do mesmo backup, caso se deseje
restaurar também as escolhas de wallpapers daquele momento.

## Atualização: navegação horizontal por scroll

A roda vertical move o carrossel horizontalmente: para baixo avança e para cima retorna. Rodas horizontais também são aceitas. O scroll funciona sobre as miniaturas, cabeçalho e área de pesquisa. A área expandida de configurações/workspaces conserva sua rolagem própria.

No touchpad, os deltas em pixels acompanham diretamente o movimento horizontal dos cartões. Ao parar por 180 ms, o item mais próximo é centralizado usando a animação existente. Rodas de alta resolução acumulam movimentos fracionários; mouse comum avança um item por passo. A direção respeita os deltas recebidos do sistema, incluindo a configuração de rolagem natural.

A seleção utiliza o mesmo sinal select do carrossel, mantendo Live Preview, Enter, clique externo e Escape. Setas, cliques, filtros e fechamento encerram o gesto quando necessário. Foram preservados layout, cores, dimensões e limite de oito cartões.

Validação: verify_qml.py cobre precisão fracionária, movimento contínuo em pixels, limites e filtro vazio; verify_live_qml.py usa mouseWheel real do QtTest para ambos os eixos, integração com o preview e separação do menu de workspaces. Os 78 testes Python/Lua continuam aprovados. Os testes QML são offscreen; a sensação física do touchpad deve ser conferida na sessão gráfica. Backup das alterações: ~/Backups/wallpaper-picker-antes-scroll-20261023-140318/.
