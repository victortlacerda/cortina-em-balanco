"""Tipos de terreno atrás da cortina: cálculo manual (ω equivalente e cunha de tentativa) e geometria dos modelos do
Slide, do PLAXIS e do GEO5 para cada tipo, mais o fluxo completo do Slide falso com talude. Sem os programas."""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "testes" / "fakes"))
sys.path.insert(0, str(RAIZ))

from shapely.geometry import Polygon  # noqa: E402

from cortina import alternativas as A, entrada as E, fluxo as F, terreno as T  # noqa: E402
from cortina.perfil import Perfil  # noqa: E402
from cortina.slide import modelo as SM  # noqa: E402
from cortina.plaxis import modelo as PM  # noqa: E402
from cortina.geo5 import global_cortina as GC, sheeting as GS  # noqa: E402
from cortina.slide.motor import MotorSlide  # noqa: E402

CASOS = [
    (T.HORIZONTAL, {}),
    (T.INCLINADO, {"omega": 15}),
    (T.INCL_HORIZ, {"omega": 25, "h_omega": 2}),
    (T.HORIZ_INCL, {"terreno_a": 2, "omega": 30, "h_omega": 1.5}),
    (T.BERMA, {"omega": 30, "h_omega": 1, "berma_b": 2, "omega2": 30, "h_omega2": 1}),
    (T.DESCENDO, {"omega": 20, "h_omega": 0.5}),
    (T.POLIGONAL, {"terreno_pts": "1 2; 3 0; 12 0"}),
]

base = E.padrao("slide")
base.update(v_D="0.6", v_s="1.0", v_folga_ficha="0")
pf_h = None
for tipo, extra in CASOS:
    p, erros = E.normalizar(dict(base, terreno_tipo=tipo, **extra))
    assert not erros, (tipo, erros)
    pf = Perfil(p)
    if tipo == T.HORIZONTAL:
        pf_h = pf
    else:   # terreno que sobe atrás não pode dar menos empuxo que o horizontal
        assert pf.Ka_atras(30) >= pf_h.Ka_atras(30) - 1e-9 or tipo == T.DESCENDO, tipo
    _, der = E.derivados(p)
    itens, _ = A.triagem(pf, E.grade(p), E.parametros(p), lambda *a: None)
    assert itens, (tipo, A.ESTATISTICA_TRIAGEM)
    A.deslocamento(itens[:1], pf, E.parametros(p), None, lambda *a: None)
    item = dict(itens[0], descricao="")
    cs = SM.montar_caso(p, item, der, "t")
    dom, regs = SM.dominio(cs), SM.regioes(cs)
    assert abs(sum(Polygon(r["aneis"][0]).area for r in regs) - dom.area) < 1e-6 * dom.area
    ymax = max(y for _, y in cs["terreno"])
    assert abs(cs["contorno"][3] - max(ymax, 0.0)) < 1e-3
    pp, _ = E.normalizar(dict(p, programa="plaxis", plaxis_senha="x"))
    cp = PM.montar_caso(pp, item, der, "MC", "t")
    regp = PM.regioes(cp)
    area_p = sum(Polygon(r["pts"]).area for r in regp)
    xmin, ymin, xmax, _ = cp["contorno"]
    esperado = Polygon([(xmin, ymin), (xmin, 0.0)] + cp["terreno"] + [(xmax, ymin)]).area   # com o solo a escavar
    assert abs(area_p - esperado) < 1e-3 * esperado, (tipo, area_p, esperado)
    if cp["sobrecarga"]:
        assert all(abs(ya - T.y_em(cp["terreno"], xa)) < 1e-6 for xa, ya, _, _ in cp["sobrecarga"]["trechos"])
    from cortina.geo5 import motor as GM
    cg = GM.caso_geo5(p, item, der)
    mg = GC.modelo_global(p, cg, der)
    with tempfile.TemporaryDirectory() as d:
        GS.gerar_xml(cg, Path(d) / "s.xml")
    print(f"{tipo:38s} ω_eq = {pf.omega_eq:5.1f}°  fator cunha = {pf.fator_cunha:5.3f}  Slide: {len(regs)} regiões, "
          f"topo {cs['contorno'][3]:.2f} m; PLAXIS: {len(regp)} regiões; GEO5: terreno com {len(mg['interfaces'][0])} pontos")
print("OK manual, Slide, PLAXIS e GEO5 (geometria)")

# fluxo completo do Slide falso com talude acima do topo
p = E.padrao("slide")
p.update(nome="teste terreno Slide falso", slide_capturar_tela="não", slide_aslide=str(RAIZ / "testes" / "aslidew_falso.py"),
         n_software=1, rodadas=1, v_D="0.6", v_s="1.0", v_folga_ficha="0", terreno_tipo=T.INCL_HORIZ, omega=20.0,
         h_omega=1.5)
r = F.executar(p, MotorSlide())
assert r["analisadas"], "nenhuma alternativa analisada"
print("OK fluxo Slide falso com talude:", r["analisadas"][0]["id"], r["analisadas"][0]["FS"])
