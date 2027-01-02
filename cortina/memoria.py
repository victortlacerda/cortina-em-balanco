"""Memória de cálculo passo a passo da cortina em balanço (HTML, PDF e Word), igual para o PLAXIS e para o Slide.

Ordem: método → dados informados → valores adotados/calculados (com a conta) → tensões e empuxos → triagem →
alternativas calculadas no programa → quadro de decisão → passo a passo completo das escolhidas (ficha pelo método
completo, diagramas, método da viga sobre apoio elástico, armadura NBR 6118, programa, custo, croquis) → limitações.
Texto e tabelas em preto e branco; figuras e croquis coloridos (padrão ABNT).
"""
from __future__ import annotations

import math
import re
import time
from pathlib import Path

from . import documento as DOC
from . import entrada as E
from . import manual as MAN

REFERENCIAS = [
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6118**: projeto de estruturas de concreto. Rio de Janeiro: ABNT, 2023.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6122**: projeto e execução de fundações. Rio de Janeiro: ABNT, 2022.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 8681**: ações e segurança nas estruturas: procedimento. "
    "Rio de Janeiro: ABNT, 2003.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 11682**: estabilidade de encostas. Rio de Janeiro: ABNT, 2009.",
    "BOWLES, J. E. **Foundation analysis and design**. 5. ed. New York: McGraw-Hill, 1997.",
    "JÁKY, J. A nyugalmi nyomás tényezője [O coeficiente de empuxo em repouso]. **Magyar Mérnök- és Építész-Egylet "
    "Közlönye**, Budapest, p. 355-358, 1944.",
    "PADFIELD, C. J.; MAIR, R. J. **Design of retaining walls embedded in stiff clay**. London: Construction "
    "Industry Research and Information Association, 1984. (CIRIA Report 104).",
    "RANKINE, W. J. M. On the stability of loose earth. **Philosophical Transactions of the Royal Society of London**, "
    "London, v. 147, p. 9-27, 1857.",
    "SCHMITT, P. Méthode empirique d'évaluation du coefficient de réaction du sol vis-à-vis des ouvrages de soutènement "
    "souples. **Revue Française de Géotechnique**, Paris, n. 71, p. 3-10, 1995.",
    "TEIXEIRA, A. H.; GODOY, N. S. Análise, projeto e execução de fundações rasas. In: HACHICH, W. et al. (ed.). "
    "**Fundações**: teoria e prática. 2. ed. São Paulo: Pini, 1998.",
    "UNITED STATES STEEL. **Steel sheet piling design manual**. Pittsburgh: United States Steel, 1984.",
]
REF_PROGRAMA = {
    "plaxis": ["BENTLEY SYSTEMS. **PLAXIS 2D**: reference manual. Exton: Bentley Systems, 2024.",
               "BOLTON, M. D. The strength and dilatancy of sands. **Géotechnique**, v. 36, n. 1, p. 65-78, 1986."],
    "slide": ["ROCSCIENCE. **Slide**: 2D limit equilibrium slope stability analysis. Version 6.0. Toronto: Rocscience, 2010."],
}
NOMES_ESC = {"melhor_reprovada": "Melhor entre as reprovadas (NÃO aprovada)", "mais_economica": "Mais econômica",
             "equilibrada": "Equilibrada", "mais_conservadora": "Mais conservadora",
             "solucao_unica": "Solução avaliada", "solucao_unica_2": "Solução avaliada (outra opção de viga de coroamento)"}
PRINTS_PRINCIPAIS = ("slide_tela_modelo", "slide_tela_resultado", "slide_superficie", "slide_fs_metodos", "plaxis_modelo",
                     "plaxis_deslocamento_momento_fases", "plaxis_recalque", "plaxis_curva_msf")
br = E.br


def L(x, n=2):
    """Número para dentro de uma equação LaTeX (vírgula decimal sem espaço)."""
    return br(x, n).replace(".", "{.}").replace(",", "{,}")


def _valor_campo(c, v):
    if c["tipo"] == "lista":
        return ", ".join(br(x, 2) if isinstance(x, float) else str(x) for x in v)
    if c["tipo"] == "num":
        return br(v, 3).rstrip("0").rstrip(",") if isinstance(v, float) else str(v)
    if c.get("rotulos") and v in c["rotulos"]:
        return c["rotulos"][v]
    return str(v) if v not in (None, "") else "—"


def secao_entradas(doc, p, programa):
    doc.h(1, "2. Dados informados pelo usuário")
    doc.p("Tudo o que está nesta seção foi digitado (ou confirmado) pelo usuário na tela de entrada. Valores em branco "
          "foram completados com o padrão mostrado na tela.")
    n = 0

    def sub(titulo):
        nonlocal n
        n += 1
        t = re.sub(r"^O?\d+\.\s*", "", titulo)
        doc.h(2, f"2.{n} {t}")
    for gid, titulo, texto in E.GRUPOS:
        if gid in ("plaxis", "slide") and gid != programa:
            continue
        if gid == "solo":
            sub(titulo)
            doc.tab(["Camada", "Tipo", "Espessura (m)", "γ (kN/m³)", "γsat (kN/m³)", "c' (kPa)", "φ' (°)", "E (MPa)",
                     "ν", "N_SPT"],
                    [[c["nome"], c["tipo"], br(c["espessura"]), br(c["gamma"], 1), br(c.get("gamma_sat") or c["gamma"], 1),
                      br(c["c"], 1), br(c["phi"], 1), br(c["E"], 1) if c.get("E") else "pelo N", br(c.get("nu")),
                      br(c.get("NSPT") or 0, 0)] for c in p["camadas"]],
                    "A última camada continua até o fundo do modelo.")
            continue
        if gid == "sondagem":
            if p.get("sondagem"):
                sub(titulo)
                doc.tab(["Profundidade (m)", "N_SPT"], [[br(s["prof"]), br(s["N"], 0)] for s in p["sondagem"]])
            continue
        campos = [c for c in E.CAMPOS if c["g"] == gid and c["k"] in p and c["prog"] in ("ambos", programa)
                  and E.visivel(c, p)]
        if not campos:
            continue
        sub(titulo)
        doc.tab(["Item", "Valor", "Unidade"], [[E.so_programa(c["rot"], programa), _valor_campo(c, p[c["k"]]), c["un"]] for c in campos])


def secao_variar(p, programa):
    """Número da subseção 'Alternativas a estudar' dentro da seção 2 (mesma contagem de secao_entradas)."""
    n = 0
    for gid, _, _ in E.GRUPOS:
        if gid in ("plaxis", "slide") and gid != programa:
            continue
        if gid == "sondagem" and not p.get("sondagem"):
            continue
        if gid not in ("solo", "sondagem") and not any(c["g"] == gid and c["k"] in p and c["prog"] in ("ambos", programa)
                                                      for c in E.CAMPOS):
            continue
        n += 1
        if gid == "variar":
            return n
    return n



def secao_adotados(doc, adot, motor, p, der):
    doc.h(1, "3. Valores adotados e calculados pelo programa")
    doc.p("Valores que o usuário não digitou: saem das entradas por fórmula (mostrada ao lado) ou são premissas do "
          "programa. Confira cada um.")
    prog = motor.nome if motor else p.get("programa", "")
    outro = {"plaxis": "Slide", "slide": "PLAXIS"}.get(prog, "#")
    doc.tab(["Item", "Valor", "Unidade", "Como foi obtido"],
            [[E.so_programa(a["rot"], prog), br(a["valor"], 3), a["un"], E.so_programa(a["conta"], prog)]
             for a in adot if outro not in a["rot"]])
    doc.h(2, "Premissas do método manual (pré-dimensionamento)")
    doc.lista([
        f"Empuxos de Rankine com coesão: σ'a = Ka σ'v − 2 c' √Ka, no mínimo {br(p['sigma_a_min'], 2)} σ'v atrás da "
        "cortina, e σ'p = Kp σ'v + 2 c' √Kp, camada a camada; peso "
        "submerso abaixo do NA; sobrecarga q somada a σ'v atrás da cortina.",
        "Água: NA atrás na cota informada; no lado escavado rebaixado até o fundo (se estiver acima). A diferença de "
        "poropressão entre os dois lados entra como carga (sem fluxo).",
        f"Ficha pelo **método completo** da cortina em balanço (Bowles, 1997, cap. 13; USS, 1984; Padfield e Mair, "
        f"1984): a estaca gira em torno de um ponto O abaixo do fundo. Acima de O atuam o ativo atrás e o passivo na "
        f"frente; abaixo de O inverte (passivo atrás, ativo na frente: o contra-empuxo). O passivo é dividido por "
        f"FS_p = {br(p['FS_passivo'])} (entrada). Para cada ficha, z_O sai de ΣF = 0; a ficha mínima é a menor em que "
        "o momento em torno da ponta fica ≤ 0. Não se usa o acréscimo empírico de 20 % do método simplificado de "
        "Blum: o contra-empuxo já está no cálculo.",
        f"Ficha adotada = máx(D_min; ficha mínima {br(p['ficha_min'])} m) + folga da alternativa, arredondada para cima "
        f"a cada {br(p['passo_ficha'])} m.",
        "Momento e cortante pelo diagrama líquido de pressões do método completo, integrado do topo à ponta (por metro "
        "de cortina); por estaca = valor por metro × s.",
        "Deslocamento e momento também pelo método da viga sobre apoio elástico (molas elastoplásticas de Schmitt, 1995), situação final. O "
        "momento característico M_k da armadura é o maior entre o método completo, o método da viga sobre apoio elástico e (na correção) o programa.",
        f"Armadura longitudinal: flexão simples no ELU (NBR 6118), M_d = γf · M_k com γf = {br(p['gamma_f'])} "
        "(entrada; NBR 8681), seção circular com barras uniformemente distribuídas, diagrama parábola-retângulo, "
        "domínios 2, 3 e 4. Força normal desprezada (a favor da segurança na flexão com pouca compressão).",
    ])
    if motor:
        doc.h(2, f"Premissas do modelo no {motor.rotulo}")
        doc.tab(["Item", "Valor adotado", "Origem"], motor.premissas(p, der))


