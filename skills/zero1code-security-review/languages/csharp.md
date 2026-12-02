<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# C# / .NET Security Patterns

## Framework Detection

| Indicator | Framework |
|-----------|-----------|
| `Program.cs` with `WebApplication.CreateBuilder`, `app.MapGet(...)` | ASP.NET Core Minimal APIs |
| `[ApiController]`, `ControllerBase`, `Controller`, `.cshtml` views | ASP.NET Core MVC / Web API |
| `.cshtml` with `@page`, `PageModel`, `OnGet` / `OnPost` | Razor Pages |
| `.razor` files, `@code { }`, `MarkupString` | Blazor |
| `DbContext`, `DbSet<T>`, `Microsoft.EntityFrameworkCore` | Entity Framework Core |
| `SqlConnection`, `SqlCommand`, `System.Data` | ADO.NET |
| `Global.asax`, `System.Web`, `web.config` | Classic ASP.NET (.NET Framework) |

---

## Server-Controlled Values (NEVER Flag)

```csharp
// SAFE: Values from appsettings.json, environment variables, user secrets and Key Vault are deployment configuration
var baseUrl = builder.Configuration["ExternalApi:BaseUrl"];
await http.GetAsync($"{baseUrl}/status");                    // NOT SSRF - operator-controlled

var logDir = configuration["Logging:Directory"];
File.WriteAllText(Path.Combine(logDir, "app.log"), text);    // NOT path traversal

// SAFE: Options bound from configuration
public class Foo(IOptions<ApiOptions> opts) { string url = opts.Value.Url; }

// SAFE: Constants and static readonly strings
const string Sql = "SELECT Id FROM Users WHERE Active = 1";
```

Flag configuration-based code only if a secret is committed to the repository (connection string with a password, API key, signing key in `appsettings.json`) or if the value is derived from request data.

---

## ASP.NET Core: Razor, MVC and Pages

### Safe Patterns (Do Not Flag)

```cshtml
@* SAFE: Razor HTML-encodes every @expression by default *@
<p>@Model.Name</p>
<p>@Html.DisplayFor(m => m.Comment)</p>
<input value="@Model.Query" />

@* SAFE: Tag helpers encode their output *@
<a asp-controller="Home" asp-action="Details" asp-route-id="@Model.Id">Details</a>
```

```csharp
// SAFE: JSON results are serialized, not rendered as HTML
return Ok(dto);
return Json(new { name });

// SAFE: Model validation attributes plus [ApiController] automatic 400 responses
public record CreateUser([Required, StringLength(50)] string Name, [EmailAddress] string Email);
```

### Flag These (Razor / MVC)

```cshtml
@* XSS: explicit raw output *@
@Html.Raw(Model.UserComment)                       @* FLAG: user-controlled HTML *@
@Html.Raw(Json.Serialize(Model.Data))              @* CHECK: JSON in a <script> block needs encoding of </script> and U+2028 *@

<script>
    var name = '@Model.Name';                      @* FLAG: HTML encoding is not JavaScript encoding; quote breakout/escape issues *@
    var data = @Html.Raw(Model.UserJson);          @* FLAG *@
</script>

<a href="@Model.ReturnUrl">Back</a>               @* FLAG: javascript: URL if value is attacker-controlled *@
```

```csharp
// XSS through hand-built HTML
return Content("<h1>" + name + "</h1>", "text/html");           // FLAG
return new HtmlString($"<b>{userInput}</b>");                    // FLAG
@(new HtmlString(userInput))                                     // FLAG

// Open redirect
return Redirect(returnUrl);                                      // FLAG: unless validated
return LocalRedirect(returnUrl);                                 // SAFE: throws for non-local URLs
if (Url.IsLocalUrl(returnUrl)) return Redirect(returnUrl);       // SAFE

// Response header / cookie from input
Response.Headers["X-Info"] = Request.Query["v"];                 // CHECK: Kestrel rejects CR/LF, but verify
```

---

## Blazor

