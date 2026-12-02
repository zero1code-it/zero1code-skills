<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# Java Security Patterns

## Framework Detection

| Indicator | Framework |
|-----------|-----------|
| `@SpringBootApplication`, `@RestController`, `application.properties` / `application.yml` | Spring Boot / Spring MVC |
| `SecurityFilterChain`, `@EnableWebSecurity`, `HttpSecurity` | Spring Security |
| `HttpServlet`, `doGet`, `doPost`, `web.xml`, `.jsp` | Jakarta EE Servlets / JSP |
| `@Path`, `@GET`, `@POST`, `javax.ws.rs` / `jakarta.ws.rs` | JAX-RS |
| `EntityManager`, `@Entity`, `Session` (Hibernate) | JPA / Hibernate |
| `java.sql.Statement`, `PreparedStatement`, `JdbcTemplate` | JDBC |
| `@Mapper`, `mybatis`, `*Mapper.xml` | MyBatis |
| `th:text`, `th:utext`, `.html` under `templates/` | Thymeleaf |

---

## Server-Controlled Values (NEVER Flag)

```java
// SAFE: Values from application.properties / application.yml / environment are deployment configuration
@Value("${external.api.url}")
private String apiUrl;

restTemplate.getForObject(apiUrl + "/status", String.class);  // NOT SSRF - base URL is configured by the operator
new File(logProperties.getDirectory());                       // NOT path traversal
DriverManager.getConnection(env.getProperty("db.url"));       // NOT injection

// SAFE: Constants and enums
private static final String QUERY = "SELECT id FROM users WHERE active = 1";
jdbc.query(QUERY, mapper);
```

Only flag configuration-based code if the secret itself is committed (hardcoded password, API key, signing key) or if the value is somehow built from request data.

---

## Spring Boot / Spring MVC

### Safe Patterns (Do Not Flag)

```java
// SAFE: Bound parameters in Spring Data derived queries
userRepository.findByUsername(username);
userRepository.findById(id);

// SAFE: @Query with named or positional parameters
@Query("SELECT u FROM User u WHERE u.email = :email")
User findByEmail(@Param("email") String email);

// SAFE: Bean Validation on request bodies
@PostMapping("/users")
public User create(@Valid @RequestBody CreateUserRequest req) { ... }

// SAFE: JSON responses are serialized, not interpreted as HTML
@GetMapping("/me")
public UserDto me() { return dto; }

// SAFE: Dedicated request/response DTOs with only the intended fields
public record UpdateProfileRequest(String displayName, String bio) {}
```

### Flag These (Spring-Specific)

```java
// Open redirect
return "redirect:" + request.getParameter("next");          // FLAG: attacker-controlled target
return new RedirectView(next);                              // FLAG if next comes from the request

// Reflected content in a response body with an HTML content type
@GetMapping(value = "/echo", produces = MediaType.TEXT_HTML_VALUE)
@ResponseBody
public String echo(@RequestParam String msg) {
    return "<p>" + msg + "</p>";                            // FLAG: XSS
}

// View name taken from user input (template injection / path probing)
return userSuppliedViewName;                                // FLAG: Thymeleaf fragment expression injection

// Missing authorization on object access (IDOR)
@GetMapping("/invoices/{id}")
public Invoice get(@PathVariable Long id) {
    return invoiceRepo.findById(id).orElseThrow();          // FLAG: no ownership check against the caller
}

// Mass assignment: entity bound straight from the request
@PostMapping("/profile")
public User update(@RequestBody User user) {                // FLAG if User has role/admin/enabled fields
    return userRepo.save(user);
}

@PostMapping("/profile")
public String update(User user) { ... }                     // FLAG: form binding on an entity with sensitive fields
```

### Mass Assignment Notes

Spring binds request fields to every settable property of the target object. Report it only when the bound type has a sensitive property (role, admin flag, owner id, price, `enabled`) that the caller should not control and there is no DTO, `@JsonIgnore`, `@JsonProperty(access = READ_ONLY)` or `setAllowedFields` / `setDisallowedFields` protection.

```java
// SAFE: allow-list on the binder
@InitBinder
public void init(WebDataBinder binder) {
    binder.setAllowedFields("displayName", "bio");
}

// VULNERABLE: entity with sensitive field used as the request model
@Entity
class User { Long id; String name; boolean admin; ... }
```