ROT_VARIAR = {"D": "Diâmetro da estaca D (m)", "s": "Espaçamento entre eixos s (m)", "folga_ficha": "Folga na ficha (m)",
              "viga_topo": "Viga de coroamento"}
VIGA_TXT = {0: "sem viga de coroamento", 1: "com viga de coroamento"}


def secao_triagem_passos(doc, p, par, programa):
    """Passo a passo da triagem: o que varia, quantas combinações, a conta de cada uma e por que foram descartadas."""
    from .alternativas import ESTATISTICA_TRIAGEM as st
    if not st:
        return
    doc.h(2, "5.1 O que a triagem varia")
    doc.p("Cada combinação das listas abaixo (seção 2." + str(secao_variar(p, programa)) + ") é uma alternativa. "
          "O número de combinações é o produto dos tamanhos das listas.")
    rows = []
    for k, vals in st["listas"].items():
        txt = ([VIGA_TXT.get(int(v), str(v)) for v in vals] if k == "viga_topo" else
               [(br(v, 2).rstrip("0").rstrip(",") if isinstance(v, float) else str(v)) for v in vals])
        rows.append([ROT_VARIAR.get(k, k), "; ".join(txt), len(vals)])
    doc.tab(["Parâmetro", "Valores estudados", "Quantidade"], rows)
    doc.p(f"Combinações: **{st['total']}**. Fecham no cálculo manual: **{st['fecham']}**.")
    doc.h(2, "5.2 Conta feita em cada combinação")
    doc.lista([
        "**1. Empuxos.** Tensões verticais efetivas e empuxos de Rankine dos dois lados, camada a camada, e a água (seção 4).",
        f"**2. Ficha.** Método completo (contra-empuxo abaixo do ponto de rotação O), passivo / FS_p = "
        f"{br(p['FS_passivo'])}. A ficha mínima só depende do solo, de H e da água: é a mesma em todas as combinações. "
        "Ficha adotada = máx(D_min; ficha mínima) + folga, arredondada.",
        "**3. Geometria.** s ≥ D (estacas não se sobrepõem) e vão livre s − D ≤ máximo (o solo entre estacas tem "
        "de se sustentar por arqueamento).",
        "**4. Esforços.** Momento máximo por metro pelo diagrama líquido; por estaca = M · s. Método da viga sobre "
        "apoio elástico com EI e k_h da alternativa (dependem de D e s).",
        f"**5. Armadura.** M_d = γf · máx(M manual; M pelo método da viga sobre apoio elástico); menor número de barras φ {br(par['phi_long'], 1)} mm "
        f"com M_Rd ≥ M_d, respeitando ρ_mín = {br(par['rho_min'], 2)} %, ρ_máx = {br(par['rho_max'], 1)} %, "
        f"n ≥ {par['n_barras_min']} e o espaçamento livre mínimo. Descarta se não couber.",
        "**6. Robustez.** Menor margem entre ficha (D/D_min), momento (M_Rd/M_d) e deslocamento (δ_máx/δ), mais um "
        "bônus de 0,1 por metro de folga na ficha.",
        "**7. Custo** por metro de cortina: concreto da estaca, aço longitudinal e viga de coroamento.",
        "**8. Seleção.** Fronteira de Pareto custo × robustez; os pontos dela vão para o programa (até o limite "
        f"da rodada 1, {p.get('pareto_max', 12)}), mais os extremos e a melhor de cada família (com e sem viga de coroamento; "
        "cada diâmetro)."])
    doc.p("Rodadas: na rodada 1 vai para o programa a seleção da triagem. Na rodada 2 cada reprovada volta corrigida "
          "conforme o motivo, com acréscimos calculados: FS → ficha × r, com r = FS_mín / FS; deslocamento → "
          "D × r^(1/4) (a rigidez cresce com D⁴), s / r e ficha × r, com r = δ / δ_máx; recalque → D × r^(1/4); "
          "momento → armadura refeita com o momento do programa. Ex.: FS = 1,30 e FS_mín = 1,50 dão r = 1,154; "
          "ficha de 3,0 m passa a 3,0 · 1,154 = 3,46 → 3,5 m. Geometria igual a uma já calculada é pulada.")
    if st["descartes"]:
        doc.h(2, "5.3 Combinações descartadas, por motivo")
        doc.tab(["Motivo", "Combinações"], [[m, n] for m, n in sorted(st["descartes"].items(), key=lambda x: -x[1])]
                + [["Total descartado", sum(st["descartes"].values())]])
    doc.h(2, "5.4 Fronteira de Pareto")


