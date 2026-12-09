import { useState } from 'react'
import { RefreshIcon } from './Icons.jsx'

// A rare action, so a quiet text button beside the count rather than a button in the top bar. It keeps
// its big moment (Exaggeration, Anticipation): the icon winds back, then spins past a full turn.
export default function RefreshButton({ onRefresh, loading = false }) {
  const [spinning, setSpinning] = useState(false)
  return (
    <button
      type="button"
      className={`text-btn btn--refresh${spinning ? ' is-spinning' : ''}${loading ? ' is-loading' : ''}`}
      disabled={loading}
      onClick={() => { setSpinning(true); onRefresh() }}
      onAnimationEnd={(event) => { if (event.animationName === 'refresh-windup') setSpinning(false) }}
    >
      <RefreshIcon />
      <span>{loading ? 'Se încarcă…' : 'Actualizează'}</span>
    </button>
  )
}
