import { useEffect, useRef } from 'react'
import { useEngineStore } from '../store'

function drawPayoffDiagram(
  canvas: HTMLCanvasElement,
  payoffCurve: [number, number][],
  strikes: number[],
  bgColor: string,
) {
  const dpr = window.devicePixelRatio || 1
  const rect = canvas.getBoundingClientRect()
  canvas.width = rect.width * dpr
  canvas.height = rect.height * dpr

  const ctx = canvas.getContext('2d')
  if (!ctx || payoffCurve.length === 0) return

  ctx.scale(dpr, dpr)

  const W = rect.width
  const H = rect.height
  const PAD = { top: 16, right: 16, bottom: 32, left: 56 }

  const chartW = W - PAD.left - PAD.right
  const chartH = H - PAD.top - PAD.bottom

  // Background
  ctx.fillStyle = bgColor
  ctx.fillRect(0, 0, W, H)

  const prices = payoffCurve.map(([p]) => p)
  const pnls = payoffCurve.map(([, v]) => v)
  const minPrice = Math.min(...prices)
  const maxPrice = Math.max(...prices)
  const minPnl = Math.min(...pnls)
  const maxPnl = Math.max(...pnls)

  const priceRange = maxPrice - minPrice || 1
  const pnlRange = maxPnl - minPnl || 1

  const toX = (price: number) => PAD.left + ((price - minPrice) / priceRange) * chartW
  const toY = (pnl: number) => PAD.top + chartH - ((pnl - minPnl) / pnlRange) * chartH

  const zeroY = toY(0)

  // Zero line (dashed gray)
  ctx.save()
  ctx.setLineDash([4, 4])
  ctx.strokeStyle = '#64748b'
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(PAD.left, zeroY)
  ctx.lineTo(PAD.left + chartW, zeroY)
  ctx.stroke()
  ctx.restore()

  // Build P&L path
  ctx.beginPath()
  payoffCurve.forEach(([price, pnl], i) => {
    const x = toX(price)
    const y = toY(pnl)
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })

  // Amber fill above zero
  ctx.save()
  ctx.beginPath()
  payoffCurve.forEach(([price, pnl], i) => {
    const x = toX(price)
    const y = toY(pnl)
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })
  ctx.lineTo(toX(prices[prices.length - 1]), zeroY)
  ctx.lineTo(toX(prices[0]), zeroY)
  ctx.closePath()
  ctx.fillStyle = 'rgba(196, 154, 60, 0.12)'
  ctx.fill()
  ctx.restore()

  // Red fill below zero
  ctx.save()
  ctx.beginPath()
  payoffCurve.forEach(([price, pnl], i) => {
    const x = toX(price)
    const y = toY(pnl)
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })
  ctx.lineTo(toX(prices[prices.length - 1]), zeroY)
  ctx.lineTo(toX(prices[0]), zeroY)
  ctx.closePath()
  ctx.fillStyle = 'rgba(184, 64, 64, 0.12)'
  ctx.fill()
  ctx.restore()

  // Amber P&L curve
  ctx.beginPath()
  payoffCurve.forEach(([price, pnl], i) => {
    const x = toX(price)
    const y = toY(pnl)
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })
  ctx.strokeStyle = '#c49a3c'
  ctx.lineWidth = 2
  ctx.setLineDash([])
  ctx.stroke()

  // Strike labels on X axis
  ctx.fillStyle = '#8a8a8a'
  ctx.font = '10px "JetBrains Mono", monospace'
  ctx.textAlign = 'center'
  strikes.forEach((strike) => {
    const x = toX(strike)
    if (x < PAD.left || x > PAD.left + chartW) return
    ctx.fillText(strike.toFixed(0), x, H - PAD.bottom + 14)
    // Tick mark
    ctx.strokeStyle = '#4a4a4a'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(x, PAD.top + chartH)
    ctx.lineTo(x, PAD.top + chartH + 4)
    ctx.stroke()
  })

  // Y axis labels: max, 0, min
  ctx.fillStyle = '#8a8a8a'
  ctx.font = '10px "JetBrains Mono", monospace'
  ctx.textAlign = 'right'

  const yLabels: [number, string][] = [
    [maxPnl, `$${maxPnl.toFixed(0)}`],
    [0, '$0'],
    [minPnl, `$${minPnl.toFixed(0)}`],
  ]

  yLabels.forEach(([pnl, label]) => {
    const y = toY(pnl)
    ctx.fillText(label, PAD.left - 4, y + 4)
  })
}

