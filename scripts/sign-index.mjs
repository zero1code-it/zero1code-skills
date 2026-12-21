// Firma del catalogo (index.json): scrive/controlla index.json.sig, firma Ed25519 base64 dei byte ESATTI di index.json.
// L'app zero1work usa il catalogo solo se la firma torna con la chiave pubblica scritta nel suo codice (copia in keys/).
//   ZERO1WORK_SKILLS_SIGNING_KEY=<file PEM privato> node scripts/sign-index.mjs sign [index.json]
//   node scripts/sign-index.mjs verify [index.json] [pubblica.pem]     (default: index.json, keys/skills-index-public-key.pem)
// Solo node:crypto. La chiave privata non viene mai stampata e deve stare fuori da ogni repository git.
import { KeyObject, createHash, createPrivateKey, createPublicKey, sign, verify } from 'node:crypto'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

export const ENV_KEY = 'ZERO1WORK_SKILLS_SIGNING_KEY'
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
export const DEFAULT_INDEX = resolve(ROOT, 'index.json')
export const DEFAULT_PUBLIC = resolve(ROOT, 'keys', 'skills-index-public-key.pem')

const pubKey = (k) => (k instanceof KeyObject && k.type === 'public' ? k : createPublicKey(k))

/** Impronta breve della chiave pubblica (sha256 dello SPKI DER, 16 esadecimali). */
export const fingerprint = (publicKey) => createHash('sha256').update(pubKey(publicKey).export({ type: 'spki', format: 'der' })).digest('hex').slice(0, 16)

/** JSON dello schema 2 e solo LF (raw.githubusercontent serve i byte del commit: un CR = firma che non torna). */
export function checkIndex(raw) {
  if (raw.includes(0x0d)) throw new Error('index.json contiene CR (fine riga Windows): il file pubblicato ha LF, la firma non tornerebbe')
  let v
  try { v = JSON.parse(raw.toString('utf8')) } catch { throw new Error('index.json non è JSON valido') }
  if (!v || v.schema !== 2 || !Array.isArray(v.skills)) throw new Error('index.json non è un indice del catalogo (schema 2)')
}

/** Firma (base64 + a capo) dei byte di `raw`; la chiave deve essere Ed25519. */
export function signIndex(raw, privateKey) {
  const key = privateKey instanceof KeyObject ? privateKey : createPrivateKey(privateKey)
  if (key.asymmetricKeyType !== 'ed25519') throw new Error('la chiave non è Ed25519')
  checkIndex(raw)
  return sign(null, raw, key).toString('base64') + '\n'
}

/** Stessa regola dell'app: base64 canonico di 64 byte (spazi e a capo attorno ammessi), Ed25519 sui byte esatti. */
export function verifyIndex(raw, sigText, publicKey) {
  const t = String(sigText).trim()
  if (!/^[A-Za-z0-9+/]{86}==$/.test(t)) return false
  try {
    const key = pubKey(publicKey)
    return key.asymmetricKeyType === 'ed25519' && verify(null, raw, key, Buffer.from(t, 'base64'))
  } catch { return false }
}

/** Cartella (o una sua superiore) che contiene `.git`. */
export function insideGitRepo(path) {
  for (let d = resolve(path); ; d = dirname(d)) {
    if (existsSync(resolve(d, '.git'))) return d
    if (dirname(d) === d) return null
  }
}

const die = (m) => { console.error(`sign-index: ${m}`); process.exit(1) }

function signCmd(indexArg) {
  const keyFile = process.env[ENV_KEY]
  if (!keyFile) die(`${ENV_KEY} non impostata: serve il percorso del file PEM della chiave privata (segreto SKILLS_INDEX_SIGNING_KEY nel workflow, vedi README)`)
  if (!existsSync(keyFile)) die(`${ENV_KEY} punta a un file che non esiste`)
  if (insideGitRepo(keyFile)) die(`la chiave privata (${ENV_KEY}) sta dentro un repository git: spostala fuori`)
  const file = resolve(indexArg || DEFAULT_INDEX)
  const raw = readFileSync(file)
  let key
  try { key = createPrivateKey(readFileSync(keyFile)) } catch { die('chiave privata non leggibile (serve un PEM PKCS#8 Ed25519)') }
  let sig
  try { sig = signIndex(raw, key) } catch (e) { die(e.message) }
  const pub = createPublicKey(key)
  if (!verifyIndex(raw, sig, pub)) die('verifica della firma appena fatta non riuscita: nessun file scritto')
  writeFileSync(`${file}.sig`, sig)
  console.log(`sign-index: firmato ${file} (${raw.length} byte), chiave pubblica con impronta ${fingerprint(pub)}`)
}

function verifyCmd(indexArg, pubArg) {
  const file = resolve(indexArg || DEFAULT_INDEX)
  const pub = resolve(pubArg || DEFAULT_PUBLIC)
  if (!existsSync(file)) die(`${file} non esiste`)
  if (!existsSync(pub)) die(`chiave pubblica ${pub} non trovata`)
  const sigFile = `${file}.sig`
  const ok = existsSync(sigFile) && verifyIndex(readFileSync(file), readFileSync(sigFile, 'utf8'), readFileSync(pub))
  if (!ok) die(`firma ASSENTE O NON VALIDA per ${file} (chiave ${fingerprint(readFileSync(pub))}): rifirma e pubblica index.json e index.json.sig nello stesso commit`)
  console.log(`sign-index: firma VALIDA per ${file} (chiave ${fingerprint(readFileSync(pub))})`)
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [cmd, a, b] = process.argv.slice(2)
  if (cmd === 'sign') signCmd(a)
  else if (cmd === 'verify') verifyCmd(a, b)
  else die('comandi: sign [index.json] | verify [index.json] [pubblica.pem]')
}
