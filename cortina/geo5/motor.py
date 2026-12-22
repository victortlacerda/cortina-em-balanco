"""Motor GEO5 2024 da cortina em balanço: para cada alternativa escolhida, roda dois módulos do GEO5 e normaliza o
resultado (fluxo.py).

1. Sheeting Check: método da viga sobre apoio elástico com a escavação em etapas (as mesmas do PLAXIS: de
   esc_passo em esc_passo metros até H). Dá o deslocamento e o momento.
2. Sheeting Design: ficha necessária na escavação final, com o passivo reduzido por 1/FS do passivo da entrada
   (o Sheeting Design não importa XML: os dados vão do Sheeting Check por Copy data / Paste data).
3. Slope Stability: estabilidade global na escavação final (Spencer, busca circular e poligonal otimizadas), com a
   estaca como "anti-slide pile" (cortante V da estaca). O menor FS governa.

Os dois usam o conjunto de configurações "Brasil" do GEO5. O GEO5 não tem API: o programa gera o arquivo GEO5 XML,
abre o GEO5, importa, calcula, exporta o relatório em texto e salva o arquivo nativo (.gp2 / .gst) para conferir.
"""
from __future__ import annotations

import json
import os
import time
import traceback
from pathlib import Path

from .. import entrada as E
from . import design as DS
from . import global_cortina as GC
from . import sheeting as S
from . import talude as TL
from .. import terreno as T
from .driver import PASTA_PADRAO, Geo5

br = E.br


def pasta_geo5(p):
    return p.get("geo5_pasta") or os.environ.get("GEO5_PASTA") or PASTA_PADRAO


def _padrao(p, chave):
    v = p.get(chave)
    return E.POR_CHAVE[chave]["padrao"] if v is None else v


def etapas(H, passo):
    """De 'passo' em 'passo' metros até H (a última fica com o que sobra), como no PLAXIS do app."""
    cotas, z = [], 0.0
    while z < H - 1e-6:
        z = min(round(z + passo, 3), H)
        if H - z < 0.25 * passo and z < H:
            z = H
        cotas.append({"z": round(z, 2), "tirantes": []})
    return cotas


def caso_geo5(p, item, der):
    alt, r = item["alt"], item["manual"]
    est = r["estaca"]
    H, D = r["H"], r["D"]
    cams, z = [], 0.0
    for i, cm in enumerate(p["camadas"]):
        cams.append({"nome": cm["nome"], "z": z, "esp": cm["espessura"], "gamma": cm["gamma"],
                     "gamma_sat": cm["gamma_sat"], "c": cm["c"], "phi": cm["phi"], "nu": cm["nu"],
                     "kh": est["kh"][i], "Eoed": der["camadas"][i]["Eoed"]})
        z += cm["espessura"]
    Ec = der["Ecs"]
    t = (12.0 * est["EI"] / (Ec * 1000.0)) ** (1.0 / 3.0)
    return {"H": H, "L": H + D, "D": D, "tirantes": [], "etapas": etapas(H, _padrao(p, "esc_passo")), "camadas": cams,
            "parede": {"E": Ec, "G": Ec / (2 * (1 + 0.2)), "t": t, "EI": est["EI"]},
            "zw": p["zw"], "q": p["q"], "q_x1": p["q_x1"], "q_x2": p["q_x2"],
            "terreno": T.atras(p, max(p["q_x2"], 6.0 * H)) if T.tipo_de(p) != T.HORIZONTAL else None,
            "estaca": {"D": alt["D"], "s": alt["s"], "V": est["V"]},
            "viga_coroamento": bool(alt.get("viga_topo")) and bool(der.get("k_viga"))}


