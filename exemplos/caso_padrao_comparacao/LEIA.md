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
| Altura escavada H | 4,00 m |
| Sobrecarga q | 10 kPa em todo o terreno atrás (nos apps: de 0 a 30 m da cortina) |
| Camada 1 (atrás, 0 a 3 m) | aterro arenoso: γ = 18 kN/m³, c' = 0, φ' = 30°, E = 20 MPa, ν = 0,30 |
| Camada 2 (atrás abaixo de 3 m e toda a frente) | areia compacta: γ = 19 kN/m³, c' = 0, φ' = 34°, E = 50 MPa, ν = 0,30 |
| Água | sem NA (nos apps: NA a 30 m, abaixo do modelo) |
| Empuxo | Rankine, sem atrito na parede; FS do passivo = 1,5 |
| Estaca | D = 0,70 m a cada 1,00 m, sem viga de coroamento |
| Ficha | 5,00 m (= ficha mínima do método completo, 4,73 m, arredondada a 0,5 m) |

As duas camadas não têm coesão, de propósito: assim não entram as opções do cortina-e-muro para tração no ativo
e para o passivo no nível da escavação, que mudariam a comparação.

No cortina-e-muro, a "ficha analisada" é de 7,0 m, só para as camadas cobrirem o cálculo. O fator da ficha de
projeto está em **1,0**, para comparar o Z direto com a ficha mínima dos apps; a folha usa 1,2.

## Referência do cálculo manual dos apps (só triagem, conferir ao rodar)

| Grandeza | Valor |
|---|---|
| Ficha mínima, método completo (passivo / 1,5) | D_min = 4,73 m; ficha adotada 5,00 m |
| Ponto de rotação | z_O = 8,21 m (4,21 m abaixo do fundo) |
| Momento máximo por estaca (s = 1,00 m) | 204,3 kN·m (método completo); 170,5 kN·m (viga sobre apoio elástico) |
| Deslocamento máximo (viga sobre apoio elástico) | 13,5 mm (δ/H = 0,34 %) |
| Armadura | 13 φ 16 mm |

O cortina-e-muro deu **Z = 4,45 m** com estes dados (conferido ao abrir o arquivo). Ele calcula a ficha pela folha:
ponto de giro x′ e momentos na ponta. Os apps usam o método completo, com o ponto de rotação O e o contra-empuxo
abaixo dele. Parte da diferença vem do método.

## O que comparar

- Ficha: Z do cortina-e-muro × D_min dos apps.
- Empuxos e diagramas: momento máximo e onde ele ocorre, e o cortante.
- FS global do Slide × FS (ΣMsf) do PLAXIS.
- Deslocamento no topo: PLAXIS × viga sobre apoio elástico. O Slide não calcula deslocamento.
- Momento na estaca: PLAXIS × método completo × viga.

Para refazer estes arquivos depois de mudar os dados: `python exemplos/caso_padrao_comparacao/gerar_caso_padrao.py`.
