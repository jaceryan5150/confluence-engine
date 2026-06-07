export interface Level {
  price: number
  method: string
  label: string
  timeframe: string
  direction: string
}

export interface ScoredZone {
  center_price: number
  width: number
  score: number
  grade: 'A' | 'B' | 'C'
  method_count: number
  methods: string[]
  timeframes: string[]
  method_diversity: number
  levels: Level[]
}

export interface DataAge {
  timeframe: string
  age_seconds: number | null
}

export interface ZonesResponse {
  zones: ScoredZone[]
  meta: {
    symbol: string
    computed_at: string
    methods_active: number
    zone_count: number
    data_age: DataAge[]
    regime?: string | null
  }
}

export interface MethodInfo {
  name: string
  family: string
  weight: number
  effective_weight?: number | null
}

export interface OHLCVBar {
  time: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface SymbolInfo {
  symbol: string
  name: string
}

export interface RangeAnalysis {
  symbol: string
  range_score: number
  range_pct: number
  bollinger_width: number
  atr_pct: number
  mean_reversion: number
  days_in_range: number
  range_high: number
  range_low: number
  gravity_center: number
  suggested_structure: string
  regime: string | null
  next_earnings: string | null
  earnings_warning: string | null
}

export interface StructureLeg {
  type: string
  strike: number
  premium: number
  dte: number
  delta: number
  theta: number
}

export interface StructureResult {
  structure: string
  legs: StructureLeg[]
  dte: number
  net_credit: number
  net_debit: number
  max_profit: number
  max_loss: number
  breakevens: number[]
  payoff_curve: [number, number][]
  risk_reward_ratio: number
  probability_of_profit: number
  total_delta: number
  total_theta: number
}

export type EngineMode = 'confluence' | 'range'

export interface Overrides {
  [key: string]: number | string | boolean
}