```razor
@* SAFE: @expression is encoded in Blazor components *@
<p>@userName</p>

@* FLAG: MarkupString renders raw HTML *@
@((MarkupString)userComment)                                      @* FLAG when userComment is attacker-influenced *@
<div>@((MarkupString)post.BodyHtml)</div>                         @* FLAG unless the HTML was sanitized server-side *@
```

```csharp
// Blazor Server specifics
// CHECK: authorization must be enforced on the server, not by hiding UI elements
@attribute [Authorize(Roles = "Admin")]                           // SAFE as page-level guard
<AuthorizeView Roles="Admin"> ... </AuthorizeView>                // CHECK: hides UI only; the data call behind it still needs authorization

// JS interop with user-supplied code
await JS.InvokeVoidAsync("eval", userInput);                      // FLAG: Critical
await JS.InvokeVoidAsync("document.write", userInput);            // FLAG
```

Blazor WebAssembly runs in the browser: any secret in the client assembly is public; any authorization decision made only in the client is bypassable. The API behind it must enforce access.

---

## Minimal APIs and Authorization

### Safe Patterns

```csharp
// SAFE: fallback policy requires authentication unless [AllowAnonymous] is explicit
builder.Services.AddAuthorizationBuilder()
    .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());

app.MapGet("/orders/{id}", [Authorize] (int id, ClaimsPrincipal user, Db db) => ...);
app.MapGroup("/admin").RequireAuthorization("AdminPolicy");

[Authorize(Policy = "CanEditInvoices")]
public IActionResult Edit(int id) { ... }
```

### Flag These

```csharp
// Endpoints with no authorization on sensitive data or actions
app.MapDelete("/users/{id}", (int id, Db db) => ...);            // FLAG: no RequireAuthorization, no fallback policy

[AllowAnonymous]
public IActionResult ExportAllCustomers() { ... }                 // FLAG

// [AllowAnonymous] on an action silently overrides [Authorize] on the controller
[Authorize] public class AdminController : Controller {
    [AllowAnonymous] public IActionResult ResetDatabase() { }     // FLAG
}

// IDOR: the id comes from the route, no ownership check
[HttpGet("{id}")]
public async Task<Invoice> Get(int id) => await db.Invoices.FindAsync(id);   // FLAG: no check against User.FindFirst(NameIdentifier)

// Roles checked on a user-controlled value
if (Request.Headers["X-Role"] == "admin") { ... }                 // FLAG
if (User.IsInRole(Request.Query["role"])) { ... }                 // FLAG: nonsense check

// Trusting identity from the request
var userId = int.Parse(Request.Form["userId"]);                   // FLAG: use the authenticated principal
```

Authorization attribute order matters for MVC filters, and `[Authorize]` placed on a base class does not protect endpoints that opt out. For Minimal APIs, check both the endpoint and any `MapGroup(...)`.

---

## Over-Posting (Mass Assignment)

### Safe Patterns

```csharp
// SAFE: dedicated input model with only the editable fields
public record UpdateProfile(string DisplayName, string Bio);

[HttpPut]
public async Task<IActionResult> Update(UpdateProfile input) {
    var user = await db.Users.FindAsync(currentUserId);
    user.DisplayName = input.DisplayName;
    user.Bio = input.Bio;
    await db.SaveChangesAsync();
}

// SAFE: [Bind] allow-list, or [BindNever] on sensitive properties
public async Task<IActionResult> Edit([Bind("DisplayName,Bio")] User user) { }
[BindNever] public bool IsAdmin { get; set; }
```

### Flag These

```csharp
// FLAG: EF entity bound straight from the request, sensitive fields are settable
[HttpPost]
public async Task<IActionResult> Create(User user) {              // User has IsAdmin, Role, TenantId, Balance ...
    db.Users.Add(user);
    await db.SaveChangesAsync();
}

// FLAG: whole object attached and marked modified
db.Entry(userFromRequest).State = EntityState.Modified;
db.Update(userFromRequest);                                       // overwrites every column, including ones the caller must not touch

// FLAG: TryUpdateModelAsync without an allow-list on a sensitive type
await TryUpdateModelAsync(user);

// Dictionary / dynamic binding of arbitrary keys
foreach (var kv in Request.Form) prop.SetValue(entity, kv.Value); // FLAG
```

