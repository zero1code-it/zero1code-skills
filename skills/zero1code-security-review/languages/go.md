<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# Go Security Patterns

## Framework Detection

| Indicator | Framework |
|-----------|-----------|
| `import "net/http"`, `http.HandleFunc`, `http.NewServeMux` | net/http (standard library) |
| `github.com/gin-gonic/gin`, `gin.Context`, `c.Query`, `c.ShouldBind` | Gin |
| `github.com/labstack/echo`, `echo.Context`, `c.QueryParam`, `c.Bind` | Echo |
| `github.com/gofiber/fiber`, `fiber.Ctx`, `c.Params`, `c.BodyParser` | Fiber |
| `github.com/go-chi/chi`, `chi.NewRouter`, `chi.URLParam` | chi |
| `gorm.io/gorm`, `db.Raw`, `db.Where` | GORM |
| `github.com/jmoiron/sqlx`, `sqlx.DB` | sqlx |

Go has no framework-wide auto-protection for SQL, paths or commands: safety comes from the API chosen at each call site. Check which function is used before flagging.

---

## Attacker-Controlled vs Server-Controlled

```go
// ATTACKER-CONTROLLED (investigate)
r.URL.Query().Get("q")        // net/http
r.FormValue("name")           // query + body
r.PostFormValue("name")
r.Header.Get("X-Forwarded-Host")
r.Cookie("pref")              // unsigned cookie
chi.URLParam(r, "id")         // path segment
c.Query("q"), c.Param("id"), c.PostForm("x")   // Gin
c.QueryParam("q"), c.FormValue("x")            // Echo
c.Params("id"), c.Query("q"), c.BodyParser(&v) // Fiber
json.NewDecoder(r.Body).Decode(&v)             // body fields
fileHeader.Filename           // multipart upload name

// SERVER-CONTROLLED (usually safe)
os.Getenv("API_URL")          // deployment configuration
cfg.UpstreamURL               // loaded from config file / flags
const baseURL = "https://api.internal"
flag.String("dir", ...)       // operator-supplied command line
```

An env var or config field is a finding only if it is hardcoded as a secret in committed code or fed from request data.

---

## net/http (and routers built on it)

### Safe Patterns (Do Not Flag)

```go
// SAFE: html/template escapes by context (HTML, attribute, JS, URL, CSS)
t := template.Must(template.ParseFiles("page.html")) // import "html/template"
t.Execute(w, map[string]any{"Name": r.FormValue("name")})

// SAFE: JSON responses via encoding/json (HTML-escaped by default, correct content type)
w.Header().Set("Content-Type", "application/json")
json.NewEncoder(w).Encode(payload)

// SAFE: constant string written as plain text
fmt.Fprint(w, "ok")

// SAFE: http.MaxBytesReader bounds the body
r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
```

### Flag These

```go
// XSS - writing request data straight into an HTML response
fmt.Fprintf(w, "<h1>Hello %s</h1>", r.FormValue("name"))  // FLAG
w.Write([]byte("<div>" + r.URL.Query().Get("q") + "</div>")) // FLAG
io.WriteString(w, userHTML)                                 // FLAG if Content-Type is text/html (default sniffing may pick it)

// Open redirect
http.Redirect(w, r, r.URL.Query().Get("next"), http.StatusFound) // FLAG: check allowlist / "/" prefix + not "//"

// Missing timeouts (slowloris, resource exhaustion)
http.ListenAndServe(":8080", mux)            // CHECK: no ReadHeaderTimeout/ReadTimeout
srv := &http.Server{Addr: ":8080"}           // CHECK: same, timeouts unset
client := &http.Client{}                     // CHECK: no Timeout, hangs forever on slow upstream

// Unbounded body
body, _ := io.ReadAll(r.Body)                // CHECK: no MaxBytesReader / LimitReader
```

### Gin, Echo, Fiber, chi

