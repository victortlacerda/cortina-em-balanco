"""Cálculo manual de uma alternativa de cortina de estacas EM BALANÇO (sem tirantes).

Método completo da cortina em balanço (Bowles, 1997, cap. 13; USS Steel Sheet Piling Design Manual, 1984;
Padfield e Mair, 1984), com N camadas e água, sem o acréscimo empírico de 20 % do método simplificado de Blum:
1. empuxos de Rankine com coesão, peso submerso abaixo do NA:
       atrás (ativo)    σ'a = Ka (q + σ'v) − 2c'√Ka ≥ σ'a,min (campo sigma_a_min × (q + σ'v); 0,20 como no GEO5)
         atrás (passivo)  σ'p = Kp (q + σ'v) + 2c'√Kp
       frente (passivo) σ'p = Kp σ'v,f + 2c'√Kp                frente (ativo)   σ'a = Ka σ'v,f − 2c'√Ka ≥ 0
   (σ'v,f = tensão vertical efetiva no lado escavado, contada a partir do fundo) e a água líquida u_atrás − u_frente;
2. a estaca gira em torno de um ponto O (profundidade z_O) abaixo do fundo: acima de O a cortina vai para a
   escavação (ativo atrás, passivo / FS na frente); abaixo de O vai contra o solo contido (passivo / FS atrás,
   ativo na frente, o "contra-empuxo");
       p₁(z) = σ'a,atrás + u − σ'p,frente / FS          (0 ≤ z ≤ z_O)
       p₂(z) = σ'p,atrás / FS − σ'a,frente + u          (z_O < z ≤ H + D)
3. para cada ficha D (passo 0,01 m) acha z_O pelo equilíbrio de forças, ∫p dz = 0, e confere os momentos em torno
   da ponta, ∫p·(H + D − z) dz ≤ 0; a ficha mínima é a menor D que fecha os dois equilíbrios;
4. momento máximo no ponto de cortante nulo (acima de O), M = ∫∫p₁ dz dz, por metro de cortina;
5. deslocamento e momento também pelo método da viga sobre apoio elástico (viga.py) e armadura (armadura.py).
Unidades kN, m, kPa; z positivo para baixo a partir do topo; p > 0 empurra a cortina para a escavação.
"""
from __future__ import annotations

import math

import numpy as np

from . import armadura as ARM
from .perfil import DZ


def arred(x, passo):
    return math.ceil(x / passo - 1e-9) * passo


def arred_baixo(x, passo):
    return math.floor(x / passo + 1e-9) * passo


DESCARTE = {"motivo": None}


def _descarte(motivo):
    """Guarda por que a última alternativa não fechou (contagem da triagem) e devolve None."""
    DESCARTE["motivo"] = motivo
    return None


def pressoes(perfil, zmax):
    """Arrays em z (passo DZ) com σ'a atrás, σ'p atrás, σ'p frente, σ'a frente e água líquida."""
    zs = np.round(np.arange(0.0, zmax + DZ / 2, DZ), 6)
    n = len(zs)
    sa_b, sp_b, sp_f, sa_f, uw = (np.zeros(n) for _ in range(5))
    sv, svf = 0.0, 0.0
    H = perfil.H
    for i, z in enumerate(zs):
        m = perfil.mat(z + 1e-9)
        ka, kp = perfil.K(m["phi"])
        c = m["c"]
        ka_t = perfil.Ka_atras(m["phi"])       # terreno inclinado atrás: Rankine com ω equivalente
        sa_b[i] = perfil.ativo(ka_t, perfil.q + sv, c)
        sp_b[i] = kp * (perfil.q + sv) + 2 * c * math.sqrt(kp)
        if z >= H - 1e-9:
            sp_f[i] = kp * svf + 2 * c * math.sqrt(kp)
            sa_f[i] = max(ka * svf - 2 * c * math.sqrt(ka), 0.0)
        uw[i] = perfil.u_atras(z) - perfil.u_frente(z)
        sv += perfil.gam(z + DZ / 2) * DZ
        if z >= H - 1e-9:
            svf += perfil.gam(z + DZ / 2, "frente") * DZ
    return {"z": zs, "sa_b": sa_b, "sp_b": sp_b, "sp_f": sp_f, "sa_f": sa_f, "uw": uw}


def _cum(f):
    """Integral acumulada pelos trapézios: c[k] = ∫ de z0 a z_k."""
    c = np.zeros(len(f))
    c[1:] = np.cumsum((f[1:] + f[:-1]) / 2 * DZ)
    return c


