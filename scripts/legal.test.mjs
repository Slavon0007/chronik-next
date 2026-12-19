import { test } from 'node:test'
import assert from 'node:assert/strict'
import { escapeHtml, releaseErrors } from './legal.mjs'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import { buildLegalPages } from './legal.mjs'

test('Missing owner and legal reviews block a public release', () => {
  assert.ok(releaseErrors({}).some(x => x.includes('name')))
  assert.ok(releaseErrors({}).some(x => x.includes('sourceRightsReviewed')))
})
test('Operator text cannot become executable HTML', () => {
  assert.equal(escapeHtml('<script>"&'), '&lt;script&gt;&quot;&amp;')
})
test('Draft pages remain useful, marked as draft and unindexed', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'chronik-legal-'))
  try {
    await buildLegalPages(dir, false)
    for (const file of ['impressum.html','datenschutz.html','hinweise.html']) {
      const html = await readFile(path.join(dir, file), 'utf8')
      assert.match(html, /ENTWURF/)
      assert.match(html, /noindex,nofollow/)
      assert.match(html, /href="\.\/"/)
    }
  } finally { await rm(dir, { recursive: true, force: true }) }
})

test('Completed configuration passes validation but a cloud API still blocks release', () => {
  const config = Object.fromEntries(['hostingDetails','hostingRetention','emailProvider','emailRetention','catalogueRetention','name','street','postalCode','city','country','authorityName'].map(k => [k, 'Release test fixture']))
  Object.assign(config, { email:'owner@example.org', authorityUrl:'https://example.org/authority', privacyReviewed:true, hostingReviewed:true, sourceRightsReviewed:true })
  assert.deepEqual(releaseErrors(config), [])
  const previous = process.env.VITE_ORGANIZER_API_URL
  try {
    process.env.VITE_ORGANIZER_API_URL = 'https://example.org/api'
    assert.ok(releaseErrors(config).some(x => x.includes('Cloud services')))
  } finally {
    if (previous === undefined) delete process.env.VITE_ORGANIZER_API_URL
    else process.env.VITE_ORGANIZER_API_URL = previous
  }
})
