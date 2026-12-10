"""Fusão do LMFD-PAD, do FLIP-V e do SSAN-R, sem treinar os três de novo.

  Parte 1 (notas): usa só os notas_dev.csv e notas_test.csv de cada método. Não precisa de placa.
  Parte 2 (atributos): carrega os três melhor.pth, tira de cada vídeo o que cada rede calcula antes de
  decidir (1024 + 512 + 512 valores) e treina um classificador pequeno no Dev. Precisa dos pesos e dos quadros.

Tudo o que é ajustado (pesos, classificador, limiar) usa só o Dev. O Test só serve para medir.
Detalhes em treino/fusao.md.

Exemplos (a partir da pasta do projeto):
    python treino/fusao.py --protocolo 1 --listas oulu/Protocols/Protocol_1 --so-notas
    python treino/fusao.py --protocolo 1 --listas oulu/Protocols/Protocol_1 --dados saidas
"""
import argparse
import csv
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / "pipeline"))
import metricas  # noqa: E402
import oulu  # noqa: E402

METODOS = ("lmfd_pad", "flip_v", "ssan_r")
PRINCIPAL = "flip_v"  # o método consultado primeiro na cascata (melhor ACER individual)
REGULARIZACOES = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)
DOBRAS = 5


# ---------------------------------------------------------------- funções comuns

def pares(notas):
    return [(oulu.interpretar_nome(n), s) for n, s in notas.items()]


def avaliar_decisoes(aceita):
    """Métricas a partir de {video: True se o sistema aceitou como real}."""
    r = metricas.avaliar(pares({n: float(a) for n, a in aceita.items()}), 0.5)
    erradas = [n for n, e in r["erros"].items() if e]
    return {"APCER": r["APCER"], "BPCER": r["BPCER"], "ACER": r["ACER"],
            "APCER_impressao": r["por_tipo"]["impressao"][0] if r["por_tipo"]["impressao"] else None,
            "APCER_replay": r["por_tipo"]["replay"][0] if r["por_tipo"]["replay"] else None,
            "reais_barrados": sum(oulu.interpretar_nome(n).real for n in erradas),
            "ataques_aceitos": sum(not oulu.interpretar_nome(n).real for n in erradas)}


def perda_equilibrada(notas):
    """Entropia cruzada com reais e ataques pesando igual. Serve para desempatar no Dev."""
    reais = np.clip([s for n, s in notas.items() if oulu.interpretar_nome(n).real], 1e-7, 1 - 1e-7)
    ataques = np.clip([s for n, s in notas.items() if not oulu.interpretar_nome(n).real], 1e-7, 1 - 1e-7)
    return float(-(np.log(reais).mean() + np.log(1 - ataques).mean()) / 2)


# ---------------------------------------------------------------- parte 1: notas

def ler_notas(pasta_resultados, protocolo, conjunto, videos):
    """{metodo: {video: nota}}, na ordem da lista do protocolo."""
    saida = {}
    for m in METODOS:
        caminho = Path(pasta_resultados) / f"{m}_p{protocolo}" / f"notas_{conjunto}.csv"
        if not caminho.exists():
            raise FileNotFoundError(f"não achei {caminho}")
        juntas = metricas.juntar(videos, metricas.ler_notas(caminho), False, f"{m} {conjunto}")
        saida[m] = {v.nome: n for v, n in juntas}
    return saida


def media(notas, pesos):
    return {n: float(sum(w * notas[m][n] for m, w in pesos.items())) for n in notas[METODOS[0]]}


def escolher_pesos(dev, passos=20):
    """Pesos da média ponderada: menor EER no Dev; no empate, menor perda no Dev."""
    melhor = None
    for i, j in itertools.product(range(passos + 1), repeat=2):
        if i + j > passos:
            continue
        pesos = dict(zip(METODOS, (i / passos, j / passos, (passos - i - j) / passos)))
        combinadas = media(dev, pesos)
        _, eer = metricas.limiar_eer(pares(combinadas))
        chave = (eer, perda_equilibrada(combinadas))
        if melhor is None or chave < melhor[0]:
            melhor = (chave, pesos)
    return melhor[1]


