"""Modo 'só triagem' escolhido no projeto: mesmo com um motor, não abre o programa."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from cortina import entrada as E, fluxo as F  # noqa: E402
from cortina.slide.motor import MotorSlide  # noqa: E402

p = E.padrao("slide")
p.update(nome="teste modo triagem", modo=E.MODO_TRIAGEM, v_D="0.5, 0.6", v_s="0.8, 1.0", v_folga_ficha="0",
         slide_aslide=str(RAIZ / "testes" / "nao_existe.exe"), tipo_memoria="simplificada")
r = F.executar(p, MotorSlide())
assert not [a for a in r["analisadas"] if a["variante"] != "triagem"], r["analisadas"]
assert r["arquivos"].get("html"), r["arquivos"]
print("OK")