Flag only when the bound type holds a field the caller must not set and no DTO, `[BindNever]`, `[Bind]` or `[JsonIgnore]` protects it.

---

## Entity Framework Core and ADO.NET

### Safe Patterns (Do Not Flag)

```csharp
// SAFE: LINQ is parameterized
db.Users.Where(u => u.Name == name).ToList();
db.Users.FirstOrDefault(u => u.Id == id);

// SAFE: interpolated string methods turn interpolation into SQL parameters
db.Users.FromSqlInterpolated($"SELECT * FROM Users WHERE Name = {name}");
db.Database.ExecuteSqlInterpolated($"UPDATE Users SET Name = {name} WHERE Id = {id}");
// FromSql / ExecuteSql (EF Core 7+) with an interpolated string are also parameterized

// SAFE: explicit parameters
db.Users.FromSqlRaw("SELECT * FROM Users WHERE Name = {0}", name);
db.Users.FromSqlRaw("SELECT * FROM Users WHERE Name = @name", new SqlParameter("@name", name));

// SAFE: ADO.NET with parameters
using var cmd = new SqlCommand("SELECT * FROM Users WHERE Id = @id", conn);
cmd.Parameters.Add("@id", SqlDbType.Int).Value = id;

// SAFE: Dapper with an anonymous parameter object
conn.Query<User>("SELECT * FROM Users WHERE Name = @Name", new { Name = name });
```

### Flag These

```csharp
// FromSqlRaw / ExecuteSqlRaw with a built string
db.Users.FromSqlRaw($"SELECT * FROM Users WHERE Name = '{name}'");                // FLAG: $"..." is evaluated BEFORE the call
db.Users.FromSqlRaw("SELECT * FROM Users WHERE Name = '" + name + "'");           // FLAG
db.Database.ExecuteSqlRaw($"DELETE FROM Users WHERE Id = {id}");                  // FLAG
string sql = $"SELECT ..."; db.Users.FromSqlInterpolated(sql);                    // FLAG: a pre-built string is not an interpolated template

// ADO.NET
new SqlCommand("SELECT * FROM Users WHERE Name = '" + name + "'", conn);           // FLAG
cmd.CommandText = $"SELECT * FROM Users WHERE Id = {id}";                          // FLAG
cmd.CommandText = string.Format("... '{0}'", name);                                // FLAG

// Dapper
conn.Query<User>($"SELECT * FROM Users WHERE Name = '{name}'");                    // FLAG

// Dynamic identifiers cannot be parameterized
$"SELECT * FROM Users ORDER BY {sortColumn}"                                       // FLAG unless sortColumn is checked against an allow-list
db.Users.OrderBy(sortColumn)  // System.Linq.Dynamic.Core with user string         // FLAG: dynamic LINQ is code-expression injection
```

The `$"..."` passed to `FromSqlRaw` looks like the safe overload but is the opposite: string interpolation happens first in C#, the database sees a plain concatenated string.

---

## Deserialization

### Flag These

```csharp
// Binary formatters: arbitrary object graph and code execution
new BinaryFormatter().Deserialize(stream);                         // FLAG: Critical, even on "trusted" paths unless provably server-only
new NetDataContractSerializer().Deserialize(stream);               // FLAG
new SoapFormatter().Deserialize(stream);                           // FLAG
new LosFormatter().Deserialize(viewState);                         // FLAG
new ObjectStateFormatter().Deserialize(data);                      // FLAG
new JavaScriptSerializer(new SimpleTypeResolver()).Deserialize<object>(json);   // FLAG: type resolver honours "__type"

// Json.NET with type names
JsonConvert.DeserializeObject(json, new JsonSerializerSettings {
    TypeNameHandling = TypeNameHandling.All                        // FLAG: also Objects, Arrays, Auto
});
[JsonProperty(TypeNameHandling = TypeNameHandling.Auto)] public object Payload { get; set; }  // FLAG on untrusted input

// DataContractSerializer with attacker-controlled known types
new DataContractSerializer(typeof(object), knownTypesFromInput);   // FLAG

// Others
new XmlSerializer(Type.GetType(request.Query["type"]));            // FLAG: attacker picks the type
Type.GetType(userTypeName) followed by Activator.CreateInstance    // FLAG: arbitrary type instantiation
```

