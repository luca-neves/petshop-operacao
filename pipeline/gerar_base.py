"""Gerador determinístico da base operacional do petshop Bicho & Cia (90 dias).

Cria o banco DuckDB em dados/petshop.duckdb com seis tabelas relacionais:
unidades, produtos, clientes_pets, agendamentos_bt, vendas_itens e estoque_diario.
Dados sintéticos com semente fixa (20261123) para reproduzir os mesmos números.
"""
from __future__ import annotations

import math
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

import duckdb
import pandas as pd

SEMENTE = 20261123
DATA_REFERENCIA = date(2026, 11, 22)  # último dia fechado
DATA_EM_ANDAMENTO = date(2026, 11, 23)  # dia parcial até 14h
DIAS_HISTORICO = 90
AGORA_MIN = 14 * 60  # a foto do dia parcial é tirada às 14h
# Dias zerados avulsos dos últimos 30 (0 = mais antigo). Lista fixa: antes saíam de hash(), que o Python muda a cada execução.
RUPTURAS_PONTUAIS = {
    ("UNI-CTR", "ACE-003"): (23,), ("UNI-CTR", "FAR-003"): (11, 13), ("UNI-CTR", "FAR-007"): (8, 10), ("UNI-CTR", "HIG-002"): (13, 15),
    ("UNI-CTR", "HIG-003"): (26,), ("UNI-CTR", "PET-005"): (7, 9), ("UNI-CTR", "RAC-001"): (8,), ("UNI-CTR", "RAC-004"): (17,),
    ("UNI-CTR", "RAC-010"): (21,), ("UNI-ICA", "ACE-003"): (23, 25), ("UNI-ICA", "FAR-002"): (25,), ("UNI-ICA", "FAR-006"): (24,),
    ("UNI-ICA", "HIG-004"): (25, 27), ("UNI-ICA", "PET-005"): (7, 9), ("UNI-ICA", "RAC-007"): (12, 14), ("UNI-ING", "ACE-001"): (14, 16),
    ("UNI-ING", "FAR-003"): (16, 18), ("UNI-ING", "HIG-002"): (18, 20), ("UNI-ING", "HIG-003"): (4,), ("UNI-ING", "RAC-001"): (13,),
    ("UNI-ING", "RAC-002"): (8,), ("UNI-ING", "RAC-005"): (1,), ("UNI-ING", "RAC-008"): (29,),
}
# Boxes que hoje voltaram tarde do almoço, em minutos: a tela precisa ter um atraso de verdade para mostrar
ATRASO_DE_HOJE = {("UNI-ING", 1): 20, ("UNI-CTR", 1): 25}
INICIO = DATA_REFERENCIA - timedelta(days=DIAS_HISTORICO - 1)  # 25/08/2026

RAIZ = Path(__file__).resolve().parent.parent
CAMINHO_BANCO = RAIZ / "dados" / "petshop.duckdb"


def _unidades() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "unidade_id": "UNI-ICA",
                "nome": "Icaraí",
                "bairro": "Icaraí · Niterói",
                "boxes_bt": 4,
                "meta_receita_mes": 490000.0,
                "meta_ocupacao_bt": 0.78,
                "meta_ruptura_max": 0.035,
            },
            {
                "unidade_id": "UNI-CTR",
                "nome": "Centro",
                "bairro": "Centro · Niterói",
                "boxes_bt": 3,
                "meta_receita_mes": 385000.0,
                "meta_ocupacao_bt": 0.75,
                "meta_ruptura_max": 0.04,
            },
            {
                "unidade_id": "UNI-ING",
                "nome": "Ingá",
                "bairro": "Ingá · Niterói",
                "boxes_bt": 3,
                "meta_receita_mes": 310000.0,
                "meta_ocupacao_bt": 0.76,
                "meta_ruptura_max": 0.035,
            },
        ]
    )


