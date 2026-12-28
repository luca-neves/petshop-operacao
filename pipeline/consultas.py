"""Camada analítica em SQL (DuckDB) para o painel operacional do petshop.

Lê dados/petshop.duckdb (somente leitura) e gera frontend/public/dados/painel.json
para as combinações de janela (7d, 30d, 90d) e unidade (todas ou unidade_id).
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
CAMINHO_BANCO = RAIZ / "dados" / "petshop.duckdb"
SAIDA_JSON = RAIZ / "frontend" / "public" / "dados" / "painel.json"

DATA_FECHADA = date(2026, 11, 22)
DATA_ANDAMENTO = date(2026, 11, 23)
JANELAS = (7, 30, 90)
MIN_POR_BOX_DIA = 9 * 60  # dez horas abertas menos uma de almoço
AGORA_MIN = 14 * 60


def _filtro_uni(unidade_id: str, alias: str = "") -> str:
    if unidade_id == "TODAS":
        return "TRUE"
    prefix = f"{alias}." if alias else ""
    return f"{prefix}unidade_id = '{unidade_id}'"


def _resumo_periodo(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> dict:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    dt_ant_ini = dt_ini - timedelta(days=dias)
    dt_ant_fim = dt_ini - timedelta(days=1)
    fu = _filtro_uni(unidade_id)

    def _agg(ini: date, fim: date) -> dict:
        loja = con.execute(
            f"""
            SELECT
              COALESCE(SUM(receita_liquida), 0.0) AS rec_loja,
              COALESCE(SUM(margem_bruta), 0.0) AS mar_loja,
              COUNT(DISTINCT venda_id) AS cupons
            FROM vendas_itens
            WHERE {fu} AND data BETWEEN DATE '{ini}' AND DATE '{fim}'
            """
        ).fetchone()
        serv = con.execute(
            f"""
            SELECT
              COALESCE(SUM(receita_servico), 0.0) AS rec_bt,
              COUNT(*) FILTER (WHERE status = 'concluido') AS concluidos,
              COUNT(*) FILTER (WHERE status = 'no_show') AS no_shows,
              COUNT(*) FILTER (WHERE status IN ('concluido','no_show','cancelado')) AS total_agenda,
              COALESCE(SUM(duracao_prevista_min) FILTER (WHERE status = 'concluido'), 0) AS minutos
            FROM agendamentos_bt
            WHERE {fu} AND data BETWEEN DATE '{ini}' AND DATE '{fim}'
            """
        ).fetchone()
        conv = con.execute(
            f"""
            WITH ag AS (
              SELECT agendamento_id
              FROM agendamentos_bt
              WHERE {fu} AND status = 'concluido' AND data BETWEEN DATE '{ini}' AND DATE '{fim}'
            ),
            cv AS (
              SELECT DISTINCT agendamento_id
              FROM vendas_itens
              WHERE agendamento_id IS NOT NULL AND {fu} AND data BETWEEN DATE '{ini}' AND DATE '{fim}'
            )
            SELECT COUNT(DISTINCT ag.agendamento_id) AS total_ag,
                   COUNT(DISTINCT cv.agendamento_id) AS com_compra
            FROM ag LEFT JOIN cv ON ag.agendamento_id = cv.agendamento_id
            """
        ).fetchone()

        # Capacidade do banho e tosa: dias abertos × boxes × minutos de trabalho
        cap_row = con.execute(
            f"""
            WITH dias_bt AS (
              SELECT DISTINCT data
              FROM agendamentos_bt
              WHERE data BETWEEN DATE '{ini}' AND DATE '{fim}'
            ),
            boxes AS (
              SELECT COALESCE(SUM(boxes_bt), 0) AS qtd_boxes
              FROM unidades
              WHERE {fu}
            )
            SELECT (SELECT COUNT(*) FROM dias_bt) * (SELECT qtd_boxes FROM boxes) * {MIN_POR_BOX_DIA} AS minutos_abertos
            """
        ).fetchone()

        rec_loja, mar_loja, cupons = float(loja[0]), float(loja[1]), int(loja[2])
        rec_bt, concluidos, no_shows, total_agenda = float(serv[0]), int(serv[1]), int(serv[2]), int(serv[3])
        rec_total = rec_loja + rec_bt
        # Serviço tem margem direta estimada de 68% (insumos + comissão já descontados no indicador gerencial)
        mar_total = mar_loja + rec_bt * 0.68
        margem_pct = (mar_total / rec_total * 100.0) if rec_total > 0 else 0.0
        minutos_abertos = int(cap_row[0] or 0)
        ocupacao_pct = (int(serv[4]) / minutos_abertos * 100.0) if minutos_abertos > 0 else 0.0
        noshow_pct = (no_shows / total_agenda * 100.0) if total_agenda > 0 else 0.0
        conv_pct = (int(conv[1]) / int(conv[0]) * 100.0) if conv[0] else 0.0
        ticket_loja = (rec_loja / cupons) if cupons > 0 else 0.0

        return {
            "receita_total": round(rec_total, 2),
            "receita_loja": round(rec_loja, 2),
            "receita_bt": round(rec_bt, 2),
            "margem_bruta_rs": round(mar_total, 2),
            "margem_bruta_pct": round(margem_pct, 1),
            "cupons": cupons,
            "ticket_medio_loja": round(ticket_loja, 2),
            "atendimentos_bt": concluidos,
            "no_shows": no_shows,
            "noshow_pct": round(noshow_pct, 1),
            "ocupacao_bt_pct": round(ocupacao_pct, 1),
            "conversao_bt_loja_pct": round(conv_pct, 1),
        }

    atual = _agg(dt_ini, DATA_FECHADA)
    anterior = _agg(dt_ant_ini, dt_ant_fim)
    # Meta proporcional ao nº de dias (mês = 30 dias)
    meta_rec = float(
        con.execute(f"SELECT COALESCE(SUM(meta_receita_mes), 0.0) FROM unidades WHERE {fu}").fetchone()[0]
    ) * (dias / 30.0)

    # Ruptura atual (último dia fechado 22/11) + perda diária estimada
    rup = con.execute(
        f"""
        SELECT
          COUNT(*) FILTER (WHERE e.ruptura_flag) AS skus_zerados,
          COUNT(*) FILTER (WHERE e.ruptura_flag AND p.curva_abc = 'A') AS skus_a_zerados,
          COUNT(*) AS total_pares,
          COALESCE(SUM(CASE WHEN e.ruptura_flag THEN e.media_venda_dia * p.preco_venda ELSE 0 END), 0.0) AS perda_dia_rs,
          COUNT(*) FILTER (WHERE e.lote_vencimento_dias <= 30) AS lotes_vencendo
        FROM estoque_diario e
        JOIN produtos p ON p.sku = e.sku
        WHERE { _filtro_uni(unidade_id, 'e') } AND e.data = DATE '{DATA_FECHADA}'
        """
    ).fetchone()

    # Tutores de ração seca em atraso de recompra (> ciclo + 7 dias sem compra)
    recompra_atraso = con.execute(
        f"""
        WITH ult AS (
          SELECT
            v.cliente_id,
            MAX(v.data) AS ultima_compra
          FROM vendas_itens v
          JOIN produtos p ON p.sku = v.sku
          WHERE p.categoria = 'Ração Seca' AND v.data <= DATE '{DATA_FECHADA}'
          GROUP BY v.cliente_id
        )
        SELECT
          COUNT(*) AS tutores_em_risco,
          COALESCE(SUM(p.preco_venda), 0.0) AS receita_em_risco
        FROM clientes_pets c
        JOIN produtos p ON p.sku = c.racao_habitual_sku
        JOIN ult u ON u.cliente_id = c.cliente_id
        WHERE { _filtro_uni(unidade_id, 'c') if unidade_id == 'TODAS' else f"c.unidade_principal = '{unidade_id}'" }
          AND p.ciclo_recompra_dias > 0
          AND DATE_DIFF('day', u.ultima_compra, DATE '{DATA_FECHADA}') > (p.ciclo_recompra_dias + 7)
        """
    ).fetchone()

    atual["meta_receita"] = round(meta_rec, 2)
    atual["skus_zerados"] = int(rup[0] or 0)
    atual["skus_a_zerados"] = int(rup[1] or 0)
    atual["ruptura_pct"] = round((int(rup[0] or 0) / int(rup[2]) * 100.0) if rup[2] else 0.0, 1)
    atual["perda_ruptura_dia_rs"] = round(float(rup[3] or 0.0), 2)
    atual["lotes_vencendo"] = int(rup[4] or 0)
    atual["tutores_recompra_atraso"] = int(recompra_atraso[0] or 0)
    atual["receita_recompra_risco"] = round(float(recompra_atraso[1] or 0.0), 2)
    return {"atual": atual, "anterior": anterior}


def _serie_diaria(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> list[dict]:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    fu = _filtro_uni(unidade_id)
    meta_dia = float(
        con.execute(f"SELECT COALESCE(SUM(meta_receita_mes), 0.0) FROM unidades WHERE {fu}").fetchone()[0]
    ) / 30.0

    rows = con.execute(
        f"""
        WITH datas AS (
          SELECT UNNEST(GENERATE_SERIES(DATE '{dt_ini}', DATE '{DATA_ANDAMENTO}', INTERVAL 1 DAY))::DATE AS data
        ),
        lj AS (
          SELECT data, SUM(receita_liquida) AS rec_loja, SUM(margem_bruta) AS mar_loja
          FROM vendas_itens
          WHERE {fu} AND data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_ANDAMENTO}'
          GROUP BY data
        ),
        bt AS (
          SELECT data, SUM(receita_servico) AS rec_bt
          FROM agendamentos_bt
          WHERE {fu} AND status = 'concluido' AND data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_ANDAMENTO}'
          GROUP BY data
        )
        SELECT
          d.data::VARCHAR AS data,
          COALESCE(lj.rec_loja, 0.0) AS rec_loja,
          COALESCE(bt.rec_bt, 0.0) AS rec_bt,
          COALESCE(lj.rec_loja, 0.0) + COALESCE(bt.rec_bt, 0.0) AS rec_total,
          (d.data = DATE '{DATA_ANDAMENTO}') AS em_andamento
        FROM datas d
        LEFT JOIN lj ON lj.data = d.data
        LEFT JOIN bt ON bt.data = d.data
        ORDER BY d.data
        """
    ).fetchall()

    return [
        {
            "data": r[0],
            "receita_loja": round(float(r[1]), 2),
            "receita_bt": round(float(r[2]), 2),
            "receita_total": round(float(r[3]), 2),
            "meta_dia": round(meta_dia, 2),
            "em_andamento": bool(r[4]),
        }
        for r in rows
    ]


def _unidades_tabela(con: duckdb.DuckDBPyConnection, dias: int) -> list[dict]:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    rows = con.execute(
        f"""
        WITH lj AS (
          SELECT unidade_id, SUM(receita_liquida) AS rec_loja, SUM(margem_bruta) AS mar_loja
          FROM vendas_itens
          WHERE data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
          GROUP BY unidade_id
        ),
        bt AS (
          SELECT
            unidade_id,
            SUM(receita_servico) AS rec_bt,
            COUNT(*) FILTER (WHERE status = 'concluido') AS concluidos,
            SUM(duracao_prevista_min) FILTER (WHERE status = 'concluido') AS minutos,
            COUNT(*) FILTER (WHERE status = 'no_show') AS no_shows,
            COUNT(*) FILTER (WHERE status IN ('concluido','no_show','cancelado')) AS total_agenda
          FROM agendamentos_bt
          WHERE data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
          GROUP BY unidade_id
        ),
        cv AS (
          SELECT
            a.unidade_id,
            COUNT(DISTINCT a.agendamento_id) AS ag_ok,
            COUNT(DISTINCT v.agendamento_id) AS ag_conv
          FROM agendamentos_bt a
          LEFT JOIN vendas_itens v ON v.agendamento_id = a.agendamento_id
          WHERE a.status = 'concluido' AND a.data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
          GROUP BY a.unidade_id
        ),
        dias_bt AS (
          SELECT COUNT(DISTINCT data) AS n_dias
          FROM agendamentos_bt
          WHERE data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        ),
        rup AS (
          SELECT
            unidade_id,
            COUNT(*) FILTER (WHERE ruptura_flag) AS zerados,
            COUNT(*) AS total_skus
          FROM estoque_diario
          WHERE data = DATE '{DATA_FECHADA}'
          GROUP BY unidade_id
        )
        SELECT
          u.unidade_id,
          u.nome,
          u.boxes_bt,
          u.meta_receita_mes * ({dias} / 30.0) AS meta_rec,
          COALESCE(lj.rec_loja, 0.0) + COALESCE(bt.rec_bt, 0.0) AS rec_total,
          (COALESCE(lj.mar_loja, 0.0) + COALESCE(bt.rec_bt, 0.0) * 0.68)
            / NULLIF(COALESCE(lj.rec_loja, 0.0) + COALESCE(bt.rec_bt, 0.0), 0) * 100.0 AS margem_pct,
          COALESCE(bt.minutos, 0) * 100.0 / NULLIF(u.boxes_bt * {MIN_POR_BOX_DIA} * (SELECT n_dias FROM dias_bt), 0) AS ocupacao_pct,
          COALESCE(bt.no_shows, 0) * 100.0 / NULLIF(bt.total_agenda, 0) AS noshow_pct,
          COALESCE(cv.ag_conv, 0) * 100.0 / NULLIF(cv.ag_ok, 0) AS conv_pct,
          COALESCE(rup.zerados, 0) * 100.0 / NULLIF(rup.total_skus, 0) AS ruptura_pct,
          COALESCE(rup.zerados, 0) AS skus_zerados
        FROM unidades u
        LEFT JOIN lj ON lj.unidade_id = u.unidade_id
        LEFT JOIN bt ON bt.unidade_id = u.unidade_id
        LEFT JOIN cv ON cv.unidade_id = u.unidade_id
        LEFT JOIN rup ON rup.unidade_id = u.unidade_id
        ORDER BY (COALESCE(lj.rec_loja, 0.0) + COALESCE(bt.rec_bt, 0.0)) / (u.meta_receita_mes * ({dias} / 30.0)) ASC
        """
    ).fetchall()

    return [
        {
            "unidade_id": r[0],
            "nome": r[1],
            "boxes_bt": int(r[2]),
            "meta_receita": round(float(r[3]), 2),
            "receita_total": round(float(r[4]), 2),
            "atingimento_pct": round(float(r[4]) / float(r[3]) * 100.0, 1) if r[3] else 0.0,
            "margem_pct": round(float(r[5] or 0.0), 1),
            "ocupacao_bt_pct": round(float(r[6] or 0.0), 1),
            "noshow_pct": round(float(r[7] or 0.0), 1),
            "conversao_bt_pct": round(float(r[8] or 0.0), 1),
            "ruptura_pct": round(float(r[9] or 0.0), 1),
            "skus_zerados": int(r[10] or 0),
        }
        for r in rows
    ]


def _categorias(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> list[dict]:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    fu = _filtro_uni(unidade_id, "v")
    rows = con.execute(
        f"""
        SELECT
          p.categoria,
          SUM(v.receita_liquida) AS receita,
          SUM(v.margem_bruta) AS margem,
          SUM(v.quantidade) AS unidades_vendidas
        FROM vendas_itens v
        JOIN produtos p ON p.sku = v.sku
        WHERE {fu} AND v.data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        GROUP BY p.categoria
        ORDER BY receita DESC
        """
    ).fetchall()
    total_rec = sum(float(r[1]) for r in rows) or 1.0
    return [
        {
            "categoria": r[0],
            "receita": round(float(r[1]), 2),
            "participacao_pct": round(float(r[1]) / total_rec * 100.0, 1),
            "margem_rs": round(float(r[2]), 2),
            "margem_pct": round(float(r[2]) / float(r[1]) * 100.0, 1) if r[1] else 0.0,
            "unidades": int(r[3]),
        }
        for r in rows
    ]


def _estoque_skus(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> list[dict]:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    fue = _filtro_uni(unidade_id, "e")
    fuv = _filtro_uni(unidade_id, "v")
    rows = con.execute(
        f"""
        WITH vnd AS (
          SELECT sku, SUM(quantidade) AS qtd_per, SUM(receita_liquida) AS rec_per
          FROM vendas_itens v
          WHERE {fuv} AND v.data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
          GROUP BY sku
        ),
        est AS (
          SELECT
            e.sku,
            SUM(e.saldo) AS saldo_atual,
            BOOL_OR(e.ruptura_flag) AS tem_ruptura,
            STRING_AGG(CASE WHEN e.ruptura_flag THEN u.nome END, ', ') AS unidades_zeradas,
            MIN(e.dias_cobertura) AS menor_cobertura_dias,
            SUM(CASE WHEN e.ruptura_flag THEN e.media_venda_dia ELSE 0 END) AS perda_qtd_dia,
            MIN(e.lote_vencimento_dias) AS menor_vencimento_dias
          FROM estoque_diario e
          JOIN unidades u ON u.unidade_id = e.unidade_id
          WHERE {fue} AND e.data = DATE '{DATA_FECHADA}'
          GROUP BY e.sku
        )
        SELECT
          p.sku,
          p.nome,
          p.categoria,
          p.curva_abc,
          p.preco_venda,
          (p.preco_venda - p.custo_unit) / p.preco_venda * 100.0 AS margem_pct,
          COALESCE(vnd.qtd_per, 0) AS qtd_vendida,
          COALESCE(vnd.rec_per, 0.0) AS receita_periodo,
          est.saldo_atual,
          est.tem_ruptura,
          COALESCE(est.unidades_zeradas, '') AS unidades_zeradas,
          est.menor_cobertura_dias,
          est.perda_qtd_dia * p.preco_venda AS perda_dia_rs,
          est.menor_vencimento_dias
        FROM produtos p
        JOIN est ON est.sku = p.sku
        LEFT JOIN vnd ON vnd.sku = p.sku
        ORDER BY est.tem_ruptura DESC, (est.perda_qtd_dia * p.preco_venda) DESC, receita_periodo DESC
        """
    ).fetchall()
    return [
        {
            "sku": r[0],
            "nome": r[1],
            "categoria": r[2],
            "curva_abc": r[3],
            "preco_venda": round(float(r[4]), 2),
            "margem_pct": round(float(r[5]), 1),
            "qtd_vendida": int(r[6]),
            "receita_periodo": round(float(r[7]), 2),
            "saldo_atual": int(r[8]),
            "tem_ruptura": bool(r[9]),
            "unidades_zeradas": r[10],
            "cobertura_dias": round(float(r[11]), 1),
            "perda_dia_rs": round(float(r[12]), 2),
            "vencimento_dias": int(r[13]),
        }
        for r in rows
    ]


def _banho_tosa(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> dict:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    fu = _filtro_uni(unidade_id, "a")

    # Mapa de calor Dia da semana (0=Seg .. 5=Sáb) x Hora (8..18)
    dias_semana = con.execute(
        f"""
        SELECT
          EXTRACT('isodow' FROM data)::INT - 1 AS dow,
          COUNT(DISTINCT data) AS n_datas
        FROM agendamentos_bt
        WHERE data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        GROUP BY 1
        """
    ).fetchall()
    n_datas_map = {int(r[0]): int(r[1]) for r in dias_semana}
    total_boxes = int(
        con.execute(f"SELECT COALESCE(SUM(boxes_bt), 0) FROM unidades WHERE {_filtro_uni(unidade_id)}").fetchone()[0]
    )

    # Um banho das 9h30 às 11h conta 30 min nas 9h e 60 min nas 10h
    slots = con.execute(
        f"""
        WITH horas AS (SELECT UNNEST(RANGE(8, 19)) AS h),
        ag AS (
          SELECT EXTRACT('isodow' FROM data)::INT - 1 AS dow,
                 EXTRACT('hour' FROM data_hora) * 60 + EXTRACT('minute' FROM data_hora) AS ini,
                 ini + duracao_prevista_min AS fim
          FROM agendamentos_bt a
          WHERE {fu} AND status = 'concluido' AND data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        )
        SELECT dow, h, SUM(LEAST(fim, h * 60 + 60) - GREATEST(ini, h * 60))::INT, COUNT(*) FILTER (WHERE ini >= h * 60)
        FROM ag JOIN horas ON ini < h * 60 + 60 AND fim > h * 60
        GROUP BY 1, 2
        """
    ).fetchall()
    slots_map = {(int(r[0]), int(r[1])): (int(r[2]), int(r[3])) for r in slots}
    boxes_por_unidade = [int(r[0]) for r in con.execute(f"SELECT boxes_bt FROM unidades WHERE {_filtro_uni(unidade_id)}").fetchall()]
    impares = sum((n + 1) // 2 for n in boxes_por_unidade)  # almoçam às 12h; os pares, às 13h
    grade = []
    for dow in range(6):
        n_d = n_datas_map.get(dow, 1)
        horas = range(8, 18) if dow == 5 else range(9, 19)
        for h in range(8, 19):
            abertos = total_boxes - (impares if h == 12 else total_boxes - impares if h == 13 else 0)
            minutos, inicios = slots_map.get((dow, h), (0, 0))
            grade.append({"dow": dow, "hora": h, "atendimentos": inicios,
                          "ocupacao_pct": round(minutos / (60 * abertos * n_d) * 100.0, 1) if h in horas else None})

    # Equipe (tosadores)
    prof_rows = con.execute(
        f"""
        WITH cv AS (
          SELECT DISTINCT agendamento_id
          FROM vendas_itens
          WHERE agendamento_id IS NOT NULL AND data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        )
        SELECT
          a.profissional,
          u.nome AS unidade,
          COUNT(*) FILTER (WHERE a.status = 'concluido') AS atendimentos,
          COUNT(*) FILTER (WHERE a.status = 'no_show') AS no_shows,
          COUNT(*) FILTER (WHERE a.status IN ('concluido','no_show','cancelado')) AS total_agenda,
          AVG(a.duracao_real_min - a.duracao_prevista_min) FILTER (WHERE a.status = 'concluido') AS desvio_sla_min,
          SUM(a.receita_servico) FILTER (WHERE a.status = 'concluido') AS receita,
          COUNT(DISTINCT cv.agendamento_id) * 100.0 / NULLIF(COUNT(*) FILTER (WHERE a.status = 'concluido'), 0) AS conv_loja_pct
        FROM agendamentos_bt a
        JOIN unidades u ON u.unidade_id = a.unidade_id
        LEFT JOIN cv ON cv.agendamento_id = a.agendamento_id
        WHERE {fu} AND a.data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        GROUP BY a.profissional, u.nome
        ORDER BY receita DESC
        """
    ).fetchall()

    profissionais = [
        {
            "profissional": r[0],
            "unidade": r[1],
            "atendimentos": int(r[2]),
            "no_shows": int(r[3]),
            "noshow_pct": round(int(r[3]) / int(r[4]) * 100.0, 1) if r[4] else 0.0,
            "desvio_sla_min": round(float(r[5] or 0.0), 1),
            "receita": round(float(r[6] or 0.0), 2),
            "conv_loja_pct": round(float(r[7] or 0.0), 1),
        }
        for r in prof_rows
    ]
    return {"grade": grade, "profissionais": profissionais}


def _recompra_e_clientes(con: duckdb.DuckDBPyConnection, dias: int, unidade_id: str) -> dict:
    dt_ini = DATA_FECHADA - timedelta(days=dias - 1)
    fuc = "TRUE" if unidade_id == "TODAS" else f"c.unidade_principal = '{unidade_id}'"
    fuv = _filtro_uni(unidade_id, "v")

    atrasados_rows = con.execute(
        f"""
        WITH ult AS (
          SELECT
            v.cliente_id,
            MAX(v.data) AS ultima_compra,
            COUNT(DISTINCT v.venda_id) AS compras_racao
          FROM vendas_itens v
          JOIN produtos p ON p.sku = v.sku
          WHERE p.categoria = 'Ração Seca' AND v.data <= DATE '{DATA_FECHADA}'
          GROUP BY v.cliente_id
        )
        SELECT
          c.cliente_id,
          c.nome_tutor,
          c.nome_pet,
          c.especie,
          u.nome AS unidade,
          p.nome AS racao_nome,
          p.ciclo_recompra_dias,
          ult.ultima_compra::VARCHAR AS ultima_compra,
          DATE_DIFF('day', ult.ultima_compra, DATE '{DATA_FECHADA}') AS dias_sem_comprar,
          DATE_DIFF('day', ult.ultima_compra, DATE '{DATA_FECHADA}') - p.ciclo_recompra_dias AS dias_atraso,
          p.preco_venda,
          c.clube_assinante
        FROM clientes_pets c
        JOIN unidades u ON u.unidade_id = c.unidade_principal
        JOIN produtos p ON p.sku = c.racao_habitual_sku
        JOIN ult ON ult.cliente_id = c.cliente_id
        WHERE {fuc}
          AND p.ciclo_recompra_dias > 0
          AND DATE_DIFF('day', ult.ultima_compra, DATE '{DATA_FECHADA}') > (p.ciclo_recompra_dias + 7)
        ORDER BY dias_atraso DESC, p.preco_venda DESC, c.cliente_id
        LIMIT 30
        """
    ).fetchall()

    atrasados = [
        {
            "cliente_id": r[0],
            "tutor": r[1],
            "pet": r[2],
            "especie": r[3],
            "unidade": r[4],
            "racao": r[5],
            "ciclo_dias": int(r[6]),
            "ultima_compra": r[7],
            "dias_sem_comprar": int(r[8]),
            "dias_atraso": int(r[9]),
            "ticket_esperado": round(float(r[10]), 2),
            "clube": bool(r[11]),
        }
        for r in atrasados_rows
    ]

    canais = con.execute(
        f"""
        SELECT
          v.canal,
          COUNT(DISTINCT v.venda_id) AS cupons,
          SUM(v.receita_liquida) AS receita,
          SUM(v.margem_bruta) AS margem
        FROM vendas_itens v
        WHERE {fuv} AND v.data BETWEEN DATE '{dt_ini}' AND DATE '{DATA_FECHADA}'
        GROUP BY v.canal
        ORDER BY receita DESC
        """
    ).fetchall()

    canais_list = [
        {
            "canal": r[0],
            "cupons": int(r[1]),
            "receita": round(float(r[2]), 2),
            "ticket_medio": round(float(r[2]) / int(r[1]), 2) if r[1] else 0.0,
            "margem_pct": round(float(r[3]) / float(r[2]) * 100.0, 1) if r[2] else 0.0,
        }
        for r in canais
    ]
    return {"atrasados": atrasados, "canais": canais_list}


def _crm_pets(con: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = con.execute(
        f"""
        WITH gasto AS (
          SELECT
            cliente_id,
            SUM(receita_liquida) AS gasto_loja_90d,
            COUNT(DISTINCT venda_id) AS compras_90d,
            MAX(data) AS ultima_compra_loja
          FROM vendas_itens
          WHERE data <= DATE '{DATA_FECHADA}'
          GROUP BY cliente_id
        ),
        ult_racao AS (
          SELECT
            v.cliente_id,
            MAX(v.data) AS ultima_racao
          FROM vendas_itens v
          JOIN produtos p ON p.sku = v.sku
          WHERE p.categoria = 'Ração Seca' AND v.data <= DATE '{DATA_FECHADA}'
          GROUP BY v.cliente_id
        ),
        ult_bt AS (
          SELECT
            cliente_id,
            MAX(data) FILTER (WHERE status = 'concluido') AS ultimo_banho,
            COUNT(*) FILTER (WHERE status = 'concluido') AS banhos_90d,
            SUM(receita_servico) AS gasto_bt_90d
          FROM agendamentos_bt
          WHERE data <= DATE '{DATA_FECHADA}'
          GROUP BY cliente_id
        )
        SELECT
          c.cliente_id,
          c.nome_pet,
          c.nome_tutor,
          c.telefone,
          c.unidade_principal,
          u.nome AS unidade_nome,
          c.especie,
          c.porte,
          c.raca,
          c.peso_pet_kg,
          c.pelagem_nome,
          c.pelagem_hex,
          c.alerta_cuidado,
          c.clube_assinante,
          p.nome AS racao_nome,
          p.ciclo_recompra_dias,
          c.vacina_vencimento::VARCHAR AS vacina_vencimento,
          DATE_DIFF('day', c.vacina_vencimento, DATE '{DATA_ANDAMENTO}') AS vacina_atraso_dias,
          ur.ultima_racao::VARCHAR AS ultima_racao,
          CASE WHEN ur.ultima_racao IS NOT NULL
               THEN DATE_DIFF('day', ur.ultima_racao, DATE '{DATA_FECHADA}') - p.ciclo_recompra_dias
               ELSE NULL END AS racao_atraso_dias,
          ub.ultimo_banho::VARCHAR AS ultimo_banho,
          COALESCE(ub.banhos_90d, 0) AS banhos_90d,
          COALESCE(g.compras_90d, 0) AS compras_90d,
          COALESCE(g.gasto_loja_90d, 0.0) + COALESCE(ub.gasto_bt_90d, 0.0) AS ltv_90d
        FROM clientes_pets c
        JOIN unidades u ON u.unidade_id = c.unidade_principal
        JOIN produtos p ON p.sku = c.racao_habitual_sku
        LEFT JOIN gasto g ON g.cliente_id = c.cliente_id
        LEFT JOIN ult_racao ur ON ur.cliente_id = c.cliente_id
        LEFT JOIN ult_bt ub ON ub.cliente_id = c.cliente_id
        -- os 36 que mais gastam e todo pet com horário hoje, para a ficha abrir a partir da agenda
        QUALIFY ROW_NUMBER() OVER (ORDER BY ltv_90d DESC, banhos_90d DESC, c.cliente_id) <= 36
             OR c.cliente_id IN (SELECT cliente_id FROM agendamentos_bt WHERE data = DATE '{DATA_ANDAMENTO}')
        ORDER BY ltv_90d DESC, banhos_90d DESC, c.cliente_id
        """
    ).fetchall()
    return [
        {
            "cliente_id": r[0],
            "nome_pet": r[1],
            "nome_tutor": r[2],
            "telefone": r[3],
            "unidade_id": r[4],
            "unidade_nome": r[5],
            "especie": r[6],
            "porte": r[7],
            "raca": r[8],
            "peso_kg": float(r[9]),
            "pelagem": r[10],
            "pelagem_hex": r[11],
            "alerta_cuidado": r[12],
            "clube": bool(r[13]),
            "racao_nome": r[14],
            "ciclo_racao_dias": int(r[15]),
            "vacina_vencimento": r[16],
            "vacina_atraso_dias": int(r[17]),
            "ultima_racao": r[18],
            "racao_atraso_dias": int(r[19]) if r[19] is not None else None,
            "ultimo_banho": r[20],
            "banhos_90d": int(r[21]),
            "compras_90d": int(r[22]),
            "ltv_90d": round(float(r[23]), 2),
        }
        for r in rows
    ]


def _historico_pets(con: duckdb.DuckDBPyConnection, ids: list[str]) -> dict[str, list[dict]]:
    """As seis últimas visitas de cada pet: banho ou compra, com o que foi feito e o valor."""
    rows = con.execute(
        f"""
        WITH visitas AS (
          SELECT cliente_id, data, 'banho' AS tipo, servico AS oque, receita_servico AS valor
          FROM agendamentos_bt WHERE status = 'concluido' AND data <= DATE '{DATA_FECHADA}'
          UNION ALL
          SELECT v.cliente_id, v.data, 'compra', ARG_MAX(p.nome, v.receita_liquida)
                 || CASE WHEN COUNT(*) > 1 THEN ' e mais ' || (COUNT(*) - 1) ELSE '' END, SUM(v.receita_liquida)
          FROM vendas_itens v JOIN produtos p USING (sku)
          WHERE v.data <= DATE '{DATA_FECHADA}' GROUP BY v.cliente_id, v.data, v.venda_id
        )
        SELECT cliente_id, data::VARCHAR, tipo, oque, valor FROM visitas
        WHERE cliente_id IN (SELECT UNNEST(?))
        QUALIFY ROW_NUMBER() OVER (PARTITION BY cliente_id ORDER BY data DESC, tipo, oque, valor) <= 6
        ORDER BY cliente_id, data DESC, tipo, oque, valor
        """,
        [ids],
    ).fetchall()
    saida: dict[str, list[dict]] = {}
    for cid, data, tipo, oque, valor in rows:
        saida.setdefault(cid, []).append({"data": data, "tipo": tipo, "oque": oque, "valor": round(float(valor), 2)})
    return saida


def _agenda_hoje(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Horários em minutos do dia. O fim real de quem ainda está no box não sai daqui: a tela não pode saber."""
    rows = con.execute(
        f"""
        SELECT a.agendamento_id, EXTRACT('hour' FROM a.data_hora)::INT * 60 + EXTRACT('minute' FROM a.data_hora)::INT,
               a.duracao_prevista_min, a.unidade_id, u.nome, a.box, a.profissional, a.cliente_id, c.nome_pet, c.nome_tutor,
               c.raca, c.especie, c.porte, c.alerta_cuidado, a.servico, a.status, a.valor_previsto,
               DATE_DIFF('minute', a.data::TIMESTAMP, a.inicio_real), DATE_DIFF('minute', a.data::TIMESTAMP, a.fim_real)
        FROM agendamentos_bt a
        JOIN unidades u USING (unidade_id)
        JOIN clientes_pets c ON c.cliente_id = a.cliente_id
        WHERE a.data = DATE '{DATA_ANDAMENTO}' AND a.status <> 'cancelado'
        ORDER BY a.unidade_id, a.box, a.data_hora
        """
    ).fetchall()
    agenda = []
    for r in rows:
        inicio_real, fim_real = r[17], r[18]
        if r[15] == "concluido":
            # A base não registra a retirada: supõe que o tutor busca entre 30 e 149 min depois de pronto
            espera = 30 + int(r[0][3:]) * 17 % 120
            etapa = "entregue" if fim_real + espera <= AGORA_MIN else "pronto"
        elif r[15] == "em_atendimento":
            etapa = "no_banho" if (AGORA_MIN - inicio_real) < r[2] * 0.45 else "secagem"
        else:
            etapa = "faltou" if r[15] == "no_show" else "agendado"
        agenda.append({
            "agendamento_id": r[0], "inicio": r[1], "duracao_min": int(r[2]), "unidade_id": r[3], "unidade_nome": r[4], "box": r[5],
            "profissional": r[6], "cliente_id": r[7], "nome_pet": r[8], "nome_tutor": r[9], "raca": r[10], "especie": r[11],
            "porte": r[12], "alerta_cuidado": r[13], "servico": r[14], "etapa": etapa, "valor": round(float(r[16]), 2),
            "inicio_real": inicio_real, "fim_real": fim_real,
        })
    return agenda


