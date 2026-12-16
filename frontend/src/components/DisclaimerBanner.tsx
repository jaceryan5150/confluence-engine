export function DisclaimerBanner() {
  return (
    <div style={{
      padding: '4px 24px',
      backgroundColor: 'var(--bg-tertiary)',
      borderBottom: '1px solid var(--border)',
      fontSize: '0.65rem',
      fontFamily: 'var(--font-mono)',
      color: 'var(--text-dim)',
      opacity: 0.4,
      display: 'flex',
      alignItems: 'center',
      gap: '6px',
    }}>
      <span>&#9888;</span>
      Not trading advice — estimated data, verify with your broker before executing
    </div>
  )
}
