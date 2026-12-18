"""Modo solução única com o Slide falso: o usuário informa D, s e ficha; sem seleção nem correção. Gera as duas memórias."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from cortina import entrada as E, fluxo as F  # noqa: E402
from cortina.slide.motor import MotorSlide  # noqa: E402

p = E.padrao("slide")
p.update(nome="teste solucao unica", slide_capturar_tela="não", slide_aslide=str(RAIZ / "testes" / "aslidew_falso.py"),
         modo=E.MODO_UNICA, u_D=0.5, u_s=1.0, u_ficha=2.5, viga_topo="com viga",
         tipo_memoria="completa e simplificada")
r = F.executar(p, MotorSlide())
assert len({a["id_alt"] for a in r["analisadas"]}) == 1, r["analisadas"]
assert list(r["escolhas"]) == ["solucao_unica"], r["escolhas"]
assert r["arquivos"].get("html") and r["arquivos"].get("html_simplificada"), r["arquivos"]
for a in r["analisadas"]:
    print(a["id"], a["FS"], a["delta_H_pct"], a["aprovado"], a["motivos"])
print("arquivos:", r["arquivos"])
print("OK")
