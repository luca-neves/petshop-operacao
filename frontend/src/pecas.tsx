import { useEffect, useRef, useState } from 'react';
import { nomeEtapa } from './agenda';
import { retratoDa } from './retratos';
import type { Etapa } from './tipos';

export const Retrato = ({ raca }: { raca: string }) => <img className="retrato" src={retratoDa(raca)} alt="" />;
export const Selo = ({ etapa }: { etapa: Etapa }) => <span className={`selo e-${etapa}`}>{nomeEtapa(etapa)}</span>;

export function useLargura<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [largura, setLargura] = useState(0);
  useEffect(() => {
    const obs = new ResizeObserver(([e]) => setLargura(Math.floor(e.contentRect.width)));
    obs.observe(ref.current!);
    return () => obs.disconnect();
  }, []);
  return [ref, largura] as const;
}

export const semAcento = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
export const casa = (busca: string, ...campos: string[]) => semAcento(campos.join(' ')).includes(semAcento(busca.trim()));
/** Cuidado que muda o atendimento; "dócil" é só informação. */
export const pedeCuidado = (alerta: string) => !alerta.startsWith('Dócil');
