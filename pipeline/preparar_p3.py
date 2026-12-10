"""Prepara as 6 dobras do Protocolo 3 (um celular fica de fora em cada dobra) com os quadros que já existem.

Não lê vídeos: usa só saidas/quadros. Os vídeos das listas oficiais que não têm quadros são retirados
das listas e anotados em ausentes.txt (Protocolo 3 PARCIAL). Se um dia os quadros que faltam forem
extraídos, basta rodar de novo: as listas voltam a ficar completas.

Gera, para cada dobra k:
    saidas/protocolo_3_k/listas/Train.txt, Dev.txt, Test.txt   (linhas da lista oficial, só dos vídeos com quadros)
    saidas/protocolo_3_k/train.csv, dev.csv, test.csv          (mesmo formato dos protocolos 1 e 2)
    saidas/protocolo_3_k/ausentes.txt                          (vídeos da lista oficial sem quadros)
    saidas/protocolo_3_k/cobertura.json                        (quantos vídeos ficaram, por conjunto e tipo)

Exemplo:
    python pipeline/preparar_p3.py --listas oulu/Protocols/Protocol_3 --saida saidas
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oulu  # noqa: E402
import preparar  # noqa: E402

DOBRAS = range(1, 7)


def quadros_existentes(pasta_quadros):
    """{video: [caminhos dos PNG, na ordem do número do quadro]} numa única leitura da pasta."""
    imagens = {}
    with os.scandir(pasta_quadros) as itens:
        for item in itens:
            if item.name.endswith(".png"):
                video, _, k = item.name[:-4].rpartition("_")
                imagens.setdefault(video, {})[int(k)] = pasta_quadros / item.name
    return {v: [q[k] for k in sorted(q)] for v, q in imagens.items()}


def linhas_da_lista(caminho):
    """{video: linha original} de uma lista oficial."""
    saida = {}
    for linha in Path(caminho).read_text(encoding="utf-8-sig").splitlines():
        if linha.strip():
            saida[Path(linha.split(",")[1].strip()).stem] = linha.strip()
    return saida


def preparar_dobra(listas, k, saida, quadros, minimo):
    pasta = saida / f"protocolo_3_{k}"
    (pasta / "listas").mkdir(parents=True, exist_ok=True)
    conjuntos = {c: oulu.ler_lista(Path(listas) / f"{c}_{k}.txt") for c in oulu.CONJUNTOS}

    # Conferências do protocolo: ninguém em dois conjuntos, e o celular do Test não aparece no treino nem no Dev.
    nomes = [v.nome for vs in conjuntos.values() for v in vs]
    if len(nomes) != len(set(nomes)):
        raise ValueError(f"dobra {k}: há vídeo em mais de um conjunto")
    pessoas = {c: {v.usuario for v in vs} for c, vs in conjuntos.items()}
    if pessoas["Train"] & pessoas["Dev"] or pessoas["Train"] & pessoas["Test"] or pessoas["Dev"] & pessoas["Test"]:
        raise ValueError(f"dobra {k}: a mesma pessoa aparece em mais de um conjunto")
    celulares = {c: {v.celular for v in vs} for c, vs in conjuntos.items()}
    if celulares["Test"] & (celulares["Train"] | celulares["Dev"]):
        raise ValueError(f"dobra {k}: o celular do Test aparece no treino ou no Dev")

    cobertura, ausentes = {"celular_do_test": sorted(celulares["Test"])}, []
    for nome, videos in conjuntos.items():
        originais = linhas_da_lista(Path(listas) / f"{nome}_{k}.txt")
        ficam = [v for v in videos if len(quadros.get(v.nome, [])) >= minimo]
        faltam = [v for v in videos if len(quadros.get(v.nome, [])) < minimo]
        ausentes += [f"{nome}\t{v.nome}\t{v.tipo}\tsessao {v.sessao}\tarquivo {v.arquivo}" for v in faltam]
        (pasta / "listas" / f"{nome}.txt").write_text(
            "\n".join(originais[v.nome] for v in ficam) + "\n", encoding="utf-8")
        linhas, repeticoes = preparar.escrever_csv(pasta / f"{nome.lower()}.csv", ficam, quadros,
                                                   nome == "Train", "", saida)
        reais, ataques = oulu.contar(ficam)
        por_arquivo = {}
        for v in videos:
            chave = f"arquivo_{v.arquivo}"
            par = por_arquivo.setdefault(chave, [0, 0])
            par[1] += 1
            par[0] += v in ficam
        cobertura[nome] = {"videos": len(ficam), "videos_na_lista_oficial": len(videos), "reais": reais,
                           "ataques": ataques, "linhas_csv": linhas, "repeticoes_dos_reais": repeticoes,
                           "por_arquivo_ficam_de_total": por_arquivo,
                           "tem_impressao": any(v.tipo == "impressao" for v in ficam),
                           "tem_replay": any(v.tipo == "replay" for v in ficam)}
        if not reais or not ataques:
            raise ValueError(f"dobra {k}, {nome}: ficou sem reais ou sem ataques")
    (pasta / "ausentes.txt").write_text("\n".join(ausentes) + "\n", encoding="utf-8")
    (pasta / "cobertura.json").write_text(json.dumps(cobertura, indent=2), encoding="utf-8")
    t = cobertura
    print(f"dobra {k} (Test no celular {t['celular_do_test']}): "
          + ", ".join(f"{c} {t[c]['videos']}/{t[c]['videos_na_lista_oficial']}" for c in oulu.CONJUNTOS))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--listas", required=True, help="pasta com Train_k.txt, Dev_k.txt e Test_k.txt (Protocol_3)")
    p.add_argument("--saida", default="saidas", help="pasta com quadros/ (as dobras são gravadas aqui)")
    p.add_argument("--minimo", type=int, default=10, help="quadros mínimos para o vídeo entrar")
    a = p.parse_args()
    saida = Path(a.saida)
    quadros = quadros_existentes(saida / "quadros")
    print(f"{len(quadros)} vídeos com quadros em {saida / 'quadros'}")
    for k in DOBRAS:
        preparar_dobra(a.listas, k, saida, quadros, a.minimo)


if __name__ == "__main__":
    main()
