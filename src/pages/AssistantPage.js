import { readFieldJournal } from '../data/fieldJournal.js'

const contextKey = 'cplant.assistant-context.v1'
const assistantIcon = '<svg class="assistant-data-symbol" viewBox="0 0 48 48" aria-hidden="true" focusable="false"><path d="M24 5c1.5 10 5 13.5 15 15-10 1.5-13.5 5-15 15-1.5-10-5-13.5-15-15C19 18.5 22.5 15 24 5Z"/><path d="m39 31 1.5 5.5L46 38l-5.5 1.5L39 45l-1.5-5.5L32 38l5.5-1.5L39 31Z"/></svg>'

export function renderAssistantPage() {
  return `
    <section class="page-intro"><p class="eyebrow">AGRICULTURAL KNOWLEDGE, GROUNDED</p><h1>Ask the field<span>.</span></h1><p>Get practical growing guidance with sources you can check.</p></section>
    <div class="assistant-context"><span class="context-icon">${assistantIcon}</span><span><strong>Field notes can add context</strong><small>Attach crop and soil summaries from your journal.</small></span><span class="online-indicator">LOCAL</span></div>
    <div class="assistant-data-context" id="assistant-data-context" aria-live="polite" hidden></div>
    <section class="chat-panel card"><div class="chat-welcome"><div class="assistant-emblem assistant-float-emblem">${assistantIcon}</div><p class="eyebrow">YOUR FIELD ASSISTANT</p><h2>What’s growing on your mind?</h2><p>Ask about plant symptoms, soil readings, or crop care. Answers need connected agricultural sources.</p><div class="suggestions"><button type="button">How can I check my soil pH?</button><button type="button">What should I look for on a leaf?</button><button type="button">How do I improve drainage?</button></div></div><div class="chat-messages" id="chat-messages" aria-live="polite"></div><form class="chat-composer" id="chat-form"><button class="attach-button" id="attach-field-data" type="button" aria-label="Attach field notes">${assistantIcon}</button><input id="chat-input" type="text" placeholder="Ask a growing question…" aria-label="Ask a question"><button class="send-button" type="submit" aria-label="Send question">↑</button></form></section>
    <p class="chat-disclaimer">Guidance is informational. Confirm important decisions with a local agricultural expert.</p>`
}

export function mount(app) {
  const input = app.querySelector('#chat-input')
  const form = app.querySelector('#chat-form')
  const messages = app.querySelector('#chat-messages')
  const contextPanel = app.querySelector('#assistant-data-context')
  let attachedContext = []
  let contextWasShared = false
  try {
    const stored = sessionStorage.getItem(contextKey)
    contextWasShared = stored !== null
    attachedContext = stored ? JSON.parse(stored) : []
    if (!Array.isArray(attachedContext)) attachedContext = []
  } catch { attachedContext = [] }

  const renderContext = () => {
    if (!contextWasShared) { contextPanel.hidden = true; return }
    contextPanel.hidden = false
    if (!attachedContext.length) {
      contextPanel.textContent = 'No field checks are saved yet. Add a crop check from the Scan tab to attach your data.'
      return
    }
    const crops = [...new Set(attachedContext.map(entry => entry.crop).filter(Boolean))].join(', ')
    const soilCount = attachedContext.filter(entry => Object.values(entry.soilReadings || {}).some(value => value !== '' && value != null)).length
    const observationCount = attachedContext.filter(entry => entry.observation?.trim()).length
    contextPanel.textContent = `${attachedContext.length} field check${attachedContext.length === 1 ? '' : 's'} attached · ${crops || 'Crop not specified'} · ${soilCount} with soil readings · ${observationCount} with observations. Your data stays on this device.`
    input.placeholder = `Ask about your ${crops || 'field'} notes…`
  }
  renderContext()

  app.querySelectorAll('.suggestions button').forEach(button => button.addEventListener('click', () => { input.value = button.textContent; input.focus() }))
  app.querySelector('#attach-field-data').addEventListener('click', () => {
    attachedContext = readFieldJournal().map(({ crop, createdAt, soilReadings, observation, diagnosisStatus }) => ({ crop, createdAt, soilReadings, observation, diagnosisStatus }))
    contextWasShared = true
    try { sessionStorage.setItem(contextKey, JSON.stringify(attachedContext)) } catch {}
    renderContext()
  })
  form.addEventListener('submit', event => {
    event.preventDefault()
    const question = input.value.trim()
    if (!question) return
    const userMessage = document.createElement('div')
    userMessage.className = 'user-message'
    userMessage.textContent = question
    const serviceMessage = document.createElement('div')
    serviceMessage.className = 'service-message'
    serviceMessage.textContent = attachedContext.length
      ? `Your ${attachedContext.length} field check${attachedContext.length === 1 ? '' : 's'} are attached to this question. The sourced assistant service is not connected yet, so it cannot answer.`
      : 'The sourced assistant service is not connected yet. Attach field notes or try again after it is connected.'
    messages.replaceChildren(userMessage, serviceMessage)
    input.value = ''
  })
}
