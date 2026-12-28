import { useMemo, useState } from 'react';
import { almocoDo, ETAPAS, noBox, orcar, preverBox, SERVICOS, vaosLivres, type Previsto, type Vao } from '../agenda';
import { duracao, hora, inteiro, moeda, moedaComCentavos, plural } from '../formatadores';
import { casa, pedeCuidado, Retrato, Selo } from '../pecas';
import type { Atendimento, Box, Etapa, Painel, Pet } from '../tipos';

type Reserva = { box: Box; vao: Vao; cliente?: string };
type Props = {
  meta: Painel['meta']; boxes: Box[]; agenda: Atendimento[]; pets: Pet[]; receita: number; metaDia: number;
  mover: (a: Atendimento, etapa: Etapa) => void; marcar: (a: Atendimento) => void; abrirPet: (id: string) => void;
};
const CURTO: Record<string, string> = { 'Banho e tosa higiênica': 'Higiênica', 'Banho e tosa completa': 'Completa', 'Banho e hidratação': 'Hidratação' };
const chave = (x: { unidade_id: string; box: string }) => `${x.unidade_id}/${x.box}`;
/** Quem começou bem antes do marcado aparece onde está de fato. */
const lugar = (a: Atendimento) => (a.inicio_real !== null && a.inicio_real < a.inicio - 15 ? a.inicio_real : a.inicio);

