"""Gráficos de esforços, empuxos e sensibilidade da cortina em balanço (memória e tela de resultados).

    empuxos(item, p, arquivo)                    empuxos de Rankine dos dois lados e resultantes acumuladas
    esforcos_estaca(item, p, curvas_prog, arq)   forças em UMA estaca: horizontal (cortante), momento × M_Rd, normal
    viga_completa(item, curvas_prog, arq)        deslocamento, momento, cortante e pressões do solo (por metro)
    sensibilidade_triagem(itens, pasta)          custo, δ/H, momento e margem × D, s e folga (todas as que fecham)
    sensibilidade_programa(analisadas, por_id, p, arq)   FS, δ/H e M_d/M_Rd × parâmetro (calculadas no programa)

Todos devolvem o caminho do PNG (ou None quando faltam dados) e não inventam números: usam o cálculo manual,
o método da viga sobre apoio elástico e o que o programa devolveu.
"""
from __future__ import annotations

from pathlib import Path

from . import estilo_fig as EF

CINZA = "#555555"


def br(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


def _sinal(vals):
    """+1 ou −1 para desenhar o maior valor absoluto positivo."""
    vals = [v for v in vals if v is not None]
    return 1 if not vals or max(vals) >= -min(vals) else -1


def _fundo(ax, H, zO=None):
    ax.axhline(H, color=CINZA, ls="--", lw=0.8)
    if zO:
        ax.axhline(zO, color=EF.VERDE, ls=":", lw=0.9)
    ax.axvline(0, color="k", lw=0.6)
    ax.grid(alpha=0.3)


def _salvar(fig, arquivo):
    import matplotlib.pyplot as plt
    Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
    EF.escrever_maximos(fig)
    fig.tight_layout()
    EF.legenda_embaixo(fig)
    fig.savefig(arquivo, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(arquivo)


def _cum(z, f):
    out, s = [0.0], 0.0
    for i in range(1, len(z)):
        s += (f[i] + f[i - 1]) / 2 * (z[i] - z[i - 1])
        out.append(s)
    return out


# ------------------------------------------------------------------ empuxos
def empuxos(item, p, arquivo):
    """Empuxos de Rankine (sem FS) atrás e na frente, água, e as resultantes acumuladas do topo até z."""
    r = item["manual"]
    g = r.get("diag")
    if not g:
        return None
    plt = EF.plt()
    z, H = g["z"], r["H"]
    fs = r["FS_p"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 6.2), sharey=True)
    a1.plot(g["sa_b"], z, color=EF.VERMELHO, lw=1.6, label="ativo atrás σ'a (com o mínimo)")
    a1.plot(g["sp_b"], z, color=EF.VERMELHO, lw=1.0, ls=":", label="passivo atrás σ'p (atua abaixo de O)")
    a1.plot([-x for x in g["sp_f"]], z, color=EF.VERDE, lw=1.6, label="passivo na frente σ'p (sem FS)")
    a1.plot([-x / fs for x in g["sp_f"]], z, color=EF.VERDE, lw=1.0, ls="--", label=f"passivo na frente / FS_p = {br(fs, 2)}")
    a1.plot([-x for x in g["sa_f"]], z, color=EF.VERDE, lw=1.0, ls=":", label="ativo na frente σ'a (atua abaixo de O)")
    if any(abs(x) > 1e-6 for x in g["uw"]):
        a1.plot(g["uw"], z, color=EF.AZUL, lw=1.2, ls="-.", label="água líquida Δu = u atrás − u frente")
    a1.set_xlabel("pressão horizontal (kPa): + atrás (empurra), − na frente (resiste)")
    a1.legend(fontsize=7.5, loc="best")
    # resultantes acumuladas (kN/m)
    Ea = _cum(z, [a + u for a, u in zip(g["sa_b"], g["uw"])])
    Ep = _cum(z, [x / fs for x in g["sp_f"]])
    a2.plot(Ea, z, color=EF.VERMELHO, lw=1.6, label="ativo atrás + água, ∫(σ'a + Δu) dz")
    a2.plot(Ep, z, color=EF.VERDE, lw=1.6, label="passivo na frente / FS_p, ∫ σ'p/FS_p dz")
    iH = min(range(len(z)), key=lambda k: abs(z[k] - H))
    a2.plot(Ea[iH], H, "o", color=EF.VERMELHO)
    a2.text(Ea[iH], H, f"  P_a(H) = {br(Ea[iH], 1)} kN/m", fontsize=8, va="bottom")
    a2.set_xlabel("resultante acumulada do topo até z (kN/m)")
    a2.legend(fontsize=7.5, loc="lower left")
    for a in (a1, a2):
        _fundo(a, H, r["z_O"])
    a1.invert_yaxis()
    a1.set_ylabel("profundidade (m)")
    fig.suptitle(f"Empuxos de Rankine dos dois lados, por metro de cortina (até a ficha mínima "
                 f"{br(r['Dmin'], 2)} m; O a {br(r['z_O'], 2)} m)", fontsize=10, x=0.02, ha="left")
    return _salvar(fig, arquivo)


# ------------------------------------------------------------------ forças numa estaca
def esforcos_estaca(item, p, curvas_prog, arquivo):
    """Forças em uma estaca (valores por metro × s): horizontal (cortante), momento com ±M_Rd/γf e normal.
    curvas_prog: [(rótulo, curva do programa com z, M, Q, N)]."""
    alt, r = item["alt"], item["manual"]
    w = item.get("viga") or r.get("viga") or {}
    g = r.get("diag")
    s, De, H = alt["s"], alt["D"], r["H"]
    L = H + r["D"]
    plt = EF.plt()
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(12, 6.4), sharey=True)
    series = []
    if g:
        sg = _sinal(g["M"])
        series.append(("método completo (manual)", g["z"], [sg * v * s for v in g["V"]], [sg * m * s for m in g["M"]],
                       "k", "--"))
    if w:
        sg = _sinal(w["M"])
        series.append(("método da viga sobre apoio elástico", w["z"], [sg * v * s for v in w["V"]], [sg * m * s for m in w["M"]],
                       EF.CORES[0], "-"))
    for k, (rot, c) in enumerate(curvas_prog):
        if c.get("M"):
            sg = _sinal(c["M"])
            Q = [sg * q * s for q in c["Q"]] if c.get("Q") else None
            series.append((rot, c["z"], Q, [sg * m * s for m in c["M"]], EF.CORES[(k + 1) % len(EF.CORES)], "-"))
    for k, (rot, z, V, M, cor, ls) in enumerate(series):
        if V:
            a1.plot(V, z, color=cor, ls=ls, lw=1.5, label=rot)
            EF.marcar_max(a1, V, z, "V_máx", "kN", cor=cor, k=k)
        a2.plot(M, z, color=cor, ls=ls, lw=1.5, label=rot)
        EF.marcar_max(a2, M, z, "M_máx", "kN·m", cor=cor, k=k)
    arm = r.get("armadura") or {}
    gf = p.get("gamma_f") or 1.0
    if arm.get("M_Rd"):
        lim = arm["M_Rd"] / gf
        for x in (lim, -lim):
            a2.axvline(x, color=EF.VERMELHO, lw=1.0, ls="-.")
        a2.text(lim, 0.02, f" M_Rd/γf = {br(lim, 0)}", color=EF.VERMELHO, fontsize=8,
                transform=a2.get_xaxis_transform(), rotation=90, va="bottom")
    # normal: compressão pelo peso próprio da estaca e da viga (não há tirante nem carga vertical aplicada)
    gc = p.get("gamma_concreto") or 25.0
    A = 3.141592653589793 * De ** 2 / 4
    Nv = p["b_viga"] * p["h_viga"] * gc * s if alt.get("viga_topo") else 0.0
    zz = [k * L / 50 for k in range(51)]
    a3.plot([Nv + gc * A * x for x in zz], zz, color="k", ls="--", lw=1.5,
            label="peso próprio da estaca" + (" + viga de coroamento" if Nv else ""))
    for k, (rot, c) in enumerate(curvas_prog):
        if c.get("N"):
            a3.plot([-n * s for n in c["N"]], c["z"], color=EF.CORES[(k + 1) % len(EF.CORES)], lw=1.5,
                    label=f"{rot} (N do Output × s; + compressão)")
            EF.marcar_max(a3, [-n * s for n in c["N"]], c["z"], "N_máx", "kN", cor=EF.CORES[(k + 1) % len(EF.CORES)])
    a1.set_xlabel("força horizontal (cortante) por estaca (kN)")
    a2.set_xlabel("momento fletor por estaca (kN·m)")
    a3.set_xlabel("força normal por estaca (kN): + compressão, − tração")
    for a in (a1, a2, a3):
        _fundo(a, H, r.get("z_O"))
        a.legend(fontsize=7.5, loc="lower left")
    a1.invert_yaxis()
    a1.set_ylabel("profundidade (m)")
    fig.suptitle(f"Forças em uma estaca D = {br(De, 2)} m (por metro × s = {br(s, 2)} m)", fontsize=10, x=0.02, ha="left")
    return _salvar(fig, arquivo)