def fusoes_de_notas(dev, test):
    """{nome: (decisões no Test, informação extra)}."""
    limiares = {m: metricas.limiar_eer(pares(dev[m]))[0] for m in METODOS}
    videos = list(test[METODOS[0]])
    aceita = {m: {n: test[m][n] > limiares[m] for n in videos} for m in METODOS}
    saida = {m: (aceita[m], {"limiar": limiares[m]}) for m in METODOS}

    def por_media(nome, pesos):
        limiar, eer = metricas.limiar_eer(pares(media(dev, pesos)))
        decisoes = {n: s > limiar for n, s in media(test, pesos).items()}
        saida[nome] = (decisoes, {"pesos": pesos, "limiar": limiar, "EER_dev": eer})

    por_media("media_simples", {m: 1 / 3 for m in METODOS})
    por_media("media_ponderada", escolher_pesos(dev))
    votos = {n: sum(aceita[m][n] for m in METODOS) for n in videos}
    saida["voto_2_de_3"] = ({n: votos[n] >= 2 for n in videos}, {})
    saida["unanimidade"] = ({n: votos[n] == 3 for n in videos}, {})

    # Cascata: o método principal decide; só na faixa de notas que o Dev não cobre outros são consultados.
    baixo = max(s for n, s in dev[PRINCIPAL].items() if not oulu.interpretar_nome(n).real)
    alto = min(s for n, s in dev[PRINCIPAL].items() if oulu.interpretar_nome(n).real)
    baixo, alto = min(baixo, alto), max(baixo, alto)
    duvida = {n for n in videos if baixo < test[PRINCIPAL][n] < alto}
    outros = [m for m in METODOS if m != PRINCIPAL]
    regras = {"voto": lambda n: votos[n] >= 2,
              "outros_dois_aprovam": lambda n: all(aceita[m][n] for m in outros),
              "rejeita": lambda n: False}
    regras.update({f"vale_{m}": (lambda n, m=m: aceita[m][n]) for m in outros})
    for nome, regra in regras.items():
        decisoes = {n: regra(n) if n in duvida else aceita[PRINCIPAL][n] for n in videos}
        saida[f"cascata_{nome}"] = (decisoes, {"faixa": [baixo, alto], "videos_em_duvida": len(duvida)})
    return saida


# ---------------------------------------------------------------- parte 2: atributos

def regressao_logistica(x, y, l2, iteracoes=50):
    """Pesos (o último é o viés). Reais e ataques têm o mesmo peso total. Newton com busca de passo."""
    a = np.hstack([x, np.ones((len(x), 1))])
    amostra = np.where(y == 1, 0.5 / y.sum(), 0.5 / (len(y) - y.sum()))
    regul = np.full(a.shape[1], l2)
    regul[-1] = 0.0

    def custo(w):
        z = a @ w
        return float(amostra @ (np.logaddexp(0, z) - y * z) + 0.5 * regul @ (w * w))

    w = np.zeros(a.shape[1])
    atual = custo(w)
    for _ in range(iteracoes):
        p = np.exp(-np.logaddexp(0, -(a @ w)))
        gradiente = a.T @ (amostra * (p - y)) + regul * w
        hessiana = (a * (amostra * p * (1 - p))[:, None]).T @ a + np.diag(regul + 1e-9)
        direcao = np.linalg.solve(hessiana, gradiente)
        passo = 1.0
        while passo > 1e-6 and custo(w - passo * direcao) > atual:
            passo /= 2
        novo = custo(w - passo * direcao)
        if atual - novo < 1e-10:
            break
        w, atual = w - passo * direcao, novo
    return w


def probabilidade(x, w):
    return np.exp(-np.logaddexp(0, -(x @ w[:-1] + w[-1])))


def dobras_por_pessoa(videos, quantas=DOBRAS):
    """Número da dobra de cada vídeo; uma pessoa fica sempre numa dobra só."""
    pessoas = sorted({oulu.interpretar_nome(n).usuario for n in videos})
    if len(pessoas) < 2:
        raise ValueError("o Dev precisa ter pelo menos duas pessoas")
    quantas = min(quantas, len(pessoas))
    de_quem = {p: i % quantas for i, p in enumerate(pessoas)}
    return np.array([de_quem[oulu.interpretar_nome(n).usuario] for n in videos])