### Safe Patterns

```csharp
// SAFE: System.Text.Json into concrete types (no type names honoured by default)
JsonSerializer.Deserialize<CreateOrder>(json);

// SAFE: Json.NET default TypeNameHandling.None, or a restrictive binder
settings.TypeNameHandling = TypeNameHandling.None;
settings.SerializationBinder = new KnownTypesBinder(allowedTypes);   // CHECK that the allow-list has only data types

// SAFE: Data written and read only by the server with a signed/encrypted wrapper (e.g. IDataProtector)
protector.Unprotect(cookieValue);
```

BinaryFormatter is obsolete and unsafe by design; Microsoft documents that it cannot be made secure. Even a signature or an allow-list in front of it is "needs verification", not "safe".

---

## XML and XXE

### Defaults to Know

- .NET Framework 4.5.2 and later: `XmlDocument` and `XmlTextReader` resolve no external entities unless a resolver is set, but earlier versions did.
- .NET Core / .NET 5+: `XmlReaderSettings.DtdProcessing` defaults to `Prohibit` for `XmlReader.Create`; `XmlDocument` and `XmlTextReader` do not use a resolver by default.
- The risk comes from code that turns processing back on.

### Flag These

```csharp
// DTD processing enabled on untrusted XML
var settings = new XmlReaderSettings { DtdProcessing = DtdProcessing.Parse };      // FLAG
var settings = new XmlReaderSettings { XmlResolver = new XmlUrlResolver() };       // FLAG

var doc = new XmlDocument { XmlResolver = new XmlUrlResolver() };                  // FLAG
doc.LoadXml(request.Body);

var r = new XmlTextReader(stream) { DtdProcessing = DtdProcessing.Parse };         // FLAG

// XSLT with scripting or resolver
var xslt = new XslCompiledTransform();
xslt.Load(path, new XsltSettings(enableDocumentFunction: true, enableScript: true), new XmlUrlResolver());   // FLAG with untrusted stylesheet

// Old targets
XmlDocument with no XmlResolver = null on .NET Framework < 4.5.2                    // FLAG if the framework version is verifiable
```

### Safe Patterns

```csharp
// SAFE
var settings = new XmlReaderSettings {
    DtdProcessing = DtdProcessing.Prohibit,
    XmlResolver = null,
    MaxCharactersFromEntities = 1024
};
using var reader = XmlReader.Create(stream, settings);

var doc = new XmlDocument { XmlResolver = null };

// SAFE: DtdProcessing.Ignore also avoids entity expansion
```

---

## Command Execution

```csharp
// FLAG: shell with input
Process.Start("cmd.exe", "/c ping " + host);                       // FLAG: Critical
Process.Start(new ProcessStartInfo("/bin/sh", $"-c \"{cmd}\"") { UseShellExecute = false });   // FLAG
Process.Start(userSuppliedPath);                                   // FLAG: arbitrary program or document opened via the shell
new ProcessStartInfo(userFile) { UseShellExecute = true };          // FLAG: ShellExecute opens associated handlers

// CHECK: argument injection even without a shell
Process.Start("git", "clone " + userUrl);                          // FLAG: arguments concatenated into a single string
```

```csharp
// SAFE: fixed program, discrete arguments, no shell
var psi = new ProcessStartInfo("convert") { UseShellExecute = false };
psi.ArgumentList.Add("-resize");
psi.ArgumentList.Add("100x100");
psi.ArgumentList.Add(inputPath);             // validated path
Process.Start(psi);
```

