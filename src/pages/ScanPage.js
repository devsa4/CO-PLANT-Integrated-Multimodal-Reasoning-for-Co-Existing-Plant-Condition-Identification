import { saveFieldJournalEntry } from '../data/fieldJournal.js'
import tomatoArt from '../assets/crops/tomato.svg'
import maizeArt from '../assets/crops/maize.svg'
import riceArt from '../assets/crops/rice.svg'
import orchardPhoto from '../assets/auth-orchard.jpg'

const cropPhotos = {
  Tomato: [tomatoArt, 'Illustration of a tomato plant with ripe fruit'],
  Maize: [maizeArt, 'Illustration of a maize stalk and ear of corn'],
  Rice: [riceArt, 'Illustration of a rice plant with grain'],
}
const cropPicture = crop => cropPhotos[crop]
  ? `<img class="crop-picture" src="${cropPhotos[crop][0]}" alt="${cropPhotos[crop][1]}">`
  : `<span class="crop-picture crop-picture-generic">${fieldIcon('leaf')}</span>`

const fieldIcon = (name, className = '') => {
  const shapes = {
    tomato: '<path d="M24 15c-1-5-5-7-9-7 1 4 4 7 9 8m0-1c1-5 5-7 9-7-1 4-4 7-9 8M24 15v4"/><path d="M23 18c-7-5-16 0-16 10a17 17 0 0 0 34 0c0-10-10-15-18-10Z"/>',
    maize: '<path d="M24 5c-8 0-12 9-12 20s5 18 12 18 12-7 12-18S32 5 24 5Z"/><path d="M12 25c-4 8-1 15 8 18m16-18c4 8 1 15-8 18M18 12h12M15 19h18M15 27h18M17 35h14"/>',
    rice: '<path d="M24 43V17m0 12-10-8m10 2 10-9m-10 23 11-8M24 34 13 29"/><path d="M14 19c-4-1-6-4-6-8 5 0 8 3 8 7m16-7c0-4 3-7 8-7 0 5-3 8-7 9M35 26c1-4 4-6 8-6 0 5-3 8-7 8M12 28c-4 0-7-3-8-7 5 0 8 2 9 6"/>',
    other: '<path d="M24 8v32M8 24h32"/>',
    leaf: '<path d="M40 8C21 8 9 16 9 29c0 6 4 10 10 10C32 39 40 27 40 8Z"/><path d="M8 42c8-12 16-18 26-25"/>',
    journal: '<path d="M13 7h21l5 5v29H13zM34 7v7h7M19 21h14M19 28h14M19 35h9"/><path d="M9 12v32h26"/>',
    map: '<path d="M24 42s14-13 14-24a14 14 0 1 0-28 0c0 11 14 24 14 24Z"/><circle cx="24" cy="18" r="4"/>',
    spark: '<path d="M24 5c1.5 10 5 13.5 15 15-10 1.5-13.5 5-15 15-1.5-10-5-13.5-15-15C19 18.5 22.5 15 24 5Z"/><path d="m39 31 1.5 5.5L46 38l-5.5 1.5L39 45l-1.5-5.5L32 38l5.5-1.5L39 31Z"/>'
  }
  return `<svg class="field-icon ${className}" viewBox="0 0 48 48" aria-hidden="true" focusable="false">${shapes[name]}</svg>`
}

const escapeHTML = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])