def classificar(atributos_dev, atributos_test, videos_dev, videos_test, grupo):
    """Concatena os atributos do grupo, escolhe a regularização no Dev e decide o Test."""
    x_dev = np.hstack([atributos_dev[m] for m in grupo])
    x_test = np.hstack([atributos_test[m] for m in grupo])
    y = np.array([float(oulu.interpretar_nome(n).real) for n in videos_dev])
    dobra = dobras_por_pessoa(videos_dev)
    melhor = None
    for l2 in REGULARIZACOES:
        fora = np.zeros(len(y))
        for d in np.unique(dobra):
            w = regressao_logistica(x_dev[dobra != d], y[dobra != d], l2)
            fora[dobra == d] = probabilidade(x_dev[dobra == d], w)
        notas = dict(zip(videos_dev, fora.tolist()))
        limiar, eer = metricas.limiar_eer(pares(notas))
        chave = (eer, perda_equilibrada(notas))
        if melhor is None or chave < melhor[0]:
            melhor = (chave, l2, limiar, eer)
    _, l2, limiar, eer = melhor
    notas = probabilidade(x_test, regressao_logistica(x_dev, y, l2))
    decisoes = {n: bool(s > limiar) for n, s in zip(videos_test, notas)}
    return decisoes, {"regularizacao": l2, "limiar": limiar, "EER_dev_por_pessoa": eer,
                      "valores_por_video": x_dev.shape[1]}


def nome_do_video(texto):
    return Path(texto).stem.rsplit("_", 1)[0]


def por_video(itens, vetores, videos):
    """Média por vídeo dos atributos de cada quadro, cada quadro com norma 1."""
    vetores = vetores / np.maximum(np.linalg.norm(vetores, axis=1, keepdims=True), 1e-12)
    linhas = {}
    for i, (texto, _, _) in enumerate(itens):
        linhas.setdefault(nome_do_video(texto), []).append(i)
    faltando = [v for v in videos if v not in linhas]
    if faltando:
        raise ValueError(f"{len(faltando)} vídeos da lista sem quadros no CSV, ex.: {faltando[:3]}")
    return np.stack([vetores[linhas[v]].mean(axis=0) for v in videos])


def criar_metodo(nome):
    from flip_v import FlipVMetodo
    from lmfd_pad import LmfdPad
    from ssan_r import SsanR
    return {"lmfd_pad": LmfdPad, "flip_v": FlipVMetodo, "ssan_r": SsanR}[nome]()


def camada_dos_atributos(nome, modelo):
    """(módulo, 'entrada' ou 'saida') de onde sair o vetor usado antes da decisão."""
    if nome == "lmfd_pad":
        return modelo.cls, "entrada"      # 1024 valores
    if nome == "flip_v":
        return modelo.dropout, "saida"    # 512 valores (sem efeito de dropout na avaliação)
    return modelo.cls_head, "entrada"     # SSAN-R, 512 valores


