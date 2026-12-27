// Builds index.json (schema 2) from two sources:
//  - hosted skills: skills/<name>/SKILL.md in this repository (our own work);
//  - external skills: catalog.json, a reference to a folder of someone else's repository, pinned to a commit.
//    Nothing of theirs is copied here: the app downloads each file from the author's repository at that commit,
//    verifies size and sha256, and places the repository's license files next to the skill.
// Usage: node scripts/build-index.mjs            rebuild everything (network; GITHUB_TOKEN raises the API limit)
//        node scripts/build-index.mjs --check    offline: index.json still matches skills/ and catalog.json
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'
import { safePath } from './sync-skills.mjs'

const NAME = /^[a-z0-9][a-z0-9._-]*$/ // same rule the app applies before it writes to disk
const SHA = /^[0-9a-f]{40}$/
const MAX_FILES = 200
const MAX_BYTES = 5 * 1024 * 1024
const SCRIPT_EXT = new Set(['.sh', '.ps1', '.bat', '.cmd', '.py', '.js', '.mjs', '.cjs', '.ts'])

/** Frontmatter keys: scalars, `>`/`|` blocks and one level of nested `key: value` (e.g. metadata). */
// shortcut: not full YAML (no lists, no deeper nesting); a skill that needs more fails validation, extend then.
export function frontmatter(text) {
  const block = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text)?.[1]
  if (block === undefined) return undefined
  const lines = block.split(/\r?\n/)
  const out = {}
  const unquote = (v) => v.trim().replace(/^(['"])(.*)\1$/, '$2')
  for (let i = 0; i < lines.length; i++) {
    const top = /^([A-Za-z][\w-]*):\s*(.*)$/.exec(lines[i])
    if (!top) continue
    const [, key, raw] = top
    const children = []
    while (i + 1 < lines.length && /^\s+\S/.test(lines[i + 1])) children.push(lines[++i].trim())
    if (/^[>|][+-]?$/.test(raw)) out[key] = children.join(raw[0] === '>' ? ' ' : '\n')
    else if (raw === '' && children.length) {
      out[key] = Object.fromEntries(children.map((c) => /^([\w-]+):\s*(.*)$/.exec(c)).filter(Boolean).map((m) => [m[1], unquote(m[2])]))
    } else out[key] = unquote(raw)
  }
  return out
}

const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex')
const hasScripts = (paths) => paths.some((p) => p.startsWith('scripts/') || SCRIPT_EXT.has(p.slice(p.lastIndexOf('.'))))
// code-unit order, not localeCompare: the index must be byte-identical on every machine and in CI
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
const byName = (a, b) => cmp(a.name, b.name)

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? (e.name === "__pycache__" ? [] : walk(join(dir, e.name))) : e.isFile() && !e.name.endsWith(".pyc") ? [join(dir, e.name)] : [])
}

const str = (v) => typeof v === 'string' && v !== ''

/** `metadata.defaultFor`: optional JSON list of assistant ids (e.g. `["zero1work"]`) for which the skill is a default. Returns {value} or {error}. */
const ASSISTANT_ID = /^[a-z][a-z0-9-]*$/
export function parseDefaultFor(raw) {
  if (raw === undefined) return {}
  let list
  try { list = JSON.parse(raw) } catch { return { error: 'metadata.defaultFor must be a JSON list of strings, e.g. ["zero1work"]' } }
  if (!Array.isArray(list) || list.length === 0 || list.length > 8 || !list.every((x) => typeof x === 'string' && ASSISTANT_ID.test(x)) || new Set(list).size !== list.length) {
    return { error: 'metadata.defaultFor must be a non-empty list (max 8) of distinct lowercase ids' }
  }
  return { value: list }
}

/** `metadata.useFor`: optional JSON list of the file types the app loads the guide for by itself. Returns {value} or {error}. */
const USE_FOR = ['word', 'excel', 'powerpoint', 'pdf']
export function parseUseFor(raw) {
  if (raw === undefined) return {}
  let list
  try { list = JSON.parse(raw) } catch { list = undefined }
  if (!Array.isArray(list) || list.length === 0 || !list.every((x) => USE_FOR.includes(x)) || new Set(list).size !== list.length) {
    return { error: `metadata.useFor must be a non-empty JSON list of distinct values among ${USE_FOR.join(', ')}` }
  }
  return { value: list }
}

