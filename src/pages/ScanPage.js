import { readFieldJournal, saveFieldJournalEntry, updateFieldJournalEntry } from '../data/fieldJournal.js'
import { getScanPhoto, saveScanPhoto } from '../data/scanPhotos.js'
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

export function renderHealthcard(card, photoUrl = '') {
  const diagnosis = card.diagnosis || {}
  const assessment = card.assessment || {}
  const actions = card.actions || {}
  const concerns = (card.concerns || []).length
    ? `<ul>${card.concerns.map(item => `<li><strong>${escapeHTML(item.title)}</strong>: ${escapeHTML(item.note)}</li>`).join('')}</ul>`
    : '<p class="healthcard-hint">No concerns were identified.</p>'
  const diseaseManagement = (actions.disease_management || []).length
    ? `<ul>${actions.disease_management.map(item => `<li>${escapeHTML(item)}</li>`).join('')}</ul>`
    : '<p class="healthcard-hint">No disease-management guidance was returned.</p>'
  const soilManagement = (actions.soil_nutrient_management || []).length
    ? `<ul>${actions.soil_nutrient_management.map(item => `<li>${escapeHTML(item)}</li>`).join('')}</ul>`
    : '<p class="healthcard-hint">No soil-management guidance was returned.</p>'
  const soilResults = (card.soil_results || []).length
    ? `<div class="healthcard-table-wrap"><table><thead><tr><th>Parameter</th><th>Result</th><th>Status</th></tr></thead><tbody>${card.soil_results.map(item => `<tr><td>${escapeHTML(item.name)}</td><td>${escapeHTML(item.value)} ${escapeHTML(item.unit || '')}</td><td>${escapeHTML(item.status)}</td></tr>`).join('')}</tbody></table></div>${card.soil_fertility_class ? `<p>Overall fertility: <strong>${escapeHTML(card.soil_fertility_class)}</strong></p>` : ''}`
    : '<p class="healthcard-hint">No soil results were provided.</p>'
  const sources = (card.sources || []).length
    ? `<ul class="healthcard-sources-list">${card.sources.map(source => {
      const safeUrl = (() => { try { const parsed = new URL(source.url); return parsed.protocol === 'https:' ? parsed.href : '' } catch { return '' } })()
      const name = escapeHTML(source.document)
      const document = safeUrl ? `<a href="${escapeHTML(safeUrl)}" target="_blank" rel="noopener noreferrer">${name}</a>` : name
      return `<li><strong>${document}</strong>${source.page ? `, page ${escapeHTML(source.page)}` : ''}${source.organisation ? `<br>${escapeHTML(source.organisation)}` : ''}<p>${escapeHTML(source.passage)}</p>${safeUrl ? `<a href="${escapeHTML(safeUrl)}" target="_blank" rel="noopener noreferrer">Open source</a>` : ''}</li>`
    }).join('')}</ul>`
    : '<p class="healthcard-hint">No retrieved sources were used for this card.</p>'
  const avatar = photoUrl ? `<span class="healthcard-avatar-ring"><img class="healthcard-avatar" src="${escapeHTML(photoUrl)}" alt="Scanned plant photo"></span>` : ''
  return `<article class="generated-healthcard" data-health-status="${escapeHTML(card.status)}"><div class="healthcard-topline"><div class="healthcard-identity">${avatar}<div><span class="step-label">CO-PLANT HEALTHCARD</span><p class="healthcard-date">${escapeHTML(card.date || '')}</p></div></div><span class="healthcard-status">${escapeHTML(String(card.status || '').replaceAll('_', ' '))}</span></div><section class="healthcard-section"><h3>Diagnosis</h3><p><strong>${escapeHTML(diagnosis.disease)}</strong> · ${Math.round(Number(diagnosis.confidence) * 100)}% confidence · ${escapeHTML(String(diagnosis.interpretation || '').replaceAll('_', ' '))}</p><p>${escapeHTML(assessment.disease)}</p></section><section class="healthcard-section"><h3>Soil results</h3>${soilResults}${assessment.soil_limitations?.length ? `<p><strong>Limitations:</strong> ${assessment.soil_limitations.map(escapeHTML).join(', ')}</p>` : ''}<p class="healthcard-hint">${escapeHTML(assessment.coexistence || '')}</p></section><section class="healthcard-section"><h3>Concerns</h3>${concerns}</section><section class="healthcard-section"><h3>Recommended actions</h3>${card.guidance_note ? `<p class="healthcard-hint">${escapeHTML(card.guidance_note)}</p>` : ''}<h4>Disease management</h4>${diseaseManagement}<h4>Soil and nutrient management</h4>${soilManagement}</section><section class="healthcard-section"><h3>Follow-up</h3><p>${escapeHTML(card.follow_up || '')}</p></section><section class="healthcard-section"><h3>Sources</h3>${sources}</section>${(card.missing_guidance || []).length ? `<div class="healthcard-warning" role="status"><strong>Some guidance is unavailable</strong><ul>${card.missing_guidance.map(item => `<li>${escapeHTML(item)}</li>`).join('')}</ul></div>` : ''}</article>`
}

