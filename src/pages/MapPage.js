import * as L from 'leaflet'
import 'leaflet/dist/leaflet.css'

let refreshTimer
let hashCleanup
let liveMap

const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])
const mapIcon = name => {
  const shapes = {
    pin: '<path d="M24 42s14-13 14-24a14 14 0 1 0-28 0c0 11 14 24 14 24Z"/><circle cx="24" cy="18" r="4"/>',
    chevron: '<path d="m4.5 7.5 5.5 5 5.5-5"/>',
    info: '<circle cx="24" cy="24" r="18"/><path d="M24 21v12m0-19h.01"/>',
    leaf: '<path d="M40 8C21 8 9 16 9 29c0 6 4 10 10 10C32 39 40 27 40 8Z"/><path d="M8 42c8-12 16-18 26-25"/>',
    locate: '<circle cx="24" cy="24" r="14"/><circle cx="24" cy="24" r="4"/><path d="M24 3v7m0 28v7M3 24h7m28 0h7"/>',
    cloud: '<path d="M12 35h23a9 9 0 0 0 1-18 13 13 0 0 0-25-2 10 10 0 0 0 1 20Z"/>',
    people: '<circle cx="18" cy="18" r="6"/><path d="M5 40c0-7 5-12 13-12s13 5 13 12M32 14a6 6 0 0 1 0 12m3 3c5 1 8 5 8 11"/>',
  }
  return `<svg class="map-symbol" viewBox="0 0 48 48" aria-hidden="true" focusable="false">${shapes[name] || shapes.info}</svg>`
}