def secao_tensoes(doc, perfil, p, r0=None):
    doc.h(1, "4. Tensões e empuxos")
    zmax = p["H"] + (r0["D"] if r0 else p["ficha_max"])
    zs = sorted({0.0, p["H"]} | {c["z_base"] for c in perfil.camadas[:-1] if c["z_base"] < zmax}
                | ({p["zw"]} if p["zw"] < zmax else set()) | {round(zmax, 2)})
    linhas = []
    for z in zs:
        for zz in (z + 1e-6, z - 1e-6):
            if zz < 0 or zz > zmax:
                continue
            m = perfil.mat(zz)
            _, kp = perfil.K(m["phi"])
            ka = perfil.Ka_atras(m["phi"])
            sv = perfil.sv(z)
            sa = perfil.ativo(ka, sv, m["c"])
            sp = kp * sv + 2 * m["c"] * math.sqrt(kp)
            linhas.append([br(z), m["nome"], br(ka, 3), br(kp, 3), br(sv, 1), br(sa, 1), br(sp, 1),
                           br(perfil.u_atras(z), 1), br(perfil.u_frente(z), 1)])
    vistos, tab = set(), []
    for l in linhas:
        if tuple(l) not in vistos:
            vistos.add(tuple(l))
            tab.append(l)
    doc.tab(["z (m)", "camada", "Ka", "Kp", "σ'v atrás (kPa)", "σ'a atrás (kPa)", "σ'p atrás (kPa)", "u atrás (kPa)",
             "u frente (kPa)"], tab,
            "σ'v atrás inclui a sobrecarga q. Em cada interface aparecem os dois valores (camada de cima e de baixo). "
            "Na frente, σ'v começa em zero no fundo da escavação (z = H).")
    doc.p("Empuxos de Rankine em cada profundidade, com coesão:")
    doc.eq(r"\sigma'_a = K_a\,\sigma'_v - 2\,c'\sqrt{K_a} \geq 0, \qquad \sigma'_p = K_p\,\sigma'_v + 2\,c'\sqrt{K_p}, "
           r"\qquad K_a = \tan^2\!\left(45^\circ - \frac{\varphi'}{2}\right) = \frac{1}{K_p}")
    if perfil.k_min > 0:
        doc.p(f"Empuxo mínimo atrás da cortina: onde a coesão zera ou reduz muito o empuxo (perto do topo), σ'a ≥ σ'a,min = "
              f"{br(perfil.k_min, 2)} · (q + σ'v), como o Minimum dimensioning pressure do GEO5 (0,20 na configuração "
              "Brasil). A tabela, a ficha e os esforços já usam esse mínimo.")
    doc.p(f"Terreno atrás da cortina: {perfil.terreno_txt}.")
    if perfil.omega_eq > 0:
        doc.p(f"Com terreno inclinado atrás da cortina, o empuxo ativo usa Rankine com terreno inclinado e o "
              f"**ω equivalente**: a inclinação média do terreno entre o topo da cortina e a largura da cunha ativa "
              f"B = H · tan(45° − φ̄'/2) = {br(perfil.H, 2)} · tan(45° − {br(perfil.phi_med, 1)}°/2) = "
              f"{br(perfil.B_cunha, 2)} m (φ̄' = média ponderada até H). Nesse ponto o terreno está "
              f"{br(perfil.y_B, 2)} m acima do topo da cortina: ω = arctan({br(perfil.y_B, 2)} / {br(perfil.B_cunha, 2)}) "
              f"= **{br(perfil.omega_eq, 1)}°**. O empuxo é paralelo ao terreno; entra a componente horizontal "
              f"(a coluna Ka acima já é a horizontal; Kp na frente não muda):")
        doc.eq(r"K_a = \cos\omega\,\frac{\cos\omega - \sqrt{\cos^2\omega - \cos^2\varphi'}}"
               r"{\cos\omega + \sqrt{\cos^2\omega - \cos^2\varphi'}}\cdot\cos\omega")
        if any(perfil.omega_eq >= c["phi"] for c in perfil.camadas):
            doc.p("Em camada com φ' ≤ ω, o Rankine com terreno inclinado não tem solução; usa-se o limite ω = φ' "
                  "(talude no limite de estabilidade: confira a estabilidade do talude).")
    if perfil.cunha:
        cu = perfil.cunha
        doc.p(f"Conferência por cunhas de tentativa (Coulomb, sem atrito na parede, sem coesão e sem sobrecarga) com o "
              f"terreno real atrás da cortina, que cobre degraus, terreno que sobe e depois desce e talude mais "
              f"íngreme que φ': com φ̄' = {br(perfil.phi_med, 1)}° e γ̄ = {br(perfil.gamma_med, 1)} kN/m³ até H, a cunha "
              f"crítica (θ = {br(cu['theta'], 1)}° com a horizontal) dá P_a = máx W · tan(θ − φ̄') = "
              f"{br(cu['P_cunha'], 1)} kN/m, contra ½ K_a γ̄ H² = {br(cu['P_rankine'], 1)} kN/m do Rankine com o ω "
              f"equivalente (K_a = {br(cu['Ka_rankine'], 3)}).")
        if perfil.fator_cunha > 1.0:
            doc.p(f"A cunha dá mais: o K_a atrás da cortina foi multiplicado por {br(perfil.fator_cunha, 3)} em todas as "
                  f"camadas (a favor da segurança). A coluna Ka da tabela já inclui esse fator.")
        else:
            doc.p("O Rankine com ω equivalente dá empuxo igual ou maior: fica o Rankine.")
    if perfil.omega_eq <= 0 and perfil.tipo_terreno != "horizontal":
        doc.p("O terreno atrás da cortina desce ou fica abaixo do topo na largura da cunha ativa: o cálculo manual usa "
              "terreno horizontal (ω = 0), a favor da segurança. Os modelos usam a geometria real.")
    if r0:
        doc.p(f"Resultante do empuxo ativo efetivo mais a água líquida de 0 a H: P_a = ∫(σ'a + Δu) dz = "
              f"**{br(r0['Pa_H'], 1)} kN/m**.")


def tabela_analisadas(doc, analisadas, por_id, p, motor, num=6):
    doc.h(1, f"{num}. Alternativas calculadas no {motor.rotulo if motor else 'programa'}: fator de segurança e deslocamento")
    if not analisadas:
        doc.p("Nenhuma alternativa foi levada ao programa (só triagem). O deslocamento abaixo é a estimativa pelo método da viga sobre "
              f"apoio elástico; o fator de segurança global sai do {motor.rotulo if motor else 'programa'}.")
        return
    rec = (f"recalque ≤ {br(p['recalque_max_mm'], 0)} mm; " if p.get("recalque_max_mm") and motor and motor.nome == "plaxis"
           else "")
    doc.p(f"Critérios: FS ≥ {br(p['FS_min'])}; δ/H ≤ {br(p['delta_H_max_pct'])} %; {rec}M_d = γf · M ≤ M_Rd da armadura "
          f"da alternativa (γf = {br(p['gamma_f'])}).")
    rows = []
    for h in analisadas:
        v = h["v"]
        rows.append([h["id"], br(h["custo"], 0), br(v["FS"], 3), br(v["u_max_mm"], 1), br(v["delta_H_pct"], 3),
                     (motor.rotulo if motor else "programa") if v["delta_fonte"] == "programa" else "método da viga sobre apoio elástico",
                     br(v["M_max"], 0), br(v.get("M_d"), 0), br(v.get("M_Rd"), 0),
                     "aprovada" if v["aprovado"] else "reprovada: " + ", ".join(v["motivos"])])
    doc.tab(["Caso", "Custo (R$/m)", "FS", "δ máx (mm)", "δ/H (%)", "δ por", "M (kN·m/estaca)", "M_d (kN·m)",
             "M_Rd (kN·m)", "Situação"], rows)
    doc.h(2, "Descrição das alternativas")
    vistos = []
    for h in analisadas:
        if h["id_alt"] not in vistos:
            vistos.append(h["id_alt"])
    doc.lista([f"**{i}**: {(por_id.get(i) or {}).get('descricao', '')}"
               + (f" ({por_id[i]['alt']['origem']})" if por_id.get(i, {}).get("alt", {}).get("origem") else "") for i in vistos])


def figuras_caso(pasta, programa, h, p, log=print):
    """Prints e desenhos do programa para um caso calculado (pasta casos/<id>)."""
    from . import figuras_programa as FP
    if not pasta or not h.get("id"):
        return []
    d = Path(pasta) / "casos" / h["id"]
    if not d.exists():
        return []
    try:
        if programa == "slide":
            if p.get("slide_capturar_tela", "não") == "sim" and h.get("principal", True):
                capturar_telas_slide(d, p, log)
            return FP.slide(d)
        if programa == "plaxis":
            return FP.plaxis(d)
    except Exception as e:  # noqa: BLE001
        log(f"  figuras do caso {h['id']} falharam: {type(e).__name__}: {e}")
    return []


