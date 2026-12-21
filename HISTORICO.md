# Histórico

Tudo o que foi feito e testado, do mais antigo ao mais recente. "Testado" quer dizer rodado de verdade;
"falso" quer dizer com PLAXIS/Slide simulados (só confere o fluxo, os números não valem).

## Antes deste repositório
O app nasceu do [cortina-atirantada](https://github.com/victortlacerda/cortina-atirantada) (versão de
17/12/2026), que tem o histórico completo da interface, dos motores do PLAXIS 2D e do Slide 6.0, da memória
ABNT e dos prints do Slide. Tudo o que não depende de tirante foi aproveitado sem mudança.

## Versão 1.0: cortina em balanço (18/12/2026)
- **Sem tirantes.** Saíram os campos e o cálculo de tirante, bulbo, trecho livre, q_s, catálogo de
  tirantes e diagrama aparente. A interface não mostra nenhum campo de tirante.
- **Entradas novas:** listas de diâmetro D e espaçamento s das estacas (a triagem combina os dois), vão
  livre máximo entre estacas, ficha (FS do passivo, mínima, máxima, passo), armadura (fyk, γf, γc, γs,
  cobrimento, estribo, bitola, ρ mín/máx, agregado), preços por m³ de estaca, kg de aço e m³ de viga.
  Viga de coroamento com/sem/comparar; como mola no topo só se o usuário escolher.
- **Ficha pelo método completo** (Bowles, 1997; USS, 1984; Padfield e Mair, 1984): ponto de rotação O e
  contra-empuxo abaixo dele, passivo / FS_p, varredura de 0,01 m. Sem o fator 1,2 de Blum.
- **Armadura NBR 6118:** flexão no ELU, seção circular, parábola-retângulo, bisseção na linha neutra, menor
  número de barras que atende M_d, ρ_mín, n mínimo, espaçamento livre (18.4.2.2) e ρ_máx. M_k = maior entre
  o método completo, a viga sobre apoio elástico e (na correção) o programa.
- Viga sobre apoio elástico com EI e k_h de cada par (D, s).
- Correções da rodada 2: FS → ficha × r; deslocamento → D × r^(1/4), s / r e ficha × r; recalque →
  D × r^(1/4); momento → armadura refeita com o momento do programa.
- PLAXIS: placa com EA, EI e w da alternativa; escavação em fases (passo informado); sem âncoras.
  Slide: estaca (Micro Pile ou volume de concreto) com o D da alternativa; sem tirantes.
- Croquis novos: vista frontal (estacas, vão livre, viga), corte com o ponto O e as zonas ativa, passiva e
  de contra-empuxo, diagramas de pressão/cortante/momento do método completo, seção da estaca com as barras;
  gráfico de deslocamento e momento com o método completo, a viga e o programa.
- Memória ABNT reescrita para a cortina em balanço (método, tabela de pressões nos pontos notáveis,
  equações em LaTeX, armadura passo a passo, referências: Bowles, CIRIA 104, USS, NBR 6118, 6122, 8681).
- Testes: PLAXIS falso, Slide falso e memória de alternativas escolhidas: OK.
- **Testado no Slide 6.0 real** com o projeto de exemplo `exemplos/exemplo_balanco.json` (H = 4 m).
- [não testado] no PLAXIS 2D real.

## Gráficos de esforços e de sensibilidade (18/12/2026)
Pedido do Victor: gráficos de esforços na triagem e depois dos programas.
- **Empuxos**: σ'a e σ'p dos dois lados (com e sem FS), água líquida e resultantes acumuladas.
- **Deslocamento, momento, cortante e pressões do solo** ao longo da estaca: viga sobre apoio elástico
  (agora devolve as pressões finais atrás e na frente), método completo e programa.
- **Forças em uma estaca**: horizontal (cortante × s), momento × s com o limite M_Rd/γf, força normal
  (compressão pelo peso próprio e da viga; do PLAXIS quando houver). Sem tirantes, não há tração.
