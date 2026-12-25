# cortina-em-balanco

**GEO5 2024:** também há o programa do GEO5 (`PROGRAMA_GEO5.bat`). Como ele se conecta ao GEO5 (sem API: GEO5 XML + automação da janela em Python) está em [GEO5.md](GEO5.md).

Dois programas para projetar **cortina de estacas em balanço** (sem tirantes), um para o **PLAXIS 2D** e outro
para o **Slide2 (6.0)**. Você preenche os dados do caso numa página HTML (ou no terminal), o programa
dimensiona à mão todas as combinações (diâmetro da estaca, espaçamento, folga na ficha, com ou sem viga de
coroamento), escolhe as melhores, monta o modelo no programa, roda, lê os resultados, corrige as reprovadas e
entrega:

- **ficha pelo método completo** da cortina em balanço (ponto de rotação O e contra-empuxo abaixo dele);
- **armadura longitudinal da estaca** (flexão no ELU, NBR 6118, seção circular);
- **fator de segurança e deslocamento de toda alternativa** (FS do programa; deslocamento do PLAXIS ou, no
  Slide e na triagem, pelo método da viga sobre apoio elástico);
- ranking: mais econômica, equilibrada e mais conservadora;
- **gráficos**: empuxos, deslocamento, momento, cortante e pressões ao longo da estaca, forças em uma estaca
  (horizontal, momento × M_Rd, normal), recalque (PLAXIS) e resultados × parâmetro variado (custo, δ/H,
  momento e, depois do programa, FS);
- **memória de cálculo** passo a passo (padrão ABNT) em HTML, PDF e Word, com croquis em escala, e uma
  **memória simplificada** (entradas, cálculos principais, resultados, gráficos e prints principais).

Três modos (campo "Modo de cálculo" na seção Calcular, no fim da página, junto com o tipo de memória; o botão
de calcular muda conforme o modo):
- **só triagem**: dimensiona à mão todas as combinações da aba Otimizador, sem abrir o Slide/PLAXIS;
- **programa sem otimizador**: você informa D, s, ficha e viga de coroamento; essa solução vai ao Slide/PLAXIS, que calcula
  e diz se passa, sem trocar nada (nem corrigir reprovada);
- **programa com otimizador**: o que está descrito acima. As listas a estudar, a seleção/rodadas e os preços
  ficam na aba **Otimizador**, separada das entradas.

Adaptado do [cortina-atirantada](https://github.com/victortlacerda/cortina-atirantada) (mesma interface,
mesmos motores do PLAXIS e do Slide, mesma memória). Histórico em [HISTORICO.md](HISTORICO.md), próximos
passos em [ROADMAP.md](ROADMAP.md).

## Como usar

1. Uma vez: `windows\INSTALAR_DEPENDENCIAS.bat` (numpy, matplotlib, shapely, python-docx, openpyxl).
2. Dê dois cliques em **`PROGRAMA_PLAXIS.bat`** ou **`PROGRAMA_SLIDE.bat`**. Abre o navegador em
   `http://127.0.0.1:8765` (PLAXIS) ou `:8766` (Slide).
3. Preencha de cima para baixo. Cada campo tem explicação; à direita, o croqui em escala acompanha o que você
   digita e o painel "Calculado pelo programa" mostra cada valor adotado com a fórmula.
4. **Só triagem** (sem o programa, ~1 min): dimensiona, estima deslocamentos e gera a memória.
   **Rodar no PLAXIS 2D / Slide**: faz tudo e roda o software.
   - PLAXIS: clique em "Abrir o PLAXIS com o servidor de scripts" (ou deixe aberto com o servidor ativo).
     A senha do servidor pode ir no campo da página, na variável `PLAXIS_PASSWORD` ou em
     `windows\senha_plaxis.txt` (nunca é gravada no projeto nem no GitHub).
   - Slide: indique o caminho do `aslidew.exe` do Slide 6.0 no grupo "10. Slide". As telas do modelo são
     abertas no `C:\Users\User\Desktop\Slide\Slide.exe`.
