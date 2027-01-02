"""Monta o modelo do Slide 6.0 (.slim) da cortina a partir de um caso genérico (montar_caso).

Geometria, células, NA, cargas, métodos e busca: módulo 03 do slide2-automacao (planilha_para_slim.py, v0.4,
validado no Slide). Suportes (tirante injetado e micro-estaca), linha de foco e profundidade mínima: formato
mapeado com amostras salvas pelo próprio Slide 6.0 (docs/amostras_slide). Cálculo pelo aslidew.exe
(calcular_lote.py, módulo 04). Cada valor gravado é lido de volta e conferido (registro.py).
"""
from __future__ import annotations

import importlib.util
import math
import re
import sys
from pathlib import Path

from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

from .. import terreno as T

from .registro import ErroModelo, Registro

AQUI = Path(__file__).resolve().parent
BASE_SLIM = AQUI / "vazio.slim"


def _carregar(nome, arquivo):
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


P = _carregar("s2_planilha", "planilha_para_slim.py")
C = _carregar("s2_lote", "calcular_lote.py")

TIPO_SUPORTE = {"grouted_tieback": 2, "micro_pile": 6}
FA = {"ativa": 0, "passiva": 1}
CORES = ["#BCDEBB", "#FFCE9D", "#C0C0C0", "#C6D9F1", "#F2DCDB", "#E4DFEC", "#DDD9C3", "#FDE9D9"]
METODOS = ["bishop", "janbu", "janbu_corrigido", "spencer", "gle", "fellenius", "corps1", "corps2", "lowe"]
METODOS_PEDIDOS = ["spencer", "gle/morgenstern-price", "bishop simplified", "janbu simplified", "janbu corrected"]
METODOS_RIGOROSOS = ["spencer", "gle/morgenstern-price"]
BUSCAS = {
    "circular": {"tipo": "circular", "metodo": "grid", "bloco": "grid search", "foco": True, "prof_min": False},
    "nao_circular": {"tipo": "nao_circular", "metodo": "path", "otimizar": True, "bloco": "path search"},
}
GRELHA = {"x": (-1.5, 1.0), "y": (0.0, 2.0), "n": (20, 20)}   # múltiplos de H a partir da face


# ---------------------------------------------------------------------- caso a partir do projeto
def pontos_tirante(t):
    a = math.radians(t["alfa"])
    x0, y0 = t["cabeca"]
    p1 = (x0 + t["L_livre"] * math.cos(a), y0 - t["L_livre"] * math.sin(a))
    L = t["L_livre"] + t["L_bulbo"]
    return (x0, y0), p1, (x0 + L * math.cos(a), y0 - L * math.sin(a))


def montar_caso(p, item, der, ident):
    """Caso do Slide para uma alternativa de cortina em balanço: camadas, NA, sobrecarga e a estaca (Micro Pile no
    eixo ou volume de concreto com a largura D). Sem tirantes."""
    alt, r = item["alt"], item["manual"]
    H, D = r["H"], r["D"]
    De, s = alt["D"], alt["s"]
    if p["contorno_modo"] == "múltiplos de H":
        kl, kf = p["contorno_lateral_H"], p["contorno_fundo_H"]
        xmin, xmax, ymin = -round(kl * H, 1), round(kl * H, 1), -round(H + D + kf * H, 1)
    else:   # regra do app
        xmin, xmax = -round(max(2 * H, 15.0), 1), round(max(3 * H, 30.0), 1)
        ymin = -round(H + D + max(H, 6.0), 1)
    cams, z = [], 0.0
    for i, cm in enumerate(p["camadas"]):
        cams.append({"chave": f"C{i + 1}", "nome": cm["nome"], "slot": i + 1, "y_topo": -z, "y_base": -(z + cm["espessura"]),
                     "c": cm["c"], "phi": cm["phi"], "gamma": cm["gamma"],
                     "gamma_sat": cm["gamma_sat"], "cor": CORES[i % len(CORES)]})
        z += cm["espessura"]
    cams = [c for c in cams if c["y_topo"] > ymin + 1e-6]
    cams[-1]["y_base"] = ymin
    terreno = T.atras(p, xmax)                       # terreno atrás da cortina (tipo escolhido na entrada)
    ytopo = max(y for _, y in terreno)
    if ytopo > 1e-6:                                 # talude acima do topo: é da camada 1
        cams[0]["y_topo"] = ytopo
    zw = p["zw"]
    if zw >= H:
        na = [(xmin, -zw), (xmax, -zw)] if zw < -ymin - 0.5 else None
    else:
        na = [(xmin, -H), (0.0, -H), (0.0, -zw), (xmax, -zw)]    # transição vertical na face
    modelo = p["slide_estaca"]
    q = p["q"]
    sob = {"x1": max(p["q_x1"], 0.0), "x2": min(p["q_x2"], xmax), "q": q} if q > 0 and p["q_x1"] < xmax else None
    if sob:                                          # a carga acompanha o terreno
        sob["trechos"] = T.trechos(terreno, sob["x1"], sob["x2"])
    return {"id": ident, "descricao": item.get("descricao", ""), "H": H,
            "contorno": (xmin, ymin, xmax, round(max(ytopo, 0.0), 3)), "terreno": terreno, "camadas": cams, "nivel_agua": na, "sobrecarga": sob, "tirantes": [],
            "estaca": {"modelo": modelo, "topo": 0.0, "ponta": -(H + D), "x_eixo": De / 2, "largura": De,
                       "V": r["estaca"]["V"], "sp": s, "c_concreto": p["slide_concreto_c"],
                       "phi_concreto": p["slide_concreto_phi"], "gamma_concreto": p["gamma_concreto"]},
            "prof_min": p["slide_prof_min"],
            "grelha": (GRELHA if p["slide_grelha_modo"] == "regra do app" else
                       {"x": (p["slide_grelha_x1_H"], p["slide_grelha_x2_H"]),
                        "y": (p["slide_grelha_y1_H"], p["slide_grelha_y2_H"]),
                        "n": (p["slide_grelha_n"], p["slide_grelha_n"])}),
            "foco": {"p1": (De + 0.5, -0.5), "p2": (max(1.5 * H, 10.0), -0.5), "tangente": False}}


