"""Treina e avalia o LMFD-PAD (WACV 2022) nos nossos CSVs, com as métricas do nosso pipeline.

Usa o modelo oficial (vem em externos/LMFD-PAD ao clonar com --recursive).

Exemplo (a partir da pasta do projeto):
    python treino/lmfd_pad.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1

Teste rápido de velocidade e memória da placa (não treina de verdade):
    ... --max-lotes 30 --epocas 1
"""
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402


def perda_focal(logits, alvo, alpha=0.5, gamma=2.0):
    bce = F.binary_cross_entropy_with_logits(logits, alvo, reduction="none")
    peso = torch.where(alvo > 0.5, 1 - alpha, alpha)
    return (peso * (1 - torch.exp(-bce)) ** gamma * bce).mean()


class LmfdPad(comum.Metodo):
    nome = "lmfd_pad"
    tamanho = 224
    padroes = dict(epocas=30, lote=16, lr=0.001, paciencia=6)

    def argumentos(self, p):
        p.add_argument("--lmfd-repo", default=str(comum.RAIZ_PROJETO / "externos" / "LMFD-PAD"),
                       help="pasta do repositório oficial (padrão: externos/LMFD-PAD)")

    def criar(self, args, dispositivo, passos_totais):
        sys.path.insert(0, str(Path(args.lmfd_repo)))
        from model.mfad import FAD_HAM_Net  # noqa: E402
        return FAD_HAM_Net(pretrain=not args.sem_pretreino, variant="resnet50")

    def otimizador(self, modelo, args):
        otimizador = torch.optim.SGD(modelo.parameters(), lr=args.lr, momentum=0.9, nesterov=True, weight_decay=1e-4)
        return otimizador, torch.optim.lr_scheduler.ExponentialLR(otimizador, gamma=0.999)

    def extra(self, texto, rotulo):
        return torch.full((14, 14), float(rotulo))  # alvo do mapa 14x14: 1 para real, 0 para ataque

    def passo(self, modelo, x, rotulo, mapa, epoca, args):
        logits, mapa_prev = modelo(x)
        peso_mapa = 100 if epoca >= 5 else 1  # como no código oficial
        return perda_focal(logits.float().reshape(-1), rotulo.float()) \
            + F.smooth_l1_loss(mapa_prev.float(), mapa) * peso_mapa

    def prever(self, modelo, x):
        logits, _ = modelo(x)
        return torch.sigmoid(logits.float().reshape(-1))


def main():
    metodo = LmfdPad()
    args = comum.criar_parser(metodo, __doc__).parse_args()
    comum.executar(metodo, args)


if __name__ == "__main__":
    main()
