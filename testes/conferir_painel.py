"""Confere o arquivo único abrir-petshop.html no Chrome sem janela: números contra o JSON, agenda, interações e layout.

Uso: python testes/conferir_painel.py [--fotos]   (--fotos regrava docs/img)
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
URL = (RAIZ / "abrir-petshop.html").as_uri()
DADOS = json.loads((RAIZ / "frontend" / "public" / "dados" / "painel.json").read_text(encoding="utf-8"))
AGENDA, AGORA = DADOS["agenda_hoje"], DADOS["meta"]["agora_min"]
TELAS = ["agenda", "pets", "caixa", "estoque", "resultados"]
falhas: list[str] = []


def confere(nome: str, obtido, esperado=True) -> None:
    ok = obtido == esperado
    print("ok   " if ok else "FALHA", nome, "" if ok else f"obtido {obtido!r}, esperado {esperado!r}")
    if not ok:
        falhas.append(nome)


def reais(v: float) -> str:
    return "R$ " + f"{int(v + 0.5):,}".replace(",", ".")


def texto(pg: Page, seletor: str) -> str:
    return pg.locator(seletor).first.inner_text().replace("\xa0", " ")


def ir(pg: Page, tela: str) -> None:
    pg.locator(".abas button").nth(TELAS.index(tela)).click()


def receita(pg: Page) -> int:
    return int(texto(pg, ".ind p").split(" de")[0].replace("R$", "").replace(".", "").strip())


def layout(pg: Page, larg: int) -> None:
    for tela in TELAS:
        ir(pg, tela)
        pg.wait_for_timeout(120)
        sobra = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
        quebradas = pg.evaluate("[...document.images].filter(i => !i.complete || !i.naturalWidth).length")
        confere(f"{larg} {tela}: sem rolagem lateral nem imagem quebrada", (sobra, quebradas), (0, 0))
    ir(pg, "agenda")
    if larg > 900:
        confere(f"{larg} agenda: o dia cabe sem rolar", pg.evaluate("document.documentElement.scrollHeight <= innerHeight"))
        confere(f"{larg} agenda: nome inteiro em todo azulejo", pg.evaluate("[...document.querySelectorAll('.azulejo b')].filter(b => b.scrollWidth > b.clientWidth).map(b => b.textContent)"), [])
        confere(f"{larg} agenda: texto dentro do azulejo", pg.evaluate("""[...document.querySelectorAll('.azulejo')].filter(a => { const r = a.getBoundingClientRect();
            return [...a.querySelectorAll('b, span')].some(s => s.offsetParent && s.getBoundingClientRect().bottom > r.bottom + 1) }).length"""), 0)


def agenda(pg: Page) -> None:
    hoje = DADOS["visoes"]["30d_TODAS"]["serie"][-1]
    conta = lambda *e: sum(a["etapa"] in e for a in AGENDA)  # noqa: E731
    confere("receita do dia igual ao JSON", texto(pg, ".ind p"), f"{reais(hoje['receita_total'])} de {reais(hoje['meta_dia'])} da meta")
    confere("boxes ocupados", texto(pg, ".ind:nth-child(2) p"), f"{conta('no_banho', 'secagem')} de {len(DADOS['meta']['boxes'])}")
    confere("contagem por etapa", texto(pg, ".ind:nth-child(3) p"), f"{conta('pronto', 'entregue')} feitos {conta('no_banho', 'secagem')} no box {conta('agendado')} a chegar {conta('faltou')} faltas")
    confere("um azulejo por atendimento", pg.locator(".azulejo").count(), len(AGENDA))
    sobrepostos = """[...document.querySelectorAll('.pista')].flatMap(p => { const r = [...p.querySelectorAll('.azulejo, .vao, .almoco')].map(e => e.getBoundingClientRect()).sort((a, b) => a.top - b.top);
        return r.slice(1).filter((x, i) => x.top < r[i].bottom - 1) }).length"""
    confere("nada sobreposto na grade", pg.evaluate(sobrepostos), 0)
    alturas = pg.evaluate("[...document.querySelectorAll('.azulejo')].map(e => [e.title, e.getBoundingClientRect().height + 3])")
    hora = pg.evaluate("document.querySelector('.pista').getBoundingClientRect().height / 10")
    por_titulo = {f"{a['nome_pet']}, {a['servico']}, {a['inicio'] // 60}:{a['inicio'] % 60:02d}": a for a in AGENDA}
    confere("altura do azulejo é a duração", [t for t, h in alturas if abs(h / hora * 60 - por_titulo[t]["duracao_min"]) > 1], [])

    # avançar, conferir a conta e desfazer
    pronto = next(a for a in AGENDA if a["etapa"] == "secagem")
    antes = receita(pg)
    pg.locator(f".azulejo[title^='{pronto['nome_pet']},']").click()
    pg.get_by_role("button", name="Marcar como pronto").click()
    confere("pronto entra na receita do dia", abs(receita(pg) - antes - pronto["valor"]) <= 1)
    confere("pronto libera o box", texto(pg, ".ind:nth-child(2) p"), f"{conta('no_banho', 'secagem') - 1} de {len(DADOS['meta']['boxes'])}")
    pg.get_by_role("button", name="Desfazer").click()
    confere("desfazer volta a receita", receita(pg), antes)

    # box ocupado não recebe outro pet
    ocupados = {(a["unidade_id"], a["box"]) for a in AGENDA if a["etapa"] in ("no_banho", "secagem")}
    preso = next(a for a in AGENDA if a["etapa"] == "agendado" and (a["unidade_id"], a["box"]) in ocupados)
    pg.locator(f".azulejo[title^='{preso['nome_pet']},']").click()
    confere("não começa banho em box ocupado", pg.get_by_role("button", name="Começar o banho").is_disabled())

    # marcar num horário livre
    vao = pg.locator(".vao").first
    rotulo = vao.get_attribute("aria-label")
    vao.click()
    confere("sem pet não marca", pg.get_by_role("button", name="Escolha o pet").is_disabled())
    com_horario = {a["cliente_id"] for a in AGENDA if a["etapa"] != "faltou"}
    uni = next(u for u in DADOS["meta"]["unidades"] if u["nome"] in rotulo)["unidade_id"]
    novo = next(p for p in DADOS["crm_pets"] if p["unidade_id"] == uni and p["cliente_id"] not in com_horario and p["porte"] == "P")
    pg.get_by_label("Pet", exact=True).fill(novo["nome_tutor"])
    pg.locator(".opcoes .item").first.click()
    pg.get_by_role("button", name=f"Marcar {novo['nome_pet']}").click()
    confere("novo horário aparece na grade", pg.locator(".azulejo").count(), len(AGENDA) + 1)
    confere("novo horário não encosta em ninguém", pg.evaluate(sobrepostos), 0)
    pg.get_by_role("button", name="Desfazer").click()

    pg.get_by_label("Unidade").select_option("UNI-ICA")
    confere("filtro de unidade", pg.locator(".azulejo").count(), sum(a["unidade_id"] == "UNI-ICA" for a in AGENDA))
    pg.get_by_label("Unidade").select_option("TODAS")


def outras(pg: Page) -> None:
    ir(pg, "pets")
    vencida = sum(p["vacina_atraso_dias"] > 0 for p in DADOS["crm_pets"])
    pg.get_by_role("button", name="Vacina vencida").click()
    confere("filtro de vacina", pg.locator("tbody tr").count(), vencida)
    pg.get_by_role("searchbox").fill("zzzz")
    confere("busca vazia explica", pg.get_by_role("button", name="Mostrar todos").is_visible())

    ir(pg, "caixa")
    banho = next(a for a in AGENDA if a["etapa"] == "pronto" and a["unidade_id"] == "UNI-ICA")
    produto = next(p for p in DADOS["visoes"]["30d_TODAS"]["estoque"] if "Icaraí" not in p["unidades_zeradas"])
    confere("produto em falta não vende", pg.locator(".produto:disabled").count(), sum("Icaraí" in p["unidades_zeradas"] for p in DADOS["visoes"]["30d_TODAS"]["estoque"]))
    pg.locator(".produto", has_text=produto["nome"]).click()
    pg.locator(".lado .item", has_text=banho["nome_pet"]).click()
    total = f"{produto['preco_venda'] + banho['valor']:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    confere("total da conta", texto(pg, ".total").replace("\n", " "), f"Total R$ {total}")
    pg.get_by_role("button", name="Receber").click()
    ir(pg, "agenda")
    base = DADOS["visoes"]["30d_TODAS"]["serie"][-1]["receita_total"]
    confere("venda soma só o produto (o banho já contava)", abs(receita(pg) - base - produto["preco_venda"]) <= 1)
    confere("banho pago vira entregue", "e-entregue" in pg.locator(f".azulejo[title^='{banho['nome_pet']},']").get_attribute("class"))

    ir(pg, "estoque")
    estoque = DADOS["visoes"]["30d_TODAS"]["estoque"]
    confere("perda por dia das rupturas", reais(sum(p["perda_dia_rs"] for p in estoque)) in texto(pg, ".topo p"))
    pg.get_by_role("button", name="Em falta").click()
    confere("filtro em falta", pg.locator("tbody tr").count(), sum(p["tem_ruptura"] for p in estoque))

    ir(pg, "resultados")
    for dias in (7, 90, 30):
        pg.get_by_role("button", name=f"{dias} dias").click()
        r = DADOS["visoes"][f"{dias}d_TODAS"]["resumo"]["atual"]
        confere(f"receita de {dias} dias", texto(pg, ".grande"), reais(r["receita_total"]))
        confere(f"barras de {dias} dias", pg.locator("svg[role=img] g rect[fill='var(--loja)']").count(), dias + 1)


def main() -> None:
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome")
        for larg, alt in ((1920, 1080), (1366, 768), (390, 844)):
            pg = nav.new_page(viewport={"width": larg, "height": alt})
            erros: list[str] = []
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            pg.goto(URL)
            pg.wait_for_selector(".barra")
            pg.evaluate("document.fonts.ready")
            layout(pg, larg)
            if larg == 1920:
                if "--fotos" in sys.argv:
                    for i, tela in enumerate(TELAS, 1):
                        ir(pg, tela)
                        pg.wait_for_timeout(200)
                        pg.screenshot(path=RAIZ / "docs" / "img" / f"{i}-{tela}.png")
                    ir(pg, "agenda")
                agenda(pg)
                outras(pg)
            confere(f"{larg}: sem erro de JavaScript", erros, [])
            pg.close()
        nav.close()
    print("\nTudo certo." if not falhas else f"\n{len(falhas)} falha(s).")
    sys.exit(bool(falhas))


if __name__ == "__main__":
    main()
