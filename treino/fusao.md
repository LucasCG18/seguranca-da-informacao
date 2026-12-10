# Fusão dos três métodos

Combina o LMFD-PAD, o FLIP-V e o SSAN-R **já treinados**. Nenhum dos três é treinado de novo.

## Como rodar (na máquina que treinou)

É preciso ter, na pasta do projeto:

- `resultados\<método>_p<N>\melhor.pth` das seis execuções;
- `saidas\` (os mesmos quadros usados no treino);
- `oulu\Protocols\`.

```
python -m unittest discover -s treino/testes -p test_fusao.py
python treino/fusao.py --protocolo 1 --listas oulu/Protocols/Protocol_1 --dados saidas
python treino/fusao.py --protocolo 2 --listas oulu/Protocols/Protocol_2 --dados saidas
```

**Protocolo 3 (parcial, 6 dobras):** primeiro `python pipeline/preparar_p3.py --listas oulu/Protocols/Protocol_3`,
depois, para cada dobra k de 1 a 6 (com os três métodos já treinados em `resultados\<método>_p3_<k>\`):

```
python treino/fusao.py --protocolo 3 --dobra k --listas saidas/protocolo_3_k/listas --dados saidas
python treino/resumo_p3.py
```

O `resumo_p3.py` junta as dobras em média ± desvio padrão (`resultados\resumo_p3.txt`).
O script `noturno\rodar_treinos.ps1 -Fusao` faz tudo isso sozinho, dobra por dobra.

Se faltar memória: `--lote 8`. Se o Windows reclamar dos processos de leitura: `--workers 0`.

Sem os pesos ou os quadros, `--so-notas` faz só a primeira parte, sem placa de vídeo.

**O que devolver:** `resultado.txt` e `resultado.json` de `resultados\fusao_p1\` e `resultados\fusao_p2\`.
O `decisoes_test.csv` tem uma linha por vídeo da base: não vai para o GitHub.

## O que é comparado

| Nome na tabela | Como decide |
|---|---|
| `lmfd_pad`, `flip_v`, `ssan_r` | cada método sozinho |
| `media_simples` | média das três notas |
| `media_ponderada` | média com pesos escolhidos no Dev |
| `voto_2_de_3`, `unanimidade` | combina as três decisões |
| `cascata_*` | o FLIP-V decide; só na faixa de dúvida outro é consultado |
| `atributos_*` | classificador sobre os atributos concatenados |

**Atributos:** o vetor antes da decisão de cada rede (1024 do LMFD-PAD, 512 do FLIP-V, 512 do SSAN-R).
Cada quadro é normalizado para norma 1, os 10 quadros são promediados e as partes são concatenadas
(2048 valores por vídeo). As versões com um ou dois métodos mostram o quanto cada um contribui.

**Classificador:** regressão logística, com reais e ataques de mesmo peso. A regularização e o limiar
saem de uma validação no Dev em 5 grupos de pessoas (quem é avaliado não está no treino daquela rodada).
Depois o classificador é ajustado no Dev inteiro e aplicado ao Test.

**Cascata:** a faixa de dúvida vai da maior nota de ataque à menor nota de real do FLIP-V no Dev.

**Desempate:** quando várias opções têm o mesmo EER no Dev, vale a de menor entropia cruzada no Dev.

## Conferência automática

Antes de fundir, o script refaz as notas com cada `melhor.pth` e compara com os `notas_*.csv` do treino.
Se a diferença passar de 0,02 em algum vídeo, ele para.

## Cuidados para o relatório

- **O Test já tinha sido olhado** quando a cascata e os desempates foram definidos. Trate a comparação como
  **exploratória**, apresente todas as linhas e não escolha a vencedora pelo Test.
- A cascata consulta o FLIP-V primeiro porque ele foi o melhor nos resultados do Test.
- O Dev já foi usado para escolher a época de cada método, então os erros no Dev são otimistas.
- O FLIP-V não erra nenhum vídeo no Dev: o classificador tem pouco de onde aprender a corrigi-lo.
- Diferenças de poucos vídeos não bastam para dizer que uma combinação é melhor.