def ficha_balanco(perfil, fs_p, ficha_max):
    """Ficha mínima pelo método completo. Devolve dict com D_min, z_O, momento máximo e os diagramas, ou None."""
    H = perfil.H
    t = pressoes(perfil, H + ficha_max + 0.5)
    z = t["z"]
    p1 = t["sa_b"] + t["uw"] - t["sp_f"] / fs_p
    p2 = t["sp_b"] / fs_p - t["sa_f"] + t["uw"]
    F1, F2 = _cum(p1), _cum(p2)
    G1, G2 = _cum(p1 * z), _cum(p2 * z)
    iH = int(round(H / DZ))
    sol = None
    for it in range(iH + 1, len(z)):
        zt = z[it]
        # força: F(k) = F1[k] + F2[it] − F2[k], decrescente em k; precisa F(it) ≤ 0 (passivo da frente basta)
        if F1[it] > 0:
            continue
        ks = np.arange(iH, it + 1)
        Fk = F1[ks] + F2[it] - F2[ks]
        j = int(np.argmax(Fk <= 0))
        k = ks[j]
        if k > iH and Fk[j] < 0:            # interpola entre k−1 e k
            f0, f1 = Fk[j - 1], Fk[j]
            k_f = (k - 1) + f0 / (f0 - f1)
        else:
            k_f = float(k)
        kk = int(round(k_f))
        Mt = (zt * F1[kk] - G1[kk]) + (zt * (F2[it] - F2[kk]) - (G2[it] - G2[kk]))   # momento em torno da ponta
        if Mt <= 0:
            sol = (it, kk)
            break
    if sol is None:
        return None
    it, kk = sol
    p = np.where(np.arange(len(z)) <= kk, p1, p2)[: it + 1]
    zz = z[: it + 1]
    V = _cum(p)
    M = _cum(V)
    i_m = int(np.argmax(np.abs(M[: kk + 1])))
    R = float(F2[it] - F2[kk])                      # contra-empuxo resultante abaixo de O
    Pa = float(_cum(t["sa_b"] + t["uw"])[iH])     # empuxo ativo + água até o fundo
    # passo de 0,05 m nos diagramas (memória e croquis)
    sel = np.arange(0, it + 1, 5)
    return {"Dmin": round(float(z[it] - H), 2), "z_O": round(float(z[kk]), 2), "zO_H": round(float(z[kk] - H), 2),
            "M_max": round(float(abs(M[i_m])), 2), "z_M_max": round(float(z[i_m]), 2),
            "V_max": round(float(np.max(np.abs(V))), 2), "R_contra": round(R, 2), "Pa_H": round(Pa, 2),
            "Ma_ponta": round(float(z[it] * F1[kk] - G1[kk]), 2),
            "diag": {"z": [round(float(x), 3) for x in zz[sel]], "p": [round(float(x), 2) for x in p[sel]],
                     "V": [round(float(x), 2) for x in V[sel]], "M": [round(float(x), 2) for x in M[sel]],
                     "sa_b": [round(float(x), 2) for x in t["sa_b"][: it + 1][sel]],
                     "sp_f": [round(float(x), 2) for x in t["sp_f"][: it + 1][sel]],
                     "sp_b": [round(float(x), 2) for x in t["sp_b"][: it + 1][sel]],
                     "sa_f": [round(float(x), 2) for x in t["sa_f"][: it + 1][sel]],
                     "uw": [round(float(x), 2) for x in t["uw"][: it + 1][sel]]}}