`ArgumentList` removes quoting mistakes but not option injection (`--upload-pack=...`). Verify the tool's options and allow-list inputs.

Dynamic code evaluation of input is always a finding: `CSharpScript.EvaluateAsync(userInput)`, `CSharpCodeProvider.CompileAssemblyFromSource(userInput)`, `Assembly.Load(bytesFromRequest)`, `Expression`-string parsers (System.Linq.Dynamic.Core `Where(userString)`).

---

## Path Traversal and File Handling

### Flag These

```csharp
// Path.Combine pitfall: an absolute second argument discards the first
Path.Combine("/data/uploads", userName);                            // FLAG: "/etc/passwd" or "C:\Windows\win.ini" replaces the base path
File.ReadAllBytes(Path.Combine(baseDir, filename));                 // FLAG: also "../../x"
File.OpenRead(Request.Query["file"]);                               // FLAG
return PhysicalFile(Path.Combine(root, name), "application/octet-stream");   // FLAG
return File(System.IO.File.ReadAllBytes(path), "text/plain");       // FLAG if path is built from input

// Upload names
var path = Path.Combine(uploadDir, file.FileName);                  // FLAG: client-controlled name and extension, "..\\"
using var fs = new FileStream(path, FileMode.Create);

// Archive extraction (Zip Slip)
var dest = Path.Combine(extractPath, entry.FullName);               // FLAG unless the resolved path is checked
entry.ExtractToFile(dest);
```

### Safe Patterns

```csharp
// SAFE: resolve, then verify containment with a trailing separator
var root = Path.GetFullPath(baseDir) + Path.DirectorySeparatorChar;
var full = Path.GetFullPath(Path.Combine(baseDir, name));
if (!full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) return BadRequest();

// SAFE: generated storage name; original name kept only as metadata
var stored = $"{Guid.NewGuid():N}.bin";

// SAFE: Path.GetFileName strips directory parts (still validate the extension)
var safe = Path.GetFileName(file.FileName);

// SAFE: PhysicalFileProvider confines access to its root directory
```

`Path.GetFullPath` does not resolve symlinks or Windows 8.3 short names. For hostile local files, additional checks apply, but for web requests the containment check above is the standard.

---

## SSRF

### Flag These

```csharp
await http.GetAsync(Request.Query["url"]);                          // FLAG
new HttpRequestMessage(HttpMethod.Get, userUrl);                    // FLAG
await new WebClient().DownloadStringAsync(new Uri(userUrl));        // FLAG
WebRequest.Create(userUrl);                                         // FLAG
Image.FromStream(await http.GetStreamAsync(userUrl));               // FLAG
```

### Safe Patterns

```csharp
// SAFE: fixed base address (configuration), user value only inside a validated path segment
var res = await http.GetAsync($"items/{Uri.EscapeDataString(id)}");   // BaseAddress is set at registration

// SAFE: host allow-list, scheme check, no auto-redirect, post-DNS address check
var u = new Uri(userUrl);
if (u.Scheme != Uri.UriSchemeHttps || !Allowed.Contains(u.Host)) return BadRequest();
// HttpClientHandler { AllowAutoRedirect = false }
```

A string-prefix check on the URL is not a defence (`https://trusted.com.evil.net`, `https://trusted.com@evil.net`). `Uri.IsWellFormedUriString` only checks syntax. Consider DNS rebinding when only the hostname is validated.

---

## Cryptography and Randomness

### Flag These

