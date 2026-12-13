import { readFieldJournal } from '../data/fieldJournal.js'

const journalIcon = (name, className = '') => {
  const shapes = {
    sprout: '<path d="M24 42V24m0 9c-2-9-9-12-17-12 0 9 6 15 17 15Zm0-8c2-10 9-15 18-15 0 10-6 17-18 17Z"/><path d="M13 42h22"/>',
    notebook: '<path d="M13 7h21l5 5v29H13zM34 7v7h7M19 21h14M19 28h14M19 35h9"/><path d="M9 12v32h26"/>',
    export: '<path d="M24 29V7m0 0-8 8m8-8 8 8M10 25v14h28V25"/>',
    chevron: '<path d="m4.5 7.5 5.5 5 5.5-5"/>',
    leaf: '<path d="M40 8C21 8 9 16 9 29c0 6 4 10 10 10C32 39 40 27 40 8Z"/><path d="M8 42c8-12 16-18 26-25"/>',
    trend: '<path d="M7 37V11m0 26h34"/><path d="m12 31 8-9 7 5 11-14"/><path d="M31 13h7v7"/>'
  }
  return `<svg class="journal-symbol ${className}" viewBox="0 0 48 48" aria-hidden="true" focusable="false">${shapes[name]}</svg>`
}

export function renderJournalPage() {
  return `
    <section class="page-intro journal-intro"><p class="eyebrow">YOUR FIELD NOTES</p><h1>Plant journal<span>.</span></h1><p>A place to review crop checks, soil readings, and the changes you notice as you grow.</p></section>
    <section class="journal-summary card"><div><span class="summary-label">THIS SEASON</span><strong id="journal-total-records">0 <small>field checks</small></strong></div><div class="summary-divider"></div><div><span class="summary-label">SOIL READINGS</span><strong id="journal-soil-count">0 <small>checks</small></strong></div><span class="summary-emblem">${journalIcon('sprout')}</span></section>
    <section class="journal-toolbar"><label class="filter-select"><span id="journal-crop-label">All crops</span><select id="journal-crop-filter" aria-label="Filter field notes by crop"><option value="all">All crops</option><option value="Tomato">Tomato</option><option value="Maize">Maize</option><option value="Rice">Rice</option><option value="Other crop">Other crop</option></select><span class="filter-chevron">${journalIcon('chevron')}</span></label><button class="icon-button" id="export-journal" type="button" aria-label="Export field notes">${journalIcon('export')}</button></section>
    <section class="journal-list card"><div class="empty-journal" id="journal-empty"><div class="empty-illustration">${journalIcon('leaf')}</div><h2>Your story starts here</h2><p>When you add your first plant check, it will appear here for you to review.</p><a class="primary-button" href="#scan">Start your first check <span>→</span></a></div><div class="journal-entries" id="journal-entries" hidden></div></section>
    <section class="insights-section journal-insights"><div class="section-heading"><div><p class="eyebrow">OVER TIME</p><h2>Growing insights</h2></div><span class="coming-soon">Your readings, visualized</span></div><div class="trend-toolbar"><label for="soil-trend-metric">Explore soil metric<select id="soil-trend-metric"><option value="ph">Soil pH</option><option value="nitrogen">Nitrogen (N)</option><option value="phosphorus">Phosphorus (P)</option><option value="potassium">Potassium (K)</option><option value="ec">Conductivity (EC)</option><option value="organic-carbon">Organic carbon</option></select>${journalIcon('chevron')}</label></div><div class="chart-placeholder card"><div class="chart-lines"><i></i><i></i><i></i><i></i></div><div class="chart-center" id="soil-trend-empty"><span>${journalIcon('trend')}</span><strong>Add readings to see a trend</strong><small>Log the same soil metric on more than one field check.</small></div><div class="soil-trend-chart" id="soil-trend-chart" hidden></div></div><p class="soil-trend-summary" id="soil-trend-summary" aria-live="polite">Your readings stay on this device.</p></section>
    <section class="journal-assistant-cta card"><span class="assistant-cta-icon">${journalIcon('leaf')}</span><div class="assistant-cta-copy"><span class="summary-label">PERSONALIZED HELP</span><h2>Bring your field notes to the assistant</h2><p>Share crop and soil summaries for a more specific question. Your photos stay on this device.</p></div><button class="primary-button" id="ask-assistant-data" type="button">Ask with my notes <span>→</span></button></section>`
}

const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])

