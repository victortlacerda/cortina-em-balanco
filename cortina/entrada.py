"""Entradas do projeto de cortina de estacas EM BALANÇO (sem tirantes): lista única de campos (rótulo, unidade,
padrão, explicação) usada pela interface HTML, pelo modo terminal e pela memória de cálculo. Também calcula os
valores ADOTADOS pelo programa (os que o usuário não digita), sempre com a fórmula e o passo a passo, para
aparecerem na tela e na memória.

Convenções: unidades kN, m, kPa (exceto onde indicado); profundidades z positivas para baixo a partir do
terreno atrás da cortina; x = 0 na face da cortina, x < 0 no lado escavado.

Um projeto é um dicionário {chave: valor} com as chaves de CAMPOS, mais duas tabelas:
    "camadas":  [{nome, tipo, espessura, gamma, gamma_sat, c, phi, E, nu, NSPT, Rinter}, ...] de cima para baixo
    "sondagem": [{prof, N}, ...]  (opcional: perfil de N_SPT da sondagem)
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from . import terreno as T

# ----------------------------------------------------------------------------- grupos (ordem da tela)
GRUPOS = [
    ("projeto", "1. Identificação", "Nome do projeto e do responsável. Vão para a capa da memória de cálculo."),
    ("geometria", "2. Escavação e sobrecarga",
     "Altura escavada, terreno atrás da cortina e sobrecarga. Na frente (escavação) o fundo é horizontal; atrás, "
     "escolha o tipo de terreno pela figura (como no quadro Terrain do GEO5)."),
    ("solo", "3. Camadas de solo",
     "Uma linha por camada, de cima para baixo, com os parâmetros efetivos. A última camada vai até o fundo do "
     "modelo. Se o módulo E ficar em branco, o programa estima E pelo N_SPT (Teixeira e Godoy, 1996) e mostra a conta. "
     "(Dilatancy angle ψ do PLAXIS: não é entrada; o programa calcula por camada ψ = máx de φ' − 30° e 0, segundo Bolton, 1986, e "
     "mostra o valor de cada camada em 'Valores calculados'.)"),
    ("sondagem", "4. Sondagem (N_SPT)",
     "Opcional. Perfil de N_SPT da sondagem (golpes dos 30 cm finais). Se ficar vazio, vale o N_SPT de cada "
     "camada. Usado só no módulo E pelo N (Teixeira e Godoy) quando o E da camada fica em branco."),
    ("agua", "5. Nível d'água", "Profundidade do NA atrás da cortina. No lado escavado o NA fica rebaixado no fundo da escavação."),
    ("estaca", "6. Estacas e viga de coroamento",
     "Estacões espaçados que formam a cortina em balanço (engastada só pela ficha, sem tirantes nem estroncas). O "
     "diâmetro e o espaçamento são os da solução a avaliar (modo solução única) ou são estudados como alternativas "
     "na aba Otimizador."),
    ("empuxo", "7. Empuxo e ficha",
     "Cálculo manual da ficha e do momento pelo método completo da cortina em balanço (rotação em torno de um ponto "
     "acima da ponta, com contra-empuxo abaixo dele)."),
    ("armadura", "8. Armadura da estaca (NBR 6118)",
     "A armadura longitudinal de cada alternativa é dimensionada pelo programa à flexão simples (seção circular, "
     "ELU da NBR 6118) para o maior momento entre o cálculo manual, o método da viga sobre apoio elástico e o programa de "
     "cálculo. Confira os coeficientes e taxas abaixo para o tipo de estaca (NBR 6122)."),
    ("criterios", "9. Critérios de aceitação", "O que a solução precisa atender no programa de cálculo para ser aprovada."),
    ("plaxis", "10. PLAXIS 2D", "Conexão com o PLAXIS 2D Input (servidor de scripts) e opções do modelo de elementos finitos."),
    ("slide", "10. Slide", "Motor de cálculo do Slide (aslidew.exe) e opções do equilíbrio limite."),
    ("contorno", "11. Contorno do modelo", "Tamanho do modelo no programa: até onde vai à frente, atrás e abaixo da cortina."),
    # aba Otimizador
    ("variar", "O1. Alternativas a estudar",
     "Só no modo otimizador. Cada combinação destas listas vira uma alternativa de cortina, dimensionada à mão em "
     "segundos. As melhores (custo x robustez) vão para o programa de cálculo. Escreva os valores separados por vírgula."),
    ("selecao", "O2. Seleção e rodadas", "Só no modo otimizador. Quantas alternativas vão para o programa e quantas "
     "rodadas de correção."),
    ("precos", "O3. Preços unitários (R$)", "Custo por metro de cortina: compara alternativas no otimizador e aparece "
     "como informação no modo solução única. Troque pelos do seu orçamento."),
]
ABA_OTIMIZADOR = {"variar", "selecao", "precos"}
MODO_TRIAGEM, MODO_UNICA, MODO_OTIM = "só triagem (cálculo manual, sem programa)", "programa sem otimizador (solução única)", "programa com otimizador"
VIGA_COM, VIGA_SEM, VIGA_COMPARAR = ("com viga de coroamento", "sem viga de coroamento",
                                 "comparar com e sem viga de coroamento")
VIGA_ANTIGAS = {"com viga": VIGA_COM, "sem viga": VIGA_SEM, "comparar com e sem": VIGA_COMPARAR}
MODOS_ANTIGOS = {"otimizador (várias alternativas)": MODO_OTIM, "solução única (eu monto o modelo)": MODO_UNICA}

TIPOS_SOLO = {   # Teixeira e Godoy (1996): E = α · K · N_SPT ; K em MPa
    "areia com pedregulho": (3, 1.10), "areia": (3, 0.90), "areia siltosa": (3, 0.70), "areia argilosa": (3, 0.55),
    "silte arenoso": (5, 0.45), "silte": (5, 0.35), "silte argiloso": (5, 0.25),
    "argila arenosa": (7, 0.30), "argila siltosa": (7, 0.20), "argila": (7, 0.20),
    "solo residual (silte arenoso)": (5, 0.45), "rocha alterada / saprolito": (3, 0.90),
}
MODELOS_SOLO = {"MC": ["MC"], "HS": ["HS"], "MC e HS": ["MC", "HS"]}
MALHAS = {"very coarse (0,1)": 0.1, "coarse (0,067)": 0.067, "medium (0,05)": 0.05, "fine (0,035)": 0.035,
          "very fine (0,025)": 0.025}
ESTACA_SLIDE = ["microestaca", "volume de concreto (c e φ)", "volume de concreto (infinite strength)"]
BITOLAS = ["10", "12.5", "16", "20", "25", "32"]          # mm, CA-50 (NBR 7480)


def C(k, g, rot, un, padrao, ajuda, tipo="num", prog="ambos", opcoes=None, minimo=None, maximo=None, livre=False,
      se=None, rotulos=None):
    """tipo 'lista' com opcoes: caixas de marcar na interface; livre=True aceita também valores digitados.
    se={campo: [valores]}: o campo só aparece (e só vai para a memória) quando o outro campo tem um desses valores."""
    return {"k": k, "g": g, "rot": rot, "un": un, "padrao": padrao, "ajuda": ajuda, "tipo": tipo, "prog": prog,
            "opcoes": opcoes, "min": minimo, "max": maximo, "livre": livre, "se": se,
            "rotulos": rotulos}


def visivel(c, p, _prof=0):
    """Visível quando cada campo de que depende tem um dos valores pedidos E também está visível (em cadeia)."""
    for k, vs in (c.get("se") or {}).items():
        if p.get(k) not in vs:
            return False
        dono = _POR_CHAVE.get(k)
        if dono and _prof < 5 and not visivel(dono, p, _prof + 1):
            return False
    return True


CAMPOS = [
    # 1. identificação
    C("nome", "projeto", "Nome do projeto", "", "Cortina em balanco", "Aparece no título da memória e no nome da pasta de resultados.", "txt"),
    C("obra", "projeto", "Obra / local", "", "", "Opcional.", "txt"),
    C("responsavel", "projeto", "Responsável técnico", "", "", "Opcional. Vai para a capa da memória.", "txt"),
    C("empresa", "projeto", "Empresa / escritório", "", "", "Opcional. Topo da capa da memória (padrão ABNT).", "txt"),
    C("cidade", "projeto", "Cidade", "", "", "Opcional. Rodapé da capa, com o mês e o ano.", "txt"),
    C("obs", "projeto", "Observações", "", "", "Opcional. Texto livre copiado na memória.", "txt"),
    C("modo", "projeto", "Modo de cálculo", "", "programa com otimizador",
      "Só triagem: dimensiona à mão todas as combinações da aba Otimizador (sem abrir o Slide/PLAXIS) e gera a "
      "memória. Programa sem otimizador: você informa D, s, ficha e viga de coroamento (seções 6 e 7) e essa solução é levada ao "
      "Slide/PLAXIS, que calcula e mostra se passa, sem trocar nada. Programa com otimizador: faz a triagem, leva as "
      "melhores alternativas ao Slide/PLAXIS e corrige as reprovadas.", "opcao",
      opcoes=["só triagem (cálculo manual, sem programa)", "programa sem otimizador (solução única)", "programa com otimizador"]),
    C("tipo_memoria", "projeto", "Memória de cálculo a gerar", "", "completa e simplificada",
      "Completa: passo a passo de tudo (método, contas, triagem, tabelas). Simplificada: dados de entrada, cálculos "
      "principais, resultados, gráficos e prints principais do programa.", "opcao",
      opcoes=["completa", "simplificada", "completa e simplificada"]),
    # 2. geometria
    C("H", "geometria", "Altura de escavação H (última fase do Staged construction no PLAXIS) (geometria do External Boundary no Slide)", "m", 4.0,
      "Desnível entre o terreno atrás da cortina e o fundo da escavação. Cortina em balanço: alturas pequenas a "
      "médias (o momento cresce com H³).", minimo=1.0, maximo=15.0),
    C("terreno_tipo", "geometria", "Terreno atrás da cortina", "", T.HORIZONTAL,
      "Escolha pela figura (passe o mouse para ver o nome). O terreno começa no topo da cortina; os campos do tipo "
      "escolhido aparecem logo abaixo e, depois do último trecho, o terreno segue até o contorno do modelo. Entra no "
      "cálculo manual (ω equivalente no empuxo ativo de Rankine) e na geometria dos modelos.",
      "opcao", opcoes=list(T.TIPOS)),
    C("terreno_a", "geometria", "Distância horizontal da cortina até o pé do talude a", "m", 2.0,
      "Trecho horizontal entre o topo da cortina e o início do talude.", minimo=0.0,
      se={"terreno_tipo": T.usa("terreno_a")}),
    C("omega", "geometria", "Inclinação do talude atrás da cortina ω (com a horizontal)", "°", 20.0,
      "Ângulo do talude com a horizontal. No tipo descendo e horizontal, é a inclinação da descida.",
      minimo=0.5, maximo=60.0, se={"terreno_tipo": T.usa("omega")}),
    C("h_omega", "geometria", "Altura do talude h", "m", 2.0,
      "Desnível do talude (no tipo descendo e horizontal, quanto o terreno desce); depois dele o terreno fica "
      "horizontal (ou vem a berma).", minimo=0.1, se={"terreno_tipo": T.usa("h_omega")}),
    C("berma_b", "geometria", "Largura da berma b", "m", 2.0, "Largura horizontal da berma entre os dois taludes.",
      minimo=0.1, se={"terreno_tipo": T.usa("berma_b")}),
    C("omega2", "geometria", "Inclinação do segundo talude ω2", "°", 30.0, "Talude acima da berma.", minimo=0.5,
      maximo=60.0, se={"terreno_tipo": T.usa("omega2")}),
    C("h_omega2", "geometria", "Altura do segundo talude h2", "m", 2.0, "Desnível do talude acima da berma.",
      minimo=0.1, se={"terreno_tipo": T.usa("h_omega2")}),
    C("terreno_pts", "geometria", "Pontos do terreno (distância da cortina e cota, em m)", "", "3 0; 7 2; 12 2.5",
      "Um ponto por par, separados por ponto e vírgula: distância horizontal a partir da cortina e cota em relação "
      "ao topo da cortina (positiva acima). Ex.: 3 0; 7 2; 12 2,5. Depois do último ponto o terreno fica horizontal.",
      "txt", se={"terreno_tipo": T.usa("terreno_pts")}),
    C("q", "geometria", "Sobrecarga no terreno q (Line load no PLAXIS) (Distributed Load no Slide)", "kPa", 10.0,
      "Carga vertical distribuída atrás da cortina (tráfego, edificação leve, canteiro), aplicada sobre o terreno "
      "(acompanha o talude, se houver). Use 0 se não houver.", minimo=0),
    C("q_x1", "geometria", "Início da sobrecarga (distância da face)", "m", 0.0,
      "Distância horizontal da face da cortina até o início da sobrecarga. No cálculo manual a sobrecarga é tratada "
      "como uniforme e infinita (a favor da segurança); nos modelos numéricos ela vai de x1 a x2.", minimo=0),
    C("q_x2", "geometria", "Fim da sobrecarga (distância da face)", "m", 30.0,
      "Distância horizontal da face até o fim da sobrecarga. Se passar do contorno do modelo, é cortada no contorno.", minimo=0),
    # 5. água
    C("zw", "agua", "Profundidade do NA atrás da cortina (Water level no PLAXIS) (Water Table no Slide)", "m", 20.0,
      "Profundidade do nível d'água medida a partir do terreno atrás da cortina. Use um valor grande (ex.: 99) "
      "se não houver NA. No lado escavado o NA é considerado rebaixado até o fundo da escavação quando estiver acima "
      "dele; a diferença gera empuxo hidrostático, somado ao empuxo de terra.", minimo=0),
    # 6. estaca
    C("slide_estaca", "estaca", "Estaca no Slide: Micro Pile ou volume de concreto (Material)", "", "volume de concreto (c e φ)",
      "microestaca: suporte Micro Pile com a resistência ao cisalhamento da estaca. 'volume de concreto (c e φ)': "
      "região de concreto com a largura da estaca, Mohr-Coulomb com o c e o φ abaixo. "
      "'volume de concreto (infinite strength)': mesma região, com o material Infinite Strength do Slide "
      "(nenhuma superfície atravessa a estaca).", "opcao", prog="slide", opcoes=ESTACA_SLIDE,
      rotulos={"microestaca": "Micro Pile (suporte com Pile Shear Strength = V_Rd)",
               "volume de concreto (c e φ)": "volume de concreto, material Mohr-Coulomb (c e φ abaixo)",
               "volume de concreto (infinite strength)": "volume de concreto, material Infinite Strength"}),
    C("slide_concreto_c", "estaca", "Volume de concreto: Cohesion (Mohr-Coulomb no Slide)", "kPa", 5000.0,
      "Só com o volume de concreto Mohr-Coulomb.", prog="slide", minimo=0, se={"slide_estaca": ["volume de concreto (c e φ)"]}),
    C("slide_concreto_phi", "estaca", "Volume de concreto: Phi (Mohr-Coulomb no Slide)", "°", 45.0,
      "Só com o volume de concreto Mohr-Coulomb.", prog="slide", minimo=0, maximo=89, se={"slide_estaca": ["volume de concreto (c e φ)"]}),
    C("V_Rd", "estaca", "Cortante resistente da estaca V_Rd (Pile Shear Strength do Micro Pile no Slide)", "kN", 0.0,
      "Resistência ao cisalhamento de uma estaca no suporte Micro Pile. Com 0, o programa calcula, para cada diâmetro, "
      "só a parcela do concreto pela NBR 6118 (modelo I, sem estribos) e mostra a conta.", prog="slide",
      se={"slide_estaca": ["microestaca"]}),
    C("fck", "estaca", "fck do concreto (EA e EI da Plate no PLAXIS)", "MPa", 30.0,
      "Resistência característica do concreto da estaca. O dimensionamento da armadura usa o diagrama "
      "parábola-retângulo da NBR 6118 para concretos até C50.", minimo=20, maximo=50),
    C("alfa_E", "estaca", "αE (tipo de agregado, NBR 6118) (E da Plate no PLAXIS)", "", 1.0,
      "1,2 basalto e diabásio; 1,0 granito e gnaisse; 0,9 calcário; 0,7 arenito. Entra no módulo de elasticidade do concreto."),
    C("gamma_concreto", "estaca", "Peso específico do concreto (w da Plate no PLAXIS) (Unit Weight do concreto no Slide)", "kN/m³", 25.0,
      "Peso da estaca (PLAXIS desconta o solo deslocado)."),
    C("u_D", "estaca", "Diâmetro do estacão D (Plate no PLAXIS) (Micro Pile ou volume de concreto no Slide)", "m", 0.5,
      "Diâmetro da solução a avaliar.", minimo=0.2, maximo=2.0, se={"modo": ["programa sem otimizador (solução única)"]}),
    C("u_s", "estaca", "Espaçamento entre eixos s (rigidez por metro da Plate no PLAXIS) (Out-of-Plane Spacing do Micro Pile no Slide)", "m", 1.0,
      "Distância entre eixos de duas estacas vizinhas (s ≥ D).", minimo=0.2, maximo=5.0,
      se={"modo": ["programa sem otimizador (solução única)"]}),
    C("vao_livre_max", "estaca", "Vão livre máximo entre estacas (s − D)", "m", 1.0,
      "Distância livre entre duas estacas vizinhas. O solo entre elas precisa se sustentar (arco) ou ser contido por "
      "um fechamento; combinações de diâmetro e espaçamento com vão maior que este são descartadas. 0 = estacas "
      "tangentes (s = D).", minimo=0.0),
    C("viga_topo", "estaca", "Viga de coroamento no topo (Fixed-end anchor como mola no topo da Plate no PLAXIS)", "", "sem viga de coroamento",
      "Viga de concreto que une as cabeças das estacas (não confundir com o método da viga sobre apoio elástico, "
      "usado no cálculo do deslocamento). 'com': entra no custo e pode ser considerada como mola no topo (opção "
      "seguinte). 'sem': nada no topo. 'comparar com e sem': gera as duas famílias e mostra lado a lado. Na cortina "
      "em balanço por metro (deformação plana) a viga de coroamento não reduz o momento, a menos que trave o topo em "
      "pontos fixos (cantos, contrafortes).", "opcao",
      opcoes=["com viga de coroamento", "sem viga de coroamento", "comparar com e sem viga de coroamento"]),
    C("b_viga", "estaca", "Largura da viga de coroamento", "m", 0.80, "Só com viga de coroamento.", minimo=0.1),
    C("h_viga", "estaca", "Altura da viga de coroamento", "m", 0.60, "Só com viga de coroamento.", minimo=0.1),
    C("viga_apoio", "estaca", "Considerar a viga de coroamento como mola no topo?", "", "não considerar",
      "O cálculo é por metro de cortina (deformação plana): no meio de uma cortina longa e reta a viga de coroamento anda junto com "
      "as estacas e não trava nada. Ela só segura o topo quando tem onde se apoiar: cantos da escavação ou "
      "contrafortes. 'não considerar': a favor da segurança (a cortina é um balanço puro). 'mola': a viga de coroamento "
      "vira uma mola horizontal no topo, com a sua rigidez vencendo o vão entre esses pontos (entradas abaixo); entra só "
      "no método da viga sobre apoio elástico e no PLAXIS, nunca no cálculo manual da ficha.", "opcao",
      opcoes=["não considerar", "mola (vão entre pontos travados)"]),
    C("L_viga_vao", "estaca", "Viga de coroamento como mola: vão entre pontos travados", "m", 10.0,
      "Distância entre os pontos que não se deslocam (cantos, contrafortes). k = c · E·I / L⁴ por metro: cai com L⁴, "
      "então em vãos longos (> 20 m) a mola fica pequena.", minimo=0.5),
    C("vinculo_viga", "estaca", "Viga de coroamento como mola: vinculação nos pontos travados", "", "biapoiada",
      "biapoiada: k = 384·E·I / (5·L⁴) (flecha 5qL⁴/384EI, a favor da segurança). biengastada: k = 384·E·I / L⁴ "
      "(viga de coroamento contínua nos cantos, mais rígida).", "opcao", opcoes=["biapoiada", "biengastada"]),
    C("fator_I_viga", "estaca", "Viga de coroamento como mola: fator de redução da inércia (fissuração)", "", 0.5,
      "Multiplica a inércia bruta da viga de coroamento (I = h · b³ / 12, flexão no plano horizontal). 0,5 é usual para concreto "
      "fissurado; 1,0 = seção bruta.", minimo=0.05, maximo=1.0),
    C("k_viga_informado", "estaca", "Viga de coroamento como mola: rigidez informada (EA/L do Fixed-end anchor no PLAXIS) (opcional)", "kN/m/m", 0.0,
      "Se você já tem a rigidez da mola do topo (de um modelo 3D, por exemplo), informe aqui; ela substitui o "
      "cálculo pelo vão. 0 = calcular pelo vão.", minimo=0.0),
    # 7. empuxo e ficha
    C("sigma_a_min", "empuxo", "Empuxo ativo mínimo σ'a,min / σ'v (Minimum dimensioning pressure no GEO5)", "", 0.20,
      "Onde a coesão zera ou reduz muito o empuxo ativo (perto do topo), o diagrama atrás da cortina usa no mínimo esta "
      "fração da tensão vertical efetiva: σ'a ≥ σ'a,min/σ'v · σ'v. 0,20 é o valor da configuração do GEO5 (Brasil), o "
      "mesmo da cortina atirantada; use 0 para o Rankine puro.", minimo=0.0, maximo=1.0),
    C("FS_passivo", "empuxo", "FS do empuxo passivo (divide o passivo no cálculo manual)", "", 1.5,
      "O empuxo passivo (na frente, acima do ponto de rotação, e atrás, abaixo dele) é dividido por este fator no "
      "cálculo da ficha e do momento. Bowles (1997) e o USS Steel Sheet Piling Design Manual usam 1,5 a 2,0."),
    C("u_ficha", "empuxo", "Ficha da solução (comprimento da Plate abaixo do fundo no PLAXIS) (Micro Pile abaixo do fundo no Slide)", "m", 0.0,
      "Trecho da estaca abaixo do fundo da escavação. Com 0, o programa usa a ficha mínima do método completo "
      "(arredondada no passo da ficha). Uma ficha menor que a mínima é calculada assim mesmo e aparece como alerta.",
      minimo=0.0, se={"modo": ["programa sem otimizador (solução única)"]}),
    C("ficha_min", "empuxo", "Ficha mínima", "m", 2.0, "Ficha (trecho da estaca abaixo do fundo) mínima, mesmo que o cálculo peça menos."),
    C("ficha_max", "empuxo", "Ficha máxima", "m", 12.0, "Alternativas que pedem ficha maior são descartadas."),
    C("passo_ficha", "empuxo", "Arredondamento da ficha", "m", 0.5, "A ficha calculada é arredondada para cima neste passo."),
    # 8. armadura
    C("fyk", "armadura", "fyk do aço da armadura longitudinal", "MPa", 500.0, "CA-50: 500 MPa (NBR 7480).", minimo=250, maximo=600),
    C("Es_armadura", "armadura", "Módulo do aço da armadura Es", "GPa", 210.0, "NBR 6118, 8.3.5: 210 GPa."),
    C("gamma_f", "armadura", "Coeficiente de majoração das ações γf", "", 1.4,
      "M_d = γf · M_k (NBR 6118 e NBR 8681, combinação normal: 1,4). M_k é o momento característico por estaca."),
    C("gamma_c", "armadura", "Coeficiente de minoração do concreto γc", "", 1.4,
      "NBR 6118: 1,4. A NBR 6122 (Tabela 4) pede valores maiores para algumas estacas moldadas no local: confira "
      "para o tipo de estaca da obra.", minimo=1.0),
    C("gamma_s", "armadura", "Coeficiente de minoração do aço γs", "", 1.15, "NBR 6118: 1,15.", minimo=1.0),
    C("cobrimento", "armadura", "Cobrimento da armadura", "m", 0.05,
      "Do concreto até a face do estribo. Confira a NBR 6122 e a classe de agressividade (NBR 6118, Tabela 7.2).", minimo=0.02),
    C("phi_estribo", "armadura", "Diâmetro do estribo (espiral)", "mm", 6.3, "Só para a posição das barras: r_s = D/2 − c − φ_t − φ_l/2."),
    C("phi_long", "armadura", "Bitola da armadura longitudinal φ_l", "mm", "16",
      "Todas as barras da estaca com esta bitola. O número de barras é calculado.", "opcao", opcoes=BITOLAS),
    C("n_barras_min", "armadura", "Número mínimo de barras longitudinais", "", 6,
      "NBR 6118, 18.4.2.2: seção circular com pelo menos 6 barras ao longo do perímetro.", "int", minimo=4),
    C("rho_min", "armadura", "Taxa mínima de armadura longitudinal ρ_mín (As / Ac)", "%", 0.4,
      "Confira na NBR 6122 (Tabela 4) a taxa mínima do tipo de estaca da obra; para estaca armada para flexão use "
      "também a da NBR 6118 (17.3.5).", minimo=0.0),
    C("rho_max", "armadura", "Taxa máxima de armadura longitudinal ρ_máx (As / Ac)", "%", 4.0,
      "NBR 6118, 17.3.5.3.2: 8 % contando as emendas, ou seja 4 % fora delas. Alternativas que pedem mais são descartadas.",
      minimo=0.5),
    C("d_agregado", "armadura", "Dimensão máxima do agregado", "mm", 19.0,
      "Espaçamento livre mínimo entre barras = máx(20 mm; φ_l; 1,2 · d_agregado) (NBR 6118, 18.4.2.2). Se as barras "
      "não couberem, a alternativa é descartada."),
    # 10. variar
    C("v_D", "variar", "Diâmetro do estacão D (Plate no PLAXIS) (Micro Pile ou volume de concreto no Slide)", "m",
      "0.4, 0.5, 0.6, 0.7, 0.8", "Diâmetros a estudar.", "lista",
      opcoes=["0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1.0", "1.2"], livre=True, se={"modo": ["só triagem (cálculo manual, sem programa)", "programa com otimizador"]}),
    C("v_s", "variar", "Espaçamento entre eixos das estacas s (rigidez por metro da Plate no PLAXIS) (Out-of-Plane Spacing do Micro Pile no Slide)", "m",
      "0.6, 0.8, 1.0, 1.2", "Distância entre eixos de duas estacas vizinhas. Só valem as combinações com s ≥ D e "
      "s − D ≤ vão livre máximo (seção 6).", "lista",
      opcoes=["0.5", "0.6", "0.7", "0.8", "0.9", "1.0", "1.2", "1.5"], livre=True, se={"modo": ["só triagem (cálculo manual, sem programa)", "programa com otimizador"]}),
    C("v_folga_ficha", "variar", "Ficha além do mínimo", "m", "0, 0.5", "Folga extra na ficha (robustez).", "lista",
      opcoes=["0", "0.5", "1", "2"], livre=True, se={"modo": ["só triagem (cálculo manual, sem programa)", "programa com otimizador"]}),
    # 11. critérios
    C("FS_min", "criterios", "Fator de segurança global mínimo (ΣMsf da fase Safety no PLAXIS) (Factor of Safety no Slide)", "", 1.5,
      "PLAXIS: redução de c-φ (ΣMsf). Slide: menor FS entre Spencer e GLE/Morgenstern-Price nas superfícies globais."),
    C("delta_H_max_pct", "criterios", "Deslocamento horizontal máximo / H (|u_x| da Plate no PLAXIS)", "%", 0.50,
      "Deslocamento horizontal máximo da cortina (no topo, no balanço) dividido pela altura escavada."),
    C("recalque_max_mm", "criterios", "Recalque máximo atrás da cortina (u_y para baixo no PLAXIS)", "mm", 25.0,
      "Recalque do terreno atrás da cortina calculado pelo PLAXIS: só o deslocamento vertical para baixo. O "
      "levantamento (u_y para cima) aparece à parte na memória e não reprova.", prog="plaxis"),
    C("pareto_max", "selecao", "Máximo de alternativas na rodada 1 (pontos de Pareto)", "", 12,
      "Na rodada 1 vão para o programa todos os pontos da fronteira de Pareto custo × robustez (mais as escolhas "
      "obrigatórias: extremos, casos comparados e um por diâmetro), até este limite.", "int", se={"modo": ["programa com otimizador"]}),
    C("n_software", "selecao", "Alternativas por rodada no programa", "", 6,
      "Quantas alternativas da triagem vão para o PLAXIS/Slide em cada rodada.", "int", se={"modo": ["programa com otimizador"]}),
    C("rodadas", "selecao", "Rodadas", "", 2,
      "Rodada 1: vai para o programa a seleção da triagem. Rodada 2 em diante: cada reprovada volta corrigida "
      "conforme o motivo, com acréscimos calculados. FS: r = FS_mín/FS e a ficha × r. Deslocamento: r = δ/δ_máx, "
      "com uma versão de D × r^(1/4) (EI cresce com D⁴), outra de s / r (EI por metro cresce com 1/s) e outra de "
      "ficha × r. Momento acima do resistente: a armadura é redimensionada com o momento do programa. Valores "
      "arredondados para cima (D, ficha) ou para baixo (s) no passo do projeto. Com 1, só a seleção inicial.", "int", se={"modo": ["programa com otimizador"]}),
    C("passo_D_s", "selecao", "Arredondamento de D e s nas correções", "m", 0.05,
      "Na correção da rodada 2, o diâmetro calculado sobe e o espaçamento desce até o múltiplo deste passo.", minimo=0.01, se={"modo": ["programa com otimizador"]}),
    # 12. preços
    C("pr_estaca_m3", "precos", "Estacão: perfuração e concreto", "R$/m³ de estaca", 1200.0,
      "Por m³ de estaca (π·D²/4 por metro de estaca)."),
    C("pr_aco_kg", "precos", "Armadura longitudinal (CA-50, cortada, dobrada e colocada)", "R$/kg", 9.0, ""),
    C("pr_viga_topo_m3", "precos", "Viga de coroamento (concreto, forma e aço)", "R$/m³", 2500.0,
      "Custo por m³ de viga de coroamento; por metro de cortina = b · h · preço."),
    # 13. PLAXIS
    C("plaxis_porta", "plaxis", "Porta do servidor do PLAXIS Input", "", 10000, "Porta definida ao abrir o PLAXIS (padrão 10000).", "int", prog="plaxis"),
    C("plaxis_exe", "plaxis", "Executável do PLAXIS 2D Input", "", r"C:\Program Files\Bentley\Plaxis2D\Plaxis2DXInput.exe",
      "Usado pelo botão que abre o PLAXIS com o servidor de scripts.", "txt", prog="plaxis"),
    C("plaxis_python", "plaxis", "Pasta site-packages do Python do PLAXIS", "",
      r"C:\ProgramData\Seequent\PLAXIS Python Distribution V3\python\Lib\site-packages",
      "Onde está o pacote plxscripting. O programa acrescenta esta pasta ao Python.", "txt", prog="plaxis"),
    C("modelos_solo", "plaxis", "Modelos constitutivos (Material model do solo no PLAXIS)", "", "MC",
      "MC (Mohr-Coulomb), HS (Hardening Soil) ou os dois (cada alternativa roda nos dois; HS dobra o tempo).",
      "opcao", prog="plaxis", opcoes=list(MODELOS_SOLO), rotulos={"MC": "MC (Mohr-Coulomb)", "HS": "HS (Hardening Soil)", "MC e HS": "MC e HS (roda os dois)"}),
    C("esc_passo", "plaxis", "Altura de cada etapa de escavação (fases do Staged construction no PLAXIS)", "m", 1.0,
      "A escavação até H é feita em fases desta altura (a última fica com o que sobra). Sem tirantes, a sequência "
      "só muda o caminho de tensões; os resultados da última fase são os que contam.", prog="plaxis", minimo=0.25),
    C("contorno_modo", "contorno", "Contorno do modelo (Model contour no PLAXIS) (External Boundary no Slide)", "",
      "regra do app (com mínimos em metros)",
      "regra do app: no PLAXIS, frente a máx(k·H; 15 m), atrás a máx(k·H; 30 m) e fundo a "
      "máx(k·H; H + ficha + máx(H; 6 m)), com o k abaixo. (No Slide: frente a máx(2H; 15 m), atrás a "
      "máx(3H; 30 m) e fundo a H + ficha + máx(H; 6 m).) "
      "múltiplos de H: frente e trás a k_l·H da face e fundo a k_f·H abaixo da ponta da estaca, sem mínimos em metros.",
      "opcao", opcoes=["regra do app (com mínimos em metros)", "múltiplos de H"]),
    C("plaxis_contorno_H", "contorno", "Regra do app: k (múltiplo de H) no PLAXIS", "× H", 3.5,
      "Contorno curto prende o mecanismo de ruptura e superestima o FS (ΣMsf).", prog="plaxis", minimo=2.0, maximo=6.0,
      se={"contorno_modo": ["regra do app (com mínimos em metros)"]}),
    C("contorno_lateral_H", "contorno", "Múltiplos de H: frente e trás (k_l)", "× H", 3.5,
      "Frente e trás: contorno a k_l·H da face.", minimo=0.5, se={"contorno_modo": ["múltiplos de H"]}),
    C("contorno_fundo_H", "contorno", "Múltiplos de H: fundo abaixo da ponta da estaca (k_f)", "× H", 1.0,
      "Fundo do modelo a k_f·H abaixo da ponta da estaca.", minimo=0.1, se={"contorno_modo": ["múltiplos de H"]}),
    C("malha", "plaxis", "Malha (Element distribution do Mesh no PLAXIS)", "", "fine (0,035)",
      "Distribuição dos elementos do PLAXIS. Mais fina = mais precisa e mais lenta.", "opcao", prog="plaxis",
      opcoes=list(MALHAS)),
    C("plaxis_c_min", "plaxis", "Coesão mínima no PLAXIS, terreno horizontal (cRef das camadas com c' menor)", "kPa", 0.1,
      "O PLAXIS calcula mal solo com c' = 0 (a ruptura começa na superfície sem confinamento); as camadas com c' "
      "menor que este valor entram com ele. Com 0,1 kPa o caso padrão roda no terreno horizontal.",
      prog="plaxis", minimo=0.0, maximo=5.0, se={"terreno_tipo": [T.HORIZONTAL]}),
    C("plaxis_c_min_talude", "plaxis", "Coesão mínima no PLAXIS, terreno inclinado (cRef das camadas com c' menor)",
      "kPa", 2.0,
      "Com talude e sobrecarga, o aterro de c' = 0 não converge no PLAXIS: com 0,1 kPa a fase 1 parou em 83 % da "
      "carga, com 1 kPa a escavação de 2 m parou em 98 % e com 2 kPa todas as fases calcularam (PLAXIS 2024.2, "
      "23/12/2026; adotado pelo Victor em 24/12/2026). A coesão a mais aumenta a resistência e eleva o FS, contra a "
      "segurança: sem sobrecarga, 1,50 com 0,1 kPa e 1,54 com 2 kPa (+2 %).",
      prog="plaxis", minimo=0.0, maximo=5.0, se={"terreno_tipo": [t for t in T.TIPOS if t != T.HORIZONTAL]}),
    C("hs_fator_Eoed", "plaxis", "HS: Eoed,ref / E50,ref (Hardening Soil no PLAXIS)", "", 1.0, "Hardening Soil: E50,ref = E da camada.", prog="plaxis"),
    C("hs_fator_Eur", "plaxis", "HS: Eur,ref / E50,ref (Hardening Soil no PLAXIS)", "", 3.0, "", prog="plaxis"),
    C("hs_m", "plaxis", "HS: expoente m (power no Hardening Soil do PLAXIS)", "", 0.5, "", prog="plaxis"),
    C("hs_pref", "plaxis", "HS: p_ref (pref no Hardening Soil do PLAXIS)", "kPa", 100.0, "", prog="plaxis"),
    C("hs_nu_ur", "plaxis", "HS: ν_ur (nu_ur no Hardening Soil do PLAXIS)", "", 0.2, "", prog="plaxis"),
    # 13. Slide
    C("slide_aslide", "slide", "Motor do Slide (aslidew.exe)", "", r"C:\Users\User\Desktop\Slide\aslidew.exe",
      "Executável que calcula o .slim pela linha de comando (não precisa abrir o Slide).", "txt", prog="slide"),
    C("slide_exe", "slide", "Slide.exe que o programa deve usar", "", r"C:\Users\User\Desktop\Slide\Slide.exe",
      "O Slide é SEMPRE aberto por este executável (e o SlideInterpret da mesma pasta), para os prints da memória e "
      "para abrir modelos. As DLLs que faltarem nessa pasta são procuradas na instalação do Slide 6.0 em Program Files.",
      "txt", prog="slide"),
    C("slide_grelha_modo", "slide", "Grelha de centros da busca circular (Grid no Slide)", "", "regra do app",
      "regra do app: x de −1,5·H a 1,0·H a partir da face, y de 0 a 2,0·H acima do topo, 20 × 20 intervalos. "
      "personalizada: os campos abaixo.", "opcao", prog="slide", opcoes=["regra do app", "personalizada"]),
    C("slide_grelha_x1_H", "slide", "Grelha: x inicial (múltiplo de H a partir da face; negativo = à frente)", "× H", -1.5, "",
      prog="slide", se={"slide_grelha_modo": ["personalizada"]}),
    C("slide_grelha_x2_H", "slide", "Grelha: x final (múltiplo de H a partir da face)", "× H", 1.0, "", prog="slide",
      se={"slide_grelha_modo": ["personalizada"]}),
    C("slide_grelha_y1_H", "slide", "Grelha: y inicial (múltiplo de H acima do topo)", "× H", 0.0, "", prog="slide",
      se={"slide_grelha_modo": ["personalizada"]}),
    C("slide_grelha_y2_H", "slide", "Grelha: y final (múltiplo de H acima do topo)", "× H", 2.0, "", prog="slide",
      se={"slide_grelha_modo": ["personalizada"]}),
    C("slide_grelha_n", "slide", "Grelha: número de intervalos em cada direção (Grid Interval no Slide)", "", 20, "",
      "int", prog="slide", minimo=2, maximo=60, se={"slide_grelha_modo": ["personalizada"]}),
    C("slide_prof_min", "slide", "Profundidade mínima da superfície (Minimum Depth do Surface Options no Slide)", "m", 1.0,
      "Descarta lentes rasas na face da escavação.", prog="slide"),
    C("slide_timeout", "slide", "Tempo máximo por cálculo (Compute do aslidew)", "s", 600, "", "int", prog="slide"),
    C("slide_capturar_tela", "slide", "Print da tela do Slide e do SlideInterpret (Info Viewer) na memória", "", "sim",
      "Para as alternativas escolhidas, o programa abre o SlideInterpret (mesma pasta do aslidew.exe) com o modelo "
      "calculado, copia a janela e fecha. A janela aparece na tela por uns 15 s por busca: não mexa no mouse nesse "
      "tempo. 'não': a memória fica só com os desenhos feitos pelo programa a partir dos arquivos do Slide.",
      "opcao", prog="slide", opcoes=["sim", "não"]),
]

# campos que só fazem sentido com outra escolha (somem da tela e da memória quando não se aplicam)
_COM_VIGA = {"viga_topo": [VIGA_COM, VIGA_COMPARAR]}
_MOLA = {"viga_apoio": ["mola (vão entre pontos travados)"]}
_HS = {"modelos_solo": ["HS", "MC e HS"]}
SE_EXTRA = {
    "b_viga": _COM_VIGA, "h_viga": _COM_VIGA, "viga_apoio": _COM_VIGA, "pr_viga_topo_m3": _COM_VIGA,
    "L_viga_vao": dict(_COM_VIGA, **_MOLA), "vinculo_viga": dict(_COM_VIGA, **_MOLA),
    "fator_I_viga": dict(_COM_VIGA, **_MOLA), "k_viga_informado": dict(_COM_VIGA, **_MOLA),
    "hs_fator_Eoed": _HS, "hs_fator_Eur": _HS, "hs_m": _HS, "hs_pref": _HS, "hs_nu_ur": _HS,
}
for _c in CAMPOS:
    if _c["k"] in SE_EXTRA:
        _c["se"] = dict(_c.get("se") or {}, **SE_EXTRA[_c["k"]])
_POR_CHAVE = {c["k"]: c for c in CAMPOS}

CAMADA_COLUNAS = [
    ("nome", "Nome", "", "txt"), ("tipo", "Tipo (para E pelo N)", "", "opcao"), ("espessura", "Espessura", "m", "num"),
    ("gamma", "γ natural (γunsat no PLAXIS) (Unit Weight no Slide)", "kN/m³", "num"),
    ("gamma_sat", "γ saturado (γsat no PLAXIS) (Saturated Unit Weight no Slide)", "kN/m³", "num"),
    ("c", "c' (c'ref no PLAXIS) (Cohesion no Slide)", "kPa", "num"),
    ("phi", "φ' (φ' no PLAXIS) (Phi no Slide)", "°", "num"), ("E", "E (E' ou E50,ref no PLAXIS) (vazio = estimado pelo N_SPT)", "MPa", "num"),
    ("nu", "ν (ν' no PLAXIS)", "", "num"),
    ("NSPT", "N_SPT médio", "golpes", "num"), ("Rinter", "R_inter (Rinter no PLAXIS)", "", "num"),
]

CAMADAS_PADRAO = [
    {"nome": "Aterro argilo-siltoso", "tipo": "argila siltosa", "espessura": 2.0, "gamma": 17.0, "gamma_sat": 18.0,
     "c": 5.0, "phi": 26.0, "E": None, "nu": 0.33, "NSPT": 6, "Rinter": 0.67},
    {"nome": "Silte arenoso (solo residual)", "tipo": "solo residual (silte arenoso)", "espessura": 20.0, "gamma": 18.0,
     "gamma_sat": 19.0, "c": 10.0, "phi": 30.0, "E": None, "nu": 0.30, "NSPT": 15, "Rinter": 0.67},
]

POR_CHAVE = _POR_CHAVE
CHAVES_VARIAR = ["D", "s", "folga_ficha", "viga_topo"]
GAMMA_W = 10.0


# ----------------------------------------------------------------------------- projeto
def padrao(programa="ambos"):
    p = {c["k"]: c["padrao"] for c in CAMPOS if c["prog"] in ("ambos", programa) or programa == "ambos"}
    p["camadas"] = copy.deepcopy(CAMADAS_PADRAO)
    p["sondagem"] = []
    p["programa"] = programa
    return p


def so_programa(texto, programa):
    """Tira do texto o que é só do outro programa: o programa do PLAXIS não fala do Slide e vice-versa.
    Remove parênteses e frases que citam o outro; 'PLAXIS/Slide' vira o nome do programa atual."""
    import re
    if programa == "geo5":                      # nomes reais do GEO5 no lugar dos do PLAXIS e do Slide
        from .geo5.nomes import traduzir
        return traduzir(texto)
    if not texto or programa not in ("plaxis", "slide"):
        return texto
    atual, outro = ("PLAXIS", "Slide") if programa == "plaxis" else ("Slide", "PLAXIS")
    t = re.sub(r"PLAXIS ?/ ?Slide|PLAXIS ou (o )?Slide|PLAXIS e (o )?Slide", atual, texto)
    t = re.sub(r"\s*\([^()]*\b" + outro + r"\b[^()]*\)", "", t)
    frases = re.split(r"(?<=[.;])\s+", t)
    t = " ".join(f for f in frases if not re.search(r"\b" + outro + r"\b", f))
    return t.strip()


def esquema(programa):
    """O que a interface precisa para montar o formulário."""
    grupos = [g for g in GRUPOS if g[0] not in ("plaxis", "slide") or g[0] == programa]
    campos = []
    for c in CAMPOS:
        if c["prog"] in ("ambos", programa):
            campos.append(dict(c, rot=so_programa(c["rot"], programa), ajuda=so_programa(c["ajuda"], programa)))
    cols = [x for x in CAMADA_COLUNAS if not (programa == "slide" and x[0] == "Rinter")]
    return {"programa": programa,
            "grupos": [{"id": g, "titulo": t, "texto": so_programa(x, programa),
                        "aba": "otimizador" if g in ABA_OTIMIZADOR else "entradas"} for g, t, x in grupos],
            "campos": campos,
            "camada_colunas": [{"k": k, "rot": so_programa(r, programa), "un": u, "tipo": t} for k, r, u, t in cols],
            "tipos_solo": list(TIPOS_SOLO), "padrao": padrao(programa),
            "antigos": {"modo": MODOS_ANTIGOS, "viga_topo": VIGA_ANTIGAS}}


def _num(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return float(str(v).replace(",", ".").strip())


def lista(v):
    """'1, 2, 3' ou '1.5; 2' -> [1.0, 2.0]; textos ficam texto."""
    if isinstance(v, (list, tuple)):
        itens = list(v)
    else:
        txt = str(v)
        if ";" in txt:          # "1,5; 2,0": separador ; e vírgula decimal
            itens = [x.strip() for x in txt.split(";")]
        else:                   # "1.5, 2.0" ou "1.5 2.0": separador vírgula/espaço e ponto decimal
            itens = txt.replace(",", " ").split()
    saida = []
    for x in itens:
        x = str(x).strip().strip(",")
        if not x:
            continue
        try:
            saida.append(float(x.replace(",", ".")))
        except ValueError:
            saida.append(x.lower())
    return saida


def normalizar(p):
    """Completa com os padrões, converte números e confere o que é obrigatório. Devolve (projeto, erros)."""
    prog = p.get("programa", "ambos")
    base = padrao(prog)
    base.update({k: v for k, v in p.items() if v is not None})
    base["modo"] = MODOS_ANTIGOS.get(base.get("modo"), base.get("modo"))
    base["viga_topo"] = VIGA_ANTIGAS.get(base.get("viga_topo"), base.get("viga_topo"))
    if not base.get("terreno_tipo"):      # projetos de antes dos tipos de terreno: horizontal
        base["terreno_tipo"] = T.HORIZONTAL
    ms = base.get("modelos_solo")
    if isinstance(ms, list) or (isinstance(ms, str) and ms not in MODELOS_SOLO):
        itens = [str(x).upper() for x in (ms if isinstance(ms, list) else lista(ms))]
        base["modelos_solo"] = "MC e HS" if {"MC", "HS"} <= set(itens) else ("HS" if itens == ["HS"] else "MC")
    if not isinstance(base.get("malha"), str) or base["malha"] not in MALHAS:
        x = _num(base.get("malha")) or 0.05
        base["malha"] = min(MALHAS, key=lambda k: abs(MALHAS[k] - x))
    erros = []
    for c in CAMPOS:
        if c["k"] not in base:
            continue
        v = base[c["k"]]
        try:
            if c["tipo"] in ("num", "int"):
                x = _num(v)
                if x is None:
                    if visivel(c, base) and c["prog"] in ("ambos", base.get("programa")):
                        erros.append(f"{c['rot']}: campo vazio (informe um valor)")
                    x = float(c["padrao"])
                if c["tipo"] == "int":
                    x = int(round(x))
                if c["min"] is not None and x < c["min"]:
                    erros.append(f"{c['rot']}: mínimo {c['min']}")
                if c["max"] is not None and x > c["max"]:
                    erros.append(f"{c['rot']}: máximo {c['max']}")
                base[c["k"]] = x
            elif c["tipo"] == "lista":
                base[c["k"]] = lista(v)
                if not base[c["k"]]:
                    erros.append(f"{c['rot']}: lista vazia")
                elif any(not isinstance(x, float) for x in base[c["k"]]):
                    erros.append(f"{c['rot']}: só números")
            elif c["tipo"] == "opcao":
                base[c["k"]] = "" if v is None else str(v)
                if c["opcoes"] and base[c["k"]] not in [str(o) for o in c["opcoes"]]:
                    if c["k"] == "phi_long" and _num(v) is not None:
                        base[c["k"]] = str(_num(v)).rstrip("0").rstrip(".")
                    if base[c["k"]] not in [str(o) for o in c["opcoes"]]:
                        erros.append(f"{c['rot']}: escolha uma das opções ({v!r} não existe)")
            else:
                base[c["k"]] = "" if v is None else str(v)
        except (TypeError, ValueError):
            erros.append(f"{c['rot']}: valor inválido ({v!r})")
    if not erros:
        erros += T.erros(base)
    if base.get("modo") == MODO_UNICA and not erros and base["u_s"] < base["u_D"] - 1e-9:
        erros.append("solução única: o espaçamento s deve ser maior ou igual ao diâmetro D")
    for k, rot in (("v_D", "Diâmetro"), ("v_s", "Espaçamento")):
        if any(isinstance(x, float) and x <= 0 for x in base.get(k) or []):
            erros.append(f"{rot}: valores devem ser > 0")
    cams = []
    for i, cm in enumerate(base.get("camadas") or [], 1):
        d = dict(cm)
        for k in ("espessura", "gamma", "gamma_sat", "c", "phi", "E", "nu", "NSPT", "Rinter"):
            try:
                d[k] = _num(d.get(k))
            except ValueError:
                erros.append(f"camada {i}: {k} inválido")
                d[k] = None
        rot_k = {"gamma": "γ", "gamma_sat": "γ_sat (se for igual a γ, repita o valor)", "c": "c'", "phi": "φ'",
                 "nu": "ν (Poisson)"}
        obrig = ["gamma", "gamma_sat", "c", "phi", "nu"] + (["Rinter"] if base.get("programa") == "plaxis" else [])
        for k in obrig:
            if d.get(k) is None:
                erros.append(f"camada {i} ({d.get('nome') or 'sem nome'}): falta {rot_k.get(k, k)}")
        if d.get("espessura") is None or d["espessura"] <= 0:
            erros.append(f"camada {i}: espessura deve ser > 0")
        d["nome"] = d.get("nome") or f"Camada {i}"
        if d.get("tipo") not in TIPOS_SOLO:
            erros.append(f"camada {i} ({d['nome']}): escolha o tipo de solo (entra no E por Teixeira e Godoy)")
        cams.append(d)
    if not cams:
        erros.append("informe pelo menos uma camada de solo")
    base["camadas"] = cams
    son = []
    for s in base.get("sondagem") or []:
        try:
            z, n = _num(s.get("prof")), _num(s.get("N"))
        except (ValueError, AttributeError):
            continue
        if z is not None and n is not None:
            son.append({"prof": z, "N": n})
    base["sondagem"] = sorted(son, key=lambda s: s["prof"])
    # sem E e sem N_SPT (nem da camada nem da sondagem) é erro: o programa não supõe valor
    z = 0.0
    for i, d in enumerate(cams, 1):
        z_topo, z = z, z + (d.get("espessura") or 0.0)
        if d.get("NSPT") or d.get("E"):
            continue
        if N_sondagem(d, z_topo, z, son) is None:
            erros.append(f"camada {i} ({d.get('nome')}): sem N_SPT e sem E" + (" (e a sondagem não tem ponto dentro dela)"
                         if son else "") + ". Informe o E (MPa) ou o N_SPT, ou preencha a sondagem (seção 4)")
    if not erros and base["q_x2"] <= base["q_x1"] and base["q"] > 0:
        erros.append("o fim da sobrecarga deve ficar depois do início")
    return base, erros


def ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def gravar(p, caminho):
    q = {k: v for k, v in p.items() if not k.startswith("_") and k not in ("plaxis_senha",)}
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    Path(caminho).write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    return caminho


# ----------------------------------------------------------------------------- valores adotados / calculados
def br(x, n=2):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def N_sondagem(cm, z_topo, z_base, sondagem):
    """N_SPT médio da sondagem dentro da camada (None se não há ponto da sondagem nela)."""
    ns = [s["N"] for s in sondagem or [] if z_topo - 1e-9 <= s["prof"] <= z_base + 1e-9]
    return sum(ns) / len(ns) if ns else None


def E_camada(cm, N_son=None):
    """E (kPa) da camada e a explicação: informado ou Teixeira e Godoy (E = α · K · N). Sem E e sem N é erro."""
    if cm.get("E"):
        return cm["E"] * 1000.0, f"informado pelo usuário: E = {br(cm['E'], 1)} MPa"
    a, K = TIPOS_SOLO[cm["tipo"]]
    if cm.get("NSPT"):
        N, orig = cm["NSPT"], "N_SPT da camada"
    elif N_son is not None:
        N, orig = N_son, "N_SPT médio da sondagem dentro da camada"
    else:
        raise ValueError(f"camada {cm.get('nome')}: sem E e sem N_SPT (nem na camada nem na sondagem)")
    E = a * K * N
    return E * 1000.0, (f"Teixeira e Godoy (1996), {cm['tipo']}: E = α · K · N = {a} · {br(K)} · {br(N, 0)} = "
                        f"{br(E, 1)} MPa ({orig})")


def concreto(p):
    """Ecs e resistências de cálculo (NBR 6118)."""
    fck = p["fck"]
    Eci = p["alfa_E"] * 5600 * math.sqrt(fck)
    ai = min(0.8 + 0.2 * fck / 80, 1.0)
    return {"Eci": Eci, "ai": ai, "Ecs": ai * Eci, "fcd": fck / p["gamma_c"], "fyd": p["fyk"] / p["gamma_s"]}


def props_estaca(p, D, s, cams, Ecs):
    """Rigidez e peso por metro de cortina para um diâmetro D e um espaçamento s; k_h de cada camada (Schmitt)."""
    A = math.pi * D ** 2 / 4
    I = math.pi * D ** 4 / 64
    EA = Ecs * 1000 * A / s
    EI = Ecs * 1000 * I / s
    g1 = p["camadas"][0]["gamma"]
    w = (p["gamma_concreto"] - g1) * A / s
    fctd = 0.21 * p["fck"] ** (2 / 3) / p["gamma_c"]
    bw = D * math.sqrt(math.pi) / 2
    Vc = 0.6 * fctd * 1000 * bw * 0.9 * bw
    kh = [2.1 * c["Eoed"] ** (4 / 3) / EI ** (1 / 3) for c in cams]
    return {"D": D, "s": s, "A": A, "I": I, "EA": EA, "EI": EI, "w": w, "V_c": Vc, "kh": kh,
            "V": p["V_Rd"] if p.get("V_Rd") else Vc}


def derivados(p):
    """Valores calculados pelo programa a partir das entradas: [{rot, valor, un, conta}] e um dicionário."""
    out, d = [], {}

    def add(chave, rot, valor, un, conta):
        d[chave] = valor
        out.append({"k": chave, "rot": rot, "valor": valor, "un": un, "conta": conta})

    cc = concreto(p)
    fck = p["fck"]
    Ecs = cc["Ecs"]
    add("Ecs", "Módulo secante do concreto Ecs", Ecs, "MPa",
        f"NBR 6118: Eci = αE · 5600 · √fck = {br(p['alfa_E'])} · 5600 · √{br(fck, 0)} = {br(cc['Eci'], 0)} MPa; "
        f"αi = 0,8 + 0,2 · fck/80 = {br(cc['ai'], 3)} (≤ 1); Ecs = αi · Eci = {br(Ecs, 0)} MPa")
    add("fcd", "Resistência de cálculo do concreto fcd", cc["fcd"], "MPa",
        f"fcd = fck / γc = {br(fck, 0)} / {br(p['gamma_c'])} = {br(cc['fcd'], 2)} MPa; diagrama parábola-retângulo "
        f"com σc,máx = 0,85 · fcd = {br(0.85 * cc['fcd'], 2)} MPa, εc2 = 2 ‰, εcu = 3,5 ‰ (NBR 6118, 8.2.10.1)")
    add("fyd", "Resistência de cálculo do aço fyd", cc["fyd"], "MPa",
        f"fyd = fyk / γs = {br(p['fyk'], 0)} / {br(p['gamma_s'])} = {br(cc['fyd'], 1)} MPa; "
        f"εyd = fyd / Es = {br(cc['fyd'] / (p['Es_armadura'] * 1000) * 1000, 3)} ‰")
    phi = float(p["phi_long"])
    sl = max(20.0, phi, 1.2 * p["d_agregado"])
    add("s_livre_min", "Espaçamento livre mínimo entre barras", sl, "mm",
        f"NBR 6118, 18.4.2.2: máx(20 mm; φ_l = {br(phi, 1)} mm; 1,2 · d_agr = {br(1.2 * p['d_agregado'], 1)} mm) = {br(sl, 1)} mm")
    # viga de coroamento como mola horizontal no topo
    Lv, kinf = p.get("L_viga_vao") or 0.0, p.get("k_viga_informado") or 0.0
    modo_v = p.get("viga_apoio", "não considerar")
    if not modo_v.startswith("mola"):
        add("k_viga", "Mola horizontal da viga de coroamento no topo", 0.0, "kN/m/m",
            "não considerada: a viga de coroamento não trava o topo no cálculo (a favor da segurança)")
    elif kinf > 0:
        add("k_viga", "Mola horizontal da viga de coroamento no topo", kinf, "kN/m/m", "informada pelo usuário")
    else:
        Iv = p["h_viga"] * p["b_viga"] ** 3 / 12 * p.get("fator_I_viga", 0.5)
        EIv = Ecs * 1000 * Iv
        c_, txt = (384 / 5, "384/5") if p.get("vinculo_viga", "biapoiada") == "biapoiada" else (384.0, "384")
        kv = c_ * EIv / Lv ** 4
        add("k_viga", "Mola horizontal da viga de coroamento no topo", kv, "kN/m/m",
            f"I = fator · h · b³ / 12 = {br(p.get('fator_I_viga', 0.5))} · {br(p['h_viga'])} · {br(p['b_viga'])}³ / 12 = "
            f"{br(Iv, 5)} m⁴; E·I = {br(EIv, 0)} kN·m²; viga de coroamento {p.get('vinculo_viga', 'biapoiada')} de vão L = {br(Lv)} m sob carga "
            f"uniforme: k = {txt} · E·I / L⁴ = {br(kv, 0)} kN/m por metro de cortina (só nas alternativas com viga de coroamento)")
    # NA no lado escavado
    zwe = max(p["zw"], p["H"])
    add("zw_escavacao", "NA no lado escavado (profundidade)", zwe, "m",
        f"z_w,esc = max(z_w; H) = max({br(p['zw'])}; {br(p['H'])}) = {br(zwe)} m: rebaixado no fundo quando estiver acima dele")
    # camadas: E e K
    z = 0.0
    cam = []
    for i, cm in enumerate(p["camadas"]):
        E, txt = E_camada(cm, N_sondagem(cm, z, z + cm["espessura"], p.get("sondagem")))
        nu = cm["nu"]
        Eoed = E * (1 - nu) / ((1 + nu) * (1 - 2 * nu))
        ka = math.tan(math.radians(45 - cm["phi"] / 2)) ** 2
        cam.append({"i": i, "nome": cm["nome"], "z_topo": z, "z_base": z + cm["espessura"], "E": E, "E_txt": txt,
                    "Eoed": Eoed, "Ka": ka, "Kp": 1 / ka, "K0": 1 - math.sin(math.radians(cm["phi"])),
                    "phi": cm["phi"], "psi": max(cm["phi"] - 30.0, 0.0)})
        z += cm["espessura"]
    d["camadas"] = cam
    for c in cam:
        add(f"E_{c['i']}", f"E da camada {c['nome']}", c["E"] / 1000, "MPa", c["E_txt"])
    for c in cam:
        add(f"K_{c['i']}", f"Coeficientes de empuxo: {c['nome']}", c["Ka"], "",
            f"Rankine: Ka = tan²(45 − φ/2) = {br(c['Ka'], 3)}; Kp = 1/Ka = {br(c['Kp'], 3)}; "
            f"Jaky: K0 = 1 − sen φ = {br(c['K0'], 3)}")
    if p.get("programa") == "plaxis":
        for c in cam:
            add(f"psi_{c['i']}", f"Dilatancy angle ψ (PLAXIS): {c['nome']}", c["psi"], "°",
                f"Bolton (1986): ψ = máx(φ' − 30°; 0) = máx({br(c['phi'], 1)} − 30; 0) = {br(c['psi'], 1)}°")
    # estacas: uma linha por diâmetro e por par (D, s) estudado
    Ds = sorted({float(x) for x in p.get("v_D") or [] if isinstance(x, float)})
    ss = sorted({float(x) for x in p.get("v_s") or [] if isinstance(x, float)})
    d["estacas"] = {}
    for D in Ds:
        A, I = math.pi * D ** 2 / 4, math.pi * D ** 4 / 64
        pe = props_estaca(p, D, 1.0, cam, Ecs)
        add(f"sec_{D}", f"Estaca D = {br(D)} m: área e inércia", A, "m²",
            f"A = π · D² / 4 = {br(A, 4)} m²; I = π · D⁴ / 64 = {br(I, 6)} m⁴; "
            + (f"V_Rd (Micro Pile no Slide) = {br(p['V_Rd'], 1)} kN (informado)" if p.get("V_Rd") else
               f"Vc0 = 0,6 · fctd · bw · d = {br(pe['V_c'], 1)} kN (NBR 6118 modelo I, só concreto; fctd = 0,21·fck^(2/3)/γc, "
               "bw = D·√π/2, d = 0,9·bw)"))
        for s in ss:
            if s < D - 1e-9 or s - D > p["vao_livre_max"] + 1e-9:
                continue
            pe = props_estaca(p, D, s, cam, Ecs)
            d["estacas"][(D, s)] = pe
            add(f"EI_{D}_{s}", f"D = {br(D)} m a cada s = {br(s)} m: rigidez por metro", pe["EI"], "kN·m²/m",
                f"EA = Ecs · A / s = {br(pe['EA'], 0)} kN/m; EI = Ecs · I / s = {br(pe['EI'], 0)} kN·m²/m; "
                f"w (Plate) = (γc − γsolo) · A / s = {br(pe['w'], 3)} kN/m/m; k_h (Schmitt, 1995: 2,1 · Eoed^(4/3) / "
                "EI^(1/3)) por camada: " + "; ".join(f"{c['nome']} {br(k, 0)} kN/m³" for c, k in zip(cam, pe["kh"])))
    for c in cam:
        add(f"Eoed_{c['i']}", f"Módulo oedométrico: {c['nome']}", c["Eoed"] / 1000, "MPa",
            f"Eoed = E(1−ν)/((1+ν)(1−2ν)) = {br(c['Eoed'] / 1000, 1)} MPa (entra no k_h de Schmitt)")
    return out, d


def parametros(p):
    """Dicionário usado pelo cálculo manual e pela otimização."""
    _, d = derivados(p)
    par = {k: p[k] for k in ("FS_passivo", "ficha_min", "ficha_max", "passo_ficha", "b_viga", "h_viga", "vao_livre_max",
                             "gamma_f", "cobrimento", "phi_estribo", "n_barras_min", "rho_min", "rho_max",
                             "d_agregado", "fck", "passo_D_s", "delta_H_max_pct")}
    par["phi_long"] = float(p["phi_long"])
    par["Es"] = p["Es_armadura"] * 1000.0          # MPa
    cc = concreto(p)
    par["fcd"], par["fyd"] = cc["fcd"], cc["fyd"]
    par["Ecs"] = cc["Ecs"]
    par["k_viga"] = d.get("k_viga", 0.0)
    par["viga_apoio"] = "mola" if p.get("viga_apoio", "").startswith("mola") else "nao"
    par["precos"] = {k[3:]: p[k] for k in p if k.startswith("pr_")}
    par["derivados"] = d
    par["projeto"] = p
    return par


def grade(p):
    """Listas a combinar. viga_topo: 0 = sem viga de coroamento; 1 = com viga de coroamento."""
    op = VIGA_ANTIGAS.get(p.get("viga_topo"), p.get("viga_topo") or VIGA_SEM)
    vt = [0] if op == VIGA_SEM else ([1] if op == VIGA_COM else [0, 1])
    if p.get("modo") == MODO_UNICA:
        return {"D": [p["u_D"]], "s": [p["u_s"]], "folga_ficha": [0.0], "viga_topo": vt,
                "ficha_fixa": [p.get("u_ficha") or 0.0]}
    return {"D": sorted(set(p["v_D"])), "s": sorted(set(p["v_s"])), "folga_ficha": sorted(set(p["v_folga_ficha"])),
            "viga_topo": vt}