---

## Spring Security

### Safe Patterns (Do Not Flag)

```java
// SAFE: Method security and request matchers that deny by default
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated());

// SAFE: Password encoders with adaptive hashing
new BCryptPasswordEncoder();
Argon2PasswordEncoder.defaultsForSpringSecurity_v5_8();
PasswordEncoderFactories.createDelegatingPasswordEncoder();

// SAFE: CSRF disabled for a purely stateless, token-authenticated API (no cookies for auth)
http.csrf(csrf -> csrf.disable())
    .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()));
```

### Flag These (Spring Security)

```java
// CSRF disabled while authentication relies on session cookies / form login / basic auth in a browser
http.csrf(csrf -> csrf.disable());                          // FLAG: only if the app authenticates browsers with cookies
                                                            //       and has state-changing endpoints

// Everything open, or a permissive matcher placed before the restrictive ones
.anyRequest().permitAll()                                   // FLAG if protected data/actions are behind it
.requestMatchers("/**").permitAll().anyRequest().authenticated();  // FLAG: first match wins, the second rule is dead

// Weak or missing password hashing
NoOpPasswordEncoder.getInstance();                          // FLAG
new MessageDigestPasswordEncoder("MD5");                    // FLAG
new StandardPasswordEncoder();                              // FLAG: deprecated SHA-256 scheme

// Authorization only in the frontend / only on the controller class, not on the data access
@PreAuthorize("permitAll()") on sensitive methods           // CHECK

// Hardcoded credentials
.withUser("admin").password("{noop}admin123")               // FLAG: if reachable in non-test profiles

// JWT handling
Jwts.parser().setSigningKey(key).parse(token);              // CHECK: unsigned tokens (alg=none) must be rejected
JWT.decode(token)  // auth0: decode only, no verification  // FLAG if used for authorization decisions
```

### Matcher Pitfalls

- `antMatchers("/admin")` does not cover `/admin/` or `/admin.json` on some older Spring versions and configurations; prefer `requestMatchers` with the MVC matcher and `/admin/**`.
- `permitAll()` on `/error` or `/actuator/health` is normal. `permitAll()` on the whole actuator is not (see Actuator below).
- Method security (`@PreAuthorize`) requires `@EnableMethodSecurity`; annotations without it do nothing. Check before trusting them.

---

## Spring Boot Actuator

```properties
# FLAG: all web endpoints exposed with no authentication in front of them
management.endpoints.web.exposure.include=*
management.endpoint.env.show-values=ALWAYS
management.endpoint.health.show-details=always     # CHECK: leaks infrastructure details if public

# Especially dangerous when reachable by anonymous users:
#   /actuator/env, /actuator/heapdump, /actuator/threaddump,
#   /actuator/loggers (POST changes levels), /actuator/jolokia, /actuator/gateway/routes
```

```properties
# SAFE: minimal exposure
management.endpoints.web.exposure.include=health,info
management.server.port=9001            # separate, firewalled port
```

Flag actuator exposure only if the endpoints are really reachable without authentication. Check the security configuration first: if `/actuator/**` requires a role, it is not a finding.

---

## Jakarta EE (Servlets, JSP, JAX-RS)

### Safe Patterns (Do Not Flag)

```jsp
<%-- SAFE: JSTL output escapes XML characters by default --%>
<c:out value="${param.name}" />
${fn:escapeXml(param.name)}
```

```java
// SAFE: Parameterized JDBC
PreparedStatement ps = conn.prepareStatement("SELECT * FROM users WHERE id = ?");
ps.setLong(1, id);

// SAFE: Bean Validation on JAX-RS parameters
public Response create(@Valid CreateUser body) { ... }
```

### Flag These (Jakarta EE)

