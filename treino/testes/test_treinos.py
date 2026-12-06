"""Testes de ponta a ponta dos três treinos, na CPU, com imagens falsas e sem baixar pesos.

Precisam do PyTorch e dos repositórios oficiais em externos/ (git clone --recursive). Sem eles, são pulados.
O do FLIP-V também precisa de: pip install ftfy regex tqdm

    python -m unittest discover -s treino/testes
"""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
try:
    import torch
    TEM_TORCH = True
except ImportError:
    TEM_TORCH = False

LISTAS = {"Train": [f"1_{s}_{u:02d}_{a}" for s in (1, 2) for u in (1, 2) for a in (1, 2)],
          "Dev": [f"1_1_{u}_{a}" for u in (21, 22, 23) for a in (1, 3)],
          "Test": [f"1_3_{u}_{a}" for u in (36, 37, 38) for a in (1, 4)]}


def criar_dados(raiz):
    listas, dados = raiz / "listas", raiz / "saidas"
    (dados / "quadros").mkdir(parents=True)
    (dados / "protocolo_1").mkdir()
    listas.mkdir()
    gerador = np.random.default_rng(0)
    for conjunto, nomes in LISTAS.items():
        linhas_lista, linhas_csv = [], [["image_path", "label"]]
        for nome in nomes:
            real = nome.endswith("_1")
            linhas_lista.append(f"{'+1' if real else ('-1' if nome.endswith('_3') else '-2')},{nome}")
            for k in range(2):
                base = 200 if real else 40  # reais claros, ataques escuros: dá para separar
                imagem = np.clip(gerador.normal(base, 20, (256, 256, 3)), 0, 255).astype(np.uint8)
                cv2.imwrite(str(dados / "quadros" / f"{nome}_{k}.png"), imagem)
                linhas_csv.append([f"quadros/{nome}_{k}.png", "bonafide" if real else "attack"])
        (listas / f"{conjunto}.txt").write_text("\n".join(linhas_lista) + "\n")
        with open(dados / "protocolo_1" / f"{conjunto.lower()}.csv", "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(linhas_csv)
    return listas, dados


@unittest.skipUnless(TEM_TORCH, "precisa do PyTorch")
class TreinoFim(unittest.TestCase):
    def rodar(self, script, repo, exige_modulos=()):
        for modulo in exige_modulos:
            try:
                __import__(modulo)
            except ImportError:
                self.skipTest(f"falta o módulo {modulo}")
        if not (RAIZ / "externos" / repo).exists() or not any((RAIZ / "externos" / repo).iterdir()):
            self.skipTest(f"externos/{repo} vazio (git submodule update --init)")
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            listas, dados = criar_dados(raiz)
            comando = [sys.executable, str(RAIZ / "treino" / script), "--dados", str(dados), "--protocolo", "1",
                       "--listas", str(listas), "--saida", str(raiz / "res"), "--epocas", "2", "--lote", "2",
                       "--workers", "0", "--sem-pretreino"]
            r = subprocess.run(comando, capture_output=True, text=True, timeout=1500)
            self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-2500:])
            res = raiz / "res"
            for arquivo in ("melhor.pth", "ultimo.pth", "notas_dev.csv", "notas_test.csv", "resultado.json", "erros.csv"):
                self.assertTrue((res / arquivo).exists(), arquivo)
            self.assertIn("ACER", (res / "resultado.txt").read_text())

            # as notas geradas servem para o comando de métricas avulso
            m = subprocess.run([sys.executable, str(RAIZ / "pipeline" / "metricas.py"), "--listas", str(listas),
                                "--dev", str(res / "notas_dev.csv"), "--test", str(res / "notas_test.csv")],
                               capture_output=True, text=True)
            self.assertEqual(m.returncode, 0, m.stderr)

            # retomar não repete épocas já feitas
            r2 = subprocess.run(comando + ["--retomar"], capture_output=True, text=True, timeout=1500)
            self.assertEqual(r2.returncode, 0, r2.stdout[-2500:] + r2.stderr[-2500:])
            self.assertIn("Retomando depois da época 2", r2.stdout)
            self.assertNotIn("época 3:", r2.stdout)
            return r.stdout

    def test_lmfd_pad(self):
        self.rodar("lmfd_pad.py", "LMFD-PAD")

    def test_flip_v(self):
        self.rodar("flip_v.py", "FLIP", exige_modulos=("ftfy", "regex", "tqdm"))

    def test_ssan_r(self):
        saida = self.rodar("ssan_r.py", "SSAN")
        self.assertIn("Domínios (sessões) no treino: [1, 2]", saida)


class GradienteInvertido(unittest.TestCase):
    @unittest.skipUnless(TEM_TORCH, "precisa do PyTorch")
    def test_grl_inverte_o_sinal(self):
        sys.path.insert(0, str(RAIZ / "treino"))
        import ssan_r
        grl = ssan_r.InversaoDeGradiente(passos_totais=10)
        grl.passo = 10  # coeficiente perto de 1
        x = torch.ones(3, requires_grad=True)
        grl(x).sum().backward()
        self.assertTrue(bool((x.grad < -0.9).all()))


if __name__ == "__main__":
    unittest.main()
