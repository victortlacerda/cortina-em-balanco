"""Geração e escolha das alternativas de cortina em balanço (comum ao PLAXIS e ao Slide).

1. triagem(): todas as combinações das listas "Alternativas a estudar" (diâmetro, espaçamento, folga da ficha,
   viga), cada uma dimensionada à mão (manual.avaliar: ficha, momento, método da viga sobre apoio elástico, armadura e
   custo). Descarta as que não fecham (ficha acima da máxima, armadura que não cabe, s < D...).
2. deslocamento(): o método da viga sobre apoio elástico já é calculado em manual.avaliar; aqui só é copiada para o item.
3. selecionar(): fronteira de Pareto custo × robustez; leva ao programa a mais barata, a mais robusta, a melhor
   de cada diâmetro e outras espalhadas na fronteira.
4. corrigir(): versões das reprovadas no programa, com acréscimos calculados.
5. ranking(): mais econômica, equilibrada e mais conservadora entre as aprovadas.
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import re

from . import manual as M
from .entrada import CHAVES_VARIAR


def ident(alt):
    d = {k: alt.get(k) for k in CHAVES_VARIAR}
    if alt.get("ficha_fixa"):
        d["ficha_fixa"] = alt["ficha_fixa"]
    if alt.get("M_prog"):
        d["M_prog"] = round(alt["M_prog"], 1)
    txt = json.dumps(d, sort_keys=True)
    return f"alt_D{int(round(alt['D'] * 100))}_{hashlib.md5(txt.encode()).hexdigest()[:6]}"


def descrever(alt, r):
    a = r["armadura"]
    vt = "com viga de coroamento" if alt.get("viga_topo") else "sem viga de coroamento"
    txt = (f"{vt}, D = {alt['D']:.2f} m a cada {alt['s']:.2f} m, ficha {r['D']:.1f} m (L = {r['H'] + r['D']:.1f} m), "
           f"{a['n']} φ {a['phi']:g} mm (ρ = {a['rho_pct']:.2f} %)")
    return re.sub(r"(\d)\.(\d)", r"\1,\2", txt)


ESTATISTICA_TRIAGEM = {}


def triagem(perfil, grade, par, log=print):
    saida, total = [], 0
    descartes = {}
    for valores in itertools.product(*[grade[k] for k in CHAVES_VARIAR]):
        alt = dict(zip(CHAVES_VARIAR, valores))
        alt.update({k: v[0] for k, v in grade.items() if k not in CHAVES_VARIAR and v and v[0]})
        alt["viga_topo"] = int(alt["viga_topo"])
        total += 1
        M.DESCARTE["motivo"] = None
        r = M.avaliar(perfil, alt, par)
        if r is None:
            mot = M.DESCARTE["motivo"] or "não fecha"
            descartes[mot] = descartes.get(mot, 0) + 1
            continue
        alt["id"] = ident(alt)
        saida.append({"alt": alt, "manual": r})
    ESTATISTICA_TRIAGEM.clear()
    ESTATISTICA_TRIAGEM.update({"total": total, "repetidas": 0, "descartes": descartes, "fecham": len(saida),
                                "sem_alerta": sum(1 for x in saida if x["manual"]["ok"]),
                                "listas": {k: list(grade[k]) for k in CHAVES_VARIAR}})
    log(f"Triagem: {total} combinações; {len(saida)} fecham no cálculo manual.")
    return saida, total


def deslocamento(itens, perfil=None, par=None, kh=None, log=print, **_):
    for x in itens:
        x["viga"] = x["manual"].get("viga")
    n = sum(1 for x in itens if x.get("viga"))
    log(f"Deslocamento pelo método da viga sobre apoio elástico: {n} alternativa(s).")


def pareto(itens):
    ordem = sorted(itens, key=lambda x: (x["manual"]["custo"]["total"], -x["manual"]["robustez"]))
    front, melhor = [], -1e9
    for x in ordem:
        if x["manual"]["robustez"] > melhor + 1e-9:
            front.append(x)
            melhor = x["manual"]["robustez"]
    return front


def _ok_viga(x, crit_delta):
    w = x.get("viga")
    return w is None or crit_delta is None or w["delta_H_pct"] <= crit_delta * 1.5


def n_pareto(itens, crit_delta=None):
    ok = [x for x in itens if x["manual"]["ok"] and _ok_viga(x, crit_delta)] or [x for x in itens if x["manual"]["ok"]]
    return len(pareto(ok))


def selecionar(itens, n_max, ja=(), assinatura=None, crit_delta=None):
    """assinatura(x): o que o programa enxerga (alternativas iguais para ele não rodam duas vezes)."""
    ok = [x for x in itens if x["manual"]["ok"] and x["alt"]["id"] not in ja and _ok_viga(x, crit_delta)]
    if not ok:
        ok = [x for x in itens if x["manual"]["ok"] and x["alt"]["id"] not in ja]
    if not ok:
        return []
    assinatura = assinatura or (lambda x: (x["alt"]["D"], x["alt"]["s"], x["manual"]["D"]))
    escolhidos = {}
    vistas = {assinatura(x) for x in itens if x["alt"]["id"] in ja}

    def pega(x):
        if not x or x["alt"]["id"] in escolhidos or len(escolhidos) >= n_max:
            return
        sig = assinatura(x)
        if sig in vistas:
            return
        vistas.add(sig)
        escolhidos[x["alt"]["id"]] = x

    front = pareto(ok)
    pega(front[0])
    pega(front[-1])
    # viga de coroamento comparada: pelo menos uma de cada caso vai para o programa
    grupos = sorted({x["alt"]["viga_topo"] for x in ok})
    if len(grupos) > 1:
        for g in grupos:
            f_g = pareto([x for x in ok if x["alt"]["viga_topo"] == g])
            if f_g:
                pega(min(f_g, key=lambda x: x["manual"]["custo"]["total"] / x["manual"]["robustez"]))
    for D in sorted({x["alt"]["D"] for x in ok}):
        f_n = pareto([x for x in ok if x["alt"]["D"] == D])
        if f_n:
            pega(f_n[0])
    resto = n_max - len(escolhidos)
    if resto >= len(front):
        for x in front:
            pega(x)
    elif resto > 0 and len(front) > 2:
        passo = max(len(front) / (resto + 1), 1)
        for k in range(1, resto + 1):
            pega(front[min(int(round(k * passo)), len(front) - 1)])
    for x in sorted(ok, key=lambda x: x["manual"]["custo"]["total"]):
        pega(x)
    return list(escolhidos.values())


def corrigir(item, motivos, perfil, par, razao_crit=None, M_prog=None):
    """Versões corrigidas de uma alternativa reprovada (para a rodada seguinte). Todo acréscimo é calculado:
    - FS: r = FS_mín / FS → ficha × r (folga da ficha = D·(r − 1), arredondada para cima no passo da ficha);
    - deslocamento: r = δ / δ_máx → D × r^(1/4) (EI ∝ D⁴), s / r (EI por metro ∝ 1/s) e ficha × r, D arredondado
      para cima e s para baixo no passo de D e s (só valem s ≥ D e o vão livre máximo);
    - momento acima do resistente: a armadura é redimensionada com o momento do programa (M_prog, por estaca)."""
    alt = item["alt"]
    novas = []
    pf, ps = par["passo_ficha"], par["passo_D_s"]
    D_f = item["manual"]["D"]

    def tenta(motivo_txt, **mud):
        a = {k: alt[k] for k in CHAVES_VARIAR}
        if alt.get("M_prog"):
            a["M_prog"] = alt["M_prog"]
        a.update(mud)
        a["D"], a["s"] = round(a["D"], 3), round(a["s"], 3)
        r = M.avaliar(perfil, a, par)
        if r is not None:
            a["id"] = ident(a)
            a["origem"] = f"correção de {alt['id']} ({motivo_txt})"
            novas.append({"alt": a, "manual": r})

    r = razao_crit.get("FS") if razao_crit else None
    if "FS" in motivos and r and r > 1:
        tenta(f"FS: ficha × {r:.3f}".replace(".", ","),
              folga_ficha=alt["folga_ficha"] + M.arred(D_f * (r - 1), pf))
    r = razao_crit.get("deslocamento") if razao_crit else None
    if "deslocamento" in motivos and r and r > 1:
        tenta(f"deslocamento: D × {r:.3f}^(1/4)".replace(".", ","), D=M.arred(alt["D"] * r ** 0.25, ps))
        tenta(f"deslocamento: s / {r:.3f}".replace(".", ","), s=max(M.arred_baixo(alt["s"] / r, ps), alt["D"]))
        tenta(f"deslocamento: ficha × {r:.3f}".replace(".", ","),
              folga_ficha=alt["folga_ficha"] + M.arred(D_f * (r - 1), pf))
    if "momento" in motivos and M_prog:
        tenta(f"momento: armadura para M = {M_prog:.0f} kN·m do programa", M_prog=round(M_prog, 1))
    if "recalque" in motivos and razao_crit and razao_crit.get("recalque", 0) > 1:
        r = razao_crit["recalque"]
        tenta(f"recalque: D × {r:.3f}^(1/4)".replace(".", ","), D=M.arred(alt["D"] * r ** 0.25, ps))
    return novas


def _aprovadas_distintas(linhas):
    vistas = {}
    for x in sorted((x for x in linhas if x.get("aprovado")), key=lambda x: (-(x["margem_min"] or 0), x["custo"])):
        vistas.setdefault(x.get("assinatura") or x["id_alt"], x)
    return list(vistas.values())


def _nota(ap):
    c0, c1 = min(x["custo"] for x in ap), max(x["custo"] for x in ap)
    m0, m1 = min(x["margem_min"] or 0 for x in ap), max(x["margem_min"] or 0 for x in ap)

    def nota(x):
        dc = (x["custo"] - c0) / (c1 - c0) if c1 > c0 else 0
        dm = (m1 - (x["margem_min"] or 0)) / (m1 - m0) if m1 > m0 else 0
        return math.hypot(dc, dm)
    return nota


def ranking(linhas):
    """Três escolhas, sempre alternativas DIFERENTES quando há aprovadas suficientes: mais econômica (menor custo),
    mais conservadora (maior margem, fora a econômica) e equilibrada (mais perto do ponto ideal custo × margem)."""
    ap = _aprovadas_distintas(linhas)
    if not ap:
        return {}
    nota = _nota(ap)
    econ = min(ap, key=lambda x: x["custo"])
    out = {"mais_economica": econ}
    resto = [x for x in ap if x is not econ]
    if resto:
        out["mais_conservadora"] = max(resto, key=lambda x: (x["margem_min"] or 0, -x["custo"]))
        resto = [x for x in resto if x is not out["mais_conservadora"]]
    if resto:
        out["equilibrada"] = min(resto, key=nota)
    return out


def ranking_completo(linhas, familia=None, n_extra=3):
    esc = ranking(linhas)
    ap = _aprovadas_distintas(linhas)
    usados = {v["id_alt"] for v in esc.values()}
    extras = {}
    if ap:
        nota = _nota(ap)
        ordens = {"mais_economica": sorted(ap, key=lambda x: x["custo"]),
                  "mais_conservadora": sorted(ap, key=lambda x: (-(x["margem_min"] or 0), x["custo"])),
                  "equilibrada": sorted(ap, key=nota)}
        for tipo in ("mais_economica", "equilibrada", "mais_conservadora"):
            lst = [x for x in ordens[tipo] if x["id_alt"] not in usados][:n_extra]
            usados |= {x["id_alt"] for x in lst}
            extras[tipo] = [x["id_alt"] for x in lst]
    familias = {}
    if familia:
        rot = {x["id_alt"]: familia(x["id_alt"]) for x in linhas}
        for f in sorted({r for r in rot.values() if r}):
            ap_f = [x for x in ap if rot.get(x["id_alt"]) == f]
            if ap_f:
                familias[f] = {"id": min(ap_f, key=_nota(ap_f))["id_alt"], "aprovada": True}
            else:
                todas = [x for x in linhas if rot.get(x["id_alt"]) == f]
                if todas:
                    familias[f] = {"id": max(todas, key=lambda x: (x["margem_min"] or 0, -x["custo"]))["id_alt"],
                                   "aprovada": False}
    return {k: v["id_alt"] for k, v in esc.items()}, extras, familias


def gravar_csv(caminho, linhas, campos):
    with open(caminho, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=campos, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for x in linhas:
            w.writerow({k: (f"{v:.3f}".replace(".", ",") if isinstance(v, float) else v) for k, v in x.items()})


def linha_triagem(item):
    a, r = item["alt"], item["manual"]
    w = item.get("viga") or {}
    ar = r["armadura"]
    d = {k: a.get(k) for k in CHAVES_VARIAR}
    d.update({"id": a["id"], "ficha": r["D"], "Dmin": r["Dmin"], "z_O": r["z_O"], "M_manual": r["M_manual"],
              "M_viga": w.get("M_max_estaca"), "M_k": r["M_k"], "barras": f"{ar['n']} φ {ar['phi']:g}",
              "rho_pct": ar["rho_pct"], "M_Rd": ar["M_Rd"], "u_max_mm": w.get("u_max_mm"),
              "delta_H_pct": w.get("delta_H_pct"), "robustez": r["robustez"], "custo": r["custo"]["total"],
              "alerta": "; ".join(r["motivos"]), "descricao": descrever(a, r)})
    return d


CAMPOS_TRIAGEM = ["id"] + CHAVES_VARIAR + ["ficha", "Dmin", "z_O", "M_manual", "M_viga", "M_k", "barras", "rho_pct",
                                           "M_Rd", "u_max_mm", "delta_H_pct", "robustez", "custo", "alerta", "descricao"]