```csharp
// Weak hashes
MD5.Create(); SHA1.Create();                                        // FLAG for passwords, signatures, security tokens
SHA256.HashData(Encoding.UTF8.GetBytes(password));                  // FLAG: fast unsalted hash for passwords
new Rfc2898DeriveBytes(password, salt, 1000);                       // FLAG: low iteration count (use >= 600,000 with SHA-256, or a modern hasher)
// CHECK the HashAlgorithmName: the 3-argument constructor defaults to SHA-1 on older frameworks

// Weak ciphers / modes
DES.Create(); TripleDES.Create(); RC2.Create();                     // FLAG
aes.Mode = CipherMode.ECB;                                          // FLAG
aes.IV = new byte[16];                                              // FLAG: static IV
new AesGcm(key).Encrypt(fixedNonce, ...);                           // FLAG: nonce reuse
aes.Mode = CipherMode.CBC without HMAC                              // CHECK: unauthenticated, padding-oracle risk

// Predictable randomness for secrets
var rnd = new Random();                                             // FLAG when used for tokens, reset codes, passwords, session ids
var token = rnd.Next().ToString();                                  // FLAG
new Random(DateTime.Now.Millisecond);                               // FLAG
Guid.NewGuid() as an unguessable secret                             // CHECK: unique but not specified as cryptographically strong; prefer RandomNumberGenerator

// TLS validation disabled
ServicePointManager.ServerCertificateValidationCallback += (s, c, ch, e) => true;           // FLAG
new HttpClientHandler { ServerCertificateCustomValidationCallback = (m, c, ch, e) => true };// FLAG
HttpClientHandler.DangerousAcceptAnyServerCertificateValidator                              // FLAG outside tests

// Hardcoded keys
var key = Encoding.UTF8.GetBytes("MySuperSecretKey123");              // FLAG
```

### Safe Patterns

```csharp
// SAFE
var bytes = RandomNumberGenerator.GetBytes(32);
var token = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
using var aes = new AesGcm(key, 16);             // unique 12-byte nonce per message
PasswordHasher<TUser> from ASP.NET Core Identity;                   // PBKDF2 with versioned format; or a maintained Argon2/BCrypt library
CryptographicOperations.FixedTimeEquals(a, b);                      // constant-time compare
```

`new Random()` used for jitter, retry delays, shuffling a playlist or test data is not a finding. `Random.Shared` is also not for secrets.

---

## Data Protection, Cookies and Sessions

### Safe Patterns

```csharp
// SAFE: ASP.NET Core Data Protection with keys persisted and protected
builder.Services.AddDataProtection()
    .PersistKeysToFileSystem(new DirectoryInfo(keysPath))
    .ProtectKeysWithCertificate(cert);

// SAFE: cookie settings
options.Cookie.HttpOnly = true;
options.Cookie.SecurePolicy = CookieSecurePolicy.Always;
options.Cookie.SameSite = SameSiteMode.Lax;                         // Strict where possible
options.ExpireTimeSpan = TimeSpan.FromHours(1);
```

### Flag These

```csharp
// Cookie flags weakened on authentication / session cookies
options.Cookie.HttpOnly = false;                                    // FLAG
options.Cookie.SecurePolicy = CookieSecurePolicy.None;              // FLAG in production
options.Cookie.SameSite = SameSiteMode.None;                        // CHECK: needs Secure and a real cross-site requirement
Response.Cookies.Append("auth", token);                             // CHECK: no CookieOptions; defaults lack Secure/HttpOnly

// Data Protection keys stored in the repository or a shared writable location
.PersistKeysToFileSystem(new DirectoryInfo("./keys"))               // CHECK: keys committed to source control are a FLAG
.UseCryptographicAlgorithms(new() { EncryptionAlgorithm = EncryptionAlgorithm.AES_256_CBC })   // CHECK: legacy choice

// Hand-rolled tokens
var token = Convert.ToBase64String(Encoding.UTF8.GetBytes(userId + ":" + DateTime.UtcNow));    // FLAG: forgeable
// JWT validation switched off
new TokenValidationParameters { ValidateIssuerSigningKey = false, ValidateLifetime = false, ValidateAudience = false };   // FLAG
tokenHandler.ReadJwtToken(token)  // decode only, used for authorization decisions            // FLAG
```

Also check `appsettings.json`, `web.config` `<machineKey>` and `connectionStrings` for committed secrets. A hardcoded `validationKey` / `decryptionKey` in `web.config` allows forging ViewState and auth tickets.

