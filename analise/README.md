# Análise dos resultados

Tabelas e gráficos para o relatório, gerados a partir de `resultados/` por um único script:

```powershell
.venv\Scripts\python.exe analise\gerar_analise.py
```

Ele lê só as notas por vídeo, os `resultado.json`, os `log.txt` do treino e as saídas da fusão. **Nenhuma imagem da base é usada**, e os gráficos não mostram rostos, então podem ficar no repositório. Rodar de novo depois de novos treinos atualiza tudo; o Protocolo 3 entra com as dobras que existirem.

Precisa do `matplotlib` (`analise/requirements.txt`).

## O que tem aqui

| Arquivo | Conteúdo |
|---|---|
| [`TABELAS.md`](TABELAS.md) | Todas as tabelas em Markdown, prontas para copiar para o relatório |
| `tabelas/metricas.csv` | APCER, BPCER, ACER, EER no Dev, limiar, época escolhida, horas de treino |
| `tabelas/erro_por_condicao.csv` | Taxa de erro no Test por material (impressora 1/2, tela 1/2), celular e sessão |
| `tabelas/quem_erra_junto.csv` | Em quantos vídeos erra cada combinação exata de métodos |
| `tabelas/fusao.csv` | APCER, BPCER e ACER de todas as combinações da fusão |
| `tabelas/custo.csv` | Parâmetros, velocidade de inferência e de treino, memória da placa, horas |
| `figuras/01_metricas_por_protocolo.png` | APCER, BPCER e ACER dos três métodos em cada protocolo |
| `figuras/02_erro_por_material_p*.png` | Erro por material de ataque (e nos reais) |
| `figuras/03_erro_por_celular_p*.png`, `03_erro_por_sessao_p2.png` | Erro por celular e por sessão |
| `figuras/04_limiar_p*.png` | APCER e BPCER conforme o limiar (segurança contra usabilidade) |
| `figuras/05_notas_p*.png` | Distribuição das notas: reais do Dev, reais do Test e ataques do Test |
| `figuras/06_curvas_treino_p*.png` | EER no Dev e perda por época |
| `figuras/07_quem_erra_junto.png` | Quantos métodos erram em cada vídeo (complementaridade) |
| `figuras/08_fusao_acer.png` | ACER de cada combinação da fusão contra os métodos sozinhos |

"P3 dobra k" são as dobras do teste exploratório do Protocolo 3, que é parcial. Ver [PROTOCOLO_3.md](../PROTOCOLO_3.md) antes de usar esses números.

## Observações

São leituras dos números, para orientar o texto do relatório. Os números exatos estão em `TABELAS.md`.

### 1. O FLIP-V domina nos Protocolos I e II, mas o Dev não consegue separar as épocas dele

- ACER de 0% no P1 e 0,56% no P2. No P2 errou só 2 reais e 4 ataques, em 1080 vídeos.
- O EER no Dev já é 0% na primeira época, em todos os protocolos. Como a melhor época é a de menor EER no Dev e nenhuma época seguinte pode ficar abaixo de 0%, **a época 1 é sempre a escolhida**. O Dev ficou fácil demais para escolher entre as épocas deste método. No P3 dobra 1 (celular novo), o mesmo modelo barrou 11,67% dos reais.
- O ponto forte provável é o pré-treino do CLIP em uma coleção enorme de imagens. Os gráficos `04_limiar` mostram notas quase binárias (perto de 0 ou de 1), por isso qualquer limiar entre 0,1 e 0,9 dá praticamente o mesmo resultado no P1.

### 2. O BPCER de 25% do LMFD-PAD no Protocolo I vem da mudança de sessão

- O Test do P1 é a sessão 3 (outra iluminação e outro cenário); o Dev é das sessões 1 e 2.
- As notas dos vídeos **reais** caíram do Dev para o Test. No Dev, 95% dos reais tinham nota acima de 0,91. No Test, um quarto deles ficou abaixo de 0,82, e o limiar escolhido no Dev foi 0,81. Resultado: 30 de 120 reais barrados, distribuídos por todos os celulares (`03_erro_por_celular_p1.png`).
- Os ataques continuaram com notas baixas (APCER de 1,25%). O modelo não passou a aceitar ataques; ficou desconfiado de rosto real em ambiente novo.
- `04_limiar_p1.png` mostra o custo disso: abaixar o limiar para perto de 0,5 reduziria o BPCER para uns 7%, mas no mundo real o limiar tem de ser escolhido sem ver o Test.
- O mesmo padrão aparece, mais forte, na dobra 1 do P3: reais do Test com mediana 0,85 contra 0,999 no Dev, BPCER de 38%.

### 3. O salto na perda do LMFD-PAD é causado pela mudança de peso da perda do mapa

