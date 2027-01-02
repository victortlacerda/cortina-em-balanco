"""Confere no Slide real (aslidew.exe, sem abrir a tela) as correções de 02/01/2027 deste app. python testes/conferir_slide_real.py [motor]

Peso saturado: o mesmo modelo, com nível d'água, é calculado com o γsat do caso, com γsat = γ e sem o campo. Espera-se
FS(γsat = γ) igual a FS(sem o campo) e FS(γsat do caso) diferente: aí o Slide está lendo o campo e usando o peso abaixo do NA.
Força passiva (solo-grampeado): Force Application Passive com capacidades admissíveis e com as últimas; o FS com as últimas não pode ser menor."""
import json
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
GRAMPO = (RAIZ / "grampo").is_dir()
if GRAMPO:
    from grampo import entrada as E, fluxo as F
    from grampo.slide import motor as M
else:
    from cortina import entrada as E, fluxo as F
    from cortina.slide import motor as M


class Chega(Exception):
    """Interrompe o fluxo depois da primeira alternativa."""


SAIDA = Path(tempfile.mkdtemp(prefix="slide_real_"))
res = {}


def fs(caso, nome, aslide, timeout):
    out = M.rodar_caso({**caso, "id": nome}, aslide, timeout, SAIDA / nome)
    res[nome] = {"status": out["status"], "erros": out["erros"],
                 "FS": {f"{b} {m}": round(v["FS"], 4) for b, q in out["buscas"].items() for m, v in q["metodos"].items() if m in M.MOD.METODOS_RIGOROSOS}}
    sli = M.MOD.C.membros(next((SAIDA / nome).glob("*.slim")))[".sli"]
    res[nome]["solos"] = re.findall(r"(?m)^  soil\d+ = .*?(uw: \S+(?: uwbwt: \S+)?)", sli)[:len(caso["camadas"])]
    print(nome, json.dumps(res[nome], ensure_ascii=False), flush=True)
    return res[nome]["FS"]


class Motor(M.MotorSlide):
    def rodar(self, item, p, der, pasta, log):
        t = int(p["slide_timeout"])
        if GRAMPO:
            casos = {}
            for nome, mud in (("ativa", {"slide_forca": "ativa"}), ("passiva", {"slide_forca": "passiva"})):
                casos[nome] = M.MOD.montar_caso({**p, **mud}, item, nome)
            adm = dict(casos["ativa"])
            adm["nail"] = {**adm["nail"], "fa": "passiva"}
            print("capacidades ativa:", casos["ativa"]["nail"], "\ncapacidades passiva:", casos["passiva"]["nail"])
            fs(casos["ativa"], "ativa_admissiveis", self.aslide, t)
            a, b = fs(adm, "passiva_admissiveis", self.aslide, t), fs(casos["passiva"], "passiva_ultimas", self.aslide, t)
            ok = a and b and all(b[k] >= a[k] - 0.01 for k in a) and any(b[k] > a[k] + 0.005 for k in a)
            print("FORÇA PASSIVA:", "OK" if ok else "CONFERIR")
            raise Chega
        caso = M.MOD.montar_caso(p, item, der, "x")
        assert caso["nivel_agua"], "o caso precisa de nível d'água"
        a = fs(caso, "gsat_do_caso", self.aslide, t)
        b = fs({**caso, "camadas": [{**c, "gamma_sat": c["gamma"]} for c in caso["camadas"]]}, "gsat_igual_gama", self.aslide, t)
        c = fs({**caso, "camadas": [{**c, "gamma_sat": None} for c in caso["camadas"]]}, "sem_o_campo", self.aslide, t)
        d = fs({**caso, "camadas": [{**c, "gamma_sat": c["gamma"] + 4} for c in caso["camadas"]]}, "gsat_mais_4", self.aslide, t)
        ok = a and b and c and all(abs(b[k] - c[k]) < 1e-3 for k in b) and any(abs(a[k] - b[k]) > 1e-3 for k in a) and any(abs(d[k] - a[k]) > 1e-3 for k in a)
        print("PESO SATURADO:", "OK" if ok else "CONFERIR")
        raise Chega


p = E.padrao("slide")
p.update(nome="conferir slide real", slide_capturar_tela="não", n_software=1, rodadas=1)
if sys.argv[1:]:
    p["slide_aslide"] = str(Path(sys.argv[1]).resolve())
if GRAMPO:
    p.update(v_LH="0.8", v_S="1.5", v_d="25", v_i="15")
else:
    p.update(zw=2.0, v_D="0.6", v_s="0.8", viga_topo="sem viga")                                       # nível d'água alto: boa parte do solo fica submersa
try:
    F.executar(p, Motor())
except Chega:
    pass
print("Modelos e resultados em", SAIDA)
