import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { orcar, preverBox, vaosLivres } from './agenda';
import { retratoDa, RACAS } from './retratos';
import type { Atendimento, Painel } from './tipos';

const dados: Painel = JSON.parse(readFileSync('public/dados/painel.json', 'utf8'));
const at = (id: string, inicio: number, etapa: Atendimento['etapa'], inicio_real: number | null = null, duracao_min = 60) =>
  ({ agendamento_id: id, inicio, duracao_min, etapa, inicio_real, fim_real: null }) as Atendimento;
const H = 60;

describe('agenda', () => {
  it('orça duração e preço como a base', () => {
    for (const a of dados.agenda_hoje) {
      const pet = dados.crm_pets.find((p) => p.cliente_id === a.cliente_id)!;
      expect(orcar(a.servico, a.porte, pet.clube), a.agendamento_id).toEqual({ minutos: a.duracao_min, valor: a.valor });
    }
  });

  it('leva o atraso do box para quem vem depois', () => {
    const p = preverBox([at('a', 13 * H, 'secagem', 13 * H + 40), at('b', 14 * H, 'agendado'), at('c', 15 * H + 30, 'agendado')], 14 * H);
    expect(p.get('a')).toEqual({ inicio: 13 * H + 40, fim: 14 * H + 40, atraso: 40 });
    expect(p.get('b')!.atraso).toBe(40);
    expect(p.get('c')!.atraso).toBe(10); // a meia hora livre entre b e c absorve o resto
  });

  it('só oferece horário que não encosta em ninguém nem no almoço', () => {
    const doBox = [at('a', 14 * H, 'no_banho', 14 * H), at('f', 15 * H, 'faltou'), at('b', 17 * H, 'agendado')];
    expect(vaosLivres(doBox, 'Box 2', 14 * H, 19 * H)).toEqual([{ inicio: 15 * H, fim: 17 * H }, { inicio: 18 * H, fim: 19 * H }]);
    expect(vaosLivres([], 'Box 1', 11 * H, 19 * H)).toEqual([{ inicio: 11 * H, fim: 12 * H }, { inicio: 13 * H, fim: 19 * H }]);
  });

  it('tem retrato para toda raça da base', () => {
    const conhecidas = [...RACAS.Cão, ...RACAS.Gato];
    for (const r of new Set(dados.crm_pets.map((p) => p.raca))) expect(conhecidas).toContain(r);
    for (const r of conhecidas) expect(readFileSync(`public/${retratoDa(r).slice(2)}`).length).toBeGreaterThan(5000);
  });
});