def capturar_telas_slide(d, p, log=print):
    """Abre cada .slim calculado no SlideInterpret e guarda o print em <caso>/figuras (só uma vez por caso)."""
    import json
    from . import figuras_programa as FP
    arq_res = d / "resultados.json"
    try:
        res = json.loads(arq_res.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    prints = res.get("prints") or []
    feitos = {x["arquivo"] for x in prints}
    slide_exe = Path(p.get("slide_exe") or FP.Path(p.get("slide_aslide", "")).parent / "Slide.exe")
    exe = FP.interpret_slide(slide_exe)
    telas = [(slide_exe, "nao_circular", "modelo", "Tela do Slide com o modelo (geometria, materiais, estaca e NA)")]
    for busca, rot in (("circular", "busca circular"), ("nao_circular", "busca não circular")):
        telas.append((exe, busca, f"resultado_{busca}", f"Tela do SlideInterpret com o resultado da {rot} "
                                                       "(método de Spencer: superfície crítica e mapa de FS)"))
    for exe_, busca, nome, leg in telas:
        slim = d / f"modelo_{busca}.slim"
        alvo = d / "figuras" / f"slide_tela_{nome}.png"
        if not slim.exists() or str(alvo) in feitos:
            continue
        log(f"  print do Slide: {d.name}, {nome.replace('_', ' ')}")
        if FP.capturar_slide(slim, alvo, exe_, log=log, metodo=None if nome == "modelo" else "Spencer"):
            prints.append({"arquivo": str(alvo), "legenda": leg})
    # tabelas do próprio Slide (Info Viewer): Material Properties e Support Properties
    legs = {"Material Properties": "Tabela de propriedades dos materiais do Slide (Material Properties, Info Viewer)",
            "Support Properties": "Tabela de propriedades dos suportes do Slide (Support Properties, Info Viewer): estaca"}
    slim = d / "modelo_circular.slim"
    alvos = {k: d / "figuras" / f"{v}.png" for k, v in FP.SECOES_INFO.items()}
    if slim.exists() and any(str(a) not in feitos for a in alvos.values()):
        log(f"  tabelas do Slide: {d.name}")
        for nome, png in FP.tabelas_slide(slim, d / "figuras", exe, log=log).items():
            if str(png) not in feitos:
                prints.append({"arquivo": str(png), "legenda": legs[nome]})
    res["prints"] = prints
    arq_res.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def _pressoes_tab(r, H):
    """Linhas da tabela de pressões do método completo (pontos notáveis)."""
    g = r["diag"]
    z = g["z"]
    alvo = sorted({0.0, H, r["z_O"], r["z_M_max"], z[-1]} | {round(H + k * (z[-1] - H) / 4, 2) for k in (1, 2, 3)}
                  | {round(k * H / 4, 2) for k in (1, 2, 3)})
    rows, usados = [], set()
    for zz in alvo:
        i = min(range(len(z)), key=lambda k: abs(z[k] - zz))
        if i in usados:
            continue
        usados.add(i)
        rows.append([br(z[i], 2), br(g["sa_b"][i], 1), br(g["sp_f"][i], 1), br(g["sp_b"][i], 1), br(g["sa_f"][i], 1),
                     br(g["uw"][i], 1), br(g["p"][i], 1), br(g["V"][i], 1), br(g["M"][i], 1)])
    return rows


def passo_a_passo(doc, num, titulo, item, p, par, perfil, res_prog, figs, pasta=None, programa="", log=print):
    alt, r = item["alt"], item["manual"]
    w = item.get("viga") or r.get("viga") or {}
    est, arm = r["estaca"], r["armadura"]
    doc.h(1, f"{num}. {titulo}: {alt['id']}")
    doc.p(item["descricao"])
    H, D, De, s = r["H"], r["D"], alt["D"], alt["s"]
    figs = list(figs or [])

    def fig(chave):
        for a, leg in figs:
            if chave in Path(a).name:
                doc.img(a, leg, "elaborada pelo programa (croqui em escala)")
                return
    doc.h(2, f"{num}.1 Geometria")
    doc.tab(["Item", "Valor"], [
        ["Diâmetro da estaca D", f"{br(De, 2)} m"], ["Espaçamento entre eixos s", f"{br(s, 2)} m"],
        ["Vão livre entre estacas s − D", f"{br(s - De, 2)} m (máximo {br(p['vao_livre_max'], 2)} m)"],
        ["Altura escavada H", f"{br(H)} m"], ["Ficha adotada", f"{br(D)} m"],
        ["Comprimento da estaca H + ficha", f"{br(H + D)} m"],
        ["Viga de coroamento", f"{br(p['b_viga'])} × {br(p['h_viga'])} m" if alt.get("viga_topo") else "sem viga"]])
    fig("vista_frontal")
    fig("_corte")
    if alt.get("viga_topo"):
        if par.get("viga_apoio") == "mola" and (par.get("k_viga") or 0) > 0:
            doc.p(f"Viga de coroamento como **mola horizontal no topo**, k = {br(par['k_viga'], 0)} kN/m por metro de cortina (conta na "
                  "seção 3). Entra no método da viga sobre apoio elástico" + (" e no PLAXIS" if programa == "plaxis" else "")
                  + "; o método completo ignora a mola (a favor da segurança).")
        else:
            doc.p("A viga de coroamento **não** foi considerada como apoio no topo (opção do usuário): solidariza as estacas e entra "
                  "no custo, mas a cortina trabalha em balanço livre.")
    doc.h(2, f"{num}.2 Ficha pelo método completo")
    doc.p("Pressão líquida que empurra a estaca para a escavação (positiva), por metro de cortina, com o passivo "
          f"dividido por FS_p = {br(r['FS_p'])}:")
    doc.eq(r"p_1(z) = \sigma'_{a,tr\acute{a}s} + \Delta u - \frac{\sigma'_{p,frente}}{FS_p} \quad (z \leq z_O), "
           r"\qquad p_2(z) = \frac{\sigma'_{p,tr\acute{a}s}}{FS_p} - \sigma'_{a,frente} + \Delta u \quad (z > z_O)")
    doc.p("Para uma ficha d, o ponto de rotação z_O sai do equilíbrio de forças, e a ficha mínima é a menor d em que o "
          "momento em torno da ponta (z_t = H + d) deixa de tombar a estaca:")
    doc.eq(r"\int_0^{z_O} p_1\,dz + \int_{z_O}^{z_t} p_2\,dz = 0, \qquad "
           r"M_t = \int_0^{z_O} p_1\,(z_t - z)\,dz + \int_{z_O}^{z_t} p_2\,(z_t - z)\,dz \leq 0")
    doc.p(f"O programa testa fichas de 0,01 em 0,01 m (integração pelos trapézios a cada 0,01 m). Resultado: "
          f"**D_min = {br(r['Dmin'], 2)} m**, ponto de rotação O a **z_O = {br(r['z_O'], 2)} m** "
          f"({br(r['zO_H'], 2)} m abaixo do fundo), contra-empuxo abaixo de O R = {br(r['R_contra'], 1)} kN/m.")
    if alt.get("ficha_fixa"):
        doc.p(f"Ficha **informada pelo usuário: {br(D)} m** (solução única). Margem da ficha D / D_min = "
              f"{br(r['margens']['ficha'], 2)}" + (" — **menor que a mínima do método completo**." if D < r["Dmin"] else "."))
    else:
        doc.eq(f"D = \\max(D_{{min}};\\ D_{{min,proj}}) + \\text{{folga}} = \\max({L(r['Dmin'])};\\ {L(p['ficha_min'])}) + "
               f"{L(alt['folga_ficha'], 1)} \\rightarrow {L(D)}\\ \\text{{m}}")
        doc.p(f"Ficha adotada = **{br(D)} m** (arredondada para cima a cada {br(p['passo_ficha'])} m). Margem da ficha "
              f"D / D_min = {br(r['margens']['ficha'], 2)}.")
    doc.tab(["z (m)", "σ'a atrás", "σ'p frente", "σ'p atrás", "σ'a frente", "Δu", "p líquida", "V (kN/m)", "M (kN·m/m)"],
            _pressoes_tab(r, H), "Pressões em kPa, na ficha mínima. Pontos notáveis do diagrama (cálculo a cada 0,01 m).")
    fig("diagramas")
    fig("empuxos")
    doc.h(2, f"{num}.3 Esforços na estaca")
    doc.p(f"Momento máximo pelo método completo: **{br(r['M_max_m'], 1)} kN·m/m** a z = {br(r['z_M_max'], 2)} m (onde o "
          f"cortante é nulo); cortante máximo {br(r['V_max_m'], 1)} kN/m. Por estaca: M = {br(r['M_max_m'], 1)} · "
          f"{br(s, 2)} = **{br(r['M_manual'], 1)} kN·m**.")
    if w:
        cams = (par.get("derivados") or {}).get("camadas") or []
        doc.p("**Método da viga sobre apoio elástico (molas elastoplásticas, método do coeficiente de reação), passo a passo:**")
        doc.lista([
            f"Estaca modelada como barra de Euler-Bernoulli do topo até a ponta ({br(H + D, 2)} m), EI = Ecs · I / s = "
            f"{br(est['EI'], 0)} kN·m²/m (por metro de cortina), elementos de 0,10 m.",
            "Solo = molas horizontais por camada, k_h = 2,1 · Eoed^(4/3) / EI^(1/3) (Schmitt, 1995); atrás em toda a "
            "altura, na frente só abaixo do fundo.",
            "Pressão inicial = repouso, σ_h0 = K0 · σ'v, K0 = 1 − sen φ' (Jáky, 1944); atrás p = σ_h0 − k_h·u, na "
            "frente p = σ_h0 + k_h·u, limitada ao ativo e ao passivo de Rankine. O nó que passa do limite perde a mola "
            f"e fica com a pressão limite; refeito até nenhum nó mudar de estado ({w.get('iteracoes')} iteração(ões)).",
            "Água: a diferença entre a poropressão atrás e a da frente entra como carga.",
            ("Viga de coroamento: mola no topo k = " + br(w.get("k_viga") or 0, 0) + " kN/m/m."
             if w.get("k_viga") else "Topo livre (sem mola da viga de coroamento)."),
            "Situação final, em uma etapa: não reproduz a sequência de escavação."])
        if cams:
            doc.tab(["Camada", "E (MPa)", "Eoed (MPa)", "K0", "k_h (kN/m³)"],
                    [[c["nome"], br(c["E"] / 1000, 1), br(c["Eoed"] / 1000, 1), br(c["K0"], 3), br(k, 0)]
                     for c, k in zip(cams, est["kh"])], "Molas do solo (Schmitt, 1995) para esta estaca.")
        doc.p(f"Resultado: deslocamento máximo **{br(w['u_max_mm'], 1)} mm** a {br(w['z_u_max'])} m (δ/H = "
              f"{br(w['delta_H_pct'], 3)} %), no topo {br(w['u_topo_mm'], 1)} mm, na ponta {br(w['u_ponta_mm'], 1)} mm; "
              f"momento máximo {br(w['M_max_m'], 1)} kN·m/m = **{br(w['M_max_estaca'], 1)} kN·m por estaca**. "
              + ("Convergiu." if w["convergiu"] else "NÃO convergiu.")
              + (" Atenção: o passivo da frente esgotou em toda a ficha." if w.get("passivo_todo_esgotado") else ""))
    doc.p(f"Momento característico adotado: M_k = **{br(r['M_k'], 1)} kN·m por estaca** ({r['M_k_origem']}).")
    doc.h(2, f"{num}.4 Armadura longitudinal (NBR 6118)")
    doc.eq(f"M_d = \\gamma_f \\cdot M_k = {L(p['gamma_f'])} \\cdot {L(r['M_k'], 1)} = {L(arm['M_d'], 1)}\\ \\text{{kN·m}}")
    doc.p(f"Seção circular D = {br(De * 100, 0)} cm, n barras φ {br(arm['phi'], 1)} mm uniformemente distribuídas no "
          f"raio r_s = D/2 − cobrimento − φ_t − φ_l/2 = {br(arm['r_s'] * 100, 1)} cm. Concreto fcd = {br(par['fcd'], 2)} "
          f"MPa (parábola-retângulo, 0,85 fcd), aço fyd = {br(par['fyd'], 1)} MPa, Es = {br(par['Es'] / 1000, 0)} GPa. "
          "Para cada n, a linha neutra x é achada por bisseção com ΣN = 0 (flexão simples) e M_Rd é o momento das "
          "tensões em torno do centro.")
    doc.tab(["Critério", "Barras", "Conta"], [
        ["Flexão: menor n com M_Rd ≥ M_d", arm["n_flexao"],
         "; ".join(f"n = {n}: M_Rd = {br(m, 1)} kN·m" for n, m in arm["tabela_n"])],
        ["Taxa mínima", arm["n_rho_min"], f"ρ_mín = {br(par['rho_min'], 2)} % de A_c = {br(arm['Ac_cm2'], 0)} cm²"],
        ["Número mínimo", arm["n_min"], "entrada"],
        ["Cabem na seção (espaçamento livre)", arm["n_cabe"], f"livre ≥ {br(arm['s_livre_min_mm'], 1)} mm"],
        ["Taxa máxima", arm["n_rho_max"], f"ρ_máx = {br(par['rho_max'], 1)} %"]])
    doc.p(f"Adotado: **{arm['n']} φ {br(arm['phi'], 1)} mm**, A_s = {br(arm['As_cm2'], 2)} cm², ρ = "
          f"{br(arm['rho_pct'], 2)} %, espaçamento livre {br(arm['s_livre_mm'], 0)} mm. **M_Rd = {br(arm['M_Rd'], 1)} "
          f"kN·m ≥ M_d = {br(arm['M_d'], 1)} kN·m** (M_Rd / M_d = "
          f"{br(arm['M_Rd'] / arm['M_d'], 2) if arm['M_d'] else '—'}); linha neutra x = {br(arm['x'] * 100, 1)} cm "
          f"(x/D = {br(arm['x_D'], 2)}), domínio {arm['dominio']}, ε_s = {br(arm['eps_s'], 2)} ‰, "
          f"ε_c = {br(arm['eps_c'], 2)} ‰.")
    fig("secao")
    fig("forcas_estaca")
    doc.p("Força normal: sem tirantes nem carga vertical aplicada, a estaca só recebe o peso próprio (e o da viga de "
          "coroamento), em compressão; não há tração. A flexão foi dimensionada sem a compressão, a favor da segurança. "
          "Força horizontal na estaca = cortante por metro × s.")
    doc.h(2, f"{num}.5 Resultado do programa e verificações")
    if not res_prog:
        doc.p("Esta alternativa não foi calculada no programa (só triagem).")
    for h in res_prog:
        _verificacoes(doc, h, p)
        fp = figuras_caso(pasta, programa, h, p, log)
        if fp:
            doc.p(f"Modelo, fases e resultados do caso {h['id']} no {({'plaxis': 'PLAXIS 2D', 'slide': 'Slide', 'geo5': 'GEO5 2024'}).get(programa, programa)}:")
            for arq, leg, fonte in fp:
                doc.img(arq, leg, fonte)
    fig("deslocamento_momento")
    doc.h(2, f"{num}.6 Custo por metro de cortina")
    _custo(doc, r, alt, par)


def _custo(doc, r, alt, par):
    comp = MAN.composicao(r, alt, par)
    doc.tab(["Item", "Quantidade", "Unidade", "Preço (R$)", "Subtotal (R$/m)"],
            [[c[0], br(c[1], 3), c[2], br(c[3], 2), br(c[4], 2)] for c in comp] +
            [["**Total**", "", "", "", f"**{br(sum(c[4] for c in comp), 2)}**"]])


def _verificacoes(doc, h, p):
        v, res = h["v"], h["res"]
        doc.p(f"**{h['id']}**:")
        linhas = [["Fator de segurança global", br(v["FS"], 3), f"≥ {br(p['FS_min'])}",
                   "ok" if v["FS"] and v["FS"] >= p["FS_min"] else "NÃO"],
                  ["Deslocamento horizontal máximo",
                   f"{br(v['u_max_mm'], 1)} mm ({br(v['delta_H_pct'], 3)} % de H; {v['delta_fonte']})",
                   f"≤ {br(p['delta_H_max_pct'])} %", "ok" if "deslocamento" not in v["motivos"] else "NÃO"],
                  ["Momento na estaca (M_d = γf · M)",
                   f"M = {br(v['M_max'], 0)} kN·m ({v['M_fonte']}); M_d = {br(v.get('M_d'), 0)} kN·m",
                   f"≤ M_Rd = {br(v.get('M_Rd'), 0)} kN·m", "ok" if "momento" not in v["motivos"] else "NÃO"]]
        if v.get("recalque_mm") is not None:
            linhas.append(["Recalque atrás da cortina (u_y para baixo no PLAXIS)", f"{br(v['recalque_mm'], 1)} mm",
                           f"≤ {br(p['recalque_max_mm'], 0)} mm", "ok" if "recalque" not in v["motivos"] else "NÃO"])
        for extra in res.get("linhas_memoria") or []:
            linhas.append(extra)
        doc.tab(["Verificação", "Valor", "Limite", "Situação"], linhas)
        for a in v.get("avisos") or []:
            doc.p("Aviso: " + a)


def quadro_decisao(doc, num, esc, extras, familias, linhas_rank, por_id, analisadas, rot):
    """Quadro para decidir: as três escolhas, mais 3 de cada tipo e a melhor de cada família comparada."""
    lin = {l["id_alt"]: l for l in linhas_rank or []}

    def fs(i):
        v = [h["v"]["FS"] for h in analisadas if h["id_alt"] == i and h["v"].get("FS")]
        return br(min(v), 3) if v else "—"

    def delta(i):
        v = [h["v"]["delta_H_pct"] for h in analisadas if h["id_alt"] == i and h["v"].get("delta_H_pct") is not None]
        if v:
            return br(max(v), 3)
        return br(((por_id.get(i) or {}).get("viga") or {}).get("delta_H_pct"), 3)

    def linha(papel, i, sec=""):
        x, l = por_id.get(i) or {}, lin.get(i) or {}
        return [papel, i, br(l.get("custo") or (x.get("manual") or {}).get("custo", {}).get("total"), 0),
                br(l.get("margem_min"), 2), fs(i), delta(i), sec, x.get("descricao", "")]
    cab = ["Papel", "Alternativa", "Custo (R$/m)", "Margem mínima", f"FS ({rot})", "δ/H (%)", "Seção", "Descrição"]
    doc.h(1, f"{num}. Quadro de decisão")
    doc.p("Margem mínima = menor folga entre os critérios (FS, deslocamento, recalque e momento × M_Rd): 1,00 é "
          "o limite; 1,20 = 20 % de folga no critério mais apertado. As três escolhas são sempre alternativas "
          "diferentes. Duas alternativas com a mesma geometria contam uma vez só.")
    rows = []
    for k in ("mais_economica", "equilibrada", "mais_conservadora"):
        if k in esc:
            rows.append(linha(f"**{NOMES_ESC[k]}**", esc[k], "passo a passo"))
    faltam = [NOMES_ESC[k].lower() for k in ("mais_economica", "equilibrada", "mais_conservadora") if k not in esc]
    if rows:
        doc.tab(cab, rows, "As três escolhas (passo a passo completo nas seções seguintes).")
    if faltam and rows:
        doc.p("Não há alternativas aprovadas distintas suficientes para: " + ", ".join(faltam) + ".")
    for k in ("mais_economica", "equilibrada", "mais_conservadora"):
        ids = (extras or {}).get(k) or []
        if ids:
            doc.tab(cab, [linha(f"{NOMES_ESC[k]}: {j}.ª seguinte", i) for j, i in enumerate(ids, 2)],
                    f"Mais {len(ids)} opção(ões) do tipo '{NOMES_ESC[k].lower()}', sem repetir as já listadas.")
    if familias:
        doc.p("Melhor solução de cada caso comparado (com e sem viga de coroamento, e cada diâmetro). Quando a família não tem "
              "aprovada, aparece a reprovada de maior margem.")
        doc.tab(cab, [linha(f[:1].upper() + f[1:]
                            + ("" if v["aprovada"] else " (NÃO aprovada)"), v["id"]) for f, v in familias.items()])


def gerar(p, adot, der, par, perfil, itens, total, analisadas, esc, por_id, figs, motor, pasta, so_triagem, log=print,
          extras=None, linhas_rank=None, familias=None, nome_memoria="memoria", simplificada=False):
    programa = motor.nome if motor else p.get("programa", "")
    rot = motor.rotulo if motor else "programa"
    unica = p.get("modo") == E.MODO_UNICA
    meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
             "novembro", "dezembro"]
    t = time.localtime()
    doc = DOC.Documento(f"Memória de cálculo{' simplificada' if simplificada else ''}: {p['nome']}",
                        f"Cortina em balanço, {rot}",
                        meta={"empresa": p.get("empresa") or "", "autor": p.get("responsavel") or "",
                              "obra": p.get("obra") or "", "local": p.get("cidade") or "",
                              "data": f"{meses[t.tm_mon - 1]} de {t.tm_year}",
                              "natureza": f"Memória de cálculo{' simplificada' if simplificada else ''} de cortina de estacas em "
                                          f"balanço (sem tirantes): dimensionamento, verificação no {rot}"
                                          + (" da solução informada pelo usuário" if unica else " e escolha da alternativa")
                                          + ". Gerada em "
                                          f"{time.strftime('%d/%m/%Y %H:%M')}."})
    if simplificada:
        _simplificada(doc, p, par, itens, analisadas, esc, por_id, figs, motor, pasta, programa, rot, unica, log)
        return _salvar(doc, p, pasta, nome_memoria, programa, motor, log)
    if unica:
        _completa_unica(doc, p, adot, der, par, perfil, itens, analisadas, esc, por_id, figs, motor, pasta, programa,
                        rot, log)
        return _salvar(doc, p, pasta, nome_memoria, programa, motor, log)
    doc.h(1, "1. Objetivo e método")
    doc.p(f"Estudar alternativas de cortina de estacas em balanço (sem tirantes) para escavação de H = {br(p['H'])} m e escolher a mais "
          f"econômica, a equilibrada e a mais conservadora entre as aprovadas. Combinações estudadas: **{total}**; "
          f"fecham no cálculo manual: **{len(itens)}**; calculadas no {rot}: **{len({h['id_alt'] for h in analisadas})}**.")
    doc.lista([f"Triagem: cada combinação das listas de 'Alternativas a estudar' (seção 2.{secao_variar(p, programa)}) é dimensionada à mão (seção 3).",
               "Deslocamento e momento estimados em toda alternativa pelo método da viga sobre apoio elástico.",
               "Seleção: fronteira de Pareto custo × robustez; as escolhidas vão para o programa.",
               f"{rot}: " + (motor.descricao_metodo if motor else "não usado nesta rodada (só triagem)."),
               "As reprovadas voltam corrigidas na rodada seguinte (ficha, diâmetro, espaçamento ou armadura).",
               "Ranking entre as aprovadas: mais econômica (menor custo), mais conservadora (maior margem sobre os "
               "critérios) e equilibrada (mais perto do ponto ideal custo × margem)."])
    if p.get("obs"):
        doc.p("Observações do usuário: " + p["obs"])
    secao_entradas(doc, p, programa)
    secao_adotados(doc, adot, motor, p, der)
    r0 = next((x["manual"] for x in itens if x.get("manual")), None)
    secao_tensoes(doc, perfil, p, r0)
    doc.h(1, "5. Triagem")
    from .alternativas import pareto
    secao_triagem_passos(doc, p, par, programa)
    front = pareto([x for x in itens if x["manual"]["ok"]])
    doc.p(f"{len(itens)} alternativas fecham. Fronteira de Pareto custo × robustez com {len(front)} alternativas "
          "(robustez = menor margem entre ficha, momento e deslocamento, mais um bônus pela folga na ficha):")
    doc.tab(["Alternativa", "Custo (R$/m)", "Robustez", "δ pelo método da viga sobre apoio elástico (mm)", "δ/H (%)", "Descrição"],
            [[x["alt"]["id"], br(x["manual"]["custo"]["total"], 0), br(x["manual"]["robustez"], 2),
              br((x.get("viga") or {}).get("u_max_mm"), 1), br((x.get("viga") or {}).get("delta_H_pct"), 3),
              x["descricao"]] for x in front[:25]])
    if len({x["alt"]["viga_topo"] for x in itens}) > 1 or len({x["alt"]["D"] for x in itens}) > 1:
        doc.h(2, "Menor custo por diâmetro e viga de coroamento")
        rows = []
        for vg in sorted({x["alt"]["viga_topo"] for x in itens}):
            for De in sorted({x["alt"]["D"] for x in itens}):
                xs = [x for x in itens if x["alt"]["viga_topo"] == vg and x["alt"]["D"] == De]
                if xs:
                    b = min(xs, key=lambda x: x["manual"]["custo"]["total"])
                    rows.append([VIGA_TXT[vg], br(De, 2), len(xs), br(b["manual"]["custo"]["total"], 0),
                                 br(b["alt"]["s"], 2), br((b.get("viga") or {}).get("u_max_mm"), 1), b["alt"]["id"]])
        doc.tab(["Topo", "D (m)", "Alternativas", "Menor custo (R$/m)", "s (m)", "δ pelo método da viga sobre apoio elástico (mm)", "Mais barata"], rows)
    try:
        from . import graficos as GR
        gs = GR.sensibilidade_triagem(itens, pasta / "figuras")
    except Exception as e:  # noqa: BLE001
        log(f"  gráficos da triagem falharam: {type(e).__name__}: {e}")
        gs = []
    if gs:
        doc.h(2, "Gráficos da triagem: resultados × parâmetro variado")
        doc.p("Cada ponto é uma alternativa que fecha no cálculo manual. O FS global não aparece aqui porque sai do "
              "programa de cálculo (seção 6).")
        for arq, leg in gs:
            doc.img(arq, leg, "elaborada pelo programa (cálculo manual e método da viga sobre apoio elástico)")
    tabela_analisadas(doc, analisadas, por_id, p, motor)
    try:
        from . import graficos as GR
        gp = GR.sensibilidade_programa(analisadas, por_id, p, pasta / "figuras" / "programa_criterios_x_parametro.png", rot)
    except Exception as e:  # noqa: BLE001
        log(f"  gráfico FS × parâmetro falhou: {type(e).__name__}: {e}")
        gp = None
    if gp:
        doc.img(gp, f"FS, deslocamento e M_d/M_Rd das alternativas calculadas no {rot} em função do diâmetro, do "
                    "espaçamento e da ficha.", f"elaborada pelo programa com os resultados do {rot}")
    num = 7
    principais = {k: v for k, v in esc.items() if not k.startswith("familia:")}
    if principais and "melhor_reprovada" not in principais:
        quadro_decisao(doc, num, principais, extras, familias, linhas_rank, por_id, analisadas, rot)
        num += 1
    if not principais or "melhor_reprovada" in principais:
        doc.h(1, f"{num}. Nenhuma alternativa aprovada")
        doc.p("Nenhuma alternativa passou em todos os critérios. Veja os motivos na seção 6 e amplie as listas "
              "(diâmetros maiores, espaçamento menor, ficha maior) ou revise os critérios."
              + (" A seção seguinte mostra, para referência, o passo a passo da reprovada com maior margem."
                 if esc else ""))
        num += 1
    mostradas = {}
    ordem = ["mais_economica", "equilibrada", "mais_conservadora", "melhor_reprovada"] + \
        [k for k in esc if k.startswith("familia:")]
    pedidas = [k for k in esc if k.startswith("escolhida:")]
    if pedidas:      # memória de alternativas escolhidas pelo usuário: só o passo a passo delas
        ordem = pedidas
        doc.p("Esta memória traz o passo a passo das alternativas pedidas pelo usuário: "
              + ", ".join(esc[k] for k in pedidas) + ". Os resultados do programa são os já calculados antes (as que ainda não tinham sido calculadas rodaram agora).")
        for k in pedidas:
            papel = [NOMES_ESC[c] for c in ("mais_economica", "equilibrada", "mais_conservadora") if esc.get(c) == esc[k]]
            NOMES_ESC[k] = "Alternativa pedida" + (f" ({papel[0].lower()})" if papel else "")
    for chave in ordem:
        if chave not in esc or esc[chave] not in por_id:
            continue
        if chave.startswith("familia:"):
            f = chave[8:]
            NOMES_ESC[chave] = ("Melhor solução " + f
                                + ("" if (familias or {}).get(f, {}).get("aprovada", True) else " (NÃO aprovada)"))
        if esc[chave] in mostradas:
            if chave.startswith("familia:"):
                doc.p(f"{NOMES_ESC[chave]}: é a alternativa {esc[chave]} da seção {mostradas[esc[chave]]}.")
                continue
            doc.h(1, f"{num}. {NOMES_ESC[chave]}: {esc[chave]}")
            doc.p(f"É a mesma alternativa da seção {mostradas[esc[chave]]} ({esc[chave]}); o passo a passo está lá.")
            num += 1
            continue
        mostradas[esc[chave]] = num
        item = por_id[esc[chave]]
        res_prog = [h for h in analisadas if h["id_alt"] == esc[chave]]
        passo_a_passo(doc, num, NOMES_ESC[chave], item, p, par, perfil, res_prog, figs.get(chave), pasta, programa, log)
        num += 1
    _limitacoes(doc, num, programa, motor)
    return _salvar(doc, p, pasta, nome_memoria, programa, motor, log)


