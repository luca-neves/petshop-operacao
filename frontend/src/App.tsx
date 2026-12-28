import { useEffect, useState } from 'react';
import { nomeEtapa } from './agenda';
import { hora, moedaComCentavos } from './formatadores';
import { Agenda } from './telas/Agenda';
import { Caixa } from './telas/Caixa';
import { Estoque } from './telas/Estoque';
import { Pets } from './telas/Pets';
import { Resultados } from './telas/Resultados';
import type { Atendimento, Etapa, JanelaDias, Painel, Tela } from './tipos';

declare global { interface Window { __PAINEL_DADOS__?: Painel } }
const TELAS: { id: Tela; nome: string }[] = [
  { id: 'agenda', nome: 'Agenda' }, { id: 'pets', nome: 'Pets' }, { id: 'caixa', nome: 'Caixa' }, { id: 'estoque', nome: 'Estoque' }, { id: 'resultados', nome: 'Resultados' },
];
const telaDaUrl = (): Tela => TELAS.find((t) => t.id === location.hash.slice(1))?.id ?? 'agenda';
type Entrada = { unidade_id: string; valor: number };
type Aviso = { texto: string; antes: { agenda: Atendimento[]; entradas: Entrada[] } };

export function App() {
  const [dados, setDados] = useState<Painel | null>(window.__PAINEL_DADOS__ ?? null);
  const [erro, setErro] = useState('');
  useEffect(() => {
    if (dados) return;
    fetch('./dados/painel.json').then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then(setDados).catch((e) => setErro(String(e.message ?? e)));
  }, [dados]);
  if (erro) return <p className="vazio">Não consegui ler dados/painel.json ({erro}). Rode python pipeline/consultas.py e recarregue.</p>;
  if (!dados) return <p className="vazio">Carregando a agenda…</p>;
  return <Loja dados={dados} />;
}

function Loja({ dados }: { dados: Painel }) {
  const { meta } = dados;
  const [tela, setTela] = useState<Tela>(telaDaUrl);
  const [unidade, setUnidade] = useState('TODAS');
  const [dias, setDias] = useState<JanelaDias>(30);
  const [pet, setPet] = useState<string | null>(null);
  const [agenda, setAgenda] = useState(dados.agenda_hoje);
  const [entradas, setEntradas] = useState<Entrada[]>([]); // o que entrou depois das 14h da base
  const [aviso, setAviso] = useState<Aviso | null>(null);

  useEffect(() => { const f = () => setTela(telaDaUrl()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  useEffect(() => { if (!aviso) return; const t = setTimeout(() => setAviso(null), 7000); return () => clearTimeout(t); }, [aviso]);
  const ir = (t: Tela) => { location.hash = t; setTela(t); scrollTo(0, 0); };

  const da = (u: string) => unidade === 'TODAS' || u === unidade;
  const visao = dados.visoes[`${dias}d_${unidade}`];
  const hoje = visao.serie[visao.serie.length - 1];
  const lojas = meta.unidades.filter((u) => u.unidade_id !== 'TODAS');
  const onde = unidade === 'TODAS' ? 'As três unidades' : lojas.find((u) => u.unidade_id === unidade)!.nome;
  const avisar = (texto: string) => setAviso({ texto, antes: { agenda, entradas } });

  const mover = (a: Atendimento, etapa: Etapa) => {
    const agora = meta.agora_min;
    avisar(`${a.nome_pet}: ${nomeEtapa(etapa).toLowerCase()}.`);
    setAgenda((l) => l.map((x) => (x.agendamento_id !== a.agendamento_id ? x : { ...x, etapa, inicio_real: etapa === 'no_banho' ? agora : x.inicio_real, fim_real: etapa === 'pronto' ? agora : x.fim_real })));
    // A base conta a receita do serviço quando ele termina, não na retirada
    if (etapa === 'pronto') setEntradas((e) => [...e, { unidade_id: a.unidade_id, valor: a.valor }]);
  };
  const marcar = (a: Atendimento) => { avisar(`${a.nome_pet} marcado às ${hora(a.inicio)}, ${a.box}.`); setAgenda((l) => [...l, a]); };
  const vender = (u: string, valor: number, entregues: string[]) => {
    const banhos = agenda.filter((a) => entregues.includes(a.agendamento_id));
    avisar(`Recebido ${moedaComCentavos(valor)}.`);
    setEntradas((e) => [...e, { unidade_id: u, valor: valor - banhos.reduce((s, a) => s + a.valor, 0) }]); // o banho já entrou quando ficou pronto
    setAgenda((l) => l.map((a) => (entregues.includes(a.agendamento_id) ? { ...a, etapa: 'entregue' } : a)));
  };

  return (
    <>
      <header className="barra">
        <span className="marca">Bicho <i>&amp;</i> Cia</span>
        <nav className="abas">{TELAS.map((t) => <button key={t.id} aria-current={t.id === tela ? 'page' : undefined} onClick={() => ir(t.id)}>{t.nome}</button>)}</nav>
        <div className="fim"><span className="exemplo">Loja fictícia, dados de exemplo</span><span className="quando">seg, {meta.data_andamento.slice(8)}/{meta.data_andamento.slice(5, 7)}, {hora(meta.agora_min)}</span>
          <select aria-label="Unidade" value={unidade} onChange={(e) => setUnidade(e.target.value)}>{meta.unidades.map((u) => <option key={u.unidade_id} value={u.unidade_id}>{u.nome}</option>)}</select></div>
      </header>
      {tela === 'agenda' && <Agenda key={unidade} meta={meta} boxes={meta.boxes.filter((b) => da(b.unidade_id))} agenda={agenda.filter((a) => da(a.unidade_id))} pets={dados.crm_pets}
        receita={hoje.receita_total + entradas.filter((e) => da(e.unidade_id)).reduce((s, e) => s + e.valor, 0)} metaDia={hoje.meta_dia} mover={mover} marcar={marcar} abrirPet={(id) => { setPet(id); ir('pets'); }} />}
      {tela === 'pets' && <Pets pets={dados.crm_pets.filter((p) => da(p.unidade_id))} agenda={agenda} hoje={meta.data_andamento} escolhido={pet} escolher={setPet} verAgenda={() => ir('agenda')} />}
      {tela === 'caixa' && <Caixa key={unidade} produtos={dados.visoes['30d_TODAS'].estoque} pets={dados.crm_pets} agenda={agenda} unidades={lojas} unidade={unidade} vender={vender} />}
      {tela === 'estoque' && <Estoque produtos={visao.estoque} dias={dias} fechado={meta.data_fechada} onde={onde} />}
      {tela === 'resultados' && <Resultados v={visao} dias={dias} janelas={meta.janelas} mudarDias={setDias} fechado={meta.data_fechada} unidade={unidade} onde={onde} />}
      {aviso && <p className="aviso" role="status">{aviso.texto}<button onClick={() => { setAgenda(aviso.antes.agenda); setEntradas(aviso.antes.entradas); setAviso(null); }}>Desfazer</button></p>}
    </>
  );
}
