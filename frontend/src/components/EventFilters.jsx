import { useEffect, useId, useState } from 'react'
import { SEARCH_MAX_LENGTH, hasFilters, toggleCategory } from '../utils/eventFilters.js'
import { SearchIcon } from './Icons.jsx'

const WHEN_CHIPS = [
  [null, 'Oricând'],
  ['today', 'Azi'],
  ['weekend', 'Weekend'],
]

function Chip({ pressed, onClick, children, ...rest }) {
  return (
    <button type="button" className="chip" aria-pressed={pressed} onClick={onClick} {...rest}>
      {children}
    </button>
  )
}

/*
  Search and filters over the list (FE-02): a search box, when (any time, today, this weekend or a
  date range), free only, and the categories (any of the picked ones). Hick's law: one row for when,
  one for what; the picked chips turn ink, never red, so red still marks only the main action.
  `onChange(patch)` writes the URL; the list follows it.
*/
export default function EventFilters({ categories, filters, onChange, onClear }) {
  const id = useId()
  // The search box types freely and writes the URL once the typing pauses (300ms).
  const [draft, setDraft] = useState(filters.q)
  const [seenQ, setSeenQ] = useState(filters.q)
  if (filters.q !== seenQ) {
    // the URL changed under the box (cleared, back button): the box follows it
    setSeenQ(filters.q)
    setDraft(filters.q)
  }
  useEffect(() => {
    if (draft.trim() === filters.q) return undefined
    const timer = setTimeout(() => onChange({ q: draft.trim() }), 300)
    return () => clearTimeout(timer)
  }, [draft, filters.q, onChange])

  const hasRange = Boolean(filters.dateFrom || filters.dateTo)
  const [rangeOpen, setRangeOpen] = useState(hasRange)
  const showRange = rangeOpen || hasRange
  const active = hasFilters(filters)

  return (
    <form className="filters" role="search" aria-label="Caută și filtrează evenimentele" onSubmit={(event) => {
      event.preventDefault()
      if (draft.trim() !== filters.q) onChange({ q: draft.trim() })
    }}>
      <div className="filters__search">
        <SearchIcon />
        <label className="sr-only" htmlFor="event-search">Caută evenimente</label>
        <input
          id="event-search"
          type="search"
          enterKeyHint="search"
          autoComplete="off"
          maxLength={SEARCH_MAX_LENGTH}
          placeholder="Caută un eveniment sau un loc"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
        />
      </div>

      <div className="filters__row" role="group" aria-label="Când">
        {WHEN_CHIPS.map(([value, label]) => (
          <Chip key={label} pressed={value ? filters.when === value : !filters.when && !showRange}
            onClick={() => { setRangeOpen(false); onChange({ when: value, dateFrom: null, dateTo: null }) }}>
            {label}
          </Chip>
        ))}
        <Chip pressed={showRange} aria-expanded={showRange} aria-controls={`${id}-range`}
          onClick={() => {
            if (showRange) { setRangeOpen(false); onChange({ dateFrom: null, dateTo: null }) }
            else { setRangeOpen(true); onChange({ when: null }) }
          }}>
          Alege perioada
        </Chip>
        <span className="filters__sep" aria-hidden="true" />
        <Chip pressed={filters.free} onClick={() => onChange({ free: !filters.free })}>Gratuit</Chip>
      </div>

      {showRange && (
        <div className="filters__range" id={`${id}-range`}>
          <label>
            <span>De la</span>
            <input type="date" value={filters.dateFrom ?? ''} max={filters.dateTo ?? undefined}
              onChange={(event) => onChange({ when: null, dateFrom: event.target.value || null })} />
          </label>
          <label>
            <span>Până la</span>
            <input type="date" value={filters.dateTo ?? ''} min={filters.dateFrom ?? undefined}
              onChange={(event) => onChange({ when: null, dateTo: event.target.value || null })} />
          </label>
        </div>
      )}

      {categories.length > 0 && (
        <div className="filters__row filters__row--scroll" role="group" aria-label="Categorii">
          {categories.map((category) => (
            <Chip key={category.slug} pressed={filters.category.includes(category.slug)}
              onClick={() => onChange({ category: toggleCategory(filters, category.slug) })}>
              {category.name}
            </Chip>
          ))}
        </div>
      )}

      {active && (
        <button type="button" className="text-btn filters__clear" onClick={() => { setRangeOpen(false); onClear() }}>
          Șterge filtrele
        </button>
      )}
    </form>
  )
}