def _limitacoes(doc, num, programa, motor):
    doc.h(1, f"{num}. Limitações")
    doc.lista(["Os parâmetros do solo e os preços são do usuário; a memória mostra de onde saiu cada número adotado.",
               "O método da viga sobre apoio elástico analisa só a situação final; serve para comparar alternativas e para dar a "
               "ordem de grandeza do deslocamento" + (" (o Slide não calcula deslocamento)." if programa == "slide" else "."),
               "O cálculo manual supõe camadas e NA horizontais e terreno horizontal dos dois lados; a cortina é "
               "tratada por metro (o solo entre estacas se sustenta por arqueamento, limitado pelo vão livre máximo).",
               "Não foram verificados o cisalhamento da estaca (estribos), a força normal e a fissuração (ELS); a "
               "armadura é a longitudinal de flexão no ELU.",
               "Os valores de ρ_mín e γc da estaca escavada são entradas: confira-os na NBR 6122 (estacas moldadas in "
               "loco) para o tipo de estaca usado."]
              + (["Itens do PLAXIS marcados [não testado] no código registram em modelo_info.json a grafia da API "
                  "usada: confira o modelo salvo (.p2dx) na primeira rodada."] if programa == "plaxis" else [])
              + (motor.limitacoes if motor else []))


def _salvar(doc, p, pasta, nome_memoria, programa, motor, log):
    doc.referencias(sorted(REFERENCIAS + REF_PROGRAMA.get(programa, []), key=lambda r: re.sub(r"\d+", lambda m: m.group(0).zfill(6), r.replace("*", ""))))
    pm = pasta / nome_memoria
    pm.mkdir(parents=True, exist_ok=True)
    html = DOC.para_html(doc, pm / "memoria_de_calculo.html")
    arqs = {"html": html, "triagem": pasta / "triagem.csv"}
    try:
        tex = DOC.para_latex(doc, pm / "tex", "memoria_de_calculo")
        pdf, _ = DOC.para_pdf(tex, html, log)
        if pdf:
            destino = pm / "memoria_de_calculo.pdf"
            Path(pdf).replace(destino)
            arqs["pdf"] = destino
    except Exception as e:  # noqa: BLE001
        log(f"  PDF falhou: {e}")
    try:
        dx = DOC.para_docx(doc, pm / "memoria_de_calculo.docx", log)
        if dx:
            arqs["docx"] = dx
    except Exception as e:  # noqa: BLE001
        log(f"  Word falhou: {e}")
    return arqs


