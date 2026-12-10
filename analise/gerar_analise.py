"""Tabelas e gráficos para o relatório, a partir do que está em resultados/.

Não usa nenhuma imagem da base: só as notas por vídeo (erros.csv, notas_dev.csv),
os resultado.json, os log.txt do treino e as saídas da fusão.

    python analise/gerar_analise.py            # grava em analise/figuras e analise/tabelas

Protocolos lidos: P1, P2 e as dobras do P3 que existirem (P3 é parcial; ver PROTOCOLO_3.md).
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "pipeline"))
from metricas import ler_notas  # noqa: E402

METODOS = ("lmfd_pad", "flip_v", "ssan_r")
NOMES = {"lmfd_pad": "LMFD-PAD", "flip_v": "FLIP-V", "ssan_r": "SSAN-R"}
# Paleta categórica validada (slots 1-3 passam em todos os pares, inclusive daltonismo)
COR = {"lmfd_pad": "#257de0", "flip_v": "#f47230", "ssan_r": "#00b894"}
COR_APCER, COR_BPCER = "#257de0", "#f47230"
TEXTO, TEXTO2, GRADE = "#191919", "#666666", "#e6e6e6"
ARQUIVO = {1: "real", 2: "impressora 1", 3: "impressora 2", 4: "tela 1", 5: "tela 2"}
ROTULO_PROT = {"p1": "Protocolo I", "p2": "Protocolo II", "p3_1": "P3 dobra 1", "p3_2": "P3 dobra 2",
               "p3_3": "P3 dobra 3", "p3_4": "P3 dobra 4", "p3_5": "P3 dobra 5", "p3_6": "P3 dobra 6"}

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXTO2, "axes.labelcolor": TEXTO, "xtick.color": TEXTO2,
    "ytick.color": TEXTO2, "text.color": TEXTO, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight",
})


# ---------- leitura ----------

def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8-sig")) if caminho.exists() else None


def ler_erros(caminho):
    """Lista de dicts por vídeo do Test: video, tipo, arquivo, celular, sessao, score, errou."""
    linhas = []
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            linhas.append({"video": r["video"], "tipo": r["tipo"], "arquivo": int(r["video"].split("_")[3]),
                           "celular": int(r["celular"]), "sessao": int(r["sessao"]),
                           "score": float(r["score"]), "errou": int(r["errou"])})
    return linhas


def ler_log(caminho):
    padrao = re.compile(r"época (\d+): perda (-?[\d.]+), EER no Dev ([\d.]+)%.*?([\d.]+) min, (\d+) quadros/s, "
                        r"memória máx\. da placa ([\d.]+) GB")
    epocas = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        m = padrao.search(linha)
        if m:
            e, perda, eer, minutos, qps, mem = m.groups()
            epocas.append({"epoca": int(e), "perda": float(perda), "eer_dev": float(eer) / 100,
                           "minutos": float(minutos), "quadros_s": int(qps), "memoria_gb": float(mem)})
    return epocas


def protocolos_disponiveis(res):
    achados = []
    for p in ROTULO_PROT:
        if all((res / f"{m}_{p}" / "resultado.json").exists() for m in METODOS):
            achados.append(p)
    return achados


# ---------- utilidades ----------

def salvar_csv(caminho, linhas, campos):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)


def pct(x):
    return "" if x is None else f"{x:.2%}".replace(".", ",")


def taxas_no_limiar(scores_reais, scores_por_tipo, t):
    bpcer = float((scores_reais <= t).mean())
    apcer = max(float((s > t).mean()) for s in scores_por_tipo.values())
    return apcer, bpcer


def rotulo_barra(v):
    return "0" if v == 0 else (f"{v:.1f}" if v < 10 else f"{v:.0f}")


def nome_combinacao(n):
    if n in NOMES:
        return NOMES[n]
    for m in METODOS:
        n = n.replace(m, NOMES[m])
    return n.replace("_", " ").replace("+", " + ")


def legenda_metodos(ax, **kw):
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=COR[m]) for m in METODOS],
              labels=[NOMES[m] for m in METODOS], **kw)


# ---------- tabelas ----------

def tabela_metricas(res, prots, dados):
    linhas = []
    for p in prots:
        for m in METODOS:
            r = dados[p][m]["resultado"]
            ex = ler_json(res / f"{m}_{p}" / "execucao.json") or {}
            log = dados[p][m]["log"]
            linhas.append({"protocolo": p, "metodo": m, "APCER": r["APCER"], "BPCER": r["BPCER"], "ACER": r["ACER"],
                           "EER_dev": r.get("EER_dev"), "limiar": r.get("limiar"),
                           "melhor_epoca": r.get("melhor_epoca"), "epocas_rodadas": len(log),
                           "horas_treino": ex.get("duracao_horas"),
                           "memoria_max_gb": max((e["memoria_gb"] for e in log), default=None)})
    return linhas


def tabela_condicoes(prots, dados):
    """Taxa de erro por arquivo (real / impressora / tela), celular e sessão, no Test."""
    linhas = []
    for p in prots:
        for m in METODOS:
            erros = dados[p][m]["erros"]
            for campo in ("arquivo", "celular", "sessao"):
                for valor in sorted({e[campo] for e in erros}):
                    for classe in ("real", "ataque"):
                        grupo = [e["errou"] for e in erros if e[campo] == valor and (e["tipo"] == "real") == (classe == "real")]
                        if not grupo:
                            continue
                        linhas.append({"protocolo": p, "metodo": m, "campo": campo,
                                       "valor": ARQUIVO[valor] if campo == "arquivo" else valor,
                                       "classe": classe, "videos": len(grupo), "erros": sum(grupo),
                                       "taxa": sum(grupo) / len(grupo)})
    return linhas


def tabela_sobreposicao(prots, dados):
    """Em quantos vídeos do Test erra cada combinação exata de métodos."""
    linhas = []
    for p in prots:
        por_video = {}
        for m in METODOS:
            for e in dados[p][m]["erros"]:
                por_video.setdefault(e["video"], {"tipo": e["tipo"]})[m] = e["errou"]
        cont = Counter()
        for v in por_video.values():
            quem = tuple(m for m in METODOS if v[m])
            cont[(quem, "real" if v["tipo"] == "real" else "ataque")] += 1
        for (quem, classe), n in sorted(cont.items(), key=lambda x: (len(x[0][0]), x[0])):
            if quem:
                linhas.append({"protocolo": p, "erraram": "+".join(NOMES[m] for m in quem),
                               "quantos_metodos": len(quem), "classe": classe, "videos": n})
        for classe in ("real", "ataque"):
            total = sum(1 for v in por_video.values() if (v["tipo"] == "real") == (classe == "real"))
            linhas.append({"protocolo": p, "erraram": "nenhum", "quantos_metodos": 0, "classe": classe,
                           "videos": total - sum(n for (q, c), n in cont.items() if q and c == classe)})
    return linhas


def tabela_fusao(res, prots):
    linhas = []
    for p in prots:
        f = ler_json(res / f"fusao_{p}" / "resultado.json")
        if not f:
            continue
        for nome, r in f["resultados"].items():
            linhas.append({"protocolo": p, "combinacao": nome, "APCER": r["APCER"], "BPCER": r["BPCER"],
                           "ACER": r["ACER"], "reais_barrados": r.get("reais_barrados"),
                           "ataques_aceitos": r.get("ataques_aceitos")})
    return linhas


def tabela_custo(res, prots, dados):
    f = ler_json(res / "fusao_p1" / "resultado.json")
    linhas = []
    for m in METODOS:
        c = (f or {}).get("custo", {}).get(m, {})
        horas = {p: (ler_json(res / f"{m}_{p}" / "execucao.json") or {}).get("duracao_horas") for p in prots}
        log = dados["p1"][m]["log"] if "p1" in dados else []
        linhas.append({"metodo": m, "parametros_milhoes": round(c.get("parametros", 0) / 1e6, 1),
                       "inferencia_quadros_s": round(c.get("quadros_por_segundo", 0)),
                       "inferencia_ms_por_video_10_quadros": round(10_000 / c["quadros_por_segundo"], 1) if c else None,
                       "treino_quadros_s": log[0]["quadros_s"] if log else None,
                       "minutos_por_epoca_p1": log[0]["minutos"] if log else None,
                       "memoria_max_gb_p1": log[0]["memoria_gb"] if log else None,
                       **{f"horas_{p}": horas[p] for p in prots}})
    return linhas


# ---------- gráficos ----------

def fig_metricas(prots, dados, destino):
    fig, eixos = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    x = np.arange(len(prots))
    larg = 0.26
    for ax, met in zip(eixos, ("APCER", "BPCER", "ACER")):
        for i, m in enumerate(METODOS):
            v = [dados[p][m]["resultado"][met] * 100 for p in prots]
            barras = ax.bar(x + (i - 1) * larg, v, larg * 0.92, color=COR[m])
            ax.bar_label(barras, labels=[rotulo_barra(a) for a in v], fontsize=6.5, color=TEXTO2, padding=1)
        ax.set_xticks(x, [ROTULO_PROT[p] for p in prots], fontsize=8)
        ax.set_title(met, loc="left", fontweight="bold")
        ax.grid(axis="x", visible=False)
    eixos[0].set_ylabel("% (menor é melhor)")
    legenda_metodos(eixos[2], loc="upper right")
    fig.suptitle("Erro no Test de cada método (limiar escolhido no Dev pelo EER)", x=0.01, ha="left", fontsize=11)
    fig.savefig(destino)
    plt.close(fig)


def fig_condicao(p, dados, campo, destino, titulo):
    valores = sorted({e[campo] for e in dados[p][METODOS[0]]["erros"]})
    rotulos = [ARQUIVO[v] if campo == "arquivo" else str(v) for v in valores]
    fig, ax = plt.subplots(figsize=(max(6, 1.3 * len(valores) + 2), 3.6))
    x = np.arange(len(valores))
    larg = 0.26
    for i, m in enumerate(METODOS):
        erros = dados[p][m]["erros"]
        taxa = [100 * np.mean([e["errou"] for e in erros if e[campo] == v]) for v in valores]
        b = ax.bar(x + (i - 1) * larg, taxa, larg * 0.92, color=COR[m])
        ax.bar_label(b, labels=[rotulo_barra(t) for t in taxa], fontsize=7, color=TEXTO2, padding=1)
    ax.set_xticks(x, rotulos)
    ax.set_ylabel("% dos vídeos com erro")
    ax.grid(axis="x", visible=False)
    ax.set_title(f"{titulo} - {ROTULO_PROT[p]}", loc="left", fontweight="bold")
    legenda_metodos(ax, loc="upper left", ncols=3)
    ax.set_ylim(top=max(ax.get_ylim()[1] * 1.15, 5))
    fig.savefig(destino)
    plt.close(fig)


def fig_limiar(p, dados, destino):
    """APCER e BPCER no Test conforme o limiar, com o limiar do Dev marcado."""
    fig, eixos = plt.subplots(1, 3, figsize=(12, 3.4), sharey=True)
    for ax, m in zip(eixos, METODOS):
        erros = dados[p][m]["erros"]
        reais = np.array([e["score"] for e in erros if e["tipo"] == "real"])
        por_tipo = {t: np.array([e["score"] for e in erros if e["tipo"] == t]) for t in ("impressao", "replay")}
        ts = np.linspace(0, 1, 401)
        ap, bp = zip(*(taxas_no_limiar(reais, por_tipo, t) for t in ts))
        ax.plot(ts, np.array(ap) * 100, color=COR_APCER, lw=2, label="APCER (ataques aceitos)")
        ax.plot(ts, np.array(bp) * 100, color=COR_BPCER, lw=2, label="BPCER (reais barrados)")
        lim = dados[p][m]["resultado"]["limiar"]
        ax.axvline(lim, color=TEXTO2, lw=1, ls="--")
        ax.text(lim, 102, f" limiar do Dev\n {lim:.2f}", fontsize=7, color=TEXTO2, va="bottom")
        ax.set_title(NOMES[m], loc="left", fontweight="bold", pad=22)
        ax.set_xlabel("limiar (nota acima = aceito como real)")
        ax.set_ylim(0, 100)
    eixos[0].set_ylabel("% no Test")
    fig.legend(*eixos[0].get_legend_handles_labels(), loc="lower center", ncols=3, fontsize=8, bbox_to_anchor=(0.5, -0.1))
    fig.suptitle(f"Segurança contra usabilidade - {ROTULO_PROT[p]}", x=0.01, y=1.06, ha="left", fontsize=11)
    fig.savefig(destino)
    plt.close(fig)


def fig_notas(p, dados, destino):
    """Distribuição das notas por vídeo: reais do Dev, reais do Test e ataques do Test."""
    fig, eixos = plt.subplots(3, 1, figsize=(8, 6.6), sharex=True)
    bins = np.linspace(0, 1, 41)
    for ax, m in zip(eixos, METODOS):
        dev = dados[p][m]["dev"]
        reais_dev = [n for v, n in dev.items() if v.endswith("_1")]
        erros = dados[p][m]["erros"]
        reais_test = [e["score"] for e in erros if e["tipo"] == "real"]
        ataques_test = [e["score"] for e in erros if e["tipo"] != "real"]
        ax.hist(reais_dev, bins, density=True, histtype="step", lw=2, color="#6a4ce2", label="reais do Dev")
        ax.hist(reais_test, bins, density=True, histtype="step", lw=2, color=COR_BPCER, label="reais do Test")
        ax.hist(ataques_test, bins, density=True, histtype="step", lw=2, color=COR_APCER, label="ataques do Test")
        ax.axvline(dados[p][m]["resultado"]["limiar"], color=TEXTO2, lw=1, ls="--")
        ax.set_yscale("log")
        ax.set_ylabel("densidade (log)")
        ax.set_title(NOMES[m], loc="left", fontweight="bold")
    eixos[0].legend(loc="upper center", ncols=3, fontsize=8)
    eixos[-1].set_xlabel("nota do vídeo (probabilidade de ser real); tracejado = limiar do Dev")
    fig.suptitle(f"Notas por vídeo - {ROTULO_PROT[p]}", x=0.01, ha="left", fontsize=11)
    fig.savefig(destino)
    plt.close(fig)


def fig_treino(p, dados, destino):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.4))
    for m in METODOS:
        log = dados[p][m]["log"]
        ep = [e["epoca"] for e in log]
        a1.plot(ep, [e["eer_dev"] * 100 for e in log], color=COR[m], lw=2, marker="o", ms=4, label=NOMES[m])
        a2.plot(ep, [e["perda"] for e in log], color=COR[m], lw=2, marker="o", ms=4, label=NOMES[m])
        melhor = dados[p][m]["resultado"].get("melhor_epoca")
        if melhor:
            e = next(x for x in log if x["epoca"] == melhor)
            a1.scatter([melhor], [e["eer_dev"] * 100], s=90, facecolors="none", edgecolors=COR[m], lw=1.5)
    a1.set_title("EER no Dev por época (círculo = época escolhida)", loc="left", fontweight="bold", fontsize=9)
    a1.set_ylabel("EER no Dev (%)")
    a2.set_title("Perda média do treino por época", loc="left", fontweight="bold", fontsize=9)
    a2.set_ylabel("perda (cada método tem a sua)")
    for a in (a1, a2):
        a.set_xlabel("época")
    a1.legend()
    fig.suptitle(f"Curvas de treino - {ROTULO_PROT[p]}", x=0.01, ha="left", fontsize=11)
    fig.savefig(destino)
    plt.close(fig)


def fig_sobreposicao(prots, linhas, destino):
    """Quantos métodos erraram em cada vídeo do Test, separado em reais e ataques."""
    fig, eixos = plt.subplots(1, 2, figsize=(11, 3.4), sharey=False)
    cores = {1: "#84b9f3", 2: "#2370cd", 3: "#0e3d7e"}
    for ax, classe in zip(eixos, ("real", "ataque")):
        x = np.arange(len(prots))
        base = np.zeros(len(prots))
        for k in (1, 2, 3):
            v = np.array([sum(l["videos"] for l in linhas if l["protocolo"] == p and l["classe"] == classe
                              and l["quantos_metodos"] == k) for p in prots], float)
            b = ax.bar(x, v, 0.6, bottom=base, color=cores[k], edgecolor="white", lw=2,
                       label=f"{k} método{'s' if k > 1 else ''}")
            ax.bar_label(b, labels=[f"{int(a)}" if a >= 2 else "" for a in v], label_type="center", fontsize=7,
                         color="white" if k > 1 else TEXTO)
            base += v
        for xi, tot in zip(x, base):
            ax.text(xi, tot, f"{int(tot)}" if tot else "nenhum", ha="center", va="bottom", fontsize=8, color=TEXTO2)
        ax.set_ylim(top=base.max() * 1.18 + 1)
        ax.set_xticks(x, [ROTULO_PROT[p] for p in prots], fontsize=8)
        ax.grid(axis="x", visible=False)
        ax.set_title("Vídeos reais barrados" if classe == "real" else "Ataques aceitos", loc="left", fontweight="bold")
        ax.set_ylabel("vídeos do Test")
    eixos[1].legend(title="erraram juntos", fontsize=8, title_fontsize=8)
    fig.suptitle("Os métodos erram nos mesmos vídeos? (número no topo = vídeos com algum erro)",
                 x=0.01, y=1.04, ha="left", fontsize=11)
    fig.savefig(destino)
    plt.close(fig)


def fig_fusao(prots, linhas, destino):
    prots = [p for p in prots if any(l["protocolo"] == p for l in linhas)]
    nomes = list(dict.fromkeys(l["combinacao"] for l in linhas))
    fig, eixos = plt.subplots(1, len(prots), figsize=(3.1 * len(prots) + 2.5, 0.28 * len(nomes) + 1.2), sharey=True)
    eixos = np.atleast_1d(eixos)
    y = np.arange(len(nomes))
    for ax, p in zip(eixos, prots):
        val = {l["combinacao"]: l["ACER"] * 100 for l in linhas if l["protocolo"] == p}
        melhor_sozinho = min(val[m] for m in METODOS)
        cores = [COR[n] if n in METODOS else "#9c9c9c" for n in nomes]
        b = ax.barh(y, [val.get(n, np.nan) for n in nomes], 0.7, color=cores)
        ax.bar_label(b, labels=[f"{val.get(n, 0):.1f}" for n in nomes], fontsize=6.5, color=TEXTO2, padding=1)
        ax.axvline(melhor_sozinho, color=TEXTO, lw=1, ls=":")
        ax.set_title(ROTULO_PROT[p], loc="left", fontweight="bold")
        ax.set_xlabel("ACER no Test (%)")
        ax.grid(axis="y", visible=False)
        ax.set_xlim(right=max(val.values()) * 1.25 + 0.5)
    eixos[0].set_yticks(y, [nome_combinacao(n) for n in nomes], fontsize=8)
    eixos[0].invert_yaxis()
    fig.suptitle("Fusão: ACER de cada combinação (cinza) contra os métodos sozinhos (cores); "
                 "pontilhado = melhor método sozinho", x=0.01, ha="left", fontsize=10)
    fig.savefig(destino)
    plt.close(fig)


# ---------- markdown ----------

def markdown(metricas, condicoes, sobre, fusao, custo, prots):
    L = ["# Tabelas geradas por `analise/gerar_analise.py`", "",
         "Gerado automaticamente; não editar à mão. Os CSV ao lado têm os mesmos números sem arredondar.", "",
         "## Métricas no Test", "",
         "| Protocolo | Método | APCER | BPCER | ACER | EER no Dev | Época escolhida / rodadas | Horas de treino |",
         "|---|---|---|---|---|---|---|---|"]
    for r in metricas:
        L.append(f"| {ROTULO_PROT[r['protocolo']]} | {NOMES[r['metodo']]} | {pct(r['APCER'])} | {pct(r['BPCER'])} | "
                 f"{pct(r['ACER'])} | {pct(r['EER_dev'])} | {r['melhor_epoca']} / {r['epocas_rodadas']} | "
                 f"{r['horas_treino']} |")
    L += ["", "## Custo", "",
          "| Método | Parâmetros (milhões) | Inferência (quadros/s) | ms por vídeo (10 quadros) | "
          "Treino (quadros/s) | Min por época (P1) | Memória da placa (GB) |", "|---|---|---|---|---|---|---|"]
    for r in custo:
        L.append(f"| {NOMES[r['metodo']]} | {r['parametros_milhoes']} | {r['inferencia_quadros_s']} | "
                 f"{r['inferencia_ms_por_video_10_quadros']} | {r['treino_quadros_s']} | {r['minutos_por_epoca_p1']} | "
                 f"{r['memoria_max_gb_p1']} |")
    L += ["", "Inferência medida na RTX 3050 durante a extração de atributos da fusão (lote, sem recorte do rosto).", ""]
    for p in prots:
        L += [f"## Erro por condição - {ROTULO_PROT[p]}", "",
              "Taxa de erro no Test (vídeos errados / vídeos). Real = barrado; ataque = aceito.", "",
              "| Condição | " + " | ".join(NOMES[m] for m in METODOS) + " |", "|---|---|---|---|"]
        chaves = list(dict.fromkeys((c["campo"], c["valor"], c["classe"]) for c in condicoes if c["protocolo"] == p))
        for campo, valor, classe in chaves:
            celulas = []
            for m in METODOS:
                c = next(c for c in condicoes if c["protocolo"] == p and c["metodo"] == m and c["campo"] == campo
                         and c["valor"] == valor and c["classe"] == classe)
                celulas.append(f"{pct(c['taxa'])} ({c['erros']}/{c['videos']})")
            nome = valor if campo == "arquivo" else f"{campo} {valor} ({classe})"
            L.append(f"| {nome} | " + " | ".join(celulas) + " |")
        L.append("")
    L += ["## Quem erra junto", "", "| Protocolo | Classe | Erraram | Vídeos |", "|---|---|---|---|"]
    for r in sobre:
        L.append(f"| {ROTULO_PROT[r['protocolo']]} | {r['classe']} | {r['erraram']} | {r['videos']} |")
    L += ["", "## Fusão (ACER no Test)", "", "| Combinação | " + " | ".join(ROTULO_PROT[p] for p in prots) + " |",
          "|---|" + "---|" * len(prots)]
    for nome in dict.fromkeys(r["combinacao"] for r in fusao):
        v = {r["protocolo"]: r["ACER"] for r in fusao if r["combinacao"] == nome}
        L.append(f"| {nome_combinacao(nome)} | " + " | ".join(pct(v.get(p)) for p in prots) + " |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resultados", default=str(RAIZ / "resultados"))
    ap.add_argument("--saida", default=str(RAIZ / "analise"))
    a = ap.parse_args()
    res, saida = Path(a.resultados), Path(a.saida)
    figs, tabs = saida / "figuras", saida / "tabelas"
    figs.mkdir(parents=True, exist_ok=True)
    tabs.mkdir(parents=True, exist_ok=True)

    prots = protocolos_disponiveis(res)
    dados = {p: {m: {"resultado": ler_json(res / f"{m}_{p}" / "resultado.json"),
                     "erros": ler_erros(res / f"{m}_{p}" / "erros.csv"),
                     "dev": ler_notas(res / f"{m}_{p}" / "notas_dev.csv"),
                     "log": ler_log(res / f"{m}_{p}" / "log.txt")} for m in METODOS} for p in prots}
    principais = [p for p in prots if p in ("p1", "p2")]

    metricas = tabela_metricas(res, prots, dados)
    condicoes = tabela_condicoes(prots, dados)
    sobre = tabela_sobreposicao(prots, dados)
    fusao = tabela_fusao(res, prots)
    custo = tabela_custo(res, prots, dados)
    salvar_csv(tabs / "metricas.csv", metricas, list(metricas[0]))
    salvar_csv(tabs / "erro_por_condicao.csv", condicoes, list(condicoes[0]))
    salvar_csv(tabs / "quem_erra_junto.csv", sobre, list(sobre[0]))
    salvar_csv(tabs / "fusao.csv", fusao, list(fusao[0]))
    salvar_csv(tabs / "custo.csv", custo, list(custo[0]))
    (saida / "TABELAS.md").write_text(markdown(metricas, condicoes, sobre, fusao, custo, prots), encoding="utf-8")

    fig_metricas(prots, dados, figs / "01_metricas_por_protocolo.png")
    for p in principais:
        fig_condicao(p, dados, "arquivo", figs / f"02_erro_por_material_{p}.png", "Erro por material de ataque")
        fig_condicao(p, dados, "celular", figs / f"03_erro_por_celular_{p}.png", "Erro por celular")
        fig_limiar(p, dados, figs / f"04_limiar_{p}.png")
        fig_notas(p, dados, figs / f"05_notas_{p}.png")
        fig_treino(p, dados, figs / f"06_curvas_treino_{p}.png")
    fig_condicao("p2", dados, "sessao", figs / "03_erro_por_sessao_p2.png", "Erro por sessão")
    fig_sobreposicao(prots, sobre, figs / "07_quem_erra_junto.png")
    fig_fusao(prots, fusao, figs / "08_fusao_acer.png")
    print(f"Protocolos: {', '.join(prots)}")
    print(f"Tabelas em {tabs}, figuras em {figs}, resumo em {saida / 'TABELAS.md'}")


if __name__ == "__main__":
    main()
