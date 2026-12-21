"""Gera o caso padrão de comparação (app Slide, app PLAXIS e cortina-e-muro) e os valores de referência do
cálculo manual. Uso: python exemplos/caso_padrao_comparacao/gerar_caso_padrao.py"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ))

from cortina import entrada as E, fluxo as F  # noqa: E402

H, Q, FS_P = 6.0, 20.0, 1.5
D_EST, S_EST = 0.80, 1.00
CAMADAS = [  # atrás, a partir do terreno; a última vai até o fundo do modelo
    {"nome": "Aterro arenoso", "tipo": "areia siltosa", "espessura": 2.0, "gamma": 18.0, "gamma_sat": 19.0,
     "c": 0.0, "phi": 30.0, "E": 20.0, "nu": 0.30, "NSPT": 8, "Rinter": 0.67},
    {"nome": "Argila siltosa", "tipo": "argila siltosa", "espessura": 6.0, "gamma": 17.0, "gamma_sat": 18.0,
     "c": 15.0, "phi": 24.0, "E": 15.0, "nu": 0.35, "NSPT": 8, "Rinter": 0.67},
    {"nome": "Areia compacta", "tipo": "areia", "espessura": 20.0, "gamma": 19.0, "gamma_sat": 20.0,
     "c": 0.0, "phi": 34.0, "E": 50.0, "nu": 0.30, "NSPT": 20, "Rinter": 0.67},
]


def projeto_app(programa, ficha):
    p = E.padrao(programa)
    p.update(nome="Caso padrao cortina em balanco", programa=programa,
             obs=f"Caso padrão para comparar o app do Slide, o app do PLAXIS e o cortina-e-muro: H = {H:g} m, q = {Q:g} kPa "
                 "em todo o terreno atrás, aterro arenoso (0-2 m), argila siltosa (2-8 m, c' = 15 kPa) e areia compacta, "
                 f"sem água, FS do passivo 1,5, estaca D = {D_EST:.2f} m a cada {S_EST:.2f} m, sem viga.",
             modo=E.MODO_UNICA, tipo_memoria="completa e simplificada",
             H=H, q=Q, q_x1=0.0, q_x2=30.0, zw=30.0, camadas=CAMADAS, sondagem=[],
             u_D=D_EST, u_s=S_EST, u_ficha=ficha, viga_topo="sem viga de coroamento", FS_passivo=FS_P,
             v_D="0.6, 0.7, 0.8, 0.9, 1.0", v_s="0.8, 1.0, 1.2, 1.4", v_folga_ficha="0, 0.5")
    return p


# 1) ficha mínima do método completo (ficha 0 = o app usa a mínima arredondada)
ref = F.executar(projeto_app("slide", 0.0), None, so_triagem=True, log=lambda *a: None)
pasta = RAIZ / ref["pasta"]
tri = (pasta / "triagem.csv").read_text(encoding="utf-8-sig").splitlines()
sep = ";" if ";" in tri[0] else ","
lin = dict(zip(tri[0].split(sep), tri[1].split(sep)))
ficha = float(lin["ficha"].replace(",", "."))

# 2) projetos dos dois apps com a mesma ficha (solução única, programa sem otimizador)
for prog in ("slide", "plaxis"):
    p = projeto_app(prog, ficha)
    p.pop("plaxis_senha", None)
    (AQUI / f"caso_padrao_app_{prog}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")

# 3) projeto do cortina-e-muro (Rankine, mesmas camadas; a ficha analisada cobre a ficha do app com folga)
d_an = round(ficha + 2.0, 1)
base = H + d_an
atras, z = [], 0.0
for c in CAMADAS:
    if z >= base:
        break
    esp = min(c["espessura"], base - z)
    atras.append({"t": round(esp, 2), "phi": c["phi"], "c": c["c"], "g": c["gamma"]})
    z += esp
frente, z = [], 0.0
for c in CAMADAS:
    z0, z1 = z, z + c["espessura"]
    z = z1
    a, b = max(z0, H), min(z1, base)
    if b > a:
        frente.append({"t": round(b - a, 2), "phi": c["phi"], "c": c["c"], "g": c["gamma"]})
cm = {"versao": 4, "mode": "cortina", "method": "rankine", "H": H, "D": d_an, "q": Q, "qP": 0,
      "cutTension": True, "paLinear": False, "pp1zero": False, "fichaF": 1.0, "fsP": FS_P,
      "deltaA": 0, "deltaP": 0, "beta": 0, "layersA": atras, "layersP": frente,
      "lay": {"cortina": {"A": atras, "P": frente}},
      "info": {"proj": "Caso padrao cortina em balanco", "autor": "", "local": "",
               "obs": f"Mesmo caso dos apps do Slide e do PLAXIS. fichaF = 1,0 para comparar Z com a ficha mínima "
                      f"do método completo; use 1,2 para a ficha de projeto da folha."}}
(AQUI / "caso_padrao_cortina_e_muro.json").write_text(json.dumps(cm, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: lin[k] for k in lin if k in ("ficha", "Dmin", "z_O", "M_manual", "M_viga", "M_k", "barras", "delta_viga_mm",
                                                   "u_max_mm", "delta_H_pct", "custo")}, ensure_ascii=False))
print("pasta da triagem:", pasta)
