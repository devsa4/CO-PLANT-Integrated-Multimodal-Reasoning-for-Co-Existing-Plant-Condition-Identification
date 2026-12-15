import { brandLockupMarkup } from '../components/BrandLogo.js'

export function renderRegisterPage() {
  return `<section class="auth-layout"><a class="auth-brand" href="#scan" aria-label="CO-PLANT home">${brandLockupMarkup()}</a><div class="auth-card card"><p class="eyebrow">A HEALTHIER SEASON STARTS HERE</p><h1>Make room<br><span>to grow.</span></h1><p class="auth-description">Create a private account for your plant scans and field notes.</p><form id="register-form" class="auth-form"><label>Your name<input type="text" name="name" autocomplete="name" placeholder="Your name" required minlength="2" maxlength="80"></label><label>Email address<input type="email" name="email" autocomplete="email" placeholder="you@example.com" required></label><label>Password<input type="password" name="password" autocomplete="new-password" placeholder="At least 12 characters" required minlength="12"></label><p class="auth-hint">We’ll email you a six-digit code to verify your address.</p><button class="primary-button full-button" type="submit">Create account <span>→</span></button><p class="auth-message" id="auth-message" aria-live="polite"></p></form><p class="auth-switch">Already have an account? <a href="#login">Sign in</a></p></div><p class="auth-footnote">Your plant records stay private to you.</p></section>`
}

export function mount(app, actions) {
  app.querySelector('#register-form').addEventListener('submit', async event => {
    event.preventDefault()
    const button = event.currentTarget.querySelector('button[type=submit]')
    button.disabled = true
    const data = Object.fromEntries(new FormData(event.currentTarget))
    try {
      const result = await actions.api('/api/auth/register', data)
      sessionStorage.setItem('cplant.challenge', result.challengeToken)
      sessionStorage.removeItem('cplant.setup-secret')
      sessionStorage.removeItem('cplant.local-otp')
      sessionStorage.setItem('cplant.otp-email', data.email)
      window.location.hash = 'verify'
    } catch (error) {
      app.querySelector('#auth-message').textContent = error.message
    } finally { button.disabled = false }
  })
}