export function renderMapPage() {
  return `
    <section class="page-intro map-intro"><p class="eyebrow">FARMER COMMUNITY · LIVE REPORTS</p><h1>Field signals<span>.</span></h1><p>See what growers are reporting nearby, share a field update, and connect through real local observations.</p></section>
    <section class="map-controls card">
      <label class="filter-select"><span id="map-crop-label">All crops</span><select id="map-crop-filter" aria-label="Filter map by crop"><option value="all">All crops</option><option>Tomato</option><option>Maize</option><option>Rice</option><option>Other crop</option></select><span class="filter-chevron">${mapIcon('chevron')}</span></label>
      <label class="filter-select"><span id="map-time-label">Last 30 days</span><select id="map-time-filter" aria-label="Choose time window"><option value="30" selected>Last 30 days</option><option value="90">Last 90 days</option></select><span class="filter-chevron">${mapIcon('chevron')}</span></label>
      <label class="filter-select"><span id="map-area-label">All areas</span><select id="map-area-filter" aria-label="Filter by district or area"><option value="all">All areas</option></select><span class="filter-chevron">${mapIcon('chevron')}</span></label>
      <button class="location-button" type="button" id="locate-me">${mapIcon('locate')} <span>Use my location</span></button>
    </section>
    <section class="map-top-stats" aria-label="Community report highlights"><article class="map-stat map-area-stat-top card"><span>AREAS REPORTING</span><strong id="map-area-count">—</strong><small>districts and areas in this view</small></article><article class="map-stat map-area-stat-top map-most-reported-top card"><span>MOST REPORTED</span><strong class="map-stat-text" id="map-common-issue">Waiting for data</strong><small id="map-common-crop">Based on shared reports</small></article></section>
    <section class="map-surface map-live-surface" aria-label="Live map of farmer observations in India"><div id="community-map" role="application" aria-label="Interactive map of India. Drag to pan, scroll or pinch to zoom, and click within India to choose the report location."></div><div class="map-status-pill" id="map-live-status"><i></i><span>Connecting to live reports…</span></div><div class="map-location-notice" id="map-location-notice" role="status" aria-live="polite" hidden></div><div class="map-pick-hint">Pan to report area · tap to pin</div><div class="map-zoom-controls" aria-label="Map controls"><button id="map-zoom-in" type="button" aria-label="Zoom in">+</button><button id="map-zoom-out" type="button" aria-label="Zoom out">−</button><button id="map-home" type="button" aria-label="Show all India">India</button></div><div class="map-tile-warning" id="map-tile-warning" hidden><span>Map style did not load.</span><button id="retry-map-tiles" type="button">Retry</button></div></section>
    <section class="map-community-layout">
      <section class="field-report-panel card"><div class="map-section-heading"><span class="map-section-icon">${mapIcon('pin')}</span><div><p class="eyebrow">ADD A FIELD SIGNAL</p><h2>Share what’s happening</h2></div></div><p class="map-form-intro">Help nearby growers notice a problem early. Reports are labeled as unverified observations.</p>
        <form id="community-report-form">
          <div class="map-form-row"><label>Crop<select name="crop" required><option value="Tomato">Tomato</option><option value="Maize">Maize</option><option value="Rice">Rice</option><option value="Other crop">Other crop</option></select></label><label>Field status<select name="fieldStatus"><option value="needs_attention">Needs attention</option><option value="monitoring">Monitoring</option><option value="recovering">Recovering</option></select></label></div>
          <label>What are you seeing?<input name="issue" maxlength="120" required placeholder="e.g. yellowing leaves, leaf spots"></label>
          <label>Your district / area<input name="area" maxlength="100" required placeholder="e.g. Nashik, Maharashtra"><small class="map-area-hint">This is the report label. The heatmap uses the pin location, not this text.</small></label>
          <label>Field notes<textarea name="details" maxlength="600" minlength="5" required rows="3" placeholder="Describe the symptoms, how many plants are affected, and when you noticed it…"></textarea></label>
          <div class="map-location-row"><button class="map-secondary-button" id="report-location-button" type="button">${mapIcon('locate')} <span>Use my location</span></button><button class="map-secondary-button" id="report-map-location-button" type="button">${mapIcon('pin')} <span>Choose on map</span></button><small id="report-location-status">Use GPS or choose the field location on the map.</small></div>
          <label class="map-consent"><input name="shareLocation" type="checkbox" required><span>Share this report with an approximate map pin (rounded to about 1 km). My exact GPS location is never published.</span></label>
          <label class="map-consent map-name-consent"><input name="showName" type="checkbox"><span>Show my name on this report. Leave unchecked to post as “Community grower.”</span></label>
          <button class="primary-button full-button" type="submit" id="submit-field-report">Share field report <span>→</span></button><p class="map-form-message" id="map-form-message" aria-live="polite"></p>
        </form>
      </section>
      <section class="community-feed-panel"><div class="community-feed-heading"><div><p class="eyebrow">FROM THE COMMUNITY</p><h2>Recent field reports</h2></div><button class="map-refresh-button" id="refresh-map" type="button" aria-label="Refresh community reports">↻</button></div><p class="community-feed-subtitle" id="map-last-updated">Loading real reports…</p><div class="community-feed" id="community-feed" aria-live="polite"><div class="feed-empty">Fetching shared reports…</div></div></section>
    </section>
    <section class="map-legend card"><span class="legend-key legend-attention"></span><span>Needs attention</span><span class="legend-key legend-monitoring"></span><span>Monitoring</span><span class="legend-key legend-recovering"></span><span>Recovering</span><span class="legend-info">${mapIcon('info')}</span><p class="crop-activity-note">Pin and heat colors follow the field status selected in each real community report. They show unverified reports, not confirmed outbreaks or acreage.</p></section>
    <section class="community-analysis card" aria-live="polite"><div class="community-analysis-head"><div><p class="eyebrow">SHARED FIELD SIGNALS</p><h2>Community analysis</h2></div><span id="community-analysis-count">Loading reports…</span></div><p class="community-analysis-note">Patterns summarize up to 500 matching, consented farmer reports returned by the service. These are descriptive community signals, not diagnoses, confirmed outbreaks, or a census of farms.</p><div class="community-analysis-grid"><div><h3>Frequently reported issues</h3><div id="community-issue-analysis" class="community-issue-analysis"><p>Loading shared observations…</p></div></div><div><h3>Field status mix</h3><div id="community-status-analysis" class="community-status-analysis"></div></div><div><h3>Reports by crop</h3><div id="community-crop-analysis" class="community-crop-analysis"></div></div><div><h3>Monthly report activity</h3><div id="community-period-analysis" class="community-period-analysis"></div><p id="community-period-note" class="community-analysis-footnote"></p></div></div><div class="report-trend-panel"><div class="report-analysis-heading"><div><h3>Issue movement</h3><small>Latest 30 days compared with the 30 days before · report counts only</small></div><span id="issue-trend-status">Waiting for data</span></div><div id="community-issue-trend" class="community-issue-trend"></div></div></section>
    <p class="map-disclaimer">Community reports are unverified observations, not confirmed outbreaks. Pin locations are approximate. Missing reports or empty areas do not mean a crop is disease-free. Crop activity reflects only reports shared in CO-PLANT; government surveillance data is not currently connected.</p>
    <section class="official-source-card card"><div><p class="eyebrow">OFFICIAL SURVEILLANCE</p><strong>Check verified government sources</strong><small>Open the National Pest Surveillance System or ISRO’s Bhuvan pest and disease portal.</small></div><div class="official-source-links"><a href="https://npss.dac.gov.in/" target="_blank" rel="noopener noreferrer">National Pest Surveillance System ↗</a><a href="https://bhuvan-app1.nrsc.gov.in/pest/pest.php" target="_blank" rel="noopener noreferrer">ISRO Bhuvan portal ↗</a></div></section>
`
}

