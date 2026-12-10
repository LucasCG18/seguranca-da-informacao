# Tabelas geradas por `analise/gerar_analise.py`

Gerado automaticamente; não editar à mão. Os CSV ao lado têm os mesmos números sem arredondar.

## Métricas no Test

| Protocolo | Método | APCER | BPCER | ACER | EER no Dev | Época escolhida / rodadas | Horas de treino |
|---|---|---|---|---|---|---|---|
| Protocolo I | LMFD-PAD | 1,25% | 25,00% | 13,12% | 1,11% | 1 / 7 | 1.01 |
| Protocolo I | FLIP-V | 0,00% | 0,00% | 0,00% | 0,00% | 1 / 5 | 0.655 |
| Protocolo I | SSAN-R | 10,42% | 5,00% | 7,71% | 0,56% | 7 / 13 | 0.697 |
| Protocolo II | LMFD-PAD | 4,72% | 6,94% | 5,83% | 0,37% | 12 / 18 | 1.988 |
| Protocolo II | FLIP-V | 0,56% | 0,56% | 0,56% | 0,00% | 1 / 5 | 0.518 |
| Protocolo II | SSAN-R | 7,50% | 4,44% | 5,97% | 0,09% | 8 / 14 | 0.59 |
| P3 dobra 1 | LMFD-PAD | 0,00% | 38,33% | 19,17% | 0,42% | 15 / 21 | 2.995 |
| P3 dobra 1 | FLIP-V | 0,00% | 11,67% | 5,83% | 0,00% | 1 / 5 | 0.657 |
| P3 dobra 1 | SSAN-R | 0,00% | 30,00% | 15,00% | 0,42% | 8 / 14 | 0.757 |
| P3 dobra 2 | LMFD-PAD | 6,25% | 1,67% | 3,96% | 0,42% | 11 / 17 | 2.466 |
| P3 dobra 2 | FLIP-V | 7,50% | 0,00% | 3,75% | 0,00% | 1 / 5 | 0.651 |
| P3 dobra 2 | SSAN-R | 17,50% | 5,00% | 11,25% | 0,91% | 1 / 7 | 0.386 |

## Custo

| Método | Parâmetros (milhões) | Inferência (quadros/s) | ms por vídeo (10 quadros) | Treino (quadros/s) | Min por época (P1) | Memória da placa (GB) |
|---|---|---|---|---|---|---|
| LMFD-PAD | 102.2 | 113 | 88.2 | 45 | 7.2 | 3.1 |
| FLIP-V | 86.6 | 182 | 54.9 | 48 | 6.7 | 1.8 |
| SSAN-R | 8.1 | 368 | 27.2 | 114 | 2.8 | 1.0 |

Inferência medida na RTX 3050 durante a extração de atributos da fusão (lote, sem recorte do rosto).

## Erro por condição - Protocolo I

Taxa de erro no Test (vídeos errados / vídeos). Real = barrado; ataque = aceito.

