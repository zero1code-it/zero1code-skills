import { test } from 'node:test'
import assert from 'node:assert/strict'
import { generateKeyPairSync } from 'node:crypto'
import { checkIndex, fingerprint, signIndex, verifyIndex } from './sign-index.mjs'

const raw = Buffer.from('{\n  "schema": 2,\n  "skills": []\n}\n')
const { publicKey, privateKey } = generateKeyPairSync('ed25519')

test('firma e verifica sui byte esatti', () => {
  const sig = signIndex(raw, privateKey)
  assert.ok(verifyIndex(raw, sig, publicKey))
  assert.ok(!verifyIndex(Buffer.concat([raw, Buffer.from(' ')]), sig, publicKey))
  assert.ok(!verifyIndex(raw, sig, generateKeyPairSync('ed25519').publicKey))
  assert.ok(!verifyIndex(raw, '', publicKey))
  assert.equal(fingerprint(publicKey).length, 16)
})

test('rifiuta CR, JSON non valido, schema sbagliato, chiave non Ed25519', () => {
  assert.throws(() => checkIndex(Buffer.from('{"schema":2,"skills":[]}\r\n')), /CR/)
  assert.throws(() => checkIndex(Buffer.from('non json')), /JSON/)
  assert.throws(() => checkIndex(Buffer.from('{"schema":1,"skills":[]}')), /schema 2/)
  assert.throws(() => signIndex(raw, generateKeyPairSync('ec', { namedCurve: 'P-256' }).privateKey), /Ed25519/)
})
