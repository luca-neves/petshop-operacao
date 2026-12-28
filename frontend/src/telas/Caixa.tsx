import { useState } from 'react';
import { moedaComCentavos, plural } from '../formatadores';
import { casa, Retrato } from '../pecas';
import type { Atendimento, Pet, Produto } from '../tipos';

type Props = {
  produtos: Produto[]; pets: Pet[]; agenda: Atendimento[]; unidades: { unidade_id: string; nome: string }[]; unidade: string;
  vender: (unidade: string, valor: number, entregues: string[]) => void;
};

export function Caixa({ produtos, pets, agenda, unidades, unidade, vender }: Props) {
  const [loja, setLoja] = useState(unidade === 'TODAS' ? unidades[0].unidade_id : unidade);
  const [busca, setBusca] = useState('');
  const [categoria, setCategoria] = useState('');
  const [cesta, setCesta] = useState<Record<string, number>>({});
  const [banhos, setBanhos] = useState<string[]>([]);
  const nomeLoja = unidades.find((u) => u.unidade_id === loja)!.nome;
  const falta = (p: Produto) => p.unidades_zeradas.includes(nomeLoja);
  const prontos = agenda.filter((a) => a.unidade_id === loja && a.etapa === 'pronto');
  const lista = produtos.filter((p) => casa(busca, p.nome, p.categoria) && (!categoria || p.categoria === categoria));
  const itens = produtos.filter((p) => cesta[p.sku]);
  const escolhidos = prontos.filter((a) => banhos.includes(a.agendamento_id));
  const total = itens.reduce((s, p) => s + p.preco_venda * cesta[p.sku], 0) + escolhidos.reduce((s, a) => s + a.valor, 0);
  const mudar = (sku: string, n: number) => setCesta((c) => ({ ...c, [sku]: Math.max(0, (c[sku] ?? 0) + n) }));
  const limpar = () => { setCesta({}); setBanhos([]); };
  return (
    <div className="duas-partes">
      <main>
        <div className="topo"><h1>Caixa</h1>
          <label className="direita">Unidade <select value={loja} onChange={(e) => { setLoja(e.target.value); limpar(); }} style={{ height: 38 }}>{unidades.map((u) => <option key={u.unidade_id} value={u.unidade_id}>{u.nome}</option>)}</select></label>
          <input className="busca" type="search" aria-label="Buscar produto" placeholder="Buscar produto" value={busca} onChange={(e) => setBusca(e.target.value)} />
          <div className="filtros" style={{ width: '100%' }}>{['', ...new Set(produtos.map((p) => p.categoria))].map((c) => <button key={c} aria-pressed={c === categoria} onClick={() => setCategoria(c)}>{c || 'Tudo'}</button>)}</div>
        </div>
        <div className="rolagem">
          <div className="produtos">{lista.map((p) => (
            <button key={p.sku} className="produto" disabled={falta(p)} onClick={() => mudar(p.sku, 1)}><b>{p.nome}</b>
              <span><strong>{moedaComCentavos(p.preco_venda)}</strong>{falta(p) ? <span className="ruim">em falta em {nomeLoja}</span> : cesta[p.sku] ? <span className="selo e-pronto">{cesta[p.sku]} na cesta</span> : null}</span></button>))}</div>
          {!lista.length && <p className="vazio">Nenhum produto com esse nome.</p>}
        </div>
      </main>
      <aside className="lado">
        <h2>Banhos prontos em {nomeLoja}</h2>
        {prontos.map((a) => (
          <button key={a.agendamento_id} className="item" aria-pressed={banhos.includes(a.agendamento_id)} onClick={() => setBanhos((b) => (b.includes(a.agendamento_id) ? b.filter((x) => x !== a.agendamento_id) : [...b, a.agendamento_id]))}>
            <Retrato raca={a.raca} /><span><b>{a.nome_pet}, {moedaComCentavos(a.valor)}</b><span className="fraco">{a.nome_tutor}{pets.find((p) => p.cliente_id === a.cliente_id)?.clube ? ', clube' : ''}</span><span className="elo">{banhos.includes(a.agendamento_id) ? 'Tirar da conta' : 'Pôr na conta'}</span></span></button>))}
        {!prontos.length && <p className="fraco">Nenhum banho esperando pagamento.</p>}
        <h2>Conta</h2>
        <ul className="cesta">
          {escolhidos.map((a) => <li key={a.agendamento_id}><span>{a.servico} de {a.nome_pet}</span><b>{moedaComCentavos(a.valor)}</b></li>)}
          {itens.map((p) => <li key={p.sku}><span>{p.nome}</span><b>{moedaComCentavos(p.preco_venda * cesta[p.sku])}</b>
            <span className="qtd"><button aria-label={`Tirar um: ${p.nome}`} onClick={() => mudar(p.sku, -1)}>−</button>{cesta[p.sku]}<button aria-label={`Pôr mais um: ${p.nome}`} onClick={() => mudar(p.sku, 1)}>+</button></span></li>)}
        </ul>
        {!itens.length && !escolhidos.length && <p className="fraco">Toque num produto ou num banho pronto.</p>}
        <p className="total"><span>Total</span>{moedaComCentavos(total)}</p>
        <div className="acoes"><button className="botao" disabled={!total} onClick={() => { vender(loja, total, banhos); limpar(); }}>{total ? `Receber ${moedaComCentavos(total)}` : 'Receber'}</button>
          {total > 0 && <button className="botao claro" onClick={limpar}>Esvaziar {plural(itens.length + escolhidos.length, 'item', 'itens')}</button>}</div>
      </aside>
    </div>
  );
}
