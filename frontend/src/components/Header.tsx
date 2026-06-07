import { useState } from 'react'
import { useEngineStore } from '../store'
import type { EngineMode } from '../types'
import { RefreshCw, Sun, Moon, Play, Pause } from 'lucide-react'

const INTERVALS = [
  { value: 60, label: '1m' },
  { value: 300, label: '5m' },
  { value: 900, label: '15m' },
  { value: 1800, label: '30m' },
] as const

const REGIME_COLORS: Record<string, string> = {
  trending: '#22c55e',
  ranging: '#3b82f6',
  volatile: '#ef4444',
  compressed: '#eab308',
}

function useTheme() {
  const [theme, setThemeState] = useState(() =>
    document.documentElement.getAttribute('data-theme') || 'dark'
  )

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.setAttribute('data-theme', next)
    localStorage.setItem('confluence-theme', next)
    setThemeState(next)
  }

  return { theme, toggleTheme }
}

function formatCountdown(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}:${s.toString().padStart(2, '0')}`
}

function formatAge(seconds: number | null): string {
  if (seconds === null) return 'n/a'
  if (seconds < 60) return `${Math.round(seconds)}s`
  if (seconds < 3600) return `${Math.round(seconds / 60)}m`
  return `${Math.round(seconds / 3600)}h`
}

export function Header() {
  const {
    mode, setMode,
    symbol, symbols, setSymbol, recompute, loading,
    autoRefresh, setAutoRefresh, refreshInterval, setRefreshInterval,
    secondsUntilRefresh, computedAt, dataAge, regime, currentPrice,
  } = useEngineStore()
  const { theme, toggleTheme } = useTheme()

  return (
    <header style={{
      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: '12px 24px', borderBottom: '1px solid var(--border)',
      backgroundColor: 'var(--bg-secondary)',
      flexWrap: 'wrap', gap: '8px',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap' }}>
        <h1 style={{
          fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0,
          fontFamily: 'var(--font-mono)', letterSpacing: '0.15em',
          borderBottom: '1px solid var(--accent)', paddingBottom: '2px',
        }}>
          SILENT STREET
        </h1>
        {computedAt && dataAge.length > 0 && (
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
            {dataAge.map((d) => (
              <span key={d.timeframe} style={{
                padding: '2px 6px', borderRadius: '4px',
                backgroundColor: 'var(--bg-tertiary)',
                fontFamily: 'var(--font-mono)',
              }}>
                {d.timeframe}: {formatAge(d.age_seconds)}
              </span>
            ))}
          </div>
        )}
        {regime && (
          <span style={{
            padding: '2px 8px', borderRadius: '4px',
            fontSize: '0.75rem', fontWeight: 600,
            backgroundColor: 'transparent',
            border: '1px solid var(--border-accent)',
            color: REGIME_COLORS[regime] ?? 'var(--text-secondary)',
          }}>
            {regime.charAt(0).toUpperCase() + regime.slice(1)}
          </span>
        )}
        <div style={{ display: 'flex', gap: '2px' }}>
          {(['confluence', 'range'] as EngineMode[]).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              style={{
                padding: '4px 12px', border: 'none', borderRadius: 0,
                borderBottom: mode === m ? '2px solid var(--accent)' : '2px solid transparent',
                cursor: 'pointer', fontSize: '0.8125rem', fontWeight: 600,
                backgroundColor: 'transparent',
                color: mode === m ? 'var(--accent)' : 'var(--text-secondary)',
                transition: 'color 0.2s, border-color 0.2s',
                textTransform: 'capitalize',
              }}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
        {symbols.map((s) => (
          <button
            key={s.symbol}
            onClick={() => setSymbol(s.symbol)}
            title={s.name}
            style={{
              padding: '6px 16px', border: 'none', borderRadius: 0,
              borderBottom: symbol === s.symbol ? '2px solid var(--accent)' : '2px solid transparent',
              cursor: 'pointer', fontWeight: 600, fontSize: '0.875rem',
              backgroundColor: 'transparent',
              color: symbol === s.symbol ? 'var(--accent)' : 'var(--text-secondary)',
              transition: 'color 0.2s, border-color 0.2s',
            }}
          >
            {s.symbol}
          </button>
        ))}
        {currentPrice !== null && (
          <span style={{ fontSize: '1.1rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: 'var(--text-primary)', display: 'flex', alignItems: 'center' }}>
            <span style={{
              width: 4, height: 4, borderRadius: '50%',
              backgroundColor: 'var(--accent)', display: 'inline-block',
              marginRight: 6, animation: 'pulse 2s ease-in-out infinite',
            }} />
            ${currentPrice.toFixed(2)}
          </span>
        )}

        <div style={{
          display: 'flex', alignItems: 'center', gap: '4px',
          padding: '2px',
          backgroundColor: 'var(--bg-tertiary)',
          borderRadius: '4px',
        }}>
          <button
            onClick={() => setAutoRefresh(!autoRefresh)}
            aria-label={autoRefresh ? 'Disable auto-refresh' : 'Enable auto-refresh'}
            style={{
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              padding: '4px 8px', borderRadius: '4px', border: 'none',
              cursor: 'pointer', minWidth: '28px', minHeight: '28px',
              backgroundColor: autoRefresh ? 'var(--accent)' : 'transparent',
              color: autoRefresh ? '#000' : 'var(--text-secondary)',
              transition: 'background-color 0.2s',
            }}
          >
            {autoRefresh ? <Pause size={12} /> : <Play size={12} />}
          </button>
          <select
            value={refreshInterval}
            onChange={(e) => setRefreshInterval(Number(e.target.value) as 60 | 300 | 900 | 1800)}
            aria-label="Auto-refresh interval"
            style={{
              padding: '4px 4px', borderRadius: '4px', border: 'none',
              backgroundColor: 'transparent', color: 'var(--text-secondary)',
              fontSize: '0.75rem', cursor: 'pointer',
              fontFamily: 'var(--font-mono)',
              appearance: 'none', WebkitAppearance: 'none',
            }}
          >
            {INTERVALS.map((i) => (
              <option key={i.value} value={i.value}>{i.label}</option>
            ))}
          </select>
          {autoRefresh && (
            <span style={{
              fontSize: '0.7rem', color: 'var(--text-dim)',
              fontFamily: 'var(--font-mono)', minWidth: '32px', textAlign: 'center',
            }}>
              {formatCountdown(secondsUntilRefresh)}
            </span>
          )}
        </div>

        <button
          onClick={recompute}
          disabled={loading || autoRefresh}
          aria-label="Recompute zones"
          style={{
            display: 'flex', alignItems: 'center', gap: '6px',
            padding: '6px 16px', borderRadius: '4px', border: 'none',
            cursor: (loading || autoRefresh) ? 'not-allowed' : 'pointer',
            backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
            fontSize: '0.875rem',
            opacity: autoRefresh ? 0.5 : 1,
          }}
        >
          <RefreshCw size={14} style={{
            animation: loading ? 'spin 1s linear infinite' : 'none',
          }} />
          Recompute
        </button>
        <button
          onClick={toggleTheme}
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            padding: '6px', borderRadius: '4px', border: 'none',
            cursor: 'pointer', minWidth: '32px', minHeight: '32px',
            backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
            transition: 'background-color 0.2s',
          }}
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
        </button>
      </div>
    </header>
  )
}
