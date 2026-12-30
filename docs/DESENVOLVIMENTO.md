# Desenvolvimento e verificação

[Voltar ao repositório](../README.md)

Os comandos deste guia partem da raiz do repositório, a pasta que contém `ii/`,
`quick-notes/`, `wallpaper-picker/` e `login-picker/`.
Cada configuração mantém seus próprios testes. Execute as suítes Python em
processos separados: existem módulos chamados `apply` e outros nomes semelhantes
nos diferentes backends.

## Testes Python e Lua

```sh
python -B -m unittest discover -s quick-notes/tests -v
python -B -m unittest discover -s wallpaper-picker/tests -v
```

`-B` evita gerar arquivos `.pyc`. As suítes usam diretórios temporários e
integrações simuladas. O teste de processos do wallpaper cria e encerra um filho
de teste. O teste de cliques executa o código Lua com a API do compositor simulada;
precisa do interpretador `lua`, mas não registra atalhos na sessão real.

Para selecionar um arquivo:

```sh
python -B -m unittest discover -s wallpaper-picker/tests -p test_outside_clicks.py -v
```

Não use descoberta em `wallpaper-picker/backend`: os testes foram movidos para
`tests/` e `_paths.py` resolve os imports do backend de forma local.

## Verificadores QML

Para notas:

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 30s qmltestrunner \
  -input quick-notes/tests/tst_notes.qml -o -,txt
```

Dependendo da distribuição, o executável pode estar em
`/usr/lib/qt6/bin/qmltestrunner`. Exige QtTest e os módulos Qt Quick usados pelos
componentes. O teste cria documentos sintéticos; não se conecta ao painel aberto.

Para wallpapers:

```sh
python -B wallpaper-picker/tests/verify_qml.py
python -B wallpaper-picker/tests/verify_live_qml.py
```

Os verificadores criam configurações Quickshell temporárias. O primeiro lê um
fragmento de `ii/modules/ii/background/Background.qml`; mantenha essa configuração
na árvore para verificar a integração. O segundo usa o fluxo real de interface
com backend simulado. Os limites internos são de 6 e 12 segundos, respectivamente.
Uma execução expirada, interrompida ou sem os marcadores de sucesso é inconclusiva.

Esses testes não validam o greeter SDDM. O projeto do tema é externo ao repositório;
seus testes também são separados dos testes do painel `login-picker`.

## Última execução funcional registrada

Registro da revisão local de **28/12/2026**, anterior a esta revisão documental:

| Verificação | Resultado registrado |
| --- | --- |
| `quick-notes` Python | 11 testes aprovados |
| `wallpaper-picker` Python/Lua | 84 testes aprovados |
| `quick-notes` QML | Runner interrompido sem resultado conclusivo |
| `wallpaper-picker` QML | Dois verificadores encerrados por timeout |
| `ii` | Sem suíte automatizada geral neste repositório |
| `login-picker` | Sem suíte automatizada própria neste repositório |

O Quickshell local informou compilação contra Qt 6.12.0 e sistema com Qt 6.12.1.
Isso é uma observação daquela instalação, não uma versão mínima ou uma causa
comprovada dos timeouts. Resultados antigos de QML em relatórios datados não
substituem a validação da versão e da máquina em uso.

Nesta revisão de documentação, confira caminhos, links, opções e referências
contra o código. Uma edição de Markdown não exige abrir painéis ou aplicar
wallpapers para ser validada.

## Verificação na sessão real

Os seguintes comportamentos precisam de teste manual consciente na máquina-alvo:

| Configuração | Aspectos a conferir |
| --- | --- |
| `ii` | Serviços habilitados, barras, menus e integrações do desktop |
| `quick-notes` | Foco do Kitty, área vazada, arraste, escala e desconexão de saídas |
| `wallpaper-picker` | Renderização real, cliques externos, monitores e mudanças de workspace |
| `login-picker` | Seleção, autenticação Polkit e leitura das escolhas pelo tema SDDM instalado |

Iniciar o `ii` ativa serviços reais. `quick-notes stop` encerra o painel e seu Kitty;
aguarde “Notas salvas” antes de encerrar (instâncias antigas ainda têm notas voláteis).
`wallpaper-picker start` pode aplicar associações mesmo com o painel oculto.
No `login-picker`, clicar fora pode aplicar escolhas pendentes. Não use essas
operações como comandos de checagem de documentação.

## Documentação técnica e recursos incorporados

O [índice técnico de wallpapers](../wallpaper-picker/docs/README.md) distingue
os guias atuais dos registros históricos. As quantidades de testes, versões,
bibliotecas e backups desses registros correspondem à data declarada.

Os Markdown em `ii/defaults/ai/prompts/` são prompts carregáveis, portanto mudanças
neles alteram recursos do shell. READMEs de bibliotecas e ícones mantêm suas
atribuições junto ao código; não trate suas licenças como uma licença geral
para todos os arquivos deste repositório.
