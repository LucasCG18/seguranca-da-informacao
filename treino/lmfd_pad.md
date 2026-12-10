# LMFD-PAD (WACV 2022)

**Ideia:** duas ResNet-50, uma olha a imagem e a outra olha componentes de frequência aprendidos; um módulo de atenção
junta as duas. Ataques de impressão e de tela deixam rastros de frequência (moiré, granulação) que a cor sozinha não mostra.

- Artigo: *Learnable Multi-level Frequency Decomposition and Hierarchical Attention Mechanism for Generalized Face Presentation Attack Detection* (Fang et al., WACV 2022)
- Código oficial: https://github.com/meilfang/LMFD-PAD (fica em `externos/LMFD-PAD`, versão `47d699a`; licença CC BY-NC-SA 4.0, só uso acadêmico)
- Resultado publicado no OULU-NPU: ACER 1,5 % (Protocolo I) e 2,0 % (Protocolo II)

## Rodar

```
python treino/lmfd_pad.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/lmfd_pad.py --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
```

Teste rápido antes: acrescentar `--max-lotes 30 --epocas 1`. Saída em `resultados/lmfd_pad_p1/` e `resultados/lmfd_pad_p2/`.

## O que o script faz

- Modelo oficial `FAD_HAM_Net` (ResNet-50, pesos do ImageNet baixados pelo torchvision na primeira vez).
- Perda focal na decisão real/ataque + SmoothL1 no mapa 14×14 (alvo 1 para real, 0 para ataque); o peso do mapa é 1 até a época 5 e 100 depois, como no oficial.
- SGD (taxa 0,001, momento 0,9), imagem 224×224 (recorte central dos nossos 256×256), espelhamento e variação de brilho/contraste.
- Padrões: 30 épocas, lote 16, para depois de 6 épocas sem melhora no Dev.
- Pontuação: probabilidade de ser real (sigmoide da saída).

## Diferenças e cuidados em relação ao código oficial

- O oficial calcula o APCER misturando os tipos de ataque; aqui as métricas vêm de `pipeline/metricas.py` (APCER do pior tipo, impressão ou replay).
- O oficial guarda `best_weights = model.state_dict()` sem copiar, então o "melhor modelo" acaba sendo o último; aqui o melhor é salvo em disco.
- O oficial lê CSV sem espaço depois da vírgula; os nossos CSVs já estão nesse formato.

## Memória e tempo

Medido na RTX 3050 (6 GB) com lote 16: 3,1 GB de placa, 45 quadros/s no treino, cerca de 7 min por época no P1. O treino levou 1,0 h no P1, 2,0 h no P2 e 2,5 a 3,0 h por dobra do P3. Na inferência faz 113 quadros/s (102,2 milhões de parâmetros).

## Comportamento observado no treino

A perda salta na época 5 nos dois protocolos (0,76 no P1 e 1,10 no P2). É quando o peso da perda do mapa passa de 1 para 100 (`peso_mapa = 100 if epoca >= 5`, como no oficial). Depois disso o EER no Dev oscila. No P1 a melhor época foi a 1, antes da mudança, e o treino parou na época 7 pela paciência. Vale testar uma taxa menor que 0,001 ou mais paciência. Detalhes em [analise/README.md](../analise/README.md#3-o-salto-na-perda-do-lmfd-pad-é-causado-pela-mudança-de-peso-da-perda-do-mapa).
