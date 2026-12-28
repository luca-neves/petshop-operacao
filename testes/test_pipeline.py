"""Conferência independente DuckDB (SQL) × Pandas sobre a base e o JSON do painel."""
from __future__ import annotations

import json
import unittest
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "dados" / "petshop.duckdb"
JSON_PAINEL = RAIZ / "frontend" / "public" / "dados" / "painel.json"
DATA_FECHADA = date(2026, 11, 22)


class TestPipelinePetshop(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.con = duckdb.connect(str(BANCO), read_only=True)
        cls.dados = json.loads(JSON_PAINEL.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.con.close()

    def test_sql_contra_pandas_receita_margem_30d(self) -> None:
        ini = DATA_FECHADA - timedelta(days=29)
        df_v = self.con.execute("SELECT * FROM vendas_itens").fetchdf()
        df_b = self.con.execute("SELECT * FROM agendamentos_bt").fetchdf()

        df_v["data"] = pd.to_datetime(df_v["data"]).dt.date
        df_b["data"] = pd.to_datetime(df_b["data"]).dt.date

        v30 = df_v[(df_v["data"] >= ini) & (df_v["data"] <= DATA_FECHADA)]
        b30 = df_b[(df_b["data"] >= ini) & (df_b["data"] <= DATA_FECHADA)]

        rec_loja_pd = round(float(v30["receita_liquida"].sum()), 2)
        mar_loja_pd = float(v30["margem_bruta"].sum())
        rec_bt_pd = round(float(b30["receita_servico"].sum()), 2)
        rec_total_pd = round(rec_loja_pd + rec_bt_pd, 2)
        mar_pct_pd = round((mar_loja_pd + rec_bt_pd * 0.68) / rec_total_pd * 100.0, 1)

        resumo = self.dados["visoes"]["30d_TODAS"]["resumo"]["atual"]
        self.assertAlmostEqual(resumo["receita_loja"], rec_loja_pd, places=2)
        self.assertAlmostEqual(resumo["receita_bt"], rec_bt_pd, places=2)
        self.assertAlmostEqual(resumo["receita_total"], rec_total_pd, places=2)
        self.assertAlmostEqual(resumo["margem_bruta_pct"], mar_pct_pd, places=1)

    def test_soma_unidades_fecha_com_total(self) -> None:
        for janela in (7, 30, 90):
            total = self.dados["visoes"][f"{janela}d_TODAS"]["resumo"]["atual"]
            soma_rec = sum(
                self.dados["visoes"][f"{janela}d_{u}"]["resumo"]["atual"]["receita_total"]
                for u in ("UNI-ICA", "UNI-CTR", "UNI-ING")
            )
            self.assertAlmostEqual(total["receita_total"], soma_rec, places=1)
            soma_cat = sum(c["receita"] for c in self.dados["visoes"][f"{janela}d_TODAS"]["categorias"])
            self.assertAlmostEqual(total["receita_loja"], soma_cat, places=1)

    def test_integridade_estoque_e_precos(self) -> None:
        negativos = self.con.execute(
            "SELECT COUNT(*) FROM vendas_itens WHERE receita_liquida < 0 OR quantidade <= 0"
        ).fetchone()[0]
        self.assertEqual(negativos, 0)

        rupturas_hoje = self.dados["visoes"]["30d_TODAS"]["resumo"]["atual"]["skus_zerados"]
        self.assertGreaterEqual(rupturas_hoje, 4)

    def test_noshow_e_conversao_pandas(self) -> None:
        ini = DATA_FECHADA - timedelta(days=29)
        df_b = self.con.execute("SELECT * FROM agendamentos_bt").fetchdf()
        df_v = self.con.execute("SELECT DISTINCT agendamento_id FROM vendas_itens WHERE agendamento_id IS NOT NULL").fetchdf()
        df_b["data"] = pd.to_datetime(df_b["data"]).dt.date

        b30 = df_b[(df_b["data"] >= ini) & (df_b["data"] <= DATA_FECHADA)]
        agenda_valid = b30[b30["status"].isin(["concluido", "no_show", "cancelado"])]
        noshow_pd = round((agenda_valid["status"] == "no_show").sum() / len(agenda_valid) * 100.0, 1)

        concl = b30[b30["status"] == "concluido"]
        conv_pd = round(concl["agendamento_id"].isin(df_v["agendamento_id"]).sum() / len(concl) * 100.0, 1)

        resumo = self.dados["visoes"]["30d_TODAS"]["resumo"]["atual"]
        self.assertAlmostEqual(resumo["noshow_pct"], noshow_pd, places=1)
        self.assertAlmostEqual(resumo["conversao_bt_loja_pct"], conv_pd, places=1)

    def test_box_nunca_tem_dois_pets_nem_atende_no_almoco(self) -> None:
        df = self.con.execute("SELECT * FROM agendamentos_bt").fetchdf()
        df["fim"] = df["data_hora"] + pd.to_timedelta(df["duracao_prevista_min"], unit="m")
        df = df.sort_values(["unidade_id", "box", "data_hora"])
        anterior = df.groupby(["unidade_id", "box", "data"])["fim"].shift()
        self.assertEqual(int((df["data_hora"] < anterior).sum()), 0, "dois pets no mesmo box e horário")

        feitos = df[df["fim_real"].notna()].sort_values(["unidade_id", "box", "inicio_real"])
        saiu = feitos.groupby(["unidade_id", "box", "data"])["fim_real"].shift()
        self.assertEqual(int((feitos["inicio_real"] < saiu).sum()), 0, "atendimento começou antes de o box vagar")

        almoco = df["data"] + pd.to_timedelta(df["box"].str[4:].astype(int).mod(2).map({1: 12, 0: 13}), unit="h")
        no_almoco = (df["data_hora"] < almoco + pd.Timedelta(hours=1)) & (df["fim"] > almoco)
        self.assertEqual(int(no_almoco.sum()), 0)

    def test_agenda_de_hoje_igual_a_base_e_sem_vazar_o_futuro(self) -> None:
        agenda = self.dados["agenda_hoje"]
        na_base = self.con.execute("SELECT COUNT(*) FROM agendamentos_bt WHERE data = DATE '2026-11-23' AND status <> 'cancelado'").fetchone()[0]
        self.assertEqual(len(agenda), na_base)
        for a in agenda:
            self.assertTrue(a["fim_real"] is None or a["fim_real"] <= 14 * 60, a)
            if a["etapa"] in ("no_banho", "secagem"):
                self.assertIsNone(a["fim_real"])
        no_box = [(a["unidade_id"], a["box"]) for a in agenda if a["etapa"] in ("no_banho", "secagem")]
        self.assertEqual(len(no_box), len(set(no_box)))
        self.assertEqual(len({a["nome_pet"] for a in agenda}), len({a["cliente_id"] for a in agenda}))

    def test_ocupacao_em_minutos_pandas(self) -> None:
        ini = DATA_FECHADA - timedelta(days=29)
        df = self.con.execute("SELECT * FROM agendamentos_bt").fetchdf()
        dia = pd.to_datetime(df["data"]).dt.date
        df = df[(dia >= ini) & (dia <= DATA_FECHADA)]
        minutos = df.loc[df["status"] == "concluido", "duracao_prevista_min"].sum()
        esperado = minutos / (df["data"].nunique() * 10 * 9 * 60) * 100
        self.assertAlmostEqual(self.dados["visoes"]["30d_TODAS"]["resumo"]["atual"]["ocupacao_bt_pct"], esperado, delta=0.051)


if __name__ == "__main__":
    unittest.main()
