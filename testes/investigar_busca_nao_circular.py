"""Por que a Path Search do Slide dá FS perto de 10 quando a busca circular dá 3,1? python testes/investigar_busca_nao_circular.py aslidew.exe [variante ...]

Mesmo caso de conferir_slide_real.py (NA a 2 m, D = 0,60 m, ficha 6,5 m). Cada variante muda só opções da busca no .sli. Para cada uma: FS,
superfícies válidas e cota da superfície crítica na estaca (abaixo da ponta = passa por baixo; acima = corta o concreto)."""
import json
import re
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from cortina import entrada as E, fluxo as F
from cortina.slide import motor as M

MOD = M.MOD
SAIDA = Path(tempfile.mkdtemp(prefix="busca_nc_"))


class Chega(Exception):
    pass


def campo(bloco, nome, valor):
    def f(sli):
        novo, n = re.subn(rf"(?m)(^{bloco}:\n(?:  .*\n)*?  {nome}: )\S+", rf"\g<1>{valor}", sli, count=1)
        assert n == 1, (bloco, nome)
        return novo
    return f


# códigos da busca: BUSCAS em planilha_para_slim.py (1 Path Search, 3 Simulated Annealing, 4 Auto Refine Search)
metodo = lambda cod: campo("model description", "search", cod)
VAR = {
    "circular": None,
    "path_atual": [],
    "path_sem_otimizar": [campo("path search", "optimize", 0)],
    "path_25000": [campo("path search", "samples", 25000)],
    "path_convexa": [campo("path search", "convex", 1)],
    "path_sem_limite_concavo": [campo("optimize surfaces", "use_max_concave_angle", 0), campo("optimize surfaces", "use_total_concave_angle", 0)],
    "annealing": [metodo(3)],
    "autorefine": [metodo(4)],
    "path_sem_estaca": [],
    "circular_sem_NA": None,
    "path_sem_NA": [],
    "autorefine_sem_NA": [metodo(4)],
}


def cota(pts, x):
    for (a, ya), (b, yb) in zip(pts, pts[1:]):
        if min(a, b) <= x <= max(a, b) and a != b:
            return round(ya + (yb - ya) * (x - a) / (b - a), 2)


def rodar(caso, nome, aslide, timeout):
    pasta = SAIDA / nome
    pasta.mkdir()
    dest = pasta / "modelo.slim"
    muda = VAR[nome]
    MOD.gerar(caso, "circular" if muda is None else "nao_circular", dest)
    if muda:
        sli = MOD.C.membros(dest)[".sli"].replace("\r\n", "\n")
        for f in muda:
            sli = f(sli)
        MOD.P.gravar_slim(MOD.BASE_SLIM, dest, sli)
    t0 = time.time()
    try:
        MOD.C.calcular(aslide, dest, timeout)
    except Exception as e:
        print(nome, "FALHOU", e, flush=True)
        return
    r = MOD.C.ler_resultado(MOD.C.membros(dest)[".s01"])
    est = caso["estaca"]
    print(f"\n== {nome} ({time.time() - t0:.0f} s) ponta da estaca em y = {est['ponta']}", flush=True)
    for m in MOD.METODOS_RIGOROSOS:
        pts = sorted(r["fatias"].get(m, []))
        q = r["minimos"].get(m, {})
        print("  ", m, json.dumps({"FS": q.get("fs"), "validas_total": r["contadores"].get(m), "y_na_estaca": cota(pts, est["largura"] / 2),
              "y_min": min((y for _, y in pts), default=None), "entrada_saida": [pts[0], pts[-1]] if pts else None}), flush=True)
    print("   spencer:", sorted(r["fatias"].get("spencer", [])), flush=True)


class Motor(M.MotorSlide):
    def rodar(self, item, p, der, pasta, log):
        t = int(p["slide_timeout"])
        for nome in sys.argv[2:] or VAR:
            q = {**p, "zw": 20.0} if nome.endswith("_sem_NA") else p
            caso = MOD.montar_caso(q, item, der, nome)
            if nome == "path_sem_estaca":            # concreto com a resistência da camada de baixo: só para provar o efeito da estaca
                c = caso["camadas"][-1]
                caso["estaca"].update(c_concreto=c["c"], phi_concreto=c["phi"])
            rodar(caso, nome, self.aslide, t)
        raise Chega


p = E.padrao("slide")
p.update(nome="investigar busca", slide_capturar_tela="não", n_software=1, rodadas=1, zw=2.0, v_D="0.6", v_s="0.8", viga_topo="sem viga",
         slide_aslide=str(Path(sys.argv[1]).resolve()))
try:
    F.executar(p, Motor())
except Chega:
    pass
print("\nModelos em", SAIDA)
