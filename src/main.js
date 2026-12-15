import './style.css'
import './auth.css'
import './brand.css'
import * as scanPage from './pages/ScanPage.js'
import * as journalPage from './pages/JournalPage.js'
import * as mapPage from './pages/MapPage.js'
import * as assistantPage from './pages/AssistantPage.js'
import * as loginPage from './pages/LoginPage.js'
import * as registerPage from './pages/RegisterPage.js'
import * as verifyPage from './pages/VerifyPage.js'
import { brandLockupMarkup } from './components/BrandLogo.js'

const pages = {
  login: { render: loginPage.renderLoginPage, mount: loginPage.mount, auth: true },
  register: { render: registerPage.renderRegisterPage, mount: registerPage.mount, auth: true },
  verify: { render: verifyPage.renderVerifyPage, mount: verifyPage.mount, auth: true },
  scan: { label: 'Scan', icon: '⌁', render: scanPage.renderScanPage, mount: scanPage.mount },
  journal: { label: 'Journal', icon: '▤', render: journalPage.renderJournalPage, mount: journalPage.mount },
  map: { label: 'Map', icon: '⌖', render: mapPage.renderMapPage, mount: mapPage.mount },
  assistant: { label: 'Assistant', icon: '✳', render: assistantPage.renderAssistantPage, mount: assistantPage.mount },
}

const app = document.querySelector('#app')
const languageButton = document.querySelector('#language-toggle')
const languagePreferenceKey = 'cplant.ui-language.v1'
const translationCacheKey = 'cplant.hindi-translation-cache.v1'
const englishText = new WeakMap()
let selectedLanguage = localStorage.getItem(languagePreferenceKey) === 'hi' ? 'hi' : 'en'
let renderSequence = 0
let accessToken = null
let lastDashboardPage = null
let currentUser = null
const dashboardBackgroundVideos = new Map()
let activeDashboardVideo = null

function setLanguageControl() {
  const hindi = selectedLanguage === 'hi'
  languageButton.textContent = hindi ? 'English' : 'हिन्दी'
  languageButton.setAttribute('aria-label', hindi ? 'Switch page to English' : 'Translate page into Hindi')
  languageButton.setAttribute('aria-pressed', String(hindi))
}

function restoreEnglish() {
  const walker = document.createTreeWalker(app, NodeFilter.SHOW_TEXT)
  let node
  while ((node = walker.nextNode())) {
    const original = englishText.get(node)
    if (original !== undefined) node.textContent = original
  }
}

function shouldSkipTranslation(node) {
  const element = node.parentElement
  return !element || Boolean(element.closest('[hidden],script,style,svg,.translation-skip,.user-message,.service-message,.assistant-data-context,.journal-entry,.email-otp-address,.welcome-row .eyebrow,#journal-total-records,#journal-soil-count'))
}

function readTranslationCache() {
  try { return JSON.parse(localStorage.getItem(translationCacheKey) || '{}') } catch { return {} }
}

async function translatePageToHindi(version) {
  const cache = readTranslationCache()
  const walker = document.createTreeWalker(app, NodeFilter.SHOW_TEXT)
  const nodes = []
  let node
  while ((node = walker.nextNode())) {
    if (shouldSkipTranslation(node)) continue
    const source = node.textContent
    const trimmed = source.trim()
    if (!/[A-Za-z]/.test(trimmed) || new TextEncoder().encode(trimmed).length > 490) continue
    englishText.set(node, source)
    nodes.push({ node, source, trimmed })
  }

  for (let index = 0; index < nodes.length; index += 3) {
    if (version !== renderSequence || selectedLanguage !== 'hi') return
    const batch = nodes.slice(index, index + 3)
    await Promise.all(batch.map(async item => {
      try {
        let translated = Object.hasOwn(cache, item.trimmed) ? cache[item.trimmed] : null
        if (!translated) {
          const params = new URLSearchParams({ q: item.trimmed, langpair: 'en|hi', mt: '1' })
          const response = await fetch(`https://api.mymemory.translated.net/get?${params}`, { signal: AbortSignal.timeout(12000) })
          if (!response.ok) throw new Error(`Translation service returned ${response.status}`)
          const result = await response.json()
          translated = result.responseData?.translatedText
          if (Number(result.responseStatus) !== 200 || !translated || translated === item.trimmed) throw new Error(result.responseDetails || 'No Hindi translation returned')
          cache[item.trimmed] = translated
          try { localStorage.setItem(translationCacheKey, JSON.stringify(cache)) } catch {}
        }
        if (version === renderSequence && selectedLanguage === 'hi' && item.node.isConnected) {
          const leading = item.source.match(/^\s*/)?.[0] || ''
          const trailing = item.source.match(/\s*$/)?.[0] || ''
          item.node.textContent = `${leading}${translated}${trailing}`
        }
      } catch {}
    }))
  }
  if (version !== renderSequence || selectedLanguage !== 'hi') return
}

function refreshPageLanguage() {
  const version = ++renderSequence
  if (selectedLanguage === 'hi') requestAnimationFrame(() => translatePageToHindi(version))
}