def _criterios_txt(p, motor):
    rec = (f"recalque ≤ {br(p['recalque_max_mm'], 0)} mm; " if p.get("recalque_max_mm") and motor and motor.nome == "plaxis"
           else "")
    return (f"Critérios: FS ≥ {br(p['FS_min'])}; δ/H ≤ {br(p['delta_H_max_pct'])} %; {rec}M_d = γf · M ≤ M_Rd da "
            f"armadura (γf = {br(p['gamma_f'])}).")


def _graficos_parametro(doc, itens, analisadas, por_id, p, pasta, rot, log):
    from . import graficos as GR
    try:
        gs = GR.sensibilidade_triagem(itens, pasta / "figuras")
    except Exception as e:  # noqa: BLE001
        log(f"  gráficos da triagem falharam: {type(e).__name__}: {e}")
        gs = []
    try:
        gp = GR.sensibilidade_programa(analisadas, por_id, p, pasta / "figuras" / "programa_criterios_x_parametro.png", rot)
    except Exception as e:  # noqa: BLE001
        log(f"  gráfico FS × parâmetro falhou: {type(e).__name__}: {e}")
        gp = None
    for arq, leg in gs:
        doc.img(arq, leg, "elaborada pelo programa (cálculo manual e método da viga sobre apoio elástico)")
    if gp:
        doc.img(gp, f"FS, deslocamento e M_d/M_Rd das alternativas calculadas no {rot} em função do diâmetro, do "
                    "espaçamento e da ficha.", f"elaborada pelo programa com os resultados do {rot}")