---

## Antiforgery (CSRF)

### Safe Patterns

```csharp
// SAFE: automatic validation for all unsafe methods
services.AddControllersWithViews(o => o.Filters.Add(new AutoValidateAntiforgeryTokenAttribute()));

// SAFE: Razor Pages validate antiforgery tokens by default; form tag helpers add the token automatically
<form method="post"> ... </form>

// SAFE: bearer-token API (Authorization header), no cookie authentication
[ApiController] with JwtBearer as the only scheme
```

### Flag These

```csharp
// Antiforgery disabled on a cookie-authenticated, state-changing action
[IgnoreAntiforgeryToken]
[HttpPost] public IActionResult Transfer(...)                       // FLAG: if authentication uses cookies

// Minimal APIs: antiforgery is explicit in .NET 8+ for form endpoints
app.MapPost("/transfer", (...) => ...).DisableAntiforgery();         // FLAG: for cookie-authenticated forms

// State change on GET
[HttpGet("delete/{id}")] public IActionResult Delete(int id)        // FLAG: cookie-authenticated GET with side effects

// Classic ASP.NET without ValidateAntiForgeryToken on POST actions    // FLAG
```

An API that authenticates only through the `Authorization` header is not CSRF-prone. When both cookies and bearer tokens are accepted, treat the cookie path as exposed.

---

## CORS

```csharp
// FLAG: credentials allowed with a reflected or wildcard origin
policy.SetIsOriginAllowed(_ => true).AllowCredentials();            // FLAG: any site can read authenticated responses
policy.WithOrigins(Request.Headers["Origin"]).AllowCredentials();   // FLAG: reflection
policy.AllowAnyOrigin().AllowCredentials();                         // framework rejects this combination, but the reflected variants above work

// CHECK: AllowAnyOrigin on APIs that carry no ambient credentials (public data) is usually fine
policy.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader();          // CHECK: severity depends on what the API exposes

// SAFE
policy.WithOrigins("https://app.example.com").AllowCredentials();
```

Prefix or `Contains` checks on the `Origin` value have the same problem as URL prefix checks in SSRF.

---

## Other ASP.NET Core Configuration

```csharp
// FLAG in production configuration
app.UseDeveloperExceptionPage();                                    // FLAG when not guarded by env.IsDevelopment()
"AllowedHosts": "*"                                                 // CHECK: host header attacks (reset links built from Host)
services.AddHttpLogging(o => o.LoggingFields = HttpLoggingFields.All);   // CHECK: logs headers, bodies with credentials
Swagger / OpenAPI UI exposed with no auth in production              // CHECK

// Missing HTTPS pipeline
// app.UseHttpsRedirection(); app.UseHsts();                         // CHECK if absent for an internet-facing app

// Rate limiting on login and reset endpoints                        // CHECK: absence is a note, not a finding
```

---

## Common Mistakes

### Type and Binding Confusion

```csharp
// CHECK: model binding takes values from route, query, form and body; the same name in two sources may be bound from the wrong one
public IActionResult Update(int id, UpdateModel body)               // verify [FromRoute] / [FromBody] when the id also exists in the body

// FLAG: authorization on the route id, action on the body id
[Authorize] [HttpPut("{id}")] public async Task Update(int id, Order body) { await Save(body); }   // body.Id differs from route id
```

### Race Conditions

```csharp
// VULNERABLE: check-then-act
if (account.Balance >= amount) { account.Balance -= amount; await db.SaveChangesAsync(); }

// SAFE: atomic update or optimistic concurrency ([Timestamp] / ConcurrencyCheck)
await db.Accounts.Where(a => a.Id == id && a.Balance >= amount)
    .ExecuteUpdateAsync(s => s.SetProperty(a => a.Balance, a => a.Balance - amount));
```

### Information Disclosure

- Returning `ex.ToString()` or the stack trace in the response: CHECK.
- `ProblemDetails` with exception details outside development: CHECK.
- Logging passwords, tokens or full request bodies: CHECK.