| Condição | LMFD-PAD | FLIP-V | SSAN-R |
|---|---|---|---|
| real | 25,00% (30/120) | 0,00% (0/120) | 5,00% (6/120) |
| impressora 1 | 0,00% (0/120) | 0,00% (0/120) | 15,00% (18/120) |
| impressora 2 | 0,83% (1/120) | 0,00% (0/120) | 5,83% (7/120) |
| tela 1 | 1,67% (2/120) | 0,00% (0/120) | 3,33% (4/120) |
| tela 2 | 0,83% (1/120) | 0,00% (0/120) | 11,67% (14/120) |
| celular 1 (real) | 20,00% (4/20) | 0,00% (0/20) | 0,00% (0/20) |
| celular 1 (ataque) | 0,00% (0/80) | 0,00% (0/80) | 2,50% (2/80) |
| celular 2 (real) | 25,00% (5/20) | 0,00% (0/20) | 5,00% (1/20) |
| celular 2 (ataque) | 2,50% (2/80) | 0,00% (0/80) | 15,00% (12/80) |
| celular 3 (real) | 20,00% (4/20) | 0,00% (0/20) | 0,00% (0/20) |
| celular 3 (ataque) | 1,25% (1/80) | 0,00% (0/80) | 5,00% (4/80) |
| celular 4 (real) | 35,00% (7/20) | 0,00% (0/20) | 10,00% (2/20) |
| celular 4 (ataque) | 1,25% (1/80) | 0,00% (0/80) | 12,50% (10/80) |
| celular 5 (real) | 25,00% (5/20) | 0,00% (0/20) | 0,00% (0/20) |
| celular 5 (ataque) | 0,00% (0/80) | 0,00% (0/80) | 13,75% (11/80) |
| celular 6 (real) | 25,00% (5/20) | 0,00% (0/20) | 15,00% (3/20) |
| celular 6 (ataque) | 0,00% (0/80) | 0,00% (0/80) | 5,00% (4/80) |
| sessao 3 (real) | 25,00% (30/120) | 0,00% (0/120) | 5,00% (6/120) |
| sessao 3 (ataque) | 0,83% (4/480) | 0,00% (0/480) | 8,96% (43/480) |

## Erro por condição - Protocolo II

Taxa de erro no Test (vídeos errados / vídeos). Real = barrado; ataque = aceito.

| Condição | LMFD-PAD | FLIP-V | SSAN-R |
|---|---|---|---|
| real | 6,94% (25/360) | 0,56% (2/360) | 4,44% (16/360) |
| impressora 2 | 4,72% (17/360) | 0,56% (2/360) | 7,50% (27/360) |
| tela 2 | 1,67% (6/360) | 0,56% (2/360) | 1,39% (5/360) |
| celular 1 (real) | 11,67% (7/60) | 1,67% (1/60) | 11,67% (7/60) |
| celular 1 (ataque) | 0,83% (1/120) | 0,00% (0/120) | 0,00% (0/120) |
| celular 2 (real) | 5,00% (3/60) | 0,00% (0/60) | 3,33% (2/60) |
| celular 2 (ataque) | 6,67% (8/120) | 0,00% (0/120) | 10,00% (12/120) |
| celular 3 (real) | 5,00% (3/60) | 0,00% (0/60) | 5,00% (3/60) |
| celular 3 (ataque) | 0,83% (1/120) | 0,00% (0/120) | 0,00% (0/120) |
| celular 4 (real) | 10,00% (6/60) | 0,00% (0/60) | 3,33% (2/60) |
| celular 4 (ataque) | 0,83% (1/120) | 1,67% (2/120) | 4,17% (5/120) |
| celular 5 (real) | 3,33% (2/60) | 1,67% (1/60) | 1,67% (1/60) |
| celular 5 (ataque) | 4,17% (5/120) | 0,83% (1/120) | 4,17% (5/120) |
| celular 6 (real) | 6,67% (4/60) | 0,00% (0/60) | 1,67% (1/60) |
| celular 6 (ataque) | 5,83% (7/120) | 0,83% (1/120) | 8,33% (10/120) |
| sessao 1 (real) | 9,17% (11/120) | 1,67% (2/120) | 6,67% (8/120) |
| sessao 1 (ataque) | 4,58% (11/240) | 1,25% (3/240) | 9,17% (22/240) |
| sessao 2 (real) | 7,50% (9/120) | 0,00% (0/120) | 4,17% (5/120) |
| sessao 2 (ataque) | 3,33% (8/240) | 0,00% (0/240) | 2,50% (6/240) |
| sessao 3 (real) | 4,17% (5/120) | 0,00% (0/120) | 2,50% (3/120) |
| sessao 3 (ataque) | 1,67% (4/240) | 0,42% (1/240) | 1,67% (4/240) |

## Erro por condição - P3 dobra 1

Taxa de erro no Test (vídeos errados / vídeos). Real = barrado; ataque = aceito.

