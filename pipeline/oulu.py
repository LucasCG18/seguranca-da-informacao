"""Regras da base OULU-NPU usadas por todo o pipeline (conforme o Readme da base)."""
import re
from pathlib import Path
from typing import NamedTuple

NOME = re.compile(r"^([1-6])_([1-3])_(\d{1,2})_([1-5])$")  # Phone_Session_User_File
CONJUNTOS = ("Train", "Dev", "Test")

# (reais, ataques) por protocolo e conjunto. No Readme da base, o teste do
# protocolo I aparece com 180 ataques; pelo total de 600 vídeos, o correto é 480.
ESPERADO = {
    1: {"Train": (240, 960), "Dev": (180, 720), "Test": (120, 480)},
    2: {"Train": (360, 720), "Dev": (270, 540), "Test": (360, 720)},
}


class Video(NamedTuple):
    nome: str
    celular: int
    sessao: int
    usuario: int
    arquivo: int

    @property
    def real(self):
        return self.arquivo == 1

    @property
    def tipo(self):
        return {1: "real", 2: "impressao", 3: "impressao", 4: "replay", 5: "replay"}[self.arquivo]


def interpretar_nome(nome):
    achado = NOME.match(nome)
    if not achado:
        raise ValueError(f"nome de vídeo fora do padrão Phone_Session_User_File: {nome!r}")
    return Video(nome, *(int(g) for g in achado.groups()))


def ler_lista(caminho):
    """Lê Train.txt, Dev.txt ou Test.txt: linhas 'rótulo,nome' (+1 real, negativo ataque)."""
    videos, vistos = [], set()
    for numero, linha in enumerate(Path(caminho).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not linha.strip():
            continue
        partes = [p.strip() for p in linha.split(",")]
        if len(partes) != 2:
            raise ValueError(f"{caminho}, linha {numero}: esperado 'rótulo,nome', veio {linha!r}")
        rotulo, nome = int(partes[0]), Path(partes[1]).stem
        video = interpretar_nome(nome)
        # O tipo de ataque vem do nome; o rótulo da lista serve de conferência.
        if (rotulo > 0) != video.real:
            raise ValueError(f"{caminho}, linha {numero}: rótulo {rotulo} não combina com o vídeo {nome}")
        if nome in vistos:
            raise ValueError(f"{caminho}, linha {numero}: vídeo repetido {nome}")
        vistos.add(nome)
        videos.append(video)
    if not videos:
        raise ValueError(f"{caminho}: lista vazia")
    return videos


def contar(videos):
    reais = sum(v.real for v in videos)
    return reais, len(videos) - reais
