import { useEffect } from 'react'
import { Header } from './components/Header'
import { ZoneChart } from './components/ZoneChart'
import { ZoneTable } from './components/ZoneTable'
import { RangeChart } from './components/RangeChart'
import { WatchlistSummary } from './components/WatchlistSummary'
import { StructurePanel } from './components/StructurePanel'
import { TuningPanel } from './components/TuningPanel'
import { DisclaimerBanner } from './components/DisclaimerBanner'
import { useEngineStore } from './store'
import './App.css'

function initTheme() {
  const saved = localStorage.getItem('confluence-theme')
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
  const theme = saved || (prefersDark ? 'dark' : 'light')
  document.documentElement.setAttribute('data-theme', theme)
}
initTheme()

export default function App() {
  const { mode, loadZones, loadMethods, loadOHLCV, loadSymbols, initOverrides, error } = useEngineStore()

  useEffect(() => {
    initOverrides()
    loadSymbols()
    loadMethods()
    loadOHLCV()
    loadZones()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div style={{ minHeight: '100vh', backgroundColor: 'var(--bg-primary)' }}>
      <Header />
      <DisclaimerBanner />
      {error && (
        <div style={{ padding: '12px 24px', backgroundColor: '#7f1d1d', color: '#fca5a5', fontSize: '0.875rem' }}>
          {error}
        </div>
      )}
      <div className="dashboard-grid">
        <div className="dashboard-main">
          {mode === 'confluence' ? (
            <ZoneChart />
          ) : (
            <>
              <WatchlistSummary />
              <RangeChart />
            </>
          )}
        </div>
        <div className="dashboard-sidebar">
          {mode === 'confluence' ? (
            <ZoneTable />
          ) : (
            <StructurePanel />
          )}
          <div style={{ borderTop: '1px solid var(--border)', flex: 1 }}>
            <TuningPanel />
          </div>
        </div>
      </div>
    </div>
  )
}