function changeLanguage() {
  selectedLanguage = selectedLanguage === 'hi' ? 'en' : 'hi'
  localStorage.setItem(languagePreferenceKey, selectedLanguage)
  document.documentElement.lang = selectedLanguage
  setLanguageControl()
  if (selectedLanguage === 'en') {
    renderSequence++
    restoreEnglish()
  } else {
    refreshPageLanguage()
  }
}

setLanguageControl()
document.documentElement.lang = selectedLanguage
languageButton.addEventListener('click', changeLanguage)

function prepareDashboardVideo(source) {
  if (dashboardBackgroundVideos.has(source)) return dashboardBackgroundVideos.get(source)
  const video = document.createElement('video')
  video.className = 'dashboard-backdrop-video'
  video.autoplay = true
  video.muted = true
  video.loop = true
  video.playsInline = true
  video.preload = 'auto'
  video.setAttribute('aria-hidden', 'true')
  video.src = source
  dashboardBackgroundVideos.set(source, video)
  video.load()
  return video
}

// Warm both clips as the app starts so changing tabs does not have to fetch a new source.
prepareDashboardVideo('/videos/cplant-dashboard.mp4')
prepareDashboardVideo('/videos/cplant-journal.mp4')

async function api(path, body) {
  const response = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    body: JSON.stringify(body),
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.error || 'Something went wrong. Please try again.')
  return result
}

async function loadCurrentUser() {
  if (!accessToken) return null
  const response = await fetch('/api/me', {
    credentials: 'include',
    headers: { Authorization: `Bearer ${accessToken}` },
  })
  if (!response.ok) return null
  const result = await response.json().catch(() => ({}))
  return result.user || null
}

function currentPage() {
  const requested = window.location.hash.replace('#', '')
  return pages[requested] ? requested : 'scan'
}

function keepNavigationDocked() {
  const nav = app.querySelector('.bottom-nav')
  if (!nav) return
  const viewport = window.visualViewport
  const viewportTop = viewport?.offsetTop ?? 0
  const viewportHeight = viewport?.height ?? window.innerHeight
  const safeBottom = Number.parseFloat(getComputedStyle(nav).getPropertyValue('--nav-safe-bottom')) || 0
  nav.style.setProperty('--nav-fixed-top', `${Math.round(viewportTop + viewportHeight - nav.offsetHeight - 12 - safeBottom)}px`)
}

function alignNavigationIndicator(nav) {
  const indicator = nav?.querySelector('.nav-indicator')
  const active = nav?.querySelector('.nav-item.active')
  if (!nav || !indicator || !active || getComputedStyle(active).display === 'none') return
  const navRect = nav.getBoundingClientRect()
  const itemRect = active.getBoundingClientRect()
  const x = Math.round(itemRect.left - navRect.left + (itemRect.width - indicator.offsetWidth) / 2)
  indicator.style.transform = `translate3d(${x}px, -50%, 0)`
}

function setupNavigationDock(nav) {
  if (!nav || nav.dataset.dockReady === 'true') return
  nav.dataset.dockReady = 'true'
  const toggle = nav.querySelector('.nav-collapse-toggle')
  toggle?.addEventListener('click', () => {
    const expanded = nav.classList.toggle('is-expanded')
    toggle.setAttribute('aria-expanded', String(expanded))
    requestAnimationFrame(() => { keepNavigationDocked(); alignNavigationIndicator(nav) })
  })
  toggle?.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return
    nav.classList.remove('is-expanded')
    toggle.setAttribute('aria-expanded', 'false')
    toggle.blur()
  })
  nav.addEventListener('focusin', () => toggle?.setAttribute('aria-expanded', 'true'))
  nav.addEventListener('focusout', () => requestAnimationFrame(() => {
    if (!nav.matches(':focus-within') && !nav.classList.contains('is-expanded')) toggle?.setAttribute('aria-expanded', 'false')
  }))
  nav.addEventListener('mouseleave', () => {
    nav.classList.remove('is-expanded')
    if (document.activeElement === toggle) toggle.blur()
    toggle?.setAttribute('aria-expanded', 'false')
    requestAnimationFrame(keepNavigationDocked)
  })
  nav.addEventListener('transitionend', event => {
    if (event.target !== nav || !['width', 'height'].includes(event.propertyName)) return
    keepNavigationDocked()
    alignNavigationIndicator(nav)
  })
}

function siteFooterMarkup() {
  return `<footer class="site-footer"><div class="site-footer-branding"><a class="site-footer-brand translation-skip" href="#scan" aria-label="CO-PLANT home">${brandLockupMarkup()}</a><p>Plant health, in focus.</p></div><nav class="site-footer-links" aria-label="Footer navigation"><a href="#scan">Scan</a><a href="#journal">Journal</a><a href="#map">Map</a><a href="#assistant">Assistant</a></nav></footer>`
}