def _produtos() -> pd.DataFrame:
    # Mix realista de petshop: ração seca tem alto giro e margem menor (~22-26%);
    # farmácia, higiene e acessórios puxam a margem bruta (~42-56%).
    catalogo = [
        # (sku, nome, categoria, marca, preco_venda, custo_unit, peso_kg, ciclo_recompra_dias, curva_abc)
        ("RAC-001", "Ração Premier Cães Adultos Raças Médias 15kg", "Ração Seca", "Premier", 269.90, 207.80, 15.0, 34, "A"),
        ("RAC-002", "Ração Golden Formula Cães Adultos Frango 15kg", "Ração Seca", "Golden", 174.90, 134.70, 15.0, 32, "A"),
        ("RAC-003", "Ração Royal Canin Mini Adulto 7,5kg", "Ração Seca", "Royal Canin", 294.00, 223.40, 7.5, 36, "A"),
        ("RAC-004", "Ração Golden Gatos Castrados Salmão 10,1kg", "Ração Seca", "Golden", 168.90, 128.30, 10.1, 42, "A"),
        ("RAC-005", "Ração N&D Prime Cães Mini Frango 10,1kg", "Ração Seca", "Farmina", 389.00, 291.75, 10.1, 38, "A"),
        ("RAC-006", "Ração Premier Gatos Castrados Ambientes Internos 7,5kg", "Ração Seca", "Premier", 239.90, 182.30, 7.5, 40, "A"),
        ("RAC-007", "Ração Biofresh Cães Pequenos 10,1kg", "Ração Seca", "Biofresh", 339.00, 254.25, 10.1, 39, "B"),
        ("RAC-008", "Ração GranPlus Choice Cães Adultos 15kg", "Ração Seca", "GranPlus", 149.90, 116.90, 15.0, 30, "B"),
        ("RAC-009", "Ração Royal Canin Renal Cães 10,1kg", "Ração Seca", "Royal Canin", 429.00, 317.40, 10.1, 35, "B"),
        ("RAC-010", "Ração Fórmula Natural Life Gatos 7kg", "Ração Seca", "Adimax", 198.00, 150.50, 7.0, 38, "B"),
        ("RAC-011", "Ração Special Dog Prime Raças Grandes 15kg", "Ração Seca", "Special Dog", 184.90, 142.30, 15.0, 28, "C"),
        ("RAC-012", "Ração Guabi Natural Gatos Castrados 7,5kg", "Ração Seca", "Guabi", 224.00, 170.20, 7.5, 40, "C"),

        ("PET-001", "Sachê Whiskas Atum ao Molho 85g (cx 12)", "Úmida & Petiscos", "Whiskas", 42.90, 26.60, 1.0, 0, "A"),
        ("PET-002", "Sachê Royal Canin Urinary Gatos 85g (cx 12)", "Úmida & Petiscos", "Royal Canin", 129.90, 81.80, 1.0, 0, "A"),
        ("PET-003", "Petisco Bifinho Keldog Carne 500g", "Úmida & Petiscos", "Keldog", 29.90, 17.30, 0.5, 0, "B"),
        ("PET-004", "Churu Atum com Frango Tubo 56g", "Úmida & Petiscos", "Inaba", 24.90, 13.70, 0.1, 0, "A"),
        ("PET-005", "Ossinho Natural Traqueia Bovina (pct 3)", "Úmida & Petiscos", "Bark", 36.90, 20.30, 0.3, 0, "B"),
        ("PET-006", "Patê Premier Gourmet Cães Cordeiro 100g", "Úmida & Petiscos", "Premier", 14.90, 8.90, 0.1, 0, "C"),
        ("PET-007", "Snack Dental Pedigree Dentastix Médio 7un", "Úmida & Petiscos", "Pedigree", 28.50, 17.60, 0.2, 0, "B"),
        ("PET-008", "Biscoito Premier Cookie Cães Filhotes 250g", "Úmida & Petiscos", "Premier", 22.90, 13.50, 0.25, 0, "C"),

        ("FAR-001", "Antipulgas Simparic Cães 10 a 20kg (3 comp.)", "Farmácia", "Zoetis", 259.90, 148.10, 0.1, 90, "A"),
        ("FAR-002", "Antipulgas Bravecto Cães 10 a 20kg", "Farmácia", "MSD", 234.90, 136.20, 0.1, 84, "A"),
        ("FAR-003", "Antipulgas NexGard Spectra 7,5 a 15kg (1 comp.)", "Farmácia", "Boehringer", 118.90, 67.80, 0.05, 30, "A"),
        ("FAR-004", "Vermífugo Drontal Plus 10kg (4 comp.)", "Farmácia", "Elanco", 79.90, 44.70, 0.05, 90, "B"),
        ("FAR-005", "Suplemento Condroton 500mg 60 comp.", "Farmácia", "Vetnil", 124.90, 69.90, 0.2, 60, "B"),
        ("FAR-006", "Otológico Auritop 30g", "Farmácia", "Ourofino", 89.90, 50.30, 0.05, 0, "B"),
        ("FAR-007", "Pipeta Revolution Gatos até 7,5kg", "Farmácia", "Zoetis", 96.00, 53.70, 0.05, 30, "A"),
        ("FAR-008", "Probiótico Organew Pasta 12g", "Farmácia", "Vetnil", 44.90, 24.70, 0.02, 0, "C"),

        ("HIG-001", "Areia Higiênica Pipicat Classic 12kg", "Higiene & Areia", "Pipicat", 46.90, 29.10, 12.0, 21, "A"),
        ("HIG-002", "Areia Biodegradável Viva Verde Grãos Mistos 4kg", "Higiene & Areia", "Viva Verde", 69.90, 41.90, 4.0, 24, "A"),
        ("HIG-003", "Tapete Higiênico Super Secão Citrus 30un", "Higiene & Areia", "Petix", 84.90, 50.90, 1.5, 25, "A"),
        ("HIG-004", "Shampoo Neutro Pet Society Hydra 500ml", "Higiene & Areia", "Pet Society", 68.00, 37.40, 0.5, 0, "B"),
        ("HIG-005", "Lenço Umedecido Chalesco 75un", "Higiene & Areia", "Chalesco", 24.90, 13.90, 0.3, 0, "C"),
        ("HIG-006", "Eliminador de Odores Herbalvet 1L", "Higiene & Areia", "Ourofino", 72.00, 41.00, 1.0, 0, "B"),
        ("HIG-007", "Areia Sílica Chalesco Cristal 1,8kg", "Higiene & Areia", "Chalesco", 54.90, 32.90, 1.8, 25, "B"),

        ("ACE-001", "Guia Retrátil Flexi New Classic 5m Média", "Acessórios", "Flexi", 139.90, 67.15, 0.3, 0, "B"),
        ("ACE-002", "Cama Nuvem Pelúcia Média Cinza", "Acessórios", "Bicho & Cia", 189.90, 87.35, 1.4, 0, "B"),
        ("ACE-003", "Peitoral Antipuxão Zee.Dog M", "Acessórios", "Zee.Dog", 169.00, 82.80, 0.25, 0, "A"),
        ("ACE-004", "Arranhador Poste Sisal com Bola", "Acessórios", "São Pet", 149.90, 68.95, 2.2, 0, "B"),
        ("ACE-005", "Brinquedo Kong Classic Vermelho M", "Acessórios", "Kong", 119.90, 57.55, 0.2, 0, "A"),
        ("ACE-006", "Comedouro Inox Duplo Antiderrapante", "Acessórios", "Chalesco", 64.90, 29.85, 0.6, 0, "C"),
        ("ACE-007", "Caixa de Transporte nº 2 Aviação", "Acessórios", "Furacão Pet", 154.90, 74.35, 1.8, 0, "C"),
    ]
    return pd.DataFrame(
        catalogo,
        columns=[
            "sku",
            "nome",
            "categoria",
            "marca",
            "preco_venda",
            "custo_unit",
            "peso_kg",
            "ciclo_recompra_dias",
            "curva_abc",
        ],
    )


