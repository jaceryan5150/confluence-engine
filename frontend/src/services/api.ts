import type { ZonesResponse, MethodInfo, OHLCVBar, SymbolInfo, RangeAnalysis, StructureResult } from '../types'

export interface RangeSummaryItem {
  symbol: string
  name: string
  current_price: number
  range_score: number
  range_pct: number
  suggested_structure: string
  days_in_range: number
}

const BASE = '/api'

export async function fetchZones(symbol: string): Promise<ZonesResponse> {
  const res = await fetch(`${BASE}/zones/${encodeURIComponent(symbol)}`)
  if (!res.ok) throw new Error(`Failed to fetch zones: ${res.statusText}`)
  return res.json()
}

export async function recompute(symbol: string): Promise<ZonesResponse> {
  const res = await fetch(`${BASE}/recompute/${encodeURIComponent(symbol)}`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error(`Failed to recompute: ${res.statusText}`)
  return res.json()
}

export async function fetchMethods(): Promise<{ methods: MethodInfo[] }> {
  const res = await fetch(`${BASE}/methods`)
  if (!res.ok) throw new Error(`Failed to fetch methods: ${res.statusText}`)
  return res.json()
}

export async function fetchOHLCV(symbol: string): Promise<OHLCVBar[]> {
  const res = await fetch(`${BASE}/ohlcv/${encodeURIComponent(symbol)}`)
  if (!res.ok) throw new Error(`Failed to fetch OHLCV data: ${res.statusText}`)
  return res.json()
}

export async function fetchSymbols(): Promise<SymbolInfo[]> {
  const res = await fetch(`${BASE}/symbols`)
  if (!res.ok) throw new Error(`Failed to fetch symbols: ${res.statusText}`)
  return res.json()
}

export async function fetchRange(
  symbol: string,
  lookback: number = 30,
): Promise<RangeAnalysis> {
  const params = new URLSearchParams({ lookback: String(lookback) })
  const res = await fetch(`${BASE}/range/${encodeURIComponent(symbol)}?${params}`)
  if (!res.ok) throw new Error(`Failed to fetch range: ${res.statusText}`)
  return res.json()
}

export async function fetchRangeSummary(lookback: number = 30): Promise<RangeSummaryItem[]> {
  const params = new URLSearchParams({ lookback: String(lookback) })
  const res = await fetch(`${BASE}/range/summary?${params}`)
  if (!res.ok) throw new Error(`Failed to fetch range summary: ${res.statusText}`)
  return res.json()
}

export async function fetchStructure(
  symbol: string,
  type: string = 'iron_condor',
  dte: number = 30,
  wingWidthAtr: number = 1.0,
  strikeOffsetAtr: number = 0.25,
  overrides?: Record<string, number>,
): Promise<StructureResult> {
  const params = new URLSearchParams({
    type,
    dte: String(dte),
    wing_width_atr: String(wingWidthAtr),
    strike_offset_atr: String(strikeOffsetAtr),
  })
  if (overrides) {
    params.set('overrides', JSON.stringify(overrides))
  }
  const res = await fetch(`${BASE}/range/${encodeURIComponent(symbol)}/structure?${params}`)
  if (!res.ok) throw new Error(`Failed to fetch structure: ${res.statusText}`)
  return res.json()
}
