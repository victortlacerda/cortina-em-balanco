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

## Tipos de terreno, cotas no desenho e vista 3D (22/12/2026)
Pedido do Victor (trazer do app de solo grampeado a vista 3D e os tipos de terreno escolhidos por figura,
valendo nos cálculos e nos modelos, e as cotas editáveis no desenho). Ramo claude/cortina-3d-terrenos, a
partir do ramo do GEO5.
- **Sete tipos de terreno atrás da cortina** (`cortina/terreno.py` e `interface/terrenos.js`, os mesmos módulos
  do solo grampeado): horizontal, inclinado sem fim, inclinado e horizontal, horizontal-inclinado-horizontal,
  dois taludes com berma, descendo e horizontal e poligonal (pontos). Escolha pela figura; os campos do tipo
  aparecem logo abaixo. Projetos antigos abrem com terreno horizontal.
- **Cálculo manual:** empuxo ativo de Rankine com terreno inclinado e ω equivalente (inclinação média entre o
  topo da cortina e a largura da cunha ativa B = H · tan(45° − φ̄'/2)), componente horizontal. Terreno que desce
  atrás: ω = 0. **Conferência pela maior cunha plana** (Coulomb, δ = 0, sem coesão) sobre o terreno real: se
  der mais empuxo, o Ka atrás é multiplicado pela razão. Isso cobre degrau, terreno que sobe e depois desce e
  talude mais íngreme que φ' (nesses casos o ω equivalente sozinho dava menos empuxo; no teste do poligonal que
  sobe 2 m e desce, a cunha deu 52 % a mais). Talude sem fim com ω ≥ φ' de uma camada dá erro na entrada. A
  memória mostra ω, B, a cunha crítica e o fator.
- **PLAXIS:** contorno sobe até o ponto mais alto do terreno; o lado contido é recortado pelo terreno
  (shapely); a sobrecarga vira um Line load por trecho do terreno; terreno não horizontal usa Gravity
  loading na fase inicial (o K0 procedure não vale) [não testado no PLAXIS real]. O recalque lê os nós sobre
  o terreno real.
- **Slide:** o domínio segue o terreno; a Distributed Load vai por trecho sobre o terreno.
- **GEO5:** estabilidade global com o terreno real (superfície inicial ajustada ao terreno; erro claro se o
  terreno que desce cortar o contato entre camadas). Sheeting Check: terreno na forma geral
  (Terrain1D_InputShape) com os pontos do tipo escolhido [não testado no GEO5 real: o GUID do tipo
  terrain_general foi lido do SheetingCheck_5.dll e falta conferir o sentido de z].
- **Interface:** corte com o terreno, cotas editáveis (`interface/cotas.js`: H, ficha, D na solução única, q,
  ω, h, a, b, ω2, h2) e **vista 3D** (`interface/vista3d.js`) com 5 estacas, viga de coroamento e o terreno;
  arraste para girar. Memória: corte com o terreno e a vista 3D (`cortina/vista3d.py`); figuras do Slide e do
  PLAXIS com o terreno.
- Teste novo `testes/teste_terrenos.py` (os sete tipos no cálculo manual e na geometria do Slide, do PLAXIS e do
  GEO5, mais o fluxo do Slide falso com talude) e os testes falsos antigos: OK.

## Terrenos nos programas reais (22/12/2026)
Caso padrão (H = 6 m, q = 20 kPa, D 0,80 m a cada 1,00 m, ficha calculada) com quatro terrenos atrás:
horizontal, inclinado e horizontal (ω = 20°, h = 2 m), poligonal que sobe e desce ("1 2; 3 0; 12 0") e degrau
de 1 m a 2 m da cortina ("2 0; 2.01 1; 30 1").

**GEO5 2024 (real, com a trava, um caso por vez).** O GEO5 aceitou o terreno na forma geral do Sheeting Check;
o relatório confirma z para baixo (ponto 1 m acima do topo sai com z = −2,00 no talude de 2 m).

| terreno | empuxo ativo 0–H, GEO5 | manual | manual/GEO5 | ficha GEO5 | ficha manual | M GEO5 (kN·m/m) | M manual |
|---|---|---|---|---|---|---|---|
| horizontal | 101,8 | 99,2 | 0,974 | 6,42 | 6,5 | 460,6 | 447,5 |
| inclinado e horizontal | 161,3 | 154,9 | 0,961 | 8,26 | 8,5 | 900,6 | 902,5 |
| sobe e desce | 101,3 | 143,0 | 1,411 | 6,40 | 8,0 | 457,0 | 809,3 |
| degrau | 132,7 | 128,1 | 0,965 | 7,31 | 7,5 | 649,0 | 668,7 |

- Empuxo do GEO5 = integral de Ta,z da última etapa (Coulomb, com a pressão mínima 0,2 σz do GEO5, que explica
  os 2,6 % do caso horizontal). Talude e degrau ficam 1 % além dessa diferença de base: ω equivalente com a
  cunha plana bate com o GEO5. Ficha e momento batem em até 4 %.
- No terreno que sobe e desce o GEO5 dá o mesmo empuxo do horizontal (ignora o monte de 2 m junto da cortina);
  a cunha do app conta o peso do monte e fica 41 % acima, a favor da segurança.
- Estabilidade global (Slope Stability, Spencer): FS 3,43 (horizontal), 2,71 (talude), 3,46 (sobe e desce),
  2,51 (degrau).
- Sheeting Design falhava às vezes por demora do quadro Analysis: a busca do campo agora espera até 45 s.

**Slide 6.0 (real, aslidew).** Achado e corrigido: o ângulo da Distributed Load é medido a partir do trecho
(270° = normal ao trecho). No talude de 20°, com 270° a carga ficava perpendicular ao talude e empurrava o solo
contra a cortina (FS 0,73); a vertical é 270° + β. Com a correção: FS 1,89 (talude), 3,30 (sobe e desce),
2,82 (degrau), 7,17 (horizontal). No talude, sem sobrecarga o FS é 1,86: a carga aumenta o FS porque a
superfície crítica tem a base plana em y = 0 até x ≈ 1,5 m e pouco inclinada (5° a 9°) até x ≈ 3,4 m, com
escarpa de 33° a 55° até a crista; toda a carga do talude fica sobre a cunha e, com c' = 0 no aterro, aumenta
mais o atrito na base do que a força que empurra. Sem a carga, a busca acha outra superfície, que sai em x = 5,88 m.

**PLAXIS:** aguardando o programa ser liberado (estava em uso em outro trabalho).

**PLAXIS 2024.2 (real, 23/12/2026), talude de 20° com 2 m e q = 20 kPa.** A fase inicial (Gravity loading) calcula.
Sem sobrecarga, todas as fases calculam e o FS é 1,50. Com sobrecarga, o aterro (c' = 0, que entrava com
cRef = 0,1 kPa) plastifica na crista do talude e a fase 1 para em 83 % da carga (LogInfo 111). Mais passos não
resolvem. Com cRef = 1 kPa, a fase 1 e a escavação de 1 m calculam, mas a de 2 m para em 98 % (LogInfo 103),
com deslocamentos pequenos (16 mm). Novo campo "Coesão mínima no PLAXIS" (padrão 0,1 kPa, o valor de antes),
a fase inicial agora também é conferida e o erro avisa da coesão mínima quando o terreno é inclinado.
Também corrigido: a vista 3D da memória quebrava no fluxo do PLAXIS, porque a pasta Python do PLAXIS traz
outro mpl_toolkits.
Teste com cRef = 2 kPa no aterro (só teste; o padrão continua 0,1 kPa até o Victor decidir): todas as fases
calculam. Com q = 20 kPa, FS (ΣMsf) = 1,42 e δ/H = 0,56 %; o Slide dá 1,89 no mesmo caso. Sem sobrecarga,
FS = 1,54, contra 1,50 com 0,1 kPa: a coesão de 2 kPa eleva o FS em cerca de 2 %.

**Adotado em 24/12/2026 (decisão do Victor):** no PLAXIS, com terreno inclinado, as camadas com c' < 2 kPa entram
com cRef = 2 kPa (campo "Coesão mínima no PLAXIS, terreno inclinado"); no terreno horizontal continua 0,1 kPa.
A memória mostra a premissa e a ressalva de que a coesão a mais eleva o FS, contra a segurança (+2 % no teste).

- 25/12/2026: sondagem SPT importada de planilha .xlsx, com botão para baixar a planilha padrão (planilha_ensaios.py, o mesmo arquivo dos apps de CPT). Teste: testes/teste_planilha_ensaios.py.

## Correção da sobrecarga no Slide (26/12/2026)
- **Ângulo:** a regra de 22/12 (270° + β) estava errada. No Slide, o ângulo da Distributed Load é absoluto: 270° é
  vertical em qualquer trecho. A thread do muro de gravidade conferiu isso no Slide real contra um Bishop refeito à
  parte (diferença de 0,2 %). Com 270° + β, a carga ficava inclinada β para longe da cortina e aumentava o FS.
- **Valor:** o valor da Distributed Load é por metro de trecho. Como a sobrecarga q da entrada é por metro na
  horizontal, num trecho inclinado de β vai q·cos β. Agora há um grupo de carga por trecho.
- **Outro erro achado ao conferir o .slim:** desde 22/12 (commit 239d16e), o 1º trecho da sobrecarga começava no
  fundo da escavação (0; −H), e não no topo da cortina, e cortava o solo em diagonal até o terreno. Isso valia
  também para o terreno horizontal. A causa era ordenar os pontos do contorno por (x, y), que punha o fundo da
  escavação antes do topo. Corrigido: na face, vale o ponto mais alto. A conferência de leitura de volta agora
  compara o valor de cada trecho.
- **Resultados afetados:** todas as rodadas do Slide deste app com sobrecarga feitas a partir de 22/12. Os FS de
  22/12 (7,17 horizontal; 0,73, 1,89 e 1,86 sem carga no talude; 3,30; 2,82) não valem, exceto o caso sem
  sobrecarga (1,86). A explicação de que a carga aumentava o FS também não vale. As rodadas do Slide de antes de
  22/12 (caso padrão e RESUMO.md) usavam o código antigo, com a carga em y = 0, e não foram afetadas. PLAXIS e
  GEO5 não foram afetados. Os terrenos serão rodados de novo no Slide real.
- **Rodada nova no Slide real (aslidew sem janela, 26/12/2026), com a carga corrigida:** horizontal FS 7,22
  (aprovada, δ/H 0,49 %); inclinado e horizontal FS 1,96, contra 1,86 sem sobrecarga; sobe e desce 7,49;
  degrau 0,30.
  - **Talude:** a carga vertical sobre a cunha rasa do aterro (c' = 0) aumenta um pouco o FS. A superfície crítica
    vai do topo da cortina até x ≈ 5,8 m, pouco depois da crista, e a carga sobre a base pouco inclinada soma mais
    atrito do que empuxo.
  - **Degrau:** o FS 0,30 é a ruptura local do degrau quase vertical de 1 m na areia sem coesão, entre x = 2,0 e
    2,4 m, sem relação com a cortina. A superfície circular, que passa pela cortina, dá FS 5,8. O terreno de teste
    ("2 0; 2.01 1; 30 1") não se sustenta sozinho.
  - **Por que a sobrecarga aumenta o FS no talude (conferido 26/12/2026):** refiz o Spencer à parte, com fatias,
    c' = 0 e φ' = 30°, nas duas superfícies críticas do Slide (a do caso com carga e a do caso sem carga),
    calculando cada uma com e sem os 20 kPa. Na superfície do caso com carga, o FS vai de 1,79 para 1,86; na do
    caso sem carga, de 1,78 para 1,87. Esse Spencer à parte dá cerca de 5 % abaixo do Slide nos dois casos, mas a
    tendência é a mesma.
    - É efeito da carga, não da busca: na mesma superfície a carga sobe o FS em 4 a 5 %.
    - Com c' = 0, o peso a mais numa fatia estabiliza quando a base é menos inclinada que tan α < tan φ'/FS. Quase
      toda a cunha tem a base entre 0° e 9°; só o trecho junto da crista sobe entre 33° e 55°.
    - O peso do solo se concentra perto da crista, onde a cunha é mais alta. A sobrecarga é uniforme em x, então
      pesa relativamente mais sobre a base plana e soma mais atrito do que empuxo.

## Sobrecarga no PLAXIS em trecho inclinado (27/12/2026)
- **Teste de reação:** a thread da cortina atirantada testou no PLAXIS 2D e confirmou que o Line load é por metro
  da linha: numa coluna com topo a 36,9° e qy = −10, deu σ'yy = −12,50 kPa no fundo.
- **Correção:** com qy = −q no trecho inclinado, a carga saía 1/cos β maior. Agora vai qy = −q·cos β por trecho, e
  o trecho vertical (degrau) não leva carga.
- **Resultados afetados:** só o caso com talude e sobrecarga. É o teste com 2 kPa de 23/12 (FS 1,42, δ/H 0,56 %),
  em que a carga no talude de 20° saía 6,4 % maior, a favor da segurança. O FS correto deve ficar igual ou um
  pouco maior; falta rodar de novo.
- **Não afetados:** os casos com terreno horizontal (cos 0° = 1), os casos sem sobrecarga (FS 1,50 e 1,54), o
  Slide e o GEO5.
- **Rodada nova no PLAXIS 2D (02/01/2027), com qy = −q·cos β e cRef = 2 kPa no talude:** todas as fases calcularam,
  inclusive a inicial e a Safety. FS (ΣMsf) = 1,42 (1,4165), contra 1,4192 com a carga 6,4 % maior: a diferença é
  desprezível. A porta foi 10020, para não cruzar com o PLAXIS 3D aberto, cujo Output usava a 10001.
