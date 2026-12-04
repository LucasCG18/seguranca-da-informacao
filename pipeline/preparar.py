"""Extrai quadros recortados no rosto e gera os CSVs de um protocolo.

Exemplo:
    python pipeline/preparar.py --base D:/oulu --listas D:/oulu/Protocols/Protocol_1 --protocolo 1

Gera:
    saidas/quadros/<video>_<k>.png        (compartilhados entre os protocolos)
    saidas/protocolo_1/train.csv, dev.csv, test.csv   (colunas image_path,label)
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oulu  # noqa: E402


def indexar(base):
    """Acha os vídeos e os arquivos de olhos em qualquer subpasta da base."""
    videos, olhos = {}, {}
    for caminho in Path(base).rglob("*"):
        sufixo = caminho.suffix.lower()
        if sufixo not in (".avi", ".txt") or not oulu.NOME.match(caminho.stem):
            continue
        destino = videos if sufixo == ".avi" else olhos
        if caminho.stem in destino:
            raise ValueError(f"arquivo repetido na base: {destino[caminho.stem]} e {caminho}")
        destino[caminho.stem] = caminho
    return videos, olhos


def ler_olhos(caminho):
    """{quadro: (x_esq, y_esq, x_dir, y_dir)}, sem os quadros em que a detecção falhou."""
    olhos = {}
    for linha in Path(caminho).read_text(encoding="utf-8-sig").splitlines():
        partes = linha.replace(",", " ").split()
        if len(partes) != 5:
            continue
        quadro, *coords = (int(float(p)) for p in partes)
        if any(coords):
            olhos[quadro] = tuple(coords)
    return olhos


def recortar(imagem, coords, escala, tamanho):
    """Quadrado de lado escala x distância entre os olhos, um pouco abaixo deles."""
    x1, y1, x2, y2 = coords
    distancia = float(np.hypot(x2 - x1, y2 - y1))
    if distancia < 1:
        return None
    centro_x, centro_y = (x1 + x2) / 2, (y1 + y2) / 2 + 0.5 * distancia
    lado = int(round(escala * distancia))
    esquerda, topo = int(round(centro_x - lado / 2)), int(round(centro_y - lado / 2))
    altura, largura = imagem.shape[:2]
    if not (0 <= centro_x < largura and 0 <= centro_y < altura):
        return None  # coordenadas fora do quadro (ex.: vídeo girado)
    # Se o quadrado passa da borda, repete os pixels da borda.
    margem = max(0, -esquerda, -topo, esquerda + lado - largura, topo + lado - altura)
    if margem:
        imagem = cv2.copyMakeBorder(imagem, margem, margem, margem, margem, cv2.BORDER_REPLICATE)
    recorte = imagem[topo + margem:topo + margem + lado, esquerda + margem:esquerda + margem + lado]
    metodo = cv2.INTER_AREA if lado > tamanho else cv2.INTER_LINEAR
    return cv2.resize(recorte, (tamanho, tamanho), interpolation=metodo)


def extrair(video, olhos, destino, quantidade, escala, tamanho):
    """Salva até `quantidade` quadros igualmente espaçados. Devolve os caminhos salvos."""
    validos = sorted(olhos)
    if not validos:
        return []
    posicoes = np.linspace(0, len(validos) - 1, min(quantidade, len(validos)))
    escolhidos = sorted({validos[int(round(p))] for p in posicoes})
    captura = cv2.VideoCapture(str(video))
    salvos, atual = [], 0
    # Leitura em sequência: pular direto para um quadro em AVI pode ser impreciso.
    while escolhidos and atual <= escolhidos[-1]:
        if not captura.grab():
            break
        if atual in escolhidos:
            ok, imagem = captura.retrieve()
            recorte = recortar(imagem, olhos[atual], escala, tamanho) if ok else None
            if recorte is not None:
                caminho = destino / f"{video.stem}_{len(salvos)}.png"
                # imencode + write_bytes: cv2.imwrite falha calado com acentos no Windows.
                caminho.write_bytes(cv2.imencode(".png", recorte)[1].tobytes())
                salvos.append(caminho)
        atual += 1
    captura.release()
    return salvos


def escrever_csv(caminho, videos, quadros, balancear):
    reais, ataques = oulu.contar([v for v in videos if quadros[v.nome]])
    # Como no LMFD-PAD: equilibra o treino repetindo os vídeos reais.
    repeticoes = max(1, round(ataques / reais)) if balancear and reais else 1
    linhas = 0
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["image_path", "label"])
        for video in videos:
            rotulo = "bonafide" if video.real else "attack"
            for _ in range(repeticoes if video.real else 1):
                for quadro in quadros[video.nome]:
                    escritor.writerow([quadro.resolve().as_posix(), rotulo])
                    linhas += 1
    return linhas, repeticoes


def preparar(base, listas, protocolo, saida, quantidade=10, escala=3.0, tamanho=256, balancear=True):
    saida = Path(saida)
    pasta_quadros = saida / "quadros"
    pasta_protocolo = saida / f"protocolo_{protocolo}"
    pasta_quadros.mkdir(parents=True, exist_ok=True)
    pasta_protocolo.mkdir(parents=True, exist_ok=True)
    if not str(pasta_quadros.resolve()).isascii():
        print("AVISO: o caminho de saída tem acentos; o treino pode não conseguir abrir as imagens.")

    conjuntos = {c: oulu.ler_lista(Path(listas) / f"{c}.txt") for c in oulu.CONJUNTOS}
    for nome, videos in conjuntos.items():
        achado, esperado = oulu.contar(videos), oulu.ESPERADO[protocolo][nome]
        if achado != esperado:
            print(f"AVISO: {nome} tem {achado} (reais, ataques); o protocolo {protocolo} prevê {esperado}.")
    nomes = [v.nome for videos in conjuntos.values() for v in videos]
    if len(nomes) != len(set(nomes)):
        raise ValueError("há vídeo em mais de um conjunto (Train/Dev/Test)")

    videos_base, olhos_base = indexar(base)
    faltando = [n for n in nomes if n not in videos_base or n not in olhos_base]
    if faltando:
        raise FileNotFoundError(f"{len(faltando)} vídeos sem .avi ou .txt na base, ex.: {faltando[:5]}")

    # Quadros já extraídos só são reaproveitados se foram feitos com os mesmos parâmetros.
    parametros = {"quantidade": quantidade, "escala": escala, "tamanho": tamanho}
    registro = pasta_quadros / "parametros.json"
    if registro.exists() and json.loads(registro.read_text()) != parametros:
        raise ValueError(f"os quadros em {pasta_quadros} usam outros parâmetros; apague a pasta ou use outra --saida")
    registro.write_text(json.dumps(parametros))

    quadros, incompletos = {}, []
    for indice, nome in enumerate(nomes, 1):
        pronto = pasta_quadros / f"{nome}.ok"
        if pronto.exists():
            quadros[nome] = [pasta_quadros / q for q in pronto.read_text().split()]
        else:
            quadros[nome] = extrair(videos_base[nome], ler_olhos(olhos_base[nome]),
                                    pasta_quadros, quantidade, escala, tamanho)
            if quadros[nome]:
                pronto.write_text("\n".join(q.name for q in quadros[nome]))
        if len(quadros[nome]) < quantidade:
            incompletos.append(f"{nome}: {len(quadros[nome])} quadros")
        if indice % 100 == 0 or indice == len(nomes):
            print(f"{indice}/{len(nomes)} vídeos", flush=True)

    for nome, videos in conjuntos.items():
        linhas, repeticoes = escrever_csv(pasta_protocolo / f"{nome.lower()}.csv", videos, quadros,
                                          balancear and nome == "Train")
        extra = f" (vídeos reais repetidos {repeticoes}x)" if repeticoes > 1 else ""
        print(f"{nome.lower()}.csv: {linhas} linhas{extra}")
    (pasta_protocolo / "falhas.txt").write_text("\n".join(incompletos), encoding="utf-8")
    sem_nada = sum(not q for q in quadros.values())
    if incompletos:
        print(f"{len(incompletos)} vídeos com menos de {quantidade} quadros ({sem_nada} sem nenhum): ver falhas.txt")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", required=True, help="pasta com os vídeos e os .txt dos olhos")
    p.add_argument("--listas", required=True, help="pasta com Train.txt, Dev.txt e Test.txt do protocolo")
    p.add_argument("--protocolo", type=int, choices=(1, 2), required=True)
    p.add_argument("--saida", default="saidas")
    p.add_argument("--quadros", type=int, default=10, help="quadros por vídeo")
    p.add_argument("--escala", type=float, default=3.0, help="lado do recorte / distância entre os olhos")
    p.add_argument("--tamanho", type=int, default=256, help="lado da imagem salva, em pixels")
    p.add_argument("--sem-balancear", action="store_true", help="não repetir os vídeos reais no treino")
    a = p.parse_args()
    preparar(a.base, a.listas, a.protocolo, a.saida, a.quadros, a.escala, a.tamanho, not a.sem_balancear)


if __name__ == "__main__":
    main()
