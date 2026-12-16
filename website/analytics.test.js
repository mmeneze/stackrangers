import assert from 'node:assert/strict'
import { test } from 'node:test'
import { campaignFromSearch, createGtag, privacyRegion, shouldActivate, shouldLoadAnalytics } from './analytics.js'

test('only the production domain is measured', () => {
  assert.equal(shouldLoadAnalytics('stackrangers.mnzailabs.com'), true)
  for (const host of ['localhost', 'mmeneze.github.io', 'mnzailabs.com', 'stackrangers.mnzailabs.com.evil.example']) {
    assert.equal(shouldLoadAnalytics(host), false, host)
  }
})

test('European, UTC-style and unknown time zones require consent', () => {
  for (const zone of ['Europe/Lisbon', 'Europe/London', 'Europe/Zurich', 'Atlantic/Azores', 'Atlantic/Reykjavik', 'Arctic/Longyearbyen', 'Etc/UTC', 'UTC', '', undefined]) {
    assert.equal(privacyRegion(zone), 'optin', String(zone))
  }
  for (const zone of ['America/Sao_Paulo', 'America/New_York', 'Asia/Tokyo', 'Atlantic/Bermuda']) {
    assert.equal(privacyRegion(zone), 'notice', zone)
  }
})

test('activation follows region and choice', () => {
  const host = 'stackrangers.mnzailabs.com'
  assert.equal(shouldActivate(host, 'notice', 'unset'), true)
  assert.equal(shouldActivate(host, 'optin', 'unset'), false)
  assert.equal(shouldActivate(host, 'optin', 'accepted'), true)
  assert.equal(shouldActivate(host, 'notice', 'rejected'), false)
  assert.equal(shouldActivate(host, 'notice', 'unavailable'), false)
  assert.equal(shouldActivate('localhost', 'notice', 'accepted'), false)
})

test('ref links become the GA4 source and utm parameters win', () => {
  assert.deepEqual(campaignFromSearch('?ref=x'), { campaign_source: 'x', campaign_medium: 'social' })
  assert.deepEqual(campaignFromSearch('?ref=TabNews'), { campaign_source: 'tabnews', campaign_medium: 'referral' })
  assert.deepEqual(campaignFromSearch('?ref=x&utm_source=newsletter'), {})
  assert.deepEqual(campaignFromSearch('?ref=<script>'), {})
  assert.deepEqual(campaignFromSearch(''), {})
})

test('gtag pushes arguments objects, which gtag.js requires', () => {
  const layer = []
  createGtag(layer)('js', 1)
  assert.equal(Object.prototype.toString.call(layer[0]), '[object Arguments]')
})
