import { useEffect, useRef } from 'react'
import { createChart, CandlestickSeries, HistogramSeries } from 'lightweight-charts'
import { useEngineStore } from '../store'

/** Resolve a CSS custom property to its computed hex/rgb value. */
function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function scoreColor(score: number): string {
  if (score >= 70) return '#22c55e'
  if (score >= 40) return '#eab308'
  return '#ef4444'
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div>
      <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase', fontFamily: 'var(--font-sans)' }}>{label}</div>
      <div style={{ color: color ?? 'var(--text-primary)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>{value}</div>
    </div>
  )
}

export function RangeChart() {
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const { ohlcv, rangeAnalysis, symbol } = useEngineStore()

  useEffect(() => {
    if (!chartContainerRef.current) return

    const bgPrimary = cssVar('--bg-primary') || '#06080a'
    const textSecondary = cssVar('--text-secondary') || '#8a8a8a'
    const borderColor = cssVar('--border') || 'rgba(255,255,255,0.06)'

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { color: bgPrimary },
        textColor: textSecondary,
      },
      grid: {
        vertLines: { color: borderColor },
        horzLines: { color: borderColor },
      },
      rightPriceScale: {
        borderColor: borderColor,
      },
      timeScale: {
        borderColor: borderColor,
      },
      width: chartContainerRef.current.clientWidth,
      height: 400,
      crosshair: { mode: 0 },
    })

    if (ohlcv.length > 0) {
      const candleSeries = chart.addSeries(CandlestickSeries, {
        upColor: '#2d8f5e',
        downColor: '#b84040',
        borderUpColor: '#2d8f5e',
        borderDownColor: '#b84040',
        wickUpColor: '#2d8f5e',
        wickDownColor: '#b84040',
      })
      candleSeries.setData(ohlcv)

      // Volume bars
      const volumeSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      })
      chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
      })
      volumeSeries.setData(
        ohlcv.map((bar) => ({
          time: bar.time,
          value: bar.volume,
          color: bar.close >= bar.open ? 'rgba(45,143,94,0.3)' : 'rgba(184,64,64,0.3)',
        }))
      )

      if (rangeAnalysis) {
        // Resistance — muted red dashed at range_high
        candleSeries.createPriceLine({
          price: rangeAnalysis.range_high,
          color: '#b84040',
          lineWidth: 1,
          lineStyle: 2, // dashed
          axisLabelVisible: true,
          title: `R ${rangeAnalysis.range_high.toFixed(2)}`,
        })

        // Support — muted green dashed at range_low
        candleSeries.createPriceLine({
          price: rangeAnalysis.range_low,
          color: '#2d8f5e',
          lineWidth: 1,
          lineStyle: 2, // dashed
          axisLabelVisible: true,
          title: `S ${rangeAnalysis.range_low.toFixed(2)}`,
        })

        // Gravity center — amber solid
        candleSeries.createPriceLine({
          price: rangeAnalysis.gravity_center,
          color: '#c49a3c',
          lineWidth: 2,
          lineStyle: 0, // solid
          axisLabelVisible: true,
          title: 'Center',
        })
      }
    }

    chart.timeScale().fitContent()

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth })
      }
    }
    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      chart.remove()
    }
  }, [ohlcv, rangeAnalysis, symbol])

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
        Range Chart
      </h2>

      {rangeAnalysis?.earnings_warning && (
        <div style={{
          padding: '8px 12px', marginBottom: '8px', borderRadius: '4px',
          backgroundColor: 'transparent',
          border: '1px solid rgba(196, 154, 60, 0.3)',
          color: '#c49a3c', fontSize: '0.8125rem',
          fontWeight: 600, display: 'flex', alignItems: 'center', gap: '6px',
          fontFamily: 'var(--font-mono)',
        }}>
          <span>&#9888;</span>
          {rangeAnalysis.earnings_warning}
        </div>
      )}

      {rangeAnalysis && (
        <div style={{
          display: 'flex',
          gap: '24px',
          marginBottom: '12px',
          padding: '10px 14px',
          background: 'var(--bg-secondary)',
          borderRadius: '4px',
          flexWrap: 'wrap',
        }}>
          <Stat
            label="Range Score"
            value={rangeAnalysis.range_score.toFixed(0)}
            color={scoreColor(rangeAnalysis.range_score)}
          />
          <Stat
            label="Range %"
            value={`${(rangeAnalysis.range_pct * 100).toFixed(2)}%`}
          />
          <Stat
            label="ATR %"
            value={`${(rangeAnalysis.atr_pct * 100).toFixed(2)}%`}
          />
          <Stat
            label="Reversion %"
            value={`${(rangeAnalysis.mean_reversion * 100).toFixed(1)}%`}
          />
          <Stat
            label="Days"
            value={rangeAnalysis.days_in_range.toString()}
          />
          <Stat
            label="Structure"
            value={rangeAnalysis.suggested_structure}
            color="var(--accent)"
          />
        </div>
      )}

      <div ref={chartContainerRef} style={{ borderRadius: '4px', overflow: 'hidden' }} />

      {!rangeAnalysis && ohlcv.length === 0 && (
        <div style={{ textAlign: 'center', padding: '48px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
          Loading range data...
        </div>
      )}
    </div>
  )
}
