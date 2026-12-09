export default function LoadingScreen() {
  return (
    <div className="loading-screen" role="status" aria-live="polite">
      <span className="loading-spinner" aria-hidden="true" />
      <p>Se încarcă evenimentele…</p>
    </div>
  )
}