- Nos dois protocolos, a perda do LMFD-PAD está perto de zero até a época 4 e salta na época 5 (0,76 no P1 e 1,10 no P2). Depois volta a cair, com oscilações (`06_curvas_treino_p*.png`).
- A época 5 é exatamente quando o peso da perda do mapa passa de 1 para 100. Isso foi copiado do código oficial (`peso_mapa = 100 if epoca >= 5`, em `treino/lmfd_pad.py`). Não é uma falha do treino em si.
- O EER no Dev oscila entre as épocas (de 0,4% a 3%), e no P1 a melhor época foi a 1, antes da mudança de peso. O treino parou na época 7 pela paciência de 6 épocas. Ou seja, no P1 o modelo usado praticamente não chegou a aprender com a supervisão do mapa.
- **O que pode ser testado depois:** uma taxa de aprendizado menor que 0,001 ou mais paciência, para dar tempo de o modelo se ajustar ao novo peso. Não foi feito por falta de tempo.

### 4. O SSAN-R aceita mais ataques, principalmente de impressão

- No P1 é o método com mais ataques aceitos: APCER de 10,42%, puxado pela impressora 1 (15% aceitos) e pela tela 2 (11,67%).
- No P2, o material novo que mais engana é a impressora 2 (7,5% aceitos, contra 1,4% da tela 2). O LMFD-PAD segue o mesmo padrão (4,7% contra 1,7%).
- Na dobra 2 do P3 (celular 2), o APCER do SSAN-R foi de 17,5%.
- O SSAN-R é bem menor (8,1 milhões de parâmetros contra 86,6 do FLIP-V e 102,2 do LMFD-PAD) e o mais rápido (cerca de 27 ms por vídeo de 10 quadros, contra 55 e 88 ms). O custo dessa leveza parece aparecer no APCER.

### 5. Os métodos erram em vídeos diferentes (complementaridade)

`07_quem_erra_junto.png` e `tabelas/quem_erra_junto.csv`:

- No P1, dos 45 ataques aceitos por algum método, só 2 enganaram dois métodos ao mesmo tempo; nenhum enganou os três.
- No P2, só 1 ataque e 1 real enganaram os três métodos juntos.
- Erros que caem em vídeos diferentes são a condição para a fusão funcionar: quando um método erra, os outros dois costumam acertar.
- A exceção são os reais barrados no P3 dobra 1: 15 dos 29 reais barrados foram barrados por dois ou três métodos. O celular novo afeta todos na mesma direção.

### 6. A fusão: o que melhora, o que piora e o que não muda

`08_fusao_acer.png` e `tabelas/fusao.csv`:

- **Não muda nos Protocolos I e II:** o FLIP-V sozinho já é o melhor (0% e 0,56%). A média ponderada e as cascatas guiadas pelo FLIP-V ficam iguais a ele, ou quase. A fusão não tem o que corrigir.
- **Melhora a média simples e o voto, em comparação com os dois métodos mais fracos:** no P1, a média simples tem ACER de 2,08%, contra 13,12% do LMFD-PAD e 7,71% do SSAN-R.
- **Piora com unanimidade:** exigir os três aprovando herda os reais barrados de cada método (BPCER de 25,8% no P1 e 48% no P3 dobra 1). Como defesa em camadas, a unanimidade troca segurança por usabilidade de forma muito desfavorável: no P1 ela não reduziu o APCER, que já era 0% no FLIP-V.
- **Melhora no celular novo (P3, exploratório):** na dobra 1, a fusão por atributos FLIP-V + SSAN-R ficou com 1,67% de ACER, contra 5,83% do FLIP-V sozinho. Na dobra 2, a cascata que rejeita ficou com 1,25%, contra 3,75%. A melhor combinação muda de uma dobra para a outra; com duas dobras não dá para escolher uma.
- **Custo:** a fusão por atributos precisa rodar as três redes, cerca de 170 ms por vídeo de 10 quadros nesta placa, contra 55 ms do FLIP-V sozinho.

### 7. Cuidados ao usar estes números

- **Uma só semente** (0) por treino. A variação entre execuções não foi medida, então diferenças de 1 ou 2 pontos percentuais entre métodos podem ser ruído.
- **No P1, cada vídeo real vale 0,83 ponto de BPCER** (120 reais). No P3, vale 1,67 ponto (60 reais).
- **Não comparar com a literatura sem ressalvas.** Os protocolos, o pré-processamento e o número de quadros são os nossos (ver `pipeline/`). O P3 é parcial e tem 2 das 6 dobras. A comparação com os artigos fica para uma próxima etapa.
- Os gráficos de distribuição usam escala logarítmica no eixo vertical, para que poucos vídeos fora do lugar fiquem visíveis.
