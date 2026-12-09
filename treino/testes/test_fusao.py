"""Testes da fusão com dados falsos.

    python -m unittest discover -s treino/testes

Os testes das contas só precisam do NumPy. O de ponta a ponta precisa do PyTorch, do OpenCV e dos
repositórios oficiais em externos/ (e de ftfy, regex e tqdm para o FLIP-V); sem eles, é pulado.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "treino"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fusao  # noqa: E402

TEM_TUDO = all(importlib.util.find_spec(m) for m in ("torch", "torchvision", "cv2", "ftfy", "regex", "tqdm")) \
    and all((RAIZ / "externos" / r).exists() and any((RAIZ / "externos" / r).iterdir())
            for r in ("LMFD-PAD", "FLIP", "SSAN"))


class Contas(unittest.TestCase):
    def test_pessoa_fica_numa_dobra_so(self):
        videos = [f"{c}_1_{u}_{a}" for c in (1, 2) for u in range(21, 36) for a in (1, 2)]
        dobra = fusao.dobras_por_pessoa(videos)
        for u in range(21, 36):
            self.assertEqual(len({d for v, d in zip(videos, dobra) if v.split("_")[2] == str(u)}), 1)
        self.assertEqual(len(set(dobra)), fusao.DOBRAS)

    def test_logistica_separa(self):
        gerador = np.random.default_rng(0)
        y = np.array([1.0] * 20 + [0.0] * 80)
        x = gerador.normal(0, 0.1, (100, 5))
        x[:, 2] += np.where(y == 1, 1.0, -1.0)
        p = fusao.probabilidade(x, fusao.regressao_logistica(x, y, 1e-3))
        self.assertGreater(p[y == 1].min(), p[y == 0].max())

    def test_cascata_so_muda_os_videos_em_duvida(self):
        dev_v = ["1_1_21_1", "1_1_22_1", "1_1_21_2", "1_1_22_4"]
        dev = {m: dict(zip(dev_v, (0.9, 0.8, 0.2, 0.1))) for m in fusao.METODOS}
        test_v = ["1_1_36_1", "1_1_36_2", "1_1_36_4"]
        test = {m: dict(zip(test_v, (0.9, 0.1, 0.1))) for m in fusao.METODOS}
        test["flip_v"] = dict(zip(test_v, (0.9, 0.7, 0.1)))  # 0,7 está entre 0,2 e 0,8: dúvida
        saida = fusao.fusoes_de_notas(dev, test)
        decisoes, extra = saida["cascata_vale_lmfd_pad"]
        self.assertEqual(extra["videos_em_duvida"], 1)
        self.assertEqual(decisoes, {"1_1_36_1": True, "1_1_36_2": False, "1_1_36_4": False})
        self.assertTrue(saida["flip_v"][0]["1_1_36_2"])  # sozinho, o principal erraria esse ataque


@unittest.skipUnless(TEM_TUDO, "precisa de PyTorch, OpenCV, ftfy, regex, tqdm e dos repositórios em externos/")
class PontaAPonta(unittest.TestCase):
    def test_treina_os_tres_e_funde(self):
        from test_treinos import criar_dados

        def rodar(comando):
            r = subprocess.run([sys.executable] + comando, capture_output=True, text=True, timeout=1500,
                               encoding="utf-8", env=dict(__import__("os").environ, PYTHONUTF8="1"))
            self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-2500:])
            return r.stdout

        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            listas, dados = criar_dados(raiz)
            resultados = raiz / "resultados"
            comuns = ["--protocolo", "1", "--listas", str(listas), "--dados", str(dados)]
            for m in fusao.METODOS:
                rodar([str(RAIZ / "treino" / f"{m}.py"), *comuns, "--saida", str(resultados / f"{m}_p1"),
                       "--epocas", "1", "--lote", "2", "--workers", "0", "--sem-pretreino"])
            texto = rodar([str(RAIZ / "treino" / "fusao.py"), *comuns, "--resultados", str(resultados),
                           "--lote", "2", "--workers", "0"])
            self.assertIn("atributos_lmfd_pad+flip_v+ssan_r", texto)
            r = json.loads((resultados / "fusao_p1" / "resultado.json").read_text(encoding="utf-8"))
            tres = r["resultados"]["atributos_lmfd_pad+flip_v+ssan_r"]
            self.assertEqual(tres["valores_por_video"], 2048)
            self.assertTrue((resultados / "fusao_p1" / "decisoes_test.csv").exists())


if __name__ == "__main__":
    unittest.main()
