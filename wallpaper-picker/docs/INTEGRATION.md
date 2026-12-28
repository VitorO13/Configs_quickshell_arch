# Integração Wallpaper Engine

> **Registro histórico — 22/10/2026.** Este documento descreve a entrega e a
> instalação inspecionadas naquela data. Resultados, versões, bibliotecas e
> backups citados não representam uma validação atual nem arquivos
> distribuídos no repositório. Consulte o [guia atual](../README.md), o
> [comportamento](COMPORTAMENTO.md) e os [testes](../tests/README.md).

Estado final após a Tarefa 3: veja [AUDIT.md](AUDIT.md). Este arquivo registra a entrega anterior.

Atualização da Tarefa 2: veja [WORKSPACES.md](WORKSPACES.md) para os novos controles,
roteamento por workspace, estado versão 2 e testes atuais. O restante deste arquivo
registra a entrega original da Tarefa 1.

Implementada em 22/10/2026 no seletor personalizado existente. O atalho
SUPER+ALT+W e o autostart em hypr/custom/execs.lua continuam usando wallpaper-picker.
O seletor padrão do Illogical Impulse continua independente.

## Arquivos

Alterados: Picker.qml, Carousel.qml, shell.qml; backend/catalog.py,
backend/apply.py, backend/service.py, backend/storage.py, backend/diagnose.py;
~/.config/wallpaper-picker/config.json.
Adicionados: backend/engine.py, tests/test_integration.py e este documento.
Backup anterior: ~/.local/state/wallpaper-picker/backups/20261022-154913/.
Nenhuma configuração da barra, dock ou Hyprland foi alterada.

## Arquitetura e uso

O serviço Python serializa aplicações e consulta monitores via hyprctl monitors -j,
com eventos do socket Hyprland e reconciliação periódica. O modo por workspace
existente permanece disponível no menu ···, assim como os monitores (também Tab).

O catálogo agrega pastas locais e workshop_directories. Cada project.json fornece
ID da pasta, título, tipo normalizado, arquivo, preview e metadata completa.
A partição Windows é somente lida. Miniaturas ficam em ~/.cache/wallpaper-picker.
Vídeos locais recebem apenas um project.json e um link simbólico nesse cache;
não são mais convertidos em GIF no fluxo de aplicação.

Categorias Todos, Estáticos e Wallpaper Engine filtram o mesmo carrossel.
Pesquisar por nome filtra o catálogo; a estrela junto à pesquisa salva/remove o
item selecionado dos favoritos; a estrela junto às categorias filtra favoritos.
Favoritos são persistidos no state.json existente, sem mudar escolhas por monitor.
O título selecionado aparece no cabeçalho e o tipo sobre cada prévia.

awww mantém a transição fade anterior para imagens. Para projetos animados, o
controlador limpa apenas o output escolhido com transparência e inicia um engine
na camada background. Existe um processo por monitor e um arquivo de controle
exclusivo. A troca para estático envia a imagem antes de encerrar o engine daquele
output. Somente grupos de processos iniciados pelo controlador recebem sinais.
Logs: ~/.local/state/wallpaper-picker/engine-*.log.

Descoberta do engine: engine_path opcional, PATH ou o portátil instalado em
~/.local/share/linux-wallpaperengine-kde/linux-wallpaperengine.
A CLI é validada com --help antes de iniciar. engine_fps limita FPS (30 por padrão).
engine_assets pode substituir o caminho dos assets da instalação Windows.
O helper web está instalado; sua presença é validada para projetos web.
Cenas, inclusive 3D, vídeos e web são encaminhados ao engine; a compatibilidade
de shaders, scripts e recursos de cada projeto depende do engine instalado.
Referência consultada: https://github.com/Almamu/linux-wallpaperengine/blob/main/README.md
A sintaxe efetivamente usada foi confirmada pelo --help local.

Biblioteca real: 150 entradas, 123 cenas, 26 vídeos e 1 preset (3602257983).
O preset depende de 2599696783 e fica identificado como preset; sua aplicação é
recusada com uma mensagem, pois a resolução de presets não foi integrada.
Todos os 150 previews foram lidos e as miniaturas foram geradas no Linux.

Uma origem ausente ativa fallback_wallpaper, que aponta para uma imagem local
já existente. A escolha persistida permanece intacta e é restaurada quando a
origem retorna. A indisponibilidade da biblioteca aparece no painel. Falhas de
inicialização/reprodução também recebem fallback e tentativa posterior.

## Conflitos encontrados

workspace-wallpaper.sh e wallpaper.sh contêm comandos awww que competiriam com
o seletor, mas não foram encontrados no autostart ativo inspecionado. O backend
já detectava esses scripts e hyprpaper/swww-daemon/mpvpaper; essa proteção foi
preservada. Engines externos também são detectados, sem encerrá-los.
Se o WE Manager estiver reproduzindo algo, encerre essa reprodução por ele.
O script __restore_video_wallpaper.sh do autostart contém somente comentários.
A barra do Illogical Impulse e o dock Windows têm inicializações independentes.

## Reinício e verificação

Os comandos de código/testes abaixo partem da raiz do repositório atual.
Os resultados descritos pertencem à data deste registro; `compileall` gera cache
Python e não executa os testes. Comandos de reinício atuam na sessão real.

Na sessão gráfica, reinicie somente o seletor:

    ~/.local/bin/wallpaper-picker stop
    ~/.local/bin/wallpaper-picker start
    ~/.local/bin/wallpaper-picker toggle

Não é necessário reiniciar Hyprland, a barra ou o dock. O Quickshell pode recarregar
QML automaticamente; o backend Python precisa ser reiniciado para carregar mudanças.

Testes reproduzíveis:

    python -B -m unittest discover -s wallpaper-picker/tests -v
    python -m compileall -q wallpaper-picker/backend
    ~/.local/bin/wallpaper-picker diagnose

Oito testes passaram: metadados/capitalização, biblioteca ausente/JSON inválido,
referências restritas ao projeto, sinais apenas para processo próprio, transição
estática, argumentos do engine por output, fallback preservando seleção e favoritos.
O catálogo real foi indexado com 150 entradas e 150 previews, sem erros.
Picker/Carousel/Theme carregaram em uma instância Quickshell isolada offscreen.
O qmllint instalado retornou 255 sem diagnóstico, inclusive para cada arquivo;
não foi considerado uma validação bem-sucedida.

O ambiente de execução não consegue conectar ao socket Hyprland nem escrever no
runtime da sessão. Não foi reiniciada a instância gráfica existente. Permanecem
pendentes: inspeção visual, aplicação real em ambos os monitores, ordenação das
superfícies awww/engine, troca estático↔animado, hotplug/workspaces e renderização
real de cenas 3D/web. Os testes de coordenação usam processos simulados.
