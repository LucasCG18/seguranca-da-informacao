# Treino e avaliação dos três métodos

Cada script treina um método com os quadros preparados por `pipeline/` e avalia com APCER, BPCER e ACER
(limiar escolhido no Dev, nota do vídeo = média das notas dos 10 quadros). Cobre os **Protocolos I e II** e as dobras do **Protocolo 3** (parcial; ver [PROTOCOLO_3.md](../PROTOCOLO_3.md)).

| Método | Script | Explicação | Tipo de ideia |
|---|---|---|---|
| LMFD-PAD (WACV 2022) | `lmfd_pad.py` | [lmfd_pad.md](lmfd_pad.md) | frequência + imagem |
| FLIP-V (ICCV 2023) | `flip_v.py` | [flip_v.md](flip_v.md) | CLIP pré-treinado |
| SSAN-R (CVPR 2022) | `ssan_r.py` | [ssan_r.md](ssan_r.md) | conteúdo e estilo |

`comum.py` tem a parte igual para os três (leitura dos CSVs, laço de treino, melhor época pelo Dev, notas, métricas).
Cada script só define o modelo, o otimizador e a perda do seu método.

**Quem vai rodar o treino deve começar pelo [guia do treino](../GUIA_TREINO.md)**, que explica a instalação e onde colocar os arquivos baixados.

## Opções iguais para os três

```
--dados saidas                      pasta com protocolo_1/, protocolo_2/ e quadros/
--protocolo 1                       1, 2 ou 3
--dobra k                           só no protocolo 3: dobra de 1 a 6 (usa saidas/protocolo_3_k/)
--listas oulu/Protocols/Protocol_1  pasta com Dev.txt e Test.txt do protocolo
--saida resultados/...              (padrão: resultados/<método>_p<protocolo>, ou _p3_<k> no protocolo 3)
--lote N                            quadros por lote; diminuir se faltar memória na placa
--epocas N  --lr X  --paciencia N   (cada método tem seus padrões)
--workers N                         processos de leitura de imagens (0 se o Windows reclamar)
--retomar                           continua de onde parou
--max-lotes 30 --epocas 1           teste rápido de velocidade e memória, antes do treino de verdade
```

## O que sai em `resultados/<método>_p<N>/`

- `resultado.txt` e `resultado.json`: limiar, EER do Dev e APCER por tipo de ataque, BPCER e ACER no Test.
- `notas_dev.csv` e `notas_test.csv`: nota por quadro; servem para a **fusão** depois.
- `erros.csv`: vídeos errados no Test, para o relatório (quando acerta e quando erra).
- `melhor.pth`: pesos da melhor época (também necessários para a fusão por concatenação de atributos).
- `ultimo.pth`: para retomar; `log.txt`: uma linha por época (perda, EER no Dev, tempo, memória).
- Quando roda pelo script da noite (`noturno/`): `execucao.json` (duração, tentativas, comando), `ambiente.txt` (versões, placa, commit), `uso_placa.csv` (temperatura e uso da placa a cada minuto) e `saida_console.log`.

Os `.pth` não vão para o repositório. O resto vai, para a análise em [`analise/`](../analise/README.md).

A melhor época e o limiar saem só do Dev. O Test só é usado no final.

## Testes automáticos

```
pip install -r treino/requirements.txt
python -m unittest discover -s treino/testes
```

Treinam duas épocas na CPU, com imagens falsas e sem pesos pré-treinados, e conferem arquivos de saída, métricas e retomada.
**Isso não prova que funciona na placa de vídeo nem com os pesos pré-treinados**: o primeiro teste rápido (`--max-lotes 30 --epocas 1`) mostra a velocidade e a memória reais.
