"""APCER, BPCER e ACER (ISO/IEC 30107-3) com o limiar do EER no Dev.

As notas são a probabilidade de o rosto ser REAL (maior = mais real). O CSV pode ter
uma linha por vídeo (video,score) ou por quadro (image_path,score); no segundo caso,
a nota do vídeo é a média dos quadros.

Exemplo:
    python pipeline/metricas.py --listas D:/oulu/Protocols/Protocol_1 \
        --dev notas_dev.csv --test notas_test.csv --erros erros.csv
"""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oulu  # noqa: E402


def ler_notas(caminho):
    """{video: nota média}."""
    notas = defaultdict(list)
    with open(caminho, newline="", encoding="utf-8-sig") as arquivo:
        leitor = csv.DictReader(arquivo, skipinitialspace=True)
        colunas = leitor.fieldnames or []
        if "score" not in colunas or not {"video", "image_path"} & set(colunas):
            raise ValueError(f"{caminho}: esperado cabeçalho video,score ou image_path,score")
        for linha in leitor:
            if "video" in colunas:
                nome = Path(linha["video"]).stem
            else:
                nome = Path(linha["image_path"]).stem.rsplit("_", 1)[0]
            nota = float(linha["score"])
            if not np.isfinite(nota):
                raise ValueError(f"{caminho}: nota inválida para {nome}")
            notas[nome].append(nota)
    return {nome: float(np.mean(v)) for nome, v in notas.items()}


def juntar(videos, notas, ausentes_rejeitados, rotulo):
    nomes = {v.nome for v in videos}
    sobrando = sorted(set(notas) - nomes)
    if sobrando:
        raise ValueError(f"{rotulo}: {len(sobrando)} vídeos com nota fora da lista, ex.: {sobrando[:3]}")
    faltando = sorted(nomes - set(notas))
    if faltando and not ausentes_rejeitados:
        raise ValueError(f"{rotulo}: {len(faltando)} vídeos sem nota, ex.: {faltando[:3]} "
                         "(use --ausentes-rejeitados para contá-los como rejeitados)")
    if faltando:
        print(f"{rotulo}: {len(faltando)} vídeos sem nota contados como rejeitados")
    return [(v, notas.get(v.nome, -np.inf)) for v in videos]


def limiar_eer(pares):
    """Limiar em que a taxa de ataques aceitos e a de reais rejeitados mais se aproximam."""
    reais = np.array([n for v, n in pares if v.real])
    ataques = np.array([n for v, n in pares if not v.real])
    if not len(reais) or not len(ataques):
        raise ValueError("o Dev precisa ter vídeos reais e ataques")
    unicas = np.unique(np.concatenate([reais, ataques]))
    unicas = unicas[np.isfinite(unicas)]
    # Candidatos no meio entre notas vizinhas, além dos dois extremos.
    candidatos = np.concatenate([[unicas[0] - 1e-6], (unicas[:-1] + unicas[1:]) / 2, [unicas[-1] + 1e-6]])
    far = np.array([(ataques > t).mean() for t in candidatos])
    frr = np.array([(reais <= t).mean() for t in candidatos])
    melhor = np.lexsort(((far + frr), np.abs(far - frr)))[0]
    return float(candidatos[melhor]), float((far[melhor] + frr[melhor]) / 2)


def avaliar(pares, limiar):
    """Aceita como real quando nota > limiar. APCER é o do pior tipo de ataque."""
    erros = {v.nome: (n <= limiar) if v.real else (n > limiar) for v, n in pares}

    def taxa(filtro):
        grupo = [erros[v.nome] for v, _ in pares if filtro(v)]
        return (sum(grupo) / len(grupo), len(grupo)) if grupo else None

    por_tipo = {t: taxa(lambda v, t=t: v.tipo == t) for t in ("impressao", "replay")}
    apcer = max(t[0] for t in por_tipo.values() if t)
    bpcer = taxa(lambda v: v.real)[0]
    detalhes = {}
    for campo in ("arquivo", "celular", "sessao"):
        for valor in sorted({getattr(v, campo) for v, _ in pares}):
            detalhes[(campo, valor)] = taxa(lambda v, c=campo, x=valor: getattr(v, c) == x)
    return {"APCER": apcer, "BPCER": bpcer, "ACER": (apcer + bpcer) / 2,
            "por_tipo": por_tipo, "detalhes": detalhes, "erros": erros}


def relatorio(limiar, eer, r):
    """Texto com o resultado, igual para todos os métodos."""
    linhas = [f"Dev:  EER = {eer:.2%}, limiar = {limiar:.6f}",
              f"Test: APCER = {r['APCER']:.2%}  BPCER = {r['BPCER']:.2%}  ACER = {r['ACER']:.2%}"]
    for tipo, t in r["por_tipo"].items():
        if t:
            linhas.append(f"  APCER {tipo}: {t[0]:.2%} de {t[1]} vídeos")
    nomes = {1: "real", 2: "impressora 1", 3: "impressora 2", 4: "tela 1", 5: "tela 2"}
    linhas.append("Taxa de erro por grupo no Test:")
    for (campo, valor), (erro, total) in r["detalhes"].items():
        rotulo = nomes[valor] if campo == "arquivo" else f"{campo} {valor}"
        linhas.append(f"  {rotulo:<14} {erro:7.2%} de {total}")
    return "\n".join(linhas)


def salvar_erros(caminho, test, r):
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["video", "tipo", "celular", "sessao", "score", "errou"])
        for v, nota in test:
            escritor.writerow([v.nome, v.tipo, v.celular, v.sessao, nota, int(r["erros"][v.nome])])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--listas", required=True, help="pasta com Dev.txt e Test.txt do protocolo")
    p.add_argument("--dev", required=True, help="CSV de notas no Dev")
    p.add_argument("--test", required=True, help="CSV de notas no Test")
    p.add_argument("--erros", help="salvar um CSV com a nota e o resultado de cada vídeo do Test")
    p.add_argument("--ausentes-rejeitados", action="store_true")
    a = p.parse_args()

    dev, test = (juntar(oulu.ler_lista(Path(a.listas) / f"{c}.txt"), ler_notas(arq), a.ausentes_rejeitados, c)
                 for c, arq in (("Dev", a.dev), ("Test", a.test)))
    limiar, eer = limiar_eer(dev)
    r = avaliar(test, limiar)
    print(relatorio(limiar, eer, r))
    if a.erros:
        salvar_erros(a.erros, test, r)


if __name__ == "__main__":
    main()
