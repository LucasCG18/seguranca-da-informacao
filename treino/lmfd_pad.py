"""Treina e avalia o LMFD-PAD (WACV 2022) nos nossos CSVs, com as métricas do nosso pipeline.

Usa o modelo oficial (vem em externos/LMFD-PAD ao clonar com --recursive).
Treino, escolha da melhor época e limiar usam só Train e Dev; o Test só entra no final.

Exemplo (Windows):
    python treino/lmfd_pad.py --lmfd-repo C:/projeto/externos/LMFD-PAD --dados C:/projeto/saidas ^
        --protocolo 1 --listas C:/projeto/oulu/Protocols/Protocol_1

Teste rápido de velocidade e memória da placa (não treina de verdade):
    ... --max-lotes 30 --epocas 1
"""
import argparse
import csv
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import metricas  # noqa: E402
import oulu  # noqa: E402

MEDIA = np.array([0.485, 0.456, 0.406], np.float32)
DESVIO = np.array([0.229, 0.224, 0.225], np.float32)


def ler_csv(caminho, raiz):
    """[(texto do caminho no CSV, caminho real, 1 = real / 0 = ataque)]"""
    itens = []
    with open(caminho, newline="", encoding="utf-8-sig") as arquivo:
        for linha in csv.DictReader(arquivo):
            rotulo = linha["label"].strip()
            if rotulo not in ("bonafide", "attack"):
                raise ValueError(f"{caminho}: rótulo inválido {rotulo!r} (esperado bonafide ou attack)")
            real = Path(linha["image_path"])
            itens.append((linha["image_path"], real if real.is_absolute() else Path(raiz) / real, int(rotulo == "bonafide")))
    if not itens:
        raise ValueError(f"{caminho}: CSV vazio")
    return itens


class Quadros(Dataset):
    def __init__(self, itens, treino):
        self.itens, self.treino = itens, treino

    def __len__(self):
        return len(self.itens)

    def __getitem__(self, i):
        _, caminho, rotulo = self.itens[i]
        # fromfile + imdecode: cv2.imread falha com acentos no caminho no Windows
        imagem = cv2.imdecode(np.fromfile(str(caminho), np.uint8), cv2.IMREAD_COLOR)
        if imagem is None:
            raise FileNotFoundError(f"não consegui abrir a imagem {caminho}")
        imagem = cv2.cvtColor(imagem, cv2.COLOR_BGR2RGB)
        if min(imagem.shape[:2]) < 224:
            imagem = cv2.resize(imagem, (224, 224))
        topo, esquerda = (imagem.shape[0] - 224) // 2, (imagem.shape[1] - 224) // 2
        imagem = imagem[topo:topo + 224, esquerda:esquerda + 224].astype(np.float32) / 255
        if self.treino:
            if random.random() < 0.5:
                imagem = imagem[:, ::-1]
            media = imagem.mean()
            imagem = np.clip(((imagem - media) * (1 + random.uniform(-.15, .15)) + media)
                             * (1 + random.uniform(-.15, .15)), 0, 1)
        imagem = (imagem - MEDIA) / DESVIO
        x = torch.from_numpy(np.ascontiguousarray(imagem.transpose(2, 0, 1)))
        return x, rotulo, torch.full((14, 14), float(rotulo)), i


def perda_focal(logits, alvo, alpha=0.5, gamma=2.0):
    bce = F.binary_cross_entropy_with_logits(logits, alvo, reduction="none")
    peso = torch.where(alvo > 0.5, 1 - alpha, alpha)
    return (peso * (1 - torch.exp(-bce)) ** gamma * bce).mean()


def criar_modelo(repo, pretreino):
    sys.path.insert(0, str(Path(repo)))
    from model.mfad import FAD_HAM_Net  # noqa: E402
    return FAD_HAM_Net(pretrain=pretreino, variant="resnet50")


@torch.no_grad()
def pontuar(modelo, itens, args, dispositivo):
    """Probabilidade de ser real para cada quadro, na ordem de `itens`."""
    modelo.eval()
    notas = np.zeros(len(itens), np.float64)
    for x, _, _, indices in DataLoader(Quadros(itens, False), batch_size=args.lote, shuffle=False,
                                       num_workers=args.workers):
        with torch.autocast(device_type=dispositivo.type, enabled=dispositivo.type == "cuda"):
            logits, _ = modelo(x.to(dispositivo))
        notas[indices.numpy()] = torch.sigmoid(logits.float().reshape(-1)).cpu().numpy()
    return notas