5. Resultados em `resultados\<projeto>_<programa>\`: `triagem.csv`, `analisadas.json`, `resumo.json`,
   croquis e `memoria\memoria_de_calculo.{html,pdf,docx}`. Pode interromper: ao rodar de novo continua.

Sem navegador: `windows\PLAXIS_TERMINAL.bat` / `windows\SLIDE_TERMINAL.bat` perguntam tudo no terminal.
Linha de comando: `python programa_slide.py --projeto exemplos\exemplo_balanco.json [--so-triagem]`.

## Projeto de exemplo

`exemplos/exemplo_balanco.json`: escavação de 4 m, sobrecarga de 10 kPa, aterro argilo-siltoso (2 m) sobre
silte arenoso, sem água; estudo de D = 0,4 a 0,8 m e s = 0,6 a 1,2 m, com viga de coroamento. A memória
gerada no Slide real está em `exemplos/memoria_exemplo_slide/` (completa e simplificada) e os modelos em
`exemplos/modelos/`. O mesmo caso no modo solução única (D = 0,50 m a cada 1,20 m, ficha 3,0 m):
`exemplos/exemplo_balanco_solucao_unica.json`, memórias em `exemplos/memoria_exemplo_slide_solucao_unica/`.

## Entradas (todas informadas pelo usuário)

Identificação; escavação H, **terreno atrás da cortina** (sete tipos escolhidos por figura) e sobrecarga; nível d'água; **camadas de solo** (tipo, espessura, γ, c', φ', NSPT,
E opcional, ν); sondagem (digitada ou importada da planilha padrão .xlsx, que se baixa na própria seção); **estacas e viga de coroamento** (fck, vão livre máximo entre estacas, viga
com/sem/comparar e se ela trava o topo como mola); **ficha** (FS do passivo, mínima, máxima, passo);
**armadura** (fyk, γf, γc, γs, cobrimento, estribo, bitola longitudinal, ρ mínimo e máximo, agregado);
alternativas a estudar (listas de D, s, folga na ficha); critérios (FS mínimo, δ/H, recalque); preços
unitários (concreto da estaca, aço, viga de coroamento); opções do PLAXIS ou do Slide. Quando um campo fica em branco
(ex.: E), o programa adota uma correlação e mostra o cálculo; quando falta um dado obrigatório, mostra erro.

## Método (resumo)

- Empuxos de Rankine com coesão dos dois lados, peso submerso abaixo do NA, NA rebaixado no lado escavado.
  Terreno inclinado atrás: Rankine com ω equivalente, conferido pela maior cunha plana sobre o terreno real.
- **Ficha**: método completo (Bowles, 1997; USS, 1984; Padfield e Mair, 1984). Passivo / FS_p; para cada
  ficha, z_O de ΣF = 0; ficha mínima = menor ficha com momento em torno da ponta ≤ 0. Sem o fator 1,2 de Blum.
- **Momento**: diagrama líquido integrado; por estaca = por metro × s. Também pelo método da viga sobre apoio
  elástico (molas elastoplásticas de Schmitt, 1995) com EI e k_h de cada (D, s). M_k = o maior.
- **Armadura**: M_d = γf · M_k; seção circular, parábola-retângulo, barras distribuídas, bisseção na linha
  neutra; n = máx(flexão, ρ_mín, n mínimo), conferindo espaçamento livre (NBR 6118, 18.4.2.2) e ρ_máx.
- **Custo** por metro: concreto da estaca, aço longitudinal ao longo da estaca, viga de coroamento.

## Estrutura

| Pasta/arquivo | Conteúdo |
|---|---|
| `programa_plaxis.py`, `programa_slide.py` | entrada dos dois programas |
| `cortina/entrada.py` | todos os campos, ajudas, valores padrão e derivados |
| `cortina/perfil.py`, `manual.py`, `armadura.py`, `viga.py` | empuxos, ficha pelo método completo, armadura NBR 6118, método da viga sobre apoio elástico |
| `cortina/alternativas.py`, `fluxo.py` | triagem, Pareto, rodadas, correção e ranking |
| `cortina/plaxis/` | modelo, cálculo e extração no PLAXIS 2D (plxscripting) |
| `cortina/slide/` | geração do `.slim`, cálculo pelo `aslidew.exe` e leitura do `.s01` |
| `cortina/memoria.py`, `documento.py`, `croquis.py`, `vista3d.py` | memória de cálculo, desenhos e vista 3D |
| `cortina/terreno.py`, `interface/terrenos.js`, `cotas.js`, `vista3d.js` | tipos de terreno, cotas editáveis e vista 3D (os mesmos módulos dos outros apps) |
| `cortina/servidor.py`, `interface/` | servidor local e página HTML |
| `testes/` | testes com PLAXIS e Slide falsos (`windows\TESTES_SEM_PROGRAMAS.bat`) |
| `docs/` | amostras de `.slim` do Slide 6.0 |

## Limitações (resumo)

Camadas horizontais, NA único; terreno atrás no cálculo manual por ω equivalente e cunha plana (sem coesão na cunha); deslocamento da triagem/Slide pelo método da viga sobre apoio elástico (estimativa, uma
etapa); o equilíbrio limite do Slide não usa rigidez nem etapas. Não verifica cisalhamento (estribos), força
normal nem fissuração da estaca. ρ_mín e γc da estaca escavada são entradas: confira na NBR 6122. Itens do
PLAXIS sem rodada real estão no [ROADMAP.md](ROADMAP.md).