```java
// XSS in servlets
response.getWriter().println("<h1>Hello " + request.getParameter("name") + "</h1>");   // FLAG

// XSS in JSP
<%= request.getParameter("q") %>                       // FLAG: scriptlet output is not escaped
${param.q}  // directly in HTML body, not wrapped in c:out   // FLAG on older EL/JSP setups without escaping

<c:out value="${param.q}" escapeXml="false" />         // FLAG

// Open redirect / header injection
response.sendRedirect(request.getParameter("url"));    // FLAG
response.setHeader("X-Name", request.getParameter("n"));  // CHECK: container normally rejects CR/LF, verify

// Request dispatcher path from input
request.getRequestDispatcher(request.getParameter("page")).forward(request, response);  // FLAG: forward to WEB-INF files

// Session fixation / cookie flags
Cookie c = new Cookie("sid", value);   // CHECK: Secure, HttpOnly, SameSite not set
```

---

## SQL Injection (JDBC, JPA, Hibernate, MyBatis)

### Safe Patterns (Do Not Flag)

```java
// SAFE: PreparedStatement with bound values
PreparedStatement ps = conn.prepareStatement("SELECT * FROM users WHERE name = ? AND status = ?");
ps.setString(1, name);
ps.setString(2, status);

// SAFE: JdbcTemplate with placeholders
jdbcTemplate.query("SELECT * FROM users WHERE id = ?", mapper, id);
namedJdbc.query("SELECT * FROM users WHERE id = :id", Map.of("id", id), mapper);

// SAFE: JPA named parameters and Criteria API
em.createQuery("SELECT u FROM User u WHERE u.name = :name", User.class).setParameter("name", name);
cb.equal(root.get("name"), name);

// SAFE: Hibernate with parameters
session.createQuery("from User where name = :n").setParameter("n", name);

// SAFE: MyBatis #{} is a bound parameter
// <select id="byName" resultType="User">SELECT * FROM users WHERE name = #{name}</select>
```

### Flag These

```java
// String concatenation or formatting into SQL
stmt.executeQuery("SELECT * FROM users WHERE name = '" + name + "'");             // FLAG
conn.prepareStatement("SELECT * FROM users WHERE name = '" + name + "'");        // FLAG: prepared in name only
jdbcTemplate.queryForList(String.format("SELECT * FROM t WHERE c = '%s'", c));  // FLAG

// JPA / Hibernate
em.createQuery("SELECT u FROM User u WHERE u.name = '" + name + "'");            // FLAG (HQL/JPQL injection)
em.createNativeQuery("SELECT * FROM users WHERE id = " + id);                    // FLAG
session.createSQLQuery("... " + input);                                          // FLAG

// Dynamic ORDER BY / column / table names cannot be bound
"SELECT * FROM users ORDER BY " + sortColumn                                     // FLAG unless sortColumn is checked against an allow-list

// LIKE patterns still need binding
"... WHERE name LIKE '%" + term + "%'"                                          // FLAG
```

```xml
<!-- MyBatis: ${} is textual substitution -->
<select id="byName" resultType="User">
  SELECT * FROM users WHERE name = '${name}'        <!-- FLAG -->
</select>

<select id="sorted" resultType="User">
  SELECT * FROM users ORDER BY ${column}            <!-- FLAG unless the value is allow-listed in Java -->
</select>
```

`${}` with a constant or an enum-validated value is not a finding. Trace where the value comes from. `#{}` can never be used for identifiers, which is why `${}` appears in ORDER BY; verify the allow-list exists.

---

## Template Injection and Output Escaping

### Thymeleaf

```html
<!-- SAFE: th:text escapes HTML -->
<p th:text="${user.name}">name</p>
<p>[[${user.name}]]</p>

<!-- FLAG: th:utext / [(...)] output unescaped HTML -->
<p th:utext="${comment}">comment</p>
<p>[(${comment})]</p>
```

```java
// FLAG: user input inside a view name or fragment selector is evaluated as an expression
return "user/" + request.getParameter("section");
return "fragments :: " + userInput;
```

```html
<!-- FLAG: preprocessing ${...} within __...__ evaluates attacker data as an expression -->
<div th:text="${__${param.expr}__}"></div>
```

### JSP / JSF

```jsp
<%-- FLAG --%>
<%= userInput %>
<c:out value="${userInput}" escapeXml="false" />
```

```xml
<!-- JSF: FLAG escape="false" on output components showing user data -->
<h:outputText value="#{bean.comment}" escape="false" />
```

### Server-side template engines used with strings

```java
// FLAG: template source built from user input (Velocity, FreeMarker, Pebble)
Velocity.evaluate(ctx, writer, "tag", userInput);
new Template("t", new StringReader(userInput), cfg);
```

