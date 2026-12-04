# Detecção de ataques de apresentação facial com a base OULU-NPU

Projeto da disciplina de Segurança da Informação. Vamos usar a base **OULU-NPU** para estudar três algoritmos de leitura facial voltados a *anti-spoofing*: distinguir um rosto real de uma foto impressa ou de um vídeo reproduzido em uma tela.

## Objetivos

1. Implementar **3 métodos recentes**: LMFD-PAD, SSAN e InstructFLIP.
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

A base é a mesma nos quatro protocolos. O que muda é **quais vídeos entram no treino, no ajuste e no teste**.

| Protocolo | O que muda no teste | O que permanece conhecido | Pergunta que responde |
|---|---|---|---|
| I | Iluminação e cenário | Ataques e celulares | Funciona em outro ambiente? |
| II | Impressora e tela | Ambientes e celulares | Detecta ataques feitos com outro material? |
| III | Celular (câmera) | Ambientes e ataques | Funciona em um aparelho novo? |
| IV | Ambiente, material de ataque e celular | Nenhum dos três | Funciona quando tudo muda junto? |

Em todos, as pessoas do teste (36 a 55) são diferentes das do treino (1 a 20) e do ajuste (21 a 35).

#### Composição de cada protocolo

P = impressora, D = tela.

| Protocolo | Conjunto | Sessões | Celulares | Ataques com | Reais | Ataques | Total |
|---|---|---|---|---|---|---|---|
| I | Treino | 1, 2 | 6 | P1, P2, D1, D2 | 240 | 960 | 1200 |
| I | Dev | 1, 2 | 6 | P1, P2, D1, D2 | 180 | 720 | 900 |
| I | Teste | **3** | 6 | P1, P2, D1, D2 | 120 | 480 | 600 |
| II | Treino | 1, 2, 3 | 6 | P1, D1 | 360 | 720 | 1080 |
| II | Dev | 1, 2, 3 | 6 | P1, D1 | 270 | 540 | 810 |
| II | Teste | 1, 2, 3 | 6 | **P2, D2** | 360 | 720 | 1080 |
| III | Treino | 1, 2, 3 | 5 | P1, P2, D1, D2 | 300 | 1200 | 1500 |
| III | Dev | 1, 2, 3 | 5 | P1, P2, D1, D2 | 225 | 900 | 1125 |
| III | Teste | 1, 2, 3 | **1 (o que ficou de fora)** | P1, P2, D1, D2 | 60 | 240 | 300 |
| IV | Treino | 1, 2 | 5 | P1, D1 | 200 | 400 | 600 |
| IV | Dev | 1, 2 | 5 | P1, D1 | 150 | 300 | 450 |
| IV | Teste | **3** | **1 (o que ficou de fora)** | **P2, D2** | 20 | 40 | 60 |

- Nos protocolos III e IV são 6 rodadas, uma para cada celular deixado de fora (*Leave One Camera Out*), com listas `Train_i.txt` e `Dev_i.txt` (i = 1 a 6). O resultado é a média e o desvio padrão.
- No protocolo IV, cada rodada de teste tem só 20 vídeos reais: **um único erro muda o BPCER em 5 pontos**.
- Na documentação da base, o teste do protocolo I aparece com 180 ataques. Pela composição do conjunto (600 vídeos, sendo 120 reais), o correto é **480**.

## Métodos escolhidos

### 1. LMFD-PAD (WACV 2022): frequência + imagem