# ------------------------------------------------------------------ método da viga sobre apoio elástico completa
def viga_completa(item, curvas_prog, arquivo):
    """Deslocamento, momento, cortante e pressões do solo, por metro de cortina."""
    r = item["manual"]
    w = item.get("viga") or r.get("viga")
    g = r.get("diag")
    if not w:
        return None
    plt = EF.plt()
    H = r["H"]
    fig, axs = plt.subplots(1, 4, figsize=(13, 6.4), sharey=True)
    a1, a2, a3, a4 = axs
    a1.plot(w["u_mm"], w["z"], color=EF.CORES[0], lw=1.6, label="método da viga sobre apoio elástico")
    sg = _sinal(w["M"])
    a2.plot([sg * m for m in w["M"]], w["z"], color=EF.CORES[0], lw=1.6, label="método da viga sobre apoio elástico")
    a3.plot([sg * v for v in w["V"]], w["z"], color=EF.CORES[0], lw=1.6, label="método da viga sobre apoio elástico")
    EF.marcar_max(a1, w["u_mm"], w["z"], "δ_máx", "mm", cor=EF.CORES[0])
    EF.marcar_max(a2, [sg * m for m in w["M"]], w["z"], "M_máx", "kN·m/m", cor=EF.CORES[0])
    EF.marcar_max(a3, [sg * v for v in w["V"]], w["z"], "V_máx", "kN/m", cor=EF.CORES[0])
    if g:
        sm = _sinal(g["M"])
        a2.plot([sm * m for m in g["M"]], g["z"], color="k", ls="--", lw=1.3, label="método completo")
        a3.plot([sm * v for v in g["V"]], g["z"], color="k", ls="--", lw=1.3, label="método completo")
        EF.marcar_max(a2, [sm * m for m in g["M"]], g["z"], "M_máx", "kN·m/m", cor="k", k=1)
        EF.marcar_max(a3, [sm * v for v in g["V"]], g["z"], "V_máx", "kN/m", cor="k", k=1)
    for k, (rot, c) in enumerate(curvas_prog):
        cor = EF.CORES[(k + 1) % len(EF.CORES)]
        a1.plot(c["u_mm"], c["z"], color=cor, lw=1.4, label=rot)
        EF.marcar_max(a1, c["u_mm"], c["z"], "δ_máx", "mm", cor=cor, k=k + 1)
        if c.get("M"):
            sp = _sinal(c["M"])
            a2.plot([sp * m for m in c["M"]], c["z"], color=cor, lw=1.4, label=rot)
            EF.marcar_max(a2, [sp * m for m in c["M"]], c["z"], "M_máx", "kN·m/m", cor=cor, k=k + 2)
            if c.get("Q"):
                a3.plot([sp * q for q in c["Q"]], c["z"], color=cor, lw=1.4, label=rot)
                EF.marcar_max(a3, [sp * q for q in c["Q"]], c["z"], "V_máx", "kN/m", cor=cor, k=k + 2)
    if w.get("p_atras"):
        a4.plot(w["p_atras"], w["z"], color=EF.VERMELHO, lw=1.5, label="solo atrás (método da viga sobre apoio elástico)")
        a4.plot([-x for x in w["p_frente"]], w["z"], color=EF.VERDE, lw=1.5, label="solo na frente (método da viga sobre apoio elástico)")
        if g:
            a4.plot(g["sa_b"], g["z"], color=EF.VERMELHO, lw=0.8, ls=":", label="limite ativo atrás")
            a4.plot([-x for x in g["sp_f"]], g["z"], color=EF.VERDE, lw=0.8, ls=":", label="limite passivo na frente")
    a1.set_xlabel("deslocamento horizontal (mm)\n+ para a escavação")
    a2.set_xlabel("momento (kN·m/m)")
    a3.set_xlabel("cortante (kN/m)")
    a4.set_xlabel("pressão efetiva do solo (kPa)\n+ atrás, − na frente")
    for a in axs:
        _fundo(a, H)
        a.legend(fontsize=7, loc="lower left")
    a1.invert_yaxis()
    a1.set_ylabel("profundidade (m)")
    fig.suptitle(f"Método da viga sobre apoio elástico (molas elastoplásticas): δ máx {br(w['u_max_mm'], 1)} mm (δ/H = {br(w['delta_H_pct'], 3)} %), "
                 f"M máx {br(w['M_max_m'], 1)} kN·m/m, V máx {br(w['V_max_m'], 1)} kN/m", fontsize=10, x=0.02, ha="left")
    return _salvar(fig, arquivo)