export function attachHealthcardControls(container, photoUrl = '') {
  const card = container.querySelector('.generated-healthcard')
  if (!card || card.querySelector('.healthcard-tools')) return
  const toolbar = document.createElement('div')
  toolbar.className = 'healthcard-tools'
  toolbar.innerHTML = '<button type="button" data-healthcard-action="copy">Copy report <span aria-hidden="true">↗</span></button><button type="button" data-healthcard-action="share">Share <span aria-hidden="true">↗</span></button><button type="button" data-healthcard-action="print">Print / Save PDF <span aria-hidden="true">⌑</span></button><button type="button" data-healthcard-action="download">Download card <span aria-hidden="true">↓</span></button><span class="healthcard-tool-status" aria-live="polite"></span>'
  card.insertBefore(toolbar, card.querySelector('.healthcard-section'))
  const status = toolbar.querySelector('.healthcard-tool-status')
  const reportText = () => [...card.querySelectorAll('.healthcard-section')].map(section => section.innerText.trim()).join('\n\n')
  const statusBadge = card.querySelector('.healthcard-status')
  if (statusBadge) {
    const labels = { needs_attention: 'Needs attention', looks_healthy: 'Looks healthy', retake_photo: 'Retake photo' }
    const label = labels[card.dataset.healthStatus] || card.dataset.healthStatus.replaceAll('_', ' ')
    statusBadge.replaceChildren()
    const pin = document.createElement('span')
    pin.className = 'healthcard-status-pin'
    pin.setAttribute('aria-hidden', 'true')
    const text = document.createElement('span')
    text.textContent = label
    statusBadge.append(pin, text)
  }
  const diagnosisLine = card.querySelector('.healthcard-section:first-of-type > p:first-of-type')
  const confidence = diagnosisLine?.textContent.match(/(\d+(?:\.\d+)?)% confidence/i)
  if (confidence) {
    const score = Math.max(0, Math.min(100, Number(confidence[1])))
    const meter = document.createElement('div')
    meter.className = 'healthcard-confidence-meter'
    meter.setAttribute('role', 'progressbar')
    meter.setAttribute('aria-label', 'Model confidence')
    meter.setAttribute('aria-valuemin', '0')
    meter.setAttribute('aria-valuemax', '100')
    meter.setAttribute('aria-valuenow', String(score))
    meter.innerHTML = `<span style="display:block;height:6px;overflow:hidden;border-radius:99px;background:#dfe9dc"><span style="display:block;height:100%;width:${score}%;border-radius:inherit;background:linear-gradient(90deg,#75a363,#39734a)"></span></span><small style="display:block;margin-top:5px;color:#647465;font-size:9px">Model confidence · ${score}%</small>`
    diagnosisLine.after(meter)
  }
  if (photoUrl && !card.querySelector('.healthcard-photo-panel')) {
    const diagnosisSection = card.querySelector('.healthcard-section:first-of-type')
    const photoPanel = document.createElement('figure')
    photoPanel.className = 'healthcard-photo-panel'
    const image = document.createElement('img')
    image.src = photoUrl
    image.alt = 'Leaf photo submitted for this health report'
    const caption = document.createElement('figcaption')
    caption.textContent = 'Scanned leaf image'
    photoPanel.append(image, caption)
    const anchor = diagnosisSection?.querySelector('.healthcard-confidence-meter') || diagnosisLine
    anchor?.after(photoPanel)
  }
  if (!card.querySelector('.healthcard-visual-summary')) {
    const soilCount = card.querySelectorAll('.healthcard-section:nth-of-type(2) tbody tr').length
    const concernCount = card.querySelectorAll('.healthcard-section:nth-of-type(3) ul li').length
    const sourceCount = card.querySelectorAll('.healthcard-sources-list > li').length
    const score = confidence ? `${Math.max(0, Math.min(100, Number(confidence[1])))}%` : '—'
    const summary = document.createElement('div')
    summary.className = 'healthcard-visual-summary'
    summary.setAttribute('aria-label', 'Report summary')
    summary.innerHTML = `<div class="healthcard-summary-metric healthcard-summary-score"><small>MODEL SCORE</small><strong>${score}</strong></div><div class="healthcard-summary-metric healthcard-summary-concerns"><small>CONCERNS</small><strong>${concernCount}</strong></div><div class="healthcard-summary-metric healthcard-summary-soil"><small>SOIL RESULTS</small><strong>${soilCount}</strong></div><div class="healthcard-summary-metric healthcard-summary-sources"><small>SOURCES</small><strong>${sourceCount}</strong></div>`
    card.querySelector('.healthcard-section:first-of-type')?.after(summary)
  }
  toolbar.querySelector('[data-healthcard-action="copy"]').addEventListener('click', async event => {
    const button = event.currentTarget
    try {
      await navigator.clipboard.writeText(reportText())
      status.textContent = 'Report copied'
      button.classList.add('is-complete')
      window.setTimeout(() => { status.textContent = ''; button.classList.remove('is-complete') }, 1800)
    } catch { status.textContent = 'Clipboard access unavailable' }
  })
  toolbar.querySelector('[data-healthcard-action="share"]').addEventListener('click', async () => {
    try {
      if (navigator.share) await navigator.share({ title: 'CO-PLANT healthcard', text: reportText() })
      else await navigator.clipboard.writeText(reportText())
      status.textContent = navigator.share ? 'Share sheet opened' : 'Report copied to share'
    } catch (error) {
      status.textContent = error.name === 'AbortError' ? '' : 'Sharing is unavailable here'
    }
  })
  toolbar.querySelector('[data-healthcard-action="print"]').addEventListener('click', () => window.print())
  const soilTable = card.querySelector('.healthcard-table-wrap table')
  const soilBody = soilTable?.tBodies[0]
  if (soilTable && soilBody) {
    ;[...soilTable.tHead.rows[0].cells].forEach((cell, index) => {
      const label = cell.textContent.trim()
      cell.setAttribute('aria-sort', 'none')
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'healthcard-sort-button'
      button.innerHTML = `${escapeHTML(label)} <span aria-hidden="true">↕</span>`
      cell.replaceChildren(button)
      let ascending = false
      button.addEventListener('click', () => {
        ascending = !ascending
        soilTable.tHead.rows[0].cells[index].setAttribute('aria-sort', ascending ? 'ascending' : 'descending')
        const rows = [...soilBody.rows].sort((left, right) => {
          const a = left.cells[index]?.textContent.trim() || ''
          const b = right.cells[index]?.textContent.trim() || ''
          const numberA = Number.parseFloat(a)
          const numberB = Number.parseFloat(b)
          const comparison = Number.isFinite(numberA) && Number.isFinite(numberB)
            ? numberA - numberB
            : a.localeCompare(b, undefined, { sensitivity: 'base' })
          return ascending ? comparison : -comparison
        })
        rows.forEach((row, rowIndex) => {
          row.style.setProperty('--sort-order', String(rowIndex))
          row.classList.remove('healthcard-row-sorted')
        })
        soilBody.replaceChildren(...rows)
        requestAnimationFrame(() => rows.forEach(row => row.classList.add('healthcard-row-sorted')))
      })
    })
  }
  toolbar.querySelector('[data-healthcard-action="download"]').addEventListener('click', async event => {
    const button = event.currentTarget
    button.disabled = true
    status.textContent = 'Preparing download…'
    try {
      const copy = card.cloneNode(true)
      copy.querySelector('.healthcard-tools')?.remove()
      for (const image of copy.querySelectorAll('img')) {
        try {
          const blob = await fetch(image.src).then(response => response.blob())
          image.src = await new Promise((resolve, reject) => {
            const reader = new FileReader()
            reader.onload = () => resolve(reader.result)
            reader.onerror = reject
            reader.readAsDataURL(blob)
          })
        } catch { image.remove() }
      }
      const title = copy.querySelector('.healthcard-section strong')?.textContent || 'plant-healthcard'
      const fileName = `${title}-${new Date().toISOString().slice(0, 10)}`.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-|-$/g, '')
      const standaloneStyles = `@page{margin:16mm}*{box-sizing:border-box}body{margin:0;padding:28px;background:#edf2e9;color:#26372c;font:14px/1.6 Arial,sans-serif}.generated-healthcard{max-width:850px;margin:0 auto;padding:26px;border:1px solid #dce6d6;border-radius:18px;background:#fff;box-shadow:0 12px 32px #18351f18}.healthcard-topline{display:flex;justify-content:space-between;align-items:center;gap:16px;padding-bottom:16px;border-bottom:1px solid #e5ebdf}.healthcard-identity{display:flex;align-items:center;gap:14px}.healthcard-avatar-ring{width:54px;height:54px;border-radius:50%;padding:3px;background:#6a9b61}.healthcard-avatar{width:48px;height:48px;border-radius:50%;object-fit:cover}.step-label{font-size:11px;font-weight:bold;letter-spacing:1.4px;color:#58745b}.healthcard-date{margin:4px 0 0;color:#758176;font-size:12px}.healthcard-status{padding:7px 12px;border-radius:20px;background:#e7f1e3;color:#355c39;text-transform:capitalize;font-size:12px;font-weight:bold}.healthcard-section{margin-top:14px;padding:16px;border:1px solid #e8ede3;border-radius:13px;background:white;break-inside:avoid}.healthcard-section h3{margin:0 0 9px;color:#28432f;font-size:17px}.healthcard-section h4{color:#365a3c;font-size:13px}.healthcard-section p,.healthcard-section li{color:#536456}.healthcard-section ul{padding-left:22px}.healthcard-table-wrap{overflow:visible}.healthcard-table-wrap table{width:100%;border-collapse:collapse;font-size:12px}.healthcard-table-wrap th,.healthcard-table-wrap td{padding:9px;border-bottom:1px solid #e5eade;text-align:left}.healthcard-table-wrap th{background:#f1f5ec}.healthcard-warning{padding:12px;background:#fff5e4;border-radius:9px}.healthcard-sources-list a{color:#356347}.healthcard-visual-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:12px 0}.healthcard-summary-metric{display:flex;flex-direction:column;gap:6px;padding:10px;border:1px solid #dfe7ed;border-radius:8px;background:#f5f8fb}.healthcard-summary-metric small{color:#607283;font-size:9px;font-weight:bold;letter-spacing:.5px}.healthcard-summary-metric strong{color:#234a69;font-size:20px}`
      const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CO-PLANT healthcard · ${escapeHTML(title)}</title><style>${standaloneStyles}</style></head><body>${copy.outerHTML}</body></html>`
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }))
      const link = document.createElement('a')
      link.href = url
      link.download = `${fileName || 'co-plant-healthcard'}.html`
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      status.textContent = 'Healthcard downloaded'
    } catch { status.textContent = 'Could not prepare download' }
    finally { button.disabled = false }
  })
}

export function renderScanPage({ user } = {}) {
  const firstName = user?.name?.trim().split(/\s+/)[0]
  const welcomeLabel = firstName ? `WELCOME, ${escapeHTML(firstName)}` : 'YOUR GROWING SEASON, IN FOCUS'
  return `
    <section class="welcome-row"><div><p class="eyebrow">${welcomeLabel}</p><h1>Grow with<br><span>good insight.</span></h1><p class="hero-subtitle">A clearer picture of plant health starts with one small check.</p></div><div class="season-card glass-card"><div class="season-card-heading"><img class="season-photo" src="${orchardPhoto}" alt="Grower harvesting in an orchard"><span class="step-label">FROM THE FIELD</span></div><strong>Look closer.<br>Grow stronger.</strong><small>Start with a leaf or soil reading.</small></div></section>
    <section class="scan-card card">
      <div class="card-heading"><div><h2>Take a closer look</h2><p>Choose a crop, then add a leaf photo to begin.</p></div><span class="heading-icon">${fieldIcon('leaf')}</span></div>
      <div class="crop-picker" role="group" aria-label="Choose the crop"><span class="crop-label">I’m checking</span><div class="crop-options"><button class="crop-chip active" type="button" data-crop="Tomato" aria-pressed="true">${cropPicture('Tomato')} <span>Tomato</span></button><button class="crop-chip" type="button" data-crop="Maize" aria-pressed="false">${cropPicture('Maize')} <span>Maize</span></button><button class="crop-chip" type="button" data-crop="Rice" aria-pressed="false">${cropPicture('Rice')} <span>Rice</span></button><button class="crop-chip" type="button" data-crop="Other crop" aria-pressed="false">${cropPicture('Other crop')} <span>Other</span></button></div><label class="other-crop-field" id="other-crop-field" for="other-crop-name" hidden><span>Crop name</span><input id="other-crop-name" type="text" maxlength="60" placeholder="e.g. potato, apple, chilli" autocomplete="off"></label></div>
      <label class="upload-zone" for="leaf-image"><span class="upload-icon">＋</span><strong>Upload or take a photo</strong><span>JPG, PNG or WEBP · up to 10 MB</span><input id="leaf-image" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" hidden></label>
      <p class="upload-feedback" id="upload-feedback" aria-live="polite"></p>
      <div class="image-preview" id="image-preview" hidden><img id="preview-image" alt="Selected leaf preview"><button id="remove-image" class="text-button" type="button">Remove photo</button></div>
      <section class="field-observation"><div class="observation-heading"><label for="field-observation">What did you notice?</label><span id="observation-count">0 / 500</span></div><textarea id="field-observation" maxlength="500" rows="3" placeholder="Describe changes in color, shape, spots, or growth…"></textarea><div class="observation-tags" aria-label="Quick observation tags"><button type="button" data-observation-tag="Yellowing leaves">Yellowing</button><button type="button" data-observation-tag="Spots on leaves">Spots</button><button type="button" data-observation-tag="Wilting">Wilting</button><button type="button" data-observation-tag="Pests noticed">Pests</button><button type="button" data-observation-tag="Dry soil">Dry soil</button></div></section>
      <button class="primary-button full-button" id="analyze-button" type="button" disabled>Analyze leaf <span>→</span></button>
      <p class="helper-note">Predictions are preliminary and are not a lab-confirmed diagnosis.</p>
    </section>
    <details class="soil-card card"><summary><span class="soil-summary-icon">${fieldIcon('rice')}</span><span class="soil-summary-copy"><span class="soil-title">Analyze soil test</span><span class="soil-copy">Enter every value from a compatible lab report for a fertility estimate.</span></span><span class="chevron" aria-hidden="true"><svg viewBox="0 0 20 20" focusable="false"><path d="m4.5 7.5 5.5 5 5.5-5"/></svg></span></summary><div class="soil-fields">${[['nitrogen','Nitrogen (N)','kg/ha','N'],['phosphorus','Phosphorus (P)','kg/ha','P'],['potassium','Potassium (K)','kg/ha','K'],['ph','Soil pH','0–14','pH'],['ec','Conductivity (EC)','dS/m','EC'],['organic-carbon','Organic carbon','%','OC'],['sulphur','Sulphur (S)','mg/kg','S'],['zinc','Zinc (Zn)','mg/kg','Zn'],['iron','Iron (Fe)','mg/kg','Fe'],['copper','Copper (Cu)','mg/kg','Cu'],['manganese','Manganese (Mn)','mg/kg','Mn'],['boron','Boron (B)','mg/kg','B']].map(([id,label,unit])=>`<label for="${id}">${label}<span class="input-unit">${unit}</span><input id="${id}" type="number" min="0" step="any" placeholder="Enter value" required></label>`).join('')}<p class="soil-model-note">N/P/K bands use the model’s kg/ha thresholds. Confirm your report uses compatible elemental measurements; the model does not convert units. Estimates are provisional, not fertilizer recommendations.</p><button class="primary-button full-button" id="analyze-soil" type="button">Analyze soil fertility <span>→</span></button><label class="consent-toggle"><input type="checkbox" id="publish-report"><span><strong>Share an anonymized report</strong><small>Optional. Only share a privacy-bucketed location with the community map.</small></span></label></div><section class="result-card card soil-result" id="soil-result" aria-live="polite" hidden></section></details>
    <section class="routine-card glass-card" aria-labelledby="routine-title"><div class="routine-heading"><div><span class="step-label">A SIMPLE DAILY HABIT</span><h2 id="routine-title">Today’s field check</h2><p>A few small observations can catch changes early.</p></div><button class="routine-reset" id="routine-reset" type="button">Reset</button></div><div class="routine-progress"><span class="routine-progress-fill" id="routine-progress-fill"></span></div><p class="routine-count" id="routine-count" aria-live="polite">0 of 3 checks complete</p><div class="routine-list"><label class="routine-task"><input type="checkbox" data-routine-task="new-growth"><span class="routine-checkmark"></span><span><strong>Look for new leaf growth</strong><small>Compare color and shape with yesterday.</small></span>${fieldIcon('leaf')}</label><label class="routine-task"><input type="checkbox" data-routine-task="leaf-undersides"><span class="routine-checkmark"></span><span><strong>Check under a few leaves</strong><small>Look for spots, eggs, or small insects.</small></span>${fieldIcon('tomato')}</label><label class="routine-task"><input type="checkbox" data-routine-task="soil-moisture"><span class="routine-checkmark"></span><span><strong>Feel the soil before watering</strong><small>Check a few centimeters below the surface.</small></span>${fieldIcon('rice')}</label></div></section>
    <aside class="tip-card glass-card"><span class="tip-icon">${fieldIcon('spark')}</span><div class="tip-copy"><span class="step-label">FIELD TIP</span><p id="field-tip-text" aria-live="polite">Check the same few leaves each week so small changes are easier to notice.</p></div><button class="tip-next" id="next-field-tip" type="button" aria-label="Show another field tip">↻</button></aside>
    <section class="explore-section"><div class="explore-heading"><div><p class="eyebrow">YOUR GROWING TOOLKIT</p><h2>Keep learning as you grow</h2></div><span class="step-label">EXPLORE CO-PLANT ↗</span></div><div class="feature-grid"><a class="feature-card glass-card" href="#journal"><span class="feature-icon journal-icon">${fieldIcon('journal')}</span><span class="feature-copy"><strong>Plant journal</strong><small>Keep your field notes close</small></span><span class="feature-arrow">↗</span></a><a class="feature-card glass-card" href="#map"><span class="feature-icon map-icon">${fieldIcon('map')}</span><span class="feature-copy"><strong>Community map</strong><small>See reports shared nearby</small></span><span class="feature-arrow">↗</span></a><a class="feature-card glass-card" href="#assistant"><span class="feature-icon assistant-icon">${fieldIcon('spark')}</span><span class="feature-copy"><strong>Ask the field</strong><small>Explore practical crop guidance</small></span><span class="feature-arrow">↗</span></a></div></section>
    <section class="result-card card" id="scan-result" hidden></section>`
}

export function mount(app, { getAccessToken } = {}) {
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
  const existingHealthcardToken = getAccessToken?.()
  if (existingHealthcardToken) fetch('/api/healthcards/latest', { headers: { Authorization: `Bearer ${existingHealthcardToken}` } })
    .then(async response => response.ok ? response.json() : null)
    .then(async saved => {
      if (!saved?.healthcard) return
      const result = app.querySelector('#scan-result')
      if (result.hidden) {
        const latestRecord = readFieldJournal()[0]
        if (latestRecord && latestRecord.crop === saved.healthcard.crop) {
          try { updateFieldJournalEntry(latestRecord.id, { healthcard: saved.healthcard }) } catch { /* Leave the server copy available if local storage cannot be updated. */ }
        }
        const photoBlob = latestRecord ? await getScanPhoto(latestRecord.id).catch(() => null) : null
        const savedPhotoUrl = photoBlob ? URL.createObjectURL(photoBlob) : ''
        result.hidden = false
        result.innerHTML = `<span class="step-label">YOUR LATEST SAVED HEALTHCARD</span>${renderHealthcard(saved.healthcard, savedPhotoUrl)}<a class="primary-button" href="#journal">Open field notes <span>→</span></a>`
        attachHealthcardControls(result, savedPhotoUrl)
      }
    }).catch(() => {})
  const soilFields = [
    ['nitrogen', 'N'], ['phosphorus', 'P'], ['potassium', 'K'], ['ph', 'pH'],
    ['ec', 'EC'], ['organic-carbon', 'OC'], ['sulphur', 'S'], ['zinc', 'Zn'],
    ['iron', 'Fe'], ['copper', 'Cu'], ['manganese', 'Mn'], ['boron', 'B'],
  ]
  const soilButton = app.querySelector('#analyze-soil')
  const soilResult = app.querySelector('#soil-result')
  soilButton.addEventListener('click', async () => {
    const missing = soilFields.find(([id]) => app.querySelector(`#${id}`).value.trim() === '')
    if (missing) {
      soilResult.hidden = false
      soilResult.innerHTML = `<span class="step-label">SOIL TEST INCOMPLETE</span><h2>Add every measurement</h2><p>Please enter ${missing[1]} and all other listed values from your soil test. Missing values must not be replaced with zero.</p>`
      app.querySelector(`#${missing[0]}`).focus()
      return
    }
    const profile = Object.fromEntries(soilFields.map(([id, key]) => [key, Number(app.querySelector(`#${id}`).value)]))
    if (Object.values(profile).some(value => !Number.isFinite(value) || value < 0) || profile.pH > 14) {
      soilResult.hidden = false
      soilResult.innerHTML = '<span class="step-label">CHECK SOIL VALUES</span><h2>One or more values are invalid</h2><p>Enter finite, non-negative measurements and a pH value from 0 to 14.</p>'
      return
    }
    soilResult.hidden = false
    soilResult.innerHTML = '<span class="step-label">ANALYZING SOIL TEST</span><h2>Estimating fertility…</h2><p>The local soil model is checking the 12 measurements.</p>'
    soilButton.disabled = true
    soilButton.innerHTML = '<span class="scan-model-spinner" aria-hidden="true"></span>Analyzing soil…'
    try {
      const response = await fetch('/api/soil-predict', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(profile),
        signal: AbortSignal.timeout(35000),
      })
      const prediction = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(prediction.detail || prediction.error || 'The soil model could not analyze these measurements.')
      const soilUnits = { N: 'kg/ha', P: 'kg/ha', K: 'kg/ha', pH: '', EC: 'dS/m', OC: '%', S: 'mg/kg', Zn: 'mg/kg', Fe: 'mg/kg', Cu: 'mg/kg', Mn: 'mg/kg', B: 'mg/kg' }
      const contributions = Object.entries(prediction.shap || {}).map(([key, value]) => `<li><span>${escapeHTML(key)}</span><strong>${Number(value) > 0 ? '+' : ''}${Number(value).toFixed(2)}</strong></li>`).join('')
      soilResult.innerHTML = `<span class="step-label">SOIL MODEL ESTIMATE</span><h2>${escapeHTML(prediction.fertility)}</h2><p>Model score: <strong>${Number(prediction.model_score).toFixed(2)}</strong> points. This is an uncalibrated model score, not a probability of accuracy.</p><div class="soil-nutrient-list">${Object.entries(prediction.nutrients || {}).map(([key, item]) => `<div><span>${escapeHTML(key)}</span><strong>${escapeHTML(item.status)}</strong><small>${Number(item.value).toLocaleString()} ${soilUnits[key] || ''}</small></div>`).join('')}</div>${contributions ? `<h3>Largest model influences</h3><ul class="soil-influences">${contributions}</ul><p>These are model contributions, not nutrient prescriptions.</p>` : ''}<p class="soil-result-caveat">N/P/K bands use the entered values and model thresholds. Other values use general screening thresholds. Confirm compatible lab methods and units before acting; this is not a fertilizer recommendation.</p>`
      try {
        saveFieldJournalEntry({ crop: selectedCrop, soilReadings: profile, diagnosisStatus: 'Soil model estimate', diagnosis: prediction.fertility, confidence: Number(prediction.model_score), shared: false })
      } catch {}
    } catch (error) {
      soilResult.innerHTML = `<span class="step-label">ANALYSIS UNAVAILABLE</span><h2>Could not analyze this soil test</h2><p>${escapeHTML(error.message)}</p><p>Check that the Python model service is running, then try again.</p>`
    } finally {
      soilButton.disabled = false
      soilButton.innerHTML = 'Analyze soil fertility <span>→</span>'
    }
  })
  const input = app.querySelector('#leaf-image')
  const uploadZone = app.querySelector('.upload-zone')
  const analyze = app.querySelector('#analyze-button')
  let selectedCrop = 'Tomato'
  const otherCropField = app.querySelector('#other-crop-field')
  const otherCropInput = app.querySelector('#other-crop-name')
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
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) { feedback.textContent = 'Choose a JPG, PNG or WEBP photo to continue.'; return }
    if (file.size > 10 * 1024 * 1024) { feedback.textContent = 'That image is over 10 MB. Choose a smaller photo.'; return }
    if (imageUrl) URL.revokeObjectURL(imageUrl)
    imageUrl = URL.createObjectURL(file)
    app.querySelector('#preview-image').src = imageUrl
    app.querySelector('#image-preview').hidden = false
    feedback.textContent = `${file.name} · ready to analyze for ${selectedCrop || 'Other crop'}`
    analyze.disabled = false
  }
  input.addEventListener('change', () => showFile(input.files?.[0]))
  uploadZone.addEventListener('dragover', event => { event.preventDefault(); uploadZone.classList.add('is-dragging') })
  uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('is-dragging'))
  uploadZone.addEventListener('drop', event => { event.preventDefault(); uploadZone.classList.remove('is-dragging'); showFile(event.dataTransfer.files?.[0]) })
  app.querySelectorAll('.crop-chip').forEach(chip => chip.addEventListener('click', () => {
    const isOther = chip.dataset.crop === 'Other crop'
    otherCropField.hidden = !isOther
    selectedCrop = isOther ? otherCropInput.value.trim() : chip.dataset.crop
    app.querySelectorAll('.crop-chip').forEach(item => { const active = item === chip; item.classList.toggle('active', active); item.setAttribute('aria-pressed', String(active)) })
    if (isOther) otherCropInput.focus()
    if (!app.querySelector('#image-preview').hidden) feedback.textContent = `${input.files?.[0]?.name || 'Photo'} · ready to analyze for ${selectedCrop || 'Other crop'}`
  }))
  otherCropInput.addEventListener('input', () => {
    selectedCrop = otherCropInput.value.trim()
    if (!app.querySelector('#image-preview').hidden) feedback.textContent = `${input.files?.[0]?.name || 'Photo'} · ready to analyze for ${selectedCrop || 'Other crop'}`
  })
  app.querySelector('#remove-image').addEventListener('click', () => {
    input.value = ''
    app.querySelector('#image-preview').hidden = true
    feedback.textContent = ''
    analyze.disabled = true
    if (imageUrl) URL.revokeObjectURL(imageUrl)
  })
  analyze.addEventListener('click', async () => {
    const otherCropSelected = app.querySelector('.crop-chip.active')?.dataset.crop === 'Other crop'
    if (otherCropSelected && !otherCropInput.value.trim()) {
      feedback.textContent = 'Enter the crop name to continue.'
      otherCropInput.focus()
      return
    }
    if (otherCropSelected) selectedCrop = otherCropInput.value.trim()
    const file = input.files?.[0]
    if (!file || analyze.disabled) return
    const soilReadings = Object.fromEntries(soilFields.map(([id, key]) => [key, app.querySelector(`#${id}`).value])
      .filter(([, value]) => value !== ''))
    const result = app.querySelector('#scan-result')
    result.hidden = false
    result.innerHTML = '<span class="step-label">ANALYZING PHOTO</span><h2>Checking the leaf…</h2><p>The MobileNetV3 model is examining the image. This can take a few seconds.</p>'
    analyze.disabled = true
    analyze.innerHTML = '<span class="scan-model-spinner" aria-hidden="true"></span>Analyzing leaf…'
    try {
      const payload = new FormData()
      payload.append('file', file, file.name)
      const response = await fetch('/api/scan', { method: 'POST', body: payload, signal: AbortSignal.timeout(130000) })
      const prediction = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(prediction.error || prediction.detail || 'The model could not analyze this image.')
      if (!prediction.diagnosis || !Number.isFinite(Number(prediction.confidence))) throw new Error('The model returned an incomplete result. Please try again.')
      const confidence = Number(prediction.confidence)
      let journalSaved = true
      let journalEntry
      try {
        journalEntry = saveFieldJournalEntry({
          crop: selectedCrop,
          photoName: file.name,
          observation: observation.value.trim(),
          soilReadings,
          shared: app.querySelector('#publish-report').checked,
          diagnosisStatus: 'MobileNetV3 prediction',
          diagnosis: prediction.diagnosis,
          confidence,
        })
      } catch { journalSaved = false }
      if (journalEntry) await saveScanPhoto(journalEntry.id, file).catch(() => {})
      result.innerHTML = `<span class="step-label">MODEL PREDICTION</span><h2>${escapeHTML(prediction.diagnosis)}</h2><p class="scan-confidence">Model score: <strong>${confidence.toFixed(2)}%</strong></p><p>Predictions can be wrong, especially for field photos unlike the training images. Use this as a preliminary check, not a confirmed diagnosis.${journalSaved ? ' Your result and field notes were saved in this device’s journal.' : ' The prediction worked, but this device could not save it to the journal.'}</p><div id="healthcard-output" aria-live="polite"></div><a class="primary-button" href="#journal">Open field notes <span>→</span></a>`
      const healthcardOutput = result.querySelector('#healthcard-output')
      const accessToken = getAccessToken?.()
      if (!accessToken) {
        healthcardOutput.innerHTML = '<div class="healthcard-message"><strong>Sign in to create your healthcard</strong><p>Your prediction is available above. Sign in to generate and save a sourced healthcard.</p><a href="#login">Sign in</a></div>'
      } else {
        const soilValues = Object.fromEntries(soilFields.map(([id, key]) => [key, app.querySelector(`#${id}`).value.trim()]))
        const soilComplete = soilFields.every(([, key]) => soilValues[key] !== '')
        const soilProfile = soilComplete ? Object.fromEntries(Object.entries(soilValues).map(([key, value]) => [key, Number(value)])) : null
        const soilValid = soilProfile && Object.values(soilProfile).every(value => Number.isFinite(value) && value >= 0) && soilProfile.pH <= 14
        healthcardOutput.innerHTML = '<div class="healthcard-message healthcard-message-loading" role="status" aria-live="polite"><span class="healthcard-loading-spinner" aria-hidden="true"></span><div class="healthcard-loading-copy"><span class="step-label">REPORT GENERATION</span><strong>Building your CO-PLANT healthcard…</strong><p>Preparing the report from your scan and supplied soil readings. This may take a little while.</p></div><div class="healthcard-loading-skeleton" aria-hidden="true"><i></i><i></i><i></i></div></div>'
        try {
          const response = await fetch('/api/healthcards', {
            method: 'POST',
            headers: { 'content-type': 'application/json', Authorization: `Bearer ${accessToken}` },
            body: JSON.stringify({ crop: selectedCrop, diagnosis: prediction.diagnosis, confidence, soilProfile: soilComplete && soilValid ? soilProfile : null }),
            signal: AbortSignal.timeout(610000),
          })
          const generated = await response.json().catch(() => ({}))
          if (!response.ok) throw new Error(generated.error || 'Healthcard generation failed.')
          if (journalEntry) {
            try { updateFieldJournalEntry(journalEntry.id, { healthcard: generated.healthcard }) } catch { /* Keep the generated card available even if local storage is full. */ }
          }
          healthcardOutput.innerHTML = renderHealthcard(generated.healthcard, imageUrl)
          attachHealthcardControls(healthcardOutput, imageUrl)
        } catch (error) {
          healthcardOutput.innerHTML = `<div class="healthcard-message healthcard-message-error"><strong>Healthcard unavailable</strong><p>${escapeHTML(error.message)}</p><small>The leaf model result above is still saved in your field journal.</small></div>`
        }
      }
    } catch (error) {
      let photoJournaled = false
      try {
        const failedEntry = saveFieldJournalEntry({
          crop: selectedCrop,
          photoName: file.name,
          observation: observation.value.trim(),
          soilReadings,
          shared: false,
          diagnosisStatus: 'Analysis unavailable',
          diagnosis: 'Not analyzed',
          confidence: null,
        })
        await saveScanPhoto(failedEntry.id, file)
        photoJournaled = true
      } catch {}
      result.innerHTML = `<span class="step-label">ANALYSIS UNAVAILABLE</span><h2>We couldn’t analyze this photo</h2><p>${escapeHTML(error.message)}</p><p>${photoJournaled ? 'Your photo and field notes were saved locally in the CO-PLANT journal. You can try the analysis again later.' : 'The photo could not be saved to the journal on this device.'}</p>${photoJournaled ? '<a class="primary-button" href="#journal">Open field notes <span>→</span></a>' : ''}`
    } finally {
      analyze.disabled = false
      analyze.innerHTML = 'Analyze leaf <span>→</span>'
    }
  })
}
