import { useEffect, useRef } from 'react'
import { createChart, CandlestickSeries, LineSeries, HistogramSeries } from 'lightweight-charts'
import { useEngineStore } from '../store'
import type { ScoredZone } from '../types'

/** Resolve a CSS custom property to its computed hex/rgb value. */
function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function zoneDirection(z: ScoredZone): 'support' | 'resistance' | 'neutral' {
  let s = 0, r = 0
  for (const lv of z.levels) {
    if (lv.direction === 'support') s++
    else if (lv.direction === 'resistance') r++
  }
  if (s > r) return 'support'
  if (r > s) return 'resistance'
  return 'neutral'
}

const DIR_COLORS = { support: '#2d8f5e', resistance: '#b84040', neutral: '#c49a3c' }
const DIR_LABELS = { support: 'S', resistance: 'R', neutral: '' }

export function ZoneChart() {
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const { zones, ohlcv, symbol } = useEngineStore()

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
      height: 500,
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

      // Overlay A-grade zones with 3+ methods, colored by S/R direction
      zones.forEach((z) => {
        if (z.grade !== 'A' || z.method_count < 3) return
        const dir = zoneDirection(z)
        candleSeries.createPriceLine({
          price: z.center_price,
          color: DIR_COLORS[dir],
          lineWidth: z.method_count >= 4 ? 2 : 1,
          lineStyle: z.method_count >= 4 ? 0 : 2,
          axisLabelVisible: true,
          title: `${DIR_LABELS[dir]} ${z.method_count}`,
        })
      })
    } else if (zones.length > 0) {
      const lineSeries = chart.addSeries(LineSeries, {
        color: 'transparent',
      })
      zones.forEach((z) => {
        if (z.grade !== 'A' || z.method_count < 3) return
        const dir = zoneDirection(z)
        lineSeries.createPriceLine({
          price: z.center_price,
          color: DIR_COLORS[dir],
          lineWidth: z.method_count >= 4 ? 2 : 1,
          lineStyle: z.method_count >= 4 ? 0 : 2,
          axisLabelVisible: true,
          title: `${DIR_LABELS[dir]} ${z.method_count}`,
        })
      })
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
  }, [zones, ohlcv, symbol])

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{
        fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)',
        marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em',
        fontFamily: 'var(--font-sans)',
      }}>
        Price Chart
      </h2>
      <div ref={chartContainerRef} style={{ borderRadius: '4px', overflow: 'hidden' }} />
      {zones.length === 0 && ohlcv.length === 0 && (
        <div style={{ textAlign: 'center', padding: '48px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
          Loading data...
        </div>
      )}
    </div>
  )
}
