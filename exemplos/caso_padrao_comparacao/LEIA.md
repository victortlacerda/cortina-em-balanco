# Caso padrão de comparação: cortina em balanço

O mesmo caso nos três programas, para comparar os resultados:

| Arquivo | Onde abrir |
|---|---|
| `caso_padrao_app_slide.json` | app do Slide (`PROGRAMA_SLIDE.bat`) → **Abrir arquivo...** |
| `caso_padrao_app_plaxis.json` | app do PLAXIS (`PROGRAMA_PLAXIS.bat`) → **Abrir arquivo...** |
| `caso_padrao_cortina_e_muro.json` | <https://victortlacerda.github.io/cortina-e-muro/> → **Abrir projeto** |

Nos dois apps o modo já vem em **programa sem otimizador (solução única)**: a mesma estaca vai para o Slide e
para o PLAXIS, sem o otimizador trocar nada. Para ver só o cálculo manual, troque o modo para **só triagem**.

## Dados (iguais nos três)

| Item | Valor |
|---|---|
| Altura escavada H | 6,00 m |
| Sobrecarga q | 20 kPa em todo o terreno atrás (nos apps: de 0 a 30 m da cortina) |
| Camada 1 (0 a 2 m) | aterro arenoso: γ = 18 kN/m³, c' = 0, φ' = 30°, E = 20 MPa, ν = 0,30 |
| Camada 2 (2 a 8 m) | argila siltosa: γ = 17 kN/m³, c' = 15 kPa, φ' = 24°, E = 15 MPa, ν = 0,35 |
| Camada 3 (abaixo de 8 m) | areia compacta: γ = 19 kN/m³, c' = 0, φ' = 34°, E = 50 MPa, ν = 0,30 |
| Água | sem NA (nos apps: NA a 30 m, abaixo do modelo) |
| Empuxo | Rankine, sem atrito na parede; FS do passivo = 1,5 |
| Estaca | D = 0,80 m a cada 1,00 m, sem viga de coroamento |
| Ficha | 6,50 m (= ficha mínima do método completo, 6,23 m, arredondada a 0,5 m) |

Na frente, a argila vai do fundo da escavação (6 m) até 8 m e a areia vem abaixo.

Opções do cortina-e-muro, escolhidas para ficar igual aos apps:
- "Pp1 = 0 no nível da escavação" está **desmarcado**, para o passivo da argila começar em 2c'√Kp, como em Rankine.
- "Zerar empuxo ativo negativo" está marcado. Com estes dados o ativo não fica negativo, então essa opção não muda o resultado.
- A "ficha analisada" é de 8,5 m, para as camadas cobrirem o cálculo.
- O fator da ficha de projeto está em **1,0**, para comparar o Z direto com a ficha mínima dos apps; a folha usa 1,2.

## Referência do cálculo manual dos apps (só triagem, conferir ao rodar)

| Grandeza | Valor |
|---|---|
| Ficha mínima, método completo (passivo / 1,5) | D_min = 6,23 m; ficha adotada 6,50 m |
| Ponto de rotação | z_O = 11,61 m (5,61 m abaixo do fundo) |
| Momento máximo por estaca (s = 1,00 m) | 447,5 kN·m (método completo); 358,2 kN·m (método da viga sobre apoio elástico) |
| Deslocamento máximo (método da viga sobre apoio elástico) | 29,6 mm (δ/H = 0,49 %, no limite de 0,50 %) |
| Armadura | 24 φ 16 mm |

O cortina-e-muro deu **Z = 5,89 m** com estes dados (conferido ao abrir o arquivo). Ele calcula a ficha pela folha:
ponto de giro x′ e momentos na ponta. Os apps usam o método completo, com o ponto de rotação O e o contra-empuxo
abaixo dele. Parte da diferença vem do método.

## O que comparar

- Ficha: Z do cortina-e-muro × D_min dos apps.
- Empuxos e diagramas: momento máximo e onde ele ocorre, e o cortante.
- FS global do Slide × FS (ΣMsf) do PLAXIS.
- Deslocamento no topo: PLAXIS × método da viga sobre apoio elástico. O Slide não calcula deslocamento.
- Momento na estaca: PLAXIS × método completo × método da viga sobre apoio elástico.

Para refazer estes arquivos depois de mudar os dados: `python exemplos/caso_padrao_comparacao/gerar_caso_padrao.py`.