# ------------------------------------------------------------------ sensibilidade
def _margem_mom(r):
    a = r.get("armadura") or {}
    return a["M_d"] / a["M_Rd"] if a.get("M_Rd") else None


METRICAS_TRIAGEM = [
    ("custo (R$/m)", lambda x: x["manual"]["custo"]["total"]),
    ("δ/H pelo método da viga\nsobre apoio elástico (%)", lambda x: (x.get("viga") or {}).get("delta_H_pct")),
    ("momento M_k por estaca (kN·m)", lambda x: x["manual"]["M_k"]),
    ("armadura (kg por m de cortina)", lambda x: x["manual"]["armadura"]["kg_m"] / x["alt"]["s"]),
    ("M_d / M_Rd", lambda x: _margem_mom(x["manual"])),
    ("ficha adotada (m)", lambda x: x["manual"]["D"]),
]
ROT = {"D": "diâmetro da estaca D (m)", "s": "espaçamento entre eixos s (m)", "folga_ficha": "folga na ficha (m)"}


def _painel(axs, itens, px, serie, metricas, fixos):
    """Uma linha de gráficos: x = parâmetro px, uma curva para cada valor de 'serie'; os outros fixos."""
    vs = sorted({x["alt"][serie] for x in itens}) if serie else [None]
    for k, v in enumerate(vs):
        sel = [x for x in itens if (serie is None or x["alt"][serie] == v)
               and all(x["alt"][kk] == vv for kk, vv in fixos.items() if kk not in (px, serie))]
        sel.sort(key=lambda x: x["alt"][px])
        for a, (rot, f) in zip(axs, metricas):
            pts = [(x["alt"][px], f(x)) for x in sel if f(x) is not None]
            if pts:
                a.plot(*zip(*pts), marker=EF.MARCAS[k % 6], ms=4, lw=1.2, color=EF.CORES[k % len(EF.CORES)],
                       label=(f"{serie} = {br(v, 2)}" if serie else None))