export function Agenda({ meta, boxes, agenda, pets, receita, metaDia, mover, marcar, abrirPet }: Props) {
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const [reserva, setReserva] = useState<Reserva | null>(null);
  const agora = meta.agora_min;

  const quadro = useMemo(() => boxes.map((b) => {
    const doBox = agenda.filter((a) => chave(a) === chave(b));
    const vaos = vaosLivres(doBox, b.box, agora, meta.fecha_min);
    // Falta some da grade quando outro pet ocupa o horário dela
    const naGrade = doBox.filter((a) => a.etapa !== 'faltou' || !doBox.some((o) => o !== a && o.etapa !== 'faltou' && o.inicio < a.inicio + a.duracao_min && o.inicio + o.duracao_min > a.inicio));
    return { box: b, doBox, naGrade, vaos, previsto: preverBox(doBox, agora), ocupado: doBox.find(noBox) };
  }), [boxes, agenda, agora, meta.fecha_min]);

  const previsto = new Map(quadro.flatMap((q) => [...q.previsto]));
  const aberto = agenda.find((a) => a.agendamento_id === escolhido);
  const abrir = (id: string) => { setReserva(null); setEscolhido(id === escolhido ? null : id); };
  const reservar = (r: Reserva) => { setEscolhido(null); setReserva(r); };

  const conta = (...e: Etapa[]) => agenda.filter((a) => e.includes(a.etapa)).length;
  const feitos = conta('pronto', 'entregue'), noAtendimento = conta('no_banho', 'secagem'), vem = conta('agendado'), faltas = conta('faltou');
  const atrasados = agenda.filter((a) => a.etapa === 'agendado' && (previsto.get(a.agendamento_id)?.atraso ?? 0) >= 10)
    .sort((a, b) => previsto.get(b.agendamento_id)!.atraso - previsto.get(a.agendamento_id)!.atraso);
  const maior = atrasados.length ? previsto.get(atrasados[0].agendamento_id)!.atraso : 0;
  const livre = quadro.reduce((s, q) => s + q.vaos.reduce((t, v) => t + v.fim - v.inicio, 0), 0);
  const fila = (tipo: Etapa) => agenda.filter((a) => a.etapa === tipo);
  const varias = new Set(boxes.map((b) => b.unidade_id)).size > 1;
  const proximo = quadro.flatMap((q) => q.vaos.map((v) => ({ q, v }))).sort((a, b) => a.v.inicio - b.v.inicio)[0];
  const ondeFica = (a: Atendimento) => (varias ? `${a.unidade_nome}, ${a.box}` : a.box);

  return (
    <>
      <section className="dia" aria-label="Indicadores de hoje">
        <div className="ind">
          <h2>Receita de hoje até {hora(agora)}</h2>
          <p>{moeda(receita)} <small>de {moeda(metaDia)} da meta</small></p>
          <div className="trilho"><i style={{ width: `${Math.min(100, (receita / metaDia) * 100)}%` }} /></div>
        </div>
        <div className="ind">
          <h2>Boxes ocupados agora</h2>
          <p>{quadro.filter((q) => q.ocupado).length} <small>de {boxes.length}</small></p>
          <div className="boxes">{quadro.map((q) => <i key={chave(q.box)} className={q.ocupado?.etapa} />)}</div>
        </div>
        <div className="ind cheia">
          <h2>Atendimentos do dia: {agenda.length} marcados</h2>
          <p>{feitos} <small>feitos</small> {noAtendimento} <small>no box</small> {vem} <small>a chegar</small> {faltas} <small>faltas</small></p>
          <div className="fatias"><i className="f-feito" style={{ flex: feitos }} /><i className="f-box" style={{ flex: noAtendimento }} /><i className="f-vem" style={{ flex: vem }} />{faltas > 0 && <i className="f-falta" style={{ flex: faltas }} />}</div>
        </div>
        <div className="ind">
          <h2>Vão começar atrasados</h2>
          <p className={atrasados.length ? 'ruim' : ''}>{atrasados.length || 'Nenhum'} {atrasados.length > 0 && <small>até {maior} min</small>}</p>
          <p className="nota">{atrasados.map((a) => a.nome_pet).join(', ')}</p>
        </div>
        <div className="ind">
          <h2>Tempo livre até {hora(meta.fecha_min)}</h2>
          <p>{duracao(livre)} <small>em {plural(quadro.filter((q) => q.vaos.length).length, 'box', 'boxes')}</small></p>
          {proximo && <p className="nota">Primeiro às {hora(proximo.v.inicio)}, {varias ? `${proximo.q.box.unidade_nome}, ` : ''}{proximo.q.box.box}</p>}
        </div>
      </section>

      <div className={`agenda ${aberto || reserva ? 'aberto' : ''}`}>
        <main className="grade" aria-label="Agenda por box">
          <div className="horas" aria-hidden="true">
            {Array.from({ length: 10 }, (_, i) => meta.abre_min + i * 60).filter((m) => Math.abs(m - agora) > 12)
              .map((m) => <span key={m} style={{ top: `calc(var(--h) * ${(m - meta.abre_min) / 60})` }}>{hora(m)}</span>)}
            <span className="agora" style={{ top: `calc(var(--h) * ${(agora - meta.abre_min) / 60})` }}>{hora(agora)}</span>
          </div>
          <div className="colunas">
            {quadro.map((q, i) => {
              const abreUnidade = i === 0 || boxes[i - 1].unidade_id !== q.box.unidade_id;
              const y = (m: number) => `calc(var(--h) * ${(m - meta.abre_min) / 60})`;
              const alto = (m: number) => `calc(var(--h) * ${m / 60} - 3px)`;
              return (
                <section key={chave(q.box)} className={`coluna ${abreUnidade && i > 0 ? 'abre' : ''}`} aria-label={`${q.box.unidade_nome}, ${q.box.box}`}>
                  <header className="cab">
                    <b>{abreUnidade ? q.box.unidade_nome : ''}</b>
                    <span>{q.box.box}</span>
                    <span className="fraco">{agenda.find((a) => chave(a) === chave(q.box))?.profissional}</span>
                  </header>
                  <div className="pista">
                    <div className="almoco" style={{ top: y(almocoDo(q.box.box)), height: alto(62) }}>Almoço</div>
                    {q.vaos.map((v) => (
                      <button key={v.inicio} className="vao" style={{ top: y(v.inicio), height: alto(v.fim - v.inicio) }} onClick={() => reservar({ box: q.box, vao: v })}
                        aria-label={`Marcar em ${q.box.unidade_nome}, ${q.box.box}, livre das ${hora(v.inicio)} às ${hora(v.fim)}`}>
                        <span>Livre {duracao(v.fim - v.inicio)}</span>
                      </button>
                    ))}
                    {q.naGrade.map((a) => {
                      const p = q.previsto.get(a.agendamento_id);
                      return (
                        <button key={a.agendamento_id} className={`azulejo e-${a.etapa}`} aria-pressed={a.agendamento_id === escolhido} onClick={() => abrir(a.agendamento_id)}
                          style={{ top: y(lugar(a)), height: alto(a.duracao_min) }} title={`${a.nome_pet}, ${a.servico}, ${hora(a.inicio)}`}>
                          <Retrato raca={a.raca} />
                          <div>
                            <b>{a.nome_pet}</b>
                            {a.etapa === 'agendado' && p && p.atraso >= 10 ? <span className="ruim">às {hora(p.inicio)}</span> : <span>{hora(a.inicio)}</span>}
                            <span className="extra">{a.etapa === 'agendado' ? CURTO[a.servico] ?? a.servico : <EtapaCurta a={a} />}</span>
                          </div>
                          <div className="folga"><span>{a.nome_tutor}</span><span>{a.raca}</span>{pedeCuidado(a.alerta_cuidado) && <span className="alerta">{a.alerta_cuidado}</span>}</div>
                        </button>
                      );
                    })}
                    <div className="linha" style={{ top: y(agora) }} />
                  </div>
                </section>
              );
            })}
          </div>
        </main>

        <aside className="lado" aria-live="polite">
          {reserva ? <Marcar key={chave(reserva.box) + reserva.vao.inicio} reserva={reserva} pets={pets} agenda={agenda} fechar={() => setReserva(null)}
              confirmar={(a) => { marcar(a); setReserva(null); setEscolhido(a.agendamento_id); }} />
            : aberto ? <Ficha a={aberto} pet={pets.find((p) => p.cliente_id === aberto.cliente_id)} previsto={previsto.get(aberto.agendamento_id)} agora={agora}
                ocupante={quadro.find((q) => chave(q.box) === chave(aberto))?.ocupado} mover={mover} abrirPet={abrirPet} fechar={() => setEscolhido(null)}
                remarcar={(() => { const q = quadro.filter((x) => x.box.unidade_id === aberto.unidade_id && x.vaos.some((v) => v.fim - v.inicio >= aberto.duracao_min))[0];
                  return q && (() => reservar({ box: q.box, vao: q.vaos.find((v) => v.fim - v.inicio >= aberto.duracao_min)!, cliente: aberto.cliente_id })); })()} />
              : (
                <>
                  {atrasados.length > 0 && <h2>Avisar o tutor do atraso</h2>}
                  {atrasados.map((a) => <Item key={a.agendamento_id} a={a} abrir={abrir} linha1={<span className="ruim">Marcado {hora(a.inicio)}, começa às {hora(previsto.get(a.agendamento_id)!.inicio)}</span>} linha2={`${a.nome_tutor}, ${ondeFica(a)}`} />)}
                  {fila('pronto').length > 0 && <h2>Prontos, esperando o tutor</h2>}
                  {fila('pronto').map((a) => <Item key={a.agendamento_id} a={a} abrir={abrir} linha1={`Pronto há ${duracao(agora - (a.fim_real ?? agora))}`} linha2={`${a.nome_tutor}, ${ondeFica(a)}`} />)}
                  {fila('faltou').length > 0 && <h2>Faltaram, dá para remarcar</h2>}
                  {fila('faltou').map((a) => <Item key={a.agendamento_id} a={a} abrir={abrir} linha1={`Era às ${hora(a.inicio)}, ${moeda(a.valor)}`} linha2={`${a.nome_tutor}, ${ondeFica(a)}`} />)}
                  {!atrasados.length && !fila('pronto').length && !fila('faltou').length && <p>Nada pendente nesta unidade agora.</p>}
                  <h2 className="some-cel">Cores da agenda</h2>
                  <div className="legenda some-cel">{ETAPAS.map((e) => <Selo key={e.id} etapa={e.id} />)}<Selo etapa="faltou" /></div>
                </>
              )}
        </aside>

        <section className="lista-cel" aria-label="Agenda por horário">
          <h2>Agora e à tarde</h2>
          {agenda.filter((a) => a.etapa !== 'entregue' && a.etapa !== 'faltou').sort((a, b) => a.inicio - b.inicio).map((a) => {
            const p = previsto.get(a.agendamento_id);
            return <Item key={a.agendamento_id} a={a} abrir={(id) => { abrir(id); scrollTo(0, 0); }} linha1={<>{hora(a.inicio)} <Selo etapa={a.etapa} /></>}
              linha2={a.etapa === 'agendado' && p && p.atraso >= 10 ? <span className="ruim">Começa às {hora(p.inicio)}, {ondeFica(a)}</span> : `${a.servico}, ${ondeFica(a)}`} />;
          })}
          <h2 style={{ marginTop: 20 }}>Horários livres</h2>
          {quadro.flatMap((q) => q.vaos.map((v) => <button key={chave(q.box) + v.inicio} className="item" style={{ gridTemplateColumns: '1fr', minHeight: 44 }} onClick={() => { reservar({ box: q.box, vao: v }); scrollTo(0, 0); }}><span><b>{hora(v.inicio)} às {hora(v.fim)}</b>{q.box.unidade_nome}, {q.box.box}</span></button>))}
        </section>
      </div>
    </>
  );
}

