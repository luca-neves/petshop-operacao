import { useState } from 'react';
import { dataCurta, diasEntre, inteiro, moeda, pct, plural, variacaoPontos, variacaoRelativa } from '../formatadores';
import { useLargura } from '../pecas';
import type { JanelaDias, PontoSerie, Visao } from '../tipos';

const SEMANA = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const DIA = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const diaSemana = (iso: string) => DIA[new Date(`${iso}T12:00`).getDay()];

function Diario({ serie }: { serie: PontoSerie[] }) {
  const [ref, w] = useLargura<HTMLDivElement>();
  const [foco, setFoco] = useState<number | null>(null);
  const H = 250, E = 62, B = 24, T = 8;
  const max = Math.ceil(Math.max(...serie.map((p) => Math.max(p.receita_total, p.meta_dia))) / 20000) * 20000;
  const passo = (w - E) / serie.length, larg = Math.max(2, passo - (passo > 12 ? 4 : 1.5));
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const cada = Math.ceil(serie.length / Math.max(1, Math.floor((w - E) / 58)));
  const p = serie[foco ?? serie.length - 1];
  return (
    <>
      <p style={{ minHeight: 40 }}><b style={{ color: 'var(--tinta)' }}>{diaSemana(p.data)}, {dataCurta(p.data)}{p.em_andamento ? ', em andamento' : ''}:</b> {moeda(p.receita_total)}, sendo loja {moeda(p.receita_loja)} e banho e tosa {moeda(p.receita_bt)}. Meta do dia {moeda(p.meta_dia)}.</p>
      <div ref={ref}>
        {w > E * 2 && <svg width={w} height={H} style={{ display: 'block' }} role="img" aria-label="Receita por dia, loja mais banho e tosa, contra a meta" onMouseLeave={() => setFoco(null)}>
          {[0, max / 2, max].map((v) => <g key={v}><line x1={E} x2={w} y1={y(v)} y2={y(v)} stroke="var(--fio)" /><text x={E - 8} y={y(v) + 4} textAnchor="end">{inteiro(v)}</text></g>)}
          {serie.map((d, i) => { const x = E + i * passo + (passo - larg) / 2; return (
            <g key={d.data} opacity={(d.em_andamento ? 0.55 : 1) * (foco === null || foco === i ? 1 : 0.5)} onMouseEnter={() => setFoco(i)}>
              <rect x={E + i * passo} y={0} width={passo} height={H} fill="transparent" />
              <rect x={x} y={y(d.receita_loja)} width={larg} height={y(0) - y(d.receita_loja)} fill="var(--loja)" />
              <rect x={x} y={y(d.receita_total)} width={larg} height={Math.max(0, y(d.receita_loja) - y(d.receita_total) - 1)} fill="var(--bt)" />
              {i % cada === 0 && <text x={x + larg / 2} y={H - 6} textAnchor="middle">{dataCurta(d.data)}</text>}
            </g>); })}
          <line x1={E} x2={w} y1={y(serie[0].meta_dia)} y2={y(serie[0].meta_dia)} stroke="var(--tinta)" strokeDasharray="5 4" pointerEvents="none" />
        </svg>}
      </div>
      <p><i className="chave" style={{ background: 'var(--loja)' }} />Loja<i className="chave" style={{ background: 'var(--bt)' }} />Banho e tosa<i className="chave" style={{ height: 0, borderTop: '2px dashed var(--tinta)', width: 16, verticalAlign: 'middle' }} />Meta do dia</p>
    </>
  );
}

type Props = { v: Visao; dias: JanelaDias; janelas: JanelaDias[]; mudarDias: (d: JanelaDias) => void; fechado: string; unidade: string; onde: string };

