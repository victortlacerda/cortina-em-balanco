"""Croquis em escala da cortina em balanço: vista frontal, corte transversal, diagramas do método completo
(pressões líquidas, cortante e momento) e seção transversal da estaca com a armadura.

Módulo comum do PLAXIS e do Slide: recebe um dicionário neutro (dados_de_alternativa monta a partir do projeto)
e grava PNG com matplotlib. Estacas em rosa, viga em cinza, zona ativa em vermelho, passiva em verde.

    figs = desenhar_todos(dados_de_alternativa(projeto, item), pasta, prefixo="alt")
    # -> [(arquivo, legenda), ...]
"""
from __future__ import annotations

import math
from pathlib import Path

from . import estilo_fig as EF

AZUL = (21 / 255, 102 / 255, 209 / 255)
ROSA = "#c2185b"
ROSA_CLARO = "#f8d7e3"
CINZA = "#555555"
VERMELHO = "#d62828"
VERDE = "#2e9e5b"
CORES_CAMADAS = ["#f3e9d2", "#e6d5b8", "#cdbb9a", "#b8a682", "#a3926c"]


def _plt():
    from . import estilo_fig as EF
    return EF.plt()


def br(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


# ------------------------------------------------------------------ dados
def dados_de_alternativa(p, item, titulo=None):
    """Dicionário neutro a partir do projeto (entrada) e de uma alternativa {"alt", "manual"}."""
    alt, r = item["alt"], item["manual"]
    H, D = r["H"], r["D"]
    camadas, z = [], 0.0
    for cm in p["camadas"]:
        camadas.append({"nome": cm["nome"], "z_topo": z, "z_base": z + cm["espessura"], "phi": cm["phi"], "c": cm["c"]})
        z += cm["espessura"]
    camadas[-1]["z_base"] = max(camadas[-1]["z_base"], H + D + 3.0)
    n = 100
    phi_m = sum(next((c["phi"] for c in camadas if (k + 0.5) * H / n < c["z_base"]), camadas[-1]["phi"])
                for k in range(n)) / n
    return {"titulo": titulo or "", "H": H, "D": D, "D_estaca": alt["D"], "s_estaca": alt["s"], "q": p["q"],
            "zw": p["zw"] if p["zw"] < H + D + 3 else None, "camadas": camadas, "phi_cunha": phi_m,
            "z_O": r.get("z_O"), "viga": (p["b_viga"], p["h_viga"]) if alt.get("viga_topo") else None,
            "terreno": _terreno(p), "terreno_txt": _terreno_txt(p), "p_vista3d": p,
            "armadura": r.get("armadura"), "cobrimento": p["cobrimento"], "phi_estribo": p["phi_estribo"],
            "manual": r}


def _terreno(p):
    """Terreno atrás da cortina, (x, y) com y para cima a partir do topo, até 60 m."""
    from . import terreno as T
    return [(0.0, 0.0)] + T.perfil(p, 0.0, 60.0)


def _terreno_txt(p):
    from . import terreno as T
    return T.descricao(p)


# ------------------------------------------------------------------ vista frontal
def vista_frontal(d, arquivo):
    """Trecho da cortina visto do lado escavado: estacas, vão livre entre elas, viga de coroamento e cotas."""
    plt = _plt()
    De, se, H, D = d["D_estaca"], d["s_estaca"], d["H"], d["D"]
    n_est = max(int(round(max(6.0, 6 * se) / se)), 4)
    largura = n_est * se
    zmax = H + min(D, 2.5)
    fig, ax = plt.subplots(figsize=(10, 0.7 * zmax + 2.4))
    ax.set_xlim(-2.6, largura + 3.4)
    ax.set_ylim(zmax + 0.9, -1.6)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(plt.Rectangle((-0.2, H), largura + 0.4, zmax - H + 0.3, color="#e9e9e9", zorder=0))
    ax.plot([-0.2, largura + 0.2], [H, H], color=CINZA, lw=1)
    for i in range(n_est):
        xc = se / 2 + i * se
        ax.add_patch(plt.Rectangle((xc - De / 2, 0), De, zmax, facecolor=ROSA_CLARO, edgecolor=ROSA, lw=1.2, zorder=2))
        if i < n_est - 1 and se - De > 0.01:
            ax.add_patch(plt.Rectangle((xc + De / 2, 0), se - De, H, facecolor="#f4efe4", edgecolor="none", zorder=1,
                                       hatch="..."))
    if d.get("viga"):
        ax.add_patch(plt.Rectangle((-0.1, 0), largura + 0.2, d["viga"][1], facecolor="#d9d9d9", edgecolor=CINZA,
                                   lw=1.2, zorder=3.5))
        ax.text(largura / 2, d["viga"][1] / 2, "viga de coroamento", ha="center", va="center", fontsize=8, zorder=6)
    ax.text(-0.35, 0, "topo 0,0", ha="right", va="center", fontsize=9)
    ax.text(-0.35, H, f"fundo −{br(H)}", ha="right", va="center", fontsize=9)
    xc = largura + 0.5
    ax.plot([xc, xc], [0, H], color=CINZA, lw=0.8)
    for z in (0.0, H):
        ax.plot([xc - 0.12, xc + 0.12], [z, z], color=CINZA, lw=0.8)
    ax.text(xc + 0.2, H / 2, f"H = {br(H)} m", va="center", fontsize=9)
    ax.text(xc + 0.2, H + 0.6, f"ficha {br(D)} m (até −{br(H + D)})", va="center", fontsize=9)

    def cota_h(x1, x2, y, txt):
        ax.annotate("", (x1, y), (x2, y), arrowprops=dict(arrowstyle="<->", color=CINZA, lw=0.8))
        ax.text((x1 + x2) / 2, y - 0.15, txt, ha="center", va="bottom", fontsize=8.5)
    cota_h(se / 2, se / 2 + se, -0.5, f"s = {br(se, 2)} m entre eixos")
    x0 = se / 2 + 2 * se
    cota_h(x0 - De / 2, x0 + De / 2, -0.5, f"D = {br(De, 2)} m")
    if se - De > 0.01:
        cota_h(x0 + De / 2, x0 + se - De / 2, -1.15, f"vão livre {br(se - De, 2)} m")
    from matplotlib.patches import Patch
    hs = [Patch(facecolor=ROSA_CLARO, edgecolor=ROSA, label=f"estacão D = {br(De * 100, 0)} cm")]
    if se - De > 0.01:
        hs.append(Patch(facecolor="#f4efe4", hatch="...", label="solo entre estacas (vão livre)"))
    ax.legend(handles=hs, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=9, frameon=False)
    ax.set_title(f"Vista frontal: cortina em balanço, estacas D = {br(De, 2)} m a cada {br(se, 2)} m "
                 f"(trecho de {br(largura, 1)} m visto do lado escavado)", fontsize=10.5, loc="left")
    fig.tight_layout()
    fig.savefig(arquivo, dpi=150)
    plt.close(fig)
    return str(arquivo)


# ------------------------------------------------------------------ corte transversal
def corte(d, arquivo):
    """Corte em escala: camadas, NA, escavação, estaca, ponto de rotação O, zonas ativa e passiva."""
    plt = _plt()
    H, D = d["H"], d["D"]
    zmax = H + D + 1.5
    xmax = max(1.6 * H, 6.0)
    xmin = -max(1.1 * H, 4.0)
    from .terreno import y_em
    ter = d.get("terreno") or [(0.0, 0.0), (60.0, 0.0)]
    zT = lambda x: -y_em(ter, x)                 # cota (z para baixo) do terreno atrás da cortina
    xs_t = [x for x, _ in ter if x < xmax + 1] + [xmax + 1]
    ytop = max(0.0, max(-zT(x) for x in xs_t))
    ztop = -2.2 - ytop
    fig, ax = plt.subplots(figsize=(10, 10 * (zmax - ztop) / (xmax - xmin + 1)))
    ax.set_xlim(xmin, xmax + 1)
    ax.set_ylim(zmax, ztop)
    ax.set_aspect("equal")
    ax.axis("off")
    for i, c in enumerate(d["camadas"]):
        zt, zb = c["z_topo"], min(c["z_base"], zmax)
        if zt >= zmax:
            continue
        cor = CORES_CAMADAS[i % len(CORES_CAMADAS)]
        zt0 = -ytop if i == 0 else zt
        ax.add_patch(plt.Rectangle((0, zt0), xmax + 1, zb - zt0, color=cor, zorder=0))
        if zb > H:
            ax.add_patch(plt.Rectangle((xmin, max(zt, H)), -xmin, zb - max(zt, H), color=cor, zorder=0))
        ax.text(xmax + 0.8, zb - 0.2, f"{c['nome']} (φ' {br(c['phi'], 0)}°, c' {br(c['c'], 0)} kPa)", ha="right",
                va="bottom", fontsize=8, color="#5b4a2f")
        if zt > 0:
            ax.plot([xmin, xmax + 1], [zt, zt], color="#8a7a5a", lw=0.6, ls="--")
    # acima do terreno: branco; linha do terreno
    ax.fill([x for x in xs_t] + [xmax + 1, 0], [zT(x) for x in xs_t] + [ztop, ztop], color="white", zorder=0.5)
    ax.plot(xs_t, [zT(x) for x in xs_t], color=CINZA, lw=1.2, zorder=0.6)
    if d.get("zw") is not None and d["zw"] < zmax:
        ze = max(d["zw"], H)
        ax.plot([xmin, 0, 0, xmax + 1], [ze, ze, d["zw"], d["zw"]], color=AZUL, lw=1, ls="-.")
        ax.text(xmax - 0.2, d["zw"] - 0.15, f"NA −{br(d['zw'])}", color=AZUL, fontsize=8.5, ha="right")
    if d.get("q"):
        for x in [k * xmax / 6 for k in range(1, 7)]:
            ax.annotate("", (x, zT(x)), (x, zT(x) - 1.0), arrowprops=dict(arrowstyle="->", color=CINZA, lw=0.8))
        ax.text(xmax / 2, zT(xmax / 2) - 1.25, f"sobrecarga q = {br(d['q'], 0)} kPa", ha="center", fontsize=8.5)
    th = math.radians(45 + d["phi_cunha"] / 2)
    ax.fill([0, H / math.tan(th), 0], [H, 0, 0], color=VERMELHO, alpha=0.10, zorder=1)
    ax.plot([0, H / math.tan(th)], [H, 0], color=VERMELHO, lw=1.2, ls="--")
    if d.get("terreno_txt") and "horizontal atrás" not in d["terreno_txt"]:
        ax.text(xmax + 0.8, ztop + 0.3, d["terreno_txt"], ha="right", va="top", fontsize=7.5, color=CINZA)
    ax.text(H / math.tan(th) * 0.35, H * 0.55, "zona ativa", color=VERMELHO, fontsize=8.5, ha="center")
    zO = d.get("z_O") or H + 0.7 * D
    tp = math.radians(45 - d["phi_cunha"] / 2)
    ax.fill([0, -(zO - H) / math.tan(tp), 0], [zO, H, H], color=VERDE, alpha=0.15, zorder=1)
    ax.text(-(zO - H) / math.tan(tp) * 0.45, H + (zO - H) * 0.4, "passivo\n(frente)", color=VERDE, fontsize=8, ha="center")
    ax.fill([0, 0.6 * (H + D - zO) / math.tan(tp) + 0.4, 0], [H + D, zO, zO], color=VERDE, alpha=0.15, zorder=1)
    ax.text(0.9, (zO + H + D) / 2, "contra-empuxo\n(passivo atrás)", color=VERDE, fontsize=7.5, va="center")
    if d.get("viga"):
        b, h = d["viga"]
        ax.add_patch(plt.Rectangle((-b / 2, 0), b, h, facecolor="#d9d9d9", edgecolor=CINZA, lw=1.2, zorder=3.6))
    De = d["D_estaca"]
    ax.add_patch(plt.Rectangle((-De / 2, 0), De, H + D, facecolor=ROSA_CLARO, edgecolor=ROSA, lw=1.2, zorder=3))
    ax.plot(0, zO, "o", ms=8, mfc="white", mec="k", zorder=6)
    ax.text(De / 2 + 0.15, zO, f"O (rotação) −{br(zO, 2)}", fontsize=8.5, va="center", zorder=6,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
    ax.plot([xmin, 0], [H, H], color=CINZA, lw=1.2)
    xc = xmin + 0.4
    for a, b, txt in ((0, H, f"H = {br(H)} m"), (H, H + D, f"ficha {br(D)} m")):
        ax.annotate("", (xc, a), (xc, b), arrowprops=dict(arrowstyle="<->", color=CINZA, lw=0.8))
        ax.text(xc + 0.2, a + 0.4 * (b - a), txt, fontsize=8.5, va="center",
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.8))
    titulo = "Corte transversal em escala" + (f": {d['titulo']}" if d.get("titulo") else "")
    ax.set_title(titulo[:120], fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(arquivo, dpi=150)
    plt.close(fig)
    return str(arquivo)


# ------------------------------------------------------------------ diagramas do método completo
def diagramas(d, arquivo):
    """Pressões (ativo, passivo/FS, água e líquida), cortante e momento por metro, do cálculo manual."""
    plt = _plt()
    r = d["manual"]
    g = r.get("diag")
    if not g:
        return None
    z = g["z"]
    H = d["H"]
    sg = 1 if max(g["M"]) >= -min(g["M"]) else -1          # momento máximo desenhado positivo
    g = dict(g, M=[sg * x for x in g["M"]], V=[sg * x for x in g["V"]])
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(11, 6.2), sharey=True)
    a1.plot(g["p"], z, color="k", lw=1.8, label="p líquida (usada)")
    a1.fill_betweenx(z, 0, g["p"], color="#888888", alpha=0.25)
    a1.plot(g["sa_b"], z, color=VERMELHO, lw=0.9, ls="--", label="ativo atrás σ'a")
    a1.plot([-x / r["FS_p"] for x in g["sp_f"]], z, color=VERDE, lw=0.9, ls="--", label="passivo frente / FS")
    if any(abs(x) > 1e-6 for x in g["uw"]):
        a1.plot(g["uw"], z, color=AZUL, lw=0.9, ls=":", label="água líquida")
    a1.set_xlabel("pressão (kPa); + empurra para a escavação")
    a1.legend(fontsize=7.5, loc="lower left")
    EF.marcar_max(a1, g["p"], z, "p_máx", "kPa")
    a2.plot(g["V"], z, color="k", lw=1.6)
    EF.marcar_max(a2, g["V"], z, "V_máx", "kN/m")
    a2.set_xlabel("cortante (kN/m)")
    a3.plot(g["M"], z, color="k", lw=1.6)
    EF.marcar_max(a3, g["M"], z, "M_máx", "kN·m/m")
    a3.set_xlabel("momento (kN·m/m)")
    for a in (a1, a2, a3):
        a.axhline(H, color=CINZA, ls="--", lw=0.8)
        a.axhline(r["z_O"], color=VERDE, ls=":", lw=0.9)
        a.axvline(0, color="k", lw=0.6)
        a.grid(alpha=0.3)
    a1.text(0.02, H, " fundo", va="bottom", fontsize=8, color=CINZA, transform=a1.get_yaxis_transform())
    a1.text(0.02, r["z_O"], " O", va="bottom", fontsize=8, color=VERDE, transform=a1.get_yaxis_transform())
    a1.invert_yaxis()
    a1.set_ylabel("profundidade (m)")
    fig.suptitle(f"Método completo da cortina em balanço (ficha mínima {br(r['Dmin'], 2)} m, ponto de rotação O a "
                 f"{br(r['z_O'], 2)} m, FS do passivo {br(r['FS_p'], 2)})", fontsize=10, x=0.02, ha="left")
    EF.escrever_maximos(fig)
    fig.tight_layout()
    EF.legenda_embaixo(fig)
    fig.savefig(arquivo, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(arquivo)


# ------------------------------------------------------------------ seção da estaca
def secao_estaca(d, arquivo):
    """Seção transversal da estaca com as barras longitudinais, o estribo e o cobrimento, em escala."""
    plt = _plt()
    a = d.get("armadura")
    if not a:
        return None
    De = d["D_estaca"]
    R = De / 2
    fig, ax = plt.subplots(figsize=(6.2, 6.2))
    ax.add_patch(plt.Circle((0, 0), R, facecolor=ROSA_CLARO, edgecolor=ROSA, lw=1.5))
    re = R - d["cobrimento"] - d["phi_estribo"] / 2000
    ax.add_patch(plt.Circle((0, 0), re, fill=False, edgecolor="k", lw=1.0, ls="--"))
    rs = a["r_s"]
    rb = a["phi"] / 2000
    for i in range(a["n"]):
        t = 2 * math.pi * (i + 0.5) / a["n"]
        ax.add_patch(plt.Circle((rs * math.sin(t), rs * math.cos(t)), rb, color="k"))
    ax.annotate("", (-R, -R - 0.06), (R, -R - 0.06), arrowprops=dict(arrowstyle="<->", color=CINZA, lw=0.8))
    ax.text(0, -R - 0.08, f"D = {br(De * 100, 0)} cm", ha="center", va="top", fontsize=9)
    ax.text(0, R + 0.04, f"{a['n']} φ {br(a['phi'], 1)} mm (As = {br(a['As_cm2'], 2)} cm², ρ = {br(a['rho_pct'], 2)} %)",
            ha="center", va="bottom", fontsize=9)
    ax.text(0, 0, f"cobrimento {br(d['cobrimento'] * 100, 1)} cm\nestribo φ {br(d['phi_estribo'], 1)} mm\n"
                  f"r_s = {br(rs * 100, 1)} cm\nM_Rd = {br(a['M_Rd'], 0)} kN·m\n(M_d = {br(a['M_d'], 0)} kN·m)",
            ha="center", va="center", fontsize=8.5)
    ax.set_xlim(-R - 0.15, R + 0.15)
    ax.set_ylim(-R - 0.2, R + 0.15)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Seção transversal da estaca (em escala)", fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(arquivo, dpi=150)
    plt.close(fig)
    return str(arquivo)


def desenhar_todos(d, pasta, prefixo="croqui"):
    """Grava os croquis e devolve [(arquivo, legenda), ...]."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    out = [
        (vista_frontal(d, pasta / f"{prefixo}_vista_frontal.png"),
         "Vista frontal em escala: estacas, vão livre entre elas e viga de coroamento, com cotas."),
        (corte(d, pasta / f"{prefixo}_corte.png"),
         "Corte transversal em escala: camadas, NA, zona ativa, passivo na frente acima do ponto de rotação O e "
         "contra-empuxo atrás abaixo dele."),
    ]
    if d.get("p_vista3d") is not None:
        from . import vista3d as V3
        out.append((V3.figura(V3.da_cortina(d["p_vista3d"], d), pasta / f"{prefixo}_vista3d.png"),
                    "Vista 3D do arranjo: trecho com 5 estacas fora do plano, viga de coroamento (se houver), camadas "
                    "e o terreno atrás da cortina."))
    a = diagramas(d, pasta / f"{prefixo}_diagramas.png")
    if a:
        out.append((a, "Diagramas do método completo, por metro de cortina: pressões, cortante e momento."))
    a = secao_estaca(d, pasta / f"{prefixo}_secao.png")
    if a:
        out.append((a, "Seção transversal da estaca com a armadura longitudinal adotada."))
    return out


def grafico_viga(curvas, H, tirantes, arquivo, titulo="", manual=None):
    """Deslocamento horizontal e momento ao longo da estaca. curvas: [(rótulo, z, u_mm, M), ...].
    manual: resultado do cálculo manual (traça o momento do método completo)."""
    plt = _plt()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 6), sharey=True)
    for k, (rot, z, u, M) in enumerate(curvas):
        ln = a1.plot(u, z, lw=1.6, label=rot)[0]
        EF.marcar_max(a1, u, z, "δ_máx", "mm", cor=ln.get_color(), k=k)
        if M is not None:
            a2.plot(M, z, lw=1.6, label=rot, color=ln.get_color())
            EF.marcar_max(a2, M, z, "M_máx", "kN·m/m", cor=ln.get_color(), k=k)
    if manual and manual.get("diag"):
        g = manual["diag"]
        ref = [m for c in curvas if c[3] is not None for m in c[3]]
        s_ref = 1 if not ref or max(ref) >= -min(ref) else -1
        s_man = 1 if max(g["M"]) >= -min(g["M"]) else -1
        a2.plot([s_ref * s_man * x for x in g["M"]], g["z"], lw=1.4, ls="--", color="k",
                label="método completo (manual, por metro)")
    for a in (a1, a2):
        a.axhline(H, color=CINZA, ls="--", lw=0.8)
        a.axvline(0, color="k", lw=0.6)
        a.grid(alpha=0.3)
    a1.invert_yaxis()
    a1.set_ylabel("profundidade (m)")
    a1.set_xlabel("deslocamento horizontal (mm), + para a escavação")
    a2.set_xlabel("momento fletor (kN·m/m)")
    a1.legend(fontsize=8)
    a2.legend(fontsize=8)
    a1.text(0.02, H, " fundo", va="bottom", fontsize=8, color=CINZA, transform=a1.get_yaxis_transform())
    fig.suptitle(titulo, fontsize=10.5, x=0.02, ha="left")
    EF.escrever_maximos(fig)
    fig.tight_layout()
    EF.legenda_embaixo(fig)
    fig.savefig(arquivo, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(arquivo)