def extrair(nome, args, conjuntos, itens_treino, dispositivo):
    """Roda um método treinado nos quadros do Dev e do Test. Devolve notas, atributos e custo."""
    import torch
    from torch.utils.data import DataLoader
    import comum

    pesos = Path(args.resultados) / f"{nome}_p{args.rotulo}" / "melhor.pth"
    if not pesos.exists():
        sys.exit(f"Não achei {pesos}. Sem os pesos, rode com --so-notas.")
    metodo = criar_metodo(nome)
    opcoes = comum.criar_parser(metodo, nome).parse_args(
        ["--dados", args.dados, "--protocolo", str(args.protocolo), "--listas", args.listas, "--sem-pretreino"]
        + (["--dobra", str(args.dobra)] if args.dobra else []))
    metodo.preparar(opcoes, itens_treino)
    modelo = metodo.criar(opcoes, dispositivo, 1)  # sem baixar pré-treino: os pesos vêm do melhor.pth
    modelo.load_state_dict(torch.load(pesos, map_location="cpu"))
    modelo.to(dispositivo).eval()

    capturado = {}
    camada, lado = camada_dos_atributos(nome, modelo)
    camada.register_forward_hook(
        lambda _, entrada, saida: capturado.update(v=entrada[0] if lado == "entrada" else saida))

    saida = {"parametros": sum(p.numel() for p in modelo.parameters())}
    quadros, inicio = 0, time.time()
    for conjunto, itens in conjuntos.items():
        notas, vetores = np.zeros(len(itens)), None
        carregador = DataLoader(comum.Quadros(itens, False, metodo), batch_size=args.lote, shuffle=False,
                                num_workers=args.workers)
        with torch.no_grad():
            for x, _, _, indices in carregador:
                with torch.autocast(device_type=dispositivo.type, enabled=metodo.amp and dispositivo.type == "cuda"):
                    prob = metodo.prever(modelo, x.to(dispositivo))
                v = capturado["v"].float().reshape(len(indices), -1).cpu().numpy()
                if vetores is None:
                    vetores = np.zeros((len(itens), v.shape[1]), np.float32)
                vetores[indices.numpy()] = v
                notas[indices.numpy()] = prob.float().cpu().numpy()
        saida[conjunto] = (notas, vetores)
        quadros += len(itens)
        print(f"  {nome}: {conjunto} pronto ({len(itens)} quadros)", flush=True)
    saida["segundos"] = time.time() - inicio
    saida["quadros_por_segundo"] = quadros / saida["segundos"]
    del modelo
    if dispositivo.type == "cuda":
        torch.cuda.empty_cache()
    return saida


def conferir_notas(nome, conjunto, itens, notas, salvas, tolerancia):
    """As notas refeitas têm de bater com as do treino; se não, os pesos ou os quadros são outros."""
    refeitas = {}
    for (texto, _, _), nota in zip(itens, notas):
        refeitas.setdefault(nome_do_video(texto), []).append(nota)
    diferenca = max(abs(float(np.mean(v)) - salvas[n]) for n, v in refeitas.items())
    print(f"  {nome} {conjunto}: maior diferença para as notas do treino = {diferenca:.5f}")
    return diferenca <= tolerancia


def fusao_de_atributos(args, videos_dev, videos_test, dev_notas, test_notas):
    import torch
    import comum

    dispositivo = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if dispositivo.type == "cpu":
        print("AVISO: sem placa de vídeo NVIDIA com CUDA; a extração na CPU será lenta.")
    pasta = Path(args.dados) / f"protocolo_{args.rotulo}"
    treino, dev, test = (comum.ler_csv(pasta / f"{c}.csv", args.dados) for c in ("train", "dev", "test"))
    conjuntos = {"dev": dev, "test": test}
    nomes_dev, nomes_test = [v.nome for v in videos_dev], [v.nome for v in videos_test]

    atributos = {"dev": {}, "test": {}}
    custo = {}
    for m in METODOS:
        r = extrair(m, args, conjuntos, treino, dispositivo)
        for conjunto, salvas in (("dev", dev_notas[m]), ("test", test_notas[m])):
            notas, vetores = r[conjunto]
            if not conferir_notas(m, conjunto, conjuntos[conjunto], notas, salvas, args.tolerancia):
                if not args.ignorar_divergencia:
                    sys.exit(f"As notas de {m} ({conjunto}) não batem com as salvas pelo treino. Confira se o "
                             "melhor.pth e os quadros são os mesmos, ou use --ignorar-divergencia e anote isso.")
        atributos["dev"][m] = por_video(dev, r["dev"][1], nomes_dev)
        atributos["test"][m] = por_video(test, r["test"][1], nomes_test)
        custo[m] = {k: r[k] for k in ("parametros", "segundos", "quadros_por_segundo")}

    grupos = [METODOS] + list(itertools.combinations(METODOS, 2)) + [(m,) for m in METODOS]
    saida = {}
    for grupo in grupos:
        nome = "atributos_" + "+".join(grupo)
        saida[nome] = classificar(atributos["dev"], atributos["test"], nomes_dev, nomes_test, grupo)
        print(f"  {nome} pronto", flush=True)
    return saida, custo


# ---------------------------------------------------------------- programa