Parte da ideia de que fotos impressas e telas deixam marcas nas frequências da imagem, que mudam menos com a iluminação e a câmera. Usa duas redes ResNet-50 em paralelo: uma recebe o rosto normal (RGB) e a outra recebe a imagem separada em quatro componentes de frequência, por meio de filtros que são aprendidos no treino. Módulos de atenção indicam à rede onde olhar e juntam os dois ramos. A nota do vídeo é a média das notas dos quadros. Há [código público](https://github.com/meilfang/LMFD-PAD).

### 2. SSAN (CVPR 2022): conteúdo e estilo

Separa o que a imagem mostra (**conteúdo**) das características visuais ligadas à textura e à captura (**estilo**). No treino, mistura o conteúdo de um rosto com o estilo de outro, para que a rede aprenda quais sinais de estilo indicam um ataque e ignore os que só identificam a base. Vamos usar a variante **SSAN-R**, baseada em ResNet-18. Há [código oficial](https://github.com/wangzhuo2019/SSAN).

**Atenção:** o método precisa de rótulos de "domínio", e o artigo avalia principalmente entre bases diferentes. Para os protocolos da OULU-NPU, teremos de definir os domínios (por exemplo, sessão ou celular) e documentar essa adaptação.

### 3. InstructFLIP (ACM MM 2025): visão e linguagem

Combina o codificador de imagem do CLIP com o modelo de texto FLAN-T5. Aprende com instruções em forma de pergunta que descrevem o tipo de ataque (conteúdo) e as condições da imagem, como iluminação, ambiente e qualidade da câmera (estilo). Há [código de treino](https://github.com/kunkunlin1221/InstructFLIP); não vimos menção a pesos pré-treinados.

**Atenção:** no artigo, o treino usa só a base **CelebA-Spoof** (que precisamos obter), em uma GPU RTX 4090 de 24 GB, e a OULU-NPU aparece apenas no teste. Não há resultados nos protocolos I a IV. Precisamos decidir entre reproduzir essa configuração ou adaptar o treino para a OULU-NPU, e deixar claro no relatório qual foi usada.

### Referências de comparação (ACER publicado na OULU-NPU, %)

| Método | I | II | III | IV |
|---|---|---|---|---|
| LBP de cor (*baseline*, fora dos três) | 12,9 | 14,6 | 11,4 ± 4,6 | 26,3 ± 16,9 |
| LMFD-PAD | 1,5 | 2,0 | 3,4 ± 3,1 | 3,3 ± 3,1 |
| SSAN | sem resultado consultado | | | |
| InstructFLIP | não reporta esses protocolos | | | |

São números dos próprios autores; nossa reprodução pode ficar diferente.

## Metodologia

Implementação em **Python/PyTorch**, com GPU.

1. Seguir o pré-processamento de cada artigo (detecção, recorte e número de quadros) e documentar as diferenças.
2. Usar as mesmas listas de vídeos nos três métodos e fixar as sementes aleatórias.
3. Treinar em `Train` (ver a ressalva do InstructFLIP), escolher o limiar em `Dev` pelo EER (*Equal Error Rate*) e aplicar em `Test` sem reajustes.
4. Gerar uma única nota por vídeo.
5. Fazer primeiro um método no Protocolo I, de ponta a ponta; depois os demais métodos e protocolos.

### Métricas (ISO/IEC 30107-3)

- **APCER:** proporção de ataques aceitos como reais. Calculada por tipo de ataque; vale o pior caso.
- **BPCER:** proporção de acessos reais rejeitados como ataque.
- **ACER:** (APCER + BPCER) / 2.

Em todas, **quanto menor, melhor**.

### Resultados publicados do *baseline* LBP de cor (%)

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

## Fusão dos três métodos

A fusão só começa depois que cada método funcionar sozinho.

**Etapa 1: juntar as pontuações** (garantida)

| Estratégia | Como funciona |
|---|---|
| Média das pontuações | Normalizar as pontuações e tirar a média |
| Média ponderada | Pesos escolhidos no `Dev` |
| Voto majoritário | Vale a decisão de pelo menos 2 dos 3 |
| Unanimidade | Só aceita se os três aprovarem |

**Etapa 2: juntar as características** (o "modelo combinado" do trabalho)

Congelar os três modelos, concatenar o que cada um extrai e treinar um classificador pequeno por cima. É uma combinação de métodos existentes; não afirmar que é inédita sem uma busca na literatura.

Perguntas a responder:

- A fusão supera o melhor método sozinho? Em quais protocolos?
- Os métodos erram nos mesmos vídeos ou se complementam?
- Há casos em que a fusão piora o resultado?
- O ganho compensa o custo computacional?

**Cuidado com vazamento:** os modelos vão muito bem no próprio `Train`, o que engana o classificador da fusão. Ajustar a fusão no `Dev` e usar o `Test` só no final.

## Uso dos dados

- Já temos a base. O uso segue o [termo de uso (EULA)](https://sites.google.com/site/oulunpudatabase) assinado para obtê-la.
- **Não enviar vídeos, quadros ou rostos da base para este repositório.**
- Antes de usar Google Colab ou outra nuvem, conferir se o termo de uso permite enviar os dados.

## Referências

- Boulkenafet, Z., Komulainen, J., Li, L., Feng, X., Hadid, A. *OULU-NPU: A mobile face presentation attack database with real-world variations.* IEEE FG, 2017.
- Boulkenafet, Z., Komulainen, J., Hadid, A. *Face anti-spoofing based on color texture analysis.* IEEE ICIP, 2015, p. 2636-2640.
- Boulkenafet, Z. et al. [*A competition on generalized software-based face presentation attack detection in mobile scenarios.*](https://publications.idiap.ch/attachments/papers/2018/Boulkenafet_IJCB-2017_2017.pdf) IJCB, 2017.
- Yu, Z. et al. [*Deep Learning for Face Anti-Spoofing: A Survey.*](https://arxiv.org/abs/2106.14948)
- Fang, M., Damer, N., Kirchbuchner, F., Kuijper, A. [*Learnable Multi-level Frequency Decomposition and Hierarchical Attention Mechanism for Generalized Face Presentation Attack Detection.*](https://arxiv.org/abs/2109.07950) WACV, 2022.
- Wang, Z. et al. [*Domain Generalization via Shuffled Style Assembly for Face Anti-Spoofing.*](https://arxiv.org/abs/2203.05340) CVPR, 2022.
- Lin, K.-H. et al. [*InstructFLIP: Exploring Unified Vision-Language Model for Face Anti-spoofing.*](https://arxiv.org/abs/2507.12060) ACM MM, 2025.
