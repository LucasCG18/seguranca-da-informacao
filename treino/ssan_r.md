# SSAN-R (CVPR 2022)

**Ideia:** separar o **conteúdo** do rosto (o que indica se é real) do **estilo** da imagem (câmera, luz, tela, papel).
Uma ResNet-18 extrai atributos, o estilo é trocado entre quadros do mesmo lote por normalização adaptativa (AdaIN), e três perdas
trabalham juntas: classificação real/ataque, contraste de estilo e uma perda adversarial para que o conteúdo não carregue o domínio.
SSAN-R é a versão de classificação (a SSAN-M usa mapas de profundidade, que não temos).

- Artigo: *Domain Generalization via Shuffled Style Assembly for Face Anti-Spoofing* (Wang et al., CVPR 2022)
- Código oficial: https://github.com/wangzhuo2019/SSAN (fica em `externos/SSAN`, versão `f4c2cbc`)
- Sem resultado publicado no OULU-NPU intra-base neste formato.

## Rodar

```
python treino/ssan_r.py --dados saidas --protocolo 1 --listas oulu/Protocols/Protocol_1
python treino/ssan_r.py --dados saidas --protocolo 2 --listas oulu/Protocols/Protocol_2
```

Teste rápido antes: `--max-lotes 30 --epocas 1`. Os pesos do ResNet-18 (ImageNet) são baixados na primeira vez.

## O que o script faz

- Modelo oficial `SSAN_R`, entrada 256×256, normalização do ImageNet, espelhamento e variação de brilho/contraste.
- Perda = entropia cruzada + contraste de estilo + adversarial de domínio (como no oficial).
- Adam (taxa 1e-4, decaimento 5e-5), a taxa cai pela metade a cada 10 épocas (`--passo-lr`). Padrões: 30 épocas, lote 16, para depois de 6 épocas sem melhora no Dev.
- Sem precisão mista (a rede é leve e o AdaIN calcula variâncias, que ficam instáveis em meia precisão).
- Pontuação: probabilidade da classe "real".

## Diferenças em relação ao oficial (decisões nossas, citar no relatório)

1. **Domínio = sessão de gravação (1, 2 ou 3).** No artigo, cada base é um domínio. O OULU-NPU é uma base só; as sessões diferem em luz e fundo, que é o análogo mais próximo.
   Se o treino tiver só uma sessão, a perda adversarial é desligada.
2. **Camada de inversão de gradiente corrigida.** No código oficial, `GRL` é um `nn.Module` com método `backward`, que o PyTorch atual nunca chama:
   na prática ela não inverte o gradiente (e usa `np.float`, que não existe mais). Colocamos uma versão com `torch.autograd.Function`, com o mesmo coeficiente crescente (0 → 1).
3. Não usa o carregador oficial do OULU (que exige mapas de profundidade e quadros em outro formato); usa os nossos CSVs.
4. O oficial treina 1200 épocas em bases pequenas; aqui são 30 épocas escolhidas pelo Dev.
5. Detalhe do oficial mantido: `ResnetAdaINBlock` descarta o resultado das convoluções (usa `x` no lugar de `out`). Não mexemos, porque é o modelo publicado.

## Memória e tempo

Medido na RTX 3050 (6 GB) com os padrões do script: 1,0 GB de placa, 114 quadros/s no treino, cerca de 2,8 min por época. Cada treino levou de 0,4 a 0,8 h. Na inferência faz 368 quadros/s (8,1 milhões de parâmetros).