```go
// SAFE: binding into typed struct with validation tags
var in struct {
    Email string `json:"email" binding:"required,email"`
}
if err := c.ShouldBindJSON(&in); err != nil { ... }   // Gin

// FLAG: binding straight into a persistence model (mass assignment)
var u models.User                  // has IsAdmin, Role, TenantID fields
c.ShouldBindJSON(&u)               // FLAG: attacker sets IsAdmin
db.Save(&u)

// FLAG: c.HTML / c.String with request data in a text/html response
c.Data(200, "text/html", []byte(c.Query("q")))        // FLAG
c.String(200, "<b>"+c.Query("q")+"</b>")              // CHECK: Content-Type is text/plain by default, usually not exploitable

// FLAG: wildcard CORS together with credentials
cors.Config{AllowOrigins: []string{"*"}, AllowCredentials: true}   // FLAG (library may reject, check)
// FLAG: origin reflected from the request
w.Header().Set("Access-Control-Allow-Origin", r.Header.Get("Origin")) // FLAG with credentials

// CHECK: trusting forwarded headers
router.SetTrustedProxies(nil)     // SAFE: don't trust X-Forwarded-For
router.ForwardedByClientIP = true // CHECK: spoofable if the server is directly exposed
```

Authorization in these routers lives in middleware. Confirm the group that holds the route actually has the auth middleware (`r.Use(...)` is order-sensitive: handlers registered before `Use` are not covered in chi).

---

## Templates: html/template vs text/template

```go
// SAFE: html/template, values escaped by context
import "html/template"
tmpl.Execute(w, userData)

// FLAG: text/template for HTML output - no escaping at all
import "text/template"
tmpl.Execute(w, userData)         // FLAG when the output is served as HTML

// FLAG: explicit bypass types in html/template
template.HTML(userInput)          // FLAG: marks as trusted HTML
template.JS(userInput)            // FLAG
template.URL(userInput)           // FLAG: allows javascript: URLs
template.HTMLAttr(userInput)      // FLAG
template.CSS(userInput)           // FLAG

// SAFE: constant passed through template.HTML
template.HTML("<b>static</b>")    // not attacker-controlled

// FLAG: template body built from user input (SSTI, can call methods on the data passed in)
template.New("x").Parse(r.FormValue("tpl"))   // FLAG: Critical
```

A `{{ . }}` inside a `<script>` or an event-handler attribute is escaped for JS context by html/template; do not flag that. Note that the package's guarantees assume the **template text** is trusted (written by developers, not users).

---

## SQL: database/sql, sqlx, GORM

### Safe (Do Not Flag)

```go
// SAFE: placeholders, driver sends args separately
db.QueryContext(ctx, "SELECT * FROM users WHERE id = $1", id)     // PostgreSQL
db.QueryContext(ctx, "SELECT * FROM users WHERE id = ?", id)      // MySQL/SQLite
db.ExecContext(ctx, "UPDATE users SET name = ? WHERE id = ?", name, id)

// SAFE: sqlx named parameters
db.NamedExec("INSERT INTO t (a) VALUES (:a)", map[string]any{"a": a})
sqlx.In("SELECT * FROM t WHERE id IN (?)", ids)    // expands the slice safely

// SAFE: GORM structured methods
db.Where("name = ?", name).Find(&users)
db.Where(&User{Name: name}).Find(&users)
db.First(&user, "id = ?", id)
db.Raw("SELECT * FROM users WHERE id = ?", id).Scan(&u)
db.Order(clause.OrderByColumn{Column: clause.Column{Name: col}})    // only if col is allowlisted
```

### Flag These

```go
// String building
db.Query(fmt.Sprintf("SELECT * FROM users WHERE name = '%s'", name))   // FLAG
db.Query("SELECT * FROM users WHERE name = '" + name + "'")            // FLAG
db.Exec("DELETE FROM t WHERE id = " + id)                              // FLAG

// GORM with interpolated strings
db.Where(fmt.Sprintf("name = '%s'", name)).Find(&users)   // FLAG
db.Raw("SELECT * FROM t WHERE x = " + x).Scan(&r)         // FLAG
db.Order(r.URL.Query().Get("sort")).Find(&rows)           // FLAG: ORDER BY injection
db.Select(c.Query("cols")).Find(&rows)                    // FLAG
db.Table(userTable).Find(&rows)                           // FLAG if userTable is request data
db.First(&user, c.Query("id"))                            // FLAG in old GORM: string arg treated as SQL condition

// sqlx
db.Select(&out, "SELECT * FROM t WHERE a = '"+a+"'")      // FLAG
```

Placeholders cannot parameterize identifiers (table, column, `ORDER BY` direction). Those need an allowlist.

