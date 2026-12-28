import type { Atendimento, Etapa, Porte } from './tipos';

export const ETAPAS: { id: Etapa; nome: string; proxima?: Etapa; acao?: string }[] = [
  { id: 'agendado', nome: 'Marcado', proxima: 'no_banho', acao: 'Começar o banho' },
  { id: 'no_banho', nome: 'No banho', proxima: 'secagem', acao: 'Passar para secagem e tosa' },
  { id: 'secagem', nome: 'Secagem e tosa', proxima: 'pronto', acao: 'Marcar como pronto' },
  { id: 'pronto', nome: 'Pronto', proxima: 'entregue', acao: 'Entregar ao tutor' },
  { id: 'entregue', nome: 'Entregue' },
];
export const nomeEtapa = (e: Etapa) => (e === 'faltou' ? 'Faltou' : ETAPAS.find((x) => x.id === e)!.nome);

export const SERVICOS = [
  { nome: 'Banho', minutos: 55, preco: 65 },
  { nome: 'Banho e tosa higiênica', minutos: 75, preco: 92 },
  { nome: 'Banho e tosa completa', minutos: 105, preco: 138 },
  { nome: 'Banho e hidratação', minutos: 70, preco: 108 },
];
const TEMPO: Record<Porte, number> = { P: 0.9, M: 1, G: 1.2 };
const PRECO: Record<Porte, number> = { P: 1, M: 1.2, G: 1.48 };
const passo = (m: number) => Math.ceil(m / 15 - 1e-9) * 15;

/** Mesma conta do gerador da base: tempo por porte, em passos de 15 min, e 15% de desconto do clube. */
export function orcar(servico: string, porte: Porte, clube: boolean) {
  const s = SERVICOS.find((x) => x.nome === servico)!;
  const cheio = Math.round(s.preco * PRECO[porte] * 100) / 100;
  return { minutos: passo(s.minutos * TEMPO[porte]), valor: clube ? Math.round(cheio * 85) / 100 : cheio };
}

/** Uma hora por box, revezando: ímpar às 12h, par às 13h. */
export const almocoDo = (box: string) => (Number(box.slice(4)) % 2 ? 12 * 60 : 13 * 60);
export const noBox = (a: Atendimento) => a.etapa === 'no_banho' || a.etapa === 'secagem';

export type Previsto = { inicio: number; fim: number; atraso: number };

/** Quando cada um deve começar, levando o atraso do box para a frente. Só entra quem está no box ou ainda vem. */
export function preverBox(doBox: Atendimento[], agora: number): Map<string, Previsto> {
  const saida = new Map<string, Previsto>();
  let livre = 0;
  for (const a of [...doBox].sort((x, y) => x.inicio - y.inicio)) {
    if (noBox(a)) {
      const inicio = a.inicio_real ?? a.inicio;
      const fim = Math.max(inicio + a.duracao_min, agora + 5); // já passou da hora: falta pelo menos um pouco
      saida.set(a.agendamento_id, { inicio, fim, atraso: Math.max(0, fim - (a.inicio + a.duracao_min)) });
      livre = fim;
    } else if (a.etapa === 'agendado') {
      const inicio = Math.max(a.inicio, livre, agora);
      saida.set(a.agendamento_id, { inicio, fim: inicio + a.duracao_min, atraso: inicio - a.inicio });
      livre = inicio + a.duracao_min;
    }
  }
  return saida;
}

export type Vao = { inicio: number; fim: number };

/** Horários ainda livres do box, fora do almoço, a partir de agora. Falta e atendimento encerrado não ocupam. */
export function vaosLivres(doBox: Atendimento[], box: string, agora: number, fecha: number): Vao[] {
  const almoco = almocoDo(box);
  const ocupados = [{ inicio: almoco, fim: almoco + 60 }];
  const previsto = preverBox(doBox, agora);
  for (const p of previsto.values()) ocupados.push({ inicio: p.inicio, fim: p.fim });
  // O horário prometido ao tutor também fica reservado, mesmo que o começo vá atrasar
  for (const a of doBox) if (a.etapa === 'agendado') ocupados.push({ inicio: a.inicio, fim: a.inicio + a.duracao_min });
  ocupados.sort((a, b) => a.inicio - b.inicio);
  const vaos: Vao[] = [];
  let t = passo(agora);
  for (const o of [...ocupados, { inicio: fecha, fim: fecha }]) {
    if (o.inicio - t >= 45) vaos.push({ inicio: t, fim: o.inicio });
    t = Math.max(t, passo(o.fim));
  }
  return vaos;
}