# ---------------------------------------------------------------------- geometria
def dominio(caso):
    """Lado escavado (até o fundo da escavação) mais o solo atrás da cortina, sob o terreno do tipo escolhido."""
    xmin, ymin, xmax, ymax = caso["contorno"]
    ter = caso.get("terreno") or [(0.0, 0.0), (xmax, 0.0)]
    pts = [(xmin, ymin), (xmin, -caso["H"]), (0.0, -caso["H"])] + [tuple(q) for q in ter] + [(xmax, ymin)]
    return Polygon(pts).buffer(0)


def regioes(caso):
    dom = dominio(caso)
    xmin, _, xmax, _ = caso["contorno"]
    linhas = [LineString(dom.exterior.coords)] + [LineString([(xmin, c["y_base"]), (xmax, c["y_base"])])
                                                  for c in caso["camadas"][:-1]]
    concreto = None
    est = caso["estaca"]
    if est["modelo"].startswith("volume"):
        concreto = box(0.0, est["ponta"], est["largura"], 0.0)
        linhas.append(LineString(concreto.exterior.coords))
    saida = []
    for pol in polygonize(unary_union(linhas)):
        if pol.area < 1e-9 or not dom.buffer(1e-7).contains(pol):
            continue
        pt = pol.representative_point()
        if concreto is not None and concreto.buffer(1e-7).contains(pol):
            mat = "CON"
        else:
            mat = next((c["chave"] for c in caso["camadas"] if pt.y > c["y_base"]), caso["camadas"][-1]["chave"])
        pts = [(round(x, 9), round(y, 9)) for x, y in pol.exterior.coords[:-1]]
        saida.append({"material": mat, "aneis": {0: pts}})
    area = sum(Polygon(r["aneis"][0]).area for r in saida)
    if abs(area - dom.area) > 1e-6 * dom.area:
        raise ErroModelo(f"as regiões não cobrem o domínio ({area:.4f} x {dom.area:.4f})")
    return saida


def _sat(sli, mats):
    """Saturated Unit Weight (peso abaixo do NA) em cada material: 'uwbwt: γsat' logo depois de 'uw:' (token lido pelo
    aslidew.exe do Slide 6.0; conferido nos apps solo-grampeado e estabilidade-taludes)."""
    def troca(m):
        mt = next((x for x in mats.values() if x["slot"] == int(m.group(1))), None)
        if not mt or mt.get("gamma_sat") is None:
            return m.group(0)
        linha = re.sub(r"\s*uwbwt: \S+", "", m.group(0))
        return linha.replace(f"uw: {P.fmt(mt['gamma'])}", f"uw: {P.fmt(mt['gamma'])} uwbwt: {P.fmt(mt['gamma_sat'])}", 1)
    return re.sub(r"(?m)^  soil(\d+) = type:.*$", troca, sli)


