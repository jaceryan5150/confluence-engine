import { useEngineStore } from '../store'
import { OverrideBadge } from './OverrideBadge'

type RangeStructureType = 'auto' | 'iron_condor' | 'calendar' | 'butterfly'

const STRUCTURE_TYPES: { value: RangeStructureType; label: string }[] = [
  { value: 'auto', label: 'Auto' },
  { value: 'iron_condor', label: 'Iron Condor' },
  { value: 'calendar', label: 'Calendar' },
  { value: 'butterfly', label: 'Butterfly' },
]

interface SliderProps {
  label: string
  value: number
  min: number
  max: number
  step: number
  onChange: (value: number) => void
  formatValue?: (value: number) => string
}

function Slider({ label, value, min, max, step, onChange, formatValue }: SliderProps) {
  const display = formatValue ? formatValue(value) : String(value)

  return (
    <div style={{ padding: '6px 0' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
        <span style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-sans)' }}>
          {label}
        </span>
        <span style={{ fontSize: '0.8125rem', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)', minWidth: '40px', textAlign: 'right' }}>
          {display}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{ width: '100%', cursor: 'pointer', accentColor: 'var(--accent)' }}
      />
    </div>
  )
}

export function TuningPanel() {
  const {
    mode,
    methods,
    overrides,
    setOverride,
    rangeLookback,
    setRangeLookback,
    rangeDte,
    setRangeDte,
    rangeWingWidth,
    setRangeWingWidth,
    rangeStrikeOffset,
    setRangeStrikeOffset,
    rangeStructureType,
    setRangeStructureType,
  } = useEngineStore()

  return (
    <div style={{ padding: '16px' }}>
      <div style={{
        borderTop: '1px solid var(--border-accent)',
        paddingTop: '12px',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px',
      }}>
        <h2 style={{
          fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)',
          textTransform: 'uppercase', letterSpacing: '0.05em', margin: 0,
          fontFamily: 'var(--font-sans)',
        }}>
          Tuning
        </h2>
        <OverrideBadge />
      </div>

      {mode === 'confluence' && (
        <div>
          {methods.length === 0 ? (
            <p style={{ fontSize: '0.8125rem', color: 'var(--text-dim)', margin: 0, fontFamily: 'var(--font-sans)' }}>
              No methods loaded
            </p>
          ) : (
            methods.map((m) => {
              const overrideValue = overrides[m.name]
              const currentValue = overrideValue != null ? overrideValue : m.weight

              return (
                <Slider
                  key={m.name}
                  label={m.name.replace(/_/g, ' ')}
                  value={currentValue}
                  min={0}
                  max={2}
                  step={0.1}
                  onChange={(val) => setOverride(m.name, val)}
                  formatValue={(v) => v.toFixed(1)}
                />
              )
            })
          )}
        </div>
      )}

      {mode === 'range' && (
        <div>
          <Slider
            label="Lookback (days)"
            value={rangeLookback}
            min={5}
            max={90}
            step={5}
            onChange={setRangeLookback}
          />
          <Slider
            label="DTE"
            value={rangeDte}
            min={0}
            max={60}
            step={1}
            onChange={setRangeDte}
          />
          {rangeLookback === rangeDte && (
            <div style={{ marginTop: '-4px', marginBottom: '4px', fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
              (lookback auto-linked)
            </div>
          )}
          <Slider
            label="Wing Width"
            value={rangeWingWidth}
            min={1}
            max={50}
            step={1}
            onChange={setRangeWingWidth}
          />
          <Slider
            label="Strike Offset"
            value={rangeStrikeOffset}
            min={0}
            max={20}
            step={0.5}
            onChange={setRangeStrikeOffset}
            formatValue={(v) => v.toFixed(1)}
          />

          <div style={{ marginTop: '12px' }}>
            <span style={{
              fontSize: '0.8125rem', color: 'var(--text-secondary)',
              display: 'block', marginBottom: '8px',
              fontFamily: 'var(--font-sans)',
            }}>
              Structure Type
            </span>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
              {STRUCTURE_TYPES.map(({ value, label }) => (
                <button
                  key={value}
                  onClick={() => setRangeStructureType(value)}
                  style={{
                    padding: '4px 10px',
                    border: 'none',
                    borderRadius: 0,
                    borderBottom: rangeStructureType === value ? '2px solid var(--accent)' : '2px solid transparent',
                    cursor: 'pointer', fontWeight: 600, fontSize: '0.8125rem',
                    backgroundColor: 'transparent',
                    color: rangeStructureType === value ? 'var(--accent)' : 'var(--text-secondary)',
                    transition: 'color 0.2s, border-color 0.2s',
                    fontFamily: 'var(--font-sans)',
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
