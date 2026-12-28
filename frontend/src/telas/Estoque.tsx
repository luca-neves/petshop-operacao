import { useState } from 'react';
import { dataCurta, inteiro, moeda, pct, plural } from '../formatadores';
import { casa } from '../pecas';
import type { JanelaDias, Produto } from '../tipos';

const CURTO = 15; // dias de cobertura
const VENCE = 30;
const FILTROS: { id: string; nome: string; vale: (p: Produto) => boolean }[] = [
  { id: 'todos', nome: 'Todos', vale: () => true },
  { id: 'falta', nome: 'Em falta', vale: (p) => p.tem_ruptura },
  { id: 'curto', nome: `Até ${CURTO} dias de estoque`, vale: (p) => !p.tem_ruptura && p.cobertura_dias <= CURTO },
  { id: 'vence', nome: `Lote vence em ${VENCE} dias`, vale: (p) => p.vencimento_dias <= VENCE },
];

export function Estoque({ produtos, dias, fechado, onde }: { produtos: Produto[]; dias: JanelaDias; fechado: string; onde: string }) {
  const [filtro, setFiltro] = useState('todos');
  const [busca, setBusca] = useState('');
  const peso = (p: Produto) => (p.tem_ruptura ? -1000 - p.perda_dia_rs : p.vencimento_dias <= VENCE ? -500 + p.vencimento_dias : p.cobertura_dias);
  const lista = produtos.filter((p) => FILTROS.find((f) => f.id === filtro)!.vale(p) && casa(busca, p.nome, p.categoria)).sort((a, b) => peso(a) - peso(b));
  const falta = produtos.filter((p) => p.tem_ruptura);
  const maior = Math.max(...produtos.map((p) => p.cobertura_dias), 1);
  return (
    <div className="duas-partes" style={{ gridTemplateColumns: 'minmax(0,1fr)' }}>
      <main>
        <div className="topo">
          <div><h1>Estoque</h1><p>{onde}, posição de {dataCurta(fechado)}. {falta.length ? <>Os {plural(falta.length, 'produto', 'produtos')} em falta vendem <b className="ruim">{moeda(falta.reduce((s, p) => s + p.perda_dia_rs, 0))} por dia</b> onde acabaram.</> : 'Nada em falta.'}</p></div>
          <input className="busca direita" type="search" aria-label="Buscar produto" placeholder="Buscar produto" value={busca} onChange={(e) => setBusca(e.target.value)} />
          <div className="filtros">{FILTROS.map((f) => <button key={f.id} aria-pressed={f.id === filtro} onClick={() => setFiltro(f.id)}>{f.nome}<b>{produtos.filter(f.vale).length}</b></button>)}</div>
        </div>
        <div className="rolagem">
          <table>
            <thead><tr><th>Produto</th><th className="some-cel">Curva</th><th>Situação</th><th className="some-cel">Dias de estoque</th><th className="num">{onde === 'As três unidades' ? 'Saldo das três' : 'Saldo'}</th><th className="num some-cel">Vendidos em {dias} dias</th><th className="num some-cel">Receita</th><th className="num some-cel">Margem</th></tr></thead>
            <tbody>{lista.map((p) => (
              <tr key={p.sku}>
                <td><b style={{ color: 'var(--tinta)', fontWeight: 600 }}>{p.nome}</b><br /><span className="fraco">{p.categoria}</span></td>
                <td className="some-cel">{p.curva_abc}</td>
                <td>{p.tem_ruptura ? <><span className="selo e-faltou">Falta em {p.unidades_zeradas}</span><br />vendia {moeda(p.perda_dia_rs)} por dia lá</>
                  : p.vencimento_dias <= VENCE ? <span className="selo e-secagem">Lote vence em {p.vencimento_dias} dias</span> : p.cobertura_dias <= CURTO ? <span className="selo e-no_banho">Acabando</span> : <span className="fraco">Em dia</span>}</td>
                <td className="some-cel" style={{ width: '20%' }}>{p.tem_ruptura ? <span className="ruim">0 em {p.unidades_zeradas}</span> : <><i className={`barrinha ${p.cobertura_dias <= CURTO ? 'curta' : ''}`} style={{ width: `${(p.cobertura_dias / maior) * 65}%` }} /> {inteiro(p.cobertura_dias)}</>}</td>
                <td className="num">{inteiro(p.saldo_atual)}</td><td className="num some-cel">{inteiro(p.qtd_vendida)}</td><td className="num some-cel">{moeda(p.receita_periodo)}</td><td className="num some-cel">{pct(p.margem_pct)}</td>
              </tr>))}</tbody>
          </table>
          {!lista.length && <p className="vazio">Nenhum produto com esse filtro.</p>}
        </div>
      </main>
    </div>
  );
}
