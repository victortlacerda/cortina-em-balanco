"""Empuxo ativo mínimo (σ'a ≥ k_min·σ'v), peso saturado no Slide. Rodar: python testes/teste_empuxo_minimo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cortina import entrada as E, manual as M, viga as V          # noqa: E402
from cortina.perfil import Perfil                                  # noqa: E402
from cortina.slide import modelo as S                              # noqa: E402


def perfil(**kw):
    p = dict(E.padrao("plaxis")) if hasattr(E, "padrao") else {c["k"]: c["padrao"] for c in E.CAMPOS}
    p.update(kw)
    n = E.normalizar(p)
    return Perfil(n[0] if isinstance(n, tuple) else n)


a, b = perfil(sigma_a_min=0.0), perfil()
assert b.k_min == 0.20 and a.k_min == 0.0
t0, t1 = M.pressoes(a, 8), M.pressoes(b, 8)
assert (t1["sa_b"] >= t0["sa_b"] - 1e-9).all() and t1["sa_b"].sum() > t0["sa_b"].sum()
for z, s in zip(t1["z"][::50], t1["sa_b"][::50]):
    assert s >= 0.20 * b.sv(z) - 0.05, (z, s, b.sv(z))
f0, f1 = M.ficha_balanco(a, 1.5, 12), M.ficha_balanco(b, 1.5, 12)
assert f1["Dmin"] > f0["Dmin"] and f1["M_max"] > f0["M_max"]
print("ficha %.2f -> %.2f m; M %.1f -> %.1f kN.m/m; Pa %.1f -> %.1f kN/m" % (
    f0["Dmin"], f1["Dmin"], f0["M_max"], f1["M_max"], f0["Pa_H"], f1["Pa_H"]))
mats = {"C1": {"slot": 1, "gamma": 18, "gamma_sat": 20}, "CON": {"slot": 2, "gamma": 25}}
txt = S._sat("  soil1 = type: 0 uw: 18 c: 5\n  soil2 = type: 3 uw: 25 withru: 0\n", mats)
assert "uw: 18 uwbwt: 20" in txt and txt.count("uwbwt") == 1
print("OK")