export function StructurePanel() {
  const { structure, loading } = useEngineStore()
  const canvasRef = useRef<HTMLCanvasElement>(null)

  const bgColor = getComputedStyle(document.documentElement)
    .getPropertyValue('--bg-primary')
    .trim() || '#06080a'

  useEffect(() => {
    if (!canvasRef.current || !structure || structure.payoff_curve.length === 0) return

    const strikes = structure.legs.map((l) => l.strike)
    drawPayoffDiagram(canvasRef.current, structure.payoff_curve, strikes, bgColor)
  }, [structure, bgColor])

  if (loading && !structure) {
    return (
      <div style={{ padding: '16px', textAlign: 'center', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
        Loading structure...
      </div>
    )
  }

  if (!structure) {
    return (
      <div style={{ padding: '16px', textAlign: 'center', color: 'var(--text-dim)', fontFamily: 'var(--font-sans)' }}>
        No structure data available.
      </div>
    )
  }

  const breakevensStr = structure.breakevens.length > 0
    ? structure.breakevens.map((b) => b.toFixed(2)).join(', ')
    : 'N/A'

  const rrLabel = structure.risk_reward_ratio > 0
    ? `R:R 1:${structure.risk_reward_ratio.toFixed(2)}`
    : 'N/A'

  const popPct = structure.probability_of_profit > 0
    ? Math.round(structure.probability_of_profit * 100)
    : null

  const popColor = popPct === null
    ? 'var(--text-dim)'
    : popPct >= 60
      ? '#22c55e'
      : popPct >= 40
        ? '#f59e0b'
        : '#ef4444'

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{
        fontSize: '0.875rem',
        fontWeight: 600,
        color: 'var(--text-secondary)',
        marginBottom: '12px',
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
        fontFamily: 'var(--font-sans)',
      }}>
        Options Structure — {structure.structure}
      </h2>

      {/* P&L Payoff Canvas */}
      {structure.payoff_curve.length > 0 && (
        <div style={{
          marginBottom: '16px',
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          overflow: 'hidden',
          padding: '8px',
        }}>
          <canvas
            ref={canvasRef}
            style={{ width: '100%', height: '200px', display: 'block' }}
          />
        </div>
      )}

      {/* Summary Grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: '12px',
        marginBottom: '16px',
      }}>
        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
          borderLeft: '3px solid rgba(34, 197, 94, 0.5)',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Est. Max Profit
          </div>
          <div style={{ color: '#22c55e', fontWeight: 700, fontFamily: 'var(--font-mono)', fontSize: '1rem' }}>
            Est. ${(structure.max_profit * 100).toFixed(2)}
            <span style={{ fontWeight: 400, fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '4px', fontFamily: 'var(--font-sans)' }}>
              (per contract)
            </span>
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
          borderLeft: '3px solid rgba(184, 64, 64, 0.5)',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Est. Max Loss
          </div>
          <div style={{ color: '#ef4444', fontWeight: 700, fontFamily: 'var(--font-mono)', fontSize: '1rem' }}>
            Est. ${(structure.max_loss * 100).toFixed(2)}
            <span style={{ fontWeight: 400, fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '4px', fontFamily: 'var(--font-sans)' }}>
              (per contract)
            </span>
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Net Credit
          </div>
          <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
            Est. ${structure.net_credit.toFixed(2)}
            <span style={{ fontWeight: 400, fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '4px', fontFamily: 'var(--font-sans)' }}>
              /share
            </span>
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Breakevens
          </div>
          <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
            {breakevensStr}
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Risk / Reward
          </div>
          <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
            {rrLabel}
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Est. PoP
          </div>
          <div style={{ color: popColor, fontWeight: 700, fontFamily: 'var(--font-mono)', fontSize: '1rem' }}>
            {popPct !== null ? `Est. ${popPct}% PoP` : 'N/A'}
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Delta
          </div>
          <div style={{
            color: structure.total_delta > 0.01
              ? '#22c55e'
              : structure.total_delta < -0.01
                ? '#ef4444'
                : 'var(--text-secondary)',
            fontWeight: 600,
            fontFamily: 'var(--font-mono)',
          }}>
            {structure.total_delta > 0 ? '+' : ''}{structure.total_delta.toFixed(3)}
          </div>
        </div>

        <div style={{
          background: 'transparent',
          border: '1px solid var(--border)',
          borderRadius: '4px',
          padding: '10px 12px',
        }}>
          <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', marginBottom: '4px', fontFamily: 'var(--font-sans)' }}>
            Theta / Day
          </div>
          <div style={{
            color: structure.total_theta > 0 ? '#22c55e' : 'var(--text-secondary)',
            fontWeight: 600,
            fontFamily: 'var(--font-mono)',
          }}>
            {structure.total_theta >= 0 ? '+' : ''}${(structure.total_theta * 100).toFixed(2)}
            <span style={{ fontWeight: 400, fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '4px', fontFamily: 'var(--font-sans)' }}>
              /contract/day
            </span>
          </div>
        </div>
      </div>

      {/* Legs List */}
      <div>
        <div style={{
          fontSize: '0.65rem',
          fontWeight: 600,
          color: 'var(--text-secondary)',
          textTransform: 'uppercase',
          letterSpacing: '0.08em',
          marginBottom: '8px',
          fontFamily: 'var(--font-sans)',
        }}>
          Legs
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          {structure.legs.map((leg, i) => (
            <div
              key={i}
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                background: 'transparent',
                border: '1px solid var(--border)',
                borderRadius: '4px',
                padding: '8px 12px',
              }}
            >
              <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  color: 'var(--text-secondary)',
                  textTransform: 'uppercase',
                }}>
                  {leg.type}
                </span>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 600,
                  color: 'var(--text-primary)',
                }}>
                  {leg.strike.toFixed(2)}
                </span>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.7rem',
                  color: leg.delta > 0 ? '#22c55e' : leg.delta < 0 ? '#ef4444' : 'var(--text-dim)',
                }}>
                  {leg.delta > 0 ? '\u0394+' : '\u0394'}{leg.delta.toFixed(3)}
                </span>
              </div>
              <span style={{
                fontFamily: 'var(--font-mono)',
                fontWeight: 600,
                color: leg.premium >= 0 ? '#22c55e' : '#ef4444',
              }}>
                Est. ${leg.premium.toFixed(2)}
                <span style={{ fontWeight: 400, fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '4px', fontFamily: 'var(--font-sans)' }}>
                  /share
                </span>
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
