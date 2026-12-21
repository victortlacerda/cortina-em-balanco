"""Estilo das figuras da memória: coloridas (o preto e branco é só do texto), com fonte serifada como o texto
(Times New Roman). Cores do modelo seguem as do PLAXIS/Slide: camadas em tons de terra, NA azul, estaca rosa,
tirantes azuis, cunha ativa vermelha, passiva verde."""
from __future__ import annotations

PRETO, CINZA_ESC, CINZA, CINZA_CL, BRANCO = "#000000", "#404040", "#707070", "#d9d9d9", "#ffffff"
LINHAS = ["-", "--", "-.", ":", (0, (5, 1, 1, 1, 1, 1)), (0, (8, 2))]
MARCAS = ["o", "s", "^", "v", "D", "x"]
HACHURAS = ["..", "///", "\\\\\\", "xx", "--", "++", "oo", "||"]
CORES = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#7f7f7f", "#bcbd22"]
CORES_CAMADAS = ["#f3e9d2", "#e6d5b8", "#cdbb9a", "#c9d9a6", "#b8a682", "#a3926c", "#d8c3a5", "#bfa98a"]
AZUL, ROSA, VERMELHO, VERDE = "#1566d1", "#c2185b", "#d62828", "#2e9e5b"


def plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as p
    from cycler import cycler
    p.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 10,
        "axes.edgecolor": PRETO, "axes.labelcolor": PRETO, "xtick.color": PRETO, "ytick.color": PRETO,
        "text.color": PRETO, "axes.linewidth": 0.8, "grid.color": "#b0b0b0", "grid.linewidth": 0.4,
        "axes.prop_cycle": cycler(color=CORES),
        "legend.edgecolor": PRETO, "legend.fancybox": False, "legend.framealpha": 1.0,
        "savefig.facecolor": BRANCO,
    })
    return p


def _br(x, n):
    return f"{x:.{n}f}".replace(".", ",").replace("-", "−")


def marcar_max(ax, x, z, nome, un, cor=VERMELHO, casas=1, k=0):
    """Marca com um ponto o maior valor absoluto da curva (x ao longo de z). O valor e a profundidade z são escritos
    por escrever_maximos (chamada ao salvar): ao lado do ponto quando o gráfico tem um só máximo marcado; acima do
    gráfico, um por linha, na cor da curva, quando tem mais de um (para não se sobreporem nem cobrirem as curvas)."""
    pares = [(a, b) for a, b in zip(x or [], z or []) if a is not None and b is not None]
    if not pares:
        return
    xi, zi = max(pares, key=lambda t: abs(t[0]))
    if abs(xi) < 1e-9:
        return
    ax.plot([xi], [zi], "o", color=cor, ms=5, zorder=6)
    if not hasattr(ax, "_maximos"):
        ax._maximos = []
    ax._maximos.append((xi, zi, f"{nome} = {_br(xi, casas)} {un}", f"z = {_br(zi, 2)} m", cor))


def escrever_maximos(fig):
    for ax in fig.axes:
        ms = getattr(ax, "_maximos", None)
        if not ms:
            continue
        ax._maximos = []
        if len(ms) == 1:
            xi, zi, t1, t2, cor = ms[0]
            ax.autoscale_view()
            fx, fy = ax.transLimits.transform((xi, zi))
            dx, ha = (-8, "right") if fx > 0.5 else (8, "left")
            dy, va = (-10, "top") if fy > 0.88 else ((10, "bottom") if fy < 0.12 else (0, "center"))
            ax.annotate(f"{t1}\n{t2}", (xi, zi), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                        fontsize=7.5, color=cor, zorder=7,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))
        else:
            for i, (xi, zi, t1, t2, cor) in enumerate(reversed(ms)):
                ax.text(0.0, 1.012 + 0.04 * i, f"● {t1}, {t2}", transform=ax.transAxes, ha="left", va="bottom",
                        fontsize=7.5, color=cor)


def legenda_embaixo(fig, fonte=7.5, ncol_max=3):
    """Tira as legendas de dentro dos gráficos (onde cobrem as curvas) e põe uma só, abaixo da figura, com os
    rótulos sem repetição. Salvar com bbox_inches='tight' para a legenda entrar na imagem. Escreve também os
    máximos marcados (escrever_maximos)."""
    escrever_maximos(fig)
    vistos = {}
    for ax in fig.axes:
        lg = ax.get_legend()
        if lg is None:
            continue
        lg.remove()
        for h, t in zip(*ax.get_legend_handles_labels()):
            if t and not t.startswith("_"):
                vistos.setdefault(t, h)
    if not vistos:
        return
    n = len(vistos)
    fig.legend(list(vistos.values()), list(vistos), loc="upper center", bbox_to_anchor=(0.5, 0.0),
               ncol=min(ncol_max, n), fontsize=fonte, frameon=False)