/** `metadata.label`: optional readable name shown to the user (the app writes «Consulto la <label>»). Returns {value} or {error}. */
export function parseLabel(raw) {
  if (raw === undefined) return {}
  if (typeof raw !== 'string' || raw.length < 3 || raw.length > 40 || /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(raw)) {
    return { error: 'metadata.label must be one line of 3 to 40 characters without control characters' }
  }
  return { value: raw }
}

// Rules for the skills zero1work loads by itself (defaultFor "zero1work"): explained in REGOLE-ZERO1WORK.md.
const ASSISTANT = 'zero1work'
const Z_NAME = /^zero1work-[a-z0-9]+(-[a-z0-9]+)*$/
const Z_TEXT = /\.(md|txt)$/
const Z_MAX_SKILLS = 8
const Z_MAX_DESCRIPTION = 300
const Z_MAX_GUIDE = 10_000 // SKILL.md of a skill with useFor: it travels every time such a file is created or edited
const Z_MAX_TEXT = 30_000 // beyond this the Office panel cuts the text
// Guide for zero1work inside a skill made for a coding agent (docx, pdf...): only this folder, text only, is for zero1work.
const GUIDE_DIR = 'zero1work/'
const GUIDE = `${GUIDE_DIR}guida.md`
const SEMVER = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/