def materiais(caso):
    m = {c["chave"]: {"slot": c["slot"], "c": c["c"], "phi": c["phi"], "gamma": c["gamma"],
                      "gamma_sat": c["gamma_sat"], "cor": c["cor"],
                      "nome": c["nome"]} for c in caso["camadas"]}
    est = caso["estaca"]
    if est["modelo"].startswith("volume"):
        m["CON"] = {"slot": len(caso["camadas"]) + 1, "c": est["c_concreto"],
                    "phi": est["phi_concreto"], "gamma": est["gamma_concreto"], "cor": "#808080", "nome": "Concreto (estaca)",
                    "infinito": "infinite" in est["modelo"]}
    return m


def suportes(caso):
    lista = []
    for t in caso["tirantes"]:
        cab, _, fim = pontos_tirante(t)
        lista.append({"nome": t["nome"], "props": t["slide"], "p1": cab, "p2": fim})
    est = caso["estaca"]
    if est["modelo"] == "microestaca":
        x = est["x_eixo"]
        lista.append({"nome": "Estaca", "props": {"tipo": "micro_pile", "sp": est["sp"], "mpss": round(est["V"], 1),
                                                  "fa": "passiva", "direcao": 0},
                      "p1": (x, est["topo"]), "p2": (x, est["ponta"])})
    return lista


def linha_tipo(n, props):
    f = P.fmt
    if TIPO_SUPORTE[props["tipo"]] == 2:
        return (f"  anchor{n} = type: 2 fa: {FA[props['fa']]} sp: {f(props['sp'])} cap: {f(props['cap'])} pc: {f(props['pc'])} "
                f"bst: {1 if props.get('bs_mat') else 0} bs: {f(props['bs'])} bt: 0 bl: {f(props['bl'])} shear_cap_flag: 0 shear_cap: 0 "
                f"comp_cap_flag: 0 comp_cap: 0")
    return (f"  anchor{n} = type: 6 fa: {FA[props['fa']]} sp: {f(props['sp'])} mpss: {f(props['mpss'])} "
            f"mpforcedirection: {int(props['direcao'])}")


def linha_suporte(i, n, p1, p2):
    f = P.fmt
    return (f"  {i} x1: {f(p1[0])} y1: {f(p1[1])} x2: {f(p2[0])} y2: {f(p2[1])}  material: anchor{n} "
            f"group_id: -1 index_in_group: -1")


def ler_suportes(sli):
    tipos, sups = {}, []
    for ln in C._bloco(sli, "anchor types").splitlines():
        m = re.match(r"\s*anchor(\d+) = (.*)$", ln)
        if m:
            tipos[int(m.group(1))] = {k: float(v) for k, v in re.findall(r"(\w+): (\S+)", m.group(2))}
    for ln in C._bloco(sli, "anchors").splitlines():
        m = re.match(r"\s*(\d+) x1: (\S+) y1: (\S+) x2: (\S+) y2: (\S+)\s+material: anchor(\d+)", ln)
        if m:
            sups.append({"p1": (float(m.group(2)), float(m.group(3))), "p2": (float(m.group(4)), float(m.group(5))),
                         "tipo": int(m.group(6))})
    return tipos, sups


def _na_indices(geo, pontos, caso, reg):
    idx = []
    for p in pontos:
        k = P.chave(p)
        if k in geo["vertices"]:
            idx.append(geo["vertices"].index(k) + 1)
        else:
            geo["vertices"].append(k)
            idx.append(len(geo["vertices"]))
    xs = [geo["vertices"][i - 1][0] for i in (idx[0], idx[-1])]
    if abs(xs[0] - caso["contorno"][0]) > 1e-6 or abs(xs[1] - caso["contorno"][2]) > 1e-6:
        reg.erro("o NA não começa e termina nas bordas do modelo")
    return idx


def _cargas(geo, sob):
    if not sob:
        return [], []
    # vértices do terreno atrás da cortina; na face (x = 0) o contorno também tem o fundo da escavação, que fica
    # fora: só vale o ponto mais alto (antes, ordenar por (x, y) punha o fundo primeiro e o 1º trecho de carga saía
    # do fundo da escavação até o terreno, cortando o solo)
    ter = sorted((x, y) for x, y in geo["terreno_pts"] if x > 1e-9)
    y0 = max((y for x, y in geo["terreno_pts"] if abs(x) <= 1e-9), default=None)
    if y0 is not None:
        ter = [(0.0, y0)] + ter
    tre = T.trechos(ter, sob["x1"], sob["x2"]) if ter else sob.get("trechos")
    # Distributed Load do Slide: o ângulo é absoluto (270° = vertical para baixo, em qualquer trecho) e o valor é
    # por metro de trecho. A sobrecarga q da entrada é por metro na horizontal, então num trecho inclinado de β
    # vai q·cos β (mesma força vertical total). Conferido pela thread do muro de gravidade em 26/12/2026 contra um
    # Bishop refeito à parte (diferença de 0,2 %). A regra de 22/12/2026 (270° + β) estava errada: inclinava a
    # carga β para longe da cortina e aumentava o FS.
    forcas = [{"tipo": 0, "x1": a, "y1": ya, "x2": b, "y2": yb, "ang": 270.0,
               "q": round(sob["q"] * math.cos(math.atan2(yb - ya, b - a)), 6)} for a, ya, b, yb in tre]
    return forcas, [{"ini": i, "fim": i, "q": f["q"]} for i, f in enumerate(forcas)]   # um grupo por trecho


