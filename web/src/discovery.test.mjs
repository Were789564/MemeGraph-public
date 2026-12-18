import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { predict } from './discovery.mjs'

const snapshot = JSON.parse(readFileSync(new URL('../public/demo/discovery.json', import.meta.url)))
test('all held-out rankings match the original Python experiment', () => {
  let hits = 0
  const before = structuredClone(snapshot.profiles)
  for (const {meme, hidden, top, rank} of snapshot.trials) {
    const sorted = predict(snapshot, meme, hidden).map(x => x.id)
    assert.deepEqual(sorted.slice(0, 10), top)
    assert.equal(sorted.indexOf(hidden) + 1, rank)
    if (rank <= 10) hits++
  }
  assert.equal(snapshot.trials.length, 94)
  assert.equal(hits/snapshot.trials.length, snapshot.metrics.hit_rate)
  assert.deepEqual(snapshot.profiles, before)
})
test('M115 proposal is absent from the known situations', () => {
  const [best] = predict(snapshot, 'M115')
  assert.equal(best.id, 'S009')
  assert.ok(!snapshot.profiles.M115.known.includes(best.id))
  assert.deepEqual(best.peers.slice(0,2).map(x=>x.id), snapshot.example.because.map(x=>x.meme))
})