```go
// SAFE: allowlisted sort column
allowed := map[string]string{"name": "name", "created": "created_at"}
col, ok := allowed[sort]
if !ok { col = "created_at" }
db.Order(col + " DESC")
```

Also check `LIKE` patterns: parameters stop injection but `%` and `_` still act as wildcards (only a DoS / data-matching concern, not usually reportable).

---

## Command Execution: os/exec

```go
// SAFE: fixed program, arguments as separate list elements (no shell involved)
exec.Command("convert", inputPath, "-resize", "100x100", outputPath)
exec.CommandContext(ctx, "git", "log", "--", name)

// FLAG: shell with interpolated input
exec.Command("sh", "-c", "ping -c1 "+host)                  // FLAG: Critical
exec.Command("bash", "-c", fmt.Sprintf("tar xf %s", f))     // FLAG
exec.Command("cmd", "/C", "dir "+dir)                       // FLAG (Windows)

// FLAG: user chooses the program
exec.Command(r.FormValue("tool"), args...)                  // FLAG

// CHECK: argument injection - no shell, but a leading "-" is parsed as an option
exec.Command("git", "clone", userURL)          // CHECK: "--upload-pack=..." style options; use "--" and validate
exec.Command("tar", "xf", userFile)            // CHECK: file named "--checkpoint-action=..."
```

`exec.Command` does not invoke a shell, so metacharacters (`; | $()`) are inert unless the program itself is a shell or an interpreter (`sh`, `bash`, `python -c`, `awk`, `find -exec`). The remaining risk is option injection: put `--` before untrusted positional args when the tool supports it, and validate the value against an allowlist or strict regex.

Since Go 1.19 `exec.Command` will not resolve a relative path through the current directory (`exec.ErrDot`); do not flag older "PATH lookup in cwd" patterns on modern toolchains.

---

## Path Traversal and File Serving

### Safe (Do Not Flag)

```go
// SAFE: server-controlled path
os.Open(cfg.LogPath)
http.ServeFile(w, r, "/srv/static/index.html")

// SAFE (Go 1.24+): os.Root confines every operation to a directory, symlinks included
root, _ := os.OpenRoot("/srv/uploads")
f, err := root.Open(userName)          // ".." escapes and escaping symlinks are rejected

// SAFE: http.FileServer over http.Dir - the server cleans the request path
http.Handle("/static/", http.StripPrefix("/static/", http.FileServer(http.Dir("./static"))))

// SAFE: filepath.IsLocal (Go 1.20+) rejects absolute paths, "..", reserved names
if !filepath.IsLocal(name) { return errBadName }
```

### Flag These

```go
// FLAG: Join does NOT prevent traversal; it only cleans the result
p := filepath.Join("/srv/uploads", r.URL.Query().Get("file"))   // "../../etc/passwd" -> "/etc/passwd"
os.Open(p)                                                      // FLAG
os.ReadFile(filepath.Join(base, c.Param("name")))               // FLAG
http.ServeFile(w, r, filepath.Join(dir, name))                  // FLAG (ServeFile rejects ".." in r.URL.Path only, not in a joined string)
os.Remove(filepath.Join(base, name))                            // FLAG

// FLAG: Clean on a relative path leaves leading ".."
filepath.Clean("../../x")          // stays "../../x"
filepath.Clean(userInput)          // not a sanitizer by itself

// FLAG: prefix check without separator, or before Clean
if strings.HasPrefix(p, "/srv/uploads") { ... }   // "/srv/uploads-evil/x" passes

// CHECK: http.Dir does not stop symlinks that point outside the root
http.FileServer(http.Dir(dir))     // CHECK: attacker-writable directory containing symlinks

// CHECK: dotfile exposure
http.FileServer(http.Dir("."))     // FLAG: serves source, .env, .git
```

Correct manual check when `os.Root` is unavailable: resolve base and target with `filepath.Abs` (and `filepath.EvalSymlinks` if symlinks matter), then require `strings.HasPrefix(target, base+string(os.PathSeparator))`. On Windows also watch for drive letters and reserved names (`NUL`, `COM1`); `filepath.IsLocal` handles these.

---

## Archives: Zip Slip