---

## Expression Language Injection (SpEL, OGNL, EL)

```java
// SpEL
ExpressionParser parser = new SpelExpressionParser();
parser.parseExpression(userInput).getValue();                      // FLAG: Critical, arbitrary code execution
parser.parseExpression(userInput).getValue(new StandardEvaluationContext());  // FLAG: full type access

// SAFE-ish: restricted context, no type references or method calls from input
SimpleEvaluationContext ctx = SimpleEvaluationContext.forReadOnlyDataBinding().build();
parser.parseExpression(userInput).getValue(ctx, root);             // CHECK: still limits damage, not zero risk

// Spring annotations that take SpEL: constants are fine
@PreAuthorize("hasRole('ADMIN')")                                  // SAFE: constant
@Value("#{systemProperties['user.home']}")                         // SAFE: constant

// Spring Data / Cloud: expressions built from request data
@Query("... #{#entityName} ...")                                   // SAFE: framework placeholder
@Query("... ?#{[0]} ...")                                          // CHECK: SpEL inside queries

// OGNL (Struts) and MVEL
Ognl.getValue(userInput, ctx, root);                               // FLAG
MVEL.eval(userInput);                                              // FLAG

// Bean Validation messages: interpolation of user data into a constraint message
context.buildConstraintViolationWithTemplate("bad value: " + input).addConstraintViolation();  // FLAG: EL injection
```

---

## Deserialization

### Flag These

```java
// Java native serialization of untrusted bytes
ObjectInputStream in = new ObjectInputStream(request.getInputStream());
Object o = in.readObject();                                        // FLAG: Critical (gadget chains)

// Any of these on request data, queue messages, cookies, cache entries an attacker can write
new ObjectInputStream(new ByteArrayInputStream(Base64.getDecoder().decode(cookie)));  // FLAG
SerializationUtils.deserialize(bytes);                             // FLAG (Apache Commons Lang / Spring)

// XMLDecoder
new XMLDecoder(inputStream).readObject();                          // FLAG: arbitrary method invocation

// XStream without an allow-list
XStream xs = new XStream();
xs.fromXML(userXml);                                               // FLAG on old versions; CHECK allowTypes(...) on new ones

// Jackson polymorphic typing
mapper.enableDefaultTyping();                                      // FLAG
mapper.activateDefaultTyping(LaissezFaireSubTypeValidator.instance);  // FLAG: permits any class
@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)                         // FLAG when applied to Object / interface fields filled from input
@JsonTypeInfo(use = JsonTypeInfo.Id.MINIMAL_CLASS)                 // FLAG: same risk

// SnakeYAML
new Yaml().load(userYaml);                                         // FLAG on SnakeYAML < 2.0: constructs arbitrary types
new Yaml(new Constructor(Object.class)).load(userYaml);            // FLAG

// Other binary formats with type information
Hessian, Kryo with registrationRequired(false), JBoss Marshalling  // FLAG when input is untrusted
```

### Safe Patterns

```java
// SAFE: serialization filter (JEP 290) restricting accepted classes
ObjectInputFilter f = ObjectInputFilter.Config.createFilter("com.example.dto.*;!*");
in.setObjectInputFilter(f);

// SAFE: plain data binding into a concrete class
mapper.readValue(json, CreateOrder.class);

// SAFE: SnakeYAML SafeConstructor, or SnakeYAML 2.x defaults
new Yaml(new SafeConstructor(new LoaderOptions())).load(text);

// SAFE: Jackson with a restrictive PolymorphicTypeValidator
BasicPolymorphicTypeValidator.builder().allowIfSubType("com.example.dto.").build();
```

Deserializing data the server itself wrote to a store only the server can write is not attacker-controlled. Report only when the bytes can come from a request, an uploaded file, a shared queue/cache, or a cookie.

---

## XML External Entities (XXE)

JAXP parsers allow DTDs and external entities by default in many versions. A parser handling untrusted XML needs explicit hardening.

### Flag These