def tabela(resultados):
    linhas = [f"{'combinação':<40}{'APCER':>8}{'BPCER':>8}{'ACER':>8}{'reais barrados':>16}{'ataques aceitos':>17}"]
    for nome, r in resultados.items():
        linhas.append(f"{nome:<40}{r['APCER']:>8.2%}{r['BPCER']:>8.2%}{r['ACER']:>8.2%}"
                      f"{r['reais_barrados']:>16}{r['ataques_aceitos']:>17}")
    return "\n".join(linhas)


def criar_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--protocolo", type=int, choices=(1, 2, 3), required=True)
    p.add_argument("--dobra", type=int, choices=range(1, 7), help="só no protocolo 3 (celular deixado de fora)")
    p.add_argument("--listas", required=True, help="pasta com Dev.txt e Test.txt do protocolo (no 3: saidas/protocolo_3_<dobra>/listas)")
    p.add_argument("--dados", help="pasta 'saidas' com os quadros (necessária sem --so-notas)")
    p.add_argument("--resultados", default="resultados", help="pasta com <método>_p<N>/")
    p.add_argument("--saida", help="padrão: <resultados>/fusao_p<N> (com --so-notas, fusao_notas_p<N>)")
    p.add_argument("--so-notas", action="store_true", help="só a parte 1; não usa pesos, quadros nem PyTorch")
    p.add_argument("--lote", type=int, default=16, help="quadros por lote; diminua se faltar memória na placa")
    p.add_argument("--workers", type=int, default=4, help="processos que leem imagens (0 se o Windows reclamar)")
    p.add_argument("--tolerancia", type=float, default=0.02,
                   help="maior diferença aceita entre a nota refeita e a salva, por vídeo")
    p.add_argument("--ignorar-divergencia", action="store_true")
    return p


def main():
    args = criar_parser().parse_args()
    if not args.so_notas and not args.dados:
        sys.exit("Informe --dados (pasta 'saidas') ou use --so-notas.")
    if (args.protocolo == 3) != bool(args.dobra):
        sys.exit("--dobra (1 a 6) é obrigatória no protocolo 3 e só vale nele.")
    args.rotulo = f"3_{args.dobra}" if args.protocolo == 3 else str(args.protocolo)
    prefixo = "fusao_notas" if args.so_notas else "fusao"
    saida = Path(args.saida or Path(args.resultados) / f"{prefixo}_p{args.rotulo}")

    videos_dev = oulu.ler_lista(Path(args.listas) / "Dev.txt")
    videos_test = oulu.ler_lista(Path(args.listas) / "Test.txt")
    dev = ler_notas(args.resultados, args.rotulo, "dev", videos_dev)
    test = ler_notas(args.resultados, args.rotulo, "test", videos_test)

    decisoes = fusoes_de_notas(dev, test)
    custo = {}
    if not args.so_notas:
        de_atributos, custo = fusao_de_atributos(args, videos_dev, videos_test, dev, test)
        decisoes.update(de_atributos)

    resultados = {nome: avaliar_decisoes(d) | extra for nome, (d, extra) in decisoes.items()}
    titulo = f"3, dobra {args.dobra} (parcial)" if args.protocolo == 3 else args.rotulo
    texto = f"Protocolo {titulo}\n{tabela(resultados)}"
    for m, c in custo.items():
        texto += (f"\n{m}: {c['parametros'] / 1e6:.1f} milhões de parâmetros, "
                  f"{c['quadros_por_segundo']:.0f} quadros/s na extração")
    print("\n" + texto)

    saida.mkdir(parents=True, exist_ok=True)
    (saida / "resultado.txt").write_text(texto + "\n", encoding="utf-8")
    (saida / "resultado.json").write_text(json.dumps(
        {"protocolo": args.protocolo, "dobra": args.dobra, "resultados": resultados, "custo": custo}, indent=2), encoding="utf-8")
    with open(saida / "decisoes_test.csv", "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["video", "tipo"] + [f"errou_{n}" for n in decisoes])
        for v in videos_test:
            escritor.writerow([v.nome, v.tipo] + [int(d[v.nome] != v.real) for d, _ in decisoes.values()])
    print(f"\nSalvo em {saida}")


if __name__ == "__main__":
    main()