- PLAXIS: cortante Q e força normal N por fase, além de deslocamento, momento, recalque e ΣMsf.
- **Triagem × parâmetro**: custo, δ/H, M_k, armadura, M_d/M_Rd e ficha em função de D (uma curva por s),
  de s (uma por D), da folga e da viga.
- **Programa × parâmetro**: FS, δ/H, M_d/M_Rd (e recalque no PLAXIS) em função de D, s e ficha.
- Tela de resultados com a galeria dos gráficos. Testes falsos OK; exemplo refeito no Slide real.

## Memória simplificada e modo solução única (18/12/2026)
Pedido do Victor: opção de memória simplificada e de rodar sem o otimizador, com o otimizador numa aba separada.
- Campo **Memória de cálculo a gerar**: completa, simplificada ou as duas (`memoria/` e `memoria_simplificada/`).
  A simplificada traz entradas, resumo dos resultados, cálculos principais de cada solução (ficha, z_O, empuxo,
  momentos, deslocamento da viga, M_d, armadura, M_Rd, custo), verificações no programa, croquis, gráficos e os
  prints principais (telas do Slide, ou modelo, deslocamento/momento por fase, recalque e ΣMsf do PLAXIS).
- Campo **Modo de cálculo**: otimizador ou **solução única** (D, s e ficha informados nas seções 6 e 7;
  ficha 0 = mínima do método completo). Sem seleção, ranking nem correção; uma ficha menor que a mínima é
  calculada e aparece como alerta. Memória completa própria (sem triagem nem quadro de decisão).
- Interface com abas **Entradas** e **Otimizador** (listas a estudar, seleção e rodadas, preços); painel dos
  croquis mais largo. Grupos renumerados: 9 critérios, 10 PLAXIS/Slide, 11 contorno; O1–O3 no otimizador.
- Teste novo `testes/teste_solucao_unica.py`; os outros testes falsos OK; exemplos refeitos no Slide real.
- Ajuste pedido pelo Victor: **três modos explícitos** no campo "Modo de cálculo": só triagem (sem
  programa), programa sem otimizador (solução única no Slide/PLAXIS) e programa com otimizador. A tela mostra os
  três, destaca o escolhido e deixa só o botão dele. Projetos salvos com os nomes antigos dos modos são
  convertidos. Teste novo `testes/teste_modo_triagem.py`.

## Sem viga como padrão (20/12/2026)
Pedido do Victor: "Viga de coroamento no topo" passa a vir como **sem viga** nos projetos novos. Os exemplos
salvos continuam com viga (valor gravado no projeto).
- Modo de cálculo e memória a gerar saíram da seção 1 e ficam na seção **Calcular**, junto dos botões (pedido do Victor, 20/12/2026).

## Nomes padronizados: método da viga sobre apoio elástico × viga de coroamento (21/12/2026)
- Em todo o app, memórias, gráficos e README: **método da viga sobre apoio elástico** para o cálculo de
  deslocamento e momento da triagem (Winkler, molas de Schmitt) e **viga de coroamento** para a viga no topo
  das estacas. Nada mais aparece só como "viga".
- Opções do campo viga_topo: "com viga de coroamento", "sem viga de coroamento", "comparar com e sem viga de
  coroamento". Projetos salvos com os nomes antigos ("com viga", "sem viga", "comparar com e sem") continuam
  abrindo (o app e o cálculo convertem). Material do PLAXIS: Viga_coroamento. Testes falsos OK.

## Gráficos: legenda fora das curvas e máximos marcados (21/12/2026)
Pedido do Victor: legendas atrapalhavam as curvas e só o momento máximo tinha ponto e profundidade.
- Todas as figuras de perfil (diagramas do método completo, forças na estaca, método da viga sobre apoio
  elástico, deslocamento e momento, resultados do PLAXIS por fase e os gráficos da triagem) levam a legenda
  **abaixo da figura**, uma só, sem rótulos repetidos.
- O máximo (em valor absoluto) de cada curva é marcado com um ponto, o valor e a profundidade z: pressão
  líquida, cortante, momento, deslocamento e força normal. Com uma curva, o texto fica ao lado do ponto; com
  várias, os valores ficam acima do gráfico, um por linha, na cor de cada curva. Testes falsos OK.