```go
// FLAG: entry name joined without validation
for _, f := range zr.File {                       // archive/zip
    dst := filepath.Join(dest, f.Name)            // FLAG: f.Name may be "../../etc/cron.d/x"
    out, _ := os.Create(dst)
    ...
}
// same for tar: hdr.Name from tar.Reader.Next(), and symlink entries via hdr.Linkname

// SAFE: validate each name (or use os.Root)
if !filepath.IsLocal(f.Name) { return errors.New("bad entry") }
dst := filepath.Join(dest, f.Name)

// FLAG: decompression bomb - no size cap
io.Copy(out, rc)                                   // CHECK: use io.LimitReader and a total byte/entry budget
```

Go 1.20+ `archive/zip` can return `zip.ErrInsecurePath` from `zip.NewReader`/`Open` when `GODEBUG=zipinsecurepath=0`; the default still permits such names, so do not assume it protects.

---

## SSRF

```go
// FLAG: URL from request
http.Get(r.URL.Query().Get("url"))                 // FLAG
http.Post(c.PostForm("hook"), "application/json", body)   // FLAG
client.Do(req)   // where req built from user URL      // FLAG
http.NewRequest("GET", userURL, nil)                // CHECK: usually followed by Do

// SAFE: server-controlled base
http.Get(cfg.UpstreamURL + "/health")
http.Get(fmt.Sprintf("%s/items/%d", cfg.Base, id)) // id is an int, cannot change host

// CHECK: user input appended to a fixed base
http.Get(cfg.Base + "/" + r.URL.Query().Get("p"))  // path-only; "@evil.com" or "../" tricks possible depending on base
```

A hostname check is not enough: DNS rebinding and redirects bypass it. A robust fix validates the **resolved IP** at connection time (custom `net.Dialer.Control` that rejects loopback, link-local `169.254.0.0/16`, private ranges), and disables or re-validates redirects via `CheckRedirect`. `http.Client` follows up to 10 redirects by default.

---

## Cryptography and Randomness

```go
// FLAG: math/rand for security values (predictable, seeded)
token := fmt.Sprintf("%d", rand.Int63())           // import "math/rand"  FLAG
rand.Read(key)                                     // FLAG for keys/IVs/tokens

// SAFE: crypto/rand
b := make([]byte, 32)
if _, err := crand.Read(b); err != nil { ... }     // import crand "crypto/rand"
n, _ := crand.Int(crand.Reader, big.NewInt(1000000))

// SAFE: math/rand for non-security use (shuffling a playlist, jitter, sampling)
rand.Shuffle(len(a), func(i, j int) { a[i], a[j] = a[j], a[i] })
// math/rand/v2 is also not for secrets; only crypto/rand is

// Password storage
md5.Sum([]byte(pw)); sha1.Sum([]byte(pw)); sha256.Sum256([]byte(pw))   // FLAG for passwords (fast hashes)
bcrypt.GenerateFromPassword(pw, bcrypt.DefaultCost)    // SAFE (golang.org/x/crypto/bcrypt), also argon2.IDKey, scrypt

// Comparison of secrets
if token == expected { ... }                       // CHECK: timing leak for MACs/API keys
subtle.ConstantTimeCompare(a, b) == 1              // SAFE
hmac.Equal(mac1, mac2)                             // SAFE

// Weak ciphers / modes
des.NewCipher(key); rc4.NewCipher(key)             // FLAG
cipher.NewCBCEncrypter(block, fixedIV)             // FLAG: constant or zero IV
cipher.NewGCM(block) with a repeated nonce         // FLAG: nonce reuse breaks GCM; use random 12-byte nonce from crypto/rand
```

---

## TLS

```go
// FLAG: certificate verification off
&tls.Config{InsecureSkipVerify: true}              // FLAG in production code paths
&http.Transport{TLSClientConfig: &tls.Config{InsecureSkipVerify: true}}   // FLAG

// CHECK: legacy minimum version
&tls.Config{MinVersion: tls.VersionTLS10}          // FLAG: use TLS12 or higher
// default MinVersion for servers is TLS 1.2 in modern Go; unset is fine

// SAFE: InsecureSkipVerify with a custom VerifyPeerCertificate / VerifyConnection that does real validation
// (rare pattern, read it before flagging); also fine in _test.go, test servers, httptest
```

Do not flag `InsecureSkipVerify` inside test files or behind a clearly dev-only build tag, but do flag it behind an operator-facing flag that defaults to true.

---

## Deserialization and Parsing

