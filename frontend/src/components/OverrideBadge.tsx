import { useEngineStore } from '../store'

export function OverrideBadge() {
  const { overrides, resetOverrides } = useEngineStore()
  const count = Object.keys(overrides).length

  if (count === 0) return null

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
      <span style={{
        padding: '2px 8px', borderRadius: '4px',
        fontSize: '0.75rem', fontWeight: 600,
        fontFamily: 'var(--font-mono)',
        backgroundColor: 'var(--accent)', color: '#000',
      }}>
        {count} override{count > 1 ? 's' : ''}
      </span>
      <button
        onClick={resetOverrides}
        aria-label="Reset all overrides"
        style={{
          padding: '2px 8px', borderRadius: '4px', border: 'none',
          fontSize: '0.7rem', cursor: 'pointer',
          fontFamily: 'var(--font-sans)',
          backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-dim)',
        }}
      >
        Reset
      </button>
    </div>
  )
}
