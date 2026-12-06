"""Extrai os quadros recortados direto dos .tar da base, sem descompactar os vídeos (a base ocupa ~105 GB).

Lê cada .tar em sequência, grava um vídeo por vez numa pasta temporária, extrai os quadros e apaga o vídeo.
Pode ser interrompido e rodado de novo: vídeos já processados (marcador .ok) são pulados.

Exemplo (um processo por .tar):
    python pipeline/extrair_de_tar.py --tar Train_files.tar --listas Protocols/Protocol_1 Protocols/Protocol_2 --saida saidas
"""
import argparse
import json
import os
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oulu  # noqa: E402
import preparar  # noqa: E402

cv2.setNumThreads(1)


def olhos_de_texto(texto):
    linhas = texto.decode("utf-8-sig").splitlines()
    return preparar.ler_olhos_linhas(linhas)


def nomes_necessarios(pastas_listas):
    nomes = set()
    for pasta in pastas_listas:
        for conjunto in oulu.CONJUNTOS:
            nomes |= {v.nome for v in oulu.ler_lista(Path(pasta) / f"{conjunto}.txt")}
    return nomes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tar", required=True)
    p.add_argument("--listas", nargs="+", required=True, help="pastas com Train.txt/Dev.txt/Test.txt dos protocolos")
    p.add_argument("--saida", default="saidas")
    p.add_argument("--quadros", type=int, default=10)
    p.add_argument("--escala", type=float, default=3.0)
    p.add_argument("--tamanho", type=int, default=256)
    p.add_argument("--refazer", nargs="*", default=[], help="nomes de vídeos a processar de novo, mesmo já tendo marcador .ok")
    p.add_argument("--temporario", default=None, help="pasta para o vídeo temporário (padrão: a do sistema)")
    a = p.parse_args()

    pasta = Path(a.saida) / "quadros"
    pasta.mkdir(parents=True, exist_ok=True)
    parametros = {"quantidade": a.quadros, "escala": a.escala, "tamanho": a.tamanho}
    registro = pasta / "parametros.json"
    if registro.exists() and json.loads(registro.read_text()) != parametros:
        raise ValueError(f"os quadros em {pasta} usam outros parâmetros; apague a pasta ou use outra --saida")
    registro.write_text(json.dumps(parametros))

    precisa = nomes_necessarios(a.listas)
    pendente, feitos, pulados, incompletos, inicio = {}, 0, 0, 0, time.time()
    with tarfile.open(a.tar, "r:") as tar, tempfile.TemporaryDirectory(dir=a.temporario) as tmp:
        for membro in tar:
            if not membro.isfile():
                continue
            caminho = Path(membro.name)
            nome, sufixo = caminho.stem, caminho.suffix.lower()
            if sufixo not in (".avi", ".txt") or nome not in precisa \
                    or ((pasta / f"{nome}.ok").exists() and nome not in a.refazer):
                pulados += sufixo == ".avi"
                continue
            pendente.setdefault(nome, {})[sufixo] = tar.extractfile(membro).read()
            if len(pendente[nome]) < 2:
                continue
            dados = pendente.pop(nome)
            video = Path(tmp) / f"{nome}.avi"
            video.write_bytes(dados[".avi"])
            try:
                salvos = preparar.extrair(video, olhos_de_texto(dados[".txt"]), pasta, a.quadros, a.escala, a.tamanho)
            finally:
                video.unlink()
            if salvos:
                (pasta / f"{nome}.ok").write_text("\n".join(q.name for q in salvos))
            incompletos += len(salvos) < a.quadros
            feitos += 1
            if feitos % 25 == 0:
                print(f"{time.strftime('%H:%M:%S')} {feitos} vídeos feitos, {pulados} pulados, "
                      f"{incompletos} incompletos, {(time.time() - inicio) / feitos:.1f} s/vídeo", flush=True)
    sobrando = [n for n, d in pendente.items()]
    print(f"FIM {a.tar}: {feitos} vídeos feitos, {pulados} pulados, {incompletos} incompletos; "
          f"{len(sobrando)} sem par .avi/.txt", flush=True)


if __name__ == "__main__":
    main()
