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