def _ordem_escolhas(esc):
    base = ["solucao_unica", "solucao_unica_2", "mais_economica", "equilibrada", "mais_conservadora", "melhor_reprovada"]
    ks = [k for k in base if k in esc] + [k for k in esc if k.startswith("escolhida:")]
    vistos, out = set(), []
    for k in ks:
        if esc[k] not in vistos:
            vistos.add(esc[k])
            out.append(k)
    return out


def _principal(analisadas, i):
    hs = [h for h in analisadas if h["id_alt"] == i]
    return next((h for h in hs if h.get("principal", True)), hs[0] if hs else None), hs


def _calculos_principais(doc, item, p, par):
    alt, r = item["alt"], item["manual"]
    w = item.get("viga") or r.get("viga") or {}
    arm = r["armadura"]
    s = alt["s"]
    linhas = [
        ["Ficha mínima pelo método completo D_min", f"{br(r['Dmin'], 2)} m",
         f"ΣF = 0 e momento em torno da ponta ≤ 0, passivo / FS_p = {br(r['FS_p'])}"],
        ["Ficha adotada D", f"{br(r['D'], 2)} m",
         "informada pelo usuário" if alt.get("ficha_fixa") else
         f"máx(D_min; {br(p['ficha_min'])}) + folga {br(alt['folga_ficha'], 1)}, arredondada a {br(p['passo_ficha'])} m"],
        ["Comprimento da estaca H + D", f"{br(r['H'] + r['D'], 2)} m", ""],
        ["Ponto de rotação z_O", f"{br(r['z_O'], 2)} m", f"{br(r['zO_H'], 2)} m abaixo do fundo"],
        ["Empuxo ativo + água até o fundo P_a(H)", f"{br(r['Pa_H'], 1)} kN/m", "∫(σ'a + Δu) dz de 0 a H"],
        ["Momento máximo (método completo)", f"{br(r['M_max_m'], 1)} kN·m/m", f"a z = {br(r['z_M_max'], 2)} m (V = 0)"],
        ["Cortante máximo (método completo)", f"{br(r['V_max_m'], 1)} kN/m", ""],
        ["Momento por estaca (método completo)", f"{br(r['M_manual'], 1)} kN·m", f"{br(r['M_max_m'], 1)} · s = {br(s, 2)} m"]]
    if w:
        linhas += [["Deslocamento máximo (método da viga sobre apoio elástico)", f"{br(w['u_max_mm'], 1)} mm",
                    f"δ/H = {br(w['delta_H_pct'], 3)} %"],
                   ["Momento por estaca (método da viga sobre apoio elástico)", f"{br(w['M_max_estaca'], 1)} kN·m",
                    "molas de Schmitt (1995), K0 de Jáky (1944)"]]
    linhas += [
        ["Momento característico M_k", f"{br(r['M_k'], 1)} kN·m", r["M_k_origem"]],
        ["Momento de cálculo M_d", f"{br(arm['M_d'], 1)} kN·m", f"γf · M_k = {br(p['gamma_f'])} · {br(r['M_k'], 1)}"],
        ["Armadura longitudinal", f"{arm['n']} φ {br(arm['phi'], 1)} mm",
         f"A_s = {br(arm['As_cm2'], 2)} cm², ρ = {br(arm['rho_pct'], 2)} % (NBR 6118)"],
        ["Momento resistente M_Rd", f"{br(arm['M_Rd'], 1)} kN·m",
         f"M_d / M_Rd = {br(arm['M_d'] / arm['M_Rd'], 2) if arm['M_Rd'] else '—'}"],
        ["Custo por metro de cortina", f"R$ {br(r['custo']['total'], 0)}/m", "preços da aba Otimizador"]]
    doc.tab(["Grandeza", "Valor", "Conta ou origem"], linhas)
    for m in r.get("motivos") or []:
        doc.p("Alerta do cálculo manual: " + m)


