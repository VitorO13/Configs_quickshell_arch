# Prévia, confirmação e escopos

[Guia do painel](../README.md) · [Índice técnico](README.md)

Este guia descreve o fluxo implementado. Os registros de entrega de outubro e
novembro de 2026 estão separados no índice histórico.

## Seleção e confirmação

| Ação | Comportamento |
| --- | --- |
| Abrir | Destaca a associação confirmada do monitor selecionado |
| Navegar, clicar numa miniatura ou usar scroll | Solicita uma prévia, sem gravar a preferência definitiva |
| Enter | Confirma a seleção mais recente após concluir aplicação e persistência |
| Clique externo | Confirma a prévia informada pelo backend como exibida, descartando seleção posterior ainda na fila |
| Escape ou fechamento sem confirmação | Cancela a prévia e restaura o roteamento confirmado |
| Troca de foco sem clique | Não confirma a escolha |
| Botão de associação no menu | Confirma o escopo solicitado e pode manter o menu aberto |

A confirmação tem reconhecimento do backend. Falha de persistência mantém o
painel aberto com erro, sem anunciar que a preferência foi salva. O serviço usa
um debounce de seleção e invalida gerações antigas para evitar aplicar filas de
prévias obsoletas. Uma seleção provisória pode aparecer na telemetria, mas não
entra como preferência em `state.json`.

O scroll vertical navega horizontalmente pelo carrossel. Há suporte a deltas de
pixel do touchpad e roda horizontal. A região expandida de workspaces mantém
sua própria rolagem. Setas e cliques usam o mesmo fluxo de seleção.

## Escopos

- Global: regra compartilhada pelas saídas; confirmar pode atualizar mais de um monitor.
- Por monitor: mantém a associação daquela saída.
- Por workspace: segue a chave do workspace, com preferência opcional específica
  de monitor para esse workspace.

A prévia pertence a um destino definido ao abrir/configurar a sessão. Clicar em
outro monitor não transfere o destino. Um workspace oculto pode receber uma
associação, mas a prévia aguarda que ele esteja visível; não se troca de workspace
para exibi-la. A interface informa quando o alvo não está visível.

## Ciclo de vida e recuperação

`backend/service.py` é o controlador de decisões. `live_preview.py` coordena
transações; `assignments.py` resolve rotas; `apply.py` aplica a mídia;
`processes.py` registra os grupos próprios. O frontend não executa um segundo
renderer de wallpapers.

`state.json` contém preferências confirmadas. `status.json` e `applied.json` são
telemetria. Arquivo removido, erro de renderer ou desconexão podem cancelar a
prévia e restaurar a rota confirmada/fallback, mantendo as associações salvas.
Uma lease expira sessões cujo frontend desapareceu; o serviço reconcilia a
situação periodicamente.

A posse dos processos é verificada antes de encerrar grupos recuperados. Backends
externos de wallpaper podem causar conflito e ser recusados; iniciar mais um
renderer concorrente não corrige o problema.

A verificação inicial do engine confirma que o processo iniciou, sem garantir a
chegada do primeiro frame à GPU. Não há garantia de restauração imediata quando
o serviço e o compositor estiverem simultaneamente indisponíveis.

## Cliques externos

O observador registra handles temporários via API Lua do Hyprland, verifica a
geometria e o PID da layer e solicita o IPC com um token de sessão. Os binds são
não consumidores: o clique continua para a aplicação de destino. Os handles são
removidos individualmente ao fechar e expiram caso o painel desapareça.

A compatibilidade depende das APIs presentes no compositor. Se o observador
falhar, a interface apresenta erro; Enter e Escape continuam sendo os controles
principais de confirmação/cancelamento.

## Conferência manual

Use uma mídia de teste e anote a associação confirmada antes de começar:

1. Navegue por duas prévias e pressione Escape; confira o retorno ao confirmado.
2. Confirme com Enter e reabra; a escolha deve estar destacada.
3. Navegue e clique fora; confira a confirmação e a entrega normal do clique ao destino.
4. Clique dentro e mude apenas o foco; isso não deve confirmar.
5. Confira os escopos com dois monitores e workspaces visíveis/ocultos.
6. Teste uma imagem, um vídeo e um projeto compatível com o engine instalado.

Essa conferência altera o wallpaper real. Ela não foi concluída como parte da
revisão documental. Veja os [resultados registrados](../../docs/DESENVOLVIMENTO.md)
e a [cobertura automatizada](../tests/README.md).