export function renderScanPage({ user } = {}) {
  const firstName = user?.name?.trim().split(/\s+/)[0]
  const welcomeLabel = firstName ? `WELCOME, ${escapeHTML(firstName)}` : 'YOUR GROWING SEASON, IN FOCUS'
  return `
    <section class="welcome-row"><div><p class="eyebrow">${welcomeLabel}</p><h1>Grow with<br><span>good insight.</span></h1><p class="hero-subtitle">A clearer picture of plant health starts with one small check.</p></div><div class="season-card glass-card"><div class="season-card-heading"><img class="season-photo" src="${orchardPhoto}" alt="Grower harvesting in an orchard"><span class="step-label">FROM THE FIELD</span></div><strong>Look closer.<br>Grow stronger.</strong><small>Start with a leaf or soil reading.</small></div></section>
    <section class="scan-card card">
      <div class="card-heading"><div><h2>Take a closer look</h2><p>Choose a crop, then add a leaf photo to begin.</p></div><span class="heading-icon">${fieldIcon('leaf')}</span></div>
      <div class="crop-picker" role="group" aria-label="Choose the crop"><span class="crop-label">I’m checking</span><div class="crop-options"><button class="crop-chip active" type="button" data-crop="Tomato" aria-pressed="true">${cropPicture('Tomato')} <span>Tomato</span></button><button class="crop-chip" type="button" data-crop="Maize" aria-pressed="false">${cropPicture('Maize')} <span>Maize</span></button><button class="crop-chip" type="button" data-crop="Rice" aria-pressed="false">${cropPicture('Rice')} <span>Rice</span></button><button class="crop-chip" type="button" data-crop="Other crop" aria-pressed="false">${cropPicture('Other crop')} <span>Other</span></button></div></div>
      <label class="upload-zone" for="leaf-image"><span class="upload-icon">＋</span><strong>Upload or take a photo</strong><span>JPG, PNG or WEBP · up to 10 MB</span><input id="leaf-image" type="file" accept="image/*" capture="environment" hidden></label>
      <p class="upload-feedback" id="upload-feedback" aria-live="polite"></p>
      <div class="image-preview" id="image-preview" hidden><img id="preview-image" alt="Selected leaf preview"><button id="remove-image" class="text-button" type="button">Remove photo</button></div>
      <section class="field-observation"><div class="observation-heading"><label for="field-observation">What did you notice?</label><span id="observation-count">0 / 500</span></div><textarea id="field-observation" maxlength="500" rows="3" placeholder="Describe changes in color, shape, spots, or growth…"></textarea><div class="observation-tags" aria-label="Quick observation tags"><button type="button" data-observation-tag="Yellowing leaves">Yellowing</button><button type="button" data-observation-tag="Spots on leaves">Spots</button><button type="button" data-observation-tag="Wilting">Wilting</button><button type="button" data-observation-tag="Pests noticed">Pests</button><button type="button" data-observation-tag="Dry soil">Dry soil</button></div></section>
      <button class="primary-button full-button" id="analyze-button" type="button" disabled>Analyze leaf <span>→</span></button>
      <p class="helper-note">Predictions are preliminary and are not a lab-confirmed diagnosis.</p>
    </section>
    <details class="soil-card card"><summary><span class="soil-summary-icon">${fieldIcon('rice')}</span><span class="soil-summary-copy"><span class="soil-title">Add soil readings</span><span class="soil-copy">Include values from a soil test for a fuller picture.</span></span><span class="chevron" aria-hidden="true"><svg viewBox="0 0 20 20" focusable="false"><path d="m4.5 7.5 5.5 5 5.5-5"/></svg></span></summary><div class="soil-fields">${[['nitrogen','Nitrogen (N)','mg/kg'],['phosphorus','Phosphorus (P)','mg/kg'],['potassium','Potassium (K)','mg/kg'],['ph','Soil pH','0–14'],['ec','Conductivity (EC)','dS/m'],['organic-carbon','Organic carbon','%']].map(([id,label,unit])=>`<label for="${id}">${label}<span class="input-unit">${unit}</span><input id="${id}" type="number" step="any" placeholder="Enter value"></label>`).join('')}<label class="consent-toggle"><input type="checkbox" id="publish-report"><span><strong>Share an anonymized report</strong><small>Optional. Only share a privacy-bucketed location with the community map.</small></span></label></div></details>
    <section class="routine-card glass-card" aria-labelledby="routine-title"><div class="routine-heading"><div><span class="step-label">A SIMPLE DAILY HABIT</span><h2 id="routine-title">Today’s field check</h2><p>A few small observations can catch changes early.</p></div><button class="routine-reset" id="routine-reset" type="button">Reset</button></div><div class="routine-progress"><span class="routine-progress-fill" id="routine-progress-fill"></span></div><p class="routine-count" id="routine-count" aria-live="polite">0 of 3 checks complete</p><div class="routine-list"><label class="routine-task"><input type="checkbox" data-routine-task="new-growth"><span class="routine-checkmark"></span><span><strong>Look for new leaf growth</strong><small>Compare color and shape with yesterday.</small></span>${fieldIcon('leaf')}</label><label class="routine-task"><input type="checkbox" data-routine-task="leaf-undersides"><span class="routine-checkmark"></span><span><strong>Check under a few leaves</strong><small>Look for spots, eggs, or small insects.</small></span>${fieldIcon('tomato')}</label><label class="routine-task"><input type="checkbox" data-routine-task="soil-moisture"><span class="routine-checkmark"></span><span><strong>Feel the soil before watering</strong><small>Check a few centimeters below the surface.</small></span>${fieldIcon('rice')}</label></div></section>
    <aside class="tip-card glass-card"><span class="tip-icon">${fieldIcon('spark')}</span><div class="tip-copy"><span class="step-label">FIELD TIP</span><p id="field-tip-text" aria-live="polite">Check the same few leaves each week so small changes are easier to notice.</p></div><button class="tip-next" id="next-field-tip" type="button" aria-label="Show another field tip">↻</button></aside>
    <section class="explore-section"><div class="explore-heading"><div><p class="eyebrow">YOUR GROWING TOOLKIT</p><h2>Keep learning as you grow</h2></div><span class="step-label">EXPLORE C-PLANT ↗</span></div><div class="feature-grid"><a class="feature-card glass-card" href="#journal"><span class="feature-icon journal-icon">${fieldIcon('journal')}</span><span class="feature-copy"><strong>Plant journal</strong><small>Keep your field notes close</small></span><span class="feature-arrow">↗</span></a><a class="feature-card glass-card" href="#map"><span class="feature-icon map-icon">${fieldIcon('map')}</span><span class="feature-copy"><strong>Community map</strong><small>See reports shared nearby</small></span><span class="feature-arrow">↗</span></a><a class="feature-card glass-card" href="#assistant"><span class="feature-icon assistant-icon">${fieldIcon('spark')}</span><span class="feature-copy"><strong>Ask the field</strong><small>Explore practical crop guidance</small></span><span class="feature-arrow">↗</span></a></div></section>
    <section class="result-card card" id="scan-result" hidden></section>`
}

