import { create } from 'zustand'
import type {
  ScoredZone,
  MethodInfo,
  OHLCVBar,
  DataAge,
  SymbolInfo,
  RangeAnalysis,
  StructureResult,
  EngineMode,
} from './types'
import {
  fetchZones,
  fetchMethods,
  recompute as apiRecompute,
  fetchOHLCV,
  fetchSymbols,
  fetchRange,
  fetchStructure,
  fetchRangeSummary,
  type RangeSummaryItem,
} from './services/api'
import { loadOverrides, saveOverrides } from './services/localStore'

type RefreshInterval = 60 | 300 | 900 | 1800

type Overrides = Record<string, number>

interface EngineStore {
  // Mode
  mode: EngineMode

  // Shared state
  symbol: string
  symbols: SymbolInfo[]
  ohlcv: OHLCVBar[]
  currentPrice: number | null
  loading: boolean
  error: string | null

  // Confluence state
  zones: ScoredZone[]
  methods: MethodInfo[]
  computedAt: string | null
  dataAge: DataAge[]
  regime: string | null

  // Range state
  rangeAnalysis: RangeAnalysis | null
  rangeSummary: RangeSummaryItem[]
  structure: StructureResult | null
  rangeLookback: number
  rangeDte: number
  rangeWingWidth: number
  rangeStrikeOffset: number
  rangeStructureType: string

  // Overrides
  overrides: Overrides

  // Auto-refresh
  autoRefresh: boolean
  refreshInterval: RefreshInterval
  secondsUntilRefresh: number
  _refreshTimer: ReturnType<typeof setInterval> | null
  _countdownTimer: ReturnType<typeof setInterval> | null

  // Actions — mode
  setMode: (mode: EngineMode) => void

  // Actions — shared
  setSymbol: (symbol: string) => void
  loadSymbols: () => Promise<void>
  loadOHLCV: () => Promise<void>

  // Actions — confluence
  loadZones: () => Promise<void>
  loadMethods: () => Promise<void>
  recompute: () => Promise<void>

  // Actions — range
  loadRange: () => Promise<void>
  loadRangeSummary: () => Promise<void>
  loadStructure: () => Promise<void>
  setRangeLookback: (value: number) => void
  setRangeDte: (value: number) => void
  setRangeWingWidth: (value: number) => void
  setRangeStrikeOffset: (value: number) => void
  setRangeStructureType: (value: string) => void

  // Actions — overrides
  setOverride: (key: string, value: number) => void
  resetOverrides: () => void
  initOverrides: () => Promise<void>

  // Actions — auto-refresh
  setAutoRefresh: (enabled: boolean) => void
  setRefreshInterval: (interval: RefreshInterval) => void
}

