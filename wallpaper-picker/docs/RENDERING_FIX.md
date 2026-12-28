# Correção de renderização — 13/11/2026

> **Registro histórico — 13/11/2026.** Este documento descreve a entrega e a
> instalação inspecionadas naquela data. Resultados, versões, bibliotecas e
> backups citados não representam uma validação atual nem arquivos
> distribuídos no repositório. Consulte o [guia atual](../README.md), o
> [comportamento](COMPORTAMENTO.md) e os [testes](../tests/README.md).

O projeto Girl Watching Sunset (2189783622) continha uma referência a
`v_Bounds` sem a declaração correspondente no fragment shader
`shaders/effects/foliagesway.frag`. O vertex shader já fornecia esse varying.
O engine descartava o objeto principal ao compilar o efeito e desenhava apenas
a cor de limpeza cinza da cena.

`backend/compat.py` identifica essa variante em pacotes PKGV0008 e acrescenta
`varying vec2 v_Bounds;` junto de `v_TexCoordNoise`, dentro do mesmo bloco MODE.
Reconstrói a tabela de offsets do pacote em uma cópia de cache e mantém os
arquivos do Workshop intactos. O backend usa a cópia ao iniciar o engine;
projetos sem essa falha seguem usando a origem. O cache fica em
`~/.cache/wallpaper-picker/compat-projects/`.

Validação: 82 testes passaram, incluindo reconstrução dos offsets, preservação
dos outros arquivos, cópia de projeto, idempotência e pacotes truncados.
O engine iniciou sem erro de compilação nos dois monitores. Captura real do
workspace 6 confirmou que a imagem substituiu o fundo cinza.
A camada continua `background`: testar `bottom` não resolveu a falha e a
alteração foi desfeita.