def _clientes_e_pets(rng: random.Random) -> pd.DataFrame:
    nomes_tutores = [
        "Ana Beatriz Costa", "Bruno Henrique Lima", "Camila Ferreira", "Daniela Souza",
        "Eduardo Rocha", "Fernanda Almeida", "Gabriel Teixeira", "Helena Cardoso",
        "Igor Nogueira", "Juliana Mendes", "Lucas Ribeiro", "Mariana Gomes",
        "Natália Barbosa", "Otávio Carvalho", "Patrícia Duarte", "Rafael Monteiro",
        "Renata Vieira", "Rodrigo Nascimento", "Sabrina Azevedo", "Thiago Moreira",
        "Vanessa Batista", "Vinícius Farias", "Aline Pires", "Caio Siqueira",
    ]
    nomes_pets = [
        "Thor", "Mel", "Luna", "Bob", "Amora", "Fred", "Nina", "Bento",
        "Lola", "Pipoca", "Theo", "Maya", "Zeca", "Cacau", "Pingo", "Toby",
        "Chico", "Belinha", "Oliver", "Mia", "Simba", "Nala", "Luke", "Frida",
    ]
    unidades = ["UNI-ICA", "UNI-CTR", "UNI-ING"]
    pesos_uni = [0.44, 0.31, 0.25]
    racas_cao = {
        "P": ["Shih-tzu", "Spitz Alemão", "Yorkshire", "Pug", "Lhasa Apso", "Dachshund"],
        "M": ["Bulldog Francês", "Cocker Spaniel", "Beagle", "SRD Caramelo", "Border Collie"],
        "G": ["Golden Retriever", "Labrador", "Pastor Alemão", "Husky Siberiano", "Boxer"],
    }
    racas_gato = {
        "P": ["SRD Siamês", "Persa", "Ragdoll", "Angorá"],
        "M": ["Maine Coon", "British Shorthair", "SRD Rajado"],
    }
    pelagens = [
        ("Dourado", "#D99B4E"),
        ("Caramelo", "#B9743E"),
        ("Creme", "#E8DFCF"),
        ("Cinza", "#8A94A3"),
        ("Preto", "#2E333D"),
        ("Chocolate", "#6E4730"),
    ]
    # A cor segue a raça (e o retrato dela na tela); o sorteio continua existindo para não mudar os seguintes.
    pelagem_da_raca = {
        "Shih-tzu": "Creme", "Spitz Alemão": "Dourado", "Yorkshire": "Dourado", "Pug": "Creme", "Lhasa Apso": "Dourado", "Dachshund": "Preto",
        "Bulldog Francês": "Chocolate", "Cocker Spaniel": "Dourado", "Beagle": "Caramelo", "SRD Caramelo": "Caramelo", "Border Collie": "Preto",
        "Golden Retriever": "Dourado", "Labrador": "Creme", "Pastor Alemão": "Preto", "Husky Siberiano": "Cinza", "Boxer": "Caramelo",
        "SRD Siamês": "Creme", "Persa": "Creme", "Ragdoll": "Creme", "Angorá": "Creme", "Maine Coon": "Caramelo", "British Shorthair": "Cinza",
        "SRD Rajado": "Cinza",
    }
    alertas_cao = ["Dócil com outros cães", "Dócil com outros cães", "Usar secador silencioso", "Alérgico a perfume",
                   "Patas traseiras sensíveis", "Idoso, dar pausas"]
    alertas_gato = ["Dócil no colo", "Dócil no colo", "Usar secador silencioso", "Alérgico a perfume",
                    "Manter longe de cães", "Idoso, dar pausas"]

    registros = []
    for i in range(1, 1381):
        uni = rng.choices(unidades, weights=pesos_uni, k=1)[0]
        especie = "Gato" if rng.random() < 0.34 else "Cão"
        if especie == "Gato":
            porte = rng.choices(["P", "M"], weights=[0.75, 0.25], k=1)[0]
            raca = rng.choice(racas_gato[porte])
            peso_pet = round(rng.uniform(3.0, 5.2) if porte == "P" else rng.uniform(5.3, 8.4), 1)
        else:
            porte = rng.choices(["P", "M", "G"], weights=[0.46, 0.34, 0.20], k=1)[0]
            raca = rng.choice(racas_cao[porte])
            peso_pet = round(
                rng.uniform(3.5, 9.5) if porte == "P" else rng.uniform(10.0, 21.0) if porte == "M" else rng.uniform(22.0, 38.0),
                1,
            )
        rng.choice(pelagens)
        pelagem_nome = pelagem_da_raca[raca]
        pelagem_hex = dict(pelagens)[pelagem_nome]
        racao_pref = rng.choice(["RAC-004", "RAC-006", "RAC-010", "RAC-012"]) if especie == "Gato" else rng.choice(
            ["RAC-001", "RAC-002", "RAC-003", "RAC-005", "RAC-007", "RAC-008", "RAC-009", "RAC-011"]
        )
        # 24% assinantes do clube de ração/banho, 76% avulso
        clube = rng.random() < 0.24
        vacina_atrasada_dias = rng.randint(-120, 45)
        data_cadastro = INICIO - timedelta(days=rng.randint(10, 420))
        registros.append(
            {
                "cliente_id": f"CLI-{i:04d}",
                "nome_tutor": f"{rng.choice(nomes_tutores)} #{i:03d}" if i > 240 else rng.choice(nomes_tutores),
                "unidade_principal": uni,
                "nome_pet": rng.choice(nomes_pets),
                "especie": especie,
                "porte": porte,
                "raca": raca,
                "peso_pet_kg": peso_pet,
                "pelagem_nome": pelagem_nome,
                "pelagem_hex": pelagem_hex,
                "alerta_cuidado": rng.choice(alertas_gato if especie == "Gato" else alertas_cao),
                "telefone": f"(21) 9{(9100 + (i * 37) % 899):04d}-{(1000 + (i * 73) % 8999):04d}",
                "racao_habitual_sku": racao_pref,
                "clube_assinante": clube,
                "vacina_vencimento": DATA_REFERENCIA - timedelta(days=vacina_atrasada_dias),
                "data_cadastro": data_cadastro,
            }
        )
    df = pd.DataFrame(registros)
    # Limpar sufixo # para visual limpo mantendo nome completo variado
    sobrenomes = ["Silva", "Santos", "Oliveira", "Pereira", "Araújo", "Martins", "Melo", "Correia", "Dias", "Cunha"]
    primeiros = ["Ana", "Bruno", "Camila", "Daniela", "Eduardo", "Fernanda", "Gabriel", "Helena", "Igor", "Juliana",
                 "Lucas", "Mariana", "Natália", "Otávio", "Patrícia", "Rafael", "Renata", "Rodrigo", "Sabrina", "Thiago"]
    df["nome_tutor"] = [f"{primeiros[idx % len(primeiros)]} {sobrenomes[(idx // len(primeiros)) % len(sobrenomes)]}" for idx in range(len(df))]
    # Nome e peso com sorteio próprio: mais nomes, para a agenda não repetir três Bentos no dia, e peso que a raça pesa de verdade
    r2 = random.Random(SEMENTE + 2)
    nomes = """Thor Mel Luna Bob Amora Fred Nina Bento Lola Pipoca Theo Maya Zeca Cacau Pingo Toby Chico Belinha Oliver Mia Simba Nala Luke Frida
        Paçoca Jujuba Tapioca Farofa Banoffe Kiwi Açaí Feijão Batata Canela Cookie Nescau Café Mingau Quindim Cuscuz Pitanga Caju Jaca
        Dom Duque Barão Pandora Athena Zeus Apolo Atlas Odin Loki Freya Íris Flora Aurora Estrela Nuvem Trovão Faísca
        Romeu Julieta Capitu Machado Clarice Noel Cartola Elza Gil Rita Raul Tim Djavan Marisa Cazuza Elis Tom Vinícius Dorival Nara
        Billy Max Rex Bruce Duda Teca Tuca Lilica Sansão Dalila Bolinha Pitoco Ziggy Olívia Margot Chanel Gaia Kira""".split()
    df["nome_pet"] = [r2.choice(nomes) for _ in range(len(df))]
    quilos = {
        "Shih-tzu": (5, 8), "Spitz Alemão": (2, 4), "Yorkshire": (2, 4), "Pug": (6, 9), "Lhasa Apso": (6, 8), "Dachshund": (6, 10),
        "Bulldog Francês": (10, 14), "Cocker Spaniel": (11, 15), "Beagle": (10, 14), "SRD Caramelo": (12, 20), "Border Collie": (14, 20),
        "Golden Retriever": (27, 34), "Labrador": (27, 36), "Pastor Alemão": (28, 38), "Husky Siberiano": (18, 27), "Boxer": (26, 32),
        "SRD Siamês": (3, 5), "Persa": (3, 6), "Ragdoll": (5, 8), "Angorá": (3, 5), "Maine Coon": (6, 9), "British Shorthair": (4, 7), "SRD Rajado": (3, 6),
    }
    df["peso_pet_kg"] = [round(r2.uniform(*quilos[raca]), 1) for raca in df["raca"]]
    return df


