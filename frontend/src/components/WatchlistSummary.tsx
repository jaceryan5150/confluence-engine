import { useState } from 'react'
import { useEngineStore } from '../store'

function scoreColor(score: number): string {
  if (score >= 70) return '#22c55e'
  if (score >= 40) return '#eab308'
  return '#ef4444'
}

function ChevronIcon({ expanded }: { expanded: boolean }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      style={{
        transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
        transition: 'transform 0.2s ease',
        flexShrink: 0,
      }}
    >
      <path
        d="M4 6l4 4 4-4"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function WatchlistSummary() {
  const [expanded, setExpanded] = useState(true)
  const { rangeSummary, setSymbol, setMode } = useEngineStore()

  const handleRowClick = (symbol: string) => {
    setSymbol(symbol)
    setMode('range')
  }

  return (
    <div style={{
      margin: '0 16px 16px',
      border: '1px solid var(--border)',
      borderRadius: '4px',
      overflow: 'hidden',
    }}>
      {/* Collapsible header */}
      <button
        onClick={() => setExpanded((prev) => !prev)}
        style={{
          width: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '10px 14px',
          background: 'var(--bg-secondary)',
          border: 'none',
          borderBottom: expanded ? '1px solid var(--border)' : 'none',
          cursor: 'pointer',
          color: 'var(--text-secondary)',
          fontSize: '0.6rem',
          fontWeight: 600,
          fontFamily: 'var(--font-sans)',
          textTransform: 'uppercase',
          letterSpacing: '0.08em',
        }}
      >
        <span>Watchlist — Range Scores</span>
        <ChevronIcon expanded={expanded} />
      </button>

      {/* Table */}
      {expanded && (
        <div style={{ overflowX: 'auto' }}>
          {rangeSummary.length === 0 ? (
            <div style={{
              padding: '20px',
              textAlign: 'center',
              color: 'var(--text-dim)',
              fontSize: '0.8rem',
              fontFamily: 'var(--font-mono)',
            }}>
              Loading watchlist data...
            </div>
          ) : (
            <table style={{
              width: '100%',
              borderCollapse: 'collapse',
              fontSize: '0.8rem',
            }}>
              <thead>
                <tr style={{ background: 'var(--bg-secondary)' }}>
                  {['Symbol', 'Price', 'Score', 'Range %', 'Structure', 'Days'].map((col) => (
                    <th
                      key={col}
                      style={{
                        padding: '6px 10px',
                        textAlign: col === 'Symbol' ? 'left' : 'right',
                        color: 'var(--text-dim)',
                        fontWeight: 600,
                        fontSize: '0.6rem',
                        fontFamily: 'var(--font-sans)',
                        textTransform: 'uppercase',
                        letterSpacing: '0.08em',
                        whiteSpace: 'nowrap',
                        borderBottom: '1px solid var(--border)',
                      }}
                    >
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rangeSummary.map((item, idx) => (
                  <tr
                    key={item.symbol}
                    onClick={() => handleRowClick(item.symbol)}
                    style={{
                      background: idx % 2 === 0 ? 'var(--bg-primary)' : 'var(--bg-secondary)',
                      cursor: 'pointer',
                      transition: 'background 0.15s ease',
                    }}
                    onMouseEnter={(e) => {
                      (e.currentTarget as HTMLTableRowElement).style.background = 'var(--bg-hover)'
                    }}
                    onMouseLeave={(e) => {
                      (e.currentTarget as HTMLTableRowElement).style.background =
                        idx % 2 === 0 ? 'var(--bg-primary)' : 'var(--bg-secondary)'
                    }}
                  >
                    {/* Symbol */}
                    <td style={{ padding: '7px 10px', whiteSpace: 'nowrap' }}>
                      <span style={{ color: 'var(--text-primary)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
                        {item.symbol}
                      </span>
                      {item.name !== item.symbol && (
                        <span style={{ color: 'var(--text-dim)', marginLeft: '6px', fontSize: '0.72rem', fontFamily: 'var(--font-sans)' }}>
                          {item.name}
                        </span>
                      )}
                    </td>

                    {/* Price */}
                    <td style={{ padding: '7px 10px', textAlign: 'right', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
                      {item.current_price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </td>

                    {/* Range Score — color-coded */}
                    <td style={{ padding: '7px 10px', textAlign: 'right' }}>
                      <span style={{
                        color: scoreColor(item.range_score),
                        fontWeight: 700,
                        fontFamily: 'var(--font-mono)',
                      }}>
                        {item.range_score.toFixed(0)}
                      </span>
                    </td>

                    {/* Range % */}
                    <td style={{ padding: '7px 10px', textAlign: 'right', fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>
                      {(item.range_pct * 100).toFixed(2)}%
                    </td>

                    {/* Suggested structure */}
                    <td style={{ padding: '7px 10px', textAlign: 'right', color: 'var(--accent)', whiteSpace: 'nowrap', fontFamily: 'var(--font-mono)' }}>
                      {item.suggested_structure}
                    </td>

                    {/* Days in range */}
                    <td style={{ padding: '7px 10px', textAlign: 'right', fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>
                      {item.days_in_range}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}
