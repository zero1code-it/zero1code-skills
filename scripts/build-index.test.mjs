// node --test
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'
import { check, external, hosted, render, versionErrors } from './build-index.mjs'

// a version is added when the test says nothing about it (the zero1work fixtures set their own)
const withVersion = (front) => /zero1work|version:/.test(front) ? front
  : front.includes('metadata:\n') ? front.replace('metadata:\n', 'metadata:\n  version: 1.0.0\n') : `${front}\nmetadata:\n  version: 1.0.0`
const skill = (root, name, front, extra = {}) => {
  front = withVersion(front)
  const dir = join(root, 'skills', name)
  mkdirSync(dir, { recursive: true })
  writeFileSync(join(dir, 'SKILL.md'), `---\n${front}\n---\nBody\n`)
  for (const [file, body] of Object.entries(extra)) {
    mkdirSync(join(dir, file, '..'), { recursive: true })
    writeFileSync(join(dir, file), body)
  }
}

test('valid hosted skill is indexed with metadata and script flag', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'good', 'name: good\ndescription: >\n  Does a\n  thing.\nlicense: MIT\nmetadata:\n  category: dev\n  author: zero1', { 'scripts/run.sh': 'echo' })
  const { errors, skills } = hosted(root)
  assert.deepEqual(errors, [])
  assert.equal(skills[0].description, 'Does a thing.')
  assert.equal(skills[0].category, 'dev')
  assert.equal(skills[0].hasScripts, true)
  assert.deepEqual(skills[0].groups, ['zero1code skill'])
  assert.deepEqual(hosted(root, { good: ['Office e documenti'] }).skills[0].groups, ['zero1code skill', 'Office e documenti'])
  assert.deepEqual(skills[0].files.map((f) => f.path), ['SKILL.md', 'scripts/run.sh'])
})

test('default skills are marked, and a default that is not hosted here is an error', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'good', 'name: good\ndescription: Does.\nlicense: MIT')
  skill(root, 'plain', 'name: plain\ndescription: Does.\nlicense: MIT')
  const { errors, skills } = hosted(root, {}, ['good'])
  assert.deepEqual(errors, [])
  assert.equal(skills.find((s) => s.name === 'good').default, true)
  assert.equal('default' in skills.find((s) => s.name === 'plain'), false)
  assert.deepEqual(hosted(root, {}, ['missing']).errors, ['defaultSkills: missing is not a skill hosted in skills/'])
})

test('metadata.defaultFor is validated and copied into the index', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'ok', 'name: ok\ndescription: Does.\nlicense: MIT\nmetadata:\n  defaultFor: ["other-app"]')
  skill(root, 'plain', 'name: plain\ndescription: Does.\nlicense: MIT')
  const { errors, skills } = hosted(root)
  assert.deepEqual(errors, [])
  assert.deepEqual(skills.find((s) => s.name === 'ok').defaultFor, ['other-app'])
  assert.equal('defaultFor' in skills.find((s) => s.name === 'plain'), false)
  for (const bad of ['other-app', '[]', '[1]', '["Zero 1"]', '["a","a"]']) {
    const r = mkdtempSync(join(tmpdir(), 'skills-'))
    skill(r, 'bad', `name: bad\ndescription: Does.\nlicense: MIT\nmetadata:\n  defaultFor: ${bad}`)
    assert.equal(hosted(r).errors.length, 1, bad)
  }
})

test('name mismatch, missing description and license are all reported', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'bad', 'name: other')
  assert.equal(hosted(root).errors.length, 3)
})

const REF = 'a'.repeat(40)
const files = {
  'pkg/demo/SKILL.md': '---\nname: demo\ndescription: Demo\n---\nHi\n',
  'pkg/demo/run.py': 'print(1)\n',
  'pkg/other/SKILL.md': '---\nname: other\ndescription: Other\n---\n',
  LICENSE: 'MIT text\n',
}
const fakeFetch = async (url) => {
  const u = String(url)
  if (u.includes('/git/trees/')) {
    return Response.json({ truncated: false, tree: Object.entries(files).map(([path, body]) => ({ path, type: 'blob', mode: '100644', size: body.length })) })
  }
  const path = decodeURIComponent(u.split(`/${REF}/`)[1])
  return path in files ? new Response(files[path]) : new Response('', { status: 404 })
}
const catalog = { sources: [{ repo: 'acme/skills', ref: REF, license: 'MIT', licenseFiles: ['LICENSE'], skills: [{ name: 'demo', path: 'pkg/demo', groups: ['Sviluppo web', 'Design e UI'] }] }] }

