# Detecção de ataques de apresentação facial com a base OULU-NPU

Projeto da disciplina de Segurança da Informação. Vamos usar a base **OULU-NPU** para estudar três algoritmos de leitura facial voltados a *anti-spoofing*: distinguir um rosto real de uma foto impressa ou de um vídeo reproduzido em uma tela.

## Objetivos

1. Escolher **3 algoritmos** fáceis de entender e de implementar.
2. Avaliar cada um na OULU-NPU, com os mesmos protocolos e métricas.
3. Escrever um **relatório detalhado** sobre eles: quando conseguem, quando não conseguem e por quê, apoiado na literatura da área.
4. **Combinar (fundir) os três** e verificar o que melhora, o que piora e o que não muda.

## Escopo

Este trabalho avalia apenas ataques de apresentação por **impressão** e **replay de vídeo**, presentes na base OULU-NPU. Máscaras 3D, deepfakes e injeção de vídeo no sistema **não são avaliados**, e os resultados não permitem afirmar nada sobre a proteção contra eles.

Não será preciso criar ataques: eles já vêm gravados na base.

## A base OULU-NPU

São **4950 vídeos** de 55 pessoas, com cerca de 5 segundos cada, gravados pela câmera frontal de 6 smartphones, em 3 sessões com iluminação e cenário diferentes. Os ataques são de dois tipos, **impressão** (2 impressoras) e **replay de vídeo** (2 telas).

| Pasta | Usuários | Vídeos reais | Ataques | Uso |
|---|---|---|---|---|
| `Train_files` | 1 a 20 | 360 | 1440 | treinar |
| `Dev_files` | 21 a 35 | 270 | 1080 | ajustar parâmetros e limiar |
| `Test_files` | 36 a 55 | 360 | 1440 | avaliar |

**Nome dos arquivos:** `Phone_Session_User_File.avi`

- `Phone`: 1 a 6
- `Session`: 1 a 3
- `User`: 1 a 55
- `File`: 1 = real, 2 = impressão 1, 3 = impressão 2, 4 = replay 1, 5 = replay 2

Cada vídeo tem um `.txt` com a posição dos olhos, detectada automaticamente com dlib: `num_frame, x_eye_left, y_eye_left, x_eye_right, y_eye_right`. O primeiro quadro é o 0. Quatro coordenadas iguais a zero indicam falha na detecção.

**Listas dos protocolos** (`Train.txt`, `Dev.txt`, `Test.txt`): `+1` é acesso real e `-1` é ataque. Nas listas de avaliação, `-1` é ataque impresso e `-2` é replay.

### Protocolos de avaliação

| Protocolo | O que testa | Treino/Dev | Teste |
|---|---|---|---|
| I | Iluminação e cenário não vistos | Sessões 1 e 2 | Sessão 3 |
| II | Impressora e tela não vistas | Impressora 1 e tela 1 | Impressora 2 e tela 2 |
| III | Câmera não vista (*Leave One Camera Out*) | 5 celulares | 1 celular |
| IV | Os três fatores juntos | Sessões 1 e 2, impressora 1, tela 1, 5 celulares | Sessão 3, impressora 2, tela 2, 1 celular |

Nos protocolos III e IV são 6 rodadas, uma para cada celular deixado de fora. O resultado é a média e o desvio padrão.

> Observação: na documentação da base, o teste do Protocolo I aparece com 180 ataques. Pela composição do conjunto (600 vídeos, sendo 120 reais), o correto é **480**.

## Algoritmos candidatos

**A escolha ainda será feita pelo grupo.** Sugestão inicial:

| Algoritmo | Ideia | Hipótese: tende a acertar | Hipótese: tende a falhar |
|---|---|---|---|
| **Textura de cor (LBP)**, o *baseline* da base | Histogramas LBP em YCbCr e HSV + classificador | Cor e textura alteradas pela impressão ou pela tela | Iluminação, câmera ou material de ataque não vistos |
| **Qualidade / distorção da imagem** | Mede reflexo especular, desfoque e distribuição de cores | Ataques borrados, com reflexo ou cores empobrecidas | Ataques de alta qualidade; rostos reais mal iluminados |
| **Análise de frequência (Fourier / moiré)** | Procura padrões periódicos de telas e impressão | Replay com moiré visível | Quando não há moiré, ou o vídeo está borrado |

As duas colunas de hipóteses precisam ser **confirmadas ou refutadas** pelos experimentos.

Alternativas a considerar: LPQ, BSIF, LBP-TOP (textura no tempo), movimento por fluxo óptico, rPPG (sinal de batimento cardíaco no rosto) ou uma CNN pequena.