```java
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
DocumentBuilder db = dbf.newDocumentBuilder();
db.parse(request.getInputStream());                                // FLAG: no secure features set

SAXParserFactory.newInstance().newSAXParser().parse(in, handler);  // FLAG: default settings
XMLInputFactory.newInstance().createXMLStreamReader(in);           // FLAG: external entities not disabled
TransformerFactory.newInstance().newTransformer(new StreamSource(in));   // FLAG: XSLT / external DTD
new SAXBuilder().build(in);                                        // FLAG (JDOM, older defaults)
unmarshaller.unmarshal(request.getInputStream());                  // FLAG (JAXB over a default parser)
SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI).newSchema(new StreamSource(in));  // FLAG without hardening
```

### Safe Patterns

```java
// SAFE: forbid DOCTYPE entirely (preferred)
DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
dbf.setXIncludeAware(false);
dbf.setExpandEntityReferences(false);

// SAFE: if DOCTYPE must stay, turn off external entities
dbf.setFeature("http://xml.org/sax/features/external-general-entities", false);
dbf.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
dbf.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);

// SAFE: StAX
xif.setProperty(XMLInputFactory.SUPPORT_DTD, false);
xif.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

// SAFE: Transformer / SchemaFactory
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

XML coming only from the application's own resources (classpath files, server-controlled config) is not a finding.

---

## Command Injection

```java
// FLAG: shell string built from input
Runtime.getRuntime().exec("ping " + host);                         // FLAG (tokenized, but args can be injected)
Runtime.getRuntime().exec(new String[]{"sh", "-c", "ping " + host});  // FLAG: Critical
new ProcessBuilder("sh", "-c", cmd + userInput).start();           // FLAG
new ProcessBuilder("cmd.exe", "/c", "dir " + userInput).start();   // FLAG
```

```java
// SAFE: fixed executable, user data only as discrete arguments, validated
new ProcessBuilder("/usr/bin/convert", "-resize", "100x100", inputPath, outputPath).start();

// CHECK: option injection - a user value starting with "-" is read as a flag
new ProcessBuilder("git", "clone", userUrl).start();               // CHECK: "--upload-pack=..." style arguments; add "--" and validate
```

An argument array without a shell blocks the classic `;` and `&&` tricks but not argument injection into the called program. Verify allow-listing and `--` separators when the target tool has dangerous options.

---

## Path Traversal and File Handling

### Flag These

```java
new File(baseDir, request.getParameter("name"));                   // FLAG: "../" escapes baseDir
Paths.get("/data/uploads/" + filename);                            // FLAG
Files.readAllBytes(Path.of(userPath));                             // FLAG
new FileInputStream(request.getParameter("file"));                 // FLAG
resource = new ClassPathResource(userPath);                        // FLAG: reads any classpath file
ResponseEntity.ok(new FileSystemResource(base + name));            // FLAG

// Archive extraction (Zip Slip)
File out = new File(destDir, entry.getName());                     // FLAG: entry name "../../x" writes outside destDir
Files.copy(zis, out.toPath());

// Upload filename trusted
file.transferTo(new File(uploadDir + file.getOriginalFilename())); // FLAG: client-supplied name and extension
```

### Safe Patterns

```java
// SAFE: normalize, then verify containment
Path base = Path.of("/data/uploads").toRealPath();
Path target = base.resolve(name).normalize();
if (!target.startsWith(base)) throw new SecurityException("bad path");

// SAFE: generated server-side name, original name kept only as metadata
String stored = UUID.randomUUID() + ".bin";

// SAFE: Zip entry check before write
if (!out.toPath().normalize().startsWith(destDir.toPath().normalize())) throw new IOException("zip slip");
```

`getCanonicalPath()` followed by a `startsWith` check on the string must include a trailing separator; otherwise `/data/uploads-evil` passes a check against `/data/uploads`.

---

## SSRF

### Flag These

```java
new URL(request.getParameter("url")).openStream();                 // FLAG
restTemplate.getForObject(userUrl, String.class);                  // FLAG
webClient.get().uri(userUrl).retrieve();                           // FLAG
HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create(userUrl)).build(), ...);  // FLAG
Jsoup.connect(userUrl).get();                                      // FLAG
ImageIO.read(new URL(userUrl));                                    // FLAG
```

### Safe Patterns

```java
// SAFE: fixed host, user value only in a path segment that is validated
restTemplate.getForObject(apiBase + "/items/{id}", Item.class, id);   // apiBase is configuration