test('external skill: files pinned to the commit, license file added, only its own folder', async () => {
  const { errors, skills } = await external(catalog, { fetchImpl: fakeFetch })
  assert.deepEqual(errors, [])
  assert.deepEqual(skills[0].files.map((f) => f.path), ['LICENSE', 'SKILL.md', 'run.py'])
  assert.equal(skills[0].files[1].url, `https://raw.githubusercontent.com/acme/skills/${REF}/pkg/demo/SKILL.md`)
  assert.equal(skills[0].hasScripts, true)
  assert.deepEqual(skills[0].groups, ['Sviluppo web', 'Design e UI'])
})

test('an external skill without groups is rejected', async () => {
  const bad = { sources: [{ ...catalog.sources[0], skills: [{ name: 'demo', path: 'pkg/demo' }] }] }
  const { errors } = await external(bad, { fetchImpl: fakeFetch })
  assert.match(errors[0], /groups/)
})

test('external skill with a frontmatter name that differs from the catalog name is rejected', async () => {
  const bad = { sources: [{ ...catalog.sources[0], skills: [{ name: 'renamed', path: 'pkg/demo', groups: ['Sviluppo web'] }] }] }
  const { errors } = await external(bad, { fetchImpl: fakeFetch })
  assert.match(errors[0], /must equal "renamed"/)
})

test('check passes on a fresh index and fails when catalog.json drifts', async () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  const ext = await external(catalog, { fetchImpl: fakeFetch })
  const text = render([...hosted(root).skills, ...ext.skills])
  assert.deepEqual(check(root, text, catalog), [])
  const moved = { sources: [{ ...catalog.sources[0], ref: 'b'.repeat(40) }] }
  assert.equal(check(root, text, moved).length, 1)
})

test('hosted copies do not get the own group and are validated', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'copy', 'name: copy\ndescription: Does.\nlicense: MIT')
  const ok = { copy: { repo: 'a/b', ref: REF, path: 'p', license: 'MIT', exclude: ['x'], extraFiles: { LICENSE: 'LICENSE' }, edits: [{ file: 'SKILL.md', from: 'a', to: '' }] } }
  const r = hosted(root, { copy: ['Sviluppo web'] }, [], ok)
  assert.deepEqual(r.errors, [])
  assert.deepEqual(r.skills[0].groups, ['Sviluppo web'])
  assert.match(hosted(root, {}, [], { copy: { ...ok.copy, ref: 'x', edits: [{ file: 'SKILL.md', from: 1 }] } }).errors.join(), /ref must be[\s\S]*edits must be/)
  assert.deepEqual(hosted(root, {}, [], { gone: ok.copy }).errors, ['hostedCopies: gone is not a skill hosted in skills/'])
})

const zero1work = ({ name = 'zero1work-word', description = 'Usala quando serve.', label = 'guida per Word', version = '1.0.0', useFor = '["word"]' } = {}) =>
  [`name: ${name}`, `description: ${description}`, 'license: MIT', 'metadata:', '  defaultFor: ["zero1work"]',
    ...(label === null ? [] : [`  label: "${label}"`]), ...(version === null ? [] : [`  version: "${version}"`]), ...(useFor === null ? [] : [`  useFor: ${useFor}`])].join('\n')

const zErrors = (front, extra = {}, name = 'zero1work-word') => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, name, front, extra)
  return hosted(root).errors
}

test('a well formed zero1work skill passes; useFor and label are copied into the index', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'zero1work-word', zero1work(), { 'references/a.md': 'x', 'b.txt': 'y' })
  const { errors, skills } = hosted(root)
  assert.deepEqual(errors, [])
  assert.deepEqual(skills[0].useFor, ['word'])
  assert.equal(skills[0].version, '1.0.0')
  assert.equal(skills[0].label, 'guida per Word')
  assert.match(render(skills), /"schema": 2/)
  // useFor is always explicit for zero1work, also when the frontmatter leaves it out
  const other = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(other, 'zero1work-word', zero1work({ useFor: null }))
  assert.deepEqual(hosted(other).skills[0].useFor, [])
})