## Metodologia

1. Ler os vídeos e usar a posição dos olhos para alinhar e recortar o rosto.
2. Usar os mesmos quadros nos três algoritmos (o *baseline* usa 10 quadros aleatórios; fixar a semente).
3. Treinar em `Train`, escolher o limiar em `Dev` pelo EER (*Equal Error Rate*) e aplicar em `Test` sem reajustes.
4. Calcular a pontuação do vídeo pela média das pontuações dos quadros.
5. Rodar os quatro protocolos.

### Métricas (ISO/IEC 30107-3)

- **APCER:** proporção de ataques aceitos como reais. Calculada por tipo de ataque; vale o pior caso.
- **BPCER:** proporção de acessos reais rejeitados como ataque.
- **ACER:** (APCER + BPCER) / 2.

Em todas, **quanto menor, melhor**.

### Referência: resultados publicados do *baseline* (%)

| Protocolo | APCER | BPCER | ACER |
|---|---|---|---|
| I | 5,0 | 20,8 | 12,9 |
| II | 22,5 | 6,7 | 14,6 |
| III | 14,2 ± 9,2 | 8,6 ± 5,9 | 11,4 ± 4,6 |
| IV | 29,2 ± 37,5 | 23,3 ± 13,3 | 26,3 ± 16,9 |

Fonte: [competição de PAD móvel, IJCB 2017](https://publications.idiap.ch/attachments/papers/2018/Boulkenafet_IJCB-2017_2017.pdf).

## Análise do ponto de vista de segurança

- **Modelo de ameaça:** quem é o atacante, o que ele precisa (uma foto ou um vídeo da vítima) e quanto custa o ataque.
- **Segurança contra usabilidade:** APCER representa o impostor que entra; BPCER, o usuário legítimo barrado. Mostrar como os dois mudam com o limiar.
- **Impressão contra replay:** qual algoritmo erra mais em cada tipo, e se impressora, tela ou celular mudam o resultado.
- **Materiais não vistos:** destacar os protocolos II e IV, em que o ataque de teste usa impressora e tela diferentes das do treino.
- **Fusão como defesa em camadas:** comparar a exigência de aprovação pelos três com o voto de 2 em 3.

## Estrutura do relatório

Para **cada algoritmo**:

- [ ] Como funciona, passo a passo, e referências
- [ ] Parâmetros e detalhes de implementação
- [ ] APCER, BPCER e ACER nos quatro protocolos
- [ ] Acertos e erros separados por tipo de ataque, impressora, tela, celular e sessão
- [ ] Exemplos de falha, com explicação provável (iluminação, reflexo, desfoque, moiré, pose, falha na detecção dos olhos)
- [ ] Custo: tempo por vídeo e tamanho do modelo
- [ ] Limitações e comparação com a literatura

## Fusão dos três algoritmos

| Estratégia | Como funciona |
|---|---|
| Média das pontuações | Normalizar as pontuações e tirar a média |
| Média ponderada | Pesos escolhidos no `Dev` |
| Voto majoritário | Vale a decisão de pelo menos 2 dos 3 |
| Unanimidade | Só aceita se os três aprovarem |
| Classificador sobre as pontuações | Ex.: regressão logística |
| Fusão de características | Concatenar os vetores antes de classificar |

Perguntas a responder:

- A fusão supera o melhor algoritmo sozinho? Em quais protocolos?
- Os algoritmos erram nos mesmos vídeos ou se complementam?
- Há casos em que a fusão piora o resultado?
- O ganho compensa o custo computacional?

Normalização, pesos e limiares são definidos **sem olhar o conjunto de teste**.

## Uso dos dados

- Já temos a base. O uso segue o [termo de uso (EULA)](https://sites.google.com/site/oulunpudatabase) assinado para obtê-la.
- **Não enviar vídeos, quadros ou rostos da base para este repositório.**

## Referências

- Boulkenafet, Z., Komulainen, J., Li, L., Feng, X., Hadid, A. *OULU-NPU: A mobile face presentation attack database with real-world variations.* IEEE FG, 2017.
- Boulkenafet, Z., Komulainen, J., Hadid, A. *Face anti-spoofing based on color texture analysis.* IEEE ICIP, 2015, p. 2636-2640.
- Boulkenafet, Z. et al. [*A competition on generalized software-based face presentation attack detection in mobile scenarios.*](https://publications.idiap.ch/attachments/papers/2018/Boulkenafet_IJCB-2017_2017.pdf) IJCB, 2017.
- Yu, Z. et al. [*Deep Learning for Face Anti-Spoofing: A Survey.*](https://arxiv.org/abs/2106.14948)
