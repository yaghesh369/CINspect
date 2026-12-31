import { useEffect, useId, useMemo, useState } from 'react'

const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000')
  .replace(/\/+$/, '')
const MAX_LINES = 5000
const PAGE_SIZE = 50
const SAMPLE_CIN = 'U12345DL2024PLC123456'
const EXAMPLE_TEXT = [
  SAMPLE_CIN,
  'ABC-1234',
  'L12345DL2024PTC123456',
].join('\n')
const CIN_SEGMENTS = [
  { label: 'Listing status', start: 1, end: 1, value: 'U' },
  { label: 'Industry code', start: 2, end: 6, value: '12345' },
  { label: 'State / RoC code', start: 7, end: 8, value: 'DL' },
  { label: 'Incorporation year', start: 9, end: 12, value: '2024' },
  { label: 'Company type', start: 13, end: 15, value: 'PLC' },
  { label: 'Registration number', start: 16, end: 21, value: '123456' },
]

function countInputLines(text) {
  const normalized = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
  const withoutTrailingNewlines = normalized.replace(/\n+$/, '')
  if (!withoutTrailingNewlines.trim()) return 0
  return withoutTrailingNewlines.split('\n').length
}

function shortened(value, limit = 100) {
  if (value.length <= limit) return value
  return `${value.slice(0, limit)}... (${value.length} characters total)`
}