def grelha_circular(caso):
    H = caso["H"]
    g = caso.get("grelha") or GRELHA
    return (g["x"][0] * H, g["y"][0] * H, g["x"][1] * H, g["y"][1] * H, g["n"][0], g["n"][1])


def gerar(caso, busca_nome, destino, reg: Registro | None = None):
    reg = reg or Registro(caso["id"])
    busca = BUSCAS[busca_nome]
    regs = regioes(caso)
    if caso["nivel_agua"]:
        for p in (caso["nivel_agua"][0], caso["nivel_agua"][-1]):
            P.inserir_ponto_nos_aneis(regs, p)
    mats = materiais(caso)
    sec = {"regioes": {k: r for k, r in enumerate(regs, 1)}, "na": [], "cargas": [], "cota_real": None}
    geo = reg.tentar("geometria (slide2-automacao montar_secao)",
                     lambda: P.montar_secao(sec, {k: dict(v) for k, v in mats.items()}, "right to left"))
    for a in geo["avisos"]:
        reg.aviso(a)
    geo["na"] = _na_indices(geo, caso["nivel_agua"], caso, reg) if caso["nivel_agua"] else []
    geo["forcas"], geo["grupos"] = _cargas(geo, caso["sobrecarga"])
    geo["grelha"] = grelha_circular(caso) if busca["metodo"] == "grid" else None
    base_sli = C.membros(BASE_SLIM)[".sli"]
    p_busca = {"tipo": busca["tipo"], "metodo": busca["metodo"]}
    sli = reg.tentar("gerar_sli (slide2-automacao)", lambda: P.gerar_sli(base_sli, geo, mats, METODOS, p_busca))
    bloco = busca["bloco"]
    if busca.get("prof_min", True):
        sli, n = re.subn(rf"(?m)^({re.escape(bloco)}:\n  [^\n]*\n)",
                         lambda m: m.group(1) + f"  depth: {P.fmt(caso['prof_min'])}\n", sli, count=1)
        if n != 1:
            raise ErroModelo(f"bloco '{bloco}' não encontrado para o filtro de profundidade mínima")
        lido = re.search(rf"(?m)^{re.escape(bloco)}:\n(?:  .*\n)*?  depth: (\S+)", sli)
        reg.conferir(f"{bloco}: profundidade mínima (m)", caso["prof_min"], float(lido.group(1)) if lido else None)
    if busca.get("foco"):
        f = caso["foco"]
        (x1, y1), (x2, y2) = f["p1"], f["p2"]
        txt = (f"search focus:\n  type: line  tangent: {'yes' if f['tangente'] else 'no'}\n"
               f"  1 x: {P.fmt(x1)} y: {P.fmt(y1)}\n  2 x: {P.fmt(x2)} y: {P.fmt(y2)}")
        sli = P.trocar_secao(sli, "search focus", txt, "slope limits")
        lido = re.search(r"(?m)^search focus:\n  type: (\S+)\s+tangent: (\S+)\n  1 x: (\S+) y: (\S+)\n  2 x: (\S+) y: (\S+)", sli)
        reg.conferir("linha de foco", (x1, y1, x2, y2),
                     tuple(float(lido.group(i)) for i in range(3, 7)) if lido and lido.group(1) == "line" else None)
    if busca.get("otimizar"):
        sli = reg.definir(sli, "path search: optimize", r"(?m)(^path search:\n(?:  .*\n)*?  optimize: )\d+(\n)", 1,
                          ler=lambda t: int(re.search(r"(?m)^path search:\n(?:  .*\n)*?  optimize: (\d+)", t).group(1)))
    sups = suportes(caso)
    linhas_tipo = {n: linha_tipo(n, s["props"]) for n, s in enumerate(sups, 1)}
    sli = re.sub(r"(?m)^  anchor(\d+) = type:.*$", lambda m: linhas_tipo.get(int(m.group(1)), m.group(0)), sli)
    # aderência por material (Material Dependent): seção "bond strengths" logo depois de "anchor types"
    sli = re.sub(r"(?ms)^bond strengths:\n.*?(?=^tension crack properties:)", "", sli)
    blocos = [f"  anchor{n}:\n" + "\n".join(f"    soil{k} = {P.fmt(v)}" for k, v in sorted(s["props"]["bs_mat"].items()))
              for n, s in enumerate(sups, 1) if s["props"].get("bs_mat")]
    if blocos:
        sli, nb = re.subn(r"(?m)^tension crack properties:", lambda m: "bond strengths:\n" + "\n".join(blocos)
                          + "\n\ntension crack properties:", sli, count=1)
        if nb != 1:
            raise ErroModelo("modelo-base sem 'tension crack properties' para pôr a aderência por material")
    bloco_a = "anchors:\n" + "\n".join(linha_suporte(i, i, s["p1"], s["p2"]) for i, s in enumerate(sups, 1))
    sli = P.trocar_secao(sli, "anchors", bloco_a, "back analysis of support")
    sli = re.sub(r"(?m)^  Support (\d+)(    red:)",
                 lambda m: f"  {sups[int(m.group(1)) - 1]['nome']}{m.group(2)}" if int(m.group(1)) <= len(sups)
                 else m.group(0), sli)
    sli = _sat(sli, mats)
    # leitura de volta
    modelo = C.ler_modelo(sli)
    reg.conferir("direção", "right to left", modelo["direcao"])
    reg.conferir("busca: mode", 0 if busca["tipo"] == "circular" else 1, modelo["modo"])
    codigo = dict((k, c) for k, _, c in P.BUSCAS[busca["tipo"]])[busca["metodo"]]
    reg.conferir("busca: código", codigo, modelo["busca"])
    if geo["grelha"]:
        reg.conferir("grelha de centros", tuple(geo["grelha"]), modelo["grelhas"][0] if modelo["grelhas"] else None)
    mask = sum(v for k, _, v in P.METODOS if k in METODOS)
    reg.conferir("métodos (máscara)", mask, int(C._campo(sli, "methods")))
    for k, m in mats.items():
        lin = re.search(rf"(?m)^  soil{m['slot']} = .*$", sli).group(0)
        if m.get("infinito"):
            reg.conferir(f"material {m['nome']}", "type: 3", re.search(r"type: \d+", lin).group(0))
            continue
        lido = {c: float(re.search(rf"\b{c}:\s*(\S+)", lin).group(1)) for c in ("c", "phi", "uw")}
        reg.conferir(f"material {m['nome']}", {"c": m["c"], "phi": m["phi"], "uw": m["gamma"]}, lido)
        if m.get("gamma_sat") is not None:
            uwb = re.search(r"\buwbwt:\s*(\S+)", lin)
            reg.conferir(f"material {m['nome']}: Saturated Unit Weight", m["gamma_sat"], float(uwb.group(1)) if uwb else None)
    tipos, lidos = ler_suportes(sli)
    reg.conferir("número de suportes", len(sups), len(lidos))
    for s, l in zip(sups, lidos):
        reg.conferir(f"{s['nome']}: geometria", [*s["p1"], *s["p2"]], [*l["p1"], *l["p2"]])
        pr, t = s["props"], tipos[l["tipo"]]
        esperado = {"type": TIPO_SUPORTE[pr["tipo"]], "fa": FA[pr["fa"]], "sp": pr["sp"]}
        if pr["tipo"] == "grouted_tieback":
            esperado.update({"cap": pr["cap"], "pc": pr["pc"], "bs": pr["bs"], "bt": 0, "bl": pr["bl"],
                             "bst": 1 if pr.get("bs_mat") else 0})
        else:
            esperado.update({"mpss": pr["mpss"], "mpforcedirection": pr["direcao"]})
        reg.conferir(f"{s['nome']}: propriedades", esperado, {k: t.get(k) for k in esperado})
    if caso["nivel_agua"]:
        reg.conferir("NA (nº de pontos)", len(caso["nivel_agua"]), len(modelo["na"]))
    if caso["sobrecarga"]:
        q_lido = [float(x) for x in re.findall(r"(?m)^\s*\d+ type: 0 .*? load: (\S+)", C._bloco(sli, "forces"))]
        reg.conferir("sobrecarga (kPa por trecho)", [f["q"] for f in geo["forcas"]], q_lido)
    if reg.info["erros"]:
        raise ErroModelo("leitura de volta não confere: " + "; ".join(reg.info["erros"][:5]))
    P.gravar_slim(BASE_SLIM, Path(destino), sli)
    reg.info["aplicado"]["arquivo"] = str(destino)
    return reg