export function mount(app, { getAccessToken = () => null } = {}) {
  clearInterval(refreshTimer)
  if (hashCleanup) window.removeEventListener('hashchange', hashCleanup)
  liveMap?.remove()
  liveMap = null
  const cropFilter = app.querySelector('#map-crop-filter')
  const timeFilter = app.querySelector('#map-time-filter')
  const areaFilter = app.querySelector('#map-area-filter')
  const feed = app.querySelector('#community-feed')
  const status = app.querySelector('#map-live-status span')
  let reportMarkers
  let heatmapCanvas
  let heatmapPoints = []
  let heatmapFrame = 0
  let myLocationMarker
  let selectedLocationMarker
  let userLocation = null
  let initialReportViewSet = false
  let userMovedMap = false
  let currentReports = []
  let allIndiaReports = []
  let indiaGeometry
  let indiaBounds

  const inRing = (latitude, longitude, ring) => {
    let inside = false
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i]
      const [xj, yj] = ring[j]
      if (((yi > latitude) !== (yj > latitude)) && longitude < ((xj - xi) * (latitude - yi)) / ((yj - yi) || Number.EPSILON) + xi) inside = !inside
    }
    return inside
  }
  const isInIndia = ({ lat, lon }) => {
    lat = Number(lat)
    lon = Number(lon)
    if (!indiaGeometry || !Number.isFinite(lat) || !Number.isFinite(lon)) return false
    const polygons = indiaGeometry.type === 'Polygon' ? [indiaGeometry.coordinates] : indiaGeometry.coordinates
    return polygons.some(rings => inRing(lat, lon, rings[0]) && !rings.slice(1).some(ring => inRing(lat, lon, ring)))
  }

  const drawHeatmap = () => {
    if (!liveMap || !heatmapCanvas) return
    const size = liveMap.getSize()
    const ratio = Math.max(1, window.devicePixelRatio || 1)
    const width = Math.max(1, Math.round(size.x * ratio))
    const height = Math.max(1, Math.round(size.y * ratio))
    if (heatmapCanvas.width !== width || heatmapCanvas.height !== height) {
      heatmapCanvas.width = width
      heatmapCanvas.height = height
    }
    const context = heatmapCanvas.getContext('2d')
    context.setTransform(ratio, 0, 0, ratio, 0, 0)
    context.clearRect(0, 0, size.x, size.y)
    for (const item of heatmapPoints) {
      const point = liveMap.latLngToContainerPoint([item.lat, item.lon])
      const color = item.fieldStatus === 'needs_attention' ? [220, 66, 53]
        : item.fieldStatus === 'recovering' ? [36, 132, 75]
          : [238, 184, 48]
      const radius = Math.min(72, 48 + Math.sqrt(item.reports - 1) * 10)
      const gradient = context.createRadialGradient(point.x, point.y, 2, point.x, point.y, radius)
      gradient.addColorStop(0, `rgba(${color.join(',')},.82)`)
      gradient.addColorStop(.28, `rgba(${color.join(',')},.56)`)
      gradient.addColorStop(.68, `rgba(${color.join(',')},.23)`)
      gradient.addColorStop(1, `rgba(${color.join(',')},0)`)
      context.fillStyle = gradient
      context.beginPath()
      context.arc(point.x, point.y, radius, 0, Math.PI * 2)
      context.fill()
    }
  }
  const scheduleHeatmapDraw = () => {
    if (heatmapFrame) return
    heatmapFrame = window.requestAnimationFrame(() => {
      heatmapFrame = 0
      drawHeatmap()
    })
  }

  const initMap = async () => {
    try {
      if (!app.isConnected || !app.querySelector('#community-map')) return
      liveMap = L.map('community-map', { zoomControl: false, scrollWheelZoom: true, doubleClickZoom: true, touchZoom: true, keyboard: true, maxBounds: [[5.5, 67], [38, 98]], maxBoundsViscosity: 0.9, minZoom: 3.5, maxZoom: 16, zoomAnimation: true, zoomSnap: 0.25, zoomDelta: 0.5, wheelPxPerZoomLevel: 80 })
      liveMap.on('dragstart', () => { userMovedMap = true })
      liveMap.on('zoomstart', event => { if (event.originalEvent) userMovedMap = true })
      // Show the map immediately while the optional India outline downloads.
      liveMap.setView([22.5, 79], 5.2, { animate: false })
      // Use Leaflet's raster tiles directly. This avoids a blank canvas when the
      // remote vector style/worker fails to load on a device or network.
      const baseTiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        minZoom: 3,
        maxZoom: 19,
        subdomains: 'abc',
        crossOrigin: true,
        keepBuffer: 1,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>',
      }).addTo(liveMap)
      heatmapCanvas = document.createElement('canvas')
      heatmapCanvas.className = 'crop-heatmap-canvas'
      heatmapCanvas.setAttribute('aria-hidden', 'true')
      liveMap.getContainer().appendChild(heatmapCanvas)
      liveMap.on('move zoom resize', scheduleHeatmapDraw)
      const tileWarning = app.querySelector('#map-tile-warning')
      let tileErrors = 0
      baseTiles.on('tileerror', () => {
        tileErrors += 1
        if (tileErrors >= 2 && tileWarning) tileWarning.hidden = false
      })
      baseTiles.on('tileload', () => {
        tileErrors = 0
        if (tileWarning) tileWarning.hidden = true
      })
      app.querySelector('#retry-map-tiles')?.addEventListener('click', () => {
        tileErrors = 0
        if (tileWarning) tileWarning.hidden = true
        baseTiles.redraw()
      })

      const boundaryResponse = await fetch('/india-boundary.geojson')
      if (!boundaryResponse.ok) throw new Error('India boundary data could not be loaded.')
      const boundary = await boundaryResponse.json()
      indiaGeometry = boundary.features?.find(feature => feature.properties?.iso_a3 === 'IND')?.geometry
      if (!indiaGeometry) throw new Error('India boundary data is invalid.')
      const indiaLayer = L.geoJSON(boundary, { style: { color: '#426b43', weight: 2, opacity: 0.9, fill: false, interactive: false } })
      indiaBounds = indiaLayer.getBounds()
      // Keep the map focused on India with bounds and an outline. A giant
      // even-odd polygon mask can render as an opaque sheet in some browsers.
      indiaLayer.addTo(liveMap)
      liveMap.fitBounds(indiaBounds, { padding: [28, 28], maxZoom: 5.2, animate: false })
      // Reuse location only if the user has already granted permission; never trigger a prompt on page load.
      if (navigator.permissions?.query) {
        navigator.permissions.query({ name: 'geolocation' }).then(permission => {
          if (permission.state !== 'granted') return
          getLocation(coords => {
            if (!coords || !liveMap || !isInIndia(coords)) return
            userLocation = coords
            showLocalLocation(coords)
          })
        }).catch(() => {})
      }
      app.querySelector('#map-zoom-in')?.addEventListener('click', () => liveMap?.zoomIn(0.75, { animate: true }))
      app.querySelector('#map-zoom-out')?.addEventListener('click', () => liveMap?.zoomOut(0.75, { animate: true }))
      app.querySelector('#map-home')?.addEventListener('click', () => { if (liveMap && indiaBounds) liveMap.fitBounds(indiaBounds, { padding: [28, 28], maxZoom: 5.2, animate: true, duration: 0.7 }) })
      reportMarkers = L.layerGroup().addTo(liveMap)
      scheduleHeatmapDraw()
      liveMap.on('click', event => {
        if (!isInIndia({ lat: event.latlng.lat, lon: event.latlng.lng })) {
          const locationStatus = app.querySelector('#report-location-status')
          if (locationStatus) locationStatus.textContent = 'Choose a point inside India to place a field pin.'
          return
        }
        userLocation = { lat: event.latlng.lat, lon: event.latlng.lng }
        showLocalLocation(userLocation, { selected: true })
        const locationNotice = app.querySelector('#map-location-notice')
        const reportArea = app.querySelector('#community-report-form [name=area]').value.trim()
        if (locationNotice) {
          locationNotice.hidden = false
          locationNotice.textContent = reportArea
            ? `Report pin set for ${reportArea}. This point determines where the heatmap appears.`
            : 'Report pin selected. This point determines where the heatmap appears.'
        }
        const locationButton = app.querySelector('#report-location-button span')
        const locationStatus = app.querySelector('#report-location-status')
        if (locationButton) locationButton.textContent = 'Map location ready'
        if (locationStatus) locationStatus.textContent = 'Map pin selected. This is where your report will appear in the heatmap.'
        const useButton = app.querySelector('#locate-me span')
        if (useButton) useButton.textContent = 'Location selected on map'
      })
      setTimeout(() => liveMap?.invalidateSize(), 100)
      loadReports()
      detectMyLocation()
    } catch (error) {
      status.textContent = error.message
      app.querySelector('#map-live-status').classList.add('map-status-error')
    }
  }

  const renderFeed = reports => {
    if (!reports.length) {
      feed.innerHTML = '<div class="feed-empty"><span class="feed-empty-mark">⌖</span><strong>No shared field reports in this view yet.</strong><p>This area has no reports for the selected filters. Missing reports do not mean a problem is absent.</p></div>'
      return
    }
    feed.innerHTML = reports.slice(0, 30).map(report => {
      const date = new Date(report.created_at)
      const relative = Number.isNaN(date.getTime()) ? '' : new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' }).format(-Math.max(0, Math.round((Date.now() - date.getTime()) / 86400000)), 'day')
      const stateLabel = { needs_attention: 'Needs attention', monitoring: 'Monitoring', recovering: 'Recovering' }[report.field_status] || 'Observation'
      return `<article class="community-report"><div class="report-header"><span class="report-crop">${escapeHTML(report.crop)}</span><span class="report-state report-state-${escapeHTML(report.field_status)}">${escapeHTML(stateLabel)}</span></div><strong class="report-issue">${escapeHTML(report.issue)}</strong><p>${escapeHTML(report.details)}</p><div class="report-meta"><span>${mapIcon('pin')} ${escapeHTML(report.area_name)}</span><span>${mapIcon('people')} ${escapeHTML(report.grower)}</span><time>${escapeHTML(relative)}</time></div><small class="report-unverified">Grower-reported · not verified</small></article>`
    }).join('')
  }

  const renderMarkers = reports => {
    if (!reportMarkers) return
    reportMarkers.clearLayers()
    const byPoint = new Map()
    reports.forEach(report => {
      const latitude = Number(report.latitude)
      const longitude = Number(report.longitude)
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return
      const key = `${latitude},${longitude}`
      const rows = byPoint.get(key) || []
      rows.push(report)
      byPoint.set(key, rows)
    })
    for (const [key, rows] of byPoint) {
      const [lat, lon] = key.split(',').map(Number)
      const counts = rows.reduce((total, item) => {
        const fieldStatus = ['needs_attention', 'monitoring', 'recovering'].includes(item.field_status) ? item.field_status : 'monitoring'
        total[fieldStatus] = (total[fieldStatus] || 0) + 1
        return total
      }, {})
      const color = counts.needs_attention >= Math.max(counts.monitoring || 0, counts.recovering || 0)
        ? '#dc4235'
        : (counts.recovering || 0) > (counts.monitoring || 0) ? '#24844b' : '#eeb830'
      const glow = L.circle([lat, lon], { radius: Math.min(1600, 500 + rows.length * 190), color, weight: 1, opacity: .48, fillColor: color, fillOpacity: .16, interactive: false }).addTo(reportMarkers)
      L.circleMarker([lat, lon], { radius: Math.min(13, 6 + rows.length), color: '#fff', weight: 2, fillColor: color, fillOpacity: .96 }).bindPopup(`<strong>${rows.length} farmer ${rows.length === 1 ? 'report' : 'reports'}</strong><br>${escapeHTML(rows.map(item => item.area_name).filter((name, index, all) => all.indexOf(name) === index).join(', '))}<br><small>Unverified community observations</small>`).addTo(reportMarkers)
      void glow
    }
  }

  const renderHeatmap = reports => {
    const cells = new Map()
    for (const report of reports) {
      const latitude = Number(report.latitude)
      const longitude = Number(report.longitude)
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) continue
      // Group coarse, already-rounded community pins into ~20 km cells. Only observed rows contribute.
      const latCell = Math.floor(latitude * 5)
      const lonCell = Math.floor(longitude * 5)
      const key = `${latCell}:${lonCell}`
      const cell = cells.get(key) || { latTotal: 0, lonTotal: 0, reports: 0, statuses: {} }
      cell.latTotal += latitude
      cell.lonTotal += longitude
      cell.reports += 1
      const fieldStatus = ['needs_attention', 'monitoring', 'recovering'].includes(report.field_status) ? report.field_status : 'monitoring'
      cell.statuses[fieldStatus] = (cell.statuses[fieldStatus] || 0) + 1
      cells.set(key, cell)
    }
    heatmapPoints = [...cells.values()].map(cell => {
      const fieldStatus = Object.entries(cell.statuses).sort((a, b) => b[1] - a[1])[0]?.[0] || 'monitoring'
      return { lat: cell.latTotal / cell.reports, lon: cell.lonTotal / cell.reports, reports: cell.reports, fieldStatus }
    })
    scheduleHeatmapDraw()
  }

  const filters = () => ({ crop: cropFilter.value, days: timeFilter.value, area: areaFilter.value })
  const renderReportComparisons = reports => {
    const cropRoot = app.querySelector('#community-crop-analysis')
    const periodRoot = app.querySelector('#community-period-analysis')
    const periodNote = app.querySelector('#community-period-note')
    const trendRoot = app.querySelector('#community-issue-trend')
    const trendStatus = app.querySelector('#issue-trend-status')
    if (!cropRoot || !periodRoot || !periodNote || !trendRoot || !trendStatus) return

    const cropCounts = reports.reduce((counts, report) => {
      const crop = String(report.crop || 'Other').trim()
      counts.set(crop, (counts.get(crop) || 0) + 1)
      return counts
    }, new Map())
    const cropRows = [...cropCounts].sort((a, b) => b[1] - a[1])
    const maxCrop = Math.max(1, cropRows[0]?.[1] || 1)
    cropRoot.innerHTML = cropRows.length ? cropRows.map(([crop, amount]) => `<div class="community-analysis-row"><span title="${escapeHTML(crop)}">${escapeHTML(crop)}</span><i><b style="width:${Math.max(7, amount / maxCrop * 100)}%"></b></i><strong>${amount}</strong></div>`).join('') : '<p>No crop reports in this view.</p>'

    const now = Date.now()
    const selected = filters()
    const history = allIndiaReports.filter(report => (selected.crop === 'all' || report.crop === selected.crop)
      && (selected.area === 'all' || String(report.area_name || '').toLocaleLowerCase() === selected.area.toLocaleLowerCase()))
    const datedHistory = history.map(report => ({ report, time: new Date(report.created_at).getTime() })).filter(item => Number.isFinite(item.time))
    const periodCounts = [0, 1, 2].map(period => datedHistory.filter(({ time }) => time >= now - (period + 1) * 30 * 86400000 && time < now - period * 30 * 86400000).length)
    const maxPeriod = Math.max(1, ...periodCounts)
    periodRoot.innerHTML = periodCounts.map((amount, index) => `<div class="period-analysis-row"><span>${['Last 30 days', 'Previous 30 days', '60–90 days ago'][index]}</span><i><b style="width:${Math.max(amount ? 7 : 0, amount / maxPeriod * 100)}%"></b></i><strong>${amount}</strong></div>`).join('')
    const periodDelta = periodCounts[0] - periodCounts[1]
    periodNote.textContent = periodDelta > 0 ? `${periodDelta} more reports than the previous 30-day period.` : periodDelta < 0 ? `${Math.abs(periodDelta)} fewer reports than the previous 30-day period.` : 'Same report count as the previous 30-day period.'

    const issueCounts = new Map()
    for (const { report, time } of datedHistory) {
      const original = String(report.issue || '').trim()
      const normalized = original.toLocaleLowerCase().replace(/\s+/g, ' ')
      if (!normalized) continue
      const entry = issueCounts.get(normalized) || { name: original, recent: 0, previous: 0 }
      if (time >= now - 30 * 86400000) entry.recent += 1
      else if (time >= now - 60 * 86400000) entry.previous += 1
      issueCounts.set(normalized, entry)
    }
    const movingIssues = [...issueCounts.values()].filter(item => item.recent || item.previous)
      .sort((a, b) => Math.abs((b.recent - b.previous)) - Math.abs((a.recent - a.previous)) || b.recent - a.recent)
      .slice(0, 5)
    trendStatus.textContent = movingIssues.length ? `Top ${movingIssues.length} compared` : 'No reports compared'
    trendRoot.innerHTML = movingIssues.length
      ? movingIssues.map(item => {
        const movement = item.recent > item.previous ? 'More reports' : item.recent < item.previous ? 'Fewer reports' : 'No change'
        const trendClass = item.recent > item.previous ? 'trend-up' : item.recent < item.previous ? 'trend-down' : 'trend-flat'
        return `<div class="issue-trend-row"><strong title="${escapeHTML(item.name)}">${escapeHTML(item.name)}</strong><span>${item.recent} now · ${item.previous} prior</span><small class="${trendClass}">${movement}</small></div>`
      }).join('')
      : '<p>No issue reports in the two most recent 30-day periods.</p>'
  }
  const renderCommunityAnalysis = reports => {
    const count = app.querySelector('#community-analysis-count')
    const issueRoot = app.querySelector('#community-issue-analysis')
    const statusRoot = app.querySelector('#community-status-analysis')
    if (!count || !issueRoot || !statusRoot) return
    count.textContent = `${reports.length} shared ${reports.length === 1 ? 'report' : 'reports'}`
    renderReportComparisons(reports)
    if (!reports.length) {
      issueRoot.innerHTML = '<p>No shared issues match these filters yet.</p>'
      statusRoot.innerHTML = '<p>No field-status data in this view.</p>'
      return
    }
    const issueCounts = reports.reduce((counts, report) => {
      const issue = String(report.issue || '').trim()
      if (issue) counts.set(issue, (counts.get(issue) || 0) + 1)
      return counts
    }, new Map())
    const issueRows = [...issueCounts].sort((a, b) => b[1] - a[1]).slice(0, 5)
    const topIssueCount = Math.max(1, issueRows[0]?.[1] || 1)
    issueRoot.innerHTML = issueRows.map(([issue, amount]) => `<div class="community-analysis-row"><span title="${escapeHTML(issue)}">${escapeHTML(issue)}</span><i><b style="width:${Math.max(7, amount / topIssueCount * 100)}%"></b></i><strong>${amount}</strong></div>`).join('')
    const labels = { needs_attention: ['Needs attention', '#dc4235'], monitoring: ['Monitoring', '#eeb830'], recovering: ['Recovering', '#24844b'] }
    const stateCounts = reports.reduce((counts, report) => {
      const state = labels[report.field_status] ? report.field_status : 'monitoring'
      counts[state] = (counts[state] || 0) + 1
      return counts
    }, {})
    statusRoot.innerHTML = Object.entries(labels).map(([key, [label, color]]) => {
      const amount = stateCounts[key] || 0
      const percent = Math.round(amount / reports.length * 100)
      return `<div class="community-status-row"><span><i style="--status-color:${color}"></i>${label}</span><strong>${amount} <small>${percent}%</small></strong><div><b style="--status-color:${color};width:${percent}%"></b></div></div>`
    }).join('')
  }
  const showLocalLocation = (coords, { selected = false } = {}) => {
    if (!liveMap) return
    if (!isInIndia(coords)) return
    const previousMarker = selected ? selectedLocationMarker : myLocationMarker
    if (previousMarker) liveMap.removeLayer(previousMarker)
    const label = selected ? 'Pin selected' : 'You are here'
    const markerClass = selected ? 'you-are-here-marker selected-location-marker' : 'you-are-here-marker'
    const userIcon = L.divIcon({ className: markerClass, html: `<span class="you-are-here-dot"><i></i></span><span class="you-are-here-label">${label}</span>`, iconSize: [150, 38], iconAnchor: [11, 11] })
    const marker = L.marker([coords.lat, coords.lon], { icon: userIcon, keyboard: true, title: label, alt: label })
      .bindPopup(`<strong>${label}</strong><br><small>${selected ? 'This approximate field pin stays on this device until you share a report.' : 'Your location is visible only on this device until you choose to share a field report.'}</small>`)
      .addTo(liveMap)
      .setZIndexOffset(selected ? 1000 : 1100)
    if (selected) selectedLocationMarker = marker
    else myLocationMarker = marker
  }
  const loadReports = async () => {
    try {
      const selectedFilters = filters()
      const query = new URLSearchParams({ crop: 'all', days: '90', area: 'all' })
      const timeoutSignal = typeof AbortSignal.timeout === 'function' ? AbortSignal.timeout(30000) : undefined
      const response = await fetch(`/api/community/reports?${query}`, { cache: 'no-store', signal: timeoutSignal })
      const result = await response.json()
      if (!response.ok) throw new Error(result.error || 'Community reports unavailable.')
      allIndiaReports = (result.reports || []).map(report => ({
        ...report,
        latitude: Number(report.latitude),
        longitude: Number(report.longitude),
      })).filter(report => isInIndia({ lat: report.latitude, lon: report.longitude }))
      if (!initialReportViewSet && !userMovedMap && liveMap && allIndiaReports.length) {
        const reportBounds = L.latLngBounds(allIndiaReports.map(report => [report.latitude, report.longitude]))
        if (userLocation) reportBounds.extend([userLocation.lat, userLocation.lon])
        liveMap.fitBounds(reportBounds, { padding: [70, 70], maxZoom: 13, animate: false })
        initialReportViewSet = true
      }
      const selectedPeriodStart = Date.now() - Number(selectedFilters.days) * 86400000
      const periodReports = allIndiaReports.filter(report => new Date(report.created_at).getTime() >= selectedPeriodStart)
      currentReports = periodReports.filter(report => (selectedFilters.crop === 'all' || report.crop === selectedFilters.crop)
        && (selectedFilters.area === 'all' || String(report.area_name || '').toLocaleLowerCase() === selectedFilters.area.toLocaleLowerCase()))
      const countBy = key => currentReports.reduce((counts, report) => {
        const value = String(report[key] || '').trim()
        if (value) counts.set(value, (counts.get(value) || 0) + 1)
        return counts
      }, new Map())
      const mostReported = counts => [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0]
      const areaNames = [...new Set(periodReports.map(report => report.area_name).filter(Boolean))].sort()
      app.querySelector('#map-area-count').textContent = areaNames.length
      const commonIssue = mostReported(countBy('issue'))
      const commonCrop = mostReported(countBy('crop'))
      app.querySelector('#map-common-issue').textContent = commonIssue || 'No reports yet'
      app.querySelector('#map-common-crop').textContent = commonCrop ? `Most reported crop: ${commonCrop}` : 'Based on shared reports'
      const oldArea = areaFilter.value
      const areas = areaNames
      areaFilter.innerHTML = '<option value="all">All areas</option>' + areas.map(name => `<option value="${escapeHTML(name)}">${escapeHTML(name)}</option>`).join('')
      if (areas.includes(oldArea)) areaFilter.value = oldArea
      app.querySelector('#map-area-label').textContent = areaFilter.value === 'all' ? 'All areas' : areaFilter.value
      renderFeed(currentReports)
      renderCommunityAnalysis(currentReports)
      renderMarkers(currentReports)
      renderHeatmap(currentReports)
      status.textContent = `${currentReports.length} live community ${currentReports.length === 1 ? 'report' : 'reports'} · refreshes every 30 seconds`
      app.querySelector('#map-live-status').classList.toggle('map-status-empty', currentReports.length === 0)
      app.querySelector('#map-last-updated').textContent = `Updated ${new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(result.refreshedAt))} · auto-refreshes every 30 seconds`
    } catch (error) {
      status.textContent = 'Could not reach the live report service.'
      app.querySelector('#map-last-updated').textContent = error.message
      feed.innerHTML = '<div class="feed-empty"><strong>Live reports unavailable</strong><p>Connect to the CO-PLANT API and database to load current community reports.</p></div>'
    }
  }

  const updateFilterLabels = () => {
    app.querySelector('#map-crop-label').textContent = cropFilter.options[cropFilter.selectedIndex].text
    app.querySelector('#map-time-label').textContent = timeFilter.options[timeFilter.selectedIndex].text
    app.querySelector('#map-area-label').textContent = areaFilter.options[areaFilter.selectedIndex].text
    loadReports()
  }
  cropFilter.addEventListener('change', updateFilterLabels)
  timeFilter.addEventListener('change', updateFilterLabels)
  areaFilter.addEventListener('change', loadReports)
  app.querySelector('#refresh-map').addEventListener('click', loadReports)

  const getLocation = onSuccess => {
    if (!window.isSecureContext) { onSuccess(null, 'Location requires a secure page. Use localhost on this device or open the app over HTTPS.'); return }
    if (!navigator.geolocation) { onSuccess(null, 'This device does not provide location access.'); return }
    navigator.geolocation.getCurrentPosition(position => onSuccess({ lat: position.coords.latitude, lon: position.coords.longitude }), error => onSuccess(null, error.code === 1
      ? 'Location is blocked. Open this site’s browser permissions, set Location to Allow, then retry.'
      : 'GPS could not find your device. Tap the map to choose your area or try again.'), { enableHighAccuracy: false, timeout: 12000, maximumAge: 300000 })
  }

  const detectMyLocation = () => {
    const notice = app.querySelector('#map-location-notice')
    if (notice) { notice.hidden = false; notice.textContent = 'Finding your location…' }
    getLocation((coords, error) => {
      if (!app.isConnected) return
      if (!coords) {
        if (notice) notice.textContent = `${error || 'Location is unavailable.'} Then tap “Use my location”.`
        return
      }
      if (!isInIndia(coords)) {
        if (notice) notice.textContent = 'Your location is outside India, the area shown on this map.'
        return
      }
      userLocation = coords
      showLocalLocation(coords)
      liveMap?.flyTo([coords.lat, coords.lon], Math.max(14, liveMap.getZoom()), { animate: true, duration: 1.1 })
      if (notice) notice.textContent = 'You are here · your location stays on this device unless you share a report.'
    })
  }

  app.querySelector('#locate-me').addEventListener('click', () => {
    const label = app.querySelector('#locate-me span')
    label.textContent = 'Locating…'
    getLocation((coords, error) => {
      if (!coords) {
        label.textContent = 'Use my location'
        const notice = app.querySelector('#map-location-notice')
        if (notice) { notice.hidden = false; notice.textContent = `${error || 'Could not access location.'} Then tap “Use my location” again.` }
        return
      }
      if (!isInIndia(coords)) { label.textContent = 'Use my location'; app.querySelector('#map-live-status').classList.add('map-status-error'); status.textContent = 'Your current location appears to be outside India, which is the area shown on this map.'; return }
      userLocation = coords
      if (liveMap) liveMap.setView([coords.lat, coords.lon], 14)
      showLocalLocation(coords)
      const notice = app.querySelector('#map-location-notice')
      if (notice) { notice.hidden = false; notice.textContent = 'You are here · your location stays on this device unless you share a report.' }
      label.textContent = 'Center on my area'
      setTimeout(() => { if (label.isConnected) label.textContent = 'Use my location' }, 3000)
    })
  })

  app.querySelector('#report-location-button').addEventListener('click', () => {
    const label = app.querySelector('#report-location-button span')
    label.textContent = 'Getting location…'
    getLocation((coords, error) => {
      if (!coords) { label.textContent = 'Try GPS again'; app.querySelector('#report-location-status').textContent = `${error} You can also tap your approximate area on the map.`; return }
      if (!isInIndia(coords)) { label.textContent = 'Get approximate location'; app.querySelector('#report-location-status').textContent = 'This map accepts field pins within India.'; return }
      userLocation = coords
      label.textContent = 'Approximate location ready'
      app.querySelector('#report-location-status').textContent = 'Location stays on this device until you submit with sharing checked.'
      const notice = app.querySelector('#map-location-notice')
      if (notice) { notice.hidden = false; notice.textContent = 'You are here · your location stays on this device unless you share a report.' }
      if (liveMap) liveMap.setView([coords.lat, coords.lon], 9)
      showLocalLocation(coords)
    })
  })

  app.querySelector('#report-map-location-button').addEventListener('click', () => {
    const area = app.querySelector('#community-report-form [name=area]').value.trim()
    // Choosing the map makes the user place a fresh pin; don't silently retain GPS coordinates.
    userLocation = null
    if (selectedLocationMarker) liveMap?.removeLayer(selectedLocationMarker)
    selectedLocationMarker = null
    if (liveMap && indiaBounds) liveMap.fitBounds(indiaBounds, { padding: [28, 28], maxZoom: 5.2, animate: true, duration: 0.7 })
    app.querySelector('#report-location-status').textContent = 'Tap the map at the field location to set a new report pin.'
    app.querySelector('#report-location-button span').textContent = 'Use my location'
    const notice = app.querySelector('#map-location-notice')
    if (notice) {
      notice.hidden = false
      notice.textContent = area
        ? `Map reset to India. Zoom in to ${area}, then tap the field location to place this report pin.`
        : 'Map reset to India. Zoom in to the field location, then tap the map to place this report pin.'
    }
    app.querySelector('.map-live-surface')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    window.setTimeout(() => liveMap?.invalidateSize(), 300)
  })

  app.querySelector('#community-report-form').addEventListener('submit', async event => {
    event.preventDefault()
    const reportForm = event.currentTarget
    const message = app.querySelector('#map-form-message')
    const button = app.querySelector('#submit-field-report')
    const token = getAccessToken()
    if (!token) { message.innerHTML = 'Please <a href="#login">sign in</a> to share a report.'; return }
    if (!userLocation) { message.textContent = 'Use “Use my location” or choose the report point on the map before submitting.'; return }
    const form = new FormData(reportForm)
    if (!form.get('shareLocation')) { message.textContent = 'Check the approximate-location consent before sharing.'; return }
    button.disabled = true
    message.textContent = 'Sharing your field report…'
    try {
      const approximate = { lat: Math.round(userLocation.lat * 100) / 100, lon: Math.round(userLocation.lon * 100) / 100 }
      const response = await fetch('/api/community/reports', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ crop: form.get('crop'), fieldStatus: form.get('fieldStatus'), issue: form.get('issue'), area: form.get('area'), details: form.get('details'), latitude: approximate.lat, longitude: approximate.lon, shareLocation: true, showName: Boolean(form.get('showName')) }) })
      const result = await response.json()
      if (!response.ok) throw new Error(result.error || 'Could not share this report.')
      message.textContent = 'Report shared with an approximate map pin. It is labeled unverified.'
      reportForm.reset()
      userLocation = null
      if (selectedLocationMarker) liveMap?.removeLayer(selectedLocationMarker)
      selectedLocationMarker = null
      app.querySelector('#report-location-status').textContent = 'Location removed after sharing.'
      app.querySelector('#report-location-button span').textContent = 'Use my location'
      await loadReports()
    } catch (error) { message.textContent = error.message }
    finally { button.disabled = false }
  })

  initMap()
  loadReports()
  refreshTimer = setInterval(loadReports, 30000)
  hashCleanup = () => {
    if (location.hash !== '#map') {
      clearInterval(refreshTimer)
      liveMap?.remove()
      liveMap = null
      heatmapCanvas = null
      if (heatmapFrame) window.cancelAnimationFrame(heatmapFrame)
      heatmapFrame = 0
      window.removeEventListener('hashchange', hashCleanup)
      hashCleanup = null
    }
  }
  window.addEventListener('hashchange', hashCleanup)
}
