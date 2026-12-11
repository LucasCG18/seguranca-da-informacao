# Detecção de ataques de apresentação facial com a base OULU-NPU

Projeto da disciplina de Segurança da Informação. Vamos usar a base **OULU-NPU** para estudar três algoritmos de leitura facial voltados a *anti-spoofing*: distinguir um rosto real de uma foto impressa ou de um vídeo reproduzido em uma tela.

## Integrantes e tema

| Integrante | RA |
|---|---|
| Enrique Reis Susin | 168640 |
| João Pedro Andrade Carneiro | 168806 |
| Lucas Castelani Gouveia | 168877 |

**Tema:** Detecção de ataques de apresentação facial na OULU-NPU: avaliação e fusão de três métodos (LMFD-PAD, FLIP-V e SSAN-R).

Segurança da Informação, 2º semestre de 2026, UNIFESP, Prof. Fábio Cappabianco.

## Bases de dados e recursos externos

Nada disso está neste repositório. Cada item vem da fonte abaixo.

| Recurso | Para que serve | Como obter |
|---|---|---|
| **Base OULU-NPU** (vídeos, posição dos olhos e listas dos protocolos) | Treino e avaliação | Pedido com termo de uso (EULA) assinado, em https://sites.google.com/site/oulunpudatabase. **Não pode ser repassada** a quem não assinou. |
| Código oficial do LMFD-PAD | Modelo do método 1 | https://github.com/meilfang/LMFD-PAD (submódulo em `externos/LMFD-PAD`) |
| Código oficial do FLIP | Modelo do método 2 | https://github.com/koushiksrivats/FLIP (submódulo em `externos/FLIP`) |
| Código oficial do SSAN | Modelo do método 3 | https://github.com/wangzhuo2019/SSAN (submódulo em `externos/SSAN`) |
| Pesos pré-treinados no ImageNet (ResNet-50 e ResNet-18) | Ponto de partida do LMFD-PAD e do SSAN-R | Baixados automaticamente pelo `torchvision` na primeira execução: https://pytorch.org/vision/stable/models.html |
| Pesos do CLIP ViT-B/16 (cerca de 330 MB) | Ponto de partida do FLIP-V | Baixados automaticamente na primeira execução, a partir do repositório oficial do CLIP: https://github.com/openai/CLIP |
| PyTorch com CUDA | Treino na placa de vídeo | https://pytorch.org/get-started/locally/ |

A posição dos olhos usada para recortar o rosto já vem com a base (detectada pelos autores com dlib); não é preciso nenhum detector extra.

## Como usar

O passo a passo completo, com os problemas comuns, está no [guia do treino](GUIA_TREINO.md). Resumo:

