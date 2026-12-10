# FLIP-V (ICCV 2023)

**Ideia:** parte do CLIP ViT-B/16 (um modelo treinado com 400 milhões de pares imagem-texto) e ajusta todo o encoder de
imagem, com uma camada de 512 dimensões e um classificador de 2 classes. O pré-treino dá robustez a mudanças de câmera e luz
com poucos exemplos. FLIP-V é a versão só visual (sem texto) do FLIP.

- Artigo: *FLIP: Cross-domain Face Anti-spoofing with Language Guidance* (Srivatsan et al., ICCV 2023)
- Código oficial: https://github.com/koushiksrivats/FLIP (fica em `externos/FLIP`, versão `4f95def`)
- Sem resultado publicado no OULU-NPU intra-base: o artigo avalia entre bases (MCIO/WCS). Nosso resultado é, portanto, novo.

## Rodar

```
python treino/flip_v.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/flip_v.py --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
```

Teste rápido antes: `--max-lotes 30 --epocas 1`. Na primeira vez baixa os pesos do CLIP (cerca de 330 MB) para `~/.cache/clip`;
precisa de internet. Precisa também de `pip install ftfy regex tqdm`.

## O que o script faz

- Mesma estrutura do `flip_v` oficial: ViT-B/16 do CLIP, camada linear 768→512 com ReLU e dropout 0,5, atributos normalizados, classificador com pesos normalizados por coluna.
- Entropia cruzada, Adam com taxa **1e-6** e decaimento 1e-6, taxa constante (como no oficial). A taxa é baixa de propósito: é ajuste fino.
- Normalização com média e desvio do **ImageNet**, como no código oficial (apesar de o CLIP original usar outros valores).
- Padrões: 10 épocas, lote 8, para depois de 4 épocas sem melhora no Dev. Precisão mista na placa.
- Pontuação: probabilidade da classe "real".

## Diferenças em relação ao oficial

O oficial treina misturando várias bases e testa numa base não vista, por 4000 iterações. Aqui treinamos e testamos dentro do OULU-NPU
(Protocolos I e II) e escolhemos a época pelo Dev. O restante segue o oficial.

## Memória e tempo

Medido na RTX 3050 (6 GB) com os padrões do script: 1,8 GB de placa, 48 quadros/s no treino, cerca de 6,7 min por época. Cada treino levou de 0,5 a 0,7 h. Na inferência faz 182 quadros/s (86,6 milhões de parâmetros).

O EER no Dev é 0% já na época 1 em todos os protocolos, então a época 1 é sempre a escolhida (ver [analise/README.md](../analise/README.md)).