| Condição | LMFD-PAD | FLIP-V | SSAN-R |
|---|---|---|---|
| real | 38,33% (23/60) | 11,67% (7/60) | 30,00% (18/60) |
| impressora 1 | 0,00% (0/20) | 0,00% (0/20) | 0,00% (0/20) |
| impressora 2 | 0,00% (0/60) | 0,00% (0/60) | 0,00% (0/60) |
| tela 1 | 0,00% (0/20) | 0,00% (0/20) | 0,00% (0/20) |
| tela 2 | 0,00% (0/60) | 0,00% (0/60) | 0,00% (0/60) |
| celular 1 (real) | 38,33% (23/60) | 11,67% (7/60) | 30,00% (18/60) |
| celular 1 (ataque) | 0,00% (0/160) | 0,00% (0/160) | 0,00% (0/160) |
| sessao 1 (real) | 35,00% (7/20) | 20,00% (4/20) | 30,00% (6/20) |
| sessao 1 (ataque) | 0,00% (0/40) | 0,00% (0/40) | 0,00% (0/40) |
| sessao 2 (real) | 60,00% (12/20) | 10,00% (2/20) | 45,00% (9/20) |
| sessao 2 (ataque) | 0,00% (0/40) | 0,00% (0/40) | 0,00% (0/40) |
| sessao 3 (real) | 20,00% (4/20) | 5,00% (1/20) | 15,00% (3/20) |
| sessao 3 (ataque) | 0,00% (0/80) | 0,00% (0/80) | 0,00% (0/80) |

## Erro por condição - P3 dobra 2

Taxa de erro no Test (vídeos errados / vídeos). Real = barrado; ataque = aceito.

| Condição | LMFD-PAD | FLIP-V | SSAN-R |
|---|---|---|---|
| real | 1,67% (1/60) | 0,00% (0/60) | 5,00% (3/60) |
| impressora 1 | 0,00% (0/20) | 0,00% (0/20) | 0,00% (0/20) |
| impressora 2 | 8,33% (5/60) | 10,00% (6/60) | 23,33% (14/60) |
| tela 1 | 0,00% (0/20) | 0,00% (0/20) | 0,00% (0/20) |
| tela 2 | 0,00% (0/60) | 0,00% (0/60) | 1,67% (1/60) |
| celular 2 (real) | 1,67% (1/60) | 0,00% (0/60) | 5,00% (3/60) |
| celular 2 (ataque) | 3,12% (5/160) | 3,75% (6/160) | 9,38% (15/160) |
| sessao 1 (real) | 5,00% (1/20) | 0,00% (0/20) | 10,00% (2/20) |
| sessao 1 (ataque) | 2,50% (1/40) | 0,00% (0/40) | 7,50% (3/40) |
| sessao 2 (real) | 0,00% (0/20) | 0,00% (0/20) | 5,00% (1/20) |
| sessao 2 (ataque) | 2,50% (1/40) | 5,00% (2/40) | 5,00% (2/40) |
| sessao 3 (real) | 0,00% (0/20) | 0,00% (0/20) | 0,00% (0/20) |
| sessao 3 (ataque) | 3,75% (3/80) | 5,00% (4/80) | 12,50% (10/80) |

## Quem erra junto