export function mount(app) {
  const records = readFieldJournal()
  const filter = app.querySelector('#journal-crop-filter')
  const empty = app.querySelector('#journal-empty')
  const entries = app.querySelector('#journal-entries')
  const trendMetric = app.querySelector('#soil-trend-metric')
  const trendChart = app.querySelector('#soil-trend-chart')
  const trendEmpty = app.querySelector('#soil-trend-empty')
  const trendSummary = app.querySelector('#soil-trend-summary')
  const formatRecord = record => {
    const date = new Date(record.createdAt).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    const soils = Object.entries(record.soilReadings || {}).filter(([, value]) => value !== '' && value != null)
    const soilMarkup = soils.length ? `<div class="journal-entry-readings">${soils.map(([key, value]) => `<span>${escapeHTML(key.replace('-', ' '))}<strong>${escapeHTML(value)}</strong></span>`).join('')}</div>` : ''
    const photoLabel = record.photoName ? `Photo: ${escapeHTML(record.photoName)}` : 'Field observation'
    const observation = record.observation ? `<p class="journal-entry-observation">${escapeHTML(record.observation).replace(/\n/g, '<br>')}</p>` : ''
    const diagnosisNote = record.diagnosisStatus
      ? `${record.diagnosisStatus}${record.diagnosis && record.diagnosis !== 'Not analyzed' ? ` · ${record.diagnosis}` : ''}`
      : 'Diagnosis service not connected'
    return `<article class="journal-entry"><div class="journal-entry-head"><span class="journal-entry-icon">${journalIcon('leaf')}</span><div><strong>${escapeHTML(record.crop)}</strong><small>${escapeHTML(date)}</small></div><span class="journal-entry-status">Logged</span></div><p>${photoLabel}</p>${observation}${soilMarkup}<small class="journal-entry-note">${escapeHTML(diagnosisNote)}</small></article>`
  }
  const visibleRecords = () => filter.value === 'all' ? records : records.filter(record => record.crop === filter.value)
  const renderTrend = () => {
    const metric = trendMetric.value
    const name = trendMetric.options[trendMetric.selectedIndex].text
    const points = visibleRecords()
      .filter(record => record.soilReadings?.[metric] !== '' && record.soilReadings?.[metric] != null && Number.isFinite(Number(record.soilReadings[metric])))
      .map(record => ({ value: Number(record.soilReadings[metric]), date: new Date(record.createdAt) }))
      .sort((a, b) => a.date - b.date)
    trendChart.hidden = points.length === 0
    trendEmpty.hidden = points.length > 0
    if (!points.length) {
      trendChart.replaceChildren()
      trendSummary.textContent = `No ${name.toLowerCase()} readings in this crop filter yet.`
      return
    }
    const values = points.map(point => point.value)
    const low = Math.min(...values)
    const high = Math.max(...values)
    const spread = high - low || Math.max(Math.abs(high) * 0.1, 1)
    const plotted = points.map((point, index) => ({
      ...point,
      x: points.length === 1 ? 300 : 48 + index * (500 / (points.length - 1)),
      y: 168 - ((point.value - low) / spread) * 125,
    }))
    const line = plotted.map(point => `${point.x},${point.y}`).join(' ')
    const dots = plotted.map(point => `<circle cx="${point.x}" cy="${point.y}" r="5"><title>${escapeHTML(point.date.toLocaleDateString())}: ${point.value}</title></circle>`).join('')
    const labels = [plotted[0], ...(plotted.length > 1 ? [plotted[plotted.length - 1]] : [])]
      .map(point => `<text x="${point.x}" y="204" text-anchor="middle">${escapeHTML(point.date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }))}</text>`).join('')
    trendChart.innerHTML = `<svg viewBox="0 0 600 220" role="img" aria-label="${escapeHTML(name)} trend with ${points.length} reading${points.length === 1 ? '' : 's'}"><polyline points="${line}"/>${dots}${labels}</svg>`
    if (points.length < 2) trendSummary.textContent = `One ${name.toLowerCase()} reading logged. Add another field check to compare over time.`
    else {
      const change = points.at(-1).value - points[0].value
      const sign = change > 0 ? '+' : ''
      trendSummary.textContent = `${points.length} readings · ${name} changed ${sign}${Number(change.toPrecision(4))} from first to latest check.`
    }
  }
  const renderEntries = () => {
    const visible = visibleRecords()
    entries.hidden = visible.length === 0
    empty.hidden = visible.length > 0
    entries.innerHTML = visible.map(formatRecord).join('')
    if (!records.length) {
      empty.querySelector('h2').textContent = 'Your story starts here'
      empty.querySelector('p').textContent = 'When you add your first plant check, it will appear here for you to review.'
    } else if (!visible.length) {
      empty.querySelector('h2').textContent = `No ${filter.value} notes yet`
      empty.querySelector('p').textContent = 'Choose another crop or add a field check from the Scan tab.'
    }
  }
  const soilCount = records.filter(record => Object.values(record.soilReadings || {}).some(value => value !== '' && value != null)).length
  app.querySelector('#journal-total-records').innerHTML = `${records.length} <small>field checks</small>`
  app.querySelector('#journal-soil-count').innerHTML = `${soilCount} <small>checks</small>`
  filter.addEventListener('change', () => {
    app.querySelector('#journal-crop-label').textContent = filter.options[filter.selectedIndex].text
    renderEntries()
    renderTrend()
  })
  trendMetric.addEventListener('change', renderTrend)
  renderEntries()
  renderTrend()
  app.querySelector('#export-journal').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(records, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'c-plant-field-notes.json'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  })
  app.querySelector('#ask-assistant-data').addEventListener('click', () => {
    const context = visibleRecords().map(({ crop, createdAt, soilReadings, diagnosisStatus }) => ({ crop, createdAt, soilReadings, diagnosisStatus }))
    sessionStorage.setItem('cplant.assistant-context.v1', JSON.stringify(context))
    window.location.hash = 'assistant'
  })
}
