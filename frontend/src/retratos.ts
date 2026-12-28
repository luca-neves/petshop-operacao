/** Um retrato por raça. O nome do arquivo é o da raça sem acento, com hífen. */
const semAcento = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z]+/g, '-');

export const RACAS: Record<'Cão' | 'Gato', string[]> = {
  Cão: ['Beagle', 'Border Collie', 'Boxer', 'Bulldog Francês', 'Cocker Spaniel', 'Dachshund', 'Golden Retriever', 'Husky Siberiano', 'Labrador',
    'Lhasa Apso', 'Pastor Alemão', 'Pug', 'Shih-tzu', 'Spitz Alemão', 'SRD Caramelo', 'Yorkshire'],
  Gato: ['Angorá', 'British Shorthair', 'Maine Coon', 'Persa', 'Ragdoll', 'SRD Rajado', 'SRD Siamês'],
};

declare global { interface Window { __RETRATOS__?: Record<string, string> } }
export function retratoDa(raca: string): string {
  const arquivo = `${semAcento(raca)}.webp`;
  return globalThis.window?.__RETRATOS__?.[arquivo] ?? `./retratos/${arquivo}`;
}
