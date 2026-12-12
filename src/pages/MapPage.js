const mapIcon = name => {
  const shapes = {
    pin: '<path d="M24 42s14-13 14-24a14 14 0 1 0-28 0c0 11 14 24 14 24Z"/><circle cx="24" cy="18" r="4"/>',
    chevron: '<path d="m4.5 7.5 5.5 5 5.5-5"/>',
    info: '<circle cx="24" cy="24" r="18"/><path d="M24 21v12m0-19h.01"/>',
    leaf: '<path d="M40 8C21 8 9 16 9 29c0 6 4 10 10 10C32 39 40 27 40 8Z"/><path d="M8 42c8-12 16-18 26-25"/>'
  }
  return `<svg class="map-symbol" viewBox="0 0 48 48" aria-hidden="true" focusable="false">${shapes[name]}</svg>`
}

export function renderMapPage() {
  return `
    <section class="page-intro map-intro"><p class="eyebrow">COMMUNITY FIELD SIGNALS</p><h1>Growers nearby<span>.</span></h1><p>Explore crop observations shared by growers in your community.</p></section>
    <section class="map-controls card"><label class="filter-select"><span id="map-crop-label">All crops</span><select id="map-crop-filter" aria-label="Filter map by crop"><option value="all">All crops</option><option value="Tomato">Tomato</option><option value="Maize">Maize</option><option value="Rice">Rice</option><option value="Other crop">Other crop</option></select><span class="filter-chevron">${mapIcon('chevron')}</span></label><label class="filter-select"><span id="map-time-label">Last 30 days</span><select id="map-time-filter" aria-label="Choose time window"><option value="30">Last 30 days</option><option value="7">Last 7 days</option><option value="90">Last 90 days</option></select><span class="filter-chevron">${mapIcon('chevron')}</span></label><button class="location-button" type="button" id="locate-me">${mapIcon('pin')} <span>Use my location</span></button></section>
    <section class="map-surface" aria-label="Community reports map"><div class="map-grid"></div><div class="map-empty"><span class="map-empty-icon">${mapIcon('pin')}</span><strong>Community map preview</strong><p>Shared crop reports will appear here when the live map service is connected.</p><small id="map-scope-message">No reports are currently loaded for this area.</small></div><div class="map-credit">C-PLANT · COMMUNITY MAP</div></section>
    <section class="map-legend card"><span class="legend-info">${mapIcon('info')}</span><span>Report density appears when live data is available.</span></section>
    <p class="map-disclaimer">Reports reflect community observations, not confirmed diagnoses. No reports in an area does not mean plants are disease-free.</p>`
}

export function mount(app) {
  const cropFilter = app.querySelector('#map-crop-filter')
  const timeFilter = app.querySelector('#map-time-filter')
  const updateFilters = () => {
    app.querySelector('#map-crop-label').textContent = cropFilter.options[cropFilter.selectedIndex].text
    app.querySelector('#map-time-label').textContent = timeFilter.options[timeFilter.selectedIndex].text
    const crop = cropFilter.value === 'all' ? 'No' : `No ${cropFilter.options[cropFilter.selectedIndex].text.toLowerCase()}`
    app.querySelector('#map-scope-message').textContent = `${crop} reports are currently loaded for this ${timeFilter.value}-day view.`
  }
  cropFilter.addEventListener('change', updateFilters)
  timeFilter.addEventListener('change', updateFilters)
  app.querySelector('#locate-me').addEventListener('click', () => {
    const button = app.querySelector('#locate-me span')
    if (!navigator.geolocation) { button.textContent = 'Location unavailable'; return }
    button.textContent = 'Requesting location…'
    navigator.geolocation.getCurrentPosition(() => { button.textContent = 'Location ready'; }, () => { button.textContent = 'Location permission needed'; }, { enableHighAccuracy: false, timeout: 10000 })
  })
}
