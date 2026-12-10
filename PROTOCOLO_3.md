# Protocolo 3: teste exploratório (2 de 6 dobras, parcial)

Registro de 10/12/2026. O escopo do trabalho continua sendo os Protocolos I e II (ver [README](README.md#escopo)). Este documento descreve um teste **extra** e **incompleto** do Protocolo 3, feito para ter uma primeira ideia de como os métodos se comportam num celular que não aparece no treino.

## O que é o Protocolo 3 e o que é uma dobra

A OULU-NPU foi gravada com 6 celulares. O Protocolo 3 ("leave one phone out") tem 6 rodadas, chamadas de dobras. Na dobra *k*:

- o modelo é treinado e ajustado (Train e Dev) com vídeos de 5 celulares;
- e é testado (Test) só com vídeos do celular *k*, que ele nunca viu.

Em cada dobra os três métodos são treinados do zero. O resultado oficial do protocolo é a **média ± desvio padrão das 6 dobras**.

## Decisão: parar depois da dobra 2

- A fila com as 6 dobras começou às 04:40 de 10/12/2026 e levaria umas 29 h (cerca de 4,5 h por dobra, das quais 2,5 a 3 h só para o LMFD-PAD).
- Não havia tempo para esperar até a manhã de 11/12, então ficou decidido **ficar só com as dobras 1 e 2**.
- A fila foi encerrada às 13:03, logo depois da fusão da dobra 2. O treino da dobra 3 que tinha acabado de começar foi interrompido e a pasta dele apagada; não sobrou nenhum resultado parcial.
- O registro completo está em `noturno/noturno_flip_v+lmfd_pad+ssan_r_2026-12-10_0440.log`.

**O que isso significa:**

- As dobras 1 e 2 são testes corretos e completos. O celular do Test não aparece no Train nem no Dev, as pessoas de cada conjunto são diferentes e o limiar é escolhido no Dev (EER) e aplicado no Test.
- Só 2 dos 6 celulares foram testados. Não se sabe como os métodos se saem nos celulares 3 a 6.
- Uma média de 2 valores é frágil, e o desvio padrão calculado com n = 2 quase não tem valor estatístico.
- Por isso os números abaixo servem como **indicação**, não como resultado do Protocolo 3.

## Por que "parcial"

Neste computador só existem quadros (PNG) dos vídeos usados nos Protocolos I e II; os vídeos originais não estão disponíveis. Por isso, 900 dos 4950 vídeos ficaram de fora. Em cada dobra, os conjuntos ficaram assim (detalhes em `saidas/protocolo_3_<k>/cobertura.json`):

| Conjunto | Vídeos usados / lista oficial | Reais | Ataques | O que falta |
|---|---|---|---|---|
| Train | 1300 / 1500 | 300 (todos) | 1000 | impressão 2 e replay 2 da sessão 3 |
| Dev | 975 / 1125 | 225 (todos) | 750 | impressão 2 e replay 2 da sessão 3 |
| Test | 220 / 300 | 60 (todos) | 160 | impressão 1 e replay 1 das sessões 1 e 2 |

Todos os vídeos reais entraram e o Test tem os dois tipos de ataque. A comparação **entre os nossos métodos** é justa, porque todos usaram exatamente os mesmos vídeos. Os números **não são comparáveis com os artigos**, que usam a lista completa e as 6 dobras.

As dobras foram montadas por `pipeline/preparar_p3.py`. Ele confere que nenhum vídeo nem nenhuma pessoa aparece em mais de um conjunto, e que o celular do Test não aparece no Train nem no Dev.

## Resultados

ACER = (APCER + BPCER) / 2, com APCER do pior tipo de ataque. No Test de cada dobra há 60 reais, então **cada vídeo real barrado vale 1,67 ponto de BPCER**.

### Métodos sozinhos

| Método | Dobra 1 (celular 1) APCER / BPCER / ACER | Dobra 2 (celular 2) APCER / BPCER / ACER | ACER médio |
|---|---|---|---|
| FLIP-V | 0,00 / 11,67 / **5,83** | 7,50 / 0,00 / **3,75** | 4,79 ± 1,47 |
| LMFD-PAD | 0,00 / 38,33 / **19,17** | 6,25 / 1,67 / **3,96** | 11,56 ± 10,75 |
| SSAN-R | 0,00 / 30,00 / **15,00** | 17,50 / 5,00 / **11,25** | 13,12 ± 2,65 |

### Fusões (ACER, em %)

| Combinação | Dobra 1 | Dobra 2 | Média ± desvio |
|---|---|---|---|
| atributos FLIP-V + SSAN-R | **1,67** | 5,00 | **3,33 ± 2,36** |
| atributos só do FLIP-V | 5,00 | 3,75 | 4,38 ± 0,88 |
| média ponderada | 5,83 | 3,75 | 4,79 ± 1,47 |
| cascata (voto) | 7,50 | 3,75 | 5,62 ± 2,65 |
| cascata (vale SSAN-R) | 7,50 | 3,75 | 5,62 ± 2,65 |
| atributos dos três | 5,83 | 6,25 | 6,04 ± 0,29 |
| cascata (rejeita) | 10,83 | **1,25** | 6,04 ± 6,78 |
| média simples | 10,00 | 4,38 | 7,19 ± 3,98 |
| voto 2 de 3 | 12,50 | 4,58 | 8,54 ± 5,60 |
| unanimidade | 24,17 | 3,75 | 13,96 ± 14,44 |

A tabela completa, com APCER e BPCER de todas as combinações, está em `resultados/resumo_p3.txt` e `resultados/resumo_p3.json`. O resultado de cada dobra está em `resultados/<método>_p3_<k>/` e `resultados/fusao_p3_<k>/`.

## O que dá para observar (com cautela)

1. **Os dois celulares erram de formas diferentes.**
   - No **celular 1**, nenhum ataque passou (APCER 0% em todos os métodos); todo o erro veio de usuários reais barrados. Os vídeos reais desse celular parecem "suspeitos" para modelos que não o viram.
   - No **celular 2**, quase nenhum real foi barrado, mas alguns ataques passaram (6 no FLIP-V, 15 no SSAN-R).
   - Ou seja, trocar de celular desloca as notas e o limiar escolhido no Dev deixa de servir, para um lado ou para o outro.
2. **O FLIP-V foi o mais estável** entre os métodos sozinhos: ACER de 5,83% e 3,75%. O LMFD-PAD variou muito (19,17% e 3,96%), o que combina com a instabilidade de treino já vista nos Protocolos I e II.
3. **A fusão ajudou mais do que no Protocolo I.** A fusão por atributos do FLIP-V com o SSAN-R teve o menor ACER médio (3,33%). Ela só foi a melhor na dobra 1, porém; na dobra 2 a cascata que rejeita teve 1,25%. Com duas dobras não dá para dizer qual fusão é a melhor em geral.
4. **A unanimidade é a pior escolha** quando o problema é barrar reais: basta um método desconfiar para o usuário ser recusado (48% de reais barrados na dobra 1).

## Como completar depois

O script pula o que já tem `resultado.json`, então dá para rodar só as dobras que faltam (cerca de 18 h):

```powershell
powershell -ExecutionPolicy Bypass -File noturno\agendar.ps1 -Metodo "flip_v,lmfd_pad,ssan_r" -Protocolos "3_3,3_4,3_5,3_6" -Fusao
```

No fim ele roda `treino/resumo_p3.py`, que refaz `resultados/resumo_p3.txt` com todas as dobras prontas. Mesmo com as 6 dobras, o resultado continua parcial pelos vídeos que faltam. Para o Protocolo 3 completo é preciso extrair os quadros dos 900 vídeos restantes a partir dos vídeos originais.