const EtapaCurta = ({ a }: { a: Atendimento }) => <>{a.etapa === 'secagem' ? 'Secagem' : a.etapa === 'no_banho' ? 'No banho' : a.etapa === 'faltou' ? 'Faltou' : a.etapa === 'pronto' ? 'Pronto' : 'Entregue'}</>;

function Item({ a, abrir, linha1, linha2 }: { a: Atendimento; abrir: (id: string) => void; linha1: React.ReactNode; linha2: React.ReactNode }) {
  return <button className="item" onClick={() => abrir(a.agendamento_id)}><Retrato raca={a.raca} /><span><b>{a.nome_pet}</b><span>{linha1}</span><span className="fraco">{linha2}</span></span></button>;
}

function Ficha({ a, pet, previsto, agora, ocupante, mover, abrirPet, fechar, remarcar }: {
  a: Atendimento; pet?: Pet; previsto?: Previsto; agora: number; ocupante?: Atendimento; mover: Props['mover']; abrirPet: Props['abrirPet']; fechar: () => void; remarcar?: () => void;
}) {
  const etapa = ETAPAS.find((e) => e.id === a.etapa);
  const preso = a.etapa === 'agendado' && ocupante;
  return (
    <div className="ficha">
      <button className="elo" onClick={fechar}>Voltar para o dia</button>
      <Retrato raca={a.raca} />
      <h1>{a.nome_pet} <Selo etapa={a.etapa} /></h1>
      <p>{a.raca}, porte {a.porte}{pet ? `, ${inteiro(pet.peso_kg)} kg` : ''}</p>
      <p className={`cuidado ${pedeCuidado(a.alerta_cuidado) ? '' : 'calmo'}`}>{a.alerta_cuidado}</p>
      <dl className="dados">
        <dt>Serviço</dt><dd>{a.servico}</dd>
        <dt>Marcado</dt><dd>{hora(a.inicio)} às {hora(a.inicio + a.duracao_min)}</dd>
        {previsto && a.etapa === 'agendado' && previsto.atraso >= 10 && <><dt>Deve começar</dt><dd className="ruim">{hora(previsto.inicio)}, {previsto.atraso} min depois</dd></>}
        {a.inicio_real !== null && <><dt>Começou</dt><dd>{hora(a.inicio_real)}</dd></>}
        {previsto && noBox(a) && <><dt>Deve terminar</dt><dd className={previsto.atraso >= 10 ? 'ruim' : ''}>{hora(previsto.fim)}</dd></>}
        {a.fim_real !== null && <><dt>Terminou</dt><dd>{hora(a.fim_real)}</dd></>}
        <dt>Com</dt><dd>{a.profissional}, {a.box}, {a.unidade_nome}</dd>
        <dt>Tutor</dt><dd>{a.nome_tutor}{pet && <><br />{pet.telefone}</>}</dd>
        <dt>Valor</dt><dd>{moedaComCentavos(a.valor)}{pet?.clube ? ', preço do clube' : ''}</dd>
      </dl>
      <div className="acoes">
        {etapa?.proxima && <button className="botao" disabled={!!preso} onClick={() => mover(a, etapa.proxima!)}>{etapa.acao}</button>}
        {preso && <p className="fraco">O {a.box} está com {ocupante.nome_pet}. Libera quando ficar pronto.</p>}
        {a.etapa === 'agendado' && a.inicio <= agora && <button className="botao claro" onClick={() => mover(a, 'faltou')}>Não veio</button>}
        {a.etapa === 'faltou' && (remarcar ? <button className="botao" onClick={remarcar}>Remarcar para hoje</button> : <p className="fraco">Não há horário livre hoje em {a.unidade_nome} para {duracao(a.duracao_min)}.</p>)}
        {pet && <button className="botao claro" onClick={() => abrirPet(a.cliente_id)}>Ver a ficha do pet</button>}
      </div>
    </div>
  );
}

