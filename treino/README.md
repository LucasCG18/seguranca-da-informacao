# Treino e avaliação

Esta pasta guarda os scripts que treinam cada método com os quadros preparados por `pipeline/` e avaliam com APCER, BPCER e ACER (limiar escolhido no Dev, nota do vídeo = média das notas dos quadros).

Por enquanto só o **LMFD-PAD** está pronto (`lmfd_pad.py`). FLIP-V e SSAN-R virão depois, com a mesma interface.

## Preparação (uma vez)

1. Python 3.10+ e PyTorch com CUDA, instalado pelo site do PyTorch conforme a placa.
2. `pip install opencv-python numpy`
3. Clonar o código oficial na versão testada:

```
git clone https://github.com/meilfang/LMFD-PAD
cd LMFD-PAD && git checkout 47d699a && cd ..
```

4. Ter a pasta de dados gerada por `pipeline/preparar.py`, com `protocolo_1/` e `protocolo_2/` (cada um com `train.csv`, `dev.csv`, `test.csv`) e a pasta `quadros/`. Gere os CSVs com `--relativo` para funcionarem em qualquer computador.
5. Ter as listas dos protocolos da base (`Protocol_1`, `Protocol_2`), usadas para saber o tipo de ataque de cada vídeo.

## Rodar

Teste rápido de velocidade e memória (uns minutos), antes de começar de verdade:

```
python treino/lmfd_pad.py --lmfd-repo LMFD-PAD --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1 --saida resultados/teste --max-lotes 30 --epocas 1
```

Treino completo de cada protocolo:

```
python treino/lmfd_pad.py --lmfd-repo LMFD-PAD --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/lmfd_pad.py --lmfd-repo LMFD-PAD --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
```

Se der falta de memória da placa, use `--lote 8` (ou menor). Se cair no meio, repita o mesmo comando com `--retomar`. Se o Windows reclamar dos processos de leitura, use `--workers 0`.

## O que sai (em `resultados/lmfd_pad_p<N>/`)

- `resultado.txt` e `resultado.json`: limiar, EER do Dev, APCER por tipo de ataque, BPCER e ACER no Test.
- `notas_dev.csv` e `notas_test.csv`: nota por vídeo, para a fusão depois.
- `erros.csv`: vídeos errados no Test, para o relatório (quando acerta e quando erra).
- `melhor.pth` (melhor época pelo EER no Dev) e `ultimo.pth` (para retomar).

## Detalhes do treino

SGD (lr 0,001, momentum 0,9), perda focal na classificação e SmoothL1 no mapa 14×14 (peso 1 até a época 5, depois 100, como no código oficial). A melhor época é escolhida pelo Dev, nunca pelo Test.

## Teste automático

`python -m unittest discover -s treino/testes` treina duas épocas na CPU com imagens falsas (sem pesos pré-treinados) e confere os arquivos de saída e a retomada. Precisa do PyTorch e da variável `LMFD_PAD_REPO` apontando para o clone oficial.