| Protocolo | Classe | Erraram | Vídeos |
|---|---|---|---|
| Protocolo I | ataque | LMFD-PAD | 2 |
| Protocolo I | real | LMFD-PAD | 25 |
| Protocolo I | ataque | SSAN-R | 41 |
| Protocolo I | real | SSAN-R | 1 |
| Protocolo I | ataque | LMFD-PAD+SSAN-R | 2 |
| Protocolo I | real | LMFD-PAD+SSAN-R | 5 |
| Protocolo I | real | nenhum | 89 |
| Protocolo I | ataque | nenhum | 435 |
| Protocolo II | ataque | FLIP-V | 1 |
| Protocolo II | real | FLIP-V | 1 |
| Protocolo II | ataque | LMFD-PAD | 14 |
| Protocolo II | real | LMFD-PAD | 14 |
| Protocolo II | ataque | SSAN-R | 21 |
| Protocolo II | real | SSAN-R | 5 |
| Protocolo II | ataque | FLIP-V+SSAN-R | 2 |
| Protocolo II | ataque | LMFD-PAD+SSAN-R | 8 |
| Protocolo II | real | LMFD-PAD+SSAN-R | 10 |
| Protocolo II | ataque | LMFD-PAD+FLIP-V+SSAN-R | 1 |
| Protocolo II | real | LMFD-PAD+FLIP-V+SSAN-R | 1 |
| Protocolo II | real | nenhum | 329 |
| Protocolo II | ataque | nenhum | 673 |
| P3 dobra 1 | real | FLIP-V | 1 |
| P3 dobra 1 | real | LMFD-PAD | 8 |
| P3 dobra 1 | real | SSAN-R | 5 |
| P3 dobra 1 | real | LMFD-PAD+FLIP-V | 2 |
| P3 dobra 1 | real | LMFD-PAD+SSAN-R | 9 |
| P3 dobra 1 | real | LMFD-PAD+FLIP-V+SSAN-R | 4 |
| P3 dobra 1 | real | nenhum | 31 |
| P3 dobra 1 | ataque | nenhum | 160 |
| P3 dobra 2 | ataque | FLIP-V | 2 |
| P3 dobra 2 | ataque | LMFD-PAD | 1 |
| P3 dobra 2 | ataque | SSAN-R | 9 |
| P3 dobra 2 | real | SSAN-R | 2 |
| P3 dobra 2 | ataque | FLIP-V+SSAN-R | 2 |
| P3 dobra 2 | ataque | LMFD-PAD+SSAN-R | 2 |
| P3 dobra 2 | real | LMFD-PAD+SSAN-R | 1 |
| P3 dobra 2 | ataque | LMFD-PAD+FLIP-V+SSAN-R | 2 |
| P3 dobra 2 | real | nenhum | 57 |
| P3 dobra 2 | ataque | nenhum | 142 |

## Fusão (ACER no Test)

| Combinação | Protocolo I | Protocolo II | P3 dobra 1 | P3 dobra 2 |
|---|---|---|---|---|
| LMFD-PAD | 13,12% | 5,83% | 19,17% | 3,96% |
| FLIP-V | 0,00% | 0,56% | 5,83% | 3,75% |
| SSAN-R | 7,71% | 5,97% | 15,00% | 11,25% |
| media simples | 2,08% | 1,81% | 10,00% | 4,38% |
| media ponderada | 0,00% | 0,56% | 5,83% | 3,75% |
| voto 2 de 3 | 2,29% | 2,78% | 12,50% | 4,58% |
| unanimidade | 12,92% | 4,44% | 24,17% | 3,75% |
| cascata voto | 0,00% | 0,69% | 7,50% | 3,75% |
| cascata outros dois aprovam | 0,00% | 0,56% | 9,17% | 3,12% |
| cascata rejeita | 0,00% | 1,39% | 10,83% | 1,25% |
| cascata vale LMFD-PAD | 0,00% | 0,56% | 9,17% | 3,12% |
| cascata vale SSAN-R | 0,00% | 0,69% | 7,50% | 3,75% |
| atributos LMFD-PAD + FLIP-V + SSAN-R | 2,50% | 2,08% | 5,83% | 6,25% |
| atributos LMFD-PAD + FLIP-V | 0,00% | 1,94% | 17,50% | 3,75% |
| atributos LMFD-PAD + SSAN-R | 8,33% | 4,17% | 16,67% | 6,04% |
| atributos FLIP-V + SSAN-R | 2,50% | 1,39% | 1,67% | 5,00% |
| atributos LMFD-PAD | 9,79% | 5,83% | 23,33% | 5,83% |
| atributos FLIP-V | 0,00% | 0,56% | 5,00% | 3,75% |
| atributos SSAN-R | 8,54% | 6,67% | 15,00% | 11,04% |
