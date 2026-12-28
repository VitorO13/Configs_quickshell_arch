# Documentação técnica de wallpaper-picker

[Guia do painel](../README.md) · [Desenvolvimento](../../docs/DESENVOLVIMENTO.md)

## Documentação de uso atual

| Documento | Conteúdo |
| --- | --- |
| [README do painel](../README.md) | Dependências, configuração, comandos e dados |
| [COMPORTAMENTO.md](COMPORTAMENTO.md) | Prévia, confirmação, escopos e falhas |
| [README dos testes](../tests/README.md) | Execução e limites dos verificadores |

## Registros históricos

| Documento | Data e conteúdo |
| --- | --- |
| [INTEGRATION.md](INTEGRATION.md) | 22/10/2026: integração original do engine |
| [WORKSPACES.md](WORKSPACES.md) | 22/10/2026: associações e ciclo de vida por workspace |
| [AUDIT.md](AUDIT.md) | 22/10/2026: auditoria de arquitetura e regressões |
| [LIVE_SMART.md](LIVE_SMART.md) | 23/10/2026: entrega de prévia e confirmação |
| [RENDERING_FIX.md](RENDERING_FIX.md) | 13/11/2026: correção específica de compatibilidade |
| [AUDIT_REPORT.json](reports/AUDIT_REPORT.json) | Relatório da auditoria de 22/10/2026 |
| [LIVE_SMART_REPORT.json](reports/LIVE_SMART_REPORT.json) | Relatório de 23/10/2026 |

Os registros descrevem o ambiente inspecionado na data indicada. Quantidades de
wallpapers, nomes de saídas, versões, backups e resultados são fatos daquele
registro, não requisitos nem garantias de uma nova instalação.

Os resultados dos relatórios JSON foram mantidos. Caminhos absolutos da home foram
abreviados com `~`, com a alteração identificada nos metadados documentais. As
listas de arquivos adicionados/modificados continuam descrevendo a estrutura da
época, anterior à separação atual de `tests/` e `docs/`.

Os exemplos de teste nos Markdown históricos foram ajustados para a raiz deste
repositório. Procedimentos de restauração permanecem locais à máquina original;
os backups citados não são distribuídos. Para instruções atuais, use os guias
acima. Caminhos de código como `backend/service.py` são relativos à raiz da
configuração, não a `docs/`.