def expediente(dow: int) -> tuple[int, int]:
    """Abertura e fechamento do banho e tosa, em minutos do dia (0 = segunda)."""
    return (8 * 60, 18 * 60) if dow == 5 else (9 * 60, 19 * 60)


def inicio_almoco(box: int) -> int:
    """Uma hora por box, revezando: ímpar às 12h, par às 13h."""
    return 12 * 60 if box % 2 else 13 * 60


def _passo(minutos: float) -> int:
    return int(math.ceil(minutos / 15 - 1e-9) * 15)


def _momento(dia: date, minuto: int) -> datetime:
    return datetime.combine(dia, time(0, 0)) + timedelta(minutes=minuto)


def _preco(base: float, mult_porte: dict[str, float], cli: dict) -> float:
    preco = round(base * mult_porte[cli["porte"]], 2)
    return round(preco * 0.85, 2) if cli["clube_assinante"] else preco


def _agendamentos_bt(clientes: pd.DataFrame, unidades: pd.DataFrame) -> pd.DataFrame:
    """Agenda por box em passos de 15 min: cada atendimento ocupa o tempo que dura e nunca encosta no seguinte.

    O previsto (data_hora + duracao_prevista_min) é o que a recepção marcou. O real (inicio_real, fim_real) carrega o atraso
    do box: quem começa depois do anterior terminar tarde também atrasa.
    """
    rng = random.Random(SEMENTE + 1)  # sorteio próprio: mexer na agenda não muda o cadastro
    equipe = {
        "UNI-ICA": ["Carla Souza", "Diego Lemos", "Paula Reis", "Mateus Faria"],
        "UNI-CTR": ["Larissa Pinto", "André Gomes", "Bianca Ramos"],
        "UNI-ING": ["Fernanda Cruz", "João Vitor", "Tainá Lopes"],
    }
    servicos = [
        ("Banho", 55, 65.0, 0.54),
        ("Banho e tosa higiênica", 75, 92.0, 0.25),
        ("Banho e tosa completa", 105, 138.0, 0.14),
        ("Banho e hidratação", 70, 108.0, 0.07),
    ]
    pesos = [x[3] for x in servicos]
    mult_porte = {"P": 1.0, "M": 1.2, "G": 1.48}
    mult_tempo = {"P": 0.9, "M": 1.0, "G": 1.2}
    por_unidade = {u: clientes[clientes["unidade_principal"] == u].to_dict("records") for u in unidades["unidade_id"]}
    ultimo_banho: dict[str, date] = {}

    rows = []
    for offset in range(DIAS_HISTORICO + 1):  # inclui 23/11 parcial
        dia = INICIO + timedelta(days=offset)
        eh_hoje = dia == DATA_EM_ANDAMENTO
        dow = dia.weekday()
        if dow == 6:  # domingo não tem banho e tosa
            continue
        # Sábado lota, segunda a quarta sobram horários; hoje (uma segunda) foi deixado mais cheio para a tela ter o que mostrar
        cheio = 0.80 if eh_hoje else {0: 0.50, 1: 0.45, 2: 0.52, 3: 0.72, 4: 0.82, 5: 0.93}[dow]
        abre, fecha = expediente(dow)
        for _, urow in unidades.iterrows():
            uid = urow["unidade_id"]
            prob_falta = {"UNI-ICA": 0.065, "UNI-CTR": 0.128, "UNI-ING": 0.072}[uid]
            for box in range(1, int(urow["boxes_bt"]) + 1):
                almoco = inicio_almoco(box)
                t = abre
                livre_real = abre
                while t < fecha - 30:
                    if almoco <= t < almoco + 60:
                        t = almoco + 60
                        continue
                    alvo = min(0.96, cheio * (1.06 if t < 15 * 60 or dow == 5 else 0.82))
                    # marcar com p e pular meia hora com 1 - p dá, na média, a ocupação alvo para serviços de ~75 min
                    if rng.random() > 30 * alvo / (75 * (1 - alvo) + 30 * alvo):
                        t += 30
                        continue
                    cli = rng.choice(por_unidade[uid])
                    while (dia - ultimo_banho.get(cli["cliente_id"], date.min)).days < 10:
                        cli = rng.choice(por_unidade[uid])
                    limite = almoco if t < almoco else fecha
                    cabem = [x for x in servicos if t + _passo(x[1] * mult_tempo[cli["porte"]]) <= limite]
                    if not cabem:
                        t += 15
                        continue
                    nome, minutos, preco, _ = rng.choices(cabem, weights=[pesos[servicos.index(x)] for x in cabem], k=1)[0]
                    previsto = _passo(minutos * mult_tempo[cli["porte"]])
                    ultimo_banho[cli["cliente_id"]] = dia
                    valor = _preco(preco, mult_porte, cli)

                    inicio = max(t + rng.randint(-3, 6), livre_real) + (ATRASO_DE_HOJE.get((uid, box), 0) if eh_hoje and t >= 13 * 60 else 0)
                    fim = inicio + max(35, previsto + rng.randint(-10, 16 if (dow == 5 or uid == "UNI-CTR") else 8))
                    sorte = rng.random()
                    if sorte < prob_falta and not (eh_hoje and t + 15 > AGORA_MIN):
                        status = "no_show"
                    elif sorte < prob_falta + 0.045 and not eh_hoje:
                        status = "cancelado"
                    elif not eh_hoje or fim <= AGORA_MIN:
                        status = "concluido"
                    else:
                        status = "em_atendimento" if inicio <= AGORA_MIN else "agendado"
                    comecou, acabou = status in ("concluido", "em_atendimento"), status == "concluido"
                    if comecou:
                        livre_real = fim
                    rows.append(
                        {
                            "agendamento_id": f"AG-{len(rows) + 1:05d}",
                            "data_hora": _momento(dia, t),
                            "data": dia,
                            "hora": t // 60,
                            "unidade_id": uid,
                            "box": f"Box {box}",
                            "profissional": equipe[uid][box - 1],
                            "cliente_id": cli["cliente_id"],
                            "especie": cli["especie"],
                            "porte": cli["porte"],
                            "servico": nome,
                            "status": status,
                            "duracao_prevista_min": previsto,
                            "duracao_real_min": fim - inicio if acabou else 0,
                            "inicio_real": _momento(dia, inicio) if comecou else None,
                            "fim_real": _momento(dia, fim) if acabou else None,
                            "receita_servico": valor if acabou else 0.0,
                            "valor_previsto": valor,
                        }
                    )
                    t += previsto
    return pd.DataFrame(rows)