// SAFE: allow-list of hosts, resolved address checked against private ranges, redirects not followed
URI u = URI.create(userUrl);
if (!ALLOWED_HOSTS.contains(u.getHost())) throw new IllegalArgumentException();
```

A string-prefix check on the URL (`startsWith("https://trusted.com")`) is not a defence: `https://trusted.com.evil.net` and `https://trusted.com@evil.net` pass it. Also consider DNS rebinding when only the hostname is validated.

---

## JNDI and Log4Shell-Style Lookups

```java
// FLAG: JNDI lookup name influenced by input
new InitialContext().lookup(request.getParameter("res"));          // FLAG: Critical (remote class loading on old JDKs, gadgets otherwise)
ctx.lookup(userSuppliedName);                                      // FLAG
jdbc:... connection string built from input with allowed drivers   // FLAG: JDBC URL attacks (H2 INIT, PostgreSQL socketFactory)

// RMI / JMX
Naming.lookup(userUrl);                                            // FLAG
JMXConnectorFactory.connect(new JMXServiceURL(userUrl));           // FLAG
```

```java
// Log4j 2 before 2.17.1: message lookups evaluated ${jndi:...} in logged user data
logger.info("Login failed for " + username);                       // FLAG on vulnerable versions, if the version is verifiable from the build file
```

Check `pom.xml` / `build.gradle` for `log4j-core` below 2.17.1 (and for the original lookup property overrides). On fixed versions, logging user data is not a finding for injection, but check for log forging (CR/LF in log lines).

---

## Cryptography and Randomness

### Flag These

```java
// Weak hashes for passwords or integrity
MessageDigest.getInstance("MD5");                                  // FLAG for passwords/signatures
MessageDigest.getInstance("SHA-1");                                // FLAG for passwords/signatures
DigestUtils.md5Hex(password);                                      // FLAG
DigestUtils.sha256Hex(password);                                   // FLAG: fast hash, no salt, wrong tool for passwords

// Weak ciphers and modes
Cipher.getInstance("DES");                                         // FLAG
Cipher.getInstance("AES");                                         // FLAG: defaults to ECB
Cipher.getInstance("AES/ECB/PKCS5Padding");                        // FLAG
Cipher.getInstance("AES/CBC/PKCS5Padding");                        // CHECK: needs a MAC; prefer AES/GCM
new IvParameterSpec("0000000000000000".getBytes());                // FLAG: static IV
new GCMParameterSpec(128, fixedNonce);                             // FLAG: nonce reuse with the same key

// Predictable randomness for security values
new Random().nextInt();                                            // FLAG when used for tokens, reset codes, session ids
Math.random();                                                     // FLAG: same
new Random(System.currentTimeMillis());                            // FLAG: guessable seed

// TLS validation turned off
HttpsURLConnection.setDefaultHostnameVerifier((h, s) -> true);     // FLAG
new TrustManager[]{ new X509TrustManager() { ... checkServerTrusted() {} } };  // FLAG: accepts any certificate
SSLContext.getInstance("SSL");                                     // CHECK: prefer "TLS"
```

### Safe Patterns

```java
// SAFE
SecureRandom rnd = new SecureRandom();
Cipher.getInstance("AES/GCM/NoPadding");                           // random 12-byte nonce per message
Argon2PasswordEncoder / BCryptPasswordEncoder / SCryptPasswordEncoder
MessageDigest.getInstance("SHA-256");                              // for non-password integrity checks
MessageDigest.isEqual(a, b);                                       // constant-time comparison
```

`new Random()` for shuffling a UI list, jitter, or test data is not a finding. Flag it only when the value protects something: a token, key, password reset code, or CSRF value.

---

## Common Mistakes

### Authorization

```java
// VULNERABLE: trusting identifiers from the request for who the user is
Long userId = Long.valueOf(request.getParameter("userId"));        // FLAG: use the authenticated principal instead
accountService.transfer(userId, to, amount);

// SAFE: identity from the security context
Long userId = ((AppUser) SecurityContextHolder.getContext().getAuthentication().getPrincipal()).getId();
```

### Race Conditions