def sensibilidade_triagem(itens, pasta, prefixo="triagem"):
    """Custo, δ/H, momento, armadura, M_d/M_Rd e ficha × D (uma curva por s), × s (uma por D) e × folga.
    Devolve [(arquivo, legenda)]."""
    itens = [x for x in itens if x.get("manual")]
    if not itens:
        return []
    plt = EF.plt()
    out = []
    viga0 = min({x["alt"]["viga_topo"] for x in itens})
    folga0 = min({x["alt"]["folga_ficha"] for x in itens})
    D0 = sorted({x["alt"]["D"] for x in itens})
    base = {"viga_topo": viga0, "folga_ficha": folga0}
    casos = [("D", "s"), ("s", "D")]
    if len({x["alt"]["folga_ficha"] for x in itens}) > 1:
        casos.append(("folga_ficha", "D"))
    for px, serie in casos:
        if len({x["alt"][px] for x in itens}) < 2:
            continue
        fixos = dict(base)
        if px == "folga_ficha":
            fixos["s"] = min({x["alt"]["s"] for x in itens if x["alt"]["D"] == D0[0]})
        fig, axs = plt.subplots(2, 3, figsize=(12, 7))
        axs = axs.ravel()
        _painel(axs, itens, px, serie, METRICAS_TRIAGEM, fixos)
        for a, (rot, _) in zip(axs, METRICAS_TRIAGEM):
            a.set_xlabel(ROT[px])
            a.set_ylabel(rot)
            a.grid(alpha=0.3)
            if rot == "M_d / M_Rd":
                a.axhline(1.0, color=EF.VERMELHO, ls="--", lw=0.9)
        axs[0].legend(fontsize=7.5)
        fixo_txt = ", ".join(f"{k} = {br(v, 2) if isinstance(v, float) else ('com viga de coroamento' if v else 'sem viga de coroamento') if k == 'viga_topo' else v}"
                             for k, v in fixos.items() if k not in (px, serie))
        fig.suptitle(f"Triagem: resultados × {ROT[px]} (uma curva para cada {serie}; fixos: {fixo_txt})",
                     fontsize=10, x=0.02, ha="left")
        arq = _salvar(fig, Path(pasta) / f"{prefixo}_x_{px}.png")
        out.append((arq, f"Triagem: custo, deslocamento pelo método da viga sobre apoio elástico, momento, armadura, M_d/M_Rd e ficha em função de "
                         f"{ROT[px]}, uma curva para cada {'diâmetro' if serie == 'D' else 'espaçamento'} ({fixo_txt})."))
    if len({x["alt"]["viga_topo"] for x in itens}) > 1:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for k, vg in enumerate((0, 1)):
            pts = sorted((x["alt"]["D"], x["manual"]["custo"]["total"]) for x in itens
                         if x["alt"]["viga_topo"] == vg and x["alt"]["folga_ficha"] == folga0)
            mins = {}
            for d, c in pts:
                mins[d] = min(c, mins.get(d, c))
            ax.plot(list(mins), list(mins.values()), marker=EF.MARCAS[k], color=EF.CORES[k], label="com viga de coroamento" if vg else "sem viga de coroamento")
        ax.set_xlabel(ROT["D"])
        ax.set_ylabel("menor custo (R$/m)")
        ax.grid(alpha=0.3)
        ax.legend()
        out.append((_salvar(fig, Path(pasta) / f"{prefixo}_x_viga_coroamento.png"),
                    "Triagem: menor custo por diâmetro, com e sem viga de coroamento."))
    return out