def _vendas_e_estoque(
    rng: random.Random,
    unidades: pd.DataFrame,
    produtos: pd.DataFrame,
    clientes: pd.DataFrame,
    agendamentos: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    prod_map = produtos.set_index("sku").to_dict("index")
    skus = list(prod_map.keys())
    peso_abc = {"A": 4.2, "B": 1.8, "C": 0.75}
    sku_weights = [peso_abc[prod_map[s]["curva_abc"]] for s in skus]

    clientes_por_uni = {
        u: clientes[clientes["unidade_principal"] == u].to_dict("records")
        for u in unidades["unidade_id"]
    }

    # Simular ruptura intencional e realista nos últimos dias para gerar alertas acionáveis no painel:
    # Em Icaraí, 3 SKUs curva A ficaram zerados nos últimos 3-5 dias; no Centro, 2 SKUs; no Ingá, 1 SKU.
    rupturas_programadas = {
        ("UNI-ICA", "RAC-001"): 4,
        ("UNI-ICA", "FAR-001"): 3,
        ("UNI-ICA", "HIG-002"): 2,
        ("UNI-CTR", "RAC-004"): 5,
        ("UNI-CTR", "FAR-003"): 3,
        ("UNI-ING", "RAC-003"): 2,
    }
    # Lotes próximos do vencimento (<= 30 dias na data de referência)
    lotes_vencendo = {
        ("UNI-CTR", "PET-002"): 14,
        ("UNI-ICA", "FAR-005"): 19,
        ("UNI-ING", "RAC-009"): 24,
        ("UNI-CTR", "PET-006"): 11,
    }

    # Vendas vindas do cross-sell do Banho & Tosa no balcão (diferença realista entre profissionais e unidades)
    taxa_cross_uni = {"UNI-ICA": 0.34, "UNI-CTR": 0.19, "UNI-ING": 0.28}
    concluidos = agendamentos[agendamentos["status"] == "concluido"]
    cli_map = clientes.set_index("cliente_id").to_dict("index")

    vendas_rows = []
    venda_seq = 1
    item_seq = 1

    # 1) Compras vinculadas ao Banho & Tosa (cross-sell no balcão)
    skus_impulso = [s for s in skus if prod_map[s]["categoria"] in ("Úmida & Petiscos", "Acessórios", "Farmácia", "Higiene & Areia")]
    for _, ag in concluidos.iterrows():
        uid = ag["unidade_id"]
        bonus_prof = 0.08 if ag["profissional"] in ("Carla Souza", "Fernanda Cruz") else 0.0
        if rng.random() > (taxa_cross_uni[uid] + bonus_prof):
            continue
        vid = f"VND-{venda_seq:06d}"
        venda_seq += 1
        hora_compra = ag["fim_real"] + timedelta(minutes=rng.randint(3, 18))
        n_itens = rng.choices([1, 2, 3], weights=[0.58, 0.31, 0.11], k=1)[0]
        escolhidos = rng.sample(skus_impulso, k=n_itens)
        for sku in escolhidos:
            p = prod_map[sku]
            qtd = 1 if p["preco_venda"] > 60 else rng.choices([1, 2], weights=[0.75, 0.25], k=1)[0]
            vendas_rows.append(
                {
                    "item_id": f"ITM-{item_seq:07d}",
                    "venda_id": vid,
                    "data_hora": hora_compra,
                    "data": ag["data"],
                    "unidade_id": uid,
                    "cliente_id": ag["cliente_id"],
                    "agendamento_id": ag["agendamento_id"],
                    "canal": "Balcão PDV",
                    "sku": sku,
                    "quantidade": qtd,
                    "preco_unitario": p["preco_venda"],
                    "custo_unitario": p["custo_unit"],
                    "desconto": 0.0,
                    "receita_liquida": round(qtd * p["preco_venda"], 2),
                    "margem_bruta": round(qtd * (p["preco_venda"] - p["custo_unit"]), 2),
                }
            )
            item_seq += 1

    # 2) Compras regulares de loja (PDV + Delivery + Clube de Ração)
    # Gerar comportamento de recompra realista para tutores de ração seca, deixando ~115 tutores atrasados!
    clube_atrasados_ids = set(clientes.sample(n=125, random_state=SEMENTE)["cliente_id"].tolist())

    for offset in range(DIAS_HISTORICO + 1):
        dia = INICIO + timedelta(days=offset)
        eh_hoje = dia == DATA_EM_ANDAMENTO
        dow = dia.weekday()
        fator_dia = {0: 0.88, 1: 0.85, 2: 0.92, 3: 0.96, 4: 1.12, 5: 1.38, 6: 0.62}[dow]
        dias_para_fim = (DATA_REFERENCIA - dia).days

        for _, urow in unidades.iterrows():
            uid = urow["unidade_id"]
            base_cupons = {"UNI-ICA": 46, "UNI-CTR": 34, "UNI-ING": 29}[uid]
            n_cupons = int(round(base_cupons * fator_dia * rng.uniform(0.90, 1.10)))
            if eh_hoje:
                n_cupons = int(round(n_cupons * 0.56))  # parcial até 14h

            for _ in range(n_cupons):
                cli = rng.choice(clientes_por_uni[uid])
                cid = cli["cliente_id"]
                hora_v = rng.randint(9, 14 if eh_hoje else (18 if dow == 6 else 20))
                min_v = rng.randint(0, 59)
                dt_v = datetime.combine(dia, time(hora_v, min_v))
                canal = rng.choices(["Balcão PDV", "Delivery Local", "Clube Assinatura"], weights=[0.66, 0.21, 0.13], k=1)[0]
                if cli["clube_assinante"] and rng.random() < 0.45:
                    canal = "Clube Assinatura"

                vid = f"VND-{venda_seq:06d}"
                venda_seq += 1
                n_itens = rng.choices([1, 2, 3, 4], weights=[0.42, 0.34, 0.17, 0.07], k=1)[0]

                # Se este cliente está marcado como "em atraso de recompra", não compra ração seca nos últimos 42 dias
                pode_comprar_racao = not (cid in clube_atrasados_ids and dias_para_fim <= 42)
                skus_cand = []
                for _k in range(n_itens):
                    if _k == 0 and pode_comprar_racao and rng.random() < 0.44:
                        sku = cli["racao_habitual_sku"]
                    else:
                        sku = rng.choices(skus, weights=sku_weights, k=1)[0]
                    # Respeitar rupturas programadas (não vende se zerou no estoque nos últimos dias)
                    if (uid, sku) in rupturas_programadas and 0 <= dias_para_fim < rupturas_programadas[(uid, sku)]:
                        continue
                    if not pode_comprar_racao and prod_map[sku]["categoria"] == "Ração Seca":
                        sku = rng.choice(skus_impulso)
                    if sku not in skus_cand:
                        skus_cand.append(sku)

                if not skus_cand:
                    skus_cand = [rng.choice(skus_impulso)]

                for sku in skus_cand:
                    p = prod_map[sku]
                    qtd = 1 if p["preco_venda"] >= 70 else rng.choices([1, 2, 3], weights=[0.70, 0.22, 0.08], k=1)[0]
                    desc_rate = 0.08 if canal == "Clube Assinatura" else (0.05 if rng.random() < 0.10 else 0.0)
                    bruto = qtd * p["preco_venda"]
                    desc = round(bruto * desc_rate, 2)
                    liq = round(bruto - desc, 2)
                    margem = round(liq - (qtd * p["custo_unit"]), 2)
                    vendas_rows.append(
                        {
                            "item_id": f"ITM-{item_seq:07d}",
                            "venda_id": vid,
                            "data_hora": dt_v,
                            "data": dia,
                            "unidade_id": uid,
                            "cliente_id": cid,
                            "agendamento_id": None,
                            "canal": canal,
                            "sku": sku,
                            "quantidade": qtd,
                            "preco_unitario": p["preco_venda"],
                            "custo_unitario": p["custo_unit"],
                            "desconto": desc,
                            "receita_liquida": liq,
                            "margem_bruta": margem,
                        }
                    )
                    item_seq += 1

    vendas_df = pd.DataFrame(vendas_rows)

    # 3) Posição de estoque para os últimos 30 dias (usada para cálculo de taxa de ruptura, cobertura e perda estimada)
    demanda_30d = (
        vendas_df[vendas_df["data"] > DATA_REFERENCIA - timedelta(days=30)]
        .groupby(["unidade_id", "sku"])["quantidade"]
        .sum()
        .to_dict()
    )
    estoque_rows = []
    for offset_est in range(30):
        dia = DATA_REFERENCIA - timedelta(days=29 - offset_est)
        dias_para_fim = (DATA_REFERENCIA - dia).days
        for uid in unidades["unidade_id"]:
            for sku in skus:
                p = prod_map[sku]
                g30 = demanda_30d.get((uid, sku), 0)
                media_dia = max(0.15, g30 / 30.0)
                dias_rup = rupturas_programadas.get((uid, sku), 0)
                # Além das rupturas atuais no fim do ciclo, simula alguns dias pontuais zerados em outras datas
                rup_hist = offset_est in RUPTURAS_PONTUAIS.get((uid, sku), ())
                if (dias_rup > 0 and dias_para_fim < dias_rup) or rup_hist:
                    saldo = 0
                    ruptura_flag = True
                else:
                    alvo_dias = 18 if p["curva_abc"] == "A" else (22 if p["curva_abc"] == "B" else 28)
                    saldo = max(2, int(round(media_dia * alvo_dias * rng.uniform(0.65, 1.25))))
                    ruptura_flag = False
                dias_cobertura = round(saldo / media_dia, 1) if media_dia > 0 else 0.0
                venc_dias = lotes_vencendo.get((uid, sku), rng.randint(75, 290))
                estoque_rows.append(
                    {
                        "data": dia,
                        "unidade_id": uid,
                        "sku": sku,
                        "saldo": saldo,
                        "ruptura_flag": ruptura_flag,
                        "media_venda_dia": round(media_dia, 2),
                        "dias_cobertura": dias_cobertura,
                        "lote_vencimento_dias": venc_dias + dias_para_fim,
                    }
                )
    estoque_df = pd.DataFrame(estoque_rows)
    return vendas_df, estoque_df


def gerar_tudo() -> dict[str, int]:
    rng = random.Random(SEMENTE)
    unidades = _unidades()
    produtos = _produtos()
    clientes = _clientes_e_pets(rng)
    agendamentos = _agendamentos_bt(clientes, unidades)
    # Quem vem hoje tem nome diferente dos outros do dia: a agenda de exemplo fica legível
    hoje = agendamentos.loc[agendamentos["data"] == DATA_EM_ANDAMENTO, "cliente_id"].unique()
    usados: set[str] = set()
    livres = sorted(set(clientes["nome_pet"]))
    random.Random(SEMENTE + 3).shuffle(livres)
    for linha in clientes.index[clientes["cliente_id"].isin(hoje)]:
        nome = clientes.at[linha, "nome_pet"]
        if nome in usados:
            nome = next(n for n in livres if n not in usados)
            clientes.at[linha, "nome_pet"] = nome
        usados.add(nome)
    vendas_itens, estoque_diario = _vendas_e_estoque(rng, unidades, produtos, clientes, agendamentos)

    CAMINHO_BANCO.parent.mkdir(parents=True, exist_ok=True)
    if CAMINHO_BANCO.exists():
        CAMINHO_BANCO.unlink()

    con = duckdb.connect(str(CAMINHO_BANCO))
    tabelas = {
        "unidades": unidades,
        "produtos": produtos,
        "clientes_pets": clientes,
        "agendamentos_bt": agendamentos,
        "vendas_itens": vendas_itens,
        "estoque_diario": estoque_diario,
    }
    contagens = {}
    for nome, df in tabelas.items():
        con.register("df_tmp", df)
        con.execute(f"CREATE TABLE {nome} AS SELECT * FROM df_tmp")
        con.unregister("df_tmp")
        contagens[nome] = len(df)
    con.close()
    return contagens


if __name__ == "__main__":
    resumo = gerar_tudo()
    print("Base gerada em", CAMINHO_BANCO)
    for k, v in resumo.items():
        print(f"  {k}: {v:,}".replace(",", "."))
