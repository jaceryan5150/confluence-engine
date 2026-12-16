import { useEngineStore } from '../store'

export function MethodWeights() {
  const { methods } = useEngineStore()

  if (methods.length === 0) return null

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Method Weights
      </h2>
      {methods.map((m) => (
        <div key={m.name} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '4px 0' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: 'var(--accent)' }} />
          <span style={{ fontSize: '0.8125rem', color: 'var(--text-primary)', flex: 1 }}>
            {m.name.replace(/_/g, ' ')}
          </span>
          <span style={{ fontSize: '0.8125rem', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>
            {m.effective_weight != null ? (
              <>
                <span style={{ color: 'var(--text-dim)', textDecoration: 'line-through', marginRight: '4px' }}>
                  {m.weight.toFixed(1)}
                </span>
                {m.effective_weight.toFixed(1)}
              </>
            ) : (
              m.weight.toFixed(1)
            )}
          </span>
        </div>
      ))}
    </div>
  )
}
