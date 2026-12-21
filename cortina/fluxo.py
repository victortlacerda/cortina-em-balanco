"""Fluxo completo de um projeto, igual para o PLAXIS e para o Slide:

    entradas → valores adotados → triagem manual de todas as alternativas → deslocamento por viga sobre
    apoio elástico → seleção (Pareto custo × robustez) → programa de cálculo (PLAXIS ou Slide) nas escolhidas
    → verificação → correção das reprovadas (rodada seguinte) → ranking → croquis → memória de cálculo.

O "motor" (cortina/plaxis/motor.py ou cortina/slide/motor.py) só monta, calcula e lê um caso. Tudo o mais fica
aqui. Pode ser interrompido: ao rodar de novo, o que já foi calculado é lido do disco.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
import time
from pathlib import Path

from . import alternativas as A
from . import croquis as CR
from . import graficos as GR
from . import entrada as E
from . import memoria as MEM
from . import manual as M
from .perfil import Perfil

IGNORAR_NO_HASH = {"nome", "obra", "responsavel", "empresa", "cidade", "obs", "plaxis_senha", "slide_capturar_tela",
                   "plaxis_python", "plaxis_porta", "slide_aslide", "slide_timeout"}


def arquivar_se_mudou(p, pasta, log=print):
    """Se as entradas de cálculo mudaram desde a última execução, guarda os casos antigos em anterior_<data>
    (os resultados antigos não valem para as entradas novas). Primeira execução: só grava a assinatura."""
    import hashlib
    import shutil
    dados = json.dumps({k: v for k, v in p.items() if k not in IGNORAR_NO_HASH}, sort_keys=True, default=str)
    h = hashlib.md5(dados.encode()).hexdigest()
    arq = pasta / "entradas.md5"
    antigo = arq.read_text().strip() if arq.exists() else None
    if antigo and antigo != h and ((pasta / "analisadas.json").exists() or (pasta / "casos").exists()):
        dest = pasta / time.strftime("anterior_%Y%m%d_%H%M%S")
        dest.mkdir()
        for nome in ("analisadas.json", "casos"):
            if (pasta / nome).exists():
                shutil.move(str(pasta / nome), str(dest / nome))
        log(f"As entradas mudaram desde a última execução: casos antigos guardados em {dest.name}")
    arq.write_text(h)

RAIZ = Path(__file__).resolve().parents[1]


def pasta_projeto(p, programa):
    nome = re.sub(r"[^\w\-]+", "_", p.get("nome") or "projeto", flags=re.UNICODE).strip("_") or "projeto"
    return RAIZ / "resultados" / f"{nome}_{programa}"


def gravar_json(caminho, dados):
    Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def ler_json(caminho, padrao=None):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def verificar(res, item, p, par):
    """Critérios comuns sobre o resultado normalizado de um motor. Usa o deslocamento e o momento do programa quando
    ele der (PLAXIS) e os do método da viga sobre apoio elástico quando não (Slide). Momento: M_k (programa ou viga) · γf ≤ M_Rd
    da armadura adotada na alternativa."""
    w = item.get("viga") or {}
    r = item["manual"]
    v = {"FS": res.get("FS"), "motivos": list(res.get("motivos") or []), "avisos": list(res.get("avisos") or [])}
    v["delta_fonte"] = "programa" if res.get("delta_H_pct") is not None else "método da viga sobre apoio elástico"
    v["delta_H_pct"] = res.get("delta_H_pct") if res.get("delta_H_pct") is not None else w.get("delta_H_pct")
    v["u_max_mm"] = res.get("u_max_mm") if res.get("u_max_mm") is not None else w.get("u_max_mm")
    v["M_max"] = res.get("M_max") if res.get("M_max") is not None else w.get("M_max_estaca")
    v["M_fonte"] = "programa" if res.get("M_max") is not None else "método da viga sobre apoio elástico"
    v["M_Rd"] = r["M_Rd"]
    v["M_d"] = round(par["gamma_f"] * v["M_max"], 1) if v["M_max"] else None
    v["recalque_mm"] = res.get("recalque_mm")
    v["levantamento_mm"] = res.get("levantamento_mm")
    v["tirantes"] = []
    if v["FS"] is None:
        v["motivos"].append("sem FS")
    elif v["FS"] < p["FS_min"]:
        v["motivos"].append("FS")
    if v["delta_H_pct"] is not None and v["delta_H_pct"] > p["delta_H_max_pct"]:
        v["motivos"].append("deslocamento")
    if v["recalque_mm"] is not None and v["recalque_mm"] > p["recalque_max_mm"]:
        v["motivos"].append("recalque")
    if v["M_d"] and v["M_d"] > r["M_Rd"] * 1.0001:
        v["motivos"].append("momento")
    v["aprovado"] = not v["motivos"]
    m = []
    if v["FS"]:
        m.append(v["FS"] / p["FS_min"])
    if v["delta_H_pct"]:
        m.append(p["delta_H_max_pct"] / v["delta_H_pct"])
    if v.get("recalque_mm"):
        m.append(p["recalque_max_mm"] / v["recalque_mm"])
    if v["M_d"]:
        m.append(r["M_Rd"] / v["M_d"])
    v["margem_min"] = round(min(m), 3) if m else None
    return v


def razao_criterio(v, p):
    """Quanto falta em cada critério que reprovou: FS_mín/FS, δ/δ_máx e recalque/recalque_máx."""
    r = {}
    if "FS" in v["motivos"] and v.get("FS"):
        r["FS"] = p["FS_min"] / v["FS"]
    if "deslocamento" in v["motivos"] and v.get("delta_H_pct"):
        r["deslocamento"] = v["delta_H_pct"] / p["delta_H_max_pct"]
    if "recalque" in v["motivos"] and v.get("recalque_mm"):
        r["recalque"] = v["recalque_mm"] / p["recalque_max_mm"]
    return r


def _log_em_arquivo(log, arq):
    """Mesmo log, também gravado em execucao.log na pasta do projeto (fica mesmo se a janela fechar)."""
    def f(*a):
        log(*a)
        try:
            with open(arq, "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
        except OSError:
            pass
    return f


def executar(projeto, motor=None, log=print, so_triagem=False, progresso=None, alternativas=None,
             separadas=False):
    """Roda o projeto inteiro. motor = None (ou so_triagem) faz só a parte manual. Devolve o resumo.
    alternativas = ['alt_...', ...]: NÃO roda o programa; usa o que já foi calculado (analisadas.json) e gera uma
    memória só com o passo a passo dessas alternativas, em memoria_<ids>/ (a memória completa não é tocada)."""
    t0 = time.time()
    programa = motor.nome if motor else projeto.get("programa", "plaxis")
    from . import documento as DOC
    DOC.PROGRAMA = programa          # nomes do GEO5 na memória (geo5/nomes.py)
    p, erros = E.normalizar(projeto)
    if erros:
        raise ValueError("Entradas com problema:\n- " + "\n- ".join(erros))
    pasta = pasta_projeto(p, programa)
    pasta.mkdir(parents=True, exist_ok=True)
    log = _log_em_arquivo(log, pasta / "execucao.log")
    log(f"\n##### Execução iniciada em {time.strftime('%d/%m/%Y %H:%M:%S')} ({programa})")
    estado = {"inicio": t0, "etapa": "", "rodada": 0, "rodadas": p["rodadas"], "k": 0, "n": 0, "alt": "",
              "detalhe": "", "casos_feitos": 0, "seg_caso": None, "restantes_max": None, "eta_s": None}

    def prog(**kw):
        estado.update(kw)
        if estado["seg_caso"] and estado["restantes_max"] is not None:
            # alternativas que faltam × tempo médio por alternativa + memória (prints e PDF)
            estado["eta_s"] = round(estado["restantes_max"] * estado["seg_caso"] + 90)
        if progresso:
            progresso(dict(estado, decorrido_s=round(time.time() - t0)))
    if alternativas:
        if not (pasta / "analisadas.json").exists() and motor:
            log("Aviso: este projeto ainda não foi rodado no programa; a memória terá só o cálculo manual.")
    else:
        arquivar_se_mudou(p, pasta, log)
    (pasta / "casos").mkdir(parents=True, exist_ok=True)
    E.gravar(p, pasta / "projeto.json")
    adot, der = E.derivados(p)
    par = E.parametros(p)
    perfil = Perfil(p)
    kh = None

    def etapa(txt):
        log(f"\n=== {txt}")
        prog(etapa=txt, detalhe="")

    unica = p.get("modo") == E.MODO_UNICA
    so_triagem = so_triagem or p.get("modo") == E.MODO_TRIAGEM
    etapa("1. Cálculo manual da solução informada" if unica else "1. Triagem manual de todas as combinações")
    itens, total = A.triagem(perfil, E.grade(p), par, log)
    if not itens and unica:
        raise ValueError("A solução informada não fecha no cálculo manual: "
                         + "; ".join(A.ESTATISTICA_TRIAGEM.get("descartes", {})) + ". Ajuste D, s ou a ficha (seções 6 e 7), "
                         "a taxa máxima de armadura ou o vão livre máximo.")
    if not itens:
        raise ValueError("Nenhuma alternativa fecha no cálculo manual. Aumente as listas (diâmetros, espaçamentos), "
                         "a ficha máxima, a taxa máxima de armadura ou o vão livre máximo, e confira os parâmetros "
                         "do solo. Motivos: " + "; ".join(f"{k}: {n}" for k, n in A.ESTATISTICA_TRIAGEM.get("descartes", {}).items()))
    etapa("2. Deslocamento pelo método da viga sobre apoio elástico")

    def avanco(k, n, dt):
        falta = dt / k * (n - k)
        prog(detalhe=f"{k} de {n} alternativas (falta cerca de {falta / 60:.0f} min nesta etapa)" if falta >= 60
             else f"{k} de {n} alternativas (falta menos de 1 min nesta etapa)")
    A.deslocamento(itens, perfil, par, kh, log, avanco=avanco)
    for x in itens:
        x["descricao"] = A.descrever(x["alt"], x["manual"])
    A.gravar_csv(pasta / "triagem.csv", [A.linha_triagem(x) for x in itens], A.CAMPOS_TRIAGEM)
    log(f"Tabela da triagem: {pasta / 'triagem.csv'}")

    analisadas = []      # [{id, id_alt, rodada, variante, res, v, custo}]
    por_id = {x["alt"]["id"]: x for x in itens}
    if motor and not so_triagem:
        etapa(f"3. {motor.rotulo}: alternativas escolhidas")
        hist = ler_json(pasta / "analisadas.json", [])
        feitos = {h["id"]: h for h in hist}
        analisadas = list(hist)
        for h in hist:      # alternativas corrigidas de uma execução anterior: refaz o cálculo manual
            if h["id_alt"] not in por_id and h.get("alt"):
                r = M.avaliar(perfil, h["alt"], par)
                if r is not None:
                    x = {"alt": h["alt"], "manual": r}
                    A.deslocamento([x], perfil, par, kh, log=lambda *_: None)
                    x["descricao"] = A.descrever(x["alt"], r)
                    por_id[h["id_alt"]] = x
        motor.progresso = lambda txt: prog(detalhe=txt)
        if alternativas:
            # memória de alternativas pedidas: só calcula no programa as que ainda não foram calculadas
            ids_ped = resolver_ids(alternativas, por_id, analisadas)
            ja_calc = {h["id_alt"] for h in analisadas}
            fila = [por_id[i] for i in ids_ped if i not in ja_calc]
            n_rodadas = 1
            if fila:
                log(f"Ainda não calculadas no {motor.rotulo}: {', '.join(x['alt']['id'] for x in fila)}. "
                    "Calculando só estas (sem rodada de correção).")
        else:
            n_rodadas = p["rodadas"]
        abriu = False
        if not alternativas or fila:
            motor.abrir(p, log)
            abriu = True
        tempos = []
        try:
            if unica and not alternativas:      # solução única: só ela, sem seleção nem correção
                fila, n_rodadas = list(itens), 1
            elif not alternativas:
                n1 = max(p["n_software"], min(A.n_pareto(itens, p["delta_H_max_pct"]), p.get("pareto_max", 20)))
                fila = A.selecionar(itens, n1, assinatura=motor.assinatura, crit_delta=p["delta_H_max_pct"])
                if n1 > p["n_software"]:
                    log(f"Rodada 1 com {len(fila)} alternativa(s): a fronteira de Pareto tem mais pontos que "
                        f"'Alternativas por rodada' ({p['n_software']}).")
            vistos = set()
            for rodada in range(1, n_rodadas + 1):
                if not fila:
                    break
                log(f"\n--- Rodada {rodada}: {len(fila)} alternativa(s)")
                proximas = []
                for k, item in enumerate(fila, 1):
                    por_id[item["alt"]["id"]] = item
                    vistos.add(item["alt"]["id"])
                    log(f"[{k}/{len(fila)}] {item['alt']['id']}: {item['descricao']}")
                    restam = (len(fila) - k + 1) + (n_rodadas - rodada) * p["n_software"]
                    prog(rodada=rodada, k=k, n=len(fila), alt=item["alt"]["id"], detalhe="", restantes_max=restam)
                    t_alt = time.time()
                    resultados = motor.rodar(item, p, der, pasta / "casos", log)
                    dt_alt = time.time() - t_alt
                    if dt_alt > 3:          # caso já calculado (retomada) não entra na média
                        tempos.append(dt_alt)
                    prog(casos_feitos=estado["casos_feitos"] + 1, restantes_max=restam - 1,
                         seg_caso=round(sum(tempos) / len(tempos)) if tempos else None)
                    for res in resultados:
                        if res is None:
                            continue
                        v = verificar(res, item, p, par)
                        txt_d = f"{v['delta_H_pct']:.3f}%".replace(".", ",") if v["delta_H_pct"] is not None else "—"
                        log(f"    {res['id']}: FS = {v['FS'] if v['FS'] is None else round(v['FS'], 3)} | δ/H = {txt_d} "
                            f"({v['delta_fonte']}) | {'APROVADA' if v['aprovado'] else 'reprovada: ' + ', '.join(v['motivos'])}")
                        reg = {"id": res["id"], "id_alt": item["alt"]["id"], "rodada": rodada, "alt": item["alt"],
                               "variante": res.get("variante", ""), "principal": res.get("principal", True),
                               "res": res, "v": v, "custo": item["manual"]["custo"]["total"]}
                        if res["id"] in feitos:
                            analisadas = [h for h in analisadas if h["id"] != res["id"]]
                        analisadas.append(reg)
                        feitos[res["id"]] = reg
                        gravar_json(pasta / "analisadas.json", analisadas)
                        if not v["aprovado"] and res.get("principal", True) and not unica:
                            proximas += A.corrigir(item, v["motivos"], perfil, par, razao_criterio(v, p),
                                                   v["M_max"] if v["M_fonte"] == "programa" else None)
                # só o que já passou NESTA execução: na retomada, alternativas do histórico voltam à fila e são
                # lidas do disco ("já calculado"), em vez de serem trocadas por outras ainda não calculadas
                ja = set(vistos)
                proximas = [x for x in {x["alt"]["id"]: x for x in proximas}.values() if x["alt"]["id"] not in ja]
                # geometria repetida (o que o programa enxerga igual a uma já calculada ou já na fila): pula
                geo_vistas, unicas = {motor.assinatura(por_id[i]) for i in ja if i in por_id}, []
                for x in proximas:
                    g = motor.assinatura(x)
                    if g in geo_vistas:
                        log(f"    {x['alt']['id']}: mesma geometria de uma alternativa já calculada; pulada")
                        continue
                    geo_vistas.add(g)
                    unicas.append(x)
                proximas = unicas
                if proximas:
                    A.deslocamento(proximas, perfil, par, kh, log=lambda *_: None)
                    for x in proximas:
                        x["descricao"] = A.descrever(x["alt"], x["manual"])
                        por_id[x["alt"]["id"]] = x
                proximas.sort(key=lambda x: x["manual"]["custo"]["total"])
                fila = proximas[:p["n_software"]]
                if len(fila) < p["n_software"]:
                    fila += A.selecionar(itens, p["n_software"] - len(fila), ja=ja | {x["alt"]["id"] for x in fila},
                                         assinatura=motor.assinatura, crit_delta=p["delta_H_max_pct"])
        finally:
            if abriu:
                motor.fechar()
    # ranking: no programa (principal) ou, sem programa, pela triagem com a viga
    if analisadas:
        linhas = [{"id_alt": h["id_alt"], "custo": h["custo"], "aprovado": h["v"]["aprovado"],
                   "margem_min": h["v"]["margem_min"]} for h in analisadas if h.get("principal", True)]
        # as variantes não principais (HS no PLAXIS, q_s pessimista no Slide) são informativas: entram na margem
    else:
        linhas = []
        for x in itens:
            w = x.get("viga") or {}
            ok = x["manual"]["ok"] and w and w["delta_H_pct"] <= p["delta_H_max_pct"]
            m = min(x["manual"]["robustez"], p["delta_H_max_pct"] / w["delta_H_pct"] if w.get("delta_H_pct") else 2.0)
            linhas.append({"id_alt": x["alt"]["id"], "custo": x["manual"]["custo"]["total"], "aprovado": bool(ok),
                           "margem_min": round(m, 3)})
    for l in linhas:
        l["assinatura"] = (por_id.get(l["id_alt"]) or {}).get("descricao") or l["id_alt"]

    def fam_viga(i):
        x = por_id.get(i)
        if not x:
            return None
        return "com viga de coroamento" if x["alt"].get("viga_topo") else "sem viga de coroamento"

    def fam_D(i):
        x = por_id.get(i)
        return None if not x else f"D = {x['alt']['D']:.2f} m".replace(".", ",")
    esc, extras, _ = A.ranking_completo(linhas)
    if unica:      # sem ranking: a(s) solução(ões) informada(s), aprovada(s) ou não
        esc, extras = {}, []
        for k, x in enumerate(itens):
            esc["solucao_unica" + (f"_{k + 1}" if k else "")] = x["alt"]["id"]
    familias = {}
    for fn, nome in ((fam_viga, "viga de coroamento"), (fam_D, "diâmetro")):
        if unica:
            break
        if len({fn(l["id_alt"]) for l in linhas} - {None}) > 1:
            for f, v in A.ranking_completo(linhas, fn)[2].items():
                familias[f"{nome}: {f}"] = v
    if not esc:
        log("\nNenhuma alternativa aprovada: veja os motivos na memória e amplie as listas de alternativas.")
    esc_mem = dict(esc)
    for f, v in familias.items():
        esc_mem["familia:" + f] = v["id"]
    if not esc and not unica:    # mostra ao menos a melhor reprovada (maior margem), com modelo, fases e resultados do programa
        cand = sorted((l for l in linhas if l["id_alt"] in por_id), key=lambda l: -(l.get("margem_min") or 0))
        if cand:
            esc_mem["melhor_reprovada"] = cand[0]["id_alt"]
    if alternativas:      # memória só das alternativas pedidas (as do ranking ficam no quadro de decisão)
        ids = resolver_ids(alternativas, por_id, analisadas)
        base = {k: v for k, v in esc_mem.items() if not k.startswith("familia:")}
        grupos = [[i] for i in ids] if separadas and len(ids) > 1 else [ids]
        log(f"Memória das alternativas: {', '.join(ids)} ("
            + ("uma memória para cada" if len(grupos) > 1 else "juntas numa memória") + ")")
        arqs_todos = []
        for g in grupos:
            esc_g = dict(base, **{"escolhida:" + i: i for i in g})
            nome_mem = "memoria_" + re.sub(r"[^\w\-]+", "_", "_".join(g), flags=re.ASCII)[:80]
            etapa(f"4. Croquis e gráficos ({', '.join(g)})")
            figs = desenhar(p, {k: v for k, v in esc_g.items() if k.startswith("escolhida:")}, por_id, analisadas,
                            pasta, log)
            etapa(f"5. Memória de cálculo ({', '.join(g)})")
            a = MEM.gerar(p, adot, der, par, perfil, itens, total, analisadas, esc_g, por_id, figs, motor, pasta,
                          so_triagem or not motor, log, extras=extras, linhas_rank=linhas, familias=familias,
                          nome_memoria=nome_mem)
            log(f"Memória de {', '.join(g)}: {a.get('html')}")
            arqs_todos.append(a)
        arqs = arqs_todos[0] if len(arqs_todos) == 1 else {
            f"{k} ({os.path.basename(os.path.dirname(str(v)))})": v for a in arqs_todos for k, v in a.items()
            if k != "triagem"}
        log(f"\nPronto em {time.time() - t0:.0f} s.")
        resumo = montar_resumo(p, programa, itens, total, analisadas, esc, por_id, arqs, pasta, time.time() - t0)
        resumo["alternativas"] = ids
        return resumo
    etapa("4. Croquis e gráficos")
    figs = desenhar(p, esc_mem, por_id, analisadas, pasta, log)
    etapa("5. Memória de cálculo")
    arqs = {}
    tm = p.get("tipo_memoria") or "completa"
    if "completa" in tm:
        arqs = MEM.gerar(p, adot, der, par, perfil, itens, total, analisadas, esc_mem, por_id, figs, motor, pasta,
                         so_triagem or not motor, log, extras=extras, linhas_rank=linhas, familias=familias)
    if "simplificada" in tm:
        a2 = MEM.gerar(p, adot, der, par, perfil, itens, total, analisadas, esc_mem, por_id, figs, motor, pasta,
                       so_triagem or not motor, log, extras=extras, linhas_rank=linhas, familias=familias,
                       nome_memoria="memoria_simplificada", simplificada=True)
        if not arqs:
            arqs = a2
        else:
            arqs.update({k + "_simplificada": v for k, v in a2.items() if k != "triagem"})
    resumo = montar_resumo(p, programa, itens, total, analisadas, esc, por_id, arqs, pasta, time.time() - t0)
    gravar_json(pasta / "resumo.json", resumo)
    log(f"\nPronto em {time.time() - t0:.0f} s. Memória: {arqs.get('html')}")
    return resumo


def alternativas_calculadas(p, programa):
    """Alternativas já calculadas no programa para este projeto (para a lista da tela), organizadas:
    escolhas do ranking, aprovadas por custo e reprovadas por margem."""
    pasta = pasta_projeto(p, programa)
    hist = ler_json(pasta / "analisadas.json", [])
    resumo = ler_json(pasta / "resumo.json", {}) or {}
    desc = {a["id_alt"]: a.get("descricao", "") for a in resumo.get("analisadas") or []}
    papel = {}
    nomes = {"mais_economica": "mais econômica", "equilibrada": "equilibrada", "mais_conservadora": "mais conservadora"}
    for k, e in (resumo.get("escolhas") or {}).items():
        if k in nomes:
            papel.setdefault(e["id"], nomes[k])
    alts = {}
    for h in hist:
        a = alts.setdefault(h["id_alt"], {"id": h["id_alt"], "custo": h.get("custo"), "aprovada": True, "FS": None,
                                          "margem": None, "motivos": [], "variantes": [], "rodada": h.get("rodada"),
                                          "descricao": desc.get(h["id_alt"], ""), "papel": papel.get(h["id_alt"], "")})
        v = h.get("v") or {}
        a["variantes"].append(h.get("variante") or "")
        if h.get("principal", True):
            a["aprovada"] = a["aprovada"] and bool(v.get("aprovado"))
            a["motivos"] += [m for m in v.get("motivos") or [] if m not in a["motivos"]]
            if v.get("FS") is not None:
                a["FS"] = v["FS"] if a["FS"] is None else min(a["FS"], v["FS"])
            if v.get("margem_min") is not None:
                a["margem"] = v["margem_min"] if a["margem"] is None else min(a["margem"], v["margem_min"])
    lista = list(alts.values())
    ordem = {"mais econômica": 0, "equilibrada": 1, "mais conservadora": 2}
    lista.sort(key=lambda a: (ordem.get(a["papel"], 3), not a["aprovada"],
                              a["custo"] or 0 if a["aprovada"] else -(a["margem"] or 0)))
    return {"pasta": str(pasta), "alternativas": lista}


def resolver_ids(pedidos, por_id, analisadas):
    """'alt_3L_4b8a14', 'alt_3L_4b8a14_MC' ou 'alt_3L_4b8a14_pess' → id da alternativa (id_alt)."""
    casos = {h["id"]: h["id_alt"] for h in analisadas}
    saida, faltam = [], []
    for t in pedidos:
        t = str(t).strip()
        if not t:
            continue
        i = t if t in por_id else casos.get(t)
        if i is None:
            cand = [k for k in por_id if t.startswith(k + "_")] + [k for k in por_id if k.startswith(t)]
            i = cand[0] if len(set(cand)) == 1 else None
        if i is None:
            faltam.append(t)
        elif i not in saida:
            saida.append(i)
    if faltam:
        raise ValueError("Não achei estas alternativas no projeto: " + ", ".join(faltam)
                         + ". Use o código da tabela de resultados (ex.: alt_3L_4b8a14).")
    if not saida:
        raise ValueError("Informe pelo menos uma alternativa (ex.: alt_3L_4b8a14).")
    return saida


def desenhar(p, esc, por_id, analisadas, pasta, log):
    figs = {}
    pf = pasta / "figuras"
    for chave, ida in esc.items():
        item = por_id.get(ida)
        if not item:
            continue
        try:
            d = CR.dados_de_alternativa(p, item, item["descricao"])
            pref = re.sub(r"[^\w\-]+", "_", unicodedata.normalize("NFKD", chave).encode("ascii", "ignore").decode(),
                          flags=re.ASCII).strip("_")
            figs[chave] = CR.desenhar_todos(d, pf, prefixo=pref)
            curvas_prog = [(h["variante"] or "programa", h["res"]["curva"]) for h in analisadas
                           if h["id_alt"] == ida and h["res"].get("curva")]
            for nome, fn, leg in (
                    ("empuxos", lambda arq: GR.empuxos(item, p, arq),
                     "Empuxos de Rankine atrás e na frente da cortina e resultantes acumuladas, por metro de cortina."),
                    ("deslocamento_momento", lambda arq: GR.viga_completa(item, curvas_prog, arq),
                     "Deslocamento horizontal, momento, cortante e pressões do solo ao longo da estaca, por metro de "
                     "cortina: método da viga sobre apoio elástico, método completo e programa de cálculo."),
                    ("forcas_estaca", lambda arq: GR.esforcos_estaca(item, p, curvas_prog, arq),
                     "Forças em uma estaca: horizontal (cortante), momento fletor com o limite M_Rd/γf e força normal "
                     "(compressão pelo peso próprio; do programa quando houver).")):
                arq = fn(pf / f"{pref}_{nome}.png")
                if arq:
                    figs[chave].append((arq, leg))
        except Exception as e:  # noqa: BLE001
            log(f"  croqui de {chave} falhou: {type(e).__name__}: {e}")
    return figs


def montar_resumo(p, programa, itens, total, analisadas, esc, por_id, arqs, pasta, dt):
    def rel(x):
        try:
            return str(Path(x).relative_to(RAIZ)).replace("\\", "/")
        except (ValueError, TypeError):
            return None
    tab = []
    for h in analisadas:
        it = por_id.get(h["id_alt"]) or {}
        tab.append({"id": h["id"], "id_alt": h["id_alt"], "variante": h.get("variante"), "rodada": h["rodada"],
                    "descricao": it.get("descricao", ""), "custo": h["custo"], "FS": h["v"]["FS"],
                    "delta_H_pct": h["v"]["delta_H_pct"], "u_max_mm": h["v"]["u_max_mm"],
                    "delta_fonte": h["v"]["delta_fonte"], "M_max": h["v"]["M_max"],
                    "aprovado": h["v"]["aprovado"], "motivos": h["v"]["motivos"]})
    if not analisadas:   # só triagem: as 30 mais baratas com a estimativa da viga
        for x in sorted(itens, key=lambda x: x["manual"]["custo"]["total"])[:40]:
            w = x.get("viga") or {}
            tab.append({"id": x["alt"]["id"], "id_alt": x["alt"]["id"], "variante": "triagem", "rodada": 0,
                        "descricao": x["descricao"], "custo": x["manual"]["custo"]["total"], "FS": None,
                        "delta_H_pct": w.get("delta_H_pct"), "u_max_mm": w.get("u_max_mm"),
                        "delta_fonte": "método da viga sobre apoio elástico", "M_max": w.get("M_max_estaca"),
                        "aprovado": None, "motivos": x["manual"]["motivos"]})
    return {"programa": programa, "nome": p["nome"], "pasta": rel(pasta), "combinacoes": total, "fecham": len(itens),
            "analisadas": tab, "escolhas": {k: {"id": v, "descricao": (por_id.get(v) or {}).get("descricao", "")}
                                            for k, v in esc.items()},
            "arquivos": {k: rel(v) for k, v in arqs.items() if v}, "segundos": round(dt),
            "graficos": [rel(x) for x in sorted((pasta / "figuras").glob("*.png"))
                         if not re.search(r"(vista_frontal|_corte|_secao)\.png$", x.name)]}