def avaliar(perfil, alt, par):
    """Dimensiona uma alternativa. alt: D, s, folga_ficha, viga_topo (e M_prog, momento do programa por estaca,
    na correção). Devolve dict ou None se não fecha."""
    from . import viga as V
    from .entrada import props_estaca
    H = perfil.H
    D_est, s = alt["D"], alt["s"]
    if s < D_est - 1e-9:
        return _descarte("espaçamento menor que o diâmetro")
    if s - D_est > par["vao_livre_max"] + 1e-9:
        return _descarte("vão livre entre estacas maior que o máximo")
    cache = perfil.__dict__.setdefault("_cache", {})
    if "ficha" not in cache:
        cache["ficha"] = ficha_balanco(perfil, par["FS_passivo"], par["ficha_max"])
    f = cache["ficha"]
    if f is None:
        return _descarte("ficha não fecha (equilíbrio da cortina em balanço até a ficha máxima)")
    Dmin = f["Dmin"]
    if alt.get("ficha_fixa"):          # solução única com a ficha informada pelo usuário: não arredonda nem descarta
        D = float(alt["ficha_fixa"])
    else:
        D = arred(max(Dmin, par["ficha_min"]) + alt["folga_ficha"], par["passo_ficha"])
        if D > par["ficha_max"] + 1e-9:
            return _descarte("ficha acima da máxima")
    der = par["derivados"]
    chave_e = (D_est, s)
    if chave_e not in cache:
        cache[chave_e] = props_estaca(par["projeto"], D_est, s, der["camadas"], par["Ecs"])
    est = cache[chave_e]
    r = {"H": H, "D": D, "Dmin": Dmin, "ok": True, "motivos": [], "estaca": est, "viga_topo": int(alt["viga_topo"]),
         "z_O": f["z_O"], "zO_H": f["zO_H"], "M_max_m": f["M_max"], "z_M_max": f["z_M_max"], "V_max_m": f["V_max"],
         "R_contra": f["R_contra"], "Pa_H": f["Pa_H"], "Ma_ponta": f["Ma_ponta"], "FS_p": par["FS_passivo"],
         "diag": f["diag"], "linhas": []}
    r["M_manual"] = round(f["M_max"] * s, 1)                 # por estaca
    chave_v = ("viga", D_est, s, D, r["viga_topo"])
    if chave_v not in cache:
        cache[chave_v] = V.calcular(perfil, r, alt, par)
    w = cache[chave_v]
    r["viga"] = w
    M_viga = w["M_max_estaca"] if w else 0.0
    M_prog = alt.get("M_prog") or 0.0
    Mk = max(r["M_manual"], M_viga, M_prog)
    r["M_k"] = round(Mk, 1)
    r["M_k_origem"] = ("programa de cálculo (correção)" if M_prog >= max(r["M_manual"], M_viga) and M_prog else
                       "método da viga sobre apoio elástico" if M_viga > r["M_manual"] else "cálculo manual (método completo)")
    Md = par["gamma_f"] * Mk
    arm = ARM.dimensionar(D_est, Md, par)
    if arm.get("descarte"):
        return _descarte(arm["descarte"])
    r["armadura"] = arm
    r["M_Rd"] = arm["M_Rd"]
    m_ficha = D / Dmin if Dmin > 0 else 2.0
    m_mom = arm["M_Rd"] / Md if Md > 0 else 2.0
    m_desl = None
    crit = par.get("delta_H_max_pct")
    if w and crit:
        m_desl = crit / w["delta_H_pct"] if w["delta_H_pct"] > 0 else 2.0
    r["margens"] = {"ficha": round(m_ficha, 3), "momento": round(m_mom, 3),
                    "deslocamento": round(m_desl, 3) if m_desl is not None else None}
    ms = [m_ficha, m_mom] + ([m_desl] if m_desl is not None else [])
    r["robustez"] = round(min(min(ms), 2.0) + 0.1 * alt["folga_ficha"], 3)
    r["custo"] = custo(r, alt, par)
    if D < Dmin - 1e-9:
        r["ok"] = False
        r["motivos"].append(f"ficha informada {D:.2f} m menor que a mínima do método completo {Dmin:.2f} m".replace(".", ","))
    return r


def composicao(r, alt, par):
    """Custo por metro de cortina: [item, quantidade, unidade, preço unitário (R$), subtotal (R$/m)]."""
    P = par["precos"]
    De, s = alt["D"], alt["s"]
    L = r["H"] + r["D"]
    vol = math.pi * De ** 2 / 4 * L / s
    arm = r["armadura"]
    kg = arm["kg_m"] * L / s
    b2 = lambda x, k=2: f"{x:.{k}f}".replace(".", ",")  # noqa: E731
    itens = [
        [f"Estacão D = {b2(De * 100, 0)} cm a cada {b2(s)} m, L = H + ficha = {b2(L)} m (perfuração e concreto)",
         vol, "m³", P["estaca_m3"]],
        [f"Armadura longitudinal {arm['n']} φ {b2(arm['phi'], 1)} mm em todo o comprimento ({b2(arm['kg_m'], 1)} kg/m de estaca)",
         kg, "kg", P["aco_kg"]],
    ]
    if r.get("viga_topo"):
        itens.append([f"Viga de coroamento {b2(par['b_viga'])} × {b2(par['h_viga'])} m", par["b_viga"] * par["h_viga"],
                      "m³", P.get("viga_topo_m3", 0.0)])
    return [it + [it[1] * it[3]] for it in itens]


def custo(r, alt, par):
    comp = composicao(r, alt, par)
    sub = [c[4] for c in comp]
    return {"estaca": round(sub[0]), "armadura": round(sub[1]), "viga_topo": round(sum(sub[2:])), "total": round(sum(sub))}