def notas_por_video(itens, notas):
    por_video = defaultdict(list)
    for (texto, _, _), nota in zip(itens, notas):
        por_video[Path(texto).stem.rsplit("_", 1)[0]].append(nota)
    return {video: float(np.mean(v)) for video, v in por_video.items()}


def salvar_notas(caminho, itens, notas):
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["image_path", "score"])
        for (texto, _, _), nota in zip(itens, notas):
            escritor.writerow([texto, f"{nota:.6f}"])


def avaliar_dev(modelo, itens_dev, videos_dev, args, dispositivo):
    notas = pontuar(modelo, itens_dev, args, dispositivo)
    pares = metricas.juntar(videos_dev, notas_por_video(itens_dev, notas), False, "Dev")
    return metricas.limiar_eer(pares)


def treinar(args):
    random.seed(args.semente)
    np.random.seed(args.semente)
    torch.manual_seed(args.semente)
    dispositivo = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if dispositivo.type == "cpu":
        print("AVISO: sem placa de vídeo NVIDIA com CUDA; o treino na CPU será muito lento.")
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    pasta = Path(args.dados) / f"protocolo_{args.protocolo}"
    treino, dev, teste = (ler_csv(pasta / f"{c}.csv", args.dados) for c in ("train", "dev", "test"))
    videos_dev = oulu.ler_lista(Path(args.listas) / "Dev.txt")
    videos_teste = oulu.ler_lista(Path(args.listas) / "Test.txt")

    modelo = criar_modelo(args.lmfd_repo, not args.sem_pretreino).to(dispositivo)
    otimizador = torch.optim.SGD(modelo.parameters(), lr=args.lr, momentum=0.9, nesterov=True, weight_decay=1e-4)
    agendador = torch.optim.lr_scheduler.ExponentialLR(otimizador, gamma=0.999)
    escala = torch.amp.GradScaler("cuda", enabled=dispositivo.type == "cuda")
    estado = {"epoca": 0, "melhor_eer": float("inf"), "melhor_epoca": 0, "sem_melhora": 0}
    ultimo, melhor = saida / "ultimo.pth", saida / "melhor.pth"
    if args.retomar and ultimo.exists():
        ck = torch.load(ultimo, map_location=dispositivo)
        modelo.load_state_dict(ck["modelo"])
        otimizador.load_state_dict(ck["otimizador"])
        agendador.load_state_dict(ck["agendador"])
        estado = ck["estado"]
        print(f"Retomando depois da época {estado['epoca']}.")

    carregador = DataLoader(Quadros(treino, True), batch_size=args.lote, shuffle=True, drop_last=True,
                            num_workers=args.workers, pin_memory=dispositivo.type == "cuda")
    log = open(saida / "log.txt", "a", encoding="utf-8")
    try:
        for epoca in range(estado["epoca"] + 1, args.epocas + 1):
            if estado["sem_melhora"] >= args.paciencia:
                print("Parada antecipada: sem melhora no Dev.")
                break
            modelo.train()
            peso_mapa = 100 if epoca >= 5 else 1  # como no código oficial
            inicio, perdas = time.time(), []
            for numero, (x, rotulo, mapa, _) in enumerate(carregador, 1):
                x, rotulo, mapa = x.to(dispositivo), rotulo.float().to(dispositivo), mapa.to(dispositivo)
                otimizador.zero_grad(set_to_none=True)
                with torch.autocast(device_type=dispositivo.type, enabled=dispositivo.type == "cuda"):
                    logits, mapa_prev = modelo(x)
                perda = perda_focal(logits.float().reshape(-1), rotulo) \
                    + F.smooth_l1_loss(mapa_prev.float(), mapa) * peso_mapa
                escala.scale(perda).backward()
                escala.step(otimizador)
                escala.update()
                perdas.append(perda.item())
                if args.max_lotes and numero >= args.max_lotes:
                    break
            agendador.step()
            segundos = time.time() - inicio
            memoria = f", memória máx. da placa {torch.cuda.max_memory_allocated() / 2**30:.1f} GB" \
                if dispositivo.type == "cuda" else ""
            limiar, eer = avaliar_dev(modelo, dev, videos_dev, args, dispositivo)
            estado["epoca"] = epoca
            if eer < estado["melhor_eer"]:
                estado.update(melhor_eer=eer, melhor_epoca=epoca, sem_melhora=0)
                torch.save(modelo.state_dict(), melhor)  # a melhor época fica salva em disco
            else:
                estado["sem_melhora"] += 1
            texto = (f"época {epoca}: perda {np.mean(perdas):.4f}, EER no Dev {eer:.2%}, melhor {estado['melhor_eer']:.2%} "
                     f"(época {estado['melhor_epoca']}), {segundos / 60:.1f} min, {len(perdas) * args.lote / segundos:.0f} quadros/s{memoria}")
            print(texto, flush=True)
            log.write(texto + "\n")
            log.flush()
            torch.save({"modelo": modelo.state_dict(), "otimizador": otimizador.state_dict(),
                        "agendador": agendador.state_dict(), "estado": estado}, ultimo)
    except torch.cuda.OutOfMemoryError:
        sys.exit("Faltou memória na placa de vídeo: rode de novo com --lote menor (8, 4 ou 2).")
    finally:
        log.close()

    if not melhor.exists():
        sys.exit("Nenhuma época foi concluída; não há modelo para avaliar.")
    modelo.load_state_dict(torch.load(melhor, map_location=dispositivo))
    notas_dev, notas_teste = (pontuar(modelo, itens, args, dispositivo) for itens in (dev, teste))
    salvar_notas(saida / "notas_dev.csv", dev, notas_dev)
    salvar_notas(saida / "notas_test.csv", teste, notas_teste)
    pares_dev = metricas.juntar(videos_dev, notas_por_video(dev, notas_dev), False, "Dev")
    pares_teste = metricas.juntar(videos_teste, notas_por_video(teste, notas_teste), False, "Test")
    limiar, eer = metricas.limiar_eer(pares_dev)
    resultado = metricas.avaliar(pares_teste, limiar)
    texto = metricas.relatorio(limiar, eer, resultado)
    print(f"\nMelhor época: {estado['melhor_epoca']}\n{texto}")
    (saida / "resultado.txt").write_text(f"Melhor época: {estado['melhor_epoca']}\n{texto}\n", encoding="utf-8")
    (saida / "resultado.json").write_text(json.dumps(
        {k: resultado[k] for k in ("APCER", "BPCER", "ACER")} | {"EER_dev": eer, "limiar": limiar,
         "melhor_epoca": estado["melhor_epoca"], "parametros": {k: str(v) for k, v in vars(args).items()}},
        indent=2), encoding="utf-8")
    metricas.salvar_erros(saida / "erros.csv", pares_teste, resultado)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lmfd-repo", default=str(Path(__file__).resolve().parents[1] / "externos" / "LMFD-PAD"),
                   help="pasta do repositório oficial do LMFD-PAD (padrão: externos/LMFD-PAD, vem do git clone --recursive)")
    p.add_argument("--dados", required=True, help="pasta 'saidas' gerada pelo pipeline")
    p.add_argument("--protocolo", type=int, choices=(1, 2), required=True)
    p.add_argument("--listas", required=True, help="pasta com Dev.txt e Test.txt do protocolo")
    p.add_argument("--saida", help="pasta dos resultados (padrão: resultados/lmfd_pad_p<protocolo>)")
    p.add_argument("--epocas", type=int, default=30)
    p.add_argument("--lote", type=int, default=16)
    p.add_argument("--lr", type=float, default=0.001)
    p.add_argument("--paciencia", type=int, default=6, help="para se o Dev não melhorar por tantas épocas")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--retomar", action="store_true", help="continuar de onde parou (usa saida/ultimo.pth)")
    p.add_argument("--sem-pretreino", action="store_true", help="não baixar os pesos do ResNet (só para testes)")
    p.add_argument("--max-lotes", type=int, default=0, help="limita os lotes por época (teste de velocidade)")
    args = p.parse_args()
    args.saida = args.saida or f"resultados/lmfd_pad_p{args.protocolo}"
    treinar(args)


if __name__ == "__main__":
    main()
