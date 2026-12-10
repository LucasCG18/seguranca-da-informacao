"""Junta as 6 dobras do Protocolo 3: média ± desvio padrão (amostral, n-1) de APCER, BPCER e ACER.

Lê resultados/<método>_p3_<k>/resultado.json e resultados/fusao_p3_<k>/resultado.json.
Dobras que ainda não terminaram ficam de fora e o número de dobras usadas aparece na tabela.

Grava resultados/resumo_p3.txt e resultados/resumo_p3.json.
    python treino/resumo_p3.py
"""
import argparse
import json
from pathlib import Path

import numpy as np

METODOS = ("lmfd_pad", "flip_v", "ssan_r")
METRICAS = ("APCER", "BPCER", "ACER")


def ler(caminho):
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def coletar(resultados):
    """{linha da tabela: {dobra: {APCER, BPCER, ACER}}}"""
    linhas = {}
    for k in range(1, 7):
        for m in METODOS:
            r = ler(resultados / f"{m}_p3_{k}" / "resultado.json")
            if r:
                linhas.setdefault(m, {})[k] = {x: r[x] for x in METRICAS}
        f = ler(resultados / f"fusao_p3_{k}" / "resultado.json")
        if f:
            for nome, r in f["resultados"].items():
                if nome not in METODOS:  # os métodos sozinhos já vêm do treino (são os mesmos números)
                    linhas.setdefault(f"fusao: {nome}", {})[k] = {x: r[x] for x in METRICAS}
    return linhas


def resumir(linhas):
    saida = {}
    for nome, dobras in linhas.items():
        item = {"dobras": sorted(dobras), "por_dobra": {str(k): v for k, v in sorted(dobras.items())}}
        for x in METRICAS:
            valores = np.array([dobras[k][x] for k in sorted(dobras)])
            item[x] = {"media": float(valores.mean()),
                       "desvio": float(valores.std(ddof=1)) if len(valores) > 1 else None}
        saida[nome] = item
    return saida


def tabela(resumo):
    def fmt(v):
        return f"{v['media']:.2%} ± {v['desvio']:.2%}" if v["desvio"] is not None else f"{v['media']:.2%}"

    linhas = ["Protocolo 3 PARCIAL (só vídeos com quadros; ver saidas/protocolo_3_<k>/cobertura.json)",
              "média ± desvio padrão (n-1) entre as dobras; cada dobra testa um celular nunca visto no treino",
              "",
              f"{'combinação':<44}{'dobras':>7}{'APCER':>20}{'BPCER':>20}{'ACER':>20}"]
    for nome, r in resumo.items():
        linhas.append(f"{nome:<44}{len(r['dobras']):>7}" + "".join(f"{fmt(r[x]):>20}" for x in METRICAS))
    linhas += ["", "ACER por dobra (celular do Test = número da dobra):"]
    for nome, r in resumo.items():
        linhas.append(f"{nome:<44}" + "  ".join(f"{k}: {v['ACER']:.2%}" for k, v in r["por_dobra"].items()))
    return "\n".join(linhas)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--resultados", default="resultados")
    a = p.parse_args()
    pasta = Path(a.resultados)
    resumo = resumir(coletar(pasta))
    if not resumo:
        raise SystemExit("Nenhuma dobra do protocolo 3 terminou ainda.")
    texto = tabela(resumo)
    print(texto)
    (pasta / "resumo_p3.txt").write_text(texto + "\n", encoding="utf-8")
    (pasta / "resumo_p3.json").write_text(json.dumps(resumo, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
