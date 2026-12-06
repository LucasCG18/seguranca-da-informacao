# Pipeline comum

Prepara os dados da OULU-NPU para os três métodos e calcula as métricas da mesma forma para todos.
Cobre os **Protocolos I e II**. Ainda **não treina** nenhum modelo.

Foi testado só com uma base falsa gerada pelos testes, não com a OULU-NPU.

## Instalação

```
pip install -r pipeline/requirements.txt
python -m unittest discover -s pipeline/testes
```

## 1. Preparar um protocolo

Rodar na pasta principal do repositório. Trocar os caminhos pelos da sua máquina.

```
python pipeline/preparar.py --base D:/oulu --listas D:/oulu/Protocols/Protocol_1 --protocolo 1
python pipeline/preparar.py --base D:/oulu --listas D:/oulu/Protocols/Protocol_2 --protocolo 2
```

- `--base`: pasta com os `.avi` e os `.txt` dos olhos (procura nas subpastas).
- `--listas`: pasta com `Train.txt`, `Dev.txt` e `Test.txt` daquele protocolo.

Resultado em `saidas/`:

- `quadros/`: 10 quadros por vídeo, recortados no rosto, 256x256, em PNG.
- `protocolo_1/train.csv`, `dev.csv`, `test.csv`: colunas `image_path,label`, no formato do LMFD-PAD.
  No `train.csv`, os vídeos reais são repetidos para equilibrar com os ataques.
- `protocolo_1/falhas.txt`: vídeos em que não foi possível tirar os 10 quadros.

**Antes de treinar, abram algumas imagens de `saidas/quadros/`** (de vários celulares) e confiram se o
rosto está centralizado e em pé. Se não estiver, o vídeo pode estar sendo lido girado.

Se aparecer um `AVISO` sobre a quantidade de vídeos, confiram se a pasta das listas é a do protocolo certo.

Evitem acentos no caminho do repositório no Windows.

## 1b. Se a base está em arquivos .tar (sem descompactar)

A base inteira ocupa cerca de 105 GB. Para não descompactar, `extrair_de_tar.py` lê cada `.tar`, tira os quadros de um vídeo por vez e apaga o vídeo temporário. Pode ser interrompido e rodado de novo.

```
python pipeline/extrair_de_tar.py --tar Train_files.tar --listas Protocols/Protocol_1 Protocols/Protocol_2 --saida saidas
python pipeline/extrair_de_tar.py --tar Dev_files.tar  --listas Protocols/Protocol_1 Protocols/Protocol_2 --saida saidas
python pipeline/extrair_de_tar.py --tar Test_files.tar --listas Protocols/Protocol_1 Protocols/Protocol_2 --saida saidas
python pipeline/preparar.py --listas Protocols/Protocol_1 --protocolo 1 --saida saidas
python pipeline/preparar.py --listas Protocols/Protocol_2 --protocolo 2 --saida saidas
```

Se os CSVs forem gerados em outro sistema, `--raiz-csv "C:/caminho/saidas"` troca o começo dos caminhos escritos neles.

## 2. Calcular as métricas

Cada método gera um CSV de notas para o `Dev` e outro para o `Test`. A nota é a probabilidade de o
rosto ser **real** (maior = mais real), por quadro (`image_path,score`) ou por vídeo (`video,score`).

```
python pipeline/metricas.py --listas D:/oulu/Protocols/Protocol_1 --dev notas_dev.csv --test notas_test.csv --erros erros.csv
```

- O limiar é o do EER no `Dev` (ataques juntos contra reais) e é aplicado sem ajuste no `Test`.
- APCER é o do pior tipo de ataque (impressão ou replay); ACER = (APCER + BPCER) / 2.
- Mostra o erro por impressora, tela, celular e sessão.
- `erros.csv` lista cada vídeo do `Test`, para analisar falhas e preparar a fusão.
- Vídeo sem nota gera erro. Com `--ausentes-rejeitados`, ele conta como rejeitado (anotar no relatório).

## Escolhas nossas (citar no relatório)

- 10 quadros igualmente espaçados entre os que têm olhos detectados.
- Se o detector de olhos da base acertou em menos de 10 quadros de um vídeo (só 3 vídeos de 4050), usamos todos os quadros do vídeo, com a posição dos olhos do quadro detectado mais próximo. Se um quadro escolhido não puder ser lido, usamos um vizinho.
- Recorte quadrado com lado de 3 vezes a distância entre os olhos, centrado um pouco abaixo deles
  (`--escala` muda isso). Não é o mesmo recorte dos artigos.

**Não enviar `saidas/` nem qualquer arquivo da base para o GitHub.** O `.gitignore` já bloqueia imagens,
vídeos, CSVs e pesos.
