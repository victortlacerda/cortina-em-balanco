"""Armadura longitudinal da estaca (seção circular) à flexão simples no ELU, NBR 6118.

- Concreto: diagrama parábola-retângulo (NBR 6118, 8.2.10.1), σc = 0,85·fcd·[1 − (1 − εc/εc2)²] para
  εc < εc2 = 2 ‰ e 0,85·fcd até εcu = 3,5 ‰ (concretos até C50); sem tração.
- Aço: elastoplástico perfeito, σs = Es·εs limitado a ±fyd; alongamento máximo 10 ‰.
- Seção plana; domínios 2 (aço a 10 ‰), 3 e 4 (concreto a 3,5 ‰). n barras iguais, igualmente espaçadas no
  círculo de raio r_s = D/2 − cobrimento − φ_t − φ_l/2. Força normal nula (o peso da estaca é desprezado, a favor
  da segurança na flexão).
- Integração numérica do concreto em 200 faixas; linha neutra pelo equilíbrio de forças (bisseção).
O número de barras é o menor n ≥ n_mín com M_Rd(n) ≥ M_d e n·A_barra ≥ ρ_mín·A_c; a taxa precisa ficar ≤ ρ_máx e
as barras precisam caber (espaçamento livre ≥ máx(20 mm; φ_l; 1,2·d_agr), NBR 6118, 18.4.2.2).
Unidades: kN, m, kPa (entradas em MPa e mm são convertidas).
"""
from __future__ import annotations

import math

import numpy as np

EPS_C2, EPS_CU, EPS_SU = 0.002, 0.0035, 0.010
_CACHE = {}


def _sigma_c(eps, fcd):
    e = np.clip(eps, 0.0, None)
    return np.where(e < EPS_C2, 0.85 * fcd * (1 - (1 - e / EPS_C2) ** 2), 0.85 * fcd)


def momento_resistente(D, n, phi_mm, par):
    """M_Rd (kN·m) de uma seção circular de diâmetro D com n barras de φ (mm). Devolve dict."""
    chave = (round(D, 4), n, phi_mm, par["cobrimento"], par["phi_estribo"], round(par["fcd"], 4), round(par["fyd"], 3),
             par["Es"])
    if chave in _CACHE:
        return _CACHE[chave]
    R = D / 2
    rs = R - par["cobrimento"] - par["phi_estribo"] / 1000 - phi_mm / 2000
    fcd, fyd, Es = par["fcd"] * 1000, par["fyd"] * 1000, par["Es"] * 1000      # kPa
    Ab = math.pi * (phi_mm / 1000) ** 2 / 4
    th = 2 * math.pi * (np.arange(n) + 0.5) / n
    yb = rs * np.cos(th)                          # + para a borda comprimida
    db = R - yb                                   # profundidade de cada barra a partir da borda comprimida
    dmax = float(db.max())
    nf = 200
    dy = D / nf
    yc = R - (np.arange(nf) + 0.5) * dy           # centro de cada faixa
    bc = 2 * np.sqrt(np.clip(R ** 2 - yc ** 2, 0, None))
    dc = R - yc

    def estado(x):
        if EPS_CU * (dmax - x) / x > EPS_SU:          # domínio 2: aço mais tracionado a 10 ‰
            k = EPS_SU / (dmax - x)
        else:                                          # domínios 3 e 4: concreto a 3,5 ‰
            k = EPS_CU / x
        ec = k * (x - dc)
        sc = _sigma_c(ec, fcd)
        es = k * (x - db)
        ss = np.clip(Es * es, -fyd, fyd)
        N = float(np.sum(sc * bc * dy) + np.sum(ss * Ab))
        M = float(np.sum(sc * bc * dy * yc) + np.sum(ss * Ab * yb))
        return N, M, k, float(es.min())

    lo, hi = 1e-4, D
    for _ in range(60):
        x = (lo + hi) / 2
        N = estado(x)[0]
        if N > 0:
            hi = x
        else:
            lo = x
    x = (lo + hi) / 2
    N, M, k, es_min = estado(x)
    dom = "2" if EPS_CU * (dmax - x) / x > EPS_SU else ("3" if -es_min >= fyd / Es else "4")
    out = {"M_Rd": round(M, 1), "x": round(x, 4), "x_D": round(x / D, 3), "dominio": dom, "r_s": round(rs, 4),
           "eps_s": round(-es_min * 1000, 2), "eps_c": round(k * x * 1000, 2)}
    _CACHE[chave] = out
    return out


def dimensionar(D, Md, par):
    """Menor número de barras que atende M_d, a taxa mínima, a taxa máxima e o espaçamento. Devolve dict."""
    phi = par["phi_long"]
    Ab = math.pi * phi ** 2 / 4 / 100                  # cm²
    Ac = math.pi * D ** 2 / 4 * 1e4                    # cm²
    rs = D / 2 - par["cobrimento"] - par["phi_estribo"] / 1000 - phi / 2000
    if rs <= 0:
        return {"descarte": "estaca pequena demais para o cobrimento e as barras"}
    n_rho = math.ceil(par["rho_min"] / 100 * Ac / Ab - 1e-9)
    n0 = max(par["n_barras_min"], n_rho)
    s_min = max(20.0, phi, 1.2 * par["d_agregado"])
    n_cabe = int(math.floor(2 * math.pi * rs * 1000 / (s_min + phi) + 1e-9))
    n_rhomax = int(math.floor(par["rho_max"] / 100 * Ac / Ab + 1e-9))
    n_lim = min(n_cabe, n_rhomax)
    tabela = []
    n_flex = None
    for n in range(par["n_barras_min"], max(n_lim, par["n_barras_min"]) + 1):
        mr = momento_resistente(D, n, phi, par)
        tabela.append((n, mr["M_Rd"]))
        if mr["M_Rd"] >= Md - 1e-9:
            n_flex = n
            break
    if n_flex is None:
        if n_cabe < n_rhomax:
            return {"descarte": "barras não cabem na estaca (espaçamento livre mínimo)"}
        return {"descarte": "armadura acima da taxa máxima"}
    n = max(n0, n_flex)
    if n > n_lim:
        return {"descarte": "barras não cabem na estaca (espaçamento livre mínimo)" if n > n_cabe
                else "armadura acima da taxa máxima"}
    mr = momento_resistente(D, n, phi, par)
    As = n * Ab
    livre = 2 * math.pi * rs * 1000 / n - phi
    return {"n": n, "phi": phi, "As_cm2": round(As, 2), "Ac_cm2": round(Ac, 1), "rho_pct": round(As / Ac * 100, 3),
            "n_flexao": n_flex, "n_rho_min": n_rho, "n_min": par["n_barras_min"], "n_cabe": n_cabe,
            "n_rho_max": n_rhomax, "M_d": round(Md, 1), "M_Rd": mr["M_Rd"], "x": mr["x"], "x_D": mr["x_D"],
            "dominio": mr["dominio"], "r_s": mr["r_s"], "eps_s": mr["eps_s"], "eps_c": mr["eps_c"],
            "s_livre_mm": round(livre, 1), "s_livre_min_mm": round(s_min, 1),
            "kg_m": round(As * 1e-4 * 7850, 2), "tabela_n": tabela[-3:]}