export const useEngineStore = create<EngineStore>((set, get) => ({
  // Mode
  mode: 'confluence',

  // Shared state
  symbol: 'ES=F',
  symbols: [],
  ohlcv: [],
  currentPrice: null,
  loading: false,
  error: null,

  // Confluence state
  zones: [],
  methods: [],
  computedAt: null,
  dataAge: [],
  regime: null,

  // Range state
  rangeAnalysis: null,
  rangeSummary: [],
  structure: null,
  rangeLookback: 30,
  rangeDte: 30,
  rangeWingWidth: 1.0,
  rangeStrikeOffset: 0.25,
  rangeStructureType: 'auto',

  // Overrides
  overrides: {},

  // Auto-refresh
  autoRefresh: false,
  refreshInterval: 300,
  secondsUntilRefresh: 0,
  _refreshTimer: null,
  _countdownTimer: null,

  // --- Mode ---

  setMode: (mode) => {
    set({ mode })
    get().loadOHLCV()
    if (mode === 'confluence') {
      get().loadZones()
    } else {
      get().loadRange()
      get().loadStructure()
      get().loadRangeSummary()
    }
  },

  // --- Shared ---

  setSymbol: (symbol) => {
    set({ symbol })
    get().loadOHLCV()
    if (get().mode === 'confluence') {
      get().loadZones()
    } else {
      get().loadRange()
      get().loadStructure()
    }
  },

  loadSymbols: async () => {
    try {
      const data = await fetchSymbols()
      set({ symbols: data })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  loadOHLCV: async () => {
    try {
      const data = await fetchOHLCV(get().symbol)
      set({
        ohlcv: data,
        currentPrice: data.length > 0 ? data[data.length - 1].close : null,
      })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  // --- Confluence ---

  loadZones: async () => {
    set({ loading: true, error: null })
    try {
      const data = await fetchZones(get().symbol)
      set({
        zones: data.zones,
        computedAt: data.meta.computed_at,
        dataAge: data.meta.data_age ?? [],
        regime: data.meta.regime ?? null,
        loading: false,
      })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  loadMethods: async () => {
    try {
      const data = await fetchMethods()
      set({ methods: data.methods })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  recompute: async () => {
    set({ loading: true, error: null })
    try {
      const data = await apiRecompute(get().symbol)
      set({
        zones: data.zones,
        computedAt: data.meta.computed_at,
        dataAge: data.meta.data_age ?? [],
        regime: data.meta.regime ?? null,
        loading: false,
      })
      get().loadOHLCV()
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  // --- Range ---

  loadRange: async () => {
    set({ loading: true, error: null })
    try {
      const { symbol, rangeLookback } = get()
      const data = await fetchRange(symbol, rangeLookback)
      set({ rangeAnalysis: data, loading: false })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  loadRangeSummary: async () => {
    try {
      const { rangeLookback } = get()
      const data = await fetchRangeSummary(rangeLookback)
      set({ rangeSummary: data })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  loadStructure: async () => {
    set({ loading: true, error: null })
    try {
      const { symbol, rangeStructureType, rangeDte, rangeWingWidth, rangeStrikeOffset, overrides } =
        get()
      const structureType = rangeStructureType === 'auto' ? 'iron_condor' : rangeStructureType
      const data = await fetchStructure(
        symbol,
        structureType,
        rangeDte,
        rangeWingWidth,
        rangeStrikeOffset,
        Object.keys(overrides).length > 0 ? overrides : undefined,
      )
      set({ structure: data, loading: false })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  setRangeLookback: (value) => {
    set({ rangeLookback: value })
    get().loadRange()
  },

  setRangeDte: (value) => {
    set({ rangeDte: value, rangeLookback: value })
    get().loadStructure()
    get().loadRange()
  },

  setRangeWingWidth: (value) => {
    set({ rangeWingWidth: value })
    get().loadStructure()
  },

  setRangeStrikeOffset: (value) => {
    set({ rangeStrikeOffset: value })
    get().loadStructure()
  },

  setRangeStructureType: (value) => {
    set({ rangeStructureType: value })
    get().loadStructure()
  },

  // --- Overrides ---

  setOverride: (key, value) => {
    const overrides = { ...get().overrides, [key]: value }
    set({ overrides })
    void saveOverrides(overrides)
  },

  resetOverrides: () => {
    set({ overrides: {} })
    void saveOverrides({})
  },

  initOverrides: async () => {
    const overrides = await loadOverrides()
    set({ overrides })
  },

  // --- Auto-refresh ---

  setAutoRefresh: (enabled) => {
    const state = get()

    if (state._refreshTimer) clearInterval(state._refreshTimer)
    if (state._countdownTimer) clearInterval(state._countdownTimer)

    if (!enabled) {
      set({
        autoRefresh: false,
        secondsUntilRefresh: 0,
        _refreshTimer: null,
        _countdownTimer: null,
      })
      return
    }

    const interval = state.refreshInterval
    set({ autoRefresh: true, secondsUntilRefresh: interval })

    const refreshTimer = setInterval(() => {
      const s = get()
      if (!s.loading) {
        if (s.mode === 'confluence') {
          s.recompute()
        } else {
          s.loadRange()
          s.loadStructure()
        }
        set({ secondsUntilRefresh: s.refreshInterval })
      }
    }, interval * 1000)

    const countdownTimer = setInterval(() => {
      set((prev) => ({
        secondsUntilRefresh: Math.max(0, prev.secondsUntilRefresh - 1),
      }))
    }, 1000)

    set({ _refreshTimer: refreshTimer, _countdownTimer: countdownTimer })
  },

  setRefreshInterval: (interval) => {
    set({ refreshInterval: interval })
    const state = get()
    if (state.autoRefresh) {
      state.setAutoRefresh(true)
    }
  },
}))
