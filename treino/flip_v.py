"""Treina e avalia o FLIP-V (ICCV 2023): CLIP ViT-B/16 + camada de 512 dimensões + classificador de 2 classes.

Segue o código oficial (externos/FLIP): ajuste fino de todo o ViT-B/16 do CLIP, perda de entropia cruzada,
Adam com taxa 1e-6 e decaimento de pesos 1e-6, imagens normalizadas com média/desvio do ImageNet.
O que muda em relação ao oficial: o oficial treina para generalizar entre bases (MCIO/WCS);
aqui treinamos e avaliamos dentro do OULU-NPU, nos Protocolos 1 e 2.

Exemplo (a partir da pasta do projeto):
    python treino/flip_v.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1

O primeiro uso baixa os pesos do CLIP ViT-B/16 (cerca de 330 MB) para a pasta ~/.cache/clip.
Teste rápido de velocidade e memória da placa:  ... --max-lotes 30 --epocas 1
"""
import sys
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402


class FlipV(nn.Module):
    """Mesma estrutura do `flip_v` de fas.py do repositório oficial."""

    def __init__(self, visual):
        super().__init__()
        self.backbone = visual
        self.embedder = nn.Linear(768, 512)
        self.embedder.weight.data.normal_(0, 0.005)
        self.embedder.bias.data.fill_(0.1)
        self.dropout = nn.Dropout(0.5)
        self.classificador = nn.Linear(512, 2)
        self.classificador.weight.data.normal_(0, 0.01)
        self.classificador.bias.data.fill_(0.0)

    def forward(self, x):
        atributo, _ = self.backbone.forward_full(x)
        atributo = self.dropout(F.relu(self.embedder(atributo)))
        atributo = atributo / (atributo.norm(p=2, dim=1, keepdim=True).clamp(min=1e-12) ** 0.5 * 2 ** 0.5)
        # pesos do classificador normalizados por coluna, como no oficial (l2_norm com axis=0)
        peso = self.classificador.weight
        peso = peso / peso.norm(2, 0, True)
        return F.linear(atributo, peso, self.classificador.bias)


class FlipVMetodo(comum.Metodo):
    nome = "flip_v"
    tamanho = 224
    padroes = dict(epocas=10, lote=8, lr=1e-6, paciencia=4)

    def argumentos(self, p):
        p.add_argument("--flip-repo", default=str(comum.RAIZ_PROJETO / "externos" / "FLIP"),
                       help="pasta do repositório oficial (padrão: externos/FLIP)")

    def criar(self, args, dispositivo, passos_totais):
        sys.path.insert(0, str(Path(args.flip_repo)))
        import clip  # noqa: E402  (versão do repositório oficial)
        if args.sem_pretreino:
            visual = clip.model.CLIP(512, 224, 12, 768, 16, 77, 49408, 512, 8, 12).visual
        else:
            visual = clip.load("ViT-B/16", device="cpu")[0].visual
        return FlipV(visual.float())

    def otimizador(self, modelo, args):
        otimizador = torch.optim.Adam(modelo.parameters(), lr=args.lr, weight_decay=1e-6)
        return otimizador, torch.optim.lr_scheduler.LambdaLR(otimizador, lambda _: 1.0)  # taxa constante, como no oficial

    def passo(self, modelo, x, rotulo, extra, epoca, args):
        return F.cross_entropy(modelo(x).float(), rotulo)

    def prever(self, modelo, x):
        return torch.softmax(modelo(x).float(), dim=1)[:, 1]


def main():
    metodo = FlipVMetodo()
    args = comum.criar_parser(metodo, __doc__).parse_args()
    comum.executar(metodo, args)


if __name__ == "__main__":
    main()
