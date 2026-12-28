import { describe, expect, it } from 'vitest';
import { dataCurta, moedaCurta, pct, plural, variacaoPontos, variacaoRelativa } from './formatadores';

describe('formatadores', () => {
  it('formata moeda curta em mil e milhões no padrão pt-BR', () => {
    expect(moedaCurta(1156748.83)).toBe('R$ 1,2 mi');
    expect(moedaCurta(48349.2)).toBe('R$ 48,3 mil');
    expect(moedaCurta(650)).toBe('R$ 650');
  });

  it('formata percentuais e datas curtas', () => {
    expect(pct(35.34)).toBe('35,3%');
    expect(dataCurta('2026-11-22')).toBe('22/11');
  });

  it('calcula variação relativa e em pontos percentuais', () => {
    expect(variacaoRelativa(110, 100)).toEqual({ texto: '+10,0%', sinal: 'pos' });
    expect(variacaoRelativa(90, 100)).toEqual({ texto: '−10,0%', sinal: 'neg' });
    expect(variacaoRelativa(50, 0)).toEqual({ texto: '—', sinal: 'neutro' });
    expect(variacaoPontos(14.6, 12.1)).toEqual({ texto: '+2,5 p.p.', sinal: 'pos' });
  });

  it('monta plural com palavra inteira nos dois ramos', () => {
    expect(plural(1, 'tutor', 'tutores')).toBe('1 tutor');
    expect(plural(196, 'tutor', 'tutores')).toBe('196 tutores');
  });
});
