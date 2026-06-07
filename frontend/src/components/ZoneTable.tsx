import { useState } from 'react'
import { useEngineStore } from '../store'
import type { ScoredZone } from '../types'

const GRADE_COLORS = { A: 'var(--grade-a)', B: 'var(--grade-b)', C: 'var(--grade-c)' }

export function ZoneTable() {
  const { zones, loading } = useEngineStore()
  const [expanded, setExpanded] = useState<number | null>(null)

  if (loading) return (
    <div style={{ padding: '24px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
      <div>Fetching market data...</div>
      <div style={{ fontSize: '0.75rem', marginTop: '6px', opacity: 0.6 }}>Cold start may take 20–30 s</div>
    </div>
  )
  if (zones.length === 0) return <div style={{ padding: '24px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>No zones computed</div>

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{
        fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-secondary)',
        marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.08em',
        fontFamily: 'var(--font-sans)',
      }}>
        Scored Zones
      </h2>
      {zones.map((z, i) => (
        <ZoneRow key={i} zone={z} expanded={expanded === i} onClick={() => setExpanded(expanded === i ? null : i)} />
      ))}
    </div>
  )
}

function ZoneRow({ zone, expanded, onClick }: { zone: ScoredZone; expanded: boolean; onClick: () => void }) {
  return (
    <div
      onClick={onClick}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') onClick() }}
      style={{
        padding: '10px 12px', marginBottom: '4px', borderRadius: '4px',
        cursor: 'pointer',
        backgroundColor: expanded ? 'var(--bg-tertiary)' : 'transparent',
        transition: 'background-color 0.15s',
      }}
      onMouseEnter={(e) => {
        if (!expanded) (e.currentTarget as HTMLDivElement).style.backgroundColor = 'var(--bg-hover)'
      }}
      onMouseLeave={(e) => {
        if (!expanded) (e.currentTarget as HTMLDivElement).style.backgroundColor = 'transparent'
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
        <span style={{
          fontWeight: 700, fontSize: '0.875rem', width: '24px',
          color: GRADE_COLORS[zone.grade],
          fontFamily: 'var(--font-mono)',
        }}>
          {zone.grade}
        </span>
        <span style={{ fontWeight: 600, fontFamily: 'var(--font-mono)', fontSize: '1rem', color: 'var(--text-primary)' }}>
          {zone.center_price.toFixed(2)}
        </span>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
          ({zone.method_count} methods)
        </span>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginLeft: 'auto', fontFamily: 'var(--font-mono)' }}>
          score {zone.score.toFixed(1)}
        </span>
      </div>
      {expanded && (
        <div style={{ marginTop: '8px', paddingLeft: '36px' }}>
          {zone.levels.map((l, j) => (
            <div key={j} style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', padding: '2px 0', fontFamily: 'var(--font-mono)' }}>
              {l.price.toFixed(2)}  {l.method.padEnd(18)}  {l.label.padEnd(8)}  {l.timeframe}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