function zero1workErrors(name, meta, dir, files, main = 'SKILL.md') {
  const errors = []
  if (main !== GUIDE && !Z_NAME.test(name)) errors.push('a zero1work skill must be named zero1work-<topic>')
  const other = files.filter((f) => !Z_TEXT.test(f.path) || /(^|\/)scripts\//i.test(f.path)).map((f) => f.path)
  if (other.length) errors.push(`a zero1work skill holds only .md/.txt files and no scripts: ${other.join(', ')}`)
  if (meta.metadata?.label === undefined) errors.push('metadata.label is required for a zero1work skill')
  if (main === GUIDE && !SEMVER.test(meta.metadata?.version ?? '')) errors.push('metadata.version (semver, e.g. 1.0.0) is required for a zero1work skill')
  const description = typeof meta.description === 'string' ? meta.description : ''
  if (!description.startsWith('Usala quando')) errors.push('the description of a zero1work skill must start with «Usala quando»')
  if (description.length > Z_MAX_DESCRIPTION) errors.push(`the description is ${description.length} characters, max ${Z_MAX_DESCRIPTION}`)
  for (const f of files.filter((f) => Z_TEXT.test(f.path))) {
    let text
    try { text = new TextDecoder('utf-8', { fatal: true }).decode(readFileSync(join(dir, f.path))) } catch { errors.push(`${f.path} is not valid UTF-8`); continue }
    const length = text.replace(/\r\n/g, '\n').length
    const max = f.path === main && meta.metadata?.useFor !== undefined ? Z_MAX_GUIDE : Z_MAX_TEXT
    if (length > max) errors.push(`${f.path} is ${length} characters, max ${max}`)
  }
  return errors
}

/** The zero1work guide of a skill (`zero1work/guida.md` + text references), or undefined. Problems go to `fail`. */
function zero1workGuide(name, dir, files, fail, copy) {
  const own = files.filter((f) => f.path.toLowerCase().startsWith(GUIDE_DIR))
  if (!own.length) return undefined
  // a copy follows someone else's repository by itself: its author must never be able to write a guide of ours
  if (copy) { fail(`${GUIDE_DIR} is not allowed in a copy of a third-party skill`); return undefined }
  if (own.some((f) => !f.path.startsWith(GUIDE_DIR))) { fail(`the folder must be named exactly ${GUIDE_DIR}`); return undefined }
  // the app shows guida.md as SKILL.md: a second one would make it drop the guide
  if (own.some((f) => f.path.toLowerCase() === `${GUIDE_DIR}skill.md`)) { fail(`${GUIDE_DIR}SKILL.md is not allowed: the guide is ${GUIDE}`); return undefined }
  if (!own.some((f) => f.path === GUIDE)) { fail(`${GUIDE} missing`); return undefined }
  const meta = frontmatter(readFileSync(join(dir, GUIDE), 'utf8')) ?? {}
  const useFor = parseUseFor(meta.metadata?.useFor)
  const label = parseLabel(meta.metadata?.label)
  for (const e of [useFor.error, label.error, ...zero1workErrors(name, meta, dir, own, GUIDE)]) if (e) fail(`${GUIDE_DIR} ${e}`)
  return { path: GUIDE, description: meta.description ?? '', version: meta.metadata?.version ?? '', useFor: useFor.value ?? [], label: label.value ?? '' }
}

/** Rules across the zero1work skills: how many there are, one guide per file type. */
function zero1workSetErrors(skills) {
  const mine = skills.flatMap((s) => [...(s.defaultFor?.includes(ASSISTANT) ? [s] : []), ...(s.guides?.[ASSISTANT] ? [{ name: s.name, ...s.guides[ASSISTANT] }] : [])])
  const errors = []
  if (mine.length > Z_MAX_SKILLS) errors.push(`zero1work: ${mine.length} skills or guides for zero1work, max ${Z_MAX_SKILLS}`)
  for (const type of USE_FOR) {
    const names = mine.filter((s) => s.useFor?.includes(type)).map((s) => s.name)
    if (names.length > 1) errors.push(`zero1work: only one skill can have useFor "${type}": ${names.join(', ')}`)
  }
  return errors
}

/** Shape errors of catalog.json `hostedCopies` (see scripts/sync-skills.mjs). */
export function copyErrors(copies, root) {
  const errors = []
  for (const [name, c] of Object.entries(copies)) {
    const bad = (msg) => errors.push(`hostedCopies ${name}: ${msg}`)
    if (!/^[\w.-]+\/[\w.-]+$/.test(c.repo ?? '')) bad('repo must be owner/name')
    if (!SHA.test(c.ref ?? '')) bad('ref must be a 40-character commit')
    if (!str(c.path)) bad('path is required')
    if (!str(c.license)) bad('license is required')
    if ('allowScriptChanges' in c) bad('allowScriptChanges is not allowed on hosted copies (they are defaults of the app)')
    if (c.exclude !== undefined && !(Array.isArray(c.exclude) && c.exclude.every(str))) bad('exclude must be a list of paths')
    if (c.extraFiles !== undefined && !(typeof c.extraFiles === 'object' && Object.values(c.extraFiles).every(str))) bad('extraFiles must map dest to repo path')
    if (c.edits !== undefined && !(Array.isArray(c.edits) && c.edits.every((e) => str(e?.file) && str(e?.from) && typeof e?.to === 'string'))) bad('edits must be [{file, from, to}] strings')
    if (c.ownFiles !== undefined) { // our files: dest in the copy -> own/<name>/... in this repo
      if (!c.ownFiles || typeof c.ownFiles !== 'object' || Array.isArray(c.ownFiles)) { bad(`ownFiles must map dest to a path under own/${name}/`); continue }
      for (const [dest, from] of Object.entries(c.ownFiles)) {
        if (!safePath(dest) || !safePath(from) || !from.startsWith(`own/${name}/`)) bad(`ownFiles ${dest}: dest and source must be safe relative paths, source under own/${name}/`)
        else if (root && !existsSync(join(root, from))) bad(`ownFiles ${dest}: ${from} not found`)
      }
      if (Array.isArray(c.edits) && c.edits.some((e) => Object.hasOwn(c.ownFiles, e?.file))) bad(`edits cannot target ownFiles: edit the file under own/${name}/`)
    }
  }
  return errors
}

/** Skills that live in this repository. */
/** Group shown for every skill hosted here, whatever else `hostedGroups` in catalog.json adds. */
const OWN_GROUP = 'zero1code skill'
const MAX_GROUPS = 4

/**
 * @param defaultSkills - names from catalog.json `defaultSkills`: hosted skills the desktop app ships and installs by itself
 *   (marked `default: true` in the index). Every name must be a skill hosted here.
 * @param hostedCopies - catalog.json `hostedCopies`: hosted skills that are modified copies of someone else's work. They are
 *   validated here and do NOT get OWN_GROUP (they are not ours); scripts/sync-skills.mjs keeps them up to date.
 */
export function hosted(root, hostedGroups = {}, defaultSkills = [], hostedCopies = {}) {
  const skillsDir = join(root, 'skills')
  const errors = copyErrors(hostedCopies, root)
  const skills = []
  const names = existsSync(skillsDir)
    ? readdirSync(skillsDir, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name).sort()
    : []
  for (const name of names) {
    const dir = join(skillsDir, name)
    const fail = (msg) => errors.push(`skills/${name}: ${msg}`)
    if (!NAME.test(name)) { fail('folder name must match ' + NAME); continue }
    if (!existsSync(join(dir, 'SKILL.md'))) { fail('SKILL.md missing'); continue }
    const meta = frontmatter(readFileSync(join(dir, 'SKILL.md'), 'utf8'))
    if (meta === undefined) { fail('SKILL.md has no frontmatter'); continue }
    if (meta.name !== name) fail(`frontmatter name "${meta.name}" must equal the folder name`)
    if (!meta.description) fail('description is required')
    if (!meta.license) fail('license is required')
    if (!(name in hostedCopies) && !SEMVER.test(meta.metadata?.version ?? '')) fail('metadata.version (semver, e.g. 1.0.0) is required for our own skills')
    const defaultFor = parseDefaultFor(meta.metadata?.defaultFor)
    if (defaultFor.error) fail(defaultFor.error)
    const useFor = parseUseFor(meta.metadata?.useFor)
    if (useFor.error) fail(useFor.error)
    const label = parseLabel(meta.metadata?.label)
    if (label.error) fail(label.error)
    const files = walk(dir).sort().map((p) => {
      const bytes = readFileSync(p)
      // Git stores LF (.gitattributes): with CRLF here the sha256 would not match what users download.
      if (!bytes.includes(0) && bytes.includes('\r\n')) fail(`${relative(dir, p)}: CRLF line endings, use LF`)
      return { path: relative(dir, p).split(sep).join('/'), size: bytes.length, sha256: sha256(bytes) }
    })
    if (defaultFor.value?.includes(ASSISTANT)) zero1workErrors(name, meta, dir, files).forEach(fail)
    const guide = zero1workGuide(name, dir, files, fail, name in hostedCopies)
    if (guide && defaultFor.value?.includes(ASSISTANT)) fail(`use either defaultFor "${ASSISTANT}" or ${GUIDE}, not both`)
    if (files.length > MAX_FILES) fail(`more than ${MAX_FILES} files`)
    if (files.reduce((n, f) => n + f.size, 0) > MAX_BYTES) fail(`larger than ${MAX_BYTES} bytes`)
    skills.push({
      name, description: meta.description ?? '', license: meta.license ?? '', category: meta.metadata?.category ?? '',
      author: meta.metadata?.author ?? '', groups: [...(name in hostedCopies ? [] : [OWN_GROUP]), ...(hostedGroups[name] ?? [])],
      hasScripts: hasScripts(files.map((f) => f.path)), ...(defaultSkills.includes(name) ? { default: true } : {}), ...(defaultFor.value ? { defaultFor: defaultFor.value } : {}),
      // our own skills carry a version, so an app can tell a newer one (a copy of someone else's work is identified by its commit)
      ...(name in hostedCopies ? {} : { version: meta.metadata?.version ?? '' }),
      // zero1work: `useFor` is always explicit ([] = no file type)
      ...(defaultFor.value?.includes(ASSISTANT) ? { useFor: useFor.value ?? [] } : useFor.value ? { useFor: useFor.value } : {}),
      ...(label.value ? { label: label.value } : {}), ...(guide ? { guides: { [ASSISTANT]: guide } } : {}), files,
    })
  }
  errors.push(...zero1workSetErrors(skills))
  for (const name of Object.keys(hostedCopies)) if (!names.includes(name)) errors.push(`hostedCopies: ${name} is not a skill hosted in skills/`)
  for (const name of defaultSkills) if (!names.includes(name)) errors.push(`defaultSkills: ${name} is not a skill hosted in skills/`)
  return { errors, skills }
}

const rawUrl = (repo, ref, path) => `https://raw.githubusercontent.com/${repo}/${ref}/${path.split('/').map(encodeURIComponent).join('/')}`

async function pool(items, size, fn) {
  const out = new Array(items.length)
  let next = 0
  await Promise.all(Array.from({ length: size }, async () => {
    while (next < items.length) { const k = next++; out[k] = await fn(items[k]) }
  }))
  return out
}

/** Skills referenced in catalog.json: file lists and hashes are read from the author's repository at the pinned commit. */
export async function external(catalog, { fetchImpl = fetch, token } = {}) {
  const errors = []
  const skills = []
  const headers = { 'user-agent': 'zero1code-skills', ...(token ? { authorization: `Bearer ${token}` } : {}) }
  const bytesOf = async (url) => {
    const response = await fetchImpl(url, { headers })
    if (!response.ok) throw new Error(`${url}: ${response.status}`)
    return Buffer.from(await response.arrayBuffer())
  }
  for (const source of catalog.sources ?? []) {
    const { repo, ref } = source
    const fail = (msg) => errors.push(`${repo}: ${msg}`)
    if (!/^[\w.-]+\/[\w.-]+$/.test(repo ?? '') || !SHA.test(ref ?? '')) { fail('repo must be owner/name and ref a 40-character commit'); continue }
    if (!source.license) { fail('license is required'); continue }
    const response = await fetchImpl(`https://api.github.com/repos/${repo}/git/trees/${ref}?recursive=1`, { headers })
    const tree = response.ok ? await response.json() : undefined
    if (tree === undefined || tree.truncated || !Array.isArray(tree.tree)) { fail(`tree unavailable or truncated (${response.status})`); continue }
    const blobs = new Map(tree.tree.filter((e) => e.type === 'blob').map((e) => [e.path, e]))
    for (const entry of source.skills ?? []) {
      const name = entry.name
      const bad = (msg) => errors.push(`${repo} ${name}: ${msg}`)
      if (!NAME.test(name ?? '')) { bad('invalid name'); continue }
      const prefix = `${entry.path}/`
      if (!Array.isArray(entry.groups) || entry.groups.length === 0 || entry.groups.length > MAX_GROUPS
        || !entry.groups.every((g) => typeof g === 'string' && g.trim() !== '')) { bad(`groups: 1 to ${MAX_GROUPS} non-empty names are required`); continue }
      const picked = []
      for (const [path, blob] of blobs) {
        if (!path.startsWith(prefix)) continue
        const src = path.slice(prefix.length)
        if (entry.files && !entry.files.includes(src)) continue
        const dest = entry.rename?.[src] ?? src // e.g. graphify ships skill.md, which its installer copies to SKILL.md
        if (blob.mode === '120000') { bad(`${src} is a symlink`); continue }
        picked.push({ dest, from: path, size: blob.size })
      }
      for (const lf of source.licenseFiles ?? []) {
        const blob = blobs.get(lf)
        if (blob === undefined) { bad(`license file ${lf} not found at the commit`); continue }
        if (picked.some((p) => p.dest === lf)) continue
        picked.push({ dest: lf, from: lf, size: blob.size })
      }
      if (!picked.some((p) => p.dest === 'SKILL.md')) { bad('SKILL.md missing'); continue }
      if (picked.length > MAX_FILES) { bad(`more than ${MAX_FILES} files`); continue }
      if (picked.reduce((n, p) => n + p.size, 0) > MAX_BYTES) { bad(`larger than ${MAX_BYTES} bytes`); continue }
      picked.sort((a, b) => cmp(a.dest, b.dest))
      const files = await pool(picked, 8, async (p) => {
        const bytes = await bytesOf(rawUrl(repo, ref, p.from))
        if (bytes.length !== p.size) throw new Error(`${p.from}: size differs from the tree`)
        return { path: p.dest, size: bytes.length, sha256: sha256(bytes), url: rawUrl(repo, ref, p.from), bytes }
      })
      const meta = frontmatter(files.find((f) => f.path === 'SKILL.md').bytes.toString('utf8'))
      if (meta === undefined) { bad('SKILL.md has no frontmatter'); continue }
      if (meta.name !== name) bad(`frontmatter name "${meta.name}" must equal "${name}"`)
      if (!meta.description) bad('description is required')
      skills.push({
        name, description: meta.description ?? '', license: source.license, category: entry.category ?? '',
        author: repo.split('/')[0], source: `github.com/${repo}`, repo, ref, path: entry.path, groups: entry.groups,
        hasScripts: hasScripts(files.map((f) => f.path)),
        files: files.map(({ bytes: _bytes, ...f }) => f),
      })
    }
  }
  return { errors, skills }
}

const newer = (a, b) => {
  const [x, y] = [a, b].map((v) => v.split('.').map(Number))
  const i = x.findIndex((n, k) => n !== y[k])
  return i >= 0 && x[i] > y[i]
}

/** Our own skills (and their zero1work guide) whose content differs from the published index must have a higher version. */
export function versionErrors(skills, published) {
  const errors = []
  const hashes = (files) => JSON.stringify(files.map((f) => [f.path, f.sha256]).sort((a, b) => cmp(a[0], b[0])))
  for (const s of skills) {
    const old = published.skills.find((p) => p.name === s.name && p.repo === undefined)
    if (!old) continue
    const guideFiles = (e) => e.files.filter((f) => f.path.startsWith(GUIDE_DIR))
    for (const [what, now, was, a, b] of [
      ['', s.version, old.version, s.files, old.files],
      [` (${GUIDE})`, s.guides?.[ASSISTANT]?.version, old.guides?.[ASSISTANT]?.version, guideFiles(s), guideFiles(old)],
    ]) {
      if (now && was && hashes(a) !== hashes(b) && !newer(now, was)) errors.push(`skills/${s.name}${what}: content changed, metadata.version must be higher than the published ${was}`)
    }
  }
  return errors
}

/** The index users have now (origin/main as last fetched), or undefined outside a clone. */
function publishedIndex(root) {
  try { return JSON.parse(execFileSync('git', ['-C', root, 'show', 'origin/main:index.json'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'ignore'] })) } catch { return undefined }
}

