"""Vista 3D (axonométrica) de uma contenção para a memória de cálculo: o corte 2D extrudado fora do plano, com as
camadas, o paramento, as cabeças e os elementos (grampos, tirantes) dentro do solo e, nas cortinas, as estacas e a viga
de coroamento. Par de interface/vista3d.js (copiado do app de solo grampeado, o mesmo módulo nos outros apps).

    figura(modelo, arquivo, titulo="")
    modelo = {terreno: [(x, y), ...] (da esquerda para a direita, passando pela face), fundo: y_min,
              camadas: [{"y_topo", "y_base", "cor"}], paramento: [(x0, y0), (x1, y1)],
              elementos: [((x1, y1), (x2, y2)), ...], espacamento: S_h, colunas: 5,
              estacas: {x, topo, base, D} (opcional), viga: {x, b, h} (opcional)}

da_cortina(p, d) monta o modelo da cortina em balanço (estacas, viga de coroamento e o terreno escolhido).
"""
from __future__ import annotations

from . import estilo_fig as EF


def _faixa(pol, yb, yt):
    """Polígono recortado à faixa yb ≤ y ≤ yt (Sutherland–Hodgman)."""
    def corta(pts, dentro, cruza):
        out = []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            if dentro(a):
                out.append(a)
            if dentro(a) != dentro(b):
                out.append(cruza(a, b))
        return out
    em = lambda y0: (lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0))
    r = corta(pol, lambda q: q[1] >= yb - 1e-9, em(yb))
    return corta(r, lambda q: q[1] <= yt + 1e-9, em(yt)) if r else r


def da_cortina(p, d, colunas=5):
    """Modelo da vista 3D da cortina em balanço: 5 estacas fora do plano, viga de coroamento e o terreno escolhido."""
    from . import terreno as T
    H, L = d["H"], d["H"] + d["D"]
    xmin, xmax = -max(0.9 * H, 3.0), max(1.4 * H, 5.0)
    ter = [(xmin, -H), (0.0, -H), (0.0, 0.0)] + T.perfil(p, 0.0, xmax)
    fundo = -L - max(1.0, 0.15 * L)
    ytopo = max(y for _, y in ter)
    cams = []
    for k, c in enumerate(d["camadas"]):
        cams.append({"y_topo": ytopo + 1 if k == 0 else -c["z_topo"], "y_base": max(-c["z_base"], fundo),
                     "cor": EF.CORES_CAMADAS[k % len(EF.CORES_CAMADAS)]})
    cams[-1]["y_base"] = fundo
    v = d.get("viga")
    return {"terreno": ter, "fundo": fundo, "camadas": cams, "paramento": [(0.0, -H), (0.0, 0.0)], "elementos": [],
            "espacamento": d["s_estaca"], "colunas": colunas,
            "estacas": {"x": 0.0, "topo": 0.0, "base": -L, "D": d["D_estaca"]},
            "viga": {"x": 0.0, "b": v[0], "h": v[1]} if v else None}