def sensibilidade_programa(analisadas, por_id, p, arquivo, rotulo="programa"):
    """FS, δ/H e M_d/M_Rd das alternativas calculadas no programa × D, s e ficha (aprovadas cheias, reprovadas vazias)."""
    pts = []
    for h in analisadas:
        it = por_id.get(h["id_alt"])
        v = h.get("v") or {}
        if not it or v.get("FS") is None:
            continue
        a, r = it["alt"], it["manual"]
        md = (v["M_d"] / v["M_Rd"]) if v.get("M_d") and v.get("M_Rd") else None
        pts.append({"D": a["D"], "s": a["s"], "ficha": r["D"], "FS": v["FS"], "dH": v.get("delta_H_pct"),
                    "MdMRd": md, "ok": v.get("aprovado"), "rec": v.get("recalque_mm")})
    if len(pts) < 2:
        return None
    params = [(k, rot) for k, rot in (("D", ROT["D"]), ("s", ROT["s"]), ("ficha", "ficha (m)"))
              if len({q[k] for q in pts}) > 1]
    if not params:
        return None
    mets = [("FS", f"FS ({rotulo})", p.get("FS_min"), ">="), ("dH", "δ/H (%)", p.get("delta_H_max_pct"), "<="),
            ("MdMRd", "M_d / M_Rd", 1.0, "<=")]
    if any(q["rec"] is not None for q in pts):
        mets.append(("rec", "recalque atrás (mm)", p.get("recalque_max_mm"), "<="))
    plt = EF.plt()
    fig, axs = plt.subplots(len(mets), len(params), figsize=(4 * len(params) + 1, 2.9 * len(mets)), squeeze=False)
    Ds = sorted({q["D"] for q in pts})
    for j, (pk, prot) in enumerate(params):
        for i, (mk, mrot, lim, _) in enumerate(mets):
            a = axs[i][j]
            for k, d in enumerate(Ds):
                for ok in (True, False):
                    sel = [q for q in pts if q["D"] == d and bool(q["ok"]) == ok and q[mk] is not None]
                    if sel:
                        a.scatter([q[pk] for q in sel], [q[mk] for q in sel], marker=EF.MARCAS[k % 6], s=30,
                                  facecolors=EF.CORES[k % len(EF.CORES)] if ok else "none",
                                  edgecolors=EF.CORES[k % len(EF.CORES)],
                                  label=f"D = {br(d, 2)}" if ok or not any(q["ok"] for q in pts if q["D"] == d) else None)
            if lim:
                a.axhline(lim, color=EF.VERMELHO, ls="--", lw=0.9)
            a.grid(alpha=0.3)
            if j == 0:
                a.set_ylabel(mrot)
            if i == len(mets) - 1:
                a.set_xlabel(prot)
    axs[0][0].legend(fontsize=7)
    fig.suptitle(f"Alternativas calculadas no {rotulo}: critérios × parâmetro (cheio = aprovada, vazio = reprovada; "
                 "linha tracejada = limite)", fontsize=10, x=0.02, ha="left")
    return _salvar(fig, arquivo)
