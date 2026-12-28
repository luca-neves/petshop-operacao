export type JanelaDias = 7 | 30 | 90;
export type Tela = 'agenda' | 'pets' | 'caixa' | 'estoque' | 'resultados';
export type Etapa = 'agendado' | 'no_banho' | 'secagem' | 'pronto' | 'entregue' | 'faltou';
export type Porte = 'P' | 'M' | 'G';

export interface Visita { data: string; tipo: 'banho' | 'compra'; oque: string; valor: number }

export interface Pet {
  cliente_id: string; nome_pet: string; nome_tutor: string; telefone: string; unidade_id: string; unidade_nome: string;
  especie: 'Cão' | 'Gato'; porte: Porte; raca: string; peso_kg: number; pelagem: string; alerta_cuidado: string; clube: boolean;
  racao_nome: string; ciclo_racao_dias: number; vacina_vencimento: string; vacina_atraso_dias: number;
  ultima_racao: string | null; racao_atraso_dias: number | null; ultimo_banho: string | null;
  banhos_90d: number; compras_90d: number; ltv_90d: number; historico: Visita[];
}

/** Horários em minutos desde a meia-noite. */
export interface Atendimento {
  agendamento_id: string; inicio: number; duracao_min: number; unidade_id: string; unidade_nome: string; box: string; profissional: string;
  cliente_id: string; nome_pet: string; nome_tutor: string; raca: string; especie: 'Cão' | 'Gato'; porte: Porte; alerta_cuidado: string;
  servico: string; etapa: Etapa; valor: number; inicio_real: number | null; fim_real: number | null;
}

export interface Resumo {
  receita_total: number; receita_loja: number; receita_bt: number; margem_bruta_rs: number; margem_bruta_pct: number;
  cupons: number; ticket_medio_loja: number; atendimentos_bt: number; no_shows: number; noshow_pct: number;
  ocupacao_bt_pct: number; conversao_bt_loja_pct: number;
}
export interface ResumoAtual extends Resumo {
  meta_receita: number; skus_zerados: number; skus_a_zerados: number; ruptura_pct: number; perda_ruptura_dia_rs: number;
  lotes_vencendo: number; tutores_recompra_atraso: number; receita_recompra_risco: number;
}
export interface PontoSerie { data: string; receita_loja: number; receita_bt: number; receita_total: number; meta_dia: number; em_andamento: boolean }
export interface UnidadeLinha {
  unidade_id: string; nome: string; boxes_bt: number; meta_receita: number; receita_total: number; atingimento_pct: number;
  margem_pct: number; ocupacao_bt_pct: number; noshow_pct: number; conversao_bt_pct: number; ruptura_pct: number; skus_zerados: number;
}
export interface CategoriaLinha { categoria: string; receita: number; participacao_pct: number; margem_rs: number; margem_pct: number; unidades: number }
export interface Produto {
  sku: string; nome: string; categoria: string; curva_abc: 'A' | 'B' | 'C'; preco_venda: number; margem_pct: number; qtd_vendida: number;
  receita_periodo: number; saldo_atual: number; tem_ruptura: boolean; unidades_zeradas: string; cobertura_dias: number; perda_dia_rs: number;
  vencimento_dias: number;
}
export interface HoraCalor { dow: number; hora: number; ocupacao_pct: number | null; atendimentos: number }
export interface Profissional {
  profissional: string; unidade: string; atendimentos: number; no_shows: number; noshow_pct: number; desvio_sla_min: number;
  receita: number; conv_loja_pct: number;
}
export interface TutorAtrasado {
  cliente_id: string; tutor: string; pet: string; especie: string; unidade: string; racao: string; ciclo_dias: number;
  ultima_compra: string; dias_sem_comprar: number; dias_atraso: number; ticket_esperado: number; clube: boolean;
}
export interface Visao {
  resumo: { atual: ResumoAtual; anterior: Resumo };
  serie: PontoSerie[]; unidades: UnidadeLinha[]; categorias: CategoriaLinha[]; estoque: Produto[];
  banho_tosa: { grade: HoraCalor[]; profissionais: Profissional[] };
  recompra: { atrasados: TutorAtrasado[] };
}
export interface Box { unidade_id: string; unidade_nome: string; box: string }
export interface Painel {
  meta: {
    empresa: string; data_fechada: string; data_andamento: string; agora_min: number; abre_min: number; fecha_min: number;
    janelas: JanelaDias[]; unidades: { unidade_id: string; nome: string }[]; boxes: Box[];
  };
  crm_pets: Pet[]; agenda_hoje: Atendimento[]; visoes: Record<string, Visao>;
}