function renderApp() {
  const activePage = currentPage()
  const page = pages[activePage]
  const dashboardTabs = Object.keys(pages).filter(id => !pages[id].auth)
  const changingDashboardTab = !page.auth && lastDashboardPage && lastDashboardPage !== activePage
  const slideDirection = changingDashboardTab && dashboardTabs.indexOf(activePage) < dashboardTabs.indexOf(lastDashboardPage) ? 'backward' : 'forward'
  if (page.auth) {
    activeDashboardVideo?.pause()
    app.innerHTML = `<main class="auth-shell">${page.render()}${siteFooterMarkup()}</main>`
    page.mount?.(app, { api, loadUser: loadCurrentUser, setAccessToken: token => { accessToken = token }, setUser: user => { currentUser = user } })
    refreshPageLanguage()
    return
  }
  lastDashboardPage = activePage
  const pageContent = activePage === 'scan' ? page.render({ user: currentUser }) : page.render()
  const reusableNav = app.querySelector('.bottom-nav')
  app.innerHTML = `
    <div class="app-shell">
      <div class="dashboard-backdrop ${activePage}-backdrop" aria-hidden="true"><div class="dashboard-backdrop-shade"></div></div>
      <header class="topbar">
        <a class="brand translation-skip" href="#scan" aria-label="CO-PLANT home">${brandLockupMarkup()}</a>
        <div class="topbar-right">${accessToken ? '<button class="account-link logout-button" id="logout-button">Sign out</button>' : '<a class="account-link" href="#login">Sign in</a>'}</div>
      </header>
      <main class="page-content${changingDashboardTab ? ` page-slide-${slideDirection}` : ''}" id="page-content">${pageContent}</main>
      ${siteFooterMarkup()}
    </div>
    <nav class="bottom-nav nav-dock" aria-label="Main navigation"><button class="nav-collapse-toggle" type="button" aria-label="Open dashboard navigation" aria-expanded="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h6M14 6h6M4 12h10M18 12h2M4 18h3M11 18h9"/><circle cx="12" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="9" cy="18" r="2"/></svg></button><span class="nav-indicator" aria-hidden="true"></span>${Object.entries(pages).filter(([, item]) => !item.auth).map(([id, item]) => `
        <a href="#${id}" class="nav-item ${id === activePage ? 'active' : ''}" ${id === activePage ? 'aria-current="page"' : ''}>
          <span class="nav-icon" aria-hidden="true">${item.icon}</span><span>${item.label}</span>
        </a>`).join('')}</nav>`
  const renderedNav = app.querySelector('.bottom-nav')
  if (reusableNav && renderedNav) renderedNav.replaceWith(reusableNav)
  const nav = app.querySelector('.bottom-nav')
  setupNavigationDock(nav)
  keepNavigationDocked()
  const navItems = nav ? [...nav.querySelectorAll('.nav-item')] : []
  navItems.forEach((item, index) => {
    const active = dashboardTabs[index] === activePage
    item.classList.toggle('active', active)
    if (active) item.setAttribute('aria-current', 'page')
    else item.removeAttribute('aria-current')
  })
  const dockToggle = nav?.querySelector('.nav-collapse-toggle')
  if (dockToggle) {
    const activeLabel = nav.querySelector('.nav-item.active')?.innerText.trim() || 'dashboard'
    dockToggle.setAttribute('aria-label', `Open dashboard navigation. Current page: ${activeLabel}`)
    dockToggle.title = `Current page: ${activeLabel}`
  }
  alignNavigationIndicator(nav)
  const backdrop = app.querySelector('.dashboard-backdrop')
  if (backdrop) {
    if (activePage === 'assistant') {
      activeDashboardVideo?.pause()
    } else {
    const source = activePage === 'journal' ? '/videos/cplant-journal.mp4' : '/videos/cplant-dashboard.mp4'
    const video = prepareDashboardVideo(source)
    if (activeDashboardVideo && activeDashboardVideo !== video) activeDashboardVideo.pause()
    activeDashboardVideo = video
    video.defaultPlaybackRate = 1
    video.playbackRate = 1
    backdrop.prepend(video)
    video.play().catch(() => {})
    }
  } else {
    activeDashboardVideo?.pause()
  }
  page.mount?.(app, { getAccessToken: () => accessToken, user: currentUser })
  refreshPageLanguage()
  app.querySelector('#logout-button')?.addEventListener('click', async () => {
    try { await api('/api/auth/logout', {}) } catch {}
    accessToken = null
    currentUser = null
    window.location.hash = 'login'
  })
}

window.addEventListener('resize', () => {
  keepNavigationDocked()
  const nav = app.querySelector('.bottom-nav')
  alignNavigationIndicator(nav)
})
window.visualViewport?.addEventListener('resize', keepNavigationDocked)
window.visualViewport?.addEventListener('scroll', keepNavigationDocked)

fetch('/api/auth/refresh', { method: 'POST', credentials: 'include' }).then(async response => {
  if (!response.ok) return
  const result = await response.json()
  accessToken = result.accessToken
  currentUser = result.user || await loadCurrentUser()
  if (!pages[currentPage()].auth) renderApp()
}).catch(() => {})

window.addEventListener('hashchange', renderApp)
renderApp()