export function mount(app) {
  const tiltEnabled = window.matchMedia('(hover: hover) and (pointer: fine)').matches
  if (tiltEnabled) app.querySelectorAll('.scan-card, .soil-card, .season-card, .feature-card, .routine-card, .tip-card').forEach(card => {
    card.addEventListener('pointermove', event => {
      const bounds = card.getBoundingClientRect()
      const x = (event.clientX - bounds.left) / bounds.width
      const y = (event.clientY - bounds.top) / bounds.height
      card.style.transform = `perspective(900px) rotateX(${(0.5 - y) * 3}deg) rotateY(${(x - 0.5) * 3}deg) translateY(-3px)`
    })
    card.addEventListener('pointerleave', () => { card.style.transform = '' })
  })
  const routineTasks = [...app.querySelectorAll('[data-routine-task]')]
  const routineCount = app.querySelector('#routine-count')
  const routineProgress = app.querySelector('#routine-progress-fill')
  const routineStorageKey = 'cplant-field-routine-v1'
  const savedTasks = new Set(JSON.parse(localStorage.getItem(routineStorageKey) || '[]'))
  routineTasks.forEach(task => { task.checked = savedTasks.has(task.dataset.routineTask) })
  const updateRoutine = () => {
    const complete = routineTasks.filter(task => task.checked).length
    routineCount.textContent = `${complete} of ${routineTasks.length} checks complete`
    routineProgress.style.width = `${routineTasks.length ? complete / routineTasks.length * 100 : 0}%`
    routineProgress.parentElement.setAttribute('aria-valuenow', String(complete))
    routineTasks.forEach(task => task.closest('.routine-task').classList.toggle('is-complete', task.checked))
    localStorage.setItem(routineStorageKey, JSON.stringify(routineTasks.filter(task => task.checked).map(task => task.dataset.routineTask)))
  }
  routineTasks.forEach(task => task.addEventListener('change', updateRoutine))
  app.querySelector('#routine-reset').addEventListener('click', () => {
    routineTasks.forEach(task => { task.checked = false })
    updateRoutine()
  })
  app.querySelector('.routine-progress').setAttribute('role', 'progressbar')
  app.querySelector('.routine-progress').setAttribute('aria-label', 'Daily field checks completed')
  app.querySelector('.routine-progress').setAttribute('aria-valuemin', '0')
  app.querySelector('.routine-progress').setAttribute('aria-valuemax', String(routineTasks.length))
  updateRoutine()
  const fieldTips = [
    'Check the same few leaves each week so small changes are easier to notice.',
    'Look at the underside of leaves when checking for new spots or insects.',
    'Take photos in similar light to make week-to-week comparisons clearer.',
    'Record soil readings with the date and crop so they are easier to compare.'
  ]
  let fieldTipIndex = 0
  app.querySelector('#next-field-tip').addEventListener('click', () => {
    fieldTipIndex = (fieldTipIndex + 1) % fieldTips.length
    const tip = app.querySelector('#field-tip-text')
    tip.classList.remove('tip-refresh')
    void tip.offsetWidth
    tip.textContent = fieldTips[fieldTipIndex]
    tip.classList.add('tip-refresh')
  })
  const input = app.querySelector('#leaf-image')
  const uploadZone = app.querySelector('.upload-zone')
  const analyze = app.querySelector('#analyze-button')
  let selectedCrop = 'Tomato'
  let imageUrl
  const feedback = app.querySelector('#upload-feedback')
  const observation = app.querySelector('#field-observation')
  const observationCount = app.querySelector('#observation-count')
  const updateObservationCount = () => { observationCount.textContent = `${observation.value.length} / 500` }
  observation.addEventListener('input', updateObservationCount)
  app.querySelectorAll('[data-observation-tag]').forEach(button => button.addEventListener('click', () => {
    const tag = button.dataset.observationTag
    const current = observation.value.trim()
    if (!current.includes(tag)) observation.value = `${current}${current ? '\n' : ''}${tag}`.slice(0, 500)
    observation.focus()
    updateObservationCount()
  }))
  const showFile = file => {
    if (!file) return
    if (!file.type.startsWith('image/')) { feedback.textContent = 'Choose an image file to continue.'; return }
    if (file.size > 10 * 1024 * 1024) { feedback.textContent = 'That image is over 10 MB. Choose a smaller photo.'; return }
    if (imageUrl) URL.revokeObjectURL(imageUrl)
    imageUrl = URL.createObjectURL(file)
    app.querySelector('#preview-image').src = imageUrl
    app.querySelector('#image-preview').hidden = false
    feedback.textContent = `${file.name} · ready to analyze for ${selectedCrop}`
    analyze.disabled = false
  }
  input.addEventListener('change', () => showFile(input.files?.[0]))
  uploadZone.addEventListener('dragover', event => { event.preventDefault(); uploadZone.classList.add('is-dragging') })
  uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('is-dragging'))
  uploadZone.addEventListener('drop', event => { event.preventDefault(); uploadZone.classList.remove('is-dragging'); showFile(event.dataTransfer.files?.[0]) })
  app.querySelectorAll('.crop-chip').forEach(chip => chip.addEventListener('click', () => {
    selectedCrop = chip.dataset.crop
    app.querySelectorAll('.crop-chip').forEach(item => { const active = item === chip; item.classList.toggle('active', active); item.setAttribute('aria-pressed', String(active)) })
    if (!app.querySelector('#image-preview').hidden) feedback.textContent = `${input.files?.[0]?.name || 'Photo'} · ready to analyze for ${selectedCrop}`
  }))
  app.querySelector('#remove-image').addEventListener('click', () => {
    input.value = ''
    app.querySelector('#image-preview').hidden = true
    feedback.textContent = ''
    analyze.disabled = true
    if (imageUrl) URL.revokeObjectURL(imageUrl)
  })
  analyze.addEventListener('click', () => {
    const soilReadings = Object.fromEntries(['nitrogen', 'phosphorus', 'potassium', 'ph', 'ec', 'organic-carbon']
      .map(id => [id, app.querySelector(`#${id}`).value])
      .filter(([, value]) => value !== ''))
    const result = app.querySelector('#scan-result')
    result.hidden = false
    try {
      saveFieldJournalEntry({
        crop: selectedCrop,
        photoName: input.files?.[0]?.name || '',
        observation: observation.value.trim(),
        soilReadings,
        shared: app.querySelector('#publish-report').checked,
        diagnosisStatus: 'Analysis service is not connected',
      })
      result.innerHTML = `<span class="step-label">FIELD NOTE SAVED</span><h2>Your ${selectedCrop.toLowerCase()} check is in the journal</h2><p>Your crop, photo filename, and readings are logged on this device. Plant diagnosis is unavailable until the scan service is connected.</p><a class="primary-button" href="#journal">Open field notes <span>→</span></a>`
    } catch {
      result.innerHTML = `<span class="step-label">JOURNAL NOT AVAILABLE</span><h2>Your ${selectedCrop.toLowerCase()} photo is ready</h2><p>This browser could not save the field note. Check your device storage settings and try again.</p>`
    }
  })
}
