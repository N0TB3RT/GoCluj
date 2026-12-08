import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { formatEventDateRange } from '../utils/eventDate.js'

// The kit's moment loader is a plain ES module served from /public (unchanged tasteskill files). The
// URL is built at run time so Vite leaves the import to the browser instead of bundling it.
const momentsUrl = () => new URL('/assets/moments/moments.js', window.location.origin).href

// Mounts the dealt moment (line-carries-colour) on the section once React has drawn it, and takes it
// down when the section really leaves the page (StrictMode's practice unmount keeps the node, so the
// moment stays).
function useMoment(ref) {
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    let cancelled = false
    import(/* @vite-ignore */ momentsUrl())
      .then((moments) => { if (!cancelled) return moments.mount(el) })
      .catch(() => { el.classList.add('mo-safe', 'is-done') })
    return () => {
      if (el.isConnected) return
      cancelled = true
      Promise.resolve(el.__momentP).then((api) => api?.destroy?.()).catch(() => {})
    }
  }, [ref])
}

const EDGES = [['iabilet', 'hub'], ['livetickets', 'hub'], ['hub', 'list'], ['list', 'ticket']]

// The edge as a curve (Arcs): out of one box, into the next, never a straight ruler line.
function edgePath(from, to, across) {
  if (across) {
    const x1 = from.right, y1 = from.top + from.height / 2
    const x2 = to.left, y2 = to.top + to.height / 2
    const k = (x2 - x1) * 0.55
    return `M${x1},${y1} C${x1 + k},${y1} ${x2 - k},${y2} ${x2},${y2}`
  }
  const x1 = from.left + from.width / 2, y1 = from.bottom
  const x2 = to.left + to.width / 2, y2 = to.top
  const k = (y2 - y1) * 0.55
  return `M${x1},${y1} C${x1},${y1 + k} ${x2},${y2 - k} ${x2},${y2}`
}

function FlowDiagram({ event }) {
  const facts = {
    date: (event && formatEventDateRange(event.startAt, event.endAt)) || 'din pagina sursei',
    venue: event?.venueName || 'din pagina sursei',
    price: event?.price || 'din pagina sursei',
  }
  const boxRef = useRef(null)
  const svgRef = useRef(null)
  const [paths, setPaths] = useState([])
  const [paused, setPaused] = useState(false)
  const [still, setStill] = useState(false)

  useLayoutEffect(() => {
    const box = boxRef.current
    if (!box) return undefined
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
    const nodes = Object.fromEntries([...box.querySelectorAll('[data-node]')].map((el) => [el.dataset.node, el]))
    function measure() {
      const origin = box.getBoundingClientRect()
      const rect = (id) => {
        const r = nodes[id].getBoundingClientRect()
        return { left: r.left - origin.left, right: r.right - origin.left, top: r.top - origin.top, bottom: r.bottom - origin.top, width: r.width, height: r.height }
      }
      const across = window.matchMedia('(min-width: 1024px)').matches
      setPaths(EDGES.map(([a, b]) => edgePath(rect(a), rect(b), across)))
      setStill(reduced.matches)
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(box)
    Object.values(nodes).forEach((el) => observer.observe(el))
    reduced.addEventListener('change', measure)
    return () => { observer.disconnect(); reduced.removeEventListener('change', measure) }
  }, [])

  function togglePause() {
    const svg = svgRef.current
    if (!svg) return
    if (paused) svg.unpauseAnimations()
    else svg.pauseAnimations()
    setPaused(!paused)
  }

  return (
    <figure className="flow" data-moment-block>
      <div className="flow__grid" ref={boxRef}>
        <svg ref={svgRef} className="flow__lines" aria-hidden="true">
          {paths.map((d, i) => <path key={`l${i}`} d={d} />)}
          {!still && paths.map((d, i) => (
            <circle key={`p${i}-${d}`} r="4" className="flow__pulse">
              {/* one cycle every 3.2s; the two sources fire first, then the pulse runs on down the chain */}
              <animateMotion dur="3.2s" repeatCount="indefinite" path={d} begin={`${[0, 0.25, 0.9, 1.7][i]}s`} keyPoints="0;1;1" keyTimes="0;0.38;1" calcMode="linear" />
            </circle>
          ))}
        </svg>
        <div className="flow__sources">
          <div className="flow__node" data-node="iabilet"><span className="flow__label">Sursă</span><strong>iaBilet</strong></div>
          <div className="flow__node" data-node="livetickets"><span className="flow__label">Sursă</span><strong>LiveTickets</strong></div>
        </div>
        <div className="flow__node flow__node--hub" data-node="hub">
          <img src="/images/gocluj-white.svg" alt="GoCluj" width="120" height="32" />
          <ul>
            <li>Păstrează doar Cluj-Napoca</li>
            <li>Ordonează după dată</li>
          </ul>
        </div>
        <div className="flow__node" data-node="list">
          <span className="flow__label">Lista ta</span>
          {/* the first real event in the list, so the diagram shows what the list holds */}
          <ul className="flow__facts">
            <li><span>Data</span><span>{facts.date}</span></li>
            <li><span>Locul</span><span>{facts.venue}</span></li>
            <li><span>Prețul</span><span>{facts.price}</span></li>
          </ul>
        </div>
        <div className="flow__node flow__node--end" data-node="ticket">
          <span className="flow__label">Biletul</span>
          <strong>pe <span className="nowrap">site-ul</span> sursei <span aria-hidden="true">↗</span></strong>
        </div>
      </div>
      {!still && (
        <button type="button" className="pause-disc" onClick={togglePause} aria-pressed={paused} aria-label={paused ? 'Pornește animația diagramei' : 'Oprește animația diagramei'}>
          {paused
            ? <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M4 2.5v9l7.5-4.5z" fill="currentColor" /></svg>
            : <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M4 2.5h2v9H4zM8 2.5h2v9H8z" fill="currentColor" /></svg>}
        </button>
      )}
    </figure>
  )
}

export default function SourcesSection({ sampleEvent = null }) {
  const ref = useRef(null)
  useMoment(ref)
  return (
    <section
      id="surse"
      ref={ref}
      className="section section--sources ground-inverse"
      data-moment="line-carries-colour"
      data-moment-opts='{"from": "base"}'
      aria-labelledby="surse-titlu"
    >
      <div className="wrap">
        <h2 id="surse-titlu" className="section__title">De unde vin evenimentele</h2>
        <p className="section__lead">
          GoCluj citește paginile iaBilet și LiveTickets, păstrează evenimentele din Cluj-Napoca și le
          pune <span className="nowrap">într-o</span> listă, după dată. Biletul îl cumperi tot de pe <span className="nowrap">site-ul sursei</span>.
        </p>
        <FlowDiagram event={sampleEvent} />
        <p className="section__note">Prețul și ora pot să se schimbe la organizator. Verifică pagina sursei înainte să cumperi.</p>
      </div>
    </section>
  )
}
