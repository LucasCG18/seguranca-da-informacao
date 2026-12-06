# Guia de quem vai rodar o treino

Passo a passo para treinar os três métodos (LMFD-PAD, FLIP-V e SSAN-R) nos Protocolos I e II do OULU-NPU.
Tudo foi escrito para Windows com placa NVIDIA (RTX 3050). **Ninguém rodou isso na placa ainda**: o primeiro teste rápido (passo 5) é a verdade sobre velocidade e memória.

## 1. O que você precisa baixar

| O quê | De onde | Para onde vai |
|---|---|---|
| Código do projeto | `git clone --recursive https://github.com/LucasCG18/seguranca-da-informacao` | `C:\projeto\seguranca-da-informacao\` (evite acentos e espaços no caminho) |
| Dados preparados (zip pelo Drive, link enviado pelo Lucas) | Drive | descompactar **dentro** da pasta do projeto, como abaixo |

Se clonou sem `--recursive`: `git submodule update --init` (baixa os códigos oficiais para `externos/`).

**A base OULU-NPU não pode ser repassada a quem não assinou o termo de uso (EULA).** O zip só deve ser aberto por quem está coberto pelo EULA do grupo. Não coloque os dados no GitHub nem em links públicos.

## 2. Onde deixar os arquivos

Depois de clonar e descompactar o zip, a pasta deve ficar assim (confira!):

```
C:\projeto\seguranca-da-informacao\
├── externos\                  (vem do git: LMFD-PAD, FLIP, SSAN)
├── pipeline\  treino\         (vem do git)
├── saidas\                    <-- do zip
│   ├── quadros\               (cerca de 40 mil imagens PNG)
│   ├── protocolo_1\           (train.csv, dev.csv, test.csv)
│   └── protocolo_2\           (train.csv, dev.csv, test.csv)
└── oulu\
    └── Protocols\             <-- do zip
        ├── Protocol_1\        (Train.txt, Dev.txt, Test.txt)
        └── Protocol_2\
```

Se o zip já abrir com `saidas\` e `oulu\` dentro, é só extrair na pasta do projeto. Os vídeos originais (os `.tar` de 100 GB) **não** são necessários.

## 3. Instalar (uma vez)

No PowerShell, na pasta do projeto:

```
nvidia-smi
python -m venv .venv
.venv\Scripts\activate
```

1. `nvidia-smi` mostra a placa e a memória dela (anote a memória total).
2. Instale o PyTorch com CUDA pelo comando que o site https://pytorch.org/get-started/locally/ gera para o seu Windows (escolha Pip e a versão de CUDA que o `nvidia-smi` aceita).
3. Depois: `pip install -r pipeline/requirements.txt -r treino/requirements.txt`

Confira: `python -c "import torch; print(torch.cuda.is_available())"` deve imprimir `True`.

## 4. Conferir os dados (1 minuto)

```
python -m unittest discover -s pipeline/testes
python -c "import cv2; print(cv2.imread('saidas/quadros/1_1_01_1_0.png').shape)"
```

O segundo deve imprimir `(256, 256, 3)`. Abra também 3 ou 4 imagens de `saidas\quadros\` e veja se o rosto está centralizado.

## 5. Teste rápido de cada método (uns minutos cada)

Mostra se roda, quantos quadros por segundo e quanta memória da placa. Depois dele, os treinos de verdade.

```
python treino/lmfd_pad.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1 --saida resultados/teste_lmfd --max-lotes 30 --epocas 1
python treino/flip_v.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1 --saida resultados/teste_flip --max-lotes 30 --epocas 1
python treino/ssan_r.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1 --saida resultados/teste_ssan --max-lotes 30 --epocas 1
```

Cada um imprime no fim da época uma linha como `... 12.3 min, 45 quadros/s, memória máx. da placa 4.2 GB`. **Mande essas três linhas ao Lucas.**
Se aparecer "Faltou memória na placa": repita com `--lote 8`, `--lote 4`... (o FLIP-V é o mais pesado).
Se der erro de processos no Windows: acrescente `--workers 0`.
O FLIP-V baixa os pesos do CLIP (330 MB) e o LMFD/SSAN baixam pesos do ImageNet na primeira vez; precisa de internet.

## 6. Treino de verdade

Um comando por método e protocolo (6 no total). Cada um pode levar de 1 a algumas horas. Deixe o computador ligado, com a suspensão desativada.

```
python treino/lmfd_pad.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/lmfd_pad.py --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
python treino/flip_v.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/flip_v.py   --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
python treino/ssan_r.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/ssan_r.py   --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
```

Se o computador desligar ou o programa cair, rode o **mesmo comando** com `--retomar` no fim: ele continua da última época.
Com `--lote` menor no teste rápido, use o mesmo `--lote` aqui.

Cada método tem a sua explicação, com o que o script faz e as diferenças em relação ao código oficial:
[LMFD-PAD](treino/lmfd_pad.md), [FLIP-V](treino/flip_v.md), [SSAN-R](treino/ssan_r.md).

## 7. O que devolver

Em `resultados\<método>_p<protocolo>\` (por exemplo, `resultados\flip_v_p1\`) ficam:

- `resultado.txt` e `resultado.json`: **o resultado** (APCER, BPCER, ACER).
- `erros.csv`, `notas_dev.csv`, `notas_test.csv`, `log.txt`: para o relatório e para a fusão.
- `melhor.pth`: pesos do melhor modelo (precisa para a fusão; arquivo grande, mande pelo Drive, não pelo GitHub).

Mande **a pasta `resultados` inteira** (compactada) ao Lucas. Os `.txt` e `.json` também podem ir para o GitHub com `git add resultados/*/resultado.* && git commit && git push`.

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| `torch.cuda.is_available()` dá `False` | instalou o PyTorch sem CUDA; refaça o passo 3.2 com o comando do site |
| `Faltou memória na placa` | `--lote` menor |
| erro com `DataLoader` / `spawn` / `Broken pipe` | `--workers 0` |
| `ModuleNotFoundError: clip`/`ftfy` | `pip install -r treino/requirements.txt` e conferir se `externos\FLIP` não está vazia |
| `externos\LMFD-PAD` vazia | `git submodule update --init` |
| `FileNotFoundError` em uma imagem | a pasta `saidas\quadros` não está no lugar certo (passo 2) |