export function Resultados({ v, dias, janelas, mudarDias, fechado, unidade, onde }: Props) {
  const { atual: a, anterior: b } = v.resumo;
  const falta = a.meta_receita - a.receita_total;
  const comp = (x: number, y: number) => { const r = variacaoRelativa(x, y); return <span className={r.sinal === 'neg' ? 'ruim' : 'fraco'}>{r.texto}</span>; };
  /** Diferença em pontos; em falta, subir é ruim. */
  const pontos = (x: number, y: number, subirRuim = false) => { const r = variacaoPontos(x, y); return <span className={r.sinal === (subirRuim ? 'pos' : 'neg') ? 'ruim' : 'fraco'}>{r.texto}</span>; };
  const linhas: [string, string, string, React.ReactNode][] = [
    ['Loja', moeda(a.receita_loja), moeda(b.receita_loja), comp(a.receita_loja, b.receita_loja)],
    ['Banho e tosa', moeda(a.receita_bt), moeda(b.receita_bt), comp(a.receita_bt, b.receita_bt)],
    ['Margem bruta', pct(a.margem_bruta_pct), pct(b.margem_bruta_pct), pontos(a.margem_bruta_pct, b.margem_bruta_pct)],
    ['Compra média na loja', moeda(a.ticket_medio_loja), moeda(b.ticket_medio_loja), comp(a.ticket_medio_loja, b.ticket_medio_loja)],
    ['Banhos feitos', inteiro(a.atendimentos_bt), inteiro(b.atendimentos_bt), comp(a.atendimentos_bt, b.atendimentos_bt)],
    ['Tempo de box ocupado', pct(a.ocupacao_bt_pct), pct(b.ocupacao_bt_pct), pontos(a.ocupacao_bt_pct, b.ocupacao_bt_pct)],
    ['Faltas no banho', pct(a.noshow_pct), pct(b.noshow_pct), pontos(a.noshow_pct, b.noshow_pct, true)],
    ['Banhos com compra na loja', pct(a.conversao_bt_loja_pct), pct(b.conversao_bt_loja_pct), pontos(a.conversao_bt_loja_pct, b.conversao_bt_loja_pct)],
  ];
  const maiorCat = Math.max(...v.categorias.map((c) => c.receita));
  const cor = (o: number) => `color-mix(in srgb, #1f6678 ${Math.min(100, o)}%, #eef6f7)`;
  return (
    <main className="resultados">
      <div className="topo"><div><h1>Resultados</h1><p>{onde}, {dias} dias fechados até {dataCurta(fechado)}, comparados com os {dias} anteriores</p></div>
        <div className="filtros direita">{janelas.map((j) => <button key={j} aria-pressed={j === dias} onClick={() => mudarDias(j)}>{j} dias</button>)}</div></div>
      <div className="malha">
        <section className="c4">
          <h2>Receita</h2><p className="grande">{moeda(a.receita_total)}</p>
          <div className="trilho"><i style={{ width: `${Math.min(100, (a.receita_total / a.meta_receita) * 100)}%` }} /></div>
          <p style={{ margin: '8px 0 10px' }}>Meta de {moeda(a.meta_receita)}. {falta > 0 ? <span className="ruim">Faltaram {moeda(falta)}.</span> : `Passou ${moeda(-falta)}.`}</p>
          <table><thead><tr><th style={{ paddingLeft: 0 }} /><th className="num">{dias} dias</th><th className="num">Antes</th><th /></tr></thead>
            <tbody>{linhas.map(([n, x, y, c]) => <tr key={n}><td style={{ paddingLeft: 0 }}>{n}</td><td className="num" style={{ color: 'var(--tinta)', fontWeight: 600 }}>{x}</td><td className="num fraco">{y}</td><td className="num" style={{ paddingRight: 0 }}>{c}</td></tr>)}</tbody></table>
        </section>
        <section className="c8"><h2>Receita por dia</h2><Diario serie={v.serie} />
          <h2 style={{ marginTop: 18 }}>Unidades</h2>
          <div className="largo"><table><thead><tr><th>Unidade</th><th className="num">Receita</th><th className="num">Da meta</th><th className="num some-cel">Margem</th><th className="num">Box ocupado</th><th className="num">Faltas</th><th className="num some-cel">Banho com compra</th><th className="num some-cel">Produtos em falta</th></tr></thead>
            <tbody>{[...v.unidades].sort((x, y) => y.meta_receita - x.meta_receita).map((u) => <tr key={u.unidade_id} aria-selected={u.unidade_id === unidade}><td><b style={{ color: 'var(--tinta)' }}>{u.nome}</b></td><td className="num">{moeda(u.receita_total)}</td><td className="num">{pct(u.atingimento_pct)}</td><td className="num some-cel">{pct(u.margem_pct)}</td><td className="num">{pct(u.ocupacao_bt_pct)}</td><td className="num">{pct(u.noshow_pct)}</td><td className="num some-cel">{pct(u.conversao_bt_pct)}</td><td className="num some-cel">{u.skus_zerados}</td></tr>)}</tbody></table></div>
        </section>
        <div className="pilha c5"><section><h2>Ocupação dos boxes por hora</h2><p>Quanto do tempo de box teve pet, fora o almoço. Em branco, fechado.</p>
          <div className="calor"><span />{Array.from({ length: 11 }, (_, i) => <span key={i} className="rot">{i + 8}h</span>)}
            {SEMANA.map((s, d) => [<span key={s} className="rot">{s}</span>, ...v.banho_tosa.grade.filter((g) => g.dow === d).map((g) => g.ocupacao_pct === null ? <span key={`${s}${g.hora}`} />
              : <span key={`${s}${g.hora}`} style={{ background: cor(g.ocupacao_pct), color: g.ocupacao_pct > 72 ? '#fff' : 'var(--tinta)' }} title={`${s} ${g.hora}h: ${pct(g.ocupacao_pct)}`}>{Math.round(g.ocupacao_pct)}%</span>)])}
          </div></section>
        <section><h2>Venda da loja por categoria</h2><p>Receita e margem bruta de cada uma</p>
          <table><tbody>{v.categorias.map((c) => <tr key={c.categoria}><td style={{ paddingLeft: 0 }}>{c.categoria}<br /><i className="barrinha" style={{ width: `${(c.receita / maiorCat) * 100}%` }} /></td><td className="num">{moeda(c.receita)}</td><td className="num" style={{ paddingRight: 0 }}>{pct(c.margem_pct)}</td></tr>)}</tbody></table></section>
        </div>
        <div className="pilha c7"><section><h2>Equipe do banho e tosa</h2><p>Banhos concluídos no período</p>
          <div className="largo"><table><thead><tr><th>Profissional</th><th className="num">Banhos</th><th className="num">Receita</th><th className="num some-cel">Tempo além do previsto</th><th className="num">Faltas</th><th className="num some-cel">Com compra na loja</th></tr></thead>
            <tbody>{v.banho_tosa.profissionais.map((p) => <tr key={p.profissional}><td><b style={{ color: 'var(--tinta)', fontWeight: 600 }}>{p.profissional}</b> <span className="fraco">{p.unidade}</span></td><td className="num">{p.atendimentos}</td><td className="num">{moeda(p.receita)}</td><td className="num some-cel">{Math.abs(p.desvio_sla_min) < 0.05 ? '0,0' : p.desvio_sla_min.toLocaleString('pt-BR', { minimumFractionDigits: 1 }).replace('-', '−')} min</td><td className="num">{pct(p.noshow_pct)}</td><td className="num some-cel">{pct(p.conv_loja_pct)}</td></tr>)}</tbody></table></div></section>
        <section><h2>Tutores que já deviam ter voltado para comprar ração</h2><p>{plural(a.tutores_recompra_atraso, 'tutor passou', 'tutores passaram')} mais de 7 dias do fim do saco, {moeda(a.receita_recompra_risco)} se todos voltarem. Os primeiros da fila:</p>
          <div className="largo"><table><thead><tr><th>Tutor e pet</th><th className="some-cel">Ração</th><th className="num">Última compra</th><th className="num">Preço do saco</th></tr></thead>
            <tbody>{v.recompra.atrasados.slice(0, 5).map((t) => <tr key={t.cliente_id}><td><b style={{ color: 'var(--tinta)', fontWeight: 600 }}>{t.tutor}</b><br /><span className="fraco">{t.pet}, {t.unidade}</span></td><td className="some-cel">{t.racao}</td><td className="num">há {diasEntre(t.ultima_compra, fechado)} dias</td><td className="num">{moeda(t.ticket_esperado)}</td></tr>)}</tbody></table></div></section></div>
      </div>
    </main>
  );
}