```go
// CHECK: encoding/gob on untrusted data - memory exhaustion / panics, and decoding into interface{} values
// only creates types the program registered, so it is not RCE, but it is not safe against hostile input
gob.NewDecoder(r.Body).Decode(&v)                  // CHECK: DoS surface, prefer JSON for external input

// YAML / JSON into interface{} - no code execution in Go, but
yaml.Unmarshal(data, &anyVal)                      // CHECK: unbounded size ("billion laughs" via anchors), type confusion later
json.Unmarshal(data, &m)                           // map[string]interface{}: numbers become float64, later type assertions may panic
x := m["role"].(string)                            // FLAG if unchecked: attacker sends a number -> panic -> DoS in handler without recover

// SAFE: strict decoding
dec := json.NewDecoder(r.Body)
dec.DisallowUnknownFields()
dec.Decode(&typed)

// FLAG: reflection-based plugin / dynamic dispatch from names in input
reflect.ValueOf(h).MethodByName(r.FormValue("m")).Call(nil)   // FLAG: attacker picks the method
plugin.Open(userPath)                                         // FLAG
```

Go has no "unserialize gadget" class like Java or PHP; findings here are mostly denial of service or logic issues. Report only when the input is attacker-controlled and the impact is concrete.

### XML

```go
// encoding/xml does not resolve external entities, so classic XXE does not apply
xml.NewDecoder(r.Body).Decode(&v)                  // SAFE for XXE; still bound the body size
// CHECK: cgo bindings to libxml2 (github.com/lestrrat-go/libxml2, etree with custom resolvers) re-open XXE
```

---

## Integer Conversion and Memory

```go
// FLAG: narrowing conversion of attacker-controlled size or index
n, _ := strconv.Atoi(r.FormValue("n"))             // int (64-bit on amd64)
buf := make([]byte, n)                             // FLAG: huge/negative n -> panic or OOM
idx := int32(n)                                    // FLAG: silent wrap-around
size := uint32(len(data)) + uint32(extra)          // FLAG: overflow before allocation or bounds check
make([]T, a*b)                                     // FLAG: multiplication can overflow

// SAFE: validate range, use strconv.ParseInt with a bit size, cap allocation
v, err := strconv.ParseInt(s, 10, 32)
if err != nil || v < 0 || v > maxItems { return errBad }

// Slice bounds from input
data[off : off+length]                             // FLAG: off+length can overflow; check length <= len(data)-off

// unsafe / cgo
unsafe.Pointer, unsafe.Slice(...) with sizes from input     // FLAG: memory safety
```

Go is memory safe outside `unsafe` and cgo; integer overflow becomes a vulnerability when the value feeds a length check, an allocation, a price or a quantity.

---

## Concurrency, Races and Contexts

```go
// FLAG: shared auth/session state mutated without synchronization (data race, can leak identity across requests)
var currentUser *User                              // package-level, set per request
func handler(w http.ResponseWriter, r *http.Request) {
    currentUser = lookup(r)                        // FLAG: another goroutine serves a different user
    ...
}

// FLAG: map written from multiple goroutines (fatal "concurrent map writes", DoS)
sessions[token] = u                                // CHECK: guarded by sync.Mutex / sync.Map?

// SAFE: per-request data in context.Context, or struct local to the request
ctx := context.WithValue(r.Context(), userKey{}, u)

// FLAG: check-then-act on balances, stock, coupons (TOCTOU)
if acct.Balance >= amt { acct.Balance -= amt }     // FLAG without lock or DB transaction / conditional UPDATE
// SAFE: UPDATE accounts SET balance = balance - $1 WHERE id = $2 AND balance >= $1

// Loop variable captured by goroutine (before Go 1.22) can make a goroutine act on the wrong user
for _, u := range users { go func() { notify(u) }() }   // CHECK go.mod version < 1.22
```

Contexts and timeouts:

```go
// CHECK: outbound calls with no deadline - goroutine and connection leaks under slow upstreams
http.Get(url)                                       // uses DefaultClient, no timeout
db.Query(q)                                         // prefer QueryContext(ctx, ...)

// SAFE
ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
defer cancel()
req, _ := http.NewRequestWithContext(ctx, "GET", cfg.URL, nil)
```

Missing timeouts are availability issues. Report them only when a request-reachable path allows an unauthenticated attacker to hold resources.

---

## Authentication and Sessions