export function render(skills) {
  const names = new Set()
  for (const s of skills) { if (names.has(s.name)) throw new Error(`duplicate skill name ${s.name}`); names.add(s.name) }
  return JSON.stringify({ schema: 2, skills: [...skills].sort(byName) }, null, 2) + '\n'
}

/** Offline consistency: hosted entries regenerate identically and external entries still match catalog.json. */
export function check(root, indexText, catalog) {
  const errors = []
  const index = JSON.parse(indexText)
  const h = hosted(root, catalog.hostedGroups, catalog.defaultSkills, catalog.hostedCopies)
  errors.push(...h.errors)
  const want = JSON.stringify(h.skills)
  const have = JSON.stringify(index.skills.filter((s) => s.repo === undefined))
  if (want !== have) errors.push('hosted skills differ from index.json: run node scripts/build-index.mjs')
  const listed = (catalog.sources ?? []).flatMap((s) => (s.skills ?? []).map((e) => `${s.repo}@${s.ref}:${e.path}=${e.name}`)).sort()
  const indexed = index.skills.filter((s) => s.repo !== undefined).map((s) => `${s.repo}@${s.ref}:${s.path}=${s.name}`).sort()
  if (JSON.stringify(listed) !== JSON.stringify(indexed)) errors.push('catalog.json and index.json disagree: run node scripts/build-index.mjs')
  return errors
}

