// Google Analytics 4 for stackrangers.mnzailabs.com.
// Follows the same rules as mnzailabs.com: no Google signals, no ads personalization,
// cookies limited to 180 days, notice with immediate opt-out in most regions and prior
// consent (opt-in) for the EEA, the United Kingdom, Switzerland and any visit we cannot place.

// Same GA4 property as mnzailabs.com. Reports can be split by hostname. To use a separate
// data stream or property later, change only this constant.
export const GA_ID = 'G-Q4P7T06N5J'
export const PRODUCTION_HOSTNAME = 'stackrangers.mnzailabs.com'
export const CONSENT_KEY = 'stackrangers-analytics-consent-v1'
export const CONSENT_EVENT = 'stackrangers:analytics-consent-changed'
export const OPEN_SETTINGS_EVENT = 'stackrangers:open-privacy-settings'
const MAX_AGE_MS = 180 * 24 * 60 * 60 * 1000
const COOKIE_SECONDS = 180 * 24 * 60 * 60

// Only the production domain is measured, so local builds, pull request builds and the
// github.io address never send data.
export function shouldLoadAnalytics(hostname) {
  return hostname === PRODUCTION_HOSTNAME
}

// This page is static (GitHub Pages), so there is no server to read the visitor's country as
// mnzailabs.com does. The browser's time zone is used instead. Every European zone, the
// Atlantic islands of EEA countries, UTC-style zones and anything missing require consent.
const OPT_IN_ZONE = /^(Europe\/|Atlantic\/(Reykjavik|Canary|Madeira|Azores|Faroe|Faeroe)$|Arctic\/Longyearbyen$)/
export function privacyRegion(timeZone) {
  if (typeof timeZone !== 'string' || !timeZone.includes('/')) return 'optin'
  if (timeZone.startsWith('Etc/') || OPT_IN_ZONE.test(timeZone)) return 'optin'
  return 'notice'
}

export function currentRegion() {
  try {
    return privacyRegion(Intl.DateTimeFormat().resolvedOptions().timeZone)
  } catch {
    return 'optin'
  }
}

export function shouldActivate(hostname, region, choice) {
  if (!shouldLoadAnalytics(hostname) || choice === 'rejected') return false
  return choice === 'accepted' || (region === 'notice' && choice === 'unset')
}

// Launch posts link to the page with ?ref=<channel>. GA4 reads utm_* parameters by itself
// but not ref, so ref becomes the session's source. utm_* always wins when present.
const SOCIAL_SOURCES = new Set(['x', 'twitter', 'linkedin', 'youtube', 'reddit', 'facebook', 'instagram', 'threads', 'bluesky', 'mastodon', 'discord', 'tiktok'])
export function campaignFromSearch(search) {
  const params = new URLSearchParams(search || '')
  if (params.has('utm_source')) return {}
  const ref = (params.get('ref') || '').trim().toLowerCase()
  if (!/^[a-z0-9][a-z0-9._-]{0,39}$/.test(ref)) return {}
  return { campaign_source: ref, campaign_medium: SOCIAL_SOURCES.has(ref) ? 'social' : 'referral' }
}

// gtag.js only processes `arguments` objects. An arrow function with rest params pushes
// arrays, which gtag.js ignores silently, so this must stay a classic function.
export function createGtag(dataLayer) {
  return function gtag() {
    dataLayer.push(arguments)
  }
}

export function readConsent(storage = safeStorage()) {
  if (!storage) return 'unavailable'
  try {
    const raw = storage.getItem(CONSENT_KEY)
    if (!raw) return 'unset'
    const saved = JSON.parse(raw)
    if (typeof saved.at !== 'number' || saved.at > Date.now()) return 'unset'
    // An opt-out never expires; an opt-in expires after 180 days.
    if (saved.choice === 'rejected') return 'rejected'
    if (saved.choice === 'accepted' && Date.now() - saved.at < MAX_AGE_MS) return 'accepted'
  } catch {
    return 'unavailable'
  }
  return 'unset'
}

export function saveConsent(choice, storage = safeStorage()) {
  let saved = false
  try {
    if (storage) {
      storage.setItem(CONSENT_KEY, JSON.stringify({ choice, at: Date.now() }))
      saved = true
    }
  } catch {
    // Storage blocked: the choice still applies to this page view.
  }
  window.dispatchEvent(new Event(CONSENT_EVENT))
  return saved
}

function safeStorage() {
  try {
    const storage = window.localStorage
    const probe = 'stackrangers-storage-probe'
    storage.setItem(probe, '1')
    storage.removeItem(probe)
    return storage
  } catch {
    return null
  }
}

export function clearAnalyticsCookies() {
  for (const part of document.cookie.split(';')) {
    const name = part.trim().split('=')[0]
    if (!name.startsWith('_ga')) continue
    document.cookie = `${name}=; Max-Age=0; Path=/; SameSite=Lax`
    document.cookie = `${name}=; Max-Age=0; Path=/; Domain=mnzailabs.com; SameSite=Lax`
  }
}

export function startAnalytics(gaId = GA_ID) {
  window.dataLayer = window.dataLayer || []
  const gtag = createGtag(window.dataLayer)
  window.gtag = gtag
  gtag('set', 'allow_google_signals', false)
  gtag('set', 'allow_ad_personalization_signals', false)
  gtag('js', new Date())
  gtag('config', gaId, { cookie_expires: COOKIE_SECONDS, ...campaignFromSearch(window.location.search) })

  const script = document.createElement('script')
  script.async = true
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(gaId)}`
  document.head.appendChild(script)
  return () => {
    script.remove()
    if (window.gtag === gtag) window.gtag = undefined
  }
}
