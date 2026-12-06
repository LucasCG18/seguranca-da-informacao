"""Extrai quadros recortados no rosto e gera os CSVs de um protocolo.

Exemplo:
    python pipeline/preparar.py --base D:/oulu --listas D:/oulu/Protocols/Protocol_1 --protocolo 1

Gera:
    saidas/quadros/<video>_<k>.png        (compartilhados entre os protocolos)
    saidas/protocolo_1/train.csv, dev.csv, test.csv   (colunas image_path,label)
"""
import argparse
import bisect
import csv
import json
import os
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
    return ler_olhos_linhas(Path(caminho).read_text(encoding="utf-8-sig").splitlines())


def ler_olhos_linhas(linhas):
    olhos = {}
    for linha in linhas:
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


def _ler_quadros(video, escolhidos, olhos, destino, escala, tamanho, inicio_indice):
    """Lê o vídeo em sequência e salva os quadros `escolhidos`. Devolve (caminhos salvos, quadros que falharam)."""
    captura = cv2.VideoCapture(str(video))
    salvos, falhas, atual = [], [], 0
    alvo = sorted(escolhidos)
    # Leitura em sequência: pular direto para um quadro em AVI pode ser impreciso.
    while alvo and atual <= alvo[-1]:
        if not captura.grab():
            break
        if atual in escolhidos:
            ok, imagem = captura.retrieve()
            recorte = recortar(imagem, olhos[atual], escala, tamanho) if ok else None
            if recorte is None:
                falhas.append(atual)
            else:
                caminho = destino / f"{video.stem}_{inicio_indice + len(salvos)}.png"
                # imencode + write_bytes: cv2.imwrite falha calado com acentos no Windows.
                caminho.write_bytes(cv2.imencode(".png", recorte)[1].tobytes())
                salvos.append(caminho)
        atual += 1
    falhas += [q for q in alvo if q >= atual]  # quadros que o vídeo não chegou a ter
    captura.release()
    return salvos, sorted(set(falhas))


def _espaçados(candidatos, quantidade):
    posicoes = np.linspace(0, len(candidatos) - 1, min(quantidade, len(candidatos)))
    return sorted({candidatos[int(round(p))] for p in posicoes})


def _completar_olhos(olhos, total):
    """Quadros sem detecção usam os olhos do quadro detectado mais próximo (o rosto se mexe pouco)."""
    detectados = sorted(olhos)
    completo = {}
    for quadro in range(total):
        k = bisect.bisect_left(detectados, quadro)
        vizinhos = detectados[max(0, k - 1):k + 1]
        completo[quadro] = olhos[min(vizinhos, key=lambda d: abs(d - quadro))]
    return completo


def extrair(video, olhos, destino, quantidade, escala, tamanho):
    """Salva até `quantidade` quadros igualmente espaçados. Devolve os caminhos salvos.

    Se o detector de olhos acertou em menos de `quantidade` quadros, usa todos os quadros do vídeo, com os
    olhos do quadro detectado mais próximo nos demais. Se algum quadro escolhido não puder ser lido,
    tenta quadros vizinhos.
    """
    if not olhos:
        return []
    if len(olhos) < quantidade:
        captura = cv2.VideoCapture(str(video))
        total = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
        captura.release()
        if total > 0:
            olhos = _completar_olhos(olhos, total)
    candidatos = sorted(olhos)
    escolhidos = set(_espaçados(candidatos, quantidade))
    salvos, falhas = _ler_quadros(video, escolhidos, olhos, destino, escala, tamanho, 0)
    tentados = set(escolhidos)
    for _ in range(2):  # até duas rodadas extras com vizinhos dos quadros que falharam
        if len(salvos) >= min(quantidade, len(candidatos)) or not falhas:
            break
        reserva = []
        for quadro in falhas:
            livres = [c for c in candidatos if c not in tentados]
            if livres:
                reserva.append(min(livres, key=lambda c: abs(c - quadro)))
                tentados.add(reserva[-1])
        if not reserva:
            break
        novos, falhas = _ler_quadros(video, set(reserva), olhos, destino, escala, tamanho, len(salvos))
        salvos += novos
    return salvos


def escrever_csv(caminho, videos, quadros, balancear, raiz_csv=None, raiz_real=None):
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
                    if raiz_csv is not None:  # "" = caminhos relativos à pasta de saída; senão, troca o prefixo
                        relativo = Path(quadro).relative_to(raiz_real).as_posix()
                        destino = (raiz_csv.rstrip("/") + "/" if raiz_csv else "") + relativo
                    else:  # abspath não consulta o disco (resolve() faz isso a cada caminho e é lento)
                        destino = Path(os.path.abspath(quadro)).as_posix()
                    escritor.writerow([destino, rotulo])
                    linhas += 1
    return linhas, repeticoes


def preparar(base, listas, protocolo, saida, quantidade=10, escala=3.0, tamanho=256, balancear=True, raiz_csv=None):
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

    videos_base, olhos_base = indexar(base) if base else ({}, {})
    # Uma única leitura da pasta (ler milhares de arquivos pequenos um a um é lento em alguns discos).
    marcados, imagens = set(), {}
    with os.scandir(pasta_quadros) as itens:
        for item in itens:
            if item.name.endswith(".ok"):
                marcados.add(item.name[:-3])
            elif item.name.endswith(".png"):
                video, _, k = item.name[:-4].rpartition("_")
                imagens.setdefault(video, {})[int(k)] = item.name
    # Vídeos já processados (marcador .ok, ex.: lidos direto de um .tar) não precisam estar na pasta.
    faltando = [n for n in nomes if n not in marcados and (n not in videos_base or n not in olhos_base)]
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
        if nome in marcados:
            quadros[nome] = [pasta_quadros / q for _, q in sorted(imagens.get(nome, {}).items())]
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
                                          balancear and nome == "Train", raiz_csv, saida)
        extra = f" (vídeos reais repetidos {repeticoes}x)" if repeticoes > 1 else ""
        print(f"{nome.lower()}.csv: {linhas} linhas{extra}")
    (pasta_protocolo / "falhas.txt").write_text("\n".join(incompletos), encoding="utf-8")
    sem_nada = sum(not q for q in quadros.values())
    if incompletos:
        print(f"{len(incompletos)} vídeos com menos de {quantidade} quadros ({sem_nada} sem nenhum): ver falhas.txt")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default=None, help="pasta com os vídeos e os .txt dos olhos (opcional se os quadros já foram extraídos)")
    p.add_argument("--raiz-csv", default=None, help="prefixo do caminho de saida nos CSVs, se o treino rodar em outro sistema")
    p.add_argument("--relativo", action="store_true", help="CSVs com caminhos relativos à pasta --saida (portáteis entre PCs)")
    p.add_argument("--listas", required=True, help="pasta com Train.txt, Dev.txt e Test.txt do protocolo")
    p.add_argument("--protocolo", type=int, choices=(1, 2), required=True)
    p.add_argument("--saida", default="saidas")
    p.add_argument("--quadros", type=int, default=10, help="quadros por vídeo")
    p.add_argument("--escala", type=float, default=3.0, help="lado do recorte / distância entre os olhos")
    p.add_argument("--tamanho", type=int, default=256, help="lado da imagem salva, em pixels")
    p.add_argument("--sem-balancear", action="store_true", help="não repetir os vídeos reais no treino")
    a = p.parse_args()
    preparar(a.base, a.listas, a.protocolo, a.saida, a.quadros, a.escala, a.tamanho, not a.sem_balancear, "" if a.relativo else a.raiz_csv)


if __name__ == "__main__":
    main()