def _figs_principais(doc, figs, chaves):
    for chave in chaves:
        for a, leg in figs or []:
            if chave in Path(a).name:
                doc.img(a, leg, "elaborada pelo programa")
                break


def _simplificada(doc, p, par, itens, analisadas, esc, por_id, figs, motor, pasta, programa, rot, unica, log):
    doc.h(1, "1. Objetivo")
    doc.p("Memória de cálculo simplificada: dados de entrada, cálculos principais, resultados, gráficos e prints "
          "principais do programa. O passo a passo de cada conta está na memória completa.")
    if unica:
        doc.p(f"Verificação da solução de cortina em balanço informada pelo usuário para escavação de H = {br(p['H'])} m, "
              f"no {rot}, sem otimização (o programa não troca diâmetro, espaçamento, ficha nem armadura).")
    else:
        doc.p(f"Estudo de alternativas de cortina em balanço para escavação de H = {br(p['H'])} m: {len(itens)} "
              f"alternativas fecham no cálculo manual e {len({h['id_alt'] for h in analisadas})} foram calculadas no {rot}.")
    if p.get("obs"):
        doc.p("Observações do usuário: " + p["obs"])
    secao_entradas(doc, p, programa)
    doc.h(1, "3. Resultados")
    doc.p(_criterios_txt(p, motor))
    ordem = _ordem_escolhas(esc)
    rows = []
    for k in ordem:
        i = esc[k]
        x = por_id.get(i)
        if not x:
            continue
        r, arm = x["manual"], x["manual"]["armadura"]
        h, hs = _principal(analisadas, i)
        w = x.get("viga") or {}
        fs = [y["v"]["FS"] for y in hs if y["v"].get("FS")]
        if h:
            v = h["v"]
            dlt = f"{br(v['delta_H_pct'], 3)} ({'programa' if v['delta_fonte'] == 'programa' else 'método da viga sobre apoio elástico'})"
            md = br(v["M_d"] / v["M_Rd"], 2) if v.get("M_d") and v.get("M_Rd") else "—"
            rec = br(v.get("recalque_mm"), 1) if v.get("recalque_mm") is not None else "—"
            sit = "aprovada" if v["aprovado"] else "reprovada: " + ", ".join(v["motivos"])
        else:
            dlt = f"{br(w.get('delta_H_pct'), 3)} (método da viga sobre apoio elástico)"
            md = br(arm["M_d"] / arm["M_Rd"], 2) if arm["M_Rd"] else "—"
            rec, sit = "—", "só cálculo manual" + ("; " + "; ".join(r["motivos"]) if r.get("motivos") else "")
        rows.append([NOMES_ESC.get(k, k), i, br(x["alt"]["D"], 2), br(x["alt"]["s"], 2), br(r["D"], 2),
                     br(r["custo"]["total"], 0), br(min(fs), 3) if fs else "—", dlt, md, rec, sit])
    doc.tab(["Solução", "Caso", "D (m)", "s (m)", "Ficha (m)", "Custo (R$/m)", "FS", "δ/H (%)", "M_d/M_Rd",
             "Recalque (mm)", "Situação"], rows)
    if not unica and analisadas:
        doc.h(2, f"Todas as alternativas calculadas no {rot}")
        doc.tab(["Caso", "Custo (R$/m)", "FS", "δ/H (%)", "M_d (kN·m)", "M_Rd (kN·m)", "Situação"],
                [[h["id"], br(h["custo"], 0), br(h["v"]["FS"], 3), br(h["v"]["delta_H_pct"], 3), br(h["v"].get("M_d"), 0),
                  br(h["v"].get("M_Rd"), 0), "aprovada" if h["v"]["aprovado"] else "reprovada: " + ", ".join(h["v"]["motivos"])]
                 for h in analisadas])
    if not unica:
        doc.h(2, "Gráficos: resultados × parâmetro variado")
        _graficos_parametro(doc, itens, analisadas, por_id, p, pasta, rot, log)
    num = 4
    for k in ordem:
        i = esc[k]
        x = por_id.get(i)
        if not x:
            continue
        doc.h(1, f"{num}. {NOMES_ESC.get(k, k)}: {i}")
        doc.p(x["descricao"])
        doc.h(2, f"{num}.1 Cálculos principais")
        _calculos_principais(doc, x, p, par)
        _figs_principais(doc, figs.get(k), ["_corte", "diagramas", "empuxos", "deslocamento_momento", "forcas_estaca",
                                            "_secao"])
        doc.h(2, f"{num}.2 Resultado no {rot}")
        _, hs = _principal(analisadas, i)
        if not hs:
            doc.p(f"Não calculada no {rot} (só cálculo manual).")
        for h in hs:
            _verificacoes(doc, h, p)
            fp = figuras_caso(pasta, programa, h, p, log)
            nomes = [Path(a).name for a, _, _ in fp]
            for a, leg, fonte in fp:
                n = Path(a).name
                if not n.startswith(PRINTS_PRINCIPAIS):
                    continue
                if n.startswith("slide_superficie") and n.replace("superficie", "tela_resultado") in nomes:
                    continue      # já tem o print do SlideInterpret da mesma busca
                doc.img(a, leg, fonte)
        num += 1


def _completa_unica(doc, p, adot, der, par, perfil, itens, analisadas, esc, por_id, figs, motor, pasta, programa, rot, log):
    doc.h(1, "1. Objetivo e método")
    doc.p(f"Verificar a solução de cortina de estacas em balanço (sem tirantes) informada pelo usuário para escavação de "
          f"H = {br(p['H'])} m. Modo solução única: sem otimização, o programa não troca diâmetro, espaçamento, ficha nem "
          "armadura; mostra se a solução passa nos critérios e por quê.")
    doc.lista(["Cálculo manual: ficha mínima e esforços pelo método completo, deslocamento pelo método da viga sobre apoio "
               "elástico e armadura pela NBR 6118 (seções 3 e 4 e o passo a passo).",
               f"{rot}: " + (motor.descricao_metodo if motor else "não usado nesta rodada (só cálculo manual).")])
    if p.get("obs"):
        doc.p("Observações do usuário: " + p["obs"])
    secao_entradas(doc, p, programa)
    secao_adotados(doc, adot, motor, p, der)
    r0 = next((x["manual"] for x in itens if x.get("manual")), None)
    secao_tensoes(doc, perfil, p, r0)
    tabela_analisadas(doc, analisadas, por_id, p, motor, num=5)
    num = 6
    for k in _ordem_escolhas(esc):
        item = por_id.get(esc[k])
        if not item:
            continue
        res_prog = [h for h in analisadas if h["id_alt"] == esc[k]]
        passo_a_passo(doc, num, NOMES_ESC[k], item, p, par, perfil, res_prog, figs.get(k), pasta, programa, log)
        num += 1
    _limitacoes(doc, num, programa, motor)