def exportar_json() -> Path:
    con = duckdb.connect(str(CAMINHO_BANCO), read_only=True)
    unidades = [
        {"unidade_id": "TODAS", "nome": "Todas as unidades"},
        *[
            {"unidade_id": r[0], "nome": r[1]}
            for r in con.execute("SELECT unidade_id, nome FROM unidades ORDER BY meta_receita_mes DESC").fetchall()
        ],
    ]

    boxes = [
        {"unidade_id": r[0], "unidade_nome": r[1], "box": f"Box {n}"}
        for r in con.execute("SELECT unidade_id, nome, boxes_bt FROM unidades ORDER BY meta_receita_mes DESC").fetchall()
        for n in range(1, int(r[2]) + 1)
    ]

    visoes: dict[str, dict] = {}
    for d in JANELAS:
        for u in [x["unidade_id"] for x in unidades]:
            chave = f"{d}d_{u}"
            visoes[chave] = {
                "resumo": _resumo_periodo(con, d, u),
                "serie": _serie_diaria(con, d, u),
                "unidades": _unidades_tabela(con, d),
                "categorias": _categorias(con, d, u),
                "estoque": _estoque_skus(con, d, u),
                "banho_tosa": _banho_tosa(con, d, u),
                "recompra": _recompra_e_clientes(con, d, u),
            }

    crm_pets = _crm_pets(con)
    historico = _historico_pets(con, [p["cliente_id"] for p in crm_pets])
    for p in crm_pets:
        p["historico"] = historico.get(p["cliente_id"], [])
    agenda_hoje = _agenda_hoje(con)
    con.close()
    payload = {
        "meta": {
            "empresa": "Bicho & Cia",
            "data_fechada": DATA_FECHADA.isoformat(),
            "data_andamento": DATA_ANDAMENTO.isoformat(),
            "agora_min": AGORA_MIN,
            "abre_min": 9 * 60,
            "fecha_min": 19 * 60,
            "dados_exemplo": True,
            "janelas": list(JANELAS),
            "unidades": unidades,
            "boxes": boxes,
        },
        "crm_pets": crm_pets,
        "agenda_hoje": agenda_hoje,
        "visoes": visoes,
    }
    SAIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return SAIDA_JSON


if __name__ == "__main__":
    out = exportar_json()
    print("JSON exportado em", out, f"({out.stat().st_size:,} bytes)".replace(",", "."))
