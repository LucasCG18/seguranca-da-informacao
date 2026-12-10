"""Parte comum dos treinos: leitura dos CSVs, laço de treino, escolha da melhor época pelo Dev,
notas por vídeo e métricas (APCER, BPCER, ACER). Cada método (LMFD-PAD, FLIP-V, SSAN-R) só define
o que é próprio dele: o modelo, o otimizador, a perda e como virar uma nota de 0 a 1 (1 = real).

Treino, escolha da melhor época e limiar usam só Train e Dev; o Test só entra no final.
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
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import metricas  # noqa: E402
import oulu  # noqa: E402

MEDIA = np.array([0.485, 0.456, 0.406], np.float32)
DESVIO = np.array([0.229, 0.224, 0.225], np.float32)
RAIZ_PROJETO = Path(__file__).resolve().parents[1]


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


def sessao_do_quadro(texto):
    """Sessão (1, 2 ou 3) do vídeo a que o quadro pertence: nome Phone_Session_User_File_quadro."""
    return int(Path(texto).stem.split("_")[1])


class Metodo:
    """O que muda de um método para outro. Os outros passos são iguais para todos."""
    nome = "metodo"
    tamanho = 224          # lado da imagem que entra na rede
    amp = True             # precisão mista na placa de vídeo (mais rápido e usa menos memória)
    padroes = dict(epocas=30, lote=16, lr=0.001, paciencia=6)

    def argumentos(self, parser):
        """Opções próprias do método."""

    def preparar(self, args, itens_treino):
        """Chamado uma vez, antes de criar o modelo (por exemplo, para definir os domínios)."""

    def criar(self, args, dispositivo, passos_totais):
        raise NotImplementedError

    def otimizador(self, modelo, args):
        """(otimizador, agendador por época)"""
        raise NotImplementedError

    def extra(self, texto, rotulo):
        """Alvo extra de cada quadro (mapa, domínio...), como tensor."""
        return torch.zeros(1)

    def passo(self, modelo, x, rotulo, extra, epoca, args):
        """Perda de um lote (já dentro do autocast)."""
        raise NotImplementedError

    def prever(self, modelo, x):
        """Probabilidade de ser real de cada quadro do lote (vetor)."""
        raise NotImplementedError


class Quadros(Dataset):
    def __init__(self, itens, treino, metodo):
        self.itens, self.treino, self.metodo = itens, treino, metodo

    def __len__(self):
        return len(self.itens)

    def __getitem__(self, i):
        texto, caminho, rotulo = self.itens[i]
        lado = self.metodo.tamanho
        # fromfile + imdecode: cv2.imread falha com acentos no caminho no Windows
        imagem = cv2.imdecode(np.fromfile(str(caminho), np.uint8), cv2.IMREAD_COLOR)
        if imagem is None:
            raise FileNotFoundError(f"não consegui abrir a imagem {caminho}")
        imagem = cv2.cvtColor(imagem, cv2.COLOR_BGR2RGB)
        if min(imagem.shape[:2]) < lado:
            imagem = cv2.resize(imagem, (lado, lado))
        topo, esquerda = (imagem.shape[0] - lado) // 2, (imagem.shape[1] - lado) // 2
        imagem = imagem[topo:topo + lado, esquerda:esquerda + lado].astype(np.float32) / 255
        if self.treino:
            if random.random() < 0.5:
                imagem = imagem[:, ::-1]
            media = imagem.mean()
            imagem = np.clip(((imagem - media) * (1 + random.uniform(-.15, .15)) + media)
                             * (1 + random.uniform(-.15, .15)), 0, 1)
        imagem = (imagem - MEDIA) / DESVIO
        x = torch.from_numpy(np.ascontiguousarray(imagem.transpose(2, 0, 1)))
        return x, rotulo, self.metodo.extra(texto, rotulo), i


@torch.no_grad()
def pontuar(metodo, modelo, itens, args, dispositivo):
    """Probabilidade de ser real para cada quadro, na ordem de `itens`."""
    modelo.eval()
    notas = np.zeros(len(itens), np.float64)
    for x, _, _, indices in DataLoader(Quadros(itens, False, metodo), batch_size=args.lote, shuffle=False,
                                       num_workers=args.workers):
        with torch.autocast(device_type=dispositivo.type, enabled=metodo.amp and dispositivo.type == "cuda"):
            prob = metodo.prever(modelo, x.to(dispositivo))
        notas[indices.numpy()] = prob.float().cpu().numpy()
    return notas


def notas_por_video(itens, notas):
    por_video = defaultdict(list)
    for (texto, _, _), nota in zip(itens, notas):
        por_video[Path(texto).stem.rsplit("_", 1)[0]].append(nota)
    return {video: float(np.mean(v)) for video, v in por_video.items()}


def salvar_pesos(objeto, caminho):
    """Grava num arquivo temporário e só então troca: se o programa cair no meio, o arquivo anterior continua bom."""
    temporario = Path(str(caminho) + ".tmp")
    torch.save(objeto, temporario)
    temporario.replace(caminho)


def salvar_notas(caminho, itens, notas):
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["image_path", "score"])
        for (texto, _, _), nota in zip(itens, notas):
            escritor.writerow([texto, f"{nota:.6f}"])


def avaliar_dev(metodo, modelo, itens_dev, videos_dev, args, dispositivo):
    notas = pontuar(metodo, modelo, itens_dev, args, dispositivo)
    pares = metricas.juntar(videos_dev, notas_por_video(itens_dev, notas), False, "Dev")
    return metricas.limiar_eer(pares)


def criar_parser(metodo, descricao):
    p = argparse.ArgumentParser(description=descricao, formatter_class=argparse.RawDescriptionHelpFormatter)
    d = metodo.padroes
    p.add_argument("--dados", required=True, help="pasta 'saidas' gerada pelo pipeline (com protocolo_N/ e quadros/)")
    p.add_argument("--protocolo", type=int, choices=(1, 2, 3), required=True)
    p.add_argument("--dobra", type=int, choices=range(1, 7),
                   help="só no protocolo 3: celular deixado de fora (dados em protocolo_3_<dobra>/)")
    p.add_argument("--listas", required=True, help="pasta com Dev.txt e Test.txt do protocolo (oulu/Protocols/Protocol_N; "
                                                     "no protocolo 3, saidas/protocolo_3_<dobra>/listas)")
    p.add_argument("--saida", help=f"pasta dos resultados (padrão: resultados/{metodo.nome}_p<protocolo>[_<dobra>])")
    p.add_argument("--epocas", type=int, default=d["epocas"])
    p.add_argument("--lote", type=int, default=d["lote"], help="quadros por lote; diminua se faltar memória na placa")
    p.add_argument("--lr", type=float, default=d["lr"])
    p.add_argument("--paciencia", type=int, default=d["paciencia"], help="para se o Dev não melhorar por tantas épocas")
    p.add_argument("--workers", type=int, default=4, help="processos que leem imagens (use 0 se o Windows reclamar)")
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--retomar", action="store_true", help="continuar de onde parou (usa saida/ultimo.pth)")
    p.add_argument("--sem-pretreino", action="store_true", help="não baixar pesos pré-treinados (só para testes)")
    p.add_argument("--max-lotes", type=int, default=0, help="limita os lotes por época (teste de velocidade)")
    metodo.argumentos(p)
    return p


def nome_do_protocolo(args):
    """'1', '2' ou '3_<dobra>': usado nos nomes das pastas de dados e de resultados."""
    if args.protocolo == 3:
        if not args.dobra:
            sys.exit("No protocolo 3, informe --dobra (1 a 6).")
        return f"3_{args.dobra}"
    if args.dobra:
        sys.exit("--dobra só vale no protocolo 3.")
    return str(args.protocolo)


def executar(metodo, args):
    rotulo = nome_do_protocolo(args)
    args.saida = args.saida or f"resultados/{metodo.nome}_p{rotulo}"
    random.seed(args.semente)
    np.random.seed(args.semente)
    torch.manual_seed(args.semente)
    dispositivo = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if dispositivo.type == "cpu":
        print("AVISO: sem placa de vídeo NVIDIA com CUDA; o treino na CPU será muito lento.")
    usar_amp = metodo.amp and dispositivo.type == "cuda"
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    pasta = Path(args.dados) / f"protocolo_{rotulo}"
    treino, dev, teste = (ler_csv(pasta / f"{c}.csv", args.dados) for c in ("train", "dev", "test"))
    videos_dev = oulu.ler_lista(Path(args.listas) / "Dev.txt")
    videos_teste = oulu.ler_lista(Path(args.listas) / "Test.txt")

    metodo.preparar(args, treino)
    passos_por_epoca = len(treino) // args.lote
    if passos_por_epoca == 0:
        sys.exit(f"--lote {args.lote} é maior que o número de quadros do treino ({len(treino)}).")
    modelo = metodo.criar(args, dispositivo, args.epocas * passos_por_epoca).to(dispositivo)
    otimizador, agendador = metodo.otimizador(modelo, args)
    escala = torch.amp.GradScaler("cuda", enabled=usar_amp)
    estado = {"epoca": 0, "melhor_eer": float("inf"), "melhor_epoca": 0, "sem_melhora": 0}
    ultimo, melhor = saida / "ultimo.pth", saida / "melhor.pth"
    if args.retomar and ultimo.exists():
        ck = torch.load(ultimo, map_location=dispositivo)
        modelo.load_state_dict(ck["modelo"])
        otimizador.load_state_dict(ck["otimizador"])
        agendador.load_state_dict(ck["agendador"])
        estado = ck["estado"]
        print(f"Retomando depois da época {estado['epoca']}.")

    carregador = DataLoader(Quadros(treino, True, metodo), batch_size=args.lote, shuffle=True, drop_last=True,
                            num_workers=args.workers, pin_memory=dispositivo.type == "cuda")
    log = open(saida / "log.txt", "a", encoding="utf-8")
    try:
        for epoca in range(estado["epoca"] + 1, args.epocas + 1):
            if estado["sem_melhora"] >= args.paciencia:
                print("Parada antecipada: sem melhora no Dev.")
                break
            modelo.train()
            inicio, perdas = time.time(), []
            for numero, (x, rotulo, extra, _) in enumerate(carregador, 1):
                x, rotulo, extra = x.to(dispositivo), rotulo.to(dispositivo), extra.to(dispositivo)
                otimizador.zero_grad(set_to_none=True)
                with torch.autocast(device_type=dispositivo.type, enabled=usar_amp):
                    perda = metodo.passo(modelo, x, rotulo, extra, epoca, args)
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
            limiar, eer = avaliar_dev(metodo, modelo, dev, videos_dev, args, dispositivo)
            estado["epoca"] = epoca
            if eer < estado["melhor_eer"]:
                estado.update(melhor_eer=eer, melhor_epoca=epoca, sem_melhora=0)
                salvar_pesos(modelo.state_dict(), melhor)  # a melhor época fica salva em disco
            else:
                estado["sem_melhora"] += 1
            texto = (f"época {epoca}: perda {np.mean(perdas):.4f}, EER no Dev {eer:.2%}, melhor {estado['melhor_eer']:.2%} "
                     f"(época {estado['melhor_epoca']}), {segundos / 60:.1f} min, {len(perdas) * args.lote / segundos:.0f} quadros/s{memoria}")
            print(texto, flush=True)
            log.write(texto + "\n")
            log.flush()
            salvar_pesos({"modelo": modelo.state_dict(), "otimizador": otimizador.state_dict(),
                        "agendador": agendador.state_dict(), "estado": estado}, ultimo)
    except torch.cuda.OutOfMemoryError:
        sys.exit("Faltou memória na placa de vídeo: rode de novo com --lote menor (8, 4 ou 2).")
    finally:
        log.close()

    if not melhor.exists():
        sys.exit("Nenhuma época foi concluída; não há modelo para avaliar.")
    modelo.load_state_dict(torch.load(melhor, map_location=dispositivo))
    notas_dev, notas_teste = (pontuar(metodo, modelo, itens, args, dispositivo) for itens in (dev, teste))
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
