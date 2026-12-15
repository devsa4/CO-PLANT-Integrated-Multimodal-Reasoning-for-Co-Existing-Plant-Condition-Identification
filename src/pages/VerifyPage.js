import { brandLoaderMarkup, brandLockupMarkup } from '../components/BrandLogo.js'

export function renderVerifyPage() {
  return `<section class="auth-layout"><a class="auth-brand" href="#scan" aria-label="CO-PLANT home">${brandLockupMarkup()}</a><div class="auth-card card"><div class="verify-mark">✉</div><p class="eyebrow">EMAIL VERIFICATION</p><h1>Check your<br><span>inbox.</span></h1><p class="auth-description">We sent a six-digit sign-in code to:</p><div class="email-otp-address" id="otp-email"></div><form id="verify-form" class="auth-form"><label>Email code<input type="text" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" placeholder="Enter 6-digit code" required></label><button class="primary-button full-button" type="submit">Verify and sign in <span>→</span></button><p class="auth-message" id="auth-message" aria-live="polite"></p></form><p class="auth-switch"><button class="text-button" id="resend-code" type="button">Send a new code</button></p><p class="auth-switch"><a href="#login">Back to sign in</a></p></div><p class="auth-footnote">Your code expires in five minutes.</p></section>`
}

export function mount(app, actions) {
  const token = sessionStorage.getItem('cplant.challenge')
  const email = sessionStorage.getItem('cplant.otp-email')
  if (!token) { window.location.hash = 'login'; return }
  app.querySelector('#otp-email').textContent = email || 'your email address'
  app.querySelector('#verify-form').addEventListener('submit', async event => {
    event.preventDefault()
    const button = event.currentTarget.querySelector('button[type=submit]')
    button.disabled = true
    const code = new FormData(event.currentTarget).get('code')
    try {
      const result = await actions.api('/api/auth/verify-otp', { challengeToken: token, code })
      actions.setAccessToken(result.accessToken)
      actions.setUser(result.user || await actions.loadUser())
      sessionStorage.removeItem('cplant.challenge')
      sessionStorage.removeItem('cplant.setup-secret')
      sessionStorage.removeItem('cplant.local-otp')
      sessionStorage.removeItem('cplant.otp-email')
      document.body.insertAdjacentHTML('beforeend', brandLoaderMarkup())
      window.setTimeout(() => {
        const loader = document.querySelector('.brand-loader')
        loader?.classList.add('brand-loader-leaving')
        window.setTimeout(() => { loader?.remove(); window.location.hash = 'scan' }, 420)
      }, 1850)
    } catch (error) {
      app.querySelector('#auth-message').textContent = error.message
    } finally { button.disabled = false }
  })

  app.querySelector('#resend-code').addEventListener('click', async event => {
    const button = event.currentTarget
    button.disabled = true
    try {
      await actions.api('/api/auth/resend-otp', { challengeToken: token })
      app.querySelector('#auth-message').className = 'auth-message auth-message-success'
      app.querySelector('#auth-message').textContent = 'A new code was sent to your email.'
    } catch (error) {
      app.querySelector('#auth-message').className = 'auth-message'
      app.querySelector('#auth-message').textContent = error.message
    } finally { button.disabled = false }
  })
}