def _ler(arq):
    try:
        return json.loads(Path(arq).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def rodar_sheeting(caso, dest, pasta_exe, log):
    xml = dest / "sheeting_check.xml"
    nomes = S.gerar_xml(caso, xml)
    g = Geo5("sheeting_check", pasta_exe, log=lambda *a: None).abrir()
    try:
        g.importar_xml(xml)
        g.abrir_analise()
        for k in range(1, len(nomes) + 1):
            g.etapa(k)
        txt = g.exportar_relatorio(dest / "sheeting_check_relatorio.txt")
        try:
            g.salvar_como(dest / "sheeting_check.gp2")
        except Exception as e:  # noqa: BLE001
            log(f"    (não salvou o .gp2: {e})")
    finally:
        g.fechar()
    return {"etapas_nomes": nomes, "etapas": S.ler_relatorio(Path(txt).read_text(encoding="utf-8-sig"))}


def rodar_talude(modelo, dest, pasta_exe, log):
    xml = dest / "slope_stability.xml"
    TL.gerar_xml(modelo, xml)
    g = Geo5("slope_stability", pasta_exe, log=lambda *a: None).abrir()
    try:
        g.importar_xml(xml)
        g.abrir_analise_talude()
        for k in range(1, len(modelo["analises"]) + 1):
            g.analisar_talude(k)
        txt = g.exportar_relatorio(dest / "slope_stability_relatorio.txt")
        try:
            g.salvar_como(dest / "slope_stability.gst")
        except Exception as e:  # noqa: BLE001
            log(f"    (não salvou o .gst: {e})")
    finally:
        g.fechar()
    return TL.ler_relatorio(Path(txt).read_text(encoding="utf-8-sig"))


def normalizar(res, p):
    caso, sc, gl = res["caso"], res["sheeting"], res["global"]
    H, s = caso["H"], caso["estaca"]["s"]
    et = [e for _, e in sorted(sc["etapas"].items(), key=lambda kv: int(kv[0]))]
    out = {"avisos": [], "motivos": []}
    incompletas = [i + 1 for i, e in enumerate(et) if not e.get("completa") or e.get("M_max") is None]
    if incompletas:
        out["motivos"].append(f"Sheeting Check sem resultado nas etapas {incompletas}")
    us = [abs(e["u_max_mm"]) for e in et if e.get("u_max_mm") is not None]
    ms = [abs(e["M_max"]) for e in et if e.get("M_max") is not None]
    out["u_max_mm"] = max(us) if us else None
    out["delta_H_pct"] = out["u_max_mm"] / 10 / H if us else None
    out["M_max"] = max(ms) * s if ms else None        # GEO5: por metro de parede → por estaca
    fin = et[-1] if et else {}
    if fin.get("perfil"):
        out["curva"] = {"z": [r[0] for r in fin["perfil"]], "u_mm": [-r[3] for r in fin["perfil"]],
                        "M": [r[6] for r in fin["perfil"]]}
    for a in gl:
        if not a.get("FS"):
            out["avisos"].append(f"GEO5 Slope Stability: Spencer, superfície {a['superficie']}: o GEO5 não achou "
                                 "solução (o FS vem da outra análise)")
    fss = [a for a in gl if a.get("FS")]
    out["FS"] = min(a["FS"] for a in fss) if fss else None
    if caso.get("viga_coroamento"):
        out["avisos"].append("viga de coroamento com rigidez: não entra no modelo do GEO5 (a favor da segurança)")
    out["linhas_memoria"] = [
        ["Sheeting Check: etapas", "; ".join(f"{i + 1}. {n}" for i, n in enumerate(sc["etapas_nomes"])), "", ""],
        ["Sheeting Check: deslocamento máximo (todas as etapas)", f"{br(out['u_max_mm'], 1)} mm" if us else "-",
         f"δ/H = {br(out['delta_H_pct'], 3)} %" if us else "", ""],
        ["Sheeting Check: momento máximo (todas as etapas)", f"{br(max(ms), 1)} kN·m/m" if ms else "-",
         f"{br(out['M_max'], 1)} kN·m por estaca" if ms else "", ""]]
    ds = res.get("design") or {}
    if ds.get("ficha_nec") is not None:
        folga = caso["D"] - ds["ficha_nec"]
        out["ficha_geo5"] = ds["ficha_nec"]
        out["linhas_memoria"].append(
            [f"Sheeting Design: ficha necessária (passivo × {br(ds.get('coef'), 2)})", f"{br(ds['ficha_nec'], 2)} m",
             f"ficha adotada {br(caso['D'], 2)} m", "ok" if folga >= -0.005 else "menor que a necessária"])
        if folga < -0.005:
            out["avisos"].append(f"GEO5 Sheeting Design: ficha necessária {br(ds['ficha_nec'], 2)} m, maior que a "
                                 f"adotada ({br(caso['D'], 2)} m)")
    elif ds.get("erro"):
        out["avisos"].append(f"GEO5 Sheeting Design não calculou a ficha: {ds['erro'][:200]}")
    for a in gl:
        out["linhas_memoria"].append([f"Slope Stability: análise {a['n']} ({a['superficie']}, {a.get('metodo') or 'Spencer'})",
                                      f"FS = {br(a['FS'], 2)}" if a.get("FS") else "sem FS",
                                      f"≥ {br(p['FS_min'])}", "corta a estaca" if a["estaca_cortada"] else
                                      "passa abaixo da ponta"])
    return out


class MotorGeo5:
    nome = "geo5"
    rotulo = "GEO5 2024"
    descricao_metodo = ("GEO5 Sheeting Check (método da viga sobre apoio elástico, escavação em etapas) para "
                        "deslocamento e momento; GEO5 Sheeting Design para a ficha necessária (passivo reduzido por 1/FS); GEO5 Slope Stability (Spencer, busca circular e poligonal otimizadas) "
                        "para o FS global na escavação final. Configuração \"Brasil\" do GEO5.")
    limitacoes = ["GEO5 Sheeting Check: a cortina de estacas entra como parede retangular de concreto com o mesmo EI "
                  "por metro (o GEO5 lê só o EI e o E na viga sobre apoio elástico).",
                  "GEO5 Slope Stability: equilíbrio limite; a estaca resiste com o cortante V.",
                  "GEO5: sem API; o programa gera o GEO5 XML e opera a janela do GEO5 (não mexa no GEO5 enquanto roda)."]

    def __init__(self):
        self.progresso = lambda txt: None

    def abrir(self, p, log):
        self.pasta_exe = pasta_geo5(p)
        for exe in ("SheetingCheck_5_EN.exe", "SheetingDesign_5_EN.exe", "SlopeStability_5_EN.exe"):
            if not (Path(self.pasta_exe) / exe).exists():
                raise RuntimeError(f"Não achei o GEO5 em {self.pasta_exe} ({exe}). Indique a pasta com --geo5.")
        log(f"GEO5 2024 em {self.pasta_exe}")

    def fechar(self):
        pass

    @staticmethod
    def assinatura(x):
        a, r = x["alt"], x["manual"]
        return (a["D"], a["s"], r["D"])

    def premissas(self, p, der):
        return [
            ["Programa", "GEO5 2024: Sheeting Check, Sheeting Design e Slope Stability, por arquivo GEO5 XML "
             "(o Sheeting Design recebe os dados do Sheeting Check por Copy data / Paste data)", "sem API"],
            ["Configuração (Settings)", "\"Brasil\" do GEO5: concreto NBR 6118-2014, empuxo ativo Coulomb, passivo "
             "Mazindrani (Rankine), FS global 1,50", "GEO5"],
            ["Solos", "γ, γsat, c, φ, ν e Eoed de cada camada; δ = 0 (parede lisa, como o Rankine do app); "
             "não coesivo (K0 = 1 − sen φ, como o app)", "seção 3"],
            ["Modulus Kh", "input by distribution: o kh de cada camada calculado pelo app (Schmitt) para a estaca "
             "da alternativa, atrás e na frente", "seção 3"],
            ["Parede (Geometry)", "RC rectangular wall com o mesmo EI por metro da estaca da alternativa: "
             f"t = (12·EI/E)^(1/3), E = {br(der['Ecs'], 0)} MPa", "seção 3"],
            ["Etapas", f"escavação de {br(_padrao(p, 'esc_passo'))} em {br(_padrao(p, 'esc_passo'))} m até H",
             "entrada"],
            ["Ficha (Sheeting Design)", "escavação final até H; Coeff. of reduction of passive pressure = 1/FS do "
             f"passivo = 1/{br(p['FS_passivo'])}; dados levados do Sheeting Check por Copy data / Paste data",
             "entrada"],
            ["Água", "NA atrás no zw; na frente, no fundo da escavação de cada etapa (se acima)", "seção 3"],
            ["Estabilidade global", "Slope Stability, Spencer, superfície circular e poligonal com otimização; estaca "
             "como anti-slide pile (cortante V e espaçamento da alternativa)", "regra do app"],
        ]

    def rodar(self, item, p, der, pasta, log):
        ident = item["alt"]["id"]
        dest = Path(pasta) / ident
        dest.mkdir(parents=True, exist_ok=True)
        res = _ler(dest / "resultados.json")
        if res and res.get("status") == "OK":
            log(f"    {ident}: já calculado")
            if "design" not in res:                  # resultado de versão sem o Sheeting Design: só ele
                self.progresso(f"{ident}: Sheeting Design (ficha)")
                try:
                    res["design"] = DS.rodar_design(res["caso"], dest, self.pasta_exe, p["FS_passivo"], log)
                except Exception as e:  # noqa: BLE001
                    res["design"] = {"erro": f"{type(e).__name__}: {e}"}
                (dest / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str),
                                                      encoding="utf-8")
        else:
            caso = caso_geo5(p, item, der)
            res = {"id": ident, "caso": caso, "status": "FALHOU"}
            t0 = time.time()
            try:
                self.progresso(f"{ident}: Sheeting Check (etapas)")
                res["sheeting"] = rodar_sheeting(caso, dest, self.pasta_exe, log)
                self.progresso(f"{ident}: Sheeting Design (ficha)")
                try:
                    res["design"] = DS.rodar_design(caso, dest, self.pasta_exe, p["FS_passivo"], log)
                except Exception as e:  # noqa: BLE001
                    res["design"] = {"erro": f"{type(e).__name__}: {e}"}
                self.progresso(f"{ident}: Slope Stability (estabilidade global)")
                modelo = GC.modelo_global(p, caso, der)
                res["modelo_global"] = modelo
                res["global"] = rodar_talude(modelo, dest, self.pasta_exe, log)
                res["status"] = "OK"
            except Exception as e:  # noqa: BLE001
                res["erro"] = f"{type(e).__name__}: {e}"
                res["traceback"] = traceback.format_exc()[-3000:]
            (dest / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str),
                                                  encoding="utf-8")
            log(f"    {ident}: {res['status']} em {time.time() - t0:.0f} s")
            if res["status"] != "OK":
                log("    " + res["erro"][:300])
                return [None]
        n = normalizar(res, p)
        n.update({"id": ident, "variante": "", "principal": True})
        return [n]
