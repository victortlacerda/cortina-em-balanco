# Roadmap

Legenda: [x] feito · [ ] a fazer · **prioridade** em negrito.

## Feito (versão 1.0, 18/12/2026)
- [x] Programa do PLAXIS e programa do Slide separados, abertos por .bat, interface HTML e terminal
      (herdados do cortina-atirantada).
- [x] Entradas da cortina em balanço: listas de D e s, vão livre máximo, viga de coroamento
      (com/sem/comparar, mola opcional), ficha, armadura (NBR 6118). Sem nenhum campo de tirante.
- [x] Ficha pelo método completo (ponto de rotação e contra-empuxo), com FS no passivo.
- [x] Armadura longitudinal à flexão no ELU, seção circular, parábola-retângulo, ρ mín/máx, espaçamento.
- [x] Viga sobre apoio elástico com EI e k_h de cada (D, s).
- [x] Triagem, Pareto, rodadas e correção (ficha × r; D × r^(1/4); s / r; rearmar com o momento do programa).
- [x] Croquis: vista frontal, corte com ponto O, diagramas de pressão/cortante/momento, seção da estaca.
- [x] Memória ABNT passo a passo; testes com PLAXIS e Slide falsos; exemplo rodado no Slide 6.0 real.

- [x] Gráficos de empuxo, esforços, forças na estaca, deslocamento/recalque e critérios × parâmetro (18/12/2026).

- [x] Memória simplificada e modo solução única, com aba Otimizador separada (18/12/2026).

## Próximo
- [ ] **Comparar o exemplo com o app "cortina-muro"** (dados e resultados a combinar com o Victor).
- [ ] **Primeira rodada real no PLAXIS 2D** com o exemplo: placa por metro, interfaces, fases de escavação,
      mola da viga no topo, Safety.
- [ ] Conferir na NBR 6122 os valores de ρ_mín e γc da estaca escavada e trocar os padrões se for o caso.
- [ ] Trocar os preços unitários pelos do orçamento real.

## Cálculo
- [ ] Cisalhamento da estaca (estribos, NBR 6118 modelo I) e força normal (peso próprio e viga).
- [ ] Fissuração (ELS) e armadura variável ao longo da estaca (cortar barras onde o momento cai).
- [ ] Viga sobre apoio elástico por etapas de escavação.
- [x] Terreno atrás da cortina em sete tipos (ω equivalente + maior cunha plana), nos modelos também (22/12/2026).
- [ ] Camadas inclinadas, sobrecarga em faixa (Boussinesq).
- [ ] Arqueamento entre estacas (verificação do vão livre por fórmula, em vez de só um máximo informado).
- [ ] Opção de estaca secante/contígua e de perfil metálico com pranchas.

## Programas
- [ ] Conferir no PLAXIS real o Gravity loading com terreno inclinado e no GEO5 real o terreno geral do
      Sheeting Check (GUID e sentido de z).
- [ ] Comparar o empuxo do cálculo manual com o GEO5 nos terrenos quebrados (degrau, sobe e desce).
- [ ] PLAXIS: envoltória de momentos por fase na memória.
- [ ] Rodar PLAXIS e Slide para o mesmo projeto e comparar LEM × FEM numa memória única.

## Interface e relatórios
- [x] Importar sondagem de planilha (.xlsx), com planilha padrão para baixar no app.
- [ ] Gráficos de FS × custo e δ × custo na página de resultados.
- [ ] Desenho DXF da alternativa escolhida, com a armadura.