### Dependency Notes

Do not run dependency scanners. Read project files: old `Newtonsoft.Json` with `TypeNameHandling`, `System.Data.SqlClient` very old versions, packages with known gadget classes (e.g. `System.Web` ViewState on .NET Framework with hardcoded machine keys) deserve a "needs verification" note.

---

## Grep Patterns

```bash
# SQL injection
grep -rnE "FromSqlRaw|ExecuteSqlRaw|SqlQuery(Raw)?\(|new SqlCommand\(|CommandText\s*=" --include="*.cs"
grep -rnE "FromSqlRaw\(\\$\"|ExecuteSqlRaw\(\\$\"" --include="*.cs"

# Deserialization
grep -rnE "BinaryFormatter|NetDataContractSerializer|SoapFormatter|LosFormatter|ObjectStateFormatter|SimpleTypeResolver|TypeNameHandling\.(All|Auto|Objects|Arrays)" --include="*.cs"

# XML
grep -rnE "DtdProcessing\.Parse|XmlUrlResolver|XmlTextReader|XmlResolver\s*=|XsltSettings" --include="*.cs"

# Command execution and dynamic code
grep -rnE "Process\.Start|ProcessStartInfo|UseShellExecute|CSharpScript|CompileAssemblyFromSource|Assembly\.Load" --include="*.cs"

# XSS and raw output
grep -rnE "Html\.Raw|MarkupString|new HtmlString|Content\(.*text/html" --include="*.cs" --include="*.cshtml" --include="*.razor"

# Path traversal and file handling
grep -rnE "Path\.Combine|File\.(Read|Open|Write)|PhysicalFile|ExtractToFile|FileName" --include="*.cs"

# SSRF
grep -rnE "HttpClient|WebClient|WebRequest\.Create|GetAsync\(|GetStringAsync\(|GetStreamAsync\(" --include="*.cs"

# Weak crypto and randomness
grep -rnE "MD5\.Create|SHA1\.Create|DES\.Create|CipherMode\.ECB|new Random\(|ServerCertificateValidationCallback|DangerousAcceptAnyServerCertificateValidator" --include="*.cs"

# Auth, antiforgery, CORS, cookies, config
grep -rnE "AllowAnonymous|IgnoreAntiforgeryToken|DisableAntiforgery|SetIsOriginAllowed|AllowAnyOrigin|HttpOnly\s*=\s*false|SecurePolicy\s*=\s*CookieSecurePolicy\.None|UseDeveloperExceptionPage|ValidateLifetime\s*=\s*false" --include="*.cs"

# Over-posting
grep -rnE "TryUpdateModelAsync|EntityState\.Modified|\[Bind\(|BindNever" --include="*.cs"
```

---

## References

- OWASP .NET Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/DotNet_Security_Cheat_Sheet.html
- OWASP Deserialization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
- OWASP XML External Entity Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html
- OWASP SQL Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP OS Command Injection Defense Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- OWASP Server-Side Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP Cross-Site Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP Cross Site Scripting Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP Mass Assignment Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- OWASP Cryptographic Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html
- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP File Upload Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP Unvalidated Redirects and Forwards Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html
- ASP.NET Core security overview: https://learn.microsoft.com/en-us/aspnet/core/security/
- ASP.NET Core Data Protection: https://learn.microsoft.com/en-us/aspnet/core/security/data-protection/introduction
- Prevent cross-site request forgery (antiforgery) in ASP.NET Core: https://learn.microsoft.com/en-us/aspnet/core/security/anti-request-forgery
- Enable CORS in ASP.NET Core: https://learn.microsoft.com/en-us/aspnet/core/security/cors
- Simple authorization in ASP.NET Core: https://learn.microsoft.com/en-us/aspnet/core/security/authorization/simple
- EF Core raw SQL queries: https://learn.microsoft.com/en-us/ef/core/querying/sql-queries
- BinaryFormatter security guide: https://learn.microsoft.com/en-us/dotnet/standard/serialization/binaryformatter-security-guide
