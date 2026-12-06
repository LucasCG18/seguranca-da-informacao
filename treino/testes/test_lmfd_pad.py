"""Teste de ponta a ponta do treino do LMFD-PAD, na CPU, com imagens falsas e sem baixar pesos.

Precisa do PyTorch e do repositório oficial (variável LMFD_PAD_REPO). Sem eles, o teste é pulado.

    python -m unittest discover -s treino/testes
"""
import csv
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
REPO = Path(os.environ.get("LMFD_PAD_REPO", "/home/claude/meilfang/lmfd-pad"))
try:
    import torch  # noqa: F401
    TEM_TORCH = True
except ImportError:
    TEM_TORCH = False

LISTAS = {"Train": [f"1_1_{u:02d}_{a}" for u in (1, 2, 3, 4) for a in (1, 2)],
          "Dev": [f"1_1_{u}_{a}" for u in (21, 22, 23) for a in (1, 3)],
          "Test": [f"1_3_{u}_{a}" for u in (36, 37, 38) for a in (1, 4)]}


@unittest.skipUnless(TEM_TORCH and REPO.exists(), "precisa de PyTorch e do repositório oficial do LMFD-PAD")
class TreinoFim(unittest.TestCase):
    def test_treina_avalia_e_retoma(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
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

            comando = [sys.executable, str(RAIZ / "treino" / "lmfd_pad.py"), "--lmfd-repo", str(REPO),
                       "--dados", str(dados), "--protocolo", "1", "--listas", str(listas),
                       "--saida", str(raiz / "res"), "--epocas", "2", "--lote", "2", "--workers", "0",
                       "--sem-pretreino"]
            r = subprocess.run(comando, capture_output=True, text=True, timeout=900)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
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
            r2 = subprocess.run(comando + ["--retomar"], capture_output=True, text=True, timeout=900)
            self.assertEqual(r2.returncode, 0, r2.stdout[-2000:] + r2.stderr[-2000:])
            self.assertIn("Retomando depois da época 2", r2.stdout)
            self.assertNotIn("época 3:", r2.stdout)


if __name__ == "__main__":
    unittest.main()
