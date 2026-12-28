const fmtMoeda = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  maximumFractionDigits: 0,
});

const fmtMoedaCent = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const fmtInt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

const fmtDec1 = new Intl.NumberFormat('pt-BR', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function moeda(valor: number): string {
  return fmtMoeda.format(valor);
}

export function moedaComCentavos(valor: number): string {
  return fmtMoedaCent.format(valor);
}

export function moedaCurta(valor: number): string {
  const abs = Math.abs(valor);
  const sinal = valor < 0 ? '−' : '';
  if (abs >= 1_000_000) {
    return `${sinal}R$ ${fmtDec1.format(abs / 1_000_000)} mi`;
  }
  if (abs >= 1_000) {
    return `${sinal}R$ ${fmtDec1.format(abs / 1_000)} mil`;
  }
  return `${sinal}R$ ${fmtInt.format(abs)}`;
}

export function inteiro(valor: number): string {
  return fmtInt.format(valor);
}

export function pct(valor: number): string {
  return `${fmtDec1.format(valor)}%`;
}

export function dataCurta(iso: string): string {
  const [, mes, dia] = iso.split('-');
  return `${dia}/${mes}`;
}

export function variacaoRelativa(atual: number, anterior: number): { texto: string; sinal: 'pos' | 'neg' | 'neutro' } {
  if (!anterior) return { texto: '—', sinal: 'neutro' };
  const diff = ((atual - anterior) / anterior) * 100;
  if (Math.abs(diff) < 0.05) return { texto: '0,0%', sinal: 'neutro' };
  const prefix = diff > 0 ? '+' : '−';
  return {
    texto: `${prefix}${fmtDec1.format(Math.abs(diff))}%`,
    sinal: diff > 0 ? 'pos' : 'neg',
  };
}

export function variacaoPontos(atual: number, anterior: number): { texto: string; sinal: 'pos' | 'neg' | 'neutro' } {
  const diff = atual - anterior;
  if (Math.abs(diff) < 0.05) return { texto: '0,0 p.p.', sinal: 'neutro' };
  const prefix = diff > 0 ? '+' : '−';
  return {
    texto: `${prefix}${fmtDec1.format(Math.abs(diff))} p.p.`,
    sinal: diff > 0 ? 'pos' : 'neg',
  };
}

export function plural(n: number, singular: string, pluralForma: string): string {
  return n === 1 ? `${inteiro(n)} ${singular}` : `${inteiro(n)} ${pluralForma}`;
}

export const hora = (min: number): string => `${Math.floor(min / 60)}:${String(Math.round(min % 60)).padStart(2, '0')}`;

export function duracao(min: number): string {
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  return h ? (m ? `${h}h${String(m).padStart(2, '0')}` : `${h}h`) : `${m} min`;
}

export const diasEntre = (de: string, ate: string): number => Math.round((Date.parse(ate) - Date.parse(de)) / 864e5);