def figura(m, arq, titulo="", azim=-128, elev=22):
    plt = EF.plt()
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
    Z = m["colunas"] * m["espacamento"]
    ter, yb = m["terreno"], m["fundo"]
    xmin, xmax = ter[0][0], ter[-1][0]
    solo = ter + [(xmax, yb), (xmin, yb)]
    fig = plt.figure(figsize=(8.0, 5.6))
    ax = fig.add_subplot(projection="3d")
    # eixos do matplotlib: x = corte, y = fora do plano, z = para cima
    P = lambda x, y, z: (x, z, y)
    faces, cores, bordas = [], [], []
    for z in (0.0, Z):
        for c in m["camadas"]:
            pol = _faixa(solo, max(c["y_base"], yb), c["y_topo"])
            if len(pol) >= 3:
                faces.append([P(x, y, z) for x, y in pol]); cores.append(c["cor"]); bordas.append("#7a6a4a")
    par = m.get("paramento")
    for a, b in zip(ter, ter[1:]):
        e_par = par and abs(a[0] - par[0][0]) < 1e-6 and abs(a[1] - par[0][1]) < 1e-6 and \
            abs(b[0] - par[1][0]) < 1e-6 and abs(b[1] - par[1][1]) < 1e-6
        faces.append([P(a[0], a[1], 0), P(b[0], b[1], 0), P(b[0], b[1], Z), P(a[0], a[1], Z)])
        cores.append("#b9bcc2" if e_par else "#e8d89a"); bordas.append("#e53935" if e_par else "#9a8a5a")
    for quad in ([(xmax, ter[-1][1]), (xmax, yb)], [(xmin, yb), (xmax, yb)], [(xmin, ter[0][1]), (xmin, yb)]):
        (x0, y0), (x1, y1) = quad
        faces.append([P(x0, y0, 0), P(x1, y1, 0), P(x1, y1, Z), P(x0, y0, Z)]); cores.append("#cdbb9a"); bordas.append("#7a6a4a")
    linhas, cab = [], []
    for (x1, y1), (x2, y2) in m["elementos"]:
        for k in range(m["colunas"]):
            z = (k + 0.5) * m["espacamento"]
            linhas.append([P(x1, y1, z), P(x2, y2, z)])
            cab.append(P(x1 - 0.03, y1, z))
    ax.computed_zorder = False      # solo semitransparente por baixo, grampos e cabeças por cima
    ax.add_collection3d(Poly3DCollection(faces, facecolors=cores, edgecolors=bordas, linewidths=0.5, alpha=0.5,
                                         zorder=1))
    if linhas:
        ax.add_collection3d(Line3DCollection(linhas, colors="#c2185b", linewidths=1.1, zorder=2))
    if cab:
        xs, ys, zs = zip(*cab)
        ax.scatter(xs, ys, zs, s=10, color="#0d1b7a", depthshade=False, zorder=3)
    e = m.get("estacas")
    if e:           # estacas: faixas verticais de largura D no plano da face, por cima do solo
        est = []
        for k in range(m["colunas"]):
            z = (k + 0.5) * m["espacamento"]
            x = e["x"] - 0.02
            est.append([P(x, e["topo"], z - e["D"] / 2), P(x, e["base"], z - e["D"] / 2),
                        P(x, e["base"], z + e["D"] / 2), P(x, e["topo"], z + e["D"] / 2)])
        ax.add_collection3d(Poly3DCollection(est, facecolors="#f06292", edgecolors="#880e4f", linewidths=0.6,
                                             alpha=0.9, zorder=4))
    v = m.get("viga")
    if v:
        x0, x1, y0 = v["x"] - v["b"] / 2, v["x"] + v["b"] / 2, (e["topo"] if e else 0.0)
        y1 = y0 - v["h"]
        cx = [[P(x0, y0, 0), P(x1, y0, 0), P(x1, y0, Z), P(x0, y0, Z)], [P(x0, y0, 0), P(x0, y1, 0), P(x0, y1, Z), P(x0, y0, Z)],
              [P(x0, y0, 0), P(x1, y0, 0), P(x1, y1, 0), P(x0, y1, 0)]]
        ax.add_collection3d(Poly3DCollection(cx, facecolors="#9e9e9e", edgecolors="#424242", linewidths=0.6, alpha=0.95,
                                             zorder=5))
    ytop = max(y for _, y in ter)
    ax.set_xlim(xmin, xmax); ax.set_ylim(0, Z); ax.set_zlim(yb, ytop)
    ax.set_box_aspect((xmax - xmin, Z, ytop - yb))
    ax.view_init(elev=elev, azim=azim)
    ax.set_xlabel("x (m)", fontsize=7); ax.set_ylabel("fora do plano (m)", fontsize=7); ax.set_zlabel("y (m)", fontsize=7)
    ax.tick_params(labelsize=6)
    if titulo:
        ax.set_title(titulo, fontsize=9)
    fig.savefig(arq, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return str(arq)
