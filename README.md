# Bicho & Cia

Painel de operação de uma rede fictícia de petshops com banho e tosa em três unidades de Niterói. Os dados são de exemplo, gerados com semente fixa e consultados em DuckDB.

![A agenda do dia nos dez boxes](docs/img/1-agenda.png)

Para ver, abra [`abrir-petshop.html`](abrir-petshop.html) com duplo clique. Não precisa de servidor.

## O que dá para fazer

1. **Agenda:** o dia inteiro dos dez boxes sem rolar a tela. A altura de cada azulejo é a duração do serviço e a cor é a etapa. O sistema leva o atraso do box para quem vem depois e diz a que horas cada um deve começar de fato. Clique num pet para avançar a etapa, num horário livre para marcar banho (duração e preço saem do porte, do serviço e do clube) ou numa falta para remarcar.
2. **Pets:** último banho, quanto resta da ração, vacina e gasto em 90 dias, com filtros e as seis últimas visitas de cada um.
3. **Caixa:** produtos e banhos prontos na mesma conta. Produto em falta na unidade não pode ser vendido.
4. **Estoque:** o que acabou e quanto vendia por dia, o que vence e quantos dias cada produto dura.
5. **Resultados:** receita contra a meta, unidades, ocupação dos boxes por hora, equipe e recompra de ração, em 7, 30 ou 90 dias.

O que se marca, vende ou avança vale só enquanto a página está aberta.

![Tabela de pets e a ficha ao lado](docs/img/2-pets.png)
![Estoque com faltas e vencimentos primeiro](docs/img/4-estoque.png)
![Resultados de 30 dias](docs/img/5-resultados.png)

## Como foi feito

- **Dados:** Python 3.12, Pandas 3.0 e DuckDB 1.5.4. São 90 dias fechados até 22/11/2026 e o dia 23/11 até as 14h: 1.380 pets, 3.401 horários de banho, 18.888 itens vendidos e 3.780 posições de estoque. A agenda é montada box a box: cada serviço ocupa o tempo que leva, há almoço revezado e o atraso de um atendimento empurra o próximo.
- **Tela:** React 18, TypeScript e Vite 6, com CSS e gráficos SVG próprios, sem biblioteca de componentes.
- **Retratos:** um por raça (23), gerados por IA em quatro folhas no mesmo traço (`arte/retratos`) e recortados por `pipeline/recortar_retratos.py`.
- **Testes:** contas em SQL refeitas em Pandas, dois pets nunca no mesmo box, previsão de atraso e horários livres (Vitest) e a tela conferida no Chrome contra o JSON, em 1920, 1366 e 390 px (`testes/conferir_painel.py`).

## Como rodar

```powershell
pip install -r requirements.txt
python pipeline/gerar_base.py
python pipeline/consultas.py
python -m unittest discover -s testes -v

npm --prefix frontend install
npm --prefix frontend test
npm --prefix frontend run build
python pipeline/empacotar_html.py
python testes/conferir_painel.py
```

## Licença

Código sob licença [MIT](LICENSE).
