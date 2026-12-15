const mark = (extra = '') => `<svg class="brand-mark-svg ${extra}" viewBox="0 0 48 48" aria-hidden="true" focusable="false"><rect class="logo-plate" x="2" y="2" width="44" height="44" rx="15"/><path class="logo-stem" d="M23.5 35.5c.3-8.4 2.1-13.9 7-19.3"/><path class="logo-leaf logo-leaf-left" d="M24 28.7C13.8 28.5 10.4 22.4 10.8 15c8.5.1 13.7 4.2 13.2 13.7Z"/><path class="logo-leaf logo-leaf-right" d="M25.3 24.1c.1-9.3 6.1-14.1 13.2-13.9.1 8.7-4.3 14.1-13.2 13.9Z"/><path class="logo-vein" d="M16.1 19.4c3.5 2.1 5.7 4.4 7.8 8.2m10.3-12.3c-3.5 2.1-6.2 4.8-9.2 9.7"/><path class="logo-ground" d="M14 36.5h20"/></svg>`

export function brandLockupMarkup({ className = '' } = {}) {
  return `${mark()}<span class="brand-wordmark ${className}">CO-PLANT</span>`
}

export function brandLoaderMarkup() {
  return `<div class="brand-loader" role="status" aria-live="polite"><div class="loader-rings"><span class="loader-ring loader-ring-one"></span><span class="loader-ring loader-ring-two"></span>${mark('brand-mark-loader')}</div><p class="loader-title">Your growing space is ready</p><span class="loader-caption">CO-PLANT · GROW WITH CONFIDENCE</span></div>`
}