function Marcar({ reserva, pets, agenda, confirmar, fechar }: { reserva: Reserva; pets: Pet[]; agenda: Atendimento[]; confirmar: (a: Atendimento) => void; fechar: () => void }) {
  const { box, vao } = reserva;
  const [busca, setBusca] = useState('');
  const [cliente, setCliente] = useState(reserva.cliente ?? '');
  const [servico, setServico] = useState(SERVICOS[0].nome);
  const [inicio, setInicio] = useState(vao.inicio);
  const pet = pets.find((p) => p.cliente_id === cliente);
  const conta = pet && orcar(servico, pet.porte, pet.clube);
  const jaTem = pet && agenda.find((a) => a.cliente_id === cliente && a.etapa !== 'faltou');
  const cabe = conta && inicio + conta.minutos <= vao.fim;
  const achados = pets.filter((p) => p.unidade_id === box.unidade_id && casa(busca, p.nome_pet, p.nome_tutor, p.raca));
  const profissional = agenda.find((a) => chave(a) === chave(box))?.profissional ?? 'A definir';
  return (
    <div>
      <button className="elo" onClick={fechar}>Voltar para o dia</button>
      <h1 style={{ marginTop: 10 }}>Marcar banho</h1>
      <p>{box.unidade_nome}, {box.box}, com {profissional}. Livre das {hora(vao.inicio)} às {hora(vao.fim)}.</p>
      <div className="form">
        <label className="campo">Pet<input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Nome, tutor ou raça" /></label>
        <div className="opcoes">
          {achados.map((p) => <button key={p.cliente_id} className="item" aria-pressed={p.cliente_id === cliente} onClick={() => setCliente(p.cliente_id)}><Retrato raca={p.raca} /><span><b>{p.nome_pet}</b><span className="fraco">{p.nome_tutor}</span></span></button>)}
          {!achados.length && <p className="vazio">Nenhum pet com esse nome nesta unidade.</p>}
        </div>
        <div className="par"><label className="campo">Serviço<select value={servico} onChange={(e) => setServico(e.target.value)}>{SERVICOS.map((s) => <option key={s.nome}>{s.nome}</option>)}</select></label>
        <label className="campo">Começa às<select value={inicio} onChange={(e) => setInicio(Number(e.target.value))}>
          {Array.from({ length: Math.floor((vao.fim - vao.inicio - 45) / 15) + 1 }, (_, i) => vao.inicio + i * 15).map((m) => <option key={m} value={m}>{hora(m)}</option>)}</select></label></div>
      </div>
      {pet && conta && (
        <dl className="dados"><dt>Pet</dt><dd>{pet.nome_pet}, porte {pet.porte}</dd><dt>Termina às</dt><dd className={cabe ? '' : 'ruim'}>{hora(inicio + conta.minutos)}</dd><dt>Valor</dt><dd>{moedaComCentavos(conta.valor)}{pet.clube ? ', preço do clube' : ''}</dd></dl>
      )}
      {pet && !cabe && <p className="ruim">Não cabe: este serviço leva {duracao(conta!.minutos)} e o box só está livre até {hora(vao.fim)}.</p>}
      {jaTem && <p className="ruim">{pet.nome_pet} já tem horário hoje às {hora(jaTem.inicio)}.</p>}
      <div className="acoes"><button className="botao" disabled={!cabe || !!jaTem} onClick={() => confirmar({
        agendamento_id: `NOVO-${agenda.length + 1}`, inicio, duracao_min: conta!.minutos, unidade_id: box.unidade_id, unidade_nome: box.unidade_nome, box: box.box, profissional,
        cliente_id: pet!.cliente_id, nome_pet: pet!.nome_pet, nome_tutor: pet!.nome_tutor, raca: pet!.raca, especie: pet!.especie, porte: pet!.porte, alerta_cuidado: pet!.alerta_cuidado,
        servico, etapa: 'agendado', valor: conta!.valor, inicio_real: null, fim_real: null,
      })}>{pet ? `Marcar ${pet.nome_pet} às ${hora(inicio)}` : 'Escolha o pet'}</button></div>
    </div>
  );
}
