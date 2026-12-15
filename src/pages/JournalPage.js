import { readFieldJournal } from '../data/fieldJournal.js'
import { renderHealthcard, attachHealthcardControls } from './ScanPage.js'
import { getScanPhoto } from '../data/scanPhotos.js'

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
    <div class="journal-main-grid"><div class="journal-record-column">
    <section class="journal-summary card"><div><span class="summary-label">THIS SEASON</span><strong id="journal-total-records">0 <small>field checks</small></strong></div><div class="summary-divider"></div><div><span class="summary-label">SOIL READINGS</span><strong id="journal-soil-count">0 <small>checks</small></strong></div><span class="summary-emblem">${journalIcon('sprout')}</span></section>
    <section class="journal-toolbar"><label class="journal-search"><span class="journal-search-symbol" aria-hidden="true">⌕</span><input id="journal-search" type="search" placeholder="Search crop, notes, diagnosis…" aria-label="Search field notes"><button id="journal-search-clear" type="button" aria-label="Clear search" hidden>×</button></label><div class="journal-toolbar-actions"><label class="filter-select"><span id="journal-crop-label">All crops</span><select id="journal-crop-filter" aria-label="Filter field notes by crop"><option value="all">All crops</option><option value="Tomato">Tomato</option><option value="Maize">Maize</option><option value="Rice">Rice</option><option value="Other crop">Other crop</option></select><span class="filter-chevron">${journalIcon('chevron')}</span></label><label class="journal-sort"><span class="sr-only">Sort field notes</span><select id="journal-sort"><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select>${journalIcon('chevron')}</label><button class="icon-button" id="export-journal" type="button" aria-label="Export field notes">${journalIcon('export')}</button></div></section>
    <section class="journal-list card"><div class="empty-journal" id="journal-empty"><div class="empty-illustration">${journalIcon('leaf')}</div><h2>Your story starts here</h2><p>When you add your first plant check, it will appear here for you to review.</p><a class="primary-button" href="#scan">Start your first check <span>→</span></a></div><div class="journal-entries" id="journal-entries" hidden></div><button class="journal-view-more" id="journal-view-more" type="button" hidden><span>View more</span><svg class="view-more-arrow" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 3v13m0 0 5-5m-5 5-5-5"/></svg></button></section>
    </div><div class="journal-insight-column">
    <section class="insights-section journal-insights"><div class="section-heading"><div><p class="eyebrow">OVER TIME</p><h2>Growing insights</h2></div><span class="coming-soon">Your readings, visualized</span></div><div class="trend-toolbar"><label for="soil-trend-metric">Explore soil metric<select id="soil-trend-metric"><option value="ph">Soil pH</option><option value="nitrogen">Nitrogen (N)</option><option value="phosphorus">Phosphorus (P)</option><option value="potassium">Potassium (K)</option><option value="ec">Conductivity (EC)</option><option value="organic-carbon">Organic carbon</option></select>${journalIcon('chevron')}</label></div><div class="chart-placeholder card"><div class="chart-lines"><i></i><i></i><i></i><i></i></div><div class="chart-center" id="soil-trend-empty"><span>${journalIcon('trend')}</span><strong>Add readings to see a trend</strong><small>Log the same soil metric on more than one field check.</small></div><div class="soil-trend-chart" id="soil-trend-chart" hidden></div></div><p class="soil-trend-summary" id="soil-trend-summary" aria-live="polite">Your readings stay on this device.</p></section>
    <section class="journal-activity card" aria-labelledby="journal-activity-title"><div class="journal-activity-heading"><div><span class="summary-label">FIELD RHYTHM</span><h2 id="journal-activity-title">Your check-in activity</h2></div><span class="journal-activity-count" id="journal-activity-count">Past 12 weeks</span></div><div class="journal-activity-months" id="journal-activity-months" aria-hidden="true"></div><div class="journal-activity-body"><div class="journal-activity-weekdays" aria-hidden="true"><span>Mon</span><span></span><span>Wed</span><span></span><span>Fri</span><span></span><span>Sun</span></div><div class="journal-activity-grid" id="journal-activity-grid" role="group" aria-label="Field check activity by day"></div></div><div class="journal-activity-footer"><span id="journal-activity-status" aria-live="polite">Select a day to see its field notes.</span><div class="journal-activity-legend" aria-label="More field checks means a darker square"><span>Less</span><i class="activity-level-0"></i><i class="activity-level-1"></i><i class="activity-level-2"></i><i class="activity-level-3"></i><span>More</span></div><button class="journal-activity-clear" id="journal-activity-clear" type="button" hidden>Clear day</button></div></section>
    </div></div>
    <section class="journal-assistant-cta card"><span class="assistant-cta-icon">${journalIcon('leaf')}</span><div class="assistant-cta-copy"><span class="summary-label">PERSONALIZED HELP</span><h2>Bring your field notes to the assistant</h2><p>Share crop and soil summaries for a more specific question. Your photos stay on this device.</p></div><button class="primary-button" id="ask-assistant-data" type="button">Ask with my notes <span>→</span></button></section><div class="healthcard-modal" id="journal-healthcard-modal" hidden><div class="healthcard-modal-panel" role="dialog" aria-modal="true" aria-labelledby="journal-healthcard-title"><div class="healthcard-modal-heading"><h2 id="journal-healthcard-title">Generated healthcard</h2><button id="journal-healthcard-close" type="button" aria-label="Close healthcard">×</button></div><div id="journal-healthcard-content"></div></div></div>`
}

const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])

export function mount(app) {
  const records = readFieldJournal()
  const photoUrls = new Map()
  const filter = app.querySelector('#journal-crop-filter')
  const empty = app.querySelector('#journal-empty')
  const entries = app.querySelector('#journal-entries')
  const viewMore = app.querySelector('#journal-view-more')
  const search = app.querySelector('#journal-search')
  const searchClear = app.querySelector('#journal-search-clear')
  const sort = app.querySelector('#journal-sort')
  const activityGrid = app.querySelector('#journal-activity-grid')
  const activityMonths = app.querySelector('#journal-activity-months')
  const activityCount = app.querySelector('#journal-activity-count')
  const activityStatus = app.querySelector('#journal-activity-status')
  const activityClear = app.querySelector('#journal-activity-clear')
  let selectedActivityDate = ''
  const healthcardModal = app.querySelector('#journal-healthcard-modal')
  const healthcardContent = app.querySelector('#journal-healthcard-content')
  const healthcardClose = app.querySelector('#journal-healthcard-close')
  let visibleLimit = 3
  const trendMetric = app.querySelector('#soil-trend-metric')
  const trendChart = app.querySelector('#soil-trend-chart')
  const trendEmpty = app.querySelector('#soil-trend-empty')
  const trendSummary = app.querySelector('#soil-trend-summary')
  const formatRecord = record => {
    const date = new Date(record.createdAt).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    const soils = Object.entries(record.soilReadings || {}).filter(([, value]) => value !== '' && value != null)
    const soilMarkup = soils.length ? `<div class="journal-entry-readings">${soils.map(([key, value]) => `<span>${escapeHTML(key.replace('-', ' '))}<strong>${escapeHTML(value)}</strong></span>`).join('')}</div>` : ''
    const photoUrl = photoUrls.get(record.id)
    const photoLabel = record.photoName ? `Photo: ${escapeHTML(record.photoName)}` : 'Field observation'
    const observation = record.observation ? `<p class="journal-entry-observation">${escapeHTML(record.observation).replace(/\n/g, '<br>')}</p>` : ''
    const diagnosisNote = record.diagnosisStatus
      ? `${record.diagnosisStatus}${record.diagnosis && record.diagnosis !== 'Not analyzed' ? ` · ${record.diagnosis}` : ''}`
      : 'Diagnosis service not connected'
    const healthcardButton = record.healthcard ? `<button class="journal-healthcard-button" type="button" data-journal-healthcard="${escapeHTML(record.id)}">View generated healthcard <span aria-hidden="true">→</span></button>` : ''
    const profile = photoUrl ? `<span class="journal-entry-photo-ring"><img class="journal-entry-photo" src="${escapeHTML(photoUrl)}" alt="Scanned ${escapeHTML(record.crop)} leaf"></span>` : `<span class="journal-entry-icon">${journalIcon('leaf')}</span>`
    return `<article class="journal-entry"><div class="journal-entry-head">${profile}<div><strong>${escapeHTML(record.crop)}</strong><small>${escapeHTML(date)}</small></div><span class="journal-entry-status">Logged</span></div><p>${photoLabel}</p>${observation}${soilMarkup}<small class="journal-entry-note">${escapeHTML(diagnosisNote)}</small>${healthcardButton}</article>`
  }
  const dateKey = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
  const activityCounts = new Map()
  for (const record of records) {
    const date = new Date(record.createdAt)
    if (!Number.isNaN(date.getTime())) {
      const key = dateKey(date)
      activityCounts.set(key, (activityCounts.get(key) || 0) + 1)
    }
  }
  const renderActivity = () => {
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    const start = new Date(today)
    start.setDate(start.getDate() - ((start.getDay() + 6) % 7) - 77)
    const monthLabels = new Map()
    const cells = []
    let previousMonth = -1
    for (let index = 0; index < 84; index += 1) {
      const day = new Date(start)
      day.setDate(start.getDate() + index)
      const count = activityCounts.get(dateKey(day)) || 0
      const level = count === 0 ? 0 : count === 1 ? 1 : count === 2 ? 2 : 3
      const label = `${day.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}: ${count} field ${count === 1 ? 'check' : 'checks'}`
      const future = day > today
      cells.push(`<button class="journal-activity-day activity-level-${level}${selectedActivityDate === dateKey(day) ? ' is-selected' : ''}" type="button" style="--day-index:${index}" ${future ? 'disabled aria-hidden="true"' : `data-activity-date="${dateKey(day)}" aria-label="${escapeHTML(label)}" title="${escapeHTML(label)}"`}></button>`)
      if (day.getMonth() !== previousMonth) {
        const week = Math.floor(index / 7) + 1
        if (!monthLabels.has(week)) monthLabels.set(week, day.toLocaleDateString(undefined, { month: 'short' }))
        previousMonth = day.getMonth()
      }
    }
    activityGrid.innerHTML = cells.join('')
    activityMonths.innerHTML = [...monthLabels].map(([week, month]) => `<span style="grid-column:${week}">${escapeHTML(month)}</span>`).join('')
    const total = [...activityCounts.values()].reduce((sum, count) => sum + count, 0)
    const inRange = [...activityCounts.entries()].filter(([key]) => key >= dateKey(start) && key <= dateKey(today)).reduce((sum, [, count]) => sum + count, 0)
    activityCount.textContent = `${inRange} check${inRange === 1 ? '' : 's'} · past 12 weeks`
    activityStatus.textContent = selectedActivityDate ? `Showing notes for ${new Date(`${selectedActivityDate}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}.` : `${total} saved field check${total === 1 ? '' : 's'} in your journal.`
    activityClear.hidden = !selectedActivityDate
  }
  const visibleRecords = () => {
    const query = search.value.trim().toLocaleLowerCase()
    return records
      .filter(record => filter.value === 'all' || record.crop === filter.value)
      .filter(record => !selectedActivityDate || (!Number.isNaN(new Date(record.createdAt).getTime()) && dateKey(new Date(record.createdAt)) === selectedActivityDate))
      .filter(record => !query || [record.crop, record.observation, record.diagnosis, record.diagnosisStatus, ...Object.entries(record.soilReadings || {}).flat()].join(' ').toLocaleLowerCase().includes(query))
      .sort((a, b) => sort.value === 'oldest' ? new Date(a.createdAt) - new Date(b.createdAt) : new Date(b.createdAt) - new Date(a.createdAt))
  }
  const renderTrend = () => {
    const metric = trendMetric.value
    const name = trendMetric.options[trendMetric.selectedIndex].text
    const storedKeys = {
      ph: ['pH', 'ph'], nitrogen: ['N', 'nitrogen'], phosphorus: ['P', 'phosphorus'],
      potassium: ['K', 'potassium'], ec: ['EC', 'ec'], 'organic-carbon': ['OC', 'organic-carbon'],
    }
    const keys = storedKeys[metric] || [metric]
    const points = visibleRecords()
      .map(record => {
        const readings = record.soilReadings || {}
        const key = keys.find(candidate => readings[candidate] !== '' && readings[candidate] != null && Number.isFinite(Number(readings[candidate])))
        return key ? { value: Number(readings[key]), date: new Date(record.createdAt) } : null
      })
      .filter(Boolean)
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
    entries.innerHTML = visible.slice(0, visibleLimit).map(formatRecord).join('')
    viewMore.hidden = visible.length <= visibleLimit
    viewMore.textContent = `View more (${visible.length - visibleLimit})`
    viewMore.innerHTML = `<span>View more (${visible.length - visibleLimit})</span><svg class="view-more-arrow" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 3v13m0 0 5-5m-5 5-5-5"/></svg>`
    searchClear.hidden = !search.value
    if (!records.length) {
      empty.querySelector('h2').textContent = 'Your story starts here'
      empty.querySelector('p').textContent = 'When you add your first plant check, it will appear here for you to review.'
    } else if (!visible.length) {
      empty.querySelector('h2').textContent = selectedActivityDate ? 'No matching notes for this day' : search.value.trim() ? 'No matching field notes' : `No ${filter.value} notes yet`
      empty.querySelector('p').textContent = selectedActivityDate || search.value.trim() ? 'Clear the day or search filter to see more of your journal.' : 'Choose another crop or add a field check from the Scan tab.'
    }
  }
  Promise.all(records.map(async record => {
    if (!record.id) return
    try {
      const blob = await getScanPhoto(record.id)
      if (blob) photoUrls.set(record.id, URL.createObjectURL(blob))
    } catch { /* Older journal entries may not have a stored photo. */ }
  })).then(renderEntries)
  const soilCount = records.filter(record => Object.values(record.soilReadings || {}).some(value => value !== '' && value != null)).length
  app.querySelector('#journal-total-records').innerHTML = `${records.length} <small>field checks</small>`
  app.querySelector('#journal-soil-count').innerHTML = `${soilCount} <small>checks</small>`
  filter.addEventListener('change', () => {
    visibleLimit = 3
    app.querySelector('#journal-crop-label').textContent = filter.options[filter.selectedIndex].text
    renderEntries()
    renderTrend()
  })
  search.addEventListener('input', () => {
    visibleLimit = 3
    renderEntries()
    renderTrend()
  })
  searchClear.addEventListener('click', () => {
    search.value = ''
    visibleLimit = 3
    renderEntries()
    renderTrend()
    search.focus()
  })
  activityGrid.addEventListener('click', event => {
    const cell = event.target.closest('[data-activity-date]')
    if (!cell) return
    selectedActivityDate = selectedActivityDate === cell.dataset.activityDate ? '' : cell.dataset.activityDate
    visibleLimit = 3
    renderActivity()
    renderEntries()
    renderTrend()
  })
  activityClear.addEventListener('click', () => {
    selectedActivityDate = ''
    visibleLimit = 3
    renderActivity()
    renderEntries()
    renderTrend()
  })
  sort.addEventListener('change', () => {
    visibleLimit = 3
    renderEntries()
  })
  viewMore.addEventListener('click', () => {
    visibleLimit += 3
    renderEntries()
  })
  entries.addEventListener('click', event => {
    const button = event.target.closest('[data-journal-healthcard]')
    if (!button) return
    const record = records.find(item => item.id === button.dataset.journalHealthcard)
    if (!record?.healthcard) return
    healthcardContent.innerHTML = renderHealthcard(record.healthcard, photoUrls.get(record.id) || '')
    attachHealthcardControls(healthcardContent, photoUrls.get(record.id) || '')
    healthcardModal.hidden = false
    document.body.classList.add('healthcard-modal-open')
    healthcardClose.focus()
  })
  const closeHealthcardModal = () => {
    healthcardModal.hidden = true
    healthcardContent.replaceChildren()
    document.body.classList.remove('healthcard-modal-open')
  }
  healthcardClose.addEventListener('click', closeHealthcardModal)
  healthcardModal.addEventListener('click', event => {
    if (event.target === healthcardModal) closeHealthcardModal()
  })
  healthcardModal.addEventListener('keydown', event => {
    if (event.key === 'Escape') closeHealthcardModal()
  })
  trendMetric.addEventListener('change', renderTrend)
  renderEntries()
  renderActivity()
  renderTrend()
  app.querySelector('#export-journal').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(records, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'co-plant-field-notes.json'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  })
  app.querySelector('#ask-assistant-data').addEventListener('click', () => {
    const context = visibleRecords().map(({ crop, createdAt, soilReadings, diagnosisStatus }) => ({ crop, createdAt, soilReadings, diagnosisStatus }))
    sessionStorage.setItem('cplant.assistant-context.v1', JSON.stringify(context))
    window.location.hash = 'assistant'
  })
}
