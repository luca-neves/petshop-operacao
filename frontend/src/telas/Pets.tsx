import { useState } from 'react';
import { dataCurta, diasEntre, hora, inteiro, moeda, plural } from '../formatadores';
import { casa, pedeCuidado, Retrato } from '../pecas';
import type { Atendimento, Pet } from '../tipos';

const semBanho = (p: Pet, hoje: string) => (p.ultimo_banho ? diasEntre(p.ultimo_banho, hoje) : null);
const FILTROS: { id: string; nome: string; vale: (p: Pet, hoje: string) => boolean }[] = [
  { id: 'todos', nome: 'Todos', vale: () => true },
  { id: 'vacina', nome: 'Vacina vencida', vale: (p) => p.vacina_atraso_dias > 0 },
  { id: 'racao', nome: 'Ração já deve ter acabado', vale: (p) => (p.racao_atraso_dias ?? 0) > 0 },
  { id: 'banho', nome: 'Mais de 30 dias sem banho', vale: (p, h) => (semBanho(p, h) ?? 99) > 30 },
  { id: 'clube', nome: 'Do clube', vale: (p) => p.clube },
];

export function Pets({ pets, agenda, hoje, escolhido, escolher, verAgenda }: { pets: Pet[]; agenda: Atendimento[]; hoje: string; escolhido: string | null; escolher: (id: string) => void; verAgenda: () => void }) {
  const [busca, setBusca] = useState('');
  const [filtro, setFiltro] = useState('todos');
  const lista = pets.filter((p) => casa(busca, p.nome_pet, p.nome_tutor, p.raca) && FILTROS.find((f) => f.id === filtro)!.vale(p, hoje));
  const pet = pets.find((p) => p.cliente_id === escolhido) ?? lista[0];
  const horario = pet && agenda.find((a) => a.cliente_id === pet.cliente_id && a.etapa !== 'faltou');
  return (
    <div className={`duas-partes ${escolhido ? 'aberto' : ''}`}>
      <main>
        <div className="topo"><div><h1>Pets</h1><p>{plural(pets.length, 'pet', 'pets')}: quem tem horário hoje e quem mais compra</p></div>
          <input className="busca direita" type="search" aria-label="Buscar pet, tutor ou raça" placeholder="Buscar pet, tutor ou raça" value={busca} onChange={(e) => setBusca(e.target.value)} />
          <div className="filtros">{FILTROS.map((f) => <button key={f.id} aria-pressed={f.id === filtro} onClick={() => setFiltro(f.id)}>{f.nome}<b>{pets.filter((p) => f.vale(p, hoje)).length}</b></button>)}</div>
        </div>
        <div className="rolagem">
          <table>
            <thead><tr><th>Pet</th><th className="some-cel">Tutor</th><th className="some-cel">Unidade</th><th>Último banho</th><th>Ração</th><th className="some-cel">Vacina</th><th className="num some-cel">Gastou em 90 dias</th></tr></thead>
            <tbody>{lista.map((p) => {
              const dias = semBanho(p, hoje);
              return (
                <tr key={p.cliente_id} className="clicavel" aria-selected={p === pet} onClick={() => { escolher(p.cliente_id); if (innerWidth <= 900) scrollTo(0, 0); }}>
                  <td><button className="quem"><Retrato raca={p.raca} /><span><b>{p.nome_pet}</b><span className="fraco">{p.raca}</span></span></button></td>
                  <td className="some-cel">{p.nome_tutor}{p.clube && <><br /><span className="fraco">Clube</span></>}</td>
                  <td className="some-cel">{p.unidade_nome}</td>
                  <td>{dias === null ? 'Sem registro' : `há ${plural(dias, 'dia', 'dias')}`}</td>
                  <td>{p.racao_atraso_dias === null ? 'Não compra aqui' : p.racao_atraso_dias > 0 ? <span className="ruim">acabou há {plural(p.racao_atraso_dias, 'dia', 'dias')}</span> : `mais ${plural(-p.racao_atraso_dias, 'dia', 'dias')}`}</td>
                  <td className="some-cel">{p.vacina_atraso_dias > 0 ? <span className="ruim">vencida em {dataCurta(p.vacina_vencimento)}</span> : `até ${dataCurta(p.vacina_vencimento)}/${p.vacina_vencimento.slice(2, 4)}`}</td>
                  <td className="num some-cel">{moeda(p.ltv_90d)}</td>
                </tr>);
            })}</tbody>
          </table>
          {!lista.length && <p className="vazio">Nenhum pet com esse filtro. <button className="elo" onClick={() => { setBusca(''); setFiltro('todos'); }}>Mostrar todos</button></p>}
        </div>
      </main>
      <aside className="lado ficha">
        {pet && <>
          <Retrato raca={pet.raca} />
          <h1>{pet.nome_pet}</h1>
          <p>{pet.raca}, {pet.especie === 'Cão' ? 'cachorro' : 'gato'} de porte {pet.porte}, {inteiro(pet.peso_kg)} kg</p>
          <p className={`cuidado ${pedeCuidado(pet.alerta_cuidado) ? '' : 'calmo'}`}>{pet.alerta_cuidado}</p>
          {horario && <button className="botao" style={{ width: '100%' }} onClick={verAgenda}>Hoje às {hora(horario.inicio)}, {horario.box}: ver na agenda</button>}
          <dl className="dados">
            <dt>Tutor</dt><dd>{pet.nome_tutor}<br />{pet.telefone}</dd><dt>Unidade</dt><dd>{pet.unidade_nome}</dd>
            <dt>Ração</dt><dd>{pet.racao_nome}<br /><span className="fraco">dura cerca de {pet.ciclo_racao_dias} dias</span></dd>
            <dt>Em 90 dias</dt><dd>{plural(pet.banhos_90d, 'banho', 'banhos')} e {plural(pet.compras_90d, 'compra', 'compras')}, {moeda(pet.ltv_90d)}</dd>
          </dl>
          <h2>Últimas visitas</h2>
          <ul className="visitas">{pet.historico.map((v, i) => <li key={i}><span className="fraco">{dataCurta(v.data)}</span><span>{v.oque}</span><span>{moeda(v.valor)}</span></li>)}</ul>
          {!pet.historico.length && <p className="fraco">Primeira visita.</p>}
        </>}
      </aside>
    </div>
  );
}