```java
// VULNERABLE: check-then-act
if (account.getBalance() >= amount) {
    account.setBalance(account.getBalance() - amount);             // another request can interleave
}

// SAFE: atomic update or optimistic locking (@Version)
@Modifying
@Query("UPDATE Account a SET a.balance = a.balance - :amt WHERE a.id = :id AND a.balance >= :amt")
int debit(@Param("id") Long id, @Param("amt") BigDecimal amt);
```

### Error Handling

- Returning `e.getMessage()` or a stack trace in the HTTP response: CHECK (information disclosure; `server.error.include-stacktrace=always` is a finding).
- Swallowing `AccessDeniedException` and continuing: FLAG.
- `DEBUG`-level logging of request bodies containing passwords or tokens: CHECK.

### Dependency Notes

Do not run dependency scanners. Do read build files: known-vulnerable versions of Log4j, Spring Framework (Spring4Shell on JDK 9+ with WAR deployment), Jackson-databind, SnakeYAML, Commons Text (`StringSubstitutor` with interpolation on input), and Struts are worth a "needs verification" note.

---

## Grep Patterns

```bash
# SQL injection
grep -rnE "(createQuery|createNativeQuery|createSQLQuery|executeQuery|executeUpdate|prepareStatement|queryForList|query)\(.*\+" --include="*.java"
grep -rn "\${" --include="*Mapper.xml" --include="*.xml"

# Deserialization
grep -rnE "ObjectInputStream|readObject\(|XMLDecoder|enableDefaultTyping|activateDefaultTyping|new Yaml\(|XStream|SerializationUtils\.deserialize" --include="*.java"
grep -rn "JsonTypeInfo.Id.CLASS\|JsonTypeInfo.Id.MINIMAL_CLASS" --include="*.java"

# XXE
grep -rnE "DocumentBuilderFactory|SAXParserFactory|XMLInputFactory|TransformerFactory|SAXBuilder|SchemaFactory" --include="*.java"

# Command execution
grep -rnE "Runtime\.getRuntime\(\)\.exec|new ProcessBuilder" --include="*.java"

# Expression / template injection
grep -rnE "parseExpression|SpelExpressionParser|Ognl\.getValue|MVEL\.eval|Velocity\.evaluate|th:utext|\[\(\$\{|escapeXml=\"false\"" --include="*.java" --include="*.html" --include="*.jsp" --include="*.xhtml"

# JNDI / SSRF
grep -rnE "InitialContext|\.lookup\(|Naming\.lookup|new URL\(|openStream\(\)|RestTemplate|WebClient|Jsoup\.connect" --include="*.java"

# Path traversal
grep -rnE "new File\(|Paths\.get\(|Path\.of\(|FileInputStream|ClassPathResource|getOriginalFilename|ZipEntry|getNextEntry" --include="*.java"

# Weak crypto and randomness
grep -rnE "MessageDigest\.getInstance\(\"(MD5|SHA-?1)\"|Cipher\.getInstance\(\"(DES|AES|AES/ECB[^\"]*)\"|new Random\(|Math\.random|NoOpPasswordEncoder|setDefaultHostnameVerifier|X509TrustManager" --include="*.java"

# Spring configuration
grep -rnE "csrf\(.*disable|csrf\(\)\.disable|permitAll\(\)|management\.endpoints\.web\.exposure\.include|include-stacktrace|allowedOrigins\(\"\*\"\)" --include="*.java" --include="*.properties" --include="*.yml" --include="*.yaml"

# Mass assignment
grep -rnE "@RequestBody [A-Z][A-Za-z]*(Entity)? [a-z]+|@ModelAttribute" --include="*.java"
```

---

## References

- OWASP Deserialization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
- OWASP XML External Entity Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html
- OWASP SQL Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP OS Command Injection Defense Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- OWASP Input Validation Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- OWASP Server-Side Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP Cross-Site Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- OWASP Cross Site Scripting Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- OWASP Java Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Java_Security_Cheat_Sheet.html
- OWASP Mass Assignment Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- OWASP Cryptographic Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html
- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP File Upload Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP Unvalidated Redirects and Forwards Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html
- Spring Security reference: https://docs.spring.io/spring-security/reference/index.html
- Spring Boot Actuator endpoints: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- MyBatis mapper XML (parameters, `#{}` vs `${}`): https://mybatis.org/mybatis-3/sqlmap-xml.html