**Requisitos:** Python 3 (usamos o 3.12), placa NVIDIA com pelo menos 4 GB (usamos uma RTX 3050 de 6 GB), internet na primeira execução e cerca de 105 GB livres se a base for extraída dos `.tar`. Testado no Windows; os comandos funcionam igual no Linux, trocando `\` por `/`.

1. **Baixar o código, com os repositórios oficiais:**
   ```
   git clone --recursive https://github.com/LucasCG18/seguranca-da-informacao
   cd seguranca-da-informacao
   ```
2. **Instalar:** criar um ambiente virtual, instalar o PyTorch com CUDA pelo site acima e depois
   ```
   pip install -r pipeline/requirements.txt -r treino/requirements.txt -r analise/requirements.txt
   python -m unittest discover -s pipeline/testes
   ```
3. **Obter a base OULU-NPU** pelo termo de uso (tabela acima) e **preparar os quadros** (10 por vídeo, rosto recortado em 256×256). Com a base em `.tar` dentro de `oulu/`, sem descompactar:
   ```
   python pipeline/extrair_de_tar.py --tar oulu/Train_files.tar --listas oulu/Protocols/Protocol_1 oulu/Protocols/Protocol_2 --saida saidas
   python pipeline/extrair_de_tar.py --tar oulu/Dev_files.tar  --listas oulu/Protocols/Protocol_1 oulu/Protocols/Protocol_2 --saida saidas
   python pipeline/extrair_de_tar.py --tar oulu/Test_files.tar --listas oulu/Protocols/Protocol_1 oulu/Protocols/Protocol_2 --saida saidas
   python pipeline/preparar.py --listas oulu/Protocols/Protocol_1 --protocolo 1 --saida saidas
   python pipeline/preparar.py --listas oulu/Protocols/Protocol_2 --protocolo 2 --saida saidas
   ```
   Com os vídeos já descompactados, ver [`pipeline/README.md`](pipeline/README.md).
4. **Treinar e avaliar cada método** (um comando por método e protocolo; troque `1` por `2` para o Protocolo II):
   ```
   python treino/lmfd_pad.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
   python treino/flip_v.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
   python treino/ssan_r.py   --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
   ```
   Para um teste rápido antes, acrescente `--max-lotes 30 --epocas 1`. Os resultados saem em `resultados/<método>_p<protocolo>/` (`resultado.txt` tem APCER, BPCER e ACER).
5. **Fundir os três métodos** (precisa dos `melhor.pth` dos seis treinos):
   ```
   python treino/fusao.py --protocolo 1 --listas oulu/Protocols/Protocol_1 --dados saidas
   python treino/fusao.py --protocolo 2 --listas oulu/Protocols/Protocol_2 --dados saidas
   ```
6. **Gerar as tabelas e os gráficos** da análise: `python analise/gerar_analise.py` (resultado em `analise/`).

Detalhes de cada etapa: [`pipeline/`](pipeline/README.md), [`treino/`](treino/README.md), [fusão](treino/fusao.md), [`analise/`](analise/README.md) e [Protocolo III exploratório](PROTOCOLO_3.md).

## Objetivos

1. Implementar **3 métodos recentes**: LMFD-PAD, FLIP-V e SSAN-R.
2. Avaliar cada um nos **Protocolos I e II** da OULU-NPU, com as mesmas métricas.
3. Escrever um **relatório detalhado** sobre eles: quando conseguem, quando não conseguem e por quê, apoiado na literatura da área.
4. **Combinar (fundir) os três** e verificar o que melhora, o que piora e o que não muda.

## Escopo

Este trabalho avalia apenas ataques de apresentação por **impressão** e **replay de vídeo**, presentes na base OULU-NPU. Máscaras 3D, deepfakes e injeção de vídeo no sistema **não são avaliados**, e os resultados não permitem afirmar nada sobre a proteção contra eles.

Não será preciso criar ataques: eles já vêm gravados na base.

Por **falta de tempo**, serão executados apenas os **Protocolos I** (iluminação e cenário diferentes) **e II** (impressora e tela diferentes). Os demais protocolos da base ficam como [próximos passos](#próximos-passos). Por isso, o trabalho não permite concluir como os métodos se comportam em um celular não visto no treino.

Depois, sobrou tempo para um **teste exploratório do Protocolo III** (2 das 6 dobras, parcial), registrado em [PROTOCOLO_3.md](PROTOCOLO_3.md). Ele dá uma indicação, mas não muda essa conclusão.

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

A base é a mesma nos dois protocolos. O que muda é **quais vídeos entram no treino, no ajuste e no teste**.

| Protocolo | O que muda no teste | O que permanece conhecido | Pergunta que responde |
|---|---|---|---|
| I | Iluminação e cenário | Ataques e celulares | Funciona em outro ambiente? |
| II | Impressora e tela | Ambientes e celulares | Detecta ataques feitos com outro material? |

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

- Na documentação da base, o teste do protocolo I aparece com 180 ataques. Pela composição do conjunto (600 vídeos, sendo 120 reais), o correto é **480**.

## Métodos escolhidos

| Método | Artigo | Repositório do código |
|---|---|---|
| LMFD-PAD | [WACV 2022](https://arxiv.org/abs/2109.07950) | https://github.com/meilfang/LMFD-PAD |
| FLIP-V | [ICCV 2023](https://arxiv.org/abs/2309.16649) | https://github.com/koushiksrivats/FLIP |
| SSAN-R | [CVPR 2022](https://arxiv.org/abs/2203.05340) | https://github.com/wangzhuo2019/SSAN |

Os três foram escolhidos por terem artigo publicado e código público, e por parecerem viáveis na GPU que temos (**RTX 3050**). Os três já foram treinados e avaliados nos Protocolos I e II; ver [Resultados](#resultados).

### 1. LMFD-PAD (WACV 2022): frequência + imagem

Parte da ideia de que fotos impressas e telas deixam marcas nas frequências da imagem. Usa duas redes ResNet-50 em paralelo: uma recebe o rosto normal (RGB) e a outra recebe a imagem separada em quatro componentes de frequência, por meio de filtros ajustados no treino. Módulos de atenção indicam à rede onde olhar e juntam os dois ramos. A nota do vídeo é a média das notas dos quadros. Há [código oficial](https://github.com/meilfang/LMFD-PAD).

### 2. FLIP-V (ICCV 2023): modelo pré-treinado CLIP

Aproveita o CLIP, um modelo que já aprendeu a relacionar imagens e textos em uma coleção muito grande. A variante FLIP-V usa só o codificador de imagem (um *Vision Transformer*, ViT-B/16), seguido de um pequeno classificador real/ataque, ajustados no treino com taxa de aprendizado muito baixa. Olha a imagem como um todo, relacionando regiões distantes entre si. Há [código oficial](https://github.com/koushiksrivats/FLIP).

**Atenção:** o script oficial só treina em umas bases e testa em outras, e usa um ambiente antigo (Python 3.7). Usar o modelo nos protocolos da OULU-NPU é uma adaptação nossa.

### 3. SSAN-R (CVPR 2022): conteúdo e estilo

Separa o que a imagem mostra (**conteúdo**) das características visuais ligadas à textura e à captura (**estilo**). No treino, mistura o conteúdo de um rosto com o estilo de outro, para que a rede aprenda quais sinais de estilo indicam um ataque e ignore os que só identificam a origem da imagem. A variante SSAN-R é baseada em ResNet-18. Há [código oficial](https://github.com/wangzhuo2019/SSAN).

**Atenção:** o método precisa de rótulos de "domínio" (teremos de definir, por exemplo, sessão ou celular), o código não traz os protocolos I e II, o leitor da OULU-NPU exige mapas de profundidade que a perda do SSAN-R não usa, e a melhor época é escolhida olhando o teste (temos de escolher no `Dev`).

### Referências de comparação (ACER publicado na OULU-NPU, %)

| Método | I | II |
|---|---|---|
| LBP de cor (*baseline*, fora dos três) | 12,9 | 14,6 |
| LMFD-PAD | 1,5 | 2,0 |
| FLIP-V | sem resultado publicado | |
| SSAN-R | sem resultado publicado | |

Os artigos do FLIP-V e do SSAN-R só avaliam entre bases diferentes; não encontramos números deles nos protocolos internos da OULU-NPU. A comparação completa com a literatura está no relatório.

São números dos próprios autores; nossa reprodução pode ficar diferente.

## Metodologia

O código comum de preparação dos dados e de métricas está em [`pipeline/`](pipeline/README.md). Os scripts de treino e avaliação de cada método estão em [`treino/`](treino/README.md). Quem for rodar o treino deve seguir o [guia do treino](GUIA_TREINO.md).

Implementação em **Python/PyTorch**, com GPU.

1. Usar um único *pipeline* para os três: recorte do rosto (a base já traz a posição dos olhos), 10 quadros por vídeo, listas em CSV por protocolo e um só cálculo de métricas. Documentar as diferenças em relação a cada artigo.
2. Usar as mesmas listas de vídeos nos três métodos e fixar as sementes aleatórias.
3. Treinar em `Train`, escolher o limiar em `Dev` pelo EER (*Equal Error Rate*) e aplicar em `Test` sem reajustes.
4. Gerar uma única nota por vídeo.
5. Fazer primeiro o LMFD-PAD no Protocolo I, de ponta a ponta; depois FLIP-V, SSAN-R, a fusão e o Protocolo II.

### Ajustes para a RTX 3050

Começar com lotes (*batch*) de 16 no LMFD-PAD, 6 a 12 no FLIP-V e 32 no SSAN-R, e reduzir se faltar memória. São estimativas ainda não testadas, pensadas para 6 a 8 GB; com 4 GB, começar pela metade. Conferir a memória com `nvidia-smi`.

### Cuidados com o código do LMFD-PAD

- No CSV, não usar espaço depois da vírgula: o código compara o rótulo com `attack` exatamente, e `" attack"` seria lido como rosto real.
- `best_weights = model.state_dict()` não copia os pesos, e o arquivo salvo fica com os da última época. Usar `copy.deepcopy`.
- O APCER do código junta impressão e replay, e o limiar não é o do EER. Calcular as métricas no nosso próprio script.
- Reduzir `num_works` (padrão 32) para cerca de 4.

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

Fonte: [competição de PAD móvel, IJCB 2017](https://publications.idiap.ch/attachments/papers/2018/Boulkenafet_IJCB-2017_2017.pdf).

## Resultados

ACER no Test (%), com o limiar escolhido no Dev pelo EER. Menor é melhor.

| Método | Protocolo I | Protocolo II | P3 exploratório (2 dobras, parcial) |
|---|---|---|---|
| LMFD-PAD | 13,12 | 5,83 | 11,56 ± 10,75 |
| FLIP-V | **0,00** | **0,56** | 4,79 ± 1,47 |
| SSAN-R | 7,71 | 5,97 | 13,12 ± 2,65 |
| Melhor fusão | 0,00 (várias) | 0,56 (média ponderada e outras) | 3,33 ± 2,36 (atributos FLIP-V + SSAN-R) |

- **Onde estão os dados:** cada treino está em `resultados/<método>_p<protocolo>/` e cada fusão em `resultados/fusao_p<protocolo>/`. O que sai em cada pasta está descrito em [`treino/README.md`](treino/README.md#o-que-sai-em-resultadosmétodo_pn).
- **Análise:** [`analise/`](analise/README.md) tem as tabelas e os gráficos, por material de ataque, celular, sessão, limiar, curvas de treino, complementaridade, fusão e custo, além das observações sobre cada método.
- **Protocolo 3:** é só um teste exploratório. Usa 2 das 6 dobras e só os vídeos que tinham quadros extraídos. Ver [PROTOCOLO_3.md](PROTOCOLO_3.md) antes de usar esses números.
- **Como os treinos foram rodados:** à noite, pelo Agendador do Windows ([`noturno/`](noturno/rodar_treinos.ps1)). Os registros de cada noite estão em `noturno/*.log`.
- **Uma só semente por treino:** diferenças pequenas entre métodos podem ser ruído.
- **Os pesos (`.pth`) não estão no repositório** (até 1 GB cada). Para refazer a fusão ou a análise de atributos é preciso treinar de novo ou pedir os arquivos a quem treinou.

## Análise do ponto de vista de segurança

- **Modelo de ameaça:** quem é o atacante, o que ele precisa (uma foto ou um vídeo da vítima) e quanto custa o ataque.
- **Segurança contra usabilidade:** APCER representa o impostor que entra; BPCER, o usuário legítimo barrado. Mostrar como os dois mudam com o limiar.
- **Impressão contra replay:** qual algoritmo erra mais em cada tipo, e se impressora, tela ou celular mudam o resultado.
- **Materiais não vistos:** destacar o Protocolo II, em que o ataque de teste usa impressora e tela diferentes das do treino.
- **Fusão como defesa em camadas:** comparar a exigência de aprovação pelos três com o voto de 2 em 3.

## Estrutura do relatório

Para **cada algoritmo**:

Situação dos dados para cada item. Marcado = os números ou o material já estão no repositório; o texto do relatório ainda precisa ser escrito.

- [x] Como funciona, passo a passo, e referências: esta página e `treino/<método>.md`
- [x] Parâmetros e detalhes de implementação: `treino/<método>.md` e `parametros` em cada `resultado.json`
- [x] APCER, BPCER e ACER nos Protocolos I e II: [Resultados](#resultados) e `analise/TABELAS.md`
- [x] Acertos e erros separados por tipo de ataque, impressora, tela, celular e sessão: `analise/tabelas/erro_por_condicao.csv` e figuras 02 e 03
- [ ] Exemplos de falha, com explicação provável (iluminação, reflexo, desfoque, moiré, pose, falha na detecção dos olhos): os vídeos errados estão em `erros.csv`, mas os quadros só podem ser vistos na máquina de quem tem a base, porque o termo de uso não permite publicar rostos
- [x] Custo: tempo por vídeo e tamanho do modelo: `analise/tabelas/custo.csv`
- [x] Limitações e comparação com a literatura: as limitações estão em `analise/README.md` e em `PROTOCOLO_3.md`; a comparação com a literatura está no relatório

## Fusão dos três métodos

A fusão só começa depois que cada método funcionar sozinho.

**Por que este trio:** cada método olha para um sinal diferente (frequências, visão geral aprendida pelo CLIP e estatísticas de estilo) com redes diferentes (ResNet-50 dupla, ViT-B/16 e ResNet-18). A hipótese é que errem em vídeos diferentes; isso precisa ser medido. Os três usam apenas quadros isolados, sem analisar movimento, então podem falhar juntos.

Os três geram, para cada vídeo, uma probabilidade de ser real, calculada sobre os mesmos quadros.

**Etapa 1: juntar as pontuações** (garantida)

| Estratégia | Como funciona |
|---|---|
| Média das pontuações | Normalizar as pontuações e tirar a média |
| Média ponderada | Pesos escolhidos no `Dev` |
| Voto majoritário | Vale a decisão de pelo menos 2 dos 3 |
| Unanimidade | Só aceita se os três aprovarem |

**Etapa 2: juntar as características** (o "modelo combinado" do trabalho)

Congelar os três modelos, concatenar o que cada um extrai antes da camada final (1024 do LMFD-PAD, 512 do FLIP-V e 512 do SSAN-R, 2048 no total), normalizando cada parte, e treinar um classificador pequeno por cima. É uma combinação de métodos existentes; não afirmar que é inédita sem uma busca na literatura.

Perguntas a responder:

- A fusão supera o melhor método sozinho? Em quais protocolos?
- Os métodos erram nos mesmos vídeos ou se complementam?
- Há casos em que a fusão piora o resultado?
- O ganho compensa o custo computacional?

**Cuidado com vazamento:** os modelos vão muito bem no próprio `Train`, o que engana o classificador da fusão. Ajustar a fusão no `Dev` (separando por pessoa para escolher o classificador e o limiar) e usar o `Test` só no final.

## Próximos passos

Por falta de tempo, não entram nesta entrega os **Protocolos III e IV** da OULU-NPU, que testam os métodos em um celular não visto no treino.

Um teste exploratório do Protocolo III, com 2 das 6 dobras e só os vídeos que tinham quadros extraídos, está registrado em [PROTOCOLO_3.md](PROTOCOLO_3.md). Ele dá uma indicação, mas não substitui o protocolo completo.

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
- Srivatsan, K., Naseer, M., Nandakumar, K. [*FLIP: Cross-domain Face Anti-spoofing with Language Guidance.*](https://arxiv.org/abs/2309.16649) ICCV, 2023.
- Wang, Z. et al. [*Domain Generalization via Shuffled Style Assembly for Face Anti-Spoofing.*](https://arxiv.org/abs/2203.05340) CVPR, 2022.