```go
// FLAG: JWT parsed without verifying alg / signature
jwt.ParseUnverified(tok, claims)                    // FLAG when used for authorization
jwt.Parse(tok, func(t *jwt.Token) (any, error) {
    return secret, nil                              // FLAG: no check that t.Method is the expected HS256/RS256
})
// SAFE: jwt.Parse(tok, keyFunc, jwt.WithValidMethods([]string{"HS256"}))

// FLAG: hardcoded signing key
var jwtKey = []byte("secret")                       // FLAG
store := sessions.NewCookieStore([]byte("changeme")) // FLAG (gorilla/sessions)

// FLAG: cookie flags
http.SetCookie(w, &http.Cookie{Name: "sid", Value: v})   // CHECK: HttpOnly, Secure, SameSite unset
```

---

## Common Mistakes

### Error handling that fails open

```go
// FLAG: ignoring the error from an auth or crypto call
ok, _ := verify(token)                              // FLAG if the error path leaves ok=true or a zero value that passes
user, _ := store.Get(id)                            // user == nil, later dereferenced -> panic; or zero-value User{} with Role "" treated as allowed

// FLAG: recovered panics that continue as authorized
defer func() { recover() }()                        // CHECK: swallowed panic after auth failure
```

### Logging and errors

```go
log.Printf("login %s %s", user, password)           // FLAG: secret in logs
http.Error(w, err.Error(), 500)                     // CHECK: leaks SQL or file paths to the client
log.Printf("user=%s", r.FormValue("u"))             // CHECK: log injection via newlines (use %q)
```

### Debug endpoints

```go
import _ "net/http/pprof"                           // FLAG when served on a public mux (registers on DefaultServeMux)
expvar                                              // same: /debug/vars on the default mux
```

---

## Grep Patterns

```bash
# Command execution
grep -rnE 'exec\.Command(Context)?\(\s*"(sh|bash|cmd|powershell)"' --include="*.go"
grep -rn "exec\.Command" --include="*.go"

# SQL built by string
grep -rnE '(Query|QueryRow|Exec|Select|Get|Raw|Where|Order)\w*\(.*(Sprintf|\+ *[a-zA-Z_]+)' --include="*.go"
grep -rn "fmt\.Sprintf(\"\(SELECT\|INSERT\|UPDATE\|DELETE\)" --include="*.go"

# Templates and XSS
grep -rn '"text/template"\|template\.HTML(\|template\.JS(\|template\.URL(\|template\.HTMLAttr(' --include="*.go"
grep -rnE 'Fprintf\(w, *"<|w\.Write\(\[\]byte\("<' --include="*.go"

# Path handling
grep -rnE 'filepath\.Join\(.*(FormValue|Query|Param|URLParam|PostForm)' --include="*.go"
grep -rn "http\.Dir(\|http\.ServeFile(\|zip\.NewReader\|tar\.NewReader" --include="*.go"

# SSRF
grep -rnE 'http\.(Get|Post|Head)\(' --include="*.go"
grep -rn "http\.NewRequest" --include="*.go"

# Crypto and TLS
grep -rn '"math/rand"' --include="*.go"
grep -rn "InsecureSkipVerify\|tls\.VersionTLS10\|tls\.VersionTLS11" --include="*.go"
grep -rn '"crypto/md5"\|"crypto/sha1"\|"crypto/des"\|"crypto/rc4"' --include="*.go"

# Deserialization and unsafe
grep -rn "gob\.NewDecoder\|plugin\.Open\|MethodByName\|ParseUnverified" --include="*.go"
grep -rn '"unsafe"' --include="*.go"

# Debug exposure and listeners without timeouts
grep -rn 'net/http/pprof\|expvar\|http\.ListenAndServe(' --include="*.go"
```

---

## References

- OWASP SQL Injection Prevention: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP Query Parameterization: https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html
- OWASP OS Command Injection Defense: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- OWASP Cross Site Scripting Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP Server-Side Request Forgery Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP File Upload: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP Input Validation: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- OWASP Deserialization: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
- OWASP Cryptographic Storage: https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html
- OWASP Password Storage: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Transport Layer Security: https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html
- OWASP Mass Assignment: https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- Go package html/template: https://pkg.go.dev/html/template
- Go package database/sql: https://pkg.go.dev/database/sql
- Go blog, traversal-resistant file APIs (os.Root): https://go.dev/blog/osroot
