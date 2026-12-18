"""Gera os arquivos de exemplo do Slide (.slim) e do PLAXIS (.p2dx, só o modelo, sem cálculo) a partir de
exemplos/exemplo_balanco.json e grava em exemplos/modelos/ (o Slide também copia a memória
em exemplos/memoria_exemplo_slide/), de onde o app oferece para baixar.

Uso:  python windows/gerar_exemplos_programas.py slide
      python windows/gerar_exemplos_programas.py plaxis   (PLAXIS aberto com o servidor de scripts;
                                                           senha em PLAXIS_PASSWORD ou windows/senha_plaxis.txt)
"""
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from cortina import entrada as E, fluxo as F  # noqa: E402

DEST = RAIZ / "exemplos" / "modelos"


def projeto(programa, arquivo="exemplo_balanco.json"):
    p = json.loads((RAIZ / "exemplos" / arquivo).read_text(encoding="utf-8"))
    base = E.padrao(programa)
    base.update(p)
    base.update(programa=programa)
    return base


def slide():
    from cortina.slide.motor import MotorSlide
    p = projeto("slide")
    r = F.executar(p, MotorSlide())
    pasta = RAIZ / r["pasta"]
    e = r["escolhas"].get("equilibrada") or r["escolhas"].get("mais_economica")
    ida = e["id"] if e else r["analisadas"][0]["id_alt"]
    desc = next(a["descricao"] for a in r["analisadas"] if a["id_alt"] == ida)
    fs = min(a["FS"] for a in r["analisadas"] if a["id_alt"] == ida and a["FS"])
    caso = pasta / "casos" / ida
    DEST.mkdir(parents=True, exist_ok=True)
    for nome in ("modelo_circular.slim", "modelo_nao_circular.slim"):
        if (caso / nome).exists():
            shutil.copy2(caso / nome, DEST / f"exemplo_slide_{nome.replace('modelo_', '')}")
    (DEST / "exemplo_slide_LEIA.txt").write_text(
        f"Modelo do Slide gerado pelo app para o exemplo (exemplos/exemplo_balanco.json), alternativa "
        f"{ida} ({'aprovada, ' if e else 'NÃO aprovada, '}FS = {fs:.2f}):\n{desc}\n\n"
        "exemplo_slide_circular.slim: busca de superfície circular.\n"
        "exemplo_slide_nao_circular.slim: busca de superfície não circular.\n"
        "Abra no Slide 6.0 (File > Open). Cortina em balanço, sem tirantes: a estaca é um volume de concreto com a "
        f"largura da estaca, material Mohr-Coulomb com c = {p['slide_concreto_c']:.0f} kPa e "
        f"φ = {p['slide_concreto_phi']:.0f}°.\n", encoding="utf-8")
    mem = RAIZ / "exemplos" / "memoria_exemplo_slide"
    shutil.rmtree(mem, ignore_errors=True)
    mem.mkdir(parents=True)
    copiar_memorias(pasta, mem)
    print("Slide:", sorted(x.name for x in DEST.glob("exemplo_slide*")))
    # o mesmo exemplo no modo solução única (D, s e ficha informados, sem otimizador)
    pu = projeto("slide", "exemplo_balanco_solucao_unica.json")
    ru = F.executar(pu, MotorSlide())
    mem = RAIZ / "exemplos" / "memoria_exemplo_slide_solucao_unica"
    shutil.rmtree(mem, ignore_errors=True)
    mem.mkdir(parents=True)
    copiar_memorias(RAIZ / ru["pasta"], mem)
    print("Solução única:", sorted(x.name for x in mem.iterdir()))


def copiar_memorias(pasta, mem):
    """memoria/ (completa) e memoria_simplificada/ → memoria_de_calculo*.pdf/docx e memoria_simplificada.pdf/docx."""
    for sub, nome in (("memoria", "memoria_de_calculo"), ("memoria_simplificada", "memoria_simplificada")):
        for ext in ("pdf", "docx"):
            x = pasta / sub / f"memoria_de_calculo.{ext}"
            if x.exists():
                shutil.copy2(x, mem / f"{nome}.{ext}")


def plaxis():
    from cortina import alternativas as A
    from cortina.perfil import Perfil
    from cortina.plaxis import modelo as MOD
    p, erros = E.normalizar(projeto("plaxis"))
    if p.get("plaxis_python") and p["plaxis_python"] not in sys.path:
        sys.path.append(p["plaxis_python"])
    from cortina.plaxis.api import conectar
    from cortina.plaxis.motor import ler_senha
    senha = ler_senha(p)
    assert not erros, erros
    adot, der = E.derivados(p)
    par = E.parametros(p)
    perfil = Perfil(p)
    itens, _ = A.triagem(perfil, E.grade(p), par, print)
    A.deslocamento(itens, perfil, par, log=print)
    # mesma alternativa do exemplo do Slide (a equilibrada), se ele já foi gerado
    res_slide = RAIZ / "resultados" / "Exemplo_cortina_em_balanco_slide" / "resumo.json"
    ida = None
    if res_slide.exists():
        esc = json.loads(res_slide.read_text(encoding="utf-8")).get("escolhas") or {}
        ida = (esc.get("equilibrada") or esc.get("mais_economica") or {}).get("id")
    item = next((x for x in itens if x["alt"]["id"] == ida), None)
    if item is None and ida:     # alternativa corrigida na rodada 2: refaz o cálculo manual dela
        from cortina import manual as M
        hist = json.loads((res_slide.parent / "analisadas.json").read_text(encoding="utf-8"))
        alt = next((h["alt"] for h in hist if h["id_alt"] == ida and h.get("alt")), None)
        r = M.avaliar(perfil, alt, par) if alt else None
        if r is not None:
            item = {"alt": alt, "manual": r}
            A.deslocamento([item], perfil, par, log=lambda *_: None)
    item = item or A.selecionar(itens, 1, crit_delta=p["delta_H_max_pct"])[0]
    item["descricao"] = A.descrever(item["alt"], item["manual"])
    ms = E.MODELOS_SOLO[p["modelos_solo"]][0]
    caso = MOD.montar_caso(p, item, der, ms, "exemplo_plaxis")
    s_i, g_i = conectar(int(p.get("plaxis_porta") or 10000), senha)
    tmp = RAIZ / "resultados" / "_exemplo_plaxis"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    proj = str(tmp / "exemplo_plaxis.p2dx")
    m = MOD.CortinaPlaxis(s_i, g_i, malha=E.MALHAS[p["malha"]])
    m.construir(caso)
    try:
        g_i.save(proj)
    except Exception:  # noqa: BLE001
        s_i.save(proj)
    DEST.mkdir(parents=True, exist_ok=True)
    (tmp / "LEIA.txt").write_text(
        f"Modelo do PLAXIS 2D gerado pelo app para o exemplo da cortina em balanço, alternativa {item['alt']['id']}:\n"
        f"{item['descricao']}\n\nSó o modelo (geometria, materiais, malha e fases), sem cálculo: abra o "
        "exemplo_plaxis.p2dx no PLAXIS 2D e clique em Calculate. A fase final de segurança (Safety) dá o FS.\n",
        encoding="utf-8")
    zp = DEST / "exemplo_plaxis.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in tmp.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(tmp))
    print("PLAXIS:", zp, zp.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    {"slide": slide, "plaxis": plaxis}[sys.argv[1]]()
