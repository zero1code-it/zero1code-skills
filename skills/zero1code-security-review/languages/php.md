<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# PHP Security Patterns

## Framework Detection

| Indicator | Framework |
|-----------|-----------|
| `artisan`, `use Illuminate\`, `routes/web.php`, `.blade.php` | Laravel |
| `use Symfony\`, `bin/console`, `config/packages`, `.twig` | Symfony |
| `wp-config.php`, `add_action(`, `$wpdb`, `functions.php` | WordPress |
| `$_GET`, `$_POST`, `mysqli_*`, `new PDO(` with no framework | Plain PHP |

---

## Attacker-Controlled vs Server-Controlled

```php
// ATTACKER-CONTROLLED (investigate)
$_GET['x'], $_POST['x'], $_REQUEST['x'], $_COOKIE['x']
$_FILES['f']['name'], $_FILES['f']['type']      // client-supplied, never trust
$_SERVER['HTTP_HOST'], $_SERVER['HTTP_REFERER'], $_SERVER['HTTP_X_FORWARDED_FOR'], $_SERVER['PHP_SELF'], $_SERVER['REQUEST_URI']
file_get_contents('php://input')
$request->input('x'), $request->query('x'), $request->all()   // Laravel / Symfony request objects

// SERVER-CONTROLLED (usually safe)
env('APP_URL'), config('services.x.url'), $_ENV['X'] // deployment configuration
$this->getParameter('x')                             // Symfony parameters
DIRECTORY_SEPARATOR, __DIR__, constants
```

`$_SERVER['REMOTE_ADDR']` is the TCP peer and is trustworthy unless a proxy fronts the app; `X-Forwarded-*` is not.

---

## Laravel

### Safe Patterns (Do Not Flag)

```php
// SAFE: Blade {{ }} is HTML-escaped (htmlspecialchars)
{{ $user->name }}
{{ request('q') }}

// SAFE: Eloquent and query builder bind values
User::where('email', $email)->first();
DB::table('users')->where('id', $id)->get();
DB::select('select * from users where id = ?', [$id]);
DB::select('select * from users where id = :id', ['id' => $id]);

// SAFE: CSRF - VerifyCsrfToken / ValidateCsrfToken is in the web middleware group by default
<form method="POST">@csrf ...</form>

// SAFE: validated input
$data = $request->validate(['name' => 'required|string|max:100']);
User::create($data);          // only validated keys

// SAFE: Hash facade
Hash::make($password);  Hash::check($password, $hash);
```

### Flag These

```php
// XSS
{!! $userInput !!}                                  // FLAG: unescaped output
{!! $post->body !!}                                 // CHECK: is body sanitized (e.g. HTMLPurifier) on save?
new HtmlString($request->input('x'))                // FLAG
<a href="{{ $url }}">                               // CHECK: javascript: scheme if $url is attacker data

// SQL injection
DB::select("select * from users where name = '$name'");        // FLAG
User::whereRaw("name = '$name'")->get();                        // FLAG
User::whereRaw('name = ?', [$name])->get();                     // SAFE
DB::raw("count(*) as $col");  ->selectRaw("sum($col)");         // FLAG if $col attacker-controlled
User::orderByRaw($request->get('sort'));                        // FLAG
User::orderBy($request->get('sort'));                           // CHECK: column name from request, allowlist needed
->groupByRaw(), ->havingRaw(), ->orderByRaw()                   // same rule: interpolation is FLAG
DB::statement("DROP TABLE $t");                                 // FLAG

// Mass assignment
class User extends Model { protected $guarded = []; }           // FLAG when used with $request->all()
User::create($request->all());                                  // FLAG unless $fillable excludes role/is_admin/etc.
$user->update($request->all());                                 // FLAG: same
protected $fillable = ['name', 'email'];                        // SAFE
$user->forceFill($request->all());                              // FLAG

// CSRF
protected $except = ['*'];  or  '/api/transfer'                 // FLAG for session-cookie-authenticated state changes
Route::post(...) outside the web group                          // CHECK: is it cookie-authenticated?

// Configuration
APP_DEBUG=true in a committed production .env                   // FLAG: stack traces and env dump (Ignition)
APP_KEY=...hardcoded in the repo                                // FLAG: cookie/session decryption and forgery, and RCE via unserialize of cookies on old versions
Route::get('/admin', ...) without ->middleware('auth')          // CHECK: policy / gate / middleware exists?
```

Authorization in Laravel is policies, gates and middleware. For IDOR, check that the model is fetched with an owner scope (`$request->user()->posts()->findOrFail($id)`) or `$this->authorize(...)`; route-model binding alone does not check ownership.

---

## Symfony

### Safe Patterns (Do Not Flag)

```php
// SAFE: Twig autoescape is on by default for .twig templates
{{ user.name }}
{{ comment|e('html_attr') }}

// SAFE: Doctrine bound parameters
$qb->where('u.email = :email')->setParameter('email', $email);
$em->createQuery('SELECT u FROM App\Entity\User u WHERE u.id = :id')->setParameter('id', $id);
$em->getRepository(User::class)->findOneBy(['email' => $email]);
$conn->executeQuery('SELECT * FROM user WHERE id = ?', [$id]);

// SAFE: Form component handles CSRF tokens by default
// SAFE: password hasher
$hasher->hashPassword($user, $plain);
```

### Flag These

```php
// XSS
{{ var|raw }}                                      // FLAG if var carries attacker data
{% autoescape false %} ... {% endautoescape %}     // FLAG
{{ var|e('js') }} inside <script> is OK, but |raw there is not
new Response('<p>' . $request->query->get('q') . '</p>');   // FLAG: no templating, no escaping
$twig->createTemplate($request->get('tpl'))->render([]);    // FLAG: SSTI (Critical)

// SQL injection (DQL and DBAL)
$em->createQuery("SELECT u FROM User u WHERE u.name = '$name'");        // FLAG
$qb->where("u.name = '" . $name . "'");                                  // FLAG
$qb->orderBy('u.' . $request->get('sort'));                              // FLAG: allowlist the field
$conn->executeQuery("SELECT * FROM user WHERE id = $id");                // FLAG
$qb->setParameter('x', $x) with whereIn built from implode(',', $ids)   // FLAG: use setParameter('ids', $ids, ArrayParameterType::INTEGER)

// Mass assignment via forms/serializer
$serializer->deserialize($json, User::class, 'json');                   // CHECK: groups restrict writable fields (roles, isAdmin)?
$form = $this->createForm(UserType::class, $user);                      // CHECK: no 'roles' / 'isAdmin' field exposed

// Configuration
APP_ENV=dev / APP_DEBUG=1 reachable in production, /_profiler or /_wdt exposed   // FLAG
csrf_protection: false in framework.yaml                                // CHECK for cookie-authenticated forms
security.yaml: access_control missing for sensitive paths               // CHECK
```

---

## WordPress

### Safe Patterns (Do Not Flag)

```php
// SAFE: prepared query
$wpdb->get_results($wpdb->prepare("SELECT * FROM {$wpdb->posts} WHERE ID = %d", $id));
$wpdb->insert($table, ['name' => $name], ['%s']);        // insert/update/delete helpers bind
$wpdb->prepare("... WHERE name = %s", $name);

// SAFE: context-correct escaping on output
echo esc_html($name);
echo '<a href="' . esc_url($url) . '" title="' . esc_attr($title) . '">';
echo wp_kses_post($content);

// SAFE: input sanitizing plus capability and nonce
if ( ! current_user_can('manage_options') ) wp_die();
check_admin_referer('save_settings');            // or wp_verify_nonce()
$val = sanitize_text_field(wp_unslash($_POST['val']));
```

### Flag These

```php
// SQL injection
$wpdb->query("DELETE FROM {$wpdb->prefix}x WHERE id = " . $_GET['id']);           // FLAG
$wpdb->get_results("SELECT * FROM t WHERE name = '$name'");                        // FLAG
$wpdb->prepare("SELECT * FROM t WHERE name = '$name'");                            // FLAG: interpolation before prepare()
$wpdb->prepare("... LIKE '%" . $wpdb->esc_like($s) . "%'");                        // CHECK: esc_like alone does not quote; needs %s placeholder
$wpdb->prepare("... ORDER BY $orderby");                                            // FLAG: identifiers can't be placeholders; allowlist

// XSS
echo $_GET['s'];                                                                    // FLAG
echo '<input value="' . $_POST['v'] . '">';                                         // FLAG
echo get_option('x');                                                               // CHECK: who can write that option?
add_query_arg(...) echoed without esc_url()                                         // FLAG: classic reflected XSS
<script>var x = "<?php echo $val; ?>";</script>                                     // FLAG: use wp_json_encode / wp_localize_script

// Authorization / CSRF
add_action('wp_ajax_nopriv_do_thing', 'do_thing');        // CHECK: unauthenticated; no sensitive action without validation
add_action('wp_ajax_save', 'save');                       // FLAG if the handler has no current_user_can() and no nonce check
register_rest_route(..., ['permission_callback' => '__return_true']);   // FLAG for state-changing or private data routes
// nonce alone is not authorization: a subscriber has a valid nonce too
if (wp_verify_nonce($_POST['n'], 'a')) { update_option('x', $_POST['v']); } // FLAG: missing capability check

// File / include
include($_GET['page'] . '.php');                          // FLAG
unserialize($_POST['data']);  /  maybe_unserialize($_POST['d'])    // FLAG
```

`sanitize_*` functions clean for storage; they do not replace escaping at output. Plugin and theme review: check every `admin-post.php`, `admin-ajax.php` and REST callback for capability, nonce and input handling.

---

## Plain PHP: Database

```php
// SAFE: PDO real prepared statements
$stmt = $pdo->prepare('SELECT * FROM users WHERE email = :email');
$stmt->execute(['email' => $email]);
// SAFE: mysqli prepared
$stmt = $mysqli->prepare('SELECT * FROM users WHERE id = ?');
$stmt->bind_param('i', $id);  $stmt->execute();

// FLAG: concatenation or interpolation
$pdo->query("SELECT * FROM users WHERE id = $id");                       // FLAG
$pdo->exec("DELETE FROM t WHERE name = '" . $_POST['n'] . "'");          // FLAG
mysqli_query($c, "SELECT * FROM t WHERE a = '$a'");                       // FLAG
$pdo->prepare("SELECT * FROM t WHERE a = '$a'");                          // FLAG: prepare() of an interpolated string

// CHECK: escaping instead of binding
mysqli_real_escape_string($c, $x)           // OK only for quoted string literals, charset set via set_charset()
addslashes($x)                              // FLAG: not a SQL defense
"... WHERE id = " . mysqli_real_escape_string($c, $id)   // FLAG: unquoted numeric context, escaping does nothing

// CHECK: PDO config
PDO::ATTR_EMULATE_PREPARES => true          // CHECK: with a legacy charset (GBK, Big5) and no charset in DSN
new PDO("mysql:host=h;dbname=d", ...)        // CHECK: charset=utf8mb4 in DSN
```

Placeholders cannot bind table names, column names or `ASC/DESC`: those need an allowlist.

---

## Code and Command Execution

```php
// FLAG: Critical
eval($code);                                // any attacker influence
assert($input);                             // PHP < 8: string argument is evaluated
create_function('', $code);                 // PHP < 8
preg_replace('/x/e', $repl, $subject);      // /e modifier, removed in PHP 7 but seen in legacy code
call_user_func($_GET['f'], $_GET['a']);     // FLAG: attacker picks function
$fn = $_GET['f']; $fn($arg);                // FLAG: variable function
$obj->{$_GET['m']}();  new $_GET['cls'];     // FLAG: dynamic method / class
array_map($_GET['f'], $arr); usort($a, $_GET['f']);   // FLAG: callbacks from input

// Command execution
system("ping " . $_GET['h']);               // FLAG
exec("convert $file out.png");              // FLAG
shell_exec($cmd);  passthru($cmd);  `ls $dir`;  popen($cmd, 'r');  proc_open($cmd, ...);  // FLAG with input
mail($to, $s, $m, "-f" . $from);            // FLAG: option injection via additional_params

// Mitigation
system('ping ' . escapeshellarg($host));    // acceptable: quotes one argument
escapeshellcmd($cmd);                       // CHECK: escapes the whole line, does not stop argument injection
proc_open(['convert', $file, 'out.png'], $desc, $pipes);   // SAFE (PHP 7.4+): array form, no shell
```

`escapeshellarg()` protects one argument from shell metacharacters but not from option injection (`-oProxyCommand=...`); validate the value or place `--` first.

---

## File Inclusion (LFI / RFI)

```php
include $_GET['page'];                              // FLAG: LFI, and RFI if allow_url_include=On
require $page . '.php';                             // FLAG: "../" works; null byte trick is gone since 5.3.4/5.4
include "pages/{$_GET['p']}.php";                   // FLAG: traversal "../../x"; also php://filter wrappers
include basename($_GET['p']) . '.php';              // CHECK: reduces traversal, still lets the user choose among all files in that dir

// SAFE: allowlist
$pages = ['home' => 'home.php', 'about' => 'about.php'];
include __DIR__ . '/pages/' . ($pages[$_GET['p']] ?? 'home.php');

// File reading with attacker path
readfile($_GET['f']);  file_get_contents($_GET['f']);  fopen($p, 'r');  highlight_file($f);  // FLAG; also SSRF if allow_url_fopen and the value can be a URL
// Safe resolution check
$real = realpath($base . '/' . $name);
if ($real === false || !str_starts_with($real, $base . DIRECTORY_SEPARATOR)) { deny(); }
```

Wrappers matter: `php://filter/convert.base64-encode/resource=`, `data://`, `expect://`, `phar://`, and `zip://` all pass through `include` and most file functions.

---

## Deserialization

```php
unserialize($_COOKIE['data']);                      // FLAG: Critical (object injection via magic methods __destruct, __wakeup, __toString)
unserialize($_POST['x']);  maybe_unserialize($_GET['x']);   // FLAG
unserialize($data, ['allowed_classes' => false]);   // SAFE-ish: no objects instantiated (still avoid for untrusted input)
json_decode($data, true);                           // SAFE: use JSON for external data

// phar:// deserialization: any file function on an attacker-influenced path
file_exists($_GET['f']); is_file($f); filesize($f); file_get_contents($f); copy($f, $t); md5_file($f);   // FLAG if $f can start with "phar://"
// A user-uploaded file disguised as an image can be a phar; PHP < 8.0 deserializes its metadata automatically.

// Framework specifics
// Laravel: decrypt()/unserialize with a leaked APP_KEY allows RCE through the cookie on legacy setups
// Symfony: Yaml::parse with Yaml::PARSE_OBJECT_FOR_MAP / PARSE_CUSTOM_TAGS from input   // CHECK
```

Treat any unserialize on attacker data as reportable only if the app, or a dependency in `vendor/`, contains a gadget class. If unsure, mark it "Needs verification", not a clean pass.

---

## Comparison and Type Juggling

```php
// FLAG: loose comparison in authentication / token / signature checks
if ($_POST['token'] == $expected) { ... }           // "0e123" == "0e456" is true (both parse as 0.0)
if (md5($pw) == $stored) { ... }                    // "magic hash" collisions: md5("240610708") == "0e462097431906509019562988736854"
if ($input == 0) { ... }                            // PHP < 8: "abc" == 0 is true
if (strcmp($_POST['p'], $secret) == 0) { ... }      // FLAG: strcmp(array, string) returns null (< PHP 8) and null == 0
if (in_array($_GET['role'], [0, 1])) { ... }        // FLAG: loose by default; pass true as 3rd argument
switch ($_GET['x']) { case 0: ... }                  // switch uses loose comparison

// SAFE
hash_equals($expected, $given);                     // constant time, strict
if ($a === $b) { ... }
in_array($x, $allowed, true);
declare(strict_types=1);                            // helps for function arguments only

// JSON bodies deliver non-strings
$data = json_decode($body, true);
if ($data['pin'] == $pin)                           // FLAG: true == "anything", 0 == "a" (PHP < 8)
```

PHP 8 changed `0 == "abc"` to false, but numeric-string comparisons like `"0e1" == "0e2"` are still true on every version.

---

## Passwords, Sessions, Randomness

```php
// FLAG: fast hashes for passwords
md5($pw); sha1($pw); hash('sha256', $pw); crypt($pw, 'salt');   // FLAG for password storage
// SAFE
password_hash($pw, PASSWORD_DEFAULT);               // bcrypt or Argon2id (PASSWORD_ARGON2ID)
password_verify($pw, $hash);
password_needs_rehash($hash, PASSWORD_DEFAULT);

// Randomness
rand(); mt_rand(); uniqid(); lcg_value(); time()    // FLAG when used for tokens, reset links, session ids
random_bytes(32); random_int(1, 1000000);           // SAFE, CSPRNG
bin2hex(random_bytes(16));

// Session fixation
session_start(); $_SESSION['uid'] = $uid;           // FLAG: no session_regenerate_id(true) after login
ini_set('session.use_strict_mode', 0);              // FLAG: accepts attacker-chosen ids
session_id($_GET['sid']);                           // FLAG
session_set_cookie_params(['secure' => true, 'httponly' => true, 'samesite' => 'Lax']);   // SAFE

// Open redirect / header injection
header('Location: ' . $_GET['next']);               // FLAG: allowlist (relative path starting with a single "/")
setcookie('x', $v);                                 // CHECK: secure/httponly/samesite flags

// Authentication
if ($_POST['user'] == 'admin' && $_POST['pw'] == 'pw') { }      // FLAG: hardcoded credentials
extract($_POST);  parse_str($q);  $$name = $v;      // FLAG: variable overwrite ($isAdmin, $_SESSION keys) via register_globals-like behavior
```

---

## File Uploads

```php
// FLAG: trusting client data
$ext = pathinfo($_FILES['f']['name'], PATHINFO_EXTENSION);
move_uploaded_file($_FILES['f']['tmp_name'], "uploads/" . $_FILES['f']['name']);  // FLAG: executable extension (.php, .phtml, .phar, .php5) in a web-served directory; also "../" in name
if ($_FILES['f']['type'] == 'image/png')            // FLAG: Content-Type is client-supplied
if (strpos($name, '.jpg'))                           // FLAG: "shell.jpg.php", "shell.php.jpg" with misconfigured Apache (AddHandler)
// extension blacklist ("not .php")                  // FLAG: .phtml, .phar, .pht, case variants, double extension

// SAFE
$ext = strtolower(pathinfo($name, PATHINFO_EXTENSION));
in_array($ext, ['jpg', 'png', 'pdf'], true);        // allowlist
$finfo = new finfo(FILEINFO_MIME_TYPE); $finfo->file($tmp);   // server-side MIME check
$new = bin2hex(random_bytes(16)) . '.' . $ext;      // generated name, never the user's
move_uploaded_file($tmp, $privateDir . '/' . $new); // stored outside web root, served through a script with fixed Content-Type
getimagesize($tmp) !== false;                       // helps for images; re-encode (GD/Imagick) to strip polyglots
```

Impact depends on whether the upload directory is web-served **and** PHP-executable. Check the web server configuration or `.htaccess` before rating it Critical. SVG uploads served inline are stored XSS.

---

## XML (XXE)

```php
// libxml2 >= 2.9 (PHP 8.0+, any modern build) does not load external entities by default
$dom = new DOMDocument(); $dom->loadXML($xml);                    // SAFE by default
$dom->loadXML($xml, LIBXML_NOENT);                                // FLAG: substitutes entities, enables file read via <!ENTITY x SYSTEM "file:///etc/passwd">
$dom->loadXML($xml, LIBXML_NOENT | LIBXML_DTDLOAD);               // FLAG: Critical
simplexml_load_string($xml, 'SimpleXMLElement', LIBXML_NOENT);    // FLAG
simplexml_load_file($_GET['u']);                                  // FLAG: SSRF/LFI by path
libxml_disable_entity_loader(false);                              // FLAG: PHP < 8.0 re-enabling (function is deprecated in 8.0)
new XMLReader(); $r->setParserProperty(XMLReader::SUBST_ENTITIES, true);  // FLAG

// SAFE: do not pass NOENT/DTDLOAD; on PHP < 8 call libxml_disable_entity_loader(true) before parsing, or reject any DOCTYPE
if (strpos($xml, '<!DOCTYPE') !== false) { reject(); }
```

Also check SOAP clients, SVG processing, and DOCX/XLSX parsing with libraries: the same flags apply.

---

## Configuration (php.ini)

```ini
display_errors = On            ; FLAG in production (information disclosure)
allow_url_include = On         ; FLAG
allow_url_fopen = On           ; CHECK (SSRF amplifier for file_get_contents)
expose_php = On                ; Low
register_globals / magic_quotes  ; obsolete, only on very old versions
session.cookie_httponly = 0    ; CHECK
disable_functions =            ; CHECK: empty on shared hosting
```

---

## Common Mistakes

```php
// Race conditions (TOCTOU)
if ($balance >= $amount) { $balance -= $amount; save(); }          // FLAG without transaction + SELECT ... FOR UPDATE / atomic UPDATE

// Authorization on the wrong layer
if ($_SESSION['role'] == 'admin') in the UI template only          // FLAG: handler must check as well
// IDOR
$id = $_GET['id']; $row = DB::find($id);                           // FLAG: no owner check

// Error handling that discloses
echo $e->getMessage();  print_r($e);  var_dump($config);            // CHECK: SQL, paths, credentials to the client
phpinfo();                                                           // FLAG when reachable by anyone

// Logging secrets
error_log("login $user $password");                                  // FLAG

// Host header trust
$resetUrl = 'https://' . $_SERVER['HTTP_HOST'] . '/reset?t=' . $t;   // FLAG: password-reset poisoning
```

---

## Grep Patterns

```bash
# Code execution
grep -rnE "\b(eval|assert|create_function)\s*\(" --include="*.php"
grep -rn "preg_replace.*/e[\"']" --include="*.php"
grep -rnE "\b(call_user_func(_array)?|array_map|usort)\s*\(\s*\\\$_(GET|POST|REQUEST)" --include="*.php"

# Command execution
grep -rnE "\b(system|exec|shell_exec|passthru|popen|proc_open|pcntl_exec)\s*\(" --include="*.php"
grep -rn "escapeshellcmd\|escapeshellarg" --include="*.php"

# Inclusion and file access
grep -rnE "\b(include|require)(_once)?\s*\(?\s*[^'\"(\s]*\\\$_(GET|POST|REQUEST|COOKIE)" --include="*.php"
grep -rnE "(readfile|file_get_contents|fopen|file_exists|is_file|copy)\s*\(\s*\\\$_(GET|POST|REQUEST)" --include="*.php"
grep -rn "move_uploaded_file\|\$_FILES" --include="*.php"

# Deserialization
grep -rn "unserialize\|maybe_unserialize\|phar://" --include="*.php"

# SQL
grep -rnE "(query|exec|prepare|get_results|get_row|get_var)\s*\(\s*\"[^\"]*\\\$" --include="*.php"
grep -rnE "(whereRaw|orderByRaw|selectRaw|havingRaw|groupByRaw|DB::raw|createQuery)\s*\(" --include="*.php"
grep -rnE "mysqli_query|mysql_query" --include="*.php"

# XSS and templates
grep -rn "{!!\|HtmlString\||raw\|autoescape false" --include="*.php" --include="*.twig"
grep -rnE "echo\s+\\\$_(GET|POST|REQUEST|SERVER)" --include="*.php"

# Mass assignment and CSRF
grep -rn "\$guarded = \[\]\|->all())\|forceFill(\|\$except" --include="*.php"

# Weak crypto, comparison, randomness
grep -rnE "\b(md5|sha1)\s*\(" --include="*.php"
grep -rnE "\b(rand|mt_rand|uniqid)\s*\(" --include="*.php"
grep -rn "LIBXML_NOENT\|LIBXML_DTDLOAD\|libxml_disable_entity_loader" --include="*.php"

# Debug and configuration
grep -rn "APP_DEBUG=true\|display_errors\|phpinfo()\|allow_url_include" --include="*.php" --include=".env*" --include="*.ini"
```

---

## References

- OWASP PHP Configuration: https://cheatsheetseries.owasp.org/cheatsheets/PHP_Configuration_Cheat_Sheet.html
- OWASP Laravel: https://cheatsheetseries.owasp.org/cheatsheets/Laravel_Cheat_Sheet.html
- OWASP Symfony: https://cheatsheetseries.owasp.org/cheatsheets/Symfony_Cheat_Sheet.html
- OWASP SQL Injection Prevention: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP Query Parameterization: https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html
- OWASP OS Command Injection Defense: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- OWASP Cross Site Scripting Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP Cross-Site Request Forgery Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP Deserialization: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
- OWASP File Upload: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP XML External Entity Prevention: https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html
- OWASP Password Storage: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Session Management: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP Mass Assignment: https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- PHP manual, password_hash: https://www.php.net/manual/en/function.password-hash.php
- PHP manual, unserialize: https://www.php.net/manual/en/function.unserialize.php
- PHP manual, comparison operators: https://www.php.net/manual/en/language.operators.comparison.php
- PHP manual, escapeshellarg: https://www.php.net/manual/en/function.escapeshellarg.php
- WordPress security APIs: https://developer.wordpress.org/apis/security/
- Twig raw filter: https://twig.symfony.com/doc/3.x/filters/raw.html
- Laravel Blade: https://laravel.com/docs/12.x/blade
