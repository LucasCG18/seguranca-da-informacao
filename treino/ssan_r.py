"""Treina e avalia o SSAN-R (CVPR 2022): ResNet-18 com normalização adaptativa (AdaIN) e perda contrastiva.

Usa o modelo oficial (externos/SSAN). Perda total = entropia cruzada (real/ataque)
+ perda contrastiva de estilo + perda adversarial de domínio, como no oficial.

Diferenças em relação ao oficial (veja treino/ssan_r.md):
  - Domínio = sessão de gravação (1, 2 ou 3), porque o OULU-NPU é uma base só; no artigo o domínio é a base.
  - Camada de inversão de gradiente (GRL): a do código oficial não inverte nada nas versões atuais
    do PyTorch (é um nn.Module com `backward`, que nunca é chamado); usamos uma que funciona.
  - Não usa mapas de profundidade (a versão R não precisa deles) nem o carregador oficial do OULU.

Exemplo (a partir da pasta do projeto):
    python treino/ssan_r.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
"""
import math
import sys
import types
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402


class _Inversor(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, coeficiente):
        ctx.coeficiente = coeficiente
        return x.view_as(x)

    @staticmethod
    def backward(ctx, gradiente):
        return -ctx.coeficiente * gradiente, None


class InversaoDeGradiente(nn.Module):
    """GRL com a mesma programação do oficial: coeficiente sobe de 0 a 1 ao longo do treino."""

    def __init__(self, passos_totais, alfa=10.0):
        super().__init__()
        self.passos_totais, self.alfa, self.passo = max(passos_totais, 1), alfa, 0

    def forward(self, x):
        coeficiente = 2.0 / (1.0 + math.exp(-self.alfa * self.passo / self.passos_totais)) - 1.0
        if self.training:
            self.passo += 1
        return _Inversor.apply(x, coeficiente)


def notas_de_um_quadro(modelo, x):
    """Mesmo cálculo de `cls_x1_x1` do forward oficial, sem o segundo ramo (que só serve ao treino)."""
    x1, gama, beta, _ = modelo.cal_gamma_beta(x)
    for camada in modelo.adaIN_layers:
        x1 = camada(x1, gama, beta)
    x1 = F.adaptive_avg_pool2d(modelo.conv_final(x1), 1).reshape(x1.shape[0], -1)
    return modelo.cls_head(x1)


class SsanR(comum.Metodo):
    nome = "ssan_r"
    tamanho = 256
    amp = False  # a ResNet-18 é leve; sem precisão mista evita instabilidade nas variâncias do AdaIN
    padroes = dict(epocas=30, lote=16, lr=1e-4, paciencia=6)

    def argumentos(self, p):
        p.add_argument("--ssan-repo", default=str(comum.RAIZ_PROJETO / "externos" / "SSAN"),
                       help="pasta do repositório oficial (padrão: externos/SSAN)")
        p.add_argument("--passo-lr", type=int, default=10, help="a taxa de aprendizado cai pela metade a cada tantas épocas")

    def preparar(self, args, itens_treino):
        sessoes = sorted({comum.sessao_do_quadro(texto) for texto, _, _ in itens_treino})
        self.dominios = {sessao: i for i, sessao in enumerate(sessoes)}
        print(f"Domínios (sessões) no treino: {sessoes}")

    def extra(self, texto, rotulo):
        return torch.tensor([self.dominios.get(comum.sessao_do_quadro(texto), 0)])

    def criar(self, args, dispositivo, passos_totais):
        sys.path.insert(0, str(Path(args.ssan_repo)))
        import torchvision.models as tv
        import networks  # noqa: E402,F401
        oficial = sys.modules["networks.SSAN_R"]  # o pacote reexporta a classe com o mesmo nome do módulo

        pesos = None if args.sem_pretreino else tv.ResNet18_Weights.IMAGENET1K_V1
        # o oficial chama models.resnet18(pretrained=True); o parâmetro está obsoleto nas versões novas
        oficial.models = types.SimpleNamespace(resnet18=lambda pretrained=True: tv.resnet18(weights=pesos))
        modelo = oficial.SSAN_R(ada_num=2, max_iter=passos_totais)
        dominios = len(self.dominios)
        modelo.dis.grl_layer = InversaoDeGradiente(passos_totais)
        modelo.dis.ad_net[3] = modelo.dis.fc2 = nn.Linear(256, max(dominios, 2))
        self.usa_dominio = dominios > 1
        return modelo

    def otimizador(self, modelo, args):
        otimizador = torch.optim.Adam(modelo.parameters(), lr=args.lr, weight_decay=5e-5)
        return otimizador, torch.optim.lr_scheduler.StepLR(otimizador, step_size=args.passo_lr, gamma=0.5)

    def passo(self, modelo, x, rotulo, dominio, epoca, args):
        aleatorio = torch.randperm(x.shape[0], device=x.device)
        cls, fea_11, fea_12, dis = modelo(x, x[aleatorio])
        perda_cls = F.cross_entropy(cls, rotulo)
        mesmo = torch.where(rotulo == rotulo[aleatorio], 1.0, -1.0)
        perda_contraste = (-F.cosine_similarity(fea_11.detach(), fea_12, dim=-1) * mesmo).mean()
        perda = perda_cls + perda_contraste
        if self.usa_dominio:
            perda = perda + F.cross_entropy(dis, dominio.reshape(-1).long())
        return perda

    def prever(self, modelo, x):
        return torch.softmax(notas_de_um_quadro(modelo, x), dim=1)[:, 1]


def main():
    metodo = SsanR()
    args = comum.criar_parser(metodo, __doc__).parse_args()
    comum.executar(metodo, args)


if __name__ == "__main__":
    main()