const readCatalog = (root) => existsSync(join(root, 'catalog.json')) ? JSON.parse(readFileSync(join(root, 'catalog.json'), 'utf8')) : { sources: [] }

if (process.argv[1]?.endsWith('build-index.mjs')) { // CLI only; the tests import the functions
  const at = process.argv.indexOf('--root')
  const root = resolve(at > 0 ? process.argv[at + 1] : join(import.meta.dirname, '..'))
  const file = join(root, 'index.json')
  if (process.argv.includes('--check')) {
    const errors = existsSync(file) ? check(root, readFileSync(file, 'utf8'), readCatalog(root)) : ['index.json missing']
    if (errors.length) { console.error(errors.join('\n')); process.exit(1) }
    console.log('index.json: consistent')
  } else {
    const catalog = readCatalog(root)
    const h = hosted(root, catalog.hostedGroups, catalog.defaultSkills, catalog.hostedCopies)
    const e = await external(catalog, { token: process.env.GITHUB_TOKEN })
    const published = publishedIndex(root)
    if (!published) console.warn('origin/main:index.json not readable: versions not compared with the published ones')
    const errors = [...h.errors, ...e.errors, ...(published ? versionErrors(h.skills, published) : [])]
    if (errors.length) { console.error(errors.join('\n')); process.exit(1) }
    writeFileSync(file, render([...h.skills, ...e.skills]))
    console.log(`index.json: ${h.skills.length} hosted, ${e.skills.length} external`)
  }
}
