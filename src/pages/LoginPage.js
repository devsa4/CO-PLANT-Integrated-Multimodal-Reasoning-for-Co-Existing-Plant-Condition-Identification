import { brandLockupMarkup } from '../components/BrandLogo.js'

export function renderLoginPage() {
  return `<section class="auth-layout"><a class="auth-brand" href="#scan" aria-label="CO-PLANT home">${brandLockupMarkup()}</a><div class="auth-card card"><p class="eyebrow">WELCOME BACK</p><h1>Good to see<br><span>you again.</span></h1><p class="auth-description">Sign in to continue caring for your plants.</p><form id="login-form" class="auth-form"><label>Email address<input type="email" name="email" autocomplete="email" placeholder="you@example.com" required></label><label>Password<input type="password" name="password" autocomplete="current-password" placeholder="Your password" required minlength="8"></label><button class="primary-button full-button" type="submit">Continue <span>→</span></button><p class="auth-message" id="auth-message" aria-live="polite"></p></form><p class="auth-switch">New to CO-PLANT? <a href="#register">Create an account</a></p></div><p class="auth-footnote">Your plant records stay private to you.</p></section>`
}

export function mount(app, actions) {
  app.querySelector('#login-form').addEventListener('submit', async event => {
    event.preventDefault()
    const form = event.currentTarget
    const button = form.querySelector('button[type=submit]')
    const originalButtonContent = button.innerHTML
    button.disabled = true
    button.setAttribute('aria-busy', 'true')
    button.innerHTML = '<span class="button-loading"><span class="loading-spinner" aria-hidden="true"></span>Sending sign-in code…</span>'
    app.querySelector('#auth-message').textContent = ''
    const data = Object.fromEntries(new FormData(form))
    try {
      const result = await actions.api('/api/auth/login', data)
      sessionStorage.setItem('cplant.challenge', result.challengeToken)
      sessionStorage.removeItem('cplant.setup-secret')
      sessionStorage.removeItem('cplant.local-otp')
      sessionStorage.setItem('cplant.otp-email', data.email)
      window.location.hash = 'verify'
    } catch (error) {
      app.querySelector('#auth-message').textContent = error.message
    } finally {
      if (button.isConnected) {
        button.disabled = false
        button.removeAttribute('aria-busy')
        button.innerHTML = originalButtonContent
      }
    }
  })
}