function StatusIcon({ status }) {
  if (status === 'valid') {
    return (
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <circle cx="10" cy="10" r="8" />
        <path d="m6 10 2.5 2.5L14 7" />
      </svg>
    )
  }
  if (status === 'warning') {
    return (
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <path d="M10 2 19 18H1L10 2Z" />
        <path d="M10 7v5m0 2v.2" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <circle cx="10" cy="10" r="8" />
      <path d="m7 7 6 6m0-6-6 6" />
    </svg>
  )
}

function StatusBadge({ status }) {
  const label = status === 'valid' ? 'Valid' : status === 'warning' ? 'Warning' : 'Invalid'
  return (
    <span className={`status-badge status-${status}`}>
      <StatusIcon status={status} />
      <span>{label}</span>
    </span>
  )
}

function hasIssueAt(errors, position) {
  return errors.some(
    (issue) => issue.start !== null && issue.start <= position && issue.end >= position,
  )
}

function CinAnatomy({ value, errors }) {
  const segments = CIN_SEGMENTS.map((segment) => ({
    ...segment,
    text: value.slice(segment.start - 1, segment.end),
  }))
  const extraCharacters = value.slice(21)

  return (
    <div className="result-anatomy">
      <div className="anatomy-strip" role="group" aria-label="CIN segments">
        {segments.map((segment) => (
          <div className="anatomy-segment" key={segment.label}>
            <span className="anatomy-segment-value">
              {segment.text
                ? Array.from(segment.text).map((character, index) => {
                    const position = segment.start + index
                    return (
                      <span
                        className={hasIssueAt(errors, position) ? 'wrong-character' : ''}
                        key={`${position}-${character}`}
                      >
                        {character}
                      </span>
                    )
                  })
                : <span className="missing-character">-</span>}
            </span>
          </div>
        ))}
      </div>
      <div className="anatomy-labels" aria-hidden="true">
        {segments.map((segment) => (
          <span key={segment.label}>{segment.label}</span>
        ))}
      </div>
      {extraCharacters && (
        <p className="extra-characters">
          Extra characters after position 21: <code>{shortened(extraCharacters, 40)}</code>
        </p>
      )}
    </div>
  )
}

function IssueList({ result }) {
  const issues = [
    ...result.errors.map((issue) => ({ ...issue, kind: 'Error' })),
    ...result.warnings.map((issue) => ({ ...issue, kind: 'Warning' })),
  ]

  if (issues.length === 0) return null

  return (
    <ul className="issue-list">
      {issues.map((issue, index) => (
        <li className={`issue-item issue-${issue.kind.toLowerCase()}`} key={`${issue.code}-${index}`}>
          <span className="issue-kind">{issue.kind}</span>
          <span className="issue-copy">
            <span>{issue.message}</span>
            {issue.start !== null && (
              <span className="issue-position">
                Characters {issue.start}
                {issue.end !== issue.start ? `-${issue.end}` : ''}
              </span>
            )}
            {issue.suggestion && <span className="issue-suggestion">{issue.suggestion}</span>}
          </span>
        </li>
      ))}
    </ul>
  )
}

function FeedbackForm({ identifier }) {
  const formId = useId()
  const [isOpen, setIsOpen] = useState(false)
  const [identifierValue, setIdentifierValue] = useState(identifier)
  const [message, setMessage] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  async function submitFeedback(event) {
    event.preventDefault()
    if (isSaving || !message.trim()) return

    setError('')
    setIsSaving(true)
    try {
      const response = await fetch(`${API_URL}/api/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identifier: identifierValue, message }),
      })
      const responseBody = await response.json()

      if (!response.ok) {
        if (responseBody?.error?.code === 'STORAGE_UNAVAILABLE') {
          throw new Error("Feedback can't be saved right now.")
        }
        throw new Error(responseBody?.error?.message || "Feedback can't be saved right now.")
      }

      setSaved(true)
    } catch (requestError) {
      setError(
        requestError instanceof TypeError
          ? "Feedback can't be saved right now."
          : requestError.message,
      )
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="result-feedback">
      {saved ? (
        <p className="feedback-success" role="status">Feedback sent.</p>
      ) : (
        <>
          {!isOpen && (
            <button
              className="feedback-open button button-quiet"
              type="button"
              onClick={() => setIsOpen(true)}
            >
              This looks wrong
            </button>
          )}
          {isOpen && (
            <form className="feedback-form" onSubmit={submitFeedback}>
              <p>This identifier and your message will be saved.</p>
              <label htmlFor={`${formId}-identifier`}>Identifier</label>
              <input
                id={`${formId}-identifier`}
                type="text"
                value={identifierValue}
                onChange={(event) => setIdentifierValue(event.target.value)}
              />
              <label htmlFor={`${formId}-message`}>Message</label>
              <textarea
                id={`${formId}-message`}
                value={message}
                maxLength={1000}
                onChange={(event) => setMessage(event.target.value)}
                rows={3}
              />
              <p className="feedback-counter">{message.length} / 1,000 characters</p>
              {error && <p className="feedback-error" role="alert">{error}</p>}
              <div className="feedback-actions">
                <button className="button button-primary" type="submit" disabled={!message.trim() || isSaving}>
                  {isSaving ? 'Sending...' : 'Send feedback'}
                </button>
                <button
                  className="button button-secondary"
                  type="button"
                  onClick={() => {
                    setIsOpen(false)
                    setError('')
                  }}
                  disabled={isSaving}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </div>
  )
}

function ResultDetails({ result }) {
  const issueCount = result.errors.length + result.warnings.length
  const kindLabel = {
    cin: 'CIN format',
    llpin: 'LLPIN format',
    gstin: 'GSTIN pattern',
    pan: 'PAN pattern',
    multiple: 'Multiple identifiers',
  }[result.kind] || 'Identifier'

  return (
    <details className="result-disclosure">
      <summary className="result-summary">
        <span className="summary-status"><StatusBadge status={result.status} /></span>
        <span className="summary-identifier" aria-label={`${result.normalized.length} characters`}>
          <code>{shortened(result.normalized)}</code>
        </span>
        <span className="summary-kind">{kindLabel}</span>
        <span className="summary-issues">
          {issueCount === 0 ? 'No issues' : `${result.errors.length} errors, ${result.warnings.length} warnings`}
        </span>
        <span className="disclosure-mark" aria-hidden="true">+</span>
      </summary>
      <div className={`result-detail${result.kind === 'cin' ? ' detail-cin' : ''}`}>
        <div className="detail-main">
          {result.kind === 'cin' && (
            <CinAnatomy value={result.normalized} errors={result.errors} />
          )}
          {result.kind === 'llpin' && (
            <div className="llpin-detail">
              <span>LLPIN format</span>
              <code>{shortened(result.normalized, 80)}</code>
            </div>
          )}
          {result.kind !== 'cin' && result.kind !== 'llpin' && (
            <div className="other-identifier">
              <span>Checked value</span>
              <code>{shortened(result.normalized, 100)}</code>
            </div>
          )}
        </div>
        <div className="detail-diagnostics">
          {result.errors.length === 0 && result.warnings.length === 0 ? (
            <p className="result-message">{result.message}</p>
          ) : (
            <IssueList result={result} />
          )}
          {result.original !== result.normalized && (
            <div className="original-value">
              <span>Original input</span>
              <code>{shortened(result.original, 120)}</code>
            </div>
          )}
          <FeedbackForm identifier={result.original} />
        </div>
      </div>
    </details>
  )
}

function csvCell(value) {
  const text = String(value ?? '')
  const safeText = /^[=+\-@]/.test(text.trimStart()) ? `'${text}` : text
  return `"${safeText.replace(/"/g, '""')}"`
}

function downloadCsv(results) {
  const columns = ['Line', 'Status', 'Format', 'Identifier', 'Original', 'Errors', 'Warnings']
  const rows = results.map((result) => [
    result.line_number,
    result.status,
    result.kind,
    result.normalized,
    result.original,
    result.errors.map((issue) => `${issue.code}: ${issue.message}`).join('; '),
    result.warnings.map((issue) => `${issue.code}: ${issue.message}`).join('; '),
  ])
  const csv = [columns, ...rows]
    .map((row) => row.map(csvCell).join(','))
    .join('\r\n')
  const file = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(file)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = 'cinspect-results.csv'
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function ResultTable({ results }) {
  return (
    <div className="results-table-wrap">
      <table className="results-table">
        <thead>
          <tr>
            <th scope="col">Status</th>
            <th scope="col">Identifier</th>
            <th scope="col">Format</th>
            <th scope="col">Issues</th>
            <th scope="col"><span className="visually-hidden">Expand row</span></th>
          </tr>
        </thead>
        <tbody>
          {results.map((result) => (
            <tr key={result.line_number}>
              <td colSpan="5"><ResultDetails result={result} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ResultCards({ results }) {
  return (
    <div className="result-cards">
      {results.map((result) => (
        <ResultDetails key={result.line_number} result={result} />
      ))}
    </div>
  )
}

function App() {
  const isSharedRoute = window.location.pathname.startsWith('/share/')
  const shareId = window.location.pathname.match(/^\/share\/([^/]+)\/?$/)?.[1] || ''
  const [input, setInput] = useState('')
  const [checkedText, setCheckedText] = useState('')
  const [data, setData] = useState(null)
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [isChecking, setIsChecking] = useState(false)
  const [isWaking, setIsWaking] = useState(false)
  const [requestError, setRequestError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [sharedLoading, setSharedLoading] = useState(isSharedRoute && Boolean(shareId))
  const [sharedError, setSharedError] = useState(
    isSharedRoute && !shareId ? 'This shared report has expired or does not exist.' : '',
  )
  const [shareOpen, setShareOpen] = useState(false)
  const [sharePending, setSharePending] = useState(false)
  const [shareError, setShareError] = useState('')
  const [shareInfo, setShareInfo] = useState(null)
  const [linkCopied, setLinkCopied] = useState(false)
  const inputLineCount = countInputLines(input)

  useEffect(() => {
    if (!isSharedRoute || !shareId) return undefined

    let isCurrent = true
    async function loadSharedReport() {
      try {
        const response = await fetch(`${API_URL}/api/share/${encodeURIComponent(shareId)}`)
        const responseBody = await response.json()
        if (!response.ok) {
          throw new Error(
            response.status === 404
              ? 'This shared report has expired or does not exist.'
              : 'This shared report is unavailable right now. Please try again later.',
          )
        }
        if (!isCurrent) return
        setData(responseBody)
      } catch (error) {
        if (isCurrent) setSharedError(error.message)
      } finally {
        if (isCurrent) setSharedLoading(false)
      }
    }
    loadSharedReport()
    return () => {
      isCurrent = false
    }
  }, [isSharedRoute, shareId])

  const filteredResults = useMemo(() => {
    if (!data) return []
    const searchTerm = search.trim().toLowerCase()

    return data.results.filter((result) => {
      const filterMatches =
        filter === 'all' ||
        (filter === 'valid' && result.status !== 'invalid') ||
        (filter === 'invalid' && result.status === 'invalid') ||
        (filter === 'warnings' && result.warnings.length > 0)
      if (!filterMatches) return false
      if (!searchTerm) return true

      const searchableText = [
        result.normalized,
        result.original,
        result.kind,
        result.message,
        ...result.errors.map((issue) => issue.message),
        ...result.warnings.map((issue) => issue.message),
      ].join(' ').toLowerCase()
      return searchableText.includes(searchTerm)
    })
  }, [data, filter, search])

  const pageCount = Math.max(1, Math.ceil(filteredResults.length / PAGE_SIZE))
  const currentPage = Math.min(page, pageCount)
  const pageResults = filteredResults.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE,
  )
  const summary = data?.summary || { total: 0, valid: 0, invalid: 0, warnings: 0 }

  async function checkNumbers() {
    if (!input.trim() || isChecking) return

    setRequestError('')
    setFeedback('')
    setIsChecking(true)
    setIsWaking(false)
    const wakeTimer = window.setTimeout(() => setIsWaking(true), 3000)

    try {
      const response = await fetch(`${API_URL}/api/check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: checkedText }),
      })
      const responseBody = await response.json()

      if (!response.ok) {
        const apiMessage = responseBody?.error?.message
        throw new Error(apiMessage || `The check failed (${response.status}).`)
      }

      setData(responseBody)
      setCheckedText(input)
      setFilter('all')
      setSearch('')
      setPage(1)
      setShareOpen(false)
      setShareInfo(null)
      setShareError('')
      setLinkCopied(false)
    } catch (error) {
      setRequestError(
        error instanceof TypeError
          ? 'Could not reach the checker. Your input is still here; check your connection and retry.'
          : error.message,
      )
    } finally {
      window.clearTimeout(wakeTimer)
      setIsChecking(false)
      setIsWaking(false)
    }
  }

  async function copyPage() {
    const values = pageResults.map((result) => result.normalized).join('\n')
    try {
      await navigator.clipboard.writeText(values)
      setFeedback(`${pageResults.length} identifiers copied.`)
    } catch {
      setFeedback('Copy was blocked by the browser. Check clipboard permissions and try again.')
    }
  }

  async function createShare() {
    if (sharePending || !data) return

    setSharePending(true)
    setShareError('')
    setShareInfo(null)
    try {
      const response = await fetch(`${API_URL}/api/share`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: input }),
      })
      const responseBody = await response.json()

      if (!response.ok) {
        throw new Error(responseBody?.error?.message || 'The share link could not be created.')
      }
      setShareInfo({
        ...responseBody,
        url: `${window.location.origin}/share/${responseBody.id}`,
      })
    } catch (error) {
      setShareError(
        error instanceof TypeError
          ? 'The share link could not be created right now. Your input and results are still here.'
          : error.message,
      )
    } finally {
      setSharePending(false)
    }
  }

  async function copyShareLink() {
    if (!shareInfo) return
    try {
      await navigator.clipboard.writeText(shareInfo.url)
      setLinkCopied(true)
    } catch {
      setShareError('Copy was blocked by the browser. Select and copy the link manually.')
    }
  }

  function clearAll() {
    setInput('')
    setCheckedText('')
    setData(null)
    setFilter('all')
    setSearch('')
    setPage(1)
    setRequestError('')
    setFeedback('')
    setShareOpen(false)
    setShareInfo(null)
    setShareError('')
  }

  function checkOwnList() {
    window.location.assign('/')
  }

  function handleInputKeyDown(event) {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault()
      checkNumbers()
    }
  }

  function filterCount(value) {
    if (value === 'all') return summary.total
    if (value === 'valid') return summary.valid
    if (value === 'invalid') return summary.invalid
    return summary.warnings
  }

  return (
    <main className="app-shell">
      <header className="page-header">
        <p className="eyebrow">CINspect</p>
        <h1>CIN &amp; LLPIN Checker</h1>
        <p className="header-description">
          Check identifier format; a valid format does not confirm that a company or LLP exists.
        </p>
      </header>

      {isSharedRoute && sharedLoading && (
        <p className="checking-message" role="status">Loading shared report...</p>
      )}
      {isSharedRoute && sharedError && !sharedLoading && (
        <section className="shared-error" role="alert">
          <div>
            <h2>Shared report unavailable</h2>
            <p>{sharedError}</p>
          </div>
          <button className="button button-primary" type="button" onClick={checkOwnList}>
            Check your own list
          </button>
        </section>
      )}

      <section className="anatomy-card" aria-labelledby="anatomy-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">How a CIN is structured</p>
            <h2 id="anatomy-title">Read the six parts</h2>
          </div>
          <span className="sample-note">Sample format only; not a real company</span>
        </div>
        <div className="anatomy-strip sample-strip" role="group" aria-label="Sample CIN segments">
          {CIN_SEGMENTS.map((segment) => (
            <span className="anatomy-segment" key={segment.label}>
              <code>{segment.value}</code>
            </span>
          ))}
        </div>
        <div className="anatomy-labels sample-labels">
          {CIN_SEGMENTS.map((segment) => (
            <span key={segment.label}>
              <strong>{segment.label}</strong>
              <small>Position {segment.start}{segment.end !== segment.start ? `-${segment.end}` : ''}</small>
            </span>
          ))}
        </div>
        <p className="llpin-note">
          LLPIN uses a different format and does not encode state, year, or listing status.
        </p>
      </section>

      {!isSharedRoute && (
      <section className="input-section" aria-labelledby="input-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Batch check</p>
            <h2 id="input-title">Enter identifiers</h2>
          </div>
          <p className={`line-counter${inputLineCount > MAX_LINES ? ' over-limit' : ''}`} aria-live="polite">
            {inputLineCount.toLocaleString()} / {MAX_LINES.toLocaleString()} lines
          </p>
        </div>
        <form
          onSubmit={(event) => {
            event.preventDefault()
            checkNumbers()
          }}
        >
          <label className="visually-hidden" htmlFor="identifier-input">
            CIN or LLPIN values, one per line
          </label>
          <textarea
            id="identifier-input"
            className="identifier-input"
            value={input}
            onChange={(event) => {
              setInput(event.target.value)
              setRequestError('')
              setFeedback('')
            }}
            onKeyDown={handleInputKeyDown}
            placeholder="Paste CINs or LLPINs, one per line"
            spellCheck="false"
            autoCapitalize="characters"
            aria-describedby="input-help"
          />
          <div className="input-help-row">
            <p id="input-help">Press Ctrl+Enter or Cmd+Enter to check. Maximum 5,000 lines.</p>
            {inputLineCount > MAX_LINES && (
              <p className="over-limit-message">Over the limit. No lines will be removed automatically.</p>
            )}
          </div>
          <div className="input-actions">
            <button className="button button-primary" type="submit" disabled={!input.trim() || isChecking}>
              {isChecking ? 'Checking...' : 'Check numbers'}
            </button>
            <button
              className="button button-secondary"
              type="button"
              onClick={() => {
                setInput(EXAMPLE_TEXT)
                setRequestError('')
                setFeedback('')
              }}
              disabled={isChecking}
            >
              Try an example
            </button>
            <button className="button button-quiet" type="button" onClick={clearAll} disabled={isChecking}>
              Clear
            </button>
          </div>
        </form>

        {isChecking && (
          <p className="checking-message" role="status" aria-live="polite">
            {isWaking ? 'Waking the server. This can take a little while on the free hosting plan.' : 'Checking identifiers...'}
          </p>
        )}
        {requestError && (
          <div className="request-error" role="alert">
            <div>
              <strong>Check could not be completed</strong>
              <p>{requestError}</p>
            </div>
            <button className="button button-secondary" type="button" onClick={checkNumbers} disabled={isChecking}>
              Retry
            </button>
          </div>
        )}
      </section>
      )}

      {data && (
        <section className="results-section" aria-labelledby="results-title">
          <div className="section-heading results-heading">
            <div>
              <p className="eyebrow">{isSharedRoute ? 'Shared report' : 'Results'}</p>
              <h2 id="results-title">{isSharedRoute ? 'Shared report' : 'Checked identifiers'}</h2>
              {isSharedRoute && data.expires_at && (
                <p className="share-expiry">
                  Expires {new Date(data.expires_at).toLocaleString()}
                </p>
              )}
            </div>
            <div className="results-header-actions">
              <p className="validity-note">Format check only; not an existence check.</p>
              {isSharedRoute && (
                <button className="button button-secondary" type="button" onClick={checkOwnList}>
                  Check your own list
                </button>
              )}
            </div>
          </div>

          <div className="filter-bar" role="group" aria-label="Filter results by status">
            {[
              ['all', 'All'],
              ['valid', 'Valid'],
              ['invalid', 'Invalid'],
              ['warnings', 'Warnings'],
            ].map(([value, label]) => (
              <button
                className={`filter-button${filter === value ? ' selected' : ''}`}
                type="button"
                aria-pressed={filter === value}
                onClick={() => {
                  setFilter(value)
                  setPage(1)
                }}
                key={value}
              >
                <span className="filter-label">{label}</span>
                <span className="filter-count">{filterCount(value).toLocaleString()}</span>
              </button>
            ))}
          </div>

          <div className="results-toolbar">
            <label className="search-field">
              <span>Search results</span>
              <input
                type="search"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(1)
                }}
                placeholder="Search identifiers or messages"
              />
            </label>
            <div className="toolbar-buttons">
              <button className="button button-secondary" type="button" onClick={copyPage} disabled={!pageResults.length}>
                Copy page
              </button>
              <button className="button button-secondary" type="button" onClick={() => downloadCsv(filteredResults)} disabled={!filteredResults.length}>
                Download CSV
              </button>
              {!isSharedRoute && (
                <button
                  className="button button-secondary"
                  type="button"
                  onClick={() => {
                    setShareOpen((open) => !open)
                    setShareError('')
                    setShareInfo(null)
                    setLinkCopied(false)
                  }}
                >
                  Share
                </button>
              )}
            </div>
          </div>
          <p className="toolbar-help">Copy includes the current page. CSV includes all results matching the current filter.</p>
          {feedback && <p className="copy-feedback" role="status">{feedback}</p>}

          {shareOpen && !isSharedRoute && (
            <section className="share-panel" aria-label="Create a share link">
              <p className="share-warning">
                Anyone with this link can view these numbers. It expires in 30 days.
              </p>
              <p>
                {data.line_count.toLocaleString()} {data.line_count === 1 ? 'line' : 'lines'} will be included.
              </p>
              {shareInfo ? (
                <>
                  <label className="share-link-field">
                    <span>Read-only share link</span>
                    <input type="url" readOnly value={shareInfo.url} />
                  </label>
                  <p className="share-expiry">Expires {new Date(shareInfo.expires_at).toLocaleString()}</p>
                  {shareError && <p className="share-error" role="alert">{shareError}</p>}
                  <div className="share-actions">
                    <button className="button button-primary" type="button" onClick={copyShareLink}>
                      {linkCopied ? 'Copied' : 'Copy link'}
                    </button>
                    <button className="button button-secondary" type="button" onClick={() => setShareOpen(false)}>
                      Close
                    </button>
                  </div>
                </>
              ) : (
                <>
                  {shareError && <p className="share-error" role="alert">{shareError}</p>}
                  <div className="share-actions">
                    <button className="button button-primary" type="button" onClick={createShare} disabled={sharePending}>
                      {sharePending ? 'Creating link...' : shareError ? 'Retry' : 'Create link'}
                    </button>
                    <button
                      className="button button-secondary"
                      type="button"
                      onClick={() => {
                        setShareOpen(false)
                        setShareError('')
                      }}
                      disabled={sharePending}
                    >
                      Cancel
                    </button>
                  </div>
                </>
              )}
            </section>
          )}

          {filteredResults.length > 0 ? (
            <>
              <p className="result-range" aria-live="polite">
                Showing {(currentPage - 1) * PAGE_SIZE + 1}-{Math.min(currentPage * PAGE_SIZE, filteredResults.length)} of {filteredResults.length}
              </p>
              <ResultTable results={pageResults} />
              <ResultCards results={pageResults} />
              {pageCount > 1 && (
                <nav className="pagination" aria-label="Result pages">
                  <span>Page {currentPage} of {pageCount}</span>
                  <button
                    className="button button-secondary"
                    type="button"
                    onClick={() => setPage(currentPage - 1)}
                    disabled={currentPage === 1}
                  >
                    Previous
                  </button>
                  <button
                    className="button button-secondary"
                    type="button"
                    onClick={() => setPage(currentPage + 1)}
                    disabled={currentPage === pageCount}
                  >
                    Next
                  </button>
                </nav>
              )}
            </>
          ) : data.results.length === 0 ? (
            <div className="empty-results">
              <h3>No identifiers to show</h3>
              <p>The submitted text contained no non-blank lines.</p>
            </div>
          ) : (
            <div className="empty-results">
              <h3>No matching results</h3>
              <p>Change the filters or search text to see other checked identifiers.</p>
            </div>
          )}
        </section>
      )}
    </main>
  )
}

export default App
