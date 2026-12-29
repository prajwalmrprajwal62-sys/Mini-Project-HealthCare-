// Run with: npm test   (uses Node's built-in test runner, no extra packages)
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { KN_PATTERNS, KN_TEXT } from '../src/data/kn.js'
import { createLatestGuard, maxStartFor, nextFlag, nextPlaybackStart } from '../src/data/playback.js'

const src = fileURLToPath(new URL('../src', import.meta.url))
const read = (file) => readFileSync(join(src, file), 'utf8')
const sources = ['App.jsx', ...['pages', 'components', 'data'].flatMap((dir) =>
  readdirSync(join(src, dir)).filter((name) => /\.jsx?$/.test(name) && name !== 'kn.js').map((name) => `${dir}/${name}`))]
const has = (key) => Object.prototype.hasOwnProperty.call(KN_TEXT, key)
const literal = /'((?:[^'\\\n]|\\.)*)'/g
const unescape = (text) => text.replace(/\\(.)/g, '$1')

test('every tr() literal on every page has Kannada', () => {
  const missing = []
  for (const file of sources) {
    for (const match of read(file).matchAll(/\btr\(\s*'((?:[^'\\\n]|\\.)*)'/g)) {
      if (!has(unescape(match[1]))) missing.push(`${file}: ${match[1]}`)
    }
  }
  assert.deepEqual(missing, [])
})

test('status badges, pipeline steps and limitations have Kannada', () => {
  const badge = [...read('components/StatusBadge.jsx').matchAll(/label: '([^']+)'/g)].map((m) => m[1])
  const lists = [['pages/SystemInformation.jsx', 'PIPELINE_NODES'], ['pages/SystemInformation.jsx', 'LIMITATIONS'], ['pages/Recordings.jsx', 'PROCESSING_STEPS']]
    .flatMap(([file, name]) => {
      const body = read(file).match(new RegExp(`const ${name} = \\[([\\s\\S]*?)\\n\\]`))[1]
      return [...body.matchAll(literal)].map((m) => unescape(m[1]))
    })
  assert.ok(badge.length > 5 && lists.length > 10)
  assert.deepEqual([...badge, ...lists].filter((key) => !has(key)), [])
})

test('placeholders survive translation', () => {
  const names = (text) => (text.match(/\{\w+\}/g) || []).sort().join()
  for (const [en, kn] of Object.entries(KN_TEXT)) assert.equal(names(kn), names(en), en)
})

test('dynamic server messages are matched', () => {
  for (const text of ['Annotated event (x)', "MIT-BIH annotation symbol 'A'", 'Request failed (500)', 'accepted_attempt_2']) {
    assert.ok(KN_PATTERNS.some(([pattern]) => pattern.test(text)), text)
  }
})

test('playback steps one second and stops at the last window', () => {
  const max = maxStartFor(100, 15)
  assert.equal(max, 85)
  assert.equal(nextPlaybackStart(10, max), 11)
  assert.equal(nextPlaybackStart(84.6, max), 85)
  assert.equal(nextPlaybackStart(85, max), 85)
  assert.equal(maxStartFor(8, 15), 0)
  assert.equal(maxStartFor(undefined, 15), 0)
})

test('next flag always moves forward and ends', () => {
  const events = [{ id: 'b', time_seconds: 99 }, { id: 'a', time_seconds: 40 }]
  let start = 0
  const visited = []
  for (let hit = nextFlag(events, start, 15, 85); hit; hit = nextFlag(events, start, 15, 85)) {
    visited.push(hit.event.id)
    start = hit.start
  }
  assert.deepEqual(visited, ['a', 'b'])
  assert.equal(start, 85)
})

test('a slow older reply is ignored', () => {
  const begin = createLatestGuard()
  const older = begin()
  const newer = begin()
  assert.equal(older(), false)
  assert.equal(newer(), true)
})
