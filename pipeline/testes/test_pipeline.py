"""Testes com uma base falsa, gerada na hora (não precisa da OULU-NPU).

    python -m unittest discover -s pipeline/testes
"""
import contextlib
import csv
import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
import metricas  # noqa: E402
import oulu  # noqa: E402
import preparar  # noqa: E402

OLHO_E, OLHO_D = (130, 100), (190, 100)


def composicao(protocolo, conjunto):
    """Vídeos de cada conjunto, montados pela tabela do Readme da base."""
    usuarios = {"Train": range(1, 21), "Dev": range(21, 36), "Test": range(36, 56)}[conjunto]
    if protocolo == 1:
        sessoes, arquivos = ((3,) if conjunto == "Test" else (1, 2)), (1, 2, 3, 4, 5)
    else:
        sessoes, arquivos = (1, 2, 3), ((1, 3, 5) if conjunto == "Test" else (1, 2, 4))
    return [f"{c}_{s}_{u:02d}_{a}" for c in range(1, 7) for s in sessoes for u in usuarios for a in arquivos]


def escrever_lista(caminho, nomes):
    linhas = []
    for nome in nomes:
        v = oulu.interpretar_nome(nome)
        rotulo = "+1" if v.real else ("-1" if v.tipo == "impressao" else "-2")
        linhas.append(f"{rotulo},{nome}")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def criar_video(pasta, nome, quadros=15, falhas=()):
    escritor = cv2.VideoWriter(str(pasta / f"{nome}.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 240))
    for _ in range(quadros):
        imagem = np.full((240, 320, 3), 80, np.uint8)
        cv2.circle(imagem, OLHO_E, 6, (0, 0, 255), -1)
        cv2.circle(imagem, OLHO_D, 6, (0, 255, 0), -1)
        escritor.write(imagem)
    escritor.release()
    linhas = [f"{i},0,0,0,0" if i in falhas else f"{i},{OLHO_E[0]},{OLHO_E[1]},{OLHO_D[0]},{OLHO_D[1]}"
              for i in range(quadros)]
    (pasta / f"{nome}.txt").write_text("\n".join(linhas), encoding="utf-8")


def par(nome, nota):
    return oulu.interpretar_nome(nome), nota


class Listas(unittest.TestCase):
    def test_composicao_bate_com_a_tabela(self):
        for protocolo, conjuntos in oulu.ESPERADO.items():
            for conjunto, esperado in conjuntos.items():
                videos = [oulu.interpretar_nome(n) for n in composicao(protocolo, conjunto)]
                self.assertEqual(oulu.contar(videos), esperado, (protocolo, conjunto))

    def test_rotulo_incoerente_e_recusado(self):
        with tempfile.TemporaryDirectory() as d:
            lista = Path(d) / "Test.txt"
            lista.write_text("+1,1_1_36_2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                oulu.ler_lista(lista)


class Metricas(unittest.TestCase):
    def test_apcer_e_o_pior_ataque(self):
        pares = [par(f"1_1_{u}_1", n) for u, n in zip(range(36, 40), (0.9, 0.8, 0.7, 0.2))]
        pares += [par(f"1_1_{u}_2", n) for u, n in zip(range(36, 40), (0.9, 0.1, 0.1, 0.1))]
        pares += [par(f"1_1_{u}_4", n) for u, n in zip(range(36, 40), (0.9, 0.8, 0.1, 0.1))]
        r = metricas.avaliar(pares, 0.5)
        self.assertAlmostEqual(r["BPCER"], 0.25)
        self.assertAlmostEqual(r["por_tipo"]["impressao"][0], 0.25)
        self.assertAlmostEqual(r["APCER"], 0.50)  # replay é o pior; juntando daria 0,375
        self.assertAlmostEqual(r["ACER"], 0.375)

    def test_limiar_separacao_perfeita(self):
        pares = [par("1_1_21_1", 0.9), par("1_1_22_1", 0.8), par("1_1_21_2", 0.2), par("1_1_21_4", 0.4)]
        limiar, eer = metricas.limiar_eer(pares)
        self.assertAlmostEqual(limiar, 0.6)
        self.assertEqual(eer, 0)

    def test_limiar_com_sobreposicao(self):
        reais = [par(f"1_1_{u}_1", n) for u, n in zip(range(21, 25), (0.3, 0.6, 0.7, 0.8))]
        ataques = [par(f"1_1_{u}_2", n) for u, n in zip(range(21, 25), (0.1, 0.2, 0.4, 0.65))]
        limiar, eer = metricas.limiar_eer(reais + ataques)
        self.assertAlmostEqual(eer, 0.25)
        self.assertTrue(0.4 < limiar < 0.6)

    def test_video_sem_nota_gera_erro(self):
        videos = [oulu.interpretar_nome("1_1_36_1"), oulu.interpretar_nome("1_1_36_2")]
        with self.assertRaises(ValueError):
            metricas.juntar(videos, {"1_1_36_1": 0.9}, False, "Test")


class PontaAPonta(unittest.TestCase):
    def test_preparar_e_avaliar(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            base, listas, saida = raiz / "base", raiz / "listas", raiz / "saidas"
            base.mkdir()
            listas.mkdir()
            nomes = {"Train": ["1_1_01_1", "1_1_01_2", "1_1_01_3", "1_1_01_4", "1_1_01_5"],
                     "Dev": ["1_1_21_1", "1_1_21_2", "1_1_21_4"],
                     "Test": ["1_3_36_1", "1_3_36_2", "1_3_36_4"]}
            for conjunto, lista in nomes.items():
                escrever_lista(listas / f"{conjunto}.txt", lista)
                for nome in lista:
                    criar_video(base, nome, falhas=(0, 1, 2) if nome == "1_1_01_2" else ())

            with contextlib.redirect_stdout(io.StringIO()):
                preparar.preparar(base, listas, 1, saida)
                preparar.preparar(base, listas, 1, saida)  # segunda vez reaproveita os quadros

            with open(saida / "protocolo_1" / "train.csv", newline="") as f:
                linhas = list(csv.reader(f))
            self.assertEqual(linhas[0], ["image_path", "label"])
            self.assertEqual({l[1] for l in linhas[1:]}, {"bonafide", "attack"})  # sem espaços
            self.assertEqual(sum(l[1] == "bonafide" for l in linhas[1:]), 40)  # 1 real repetido 4x
            self.assertEqual(sum(l[1] == "attack" for l in linhas[1:]), 40)

            # O recorte tem 256x256 e os olhos caem onde a conta prevê.
            imagem = cv2.imread(linhas[1][0])
            self.assertEqual(imagem.shape, (256, 256, 3))
            fator = 256 / 180  # lado do recorte = 3 x 60 px
            for (x, y), canal in ((OLHO_E, 2), (OLHO_D, 1)):
                px, py = int((x - (160 - 90)) * fator), int((y - (130 - 90)) * fator)
                self.assertGreater(int(imagem[py, px, canal]), 200)

            # Notas por quadro viram média por vídeo; roda o comando completo.
            for conjunto in ("dev", "test"):
                with open(saida / "protocolo_1" / f"{conjunto}.csv", newline="") as f:
                    quadros = list(csv.DictReader(f))
                with open(raiz / f"notas_{conjunto}.csv", "w", newline="") as f:
                    escritor = csv.writer(f)
                    escritor.writerow(["image_path", "score"])
                    for q in quadros:
                        escritor.writerow([q["image_path"], 0.9 if q["label"] == "bonafide" else 0.1])
            resultado = subprocess.run(
                [sys.executable, str(PIPELINE / "metricas.py"), "--listas", str(listas),
                 "--dev", str(raiz / "notas_dev.csv"), "--test", str(raiz / "notas_test.csv"),
                 "--erros", str(raiz / "erros.csv")], capture_output=True, text=True)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertIn("ACER = 0.00%", resultado.stdout)


class LendoDeTar(unittest.TestCase):
    def test_extrai_do_tar_e_gera_csv_com_prefixo_do_windows(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            base, listas, saida = raiz / "base", raiz / "listas", raiz / "saidas"
            base.mkdir()
            listas.mkdir()
            nomes = {"Train": ["1_1_01_1", "1_1_01_2"], "Dev": ["1_1_21_1", "1_1_21_4"], "Test": ["1_3_36_1", "1_3_36_3"]}
            for conjunto, lista in nomes.items():
                escrever_lista(listas / f"{conjunto}.txt", lista)
                for nome in lista:
                    criar_video(base, nome)
            criar_video(base, "1_1_02_1")  # vídeo que nenhuma lista pede: deve ser ignorado
            with tarfile.open(raiz / "tudo.tar", "w") as tar:
                for arquivo in sorted(base.iterdir()):
                    tar.add(arquivo, arcname=f"Pasta/{arquivo.name}")
            comando = [sys.executable, str(PIPELINE / "extrair_de_tar.py"), "--tar", str(raiz / "tudo.tar"),
                       "--listas", str(listas), "--saida", str(saida)]
            for _ in range(2):  # a segunda rodada pula o que já foi feito
                r = subprocess.run(comando, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("0 vídeos feitos", r.stdout)
            self.assertFalse((saida / "quadros" / "1_1_02_1.ok").exists())
            with contextlib.redirect_stdout(io.StringIO()):
                preparar.preparar(None, listas, 1, saida, raiz_csv="C:/Users/Fulano/projeto/saidas")
            with open(saida / "protocolo_1" / "dev.csv", newline="") as f:
                linhas = list(csv.reader(f))
            self.assertEqual(len(linhas) - 1, 20)
            self.assertTrue(all(l[0].startswith("C:/Users/Fulano/projeto/saidas/quadros/1_1_") for l in linhas[1:]))
            with contextlib.redirect_stdout(io.StringIO()):
                preparar.preparar(None, listas, 1, saida, raiz_csv="")
            with open(saida / "protocolo_1" / "dev.csv", newline="") as f:
                linhas = list(csv.reader(f))
            self.assertTrue(all(l[0].startswith("quadros/1_1_") for l in linhas[1:]))


class DeteccaoFalhando(unittest.TestCase):
    def test_pouca_deteccao_usa_olhos_do_quadro_mais_proximo(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = Path(d)
            criar_video(pasta, "1_1_30_2", quadros=40, falhas=set(range(40)) - {3, 20})
            salvos = preparar.extrair(pasta / "1_1_30_2.avi", preparar.ler_olhos(pasta / "1_1_30_2.txt"),
                                      pasta, 10, 3.0, 256)
            self.assertEqual(len(salvos), 10)
            self.assertTrue(all(cv2.imread(str(s)).shape == (256, 256, 3) for s in salvos))

    def test_sem_nenhuma_deteccao_nao_gera_quadros(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = Path(d)
            criar_video(pasta, "1_1_30_2", quadros=20, falhas=set(range(20)))
            self.assertEqual(preparar.extrair(pasta / "1_1_30_2.avi", {}, pasta, 10, 3.0, 256), [])

    def test_quadro_ilegivel_e_trocado_por_vizinho(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = Path(d)
            criar_video(pasta, "1_1_30_2", quadros=30)
            olhos = preparar.ler_olhos(pasta / "1_1_30_2.txt")
            olhos[29] = (-500, -500, -440, -500)  # fora da imagem: o recorte desse quadro falha
            salvos = preparar.extrair(pasta / "1_1_30_2.avi", olhos, pasta, 10, 3.0, 256)
            self.assertEqual(len(salvos), 10)
            self.assertEqual(len({s.name for s in salvos}), 10)


if __name__ == "__main__":
    unittest.main()