test('useFor and label are validated on any skill', () => {
  for (const bad of ['word', '[]', '["txt"]', '["word","word"]']) {
    const errors = zErrors(`name: a\ndescription: Does.\nlicense: MIT\nmetadata:\n  useFor: ${bad}`, {}, 'a')
    assert.equal(errors.length, 1, bad)
    assert.match(errors[0], /useFor/)
  }
  for (const bad of ['ab', 'x'.repeat(41), 'guida\u0007 Word']) {
    assert.match(zErrors(zero1work({ label: bad })).join(), /label must be/, JSON.stringify(bad))
  }
})

test('every rule of a zero1work skill is enforced', () => {
  assert.match(zErrors(zero1work({ name: 'other' }), {}, 'other').join(), /zero1work-<topic>/)
  assert.match(zErrors(zero1work(), { 'data.json': '{}' }).join(), /only \.md\/\.txt/)
  assert.match(zErrors(zero1work(), { 'scripts/a.md': 'x' }).join(), /no scripts/)
  assert.match(zErrors(zero1work({ label: null })).join(), /label is required/)
  assert.match(zErrors(zero1work({ version: null })).join(), /version \(semver/)
  assert.match(zErrors(zero1work({ version: '1.0' })).join(), /version \(semver/)
  for (const v of ['1.0.0-beta', '1.0.0+1', 'v1.0.0']) assert.match(zErrors(zero1work({ version: v })).join(), /version \(semver/, v)
  assert.match(zErrors(zero1work({ description: 'Quando serve.' })).join(), /must start with/)
  assert.deepEqual(zErrors(zero1work({ description: 'Usala quando '.padEnd(300, 'a') })), [])
  assert.match(zErrors(zero1work({ description: 'Usala quando '.padEnd(301, 'a') })).join(), /301 characters, max 300/)
  // folded description: counted after the lines are joined
  assert.match(zErrors(zero1work({ description: `>\n  Usala quando ${'a'.repeat(150)}\n  ${'b'.repeat(150)}` })).join(), /max 300/)
  assert.match(zErrors(zero1work(), { 'SKILL.md': `---\n${zero1work()}\n---\n${'a'.repeat(10_000)}` }).join(), /SKILL\.md is \d+ characters, max 10000/)
  assert.deepEqual(zErrors(zero1work({ useFor: null }), { 'SKILL.md': `---\n${zero1work({ useFor: null })}\n---\n${'a'.repeat(10_000)}` }), [])
  assert.match(zErrors(zero1work(), { 'references/a.md': 'a'.repeat(30_001) }).join(), /a\.md is 30001 characters, max 30000/)
})

test('at most one zero1work guide per file type and at most 8 zero1work skills', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'zero1work-word', zero1work())
  skill(root, 'zero1work-due', zero1work({ name: 'zero1work-due' }))
  assert.match(hosted(root).errors.join(), /only one skill can have useFor "word": zero1work-due, zero1work-word/)
  const many = mkdtempSync(join(tmpdir(), 'skills-'))
  for (let i = 1; i <= 9; i++) skill(many, `zero1work-s${i}`, zero1work({ name: `zero1work-s${i}`, useFor: null }))
  assert.match(hosted(many).errors.join(), /9 skills or guides for zero1work, max 8/)
})

test('a skill with scripts can carry a text-only zero1work guide', () => {
  const guide = (o) => `---\n${zero1work(o).replace(/^(name|license|  defaultFor).*\n/gm, '')}\n---\nx`
  const build = (files) => {
    const root = mkdtempSync(join(tmpdir(), 'skills-'))
    skill(root, 'pdf', 'name: pdf\ndescription: Does.\nlicense: MIT', { 'scripts/a.py': 'x', ...files })
    return { root, ...hosted(root) }
  }
  const ok = build({ 'zero1work/guida.md': guide({ useFor: '["pdf"]', label: 'guida per i PDF' }), 'zero1work/references/a.md': 'x' })
  assert.deepEqual(ok.errors, [])
  assert.equal(ok.skills[0].hasScripts, true)
  assert.equal(ok.skills[0].defaultFor, undefined)
  assert.deepEqual(ok.skills[0].guides, { zero1work: { path: 'zero1work/guida.md', description: 'Usala quando serve.', version: '1.0.0', useFor: ['pdf'], label: 'guida per i PDF' } })
  assert.match(build({ 'zero1work/a.md': 'x' }).errors.join(), /guida\.md missing/)
  assert.match(build({ 'zero1work/guida.md': guide(), 'zero1work/run.py': 'x' }).errors.join(), /only \.md\/\.txt/)
  assert.match(build({ 'zero1work/guida.md': guide({ version: null }) }).errors.join(), /version \(semver/)
  assert.match(build({ 'zero1work/guida.md': guide() + 'a'.repeat(10_000) }).errors.join(), /guida\.md is \d+ characters, max 10000/)
  assert.match(build({ 'zero1work/guida.md': guide(), 'zero1work/skill.md': 'x' }).errors.join(), /SKILL\.md is not allowed/)
  assert.match(build({ 'Zero1work/guida.md': guide() }).errors.join(), /named exactly/)
  assert.match(build({ 'zero1work/guida.md': guide(), 'zero1work/scripts/a.md': 'x' }).errors.join(), /no scripts/)
  assert.match(build({ 'zero1work/guida.md': guide(), 'zero1work/a.md': Buffer.from([0xff, 0xfe]) }).errors.join(), /not valid UTF-8/)
  // the author of a copied skill cannot publish a guide of ours through the automatic update
  const copy = { pdf: { repo: 'a/b', ref: REF, path: 'p', license: 'MIT', exclude: [], extraFiles: {}, edits: [] } }
  const theirs = hosted(ok.root, {}, [], copy)
  assert.match(theirs.errors.join(), /not allowed in a copy/)
  assert.equal(theirs.skills[0].guides, undefined)
  // a guide and a zero1work-* skill cannot both claim a file type
  skill(ok.root, 'zero1work-due', zero1work({ name: 'zero1work-due', useFor: '["pdf"]' }))
  assert.match(hosted(ok.root).errors.join(), /only one skill can have useFor "pdf": pdf, zero1work-due/)
})

test('our own skills need a version, higher than the published one when the content changes', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  const put = (version, body = 'x', guide = '1.0.0', text = 'g') => {
    skill(root, 'pdf', `name: pdf\ndescription: Does.\nlicense: MIT\nmetadata:\n  version: ${version}`, {
      'scripts/a.py': body, 'zero1work/guida.md': `---\n${zero1work({ version: guide, useFor: '["pdf"]' }).replace(/^(name|license|  defaultFor).*\n/gm, '')}\n---\n${text}` })
    return hosted(root)
  }
  for (const bad of ['1.0', 'v1.0.0', '1.0.0-beta']) assert.match(put(bad).errors.join(), /version \(semver/, bad)
  const published = put('1.9.0')
  assert.deepEqual(published.errors, [])
  assert.equal(published.skills[0].version, '1.9.0')
  const errors = (...a) => versionErrors(put(...a).skills, published)
  assert.deepEqual(errors('1.9.0'), [])
  assert.match(errors('1.9.0', 'y').join(), /must be higher than the published 1\.9\.0/)
  assert.equal(errors('1.8.9', 'y').length, 1)
  assert.deepEqual(errors('1.10.0', 'y'), []) // numeric, not alphabetical
  assert.match(errors('2.0.0', 'x', '1.0.0', 'new').join(), /guida\.md.*higher than the published 1\.0\.0/)
  assert.deepEqual(errors('2.0.0', 'x', '1.0.1', 'new'), [])
  // published before versions existed, or a skill that is new
  assert.deepEqual(versionErrors(put('1.0.0', 'y').skills, { skills: [{ name: 'pdf', files: [] }] }), [])
  assert.deepEqual(versionErrors(put('1.0.0', 'y').skills, { skills: [] }), [])
  // a copy of someone else's work follows its commit: no version
  const copy = { good: { repo: 'a/b', ref: REF, path: 'p', license: 'MIT', exclude: [], extraFiles: {}, edits: [] } }
  const r = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(r, 'good', 'name: good\ndescription: Does.\nlicense: MIT')
  assert.equal('version' in hosted(r, {}, [], copy).skills[0], false)
})

test('the skills of this repository follow the rules', () => {
  const root = join(import.meta.dirname, '..')
  const catalog = JSON.parse(readFileSync(join(root, 'catalog.json'), 'utf8'))
  assert.deepEqual(hosted(root, catalog.hostedGroups, catalog.defaultSkills, catalog.hostedCopies).errors, [])
})

test('CRLF files are refused: git publishes LF, so the sha256 would not match', () => {
  const root = mkdtempSync(join(tmpdir(), 'skills-'))
  skill(root, 'good', 'name: good\ndescription: x\nlicense: MIT', { 'a.md': 'one\r\ntwo\r\n' })
  assert.match(hosted(root).errors.join('\n'), /a\.md: CRLF line endings/)
})
