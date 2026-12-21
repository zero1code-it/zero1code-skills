# Graph Report - zero1code-skills  (2026-12-21)

## Corpus Check
- 94 files · ~132,001 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 12 file(s) not represented in the graph (top: (none) 10, .sig 1, .0 1)

## Summary
- 1872 nodes · 2332 edges · 86 communities (77 shown, 9 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 61 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bc6a44a5`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- zero1code-pptx/scripts/helpers.py
- skill_tool.py
- C# / .NET Security Patterns
- C# / .NET Security Patterns
- Java Security Patterns
- Java Security Patterns
- zero1code-docx/scripts/helpers.py
- ABAP Security Patterns
- ABAP Security Patterns
- steps
- pdftool.py
- Security Misconfiguration Reference
- Insecure Deserialization Reference
- Docker Security Reference
- Supply Chain Security Reference
- Go Security Patterns
- Guida a zero1code
- Go Security Patterns
- JavaScript/TypeScript Security Patterns
- Data Protection Reference
- API Security Reference
- Error Handling Security Reference
- Kubernetes Security Patterns
- Terraform / IaC Security Patterns
- sync-skills.mjs
- Kubernetes Security Patterns
- Terraform / IaC Security Patterns
- Authentication Security Reference
- Server-Side Request Forgery (SSRF) Prevention Reference
- zero1code-xlsx/scripts/helpers.py
- Authorization Security Reference
- Cryptographic Security Reference
- Cross-Site Scripting (XSS) Prevention Reference
- File Security Reference
- Security Logging Reference
- Modern Threats Reference
- PHP Security Patterns
- PHP Security Patterns
- Python Security Patterns
- Business Logic Security Reference
- Guida a zero1work
- Security Review Skill
- check.yml
- Cross-Site Request Forgery (CSRF) Prevention Reference
- sync-skills.test.mjs
- Injection Prevention Reference
- zero1code-docx/scripts/describe.py
- build-index.mjs
- updates
- sign-index.mjs
- test_docx.py
- test_pptx.py
- PdfTests
- check-upstream.mjs
- Fogli Excel
- SkillTool
- Novità di zero1code
- zero1code-xlsx/scripts/describe.py
- shutil
- test_xlsx.py
- zero1code-skills
- Documenti Word
- Formule robuste
- shutil
- Novità di zero1work
- Creating a skill
- subprocess
- Process
- Scrittura professionale in italiano
- Revisione e controllo finale
- zero1work-guida/SKILL.md
- Pulizia e analisi dei dati
- Italian cases: signatures, PEC, invoices
- Grafici e spiegazione dei risultati
- AGENTS.md — zero1code-skills
- zero1code-guida/SKILL.md
- zero1code-pptx/scripts/describe.py
- upstream.yml
- zero1code-docx/scripts/render.py
- Word documents (.docx) with python-docx (beta)
- argparse
- replace_text.py
- add_field
- add_table
- color

## God Nodes (most connected - your core abstractions)
1. `build()` - 19 edges
2. `secret()` - 17 edges
3. `open_pdf()` - 15 edges
4. `SkillTool` - 13 edges
5. `save()` - 13 edges
6. `PdfTests` - 11 edges
7. `die()` - 11 edges
8. `planUpdates()` - 10 edges
9. `env` - 10 edges
10. `PptxScripts` - 9 edges

## Surprising Connections (you probably didn't know these)
- `Aggiungere un riferimento a una skill di terzi` --references--> `hasScripts()`  [INFERRED]
  README.md → scripts/build-index.mjs
- `0. Check the tools` --references--> `set_notes()`  [INFERRED]
  skills/zero1code-pptx/SKILL.md → skills/zero1code-pptx/scripts/helpers.py
- `0. Check the tools` --references--> `set_title()`  [INFERRED]
  skills/zero1code-pptx/SKILL.md → skills/zero1code-pptx/scripts/helpers.py
- `0. Check the tools` --references--> `thin_borders()`  [INFERRED]
  skills/zero1code-xlsx/SKILL.md → skills/zero1code-xlsx/scripts/helpers.py
- `0. Check the tools first` --references--> `add_image()`  [INFERRED]
  skills/zero1code-docx/SKILL.md → skills/zero1code-docx/scripts/helpers.py

## Import Cycles
- None detected.

## Communities (86 total, 9 thin omitted)

### Community 0 - "zero1code-pptx/scripts/helpers.py"
Cohesion: 0.05
Nodes (25): main(), run_text(), set_text(), split_run(), Tracker, add_bar_chart(), add_bullets(), add_picture_fit() (+17 more)

### Community 1 - "skill_tool.py"
Cohesion: 0.05
Nodes (32): build(), inline(), Numbered, parse_table(), register(), 0. Check the tools first (Windows, PowerShell), 1. Always start here, 2. Read (+24 more)

### Community 2 - "C# / .NET Security Patterns"
Cohesion: 0.04
Nodes (48): Antiforgery (CSRF), ASP.NET Core: Razor, MVC and Pages, Blazor, C# / .NET Security Patterns, Command Execution, Common Mistakes, CORS, Cryptography and Randomness (+40 more)

### Community 3 - "C# / .NET Security Patterns"
Cohesion: 0.04
Nodes (48): Antiforgery (CSRF), ASP.NET Core: Razor, MVC and Pages, Blazor, C# / .NET Security Patterns, Command Execution, Common Mistakes, CORS, Cryptography and Randomness (+40 more)

### Community 4 - "Java Security Patterns"
Cohesion: 0.04
Nodes (47): Authorization, Command Injection, Common Mistakes, Cryptography and Randomness, Dependency Notes, Deserialization, Error Handling, Expression Language Injection (SpEL, OGNL, EL) (+39 more)

### Community 5 - "Java Security Patterns"
Cohesion: 0.04
Nodes (47): Authorization, Command Injection, Common Mistakes, Cryptography and Randomness, Dependency Notes, Deserialization, Error Handling, Expression Language Injection (SpEL, OGNL, EL) (+39 more)

### Community 6 - "zero1code-docx/scripts/helpers.py"
Cohesion: 0.14
Nodes (8): a4(), add_hyperlink(), landscape(), page_break(), set_base_font(), set_language(), update_fields_on_open(), 0. Check the tools first

### Community 7 - "ABAP Security Patterns"
Cohesion: 0.04
Nodes (44): ABAP Command Injection (Dynamic Code Generation), ABAP Security Patterns, Authorization check without effect, Back Doors and Obscured Code, Check Context, Check Context, Check Context, Check Context (+36 more)

### Community 8 - "ABAP Security Patterns"
Cohesion: 0.04
Nodes (44): ABAP Command Injection (Dynamic Code Generation), ABAP Security Patterns, Authorization check without effect, Back Doors and Obscured Code, Check Context, Check Context, Check Context, Check Context (+36 more)

### Community 9 - "steps"
Cohesion: 0.06
Nodes (32): BLOCKED, GH_REPO, GH_TOKEN, GITHUB_TOKEN, KEYSTEP, PUSH, SKILLS_INDEX_SIGNING_KEY, SYNC (+24 more)

### Community 10 - "pdftool.py"
Cohesion: 0.16
Nodes (29): build(), cmd_compress(), cmd_crop(), cmd_decrypt(), cmd_diff(), cmd_encrypt(), cmd_fields(), cmd_fill() (+21 more)

### Community 11 - "Security Misconfiguration Reference"
Cohesion: 0.05
Nodes (38): Admin/Debug Endpoints, Configuration Files to Check, Content Security Policy, Cookie Security, CORS Misconfiguration, Dangerous Patterns, Dangerous Patterns, Dangerous Patterns (+30 more)

### Community 12 - "Insecure Deserialization Reference"
Cohesion: 0.06
Nodes (35): 1. Avoid Native Serialization, 2. Sign Serialized Data, 3. Type-Restricted Deserialization, 4. Input Validation, Dangerous Functions, Dangerous Patterns, Dangerous Patterns, Dangerous Patterns (+27 more)

### Community 13 - "Docker Security Reference"
Cohesion: 0.06
Nodes (32): Base Image Issues, Build-Time Secrets, COPY vs ADD, Docker Compose Security, Docker Security Reference, Docker Socket Access, Dockerfile Security, .dockerignore (+24 more)

### Community 14 - "Supply Chain Security Reference"
Cohesion: 0.06
Nodes (32): Attack Vector, Build Pipeline Security, Common Typosquatting Patterns, Dependency Confusion, Detection, Detection Patterns, Generation, Grep Patterns for Detection (+24 more)

### Community 15 - "Go Security Patterns"
Cohesion: 0.06
Nodes (30): Archives: Zip Slip, Attacker-Controlled vs Server-Controlled, Authentication and Sessions, Command Execution: os/exec, Common Mistakes, Concurrency, Races and Contexts, Cryptography and Randomness, Debug endpoints (+22 more)

### Community 16 - "Guida a zero1code"
Cohesion: 0.06
Nodes (31): Accesso, account e credito, Aggiornamenti, Archiviare e ripristinare una chat, Aree di lavoro, Attività di automazione, Ciclo dell'agente, Comandi principali, Conversazioni lunghe e «Compatta ora» (+23 more)

### Community 17 - "Go Security Patterns"
Cohesion: 0.06
Nodes (30): Archives: Zip Slip, Attacker-Controlled vs Server-Controlled, Authentication and Sessions, Command Execution: os/exec, Common Mistakes, Concurrency, Races and Contexts, Cryptography and Randomness, Debug endpoints (+22 more)

### Community 18 - "JavaScript/TypeScript Security Patterns"
Cohesion: 0.06
Nodes (30): Always Flag, Angular, Any Type Warnings, Auto-Escaped (Do Not Flag), Auto-Escaped (Do Not Flag), Auto-Escaped (Do Not Flag), Check Context, Express / Node.js (+22 more)

### Community 19 - "Data Protection Reference"
Cohesion: 0.06
Nodes (30): 1. Data Classification, 2. Minimize Data Collection, 3. Encryption at Rest, 4. Encryption in Transit, API Response Filtering, Authentication Credentials, Cache Headers, Cache Security (+22 more)

### Community 20 - "API Security Reference"
Cohesion: 0.07
Nodes (29): API Key Security, API Security Reference, Authentication, Authorization, Batching Attack Prevention, Content-Type Validation, CORS Configuration, Disable Introspection in Production (+21 more)

### Community 21 - "Error Handling Security Reference"
Cohesion: 0.07
Nodes (29): Authentication Bypass on Error, Cleanup on Error, Dangerous Patterns, Dangerous Patterns, Differential Error Messages, Error-Based SQL Injection Indicators, Error Handling Security Reference, Exception Swallowing (+21 more)

### Community 22 - "Kubernetes Security Patterns"
Cohesion: 0.07
Nodes (27): Cluster-admin and wide bindings, Do Not Flag, Flag These (Critical / High), Grep Patterns, Helm charts, Host namespaces and ports, hostPath and sensitive mounts, Image references (+19 more)

### Community 23 - "Terraform / IaC Security Patterns"
Cohesion: 0.07
Nodes (27): CI running Terraform, Do Not Flag, Encryption, Flag These (Critical / High), Grep Patterns, Hardcoded credentials, IAM and Permissions, Logging and Detection (+19 more)

### Community 24 - "sync-skills.mjs"
Cohesion: 0.15
Nodes (27): BINARY_OK, destModes(), destOf(), ext(), frontmatterKey(), gate(), historyReasons(), isScript() (+19 more)

### Community 25 - "Kubernetes Security Patterns"
Cohesion: 0.07
Nodes (27): Cluster-admin and wide bindings, Do Not Flag, Flag These (Critical / High), Grep Patterns, Helm charts, Host namespaces and ports, hostPath and sensitive mounts, Image references (+19 more)

### Community 26 - "Terraform / IaC Security Patterns"
Cohesion: 0.07
Nodes (27): CI running Terraform, Do Not Flag, Encryption, Flag These (Critical / High), Grep Patterns, Hardcoded credentials, IAM and Permissions, Logging and Detection (+19 more)

### Community 27 - "Authentication Security Reference"
Cohesion: 0.07
Nodes (27): Account Lockout, Authentication Security Reference, Brute Force Protection, Concurrent Session Control, Cookie Security Attributes, Email Address Changes, Error Messages, Exponential Backoff (+19 more)

### Community 28 - "Server-Side Request Forgery (SSRF) Prevention Reference"
Cohesion: 0.07
Nodes (27): 1. Input Validation (Allowlist), 2. Block Internal Networks (Denylist), 3. Disable Redirects, 4. DNS Rebinding Protection, 5. Cloud Metadata Protection, Alternate Representations, Attack Scenarios, AWS IMDSv2 (+19 more)

### Community 29 - "zero1code-xlsx/scripts/helpers.py"
Cohesion: 0.09
Nodes (15): add_table(), autofit_columns(), fit_to_page(), mark_input(), style_header(), thin_borders(), write_rows(), 0. Check the tools (+7 more)

### Community 30 - "Authorization Security Reference"
Cohesion: 0.07
Nodes (26): 1. Deny by Default, 2. Enforce Least Privilege, 3. Validate Permissions on Every Request, Access Control Models, Attribute-Based Access Control (ABAC), Authorization Security Reference, Authorization Testing, Common Vulnerabilities (+18 more)

### Community 31 - "Cryptographic Security Reference"
Cohesion: 0.07
Nodes (26): Asymmetric Encryption, Cipher Modes, Common Vulnerabilities, Core Principles, Cryptographic Security Reference, Cryptographically Secure PRNGs (CSPRNG), ECB Mode Patterns, Encryption Algorithms (+18 more)

### Community 32 - "Cross-Site Scripting (XSS) Prevention Reference"
Cohesion: 0.07
Nodes (26): Angular, Content Security Policy (CSP), Cross-Site Scripting (XSS) Prevention Reference, CSS Context, Dangerous Sources, Django/Jinja2, DOM-based XSS Prevention, Framework-Specific Considerations (+18 more)

### Community 33 - "File Security Reference"
Cohesion: 0.08
Nodes (25): Archive (ZIP) Handling, Characters to Block, Dangerous File Types, Defense in Depth Approach, File Permissions, File Security Reference, File Upload Security, Filename Sanitization (+17 more)

### Community 34 - "Security Logging Reference"
Cohesion: 0.08
Nodes (25): Alert Configuration, Attack Vector, Audit Trail Requirements, Dangerous Patterns, Events That Must Be Logged, Grep Patterns for Detection, Immutable Audit Logs, Insecure Patterns (+17 more)

### Community 35 - "Modern Threats Reference"
Cohesion: 0.08
Nodes (25): Authentication, Cross-Site WebSocket Hijacking (CSWSH), Detection, DOM Clobbering, DOM Clobbering, Grep Patterns for Detection, LLM Prompt Injection, LLM Prompt Injection (+17 more)

### Community 36 - "PHP Security Patterns"
Cohesion: 0.08
Nodes (24): Attacker-Controlled vs Server-Controlled, Code and Command Execution, Common Mistakes, Comparison and Type Juggling, Configuration (php.ini), Deserialization, File Inclusion (LFI / RFI), File Uploads (+16 more)

### Community 37 - "PHP Security Patterns"
Cohesion: 0.08
Nodes (24): Attacker-Controlled vs Server-Controlled, Code and Command Execution, Common Mistakes, Comparison and Type Juggling, Configuration (php.ini), Deserialization, File Inclusion (LFI / RFI), File Uploads (+16 more)

### Community 38 - "Python Security Patterns"
Cohesion: 0.08
Nodes (24): Always Flag, Auto-Escaped (Do Not Flag), Check Context, Common Mistakes, Django, Django Security Settings, FastAPI, Flag These (+16 more)

### Community 39 - "Business Logic Security Reference"
Cohesion: 0.08
Nodes (24): 1. Race Conditions, 2. Workflow Bypass, 3. Numeric Manipulation, 4. Price/Discount Manipulation, 5. Inventory/Resource Exhaustion, 6. Time-Based Attacks, 7. Parameter Tampering, Business Logic Security Reference (+16 more)

### Community 40 - "Guida a zero1work"
Cohesion: 0.06
Nodes (33): Accesso e account, Aggiornamenti automatici, Allegati, Altro, Chat e conversazioni, Conferme prima delle modifiche ai file, Creare e modificare file dall'app, Creare e usare una libreria (+25 more)

### Community 41 - "Security Review Skill"
Cohesion: 0.08
Nodes (23): 1. Detect Context, 2. Load Language Guide, 3. Load Infrastructure Guide (if applicable), 4. Research Before Flagging, 5. Verify Exploitability, 6. Report HIGH Confidence Only, Always Flag (Critical), Always Flag (High) (+15 more)

### Community 42 - "check.yml"
Cohesion: 0.09
Nodes (22): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, check (+14 more)

### Community 43 - "Cross-Site Request Forgery (CSRF) Prevention Reference"
Cohesion: 0.09
Nodes (22): 1. GET Requests for State Changes, 1. Synchronizer Token Pattern, 2. CORS Misconfiguration, 2. Double Submit Cookie Pattern (Stateless), 3. SameSite Cookie Attribute, 3. Token in URL, 4. Custom Request Headers, Attack Scenario (+14 more)

### Community 44 - "sync-skills.test.mjs"
Cohesion: 0.12
Nodes (15): applyUpdates(), diffFolder(), readOwn(), safePath(), B(), EMPTY, history, m() (+7 more)

### Community 45 - "Injection Prevention Reference"
Cohesion: 0.10
Nodes (20): Dangerous Characters, Injection Prevention Reference, Key Grep Patterns for Detection, Language-Specific Dangerous Functions, LDAP Injection, MongoDB Injection Patterns, NoSQL Injection, ORM Safety Considerations (+12 more)

### Community 46 - "zero1code-docx/scripts/describe.py"
Cohesion: 0.48
Nodes (4): check(), describe(), heading_level(), main()

### Community 47 - "build-index.mjs"
Cohesion: 0.15
Nodes (19): byName(), check(), cmp(), copyErrors(), external(), frontmatter(), hasScripts(), hosted() (+11 more)

### Community 48 - "updates"
Cohesion: 0.12
Nodes (15): patterns, patterns, prefix, default-days, actions, ci-python, interval, updates (+7 more)

### Community 49 - "sign-index.mjs"
Cohesion: 0.18
Nodes (15): checkIndex(), DEFAULT_INDEX, DEFAULT_PUBLIC, die(), ENV_KEY, fingerprint(), insideGitRepo(), pubKey() (+7 more)

### Community 50 - "test_docx.py"
Cohesion: 0.18
Nodes (4): add_field(), DocxScripts, run(), texts()

### Community 52 - "PdfTests"
Cohesion: 0.22
Nodes (3): PdfTests, run(), sample()

### Community 53 - "check-upstream.mjs"
Cohesion: 0.14
Nodes (12): baseOf(), compareSource(), enc(), githubApi(), parentOf(), report(), short(), NEW (+4 more)

### Community 54 - "Fogli Excel"
Cohesion: 0.15
Nodes (12): 10. Cosa non fare, 11. Strumenti, 1. Prima di toccare i dati, 2. Struttura dei dati, 3. Pulizia dei dati, 4. Formule robuste, 5. Formati, 6. Grafici (+4 more)

### Community 56 - "Novità di zero1code"
Cohesion: 0.13
Nodes (14): 1.4.8, 1.4.9, 1.5.0, 1.5.11, 1.5.12, 1.5.13, 1.5.14, 1.5.9 (+6 more)

### Community 57 - "zero1code-xlsx/scripts/describe.py"
Cohesion: 0.35
Nodes (5): cached_report(), check(), describe(), main(), risky_parts()

### Community 58 - "shutil"
Cohesion: 0.44
Nodes (5): find_soffice(), main(), montage(), to_pdf(), to_pngs()

### Community 60 - "zero1code-skills"
Cohesion: 0.18
Nodes (10): Aggiungere un riferimento a una skill di terzi, Aggiungere una skill nostra, Controlli, Due tipi di voce, Formato di `index.json` (schema 2), Gruppi, Skill nostre (MIT, copyright zero1code), Skill predefinite dell'app (+2 more)

### Community 61 - "Documenti Word"
Cohesion: 0.18
Nodes (10): 1. Prima di scrivere, 2. Struttura, 3. Elenchi e tabelle, 4. Tono e registro, 5. Riassumere, 6. Revisioni e modifiche tracciate, 7. Controllo finale, 8. Cosa non fare (+2 more)

### Community 62 - "Formule robuste"
Cohesion: 0.20
Nodes (9): Casi limite, Formule robuste, Funzioni utili, Funzioni vietate (mai scriverle), Niente costanti magiche, Ricerche, Riferimenti, Tabella degli errori (+1 more)

### Community 63 - "shutil"
Cohesion: 0.44
Nodes (5): find_soffice(), main(), montage(), to_pdf(), to_pngs()

### Community 64 - "Novità di zero1work"
Cohesion: 0.33
Nodes (5): 0.12.0, 0.13.0, 0.14.0, 0.14.1, Novità di zero1work

### Community 65 - "Creating a skill"
Cohesion: 0.22
Nodes (8): 1. Understand the task (ask, don't guess), 2. Write the description first, 3. Propose summary, author, groups and version, 4. Write the body, 5. Save it, 6. Test it with the user, Creating a skill, Improving an existing skill

### Community 67 - "Process"
Cohesion: 0.25
Nodes (7): 1. Pin the fixed point, 2. Identify the spec source, 3. Identify the standards sources, 4. Spawn both sub-agents in parallel, 5. Aggregate, Process, Why two axes

### Community 68 - "Scrittura professionale in italiano"
Cohesion: 0.25
Nodes (7): Documenti tipici, Forme tipiche da controllare, Frasi, Registro e tono, Scrittura professionale in italiano, Terminologia, Traduzione

### Community 69 - "Revisione e controllo finale"
Cohesion: 0.29
Nodes (6): Checklist finale, Modifiche minime, Revisione e controllo finale, Revisioni tracciate, Riepilogo per chi legge una versione nuova, Tipi di revisione (chiedi o deduci quale)

### Community 71 - "Pulizia e analisi dei dati"
Cohesion: 0.33
Nodes (5): Analisi, Ispezione iniziale, Modelli tipici, Pulizia (colonne di appoggio o copia del foglio), Pulizia e analisi dei dati

### Community 72 - "Italian cases: signatures, PEC, invoices"
Cohesion: 0.40
Nodes (4): Digitally signed PDF (PAdES), Italian cases: signatures, PEC, invoices, `.p7m` (CAdES), PEC and electronic invoices

### Community 73 - "Grafici e spiegazione dei risultati"
Cohesion: 0.40
Nodes (4): Grafici e spiegazione dei risultati, Preparazione, Quale grafico, Spiegare un grafico o una tabella

### Community 74 - "AGENTS.md — zero1code-skills"
Cohesion: 0.50
Nodes (3): AGENTS.md — zero1code-skills, Git, Skill e comunicazione — NON NEGOZIABILE

### Community 77 - "zero1code-pptx/scripts/describe.py"
Cohesion: 0.32
Nodes (8): check(), describe(), estimated_overflow(), has_alt(), inches(), main(), text_of(), walk()

### Community 78 - "upstream.yml"
Cohesion: 0.20
Nodes (9): concurrency, cancel-in-progress, group, name, on, schedule, workflow_dispatch, permissions (+1 more)

### Community 79 - "zero1code-docx/scripts/render.py"
Cohesion: 0.46
Nodes (5): find_soffice(), main(), montage(), to_pdf(), to_pngs()

### Community 80 - "Word documents (.docx) with python-docx (beta)"
Cohesion: 0.18
Nodes (9): add_image(), 1. Decide: new document or existing one, 2. Build a new document, 3. Read or analyse a document, 4. Edit an existing document, 5. Comments and tracked changes, 6. Verify before handing over, Known limits (+1 more)

### Community 82 - "replace_text.py"
Cohesion: 0.38
Nodes (3): main(), paragraphs(), replace_in_paragraph()

### Community 83 - "add_field"
Cohesion: 0.29
Nodes (3): add_field(), add_page_number_footer(), add_toc()

### Community 84 - "add_table"
Cohesion: 0.33
Nodes (3): add_table(), repeat_header(), shade_cell()

## Knowledge Gaps
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `steps` to `upstream.yml`?**
  _High betweenness centrality (0.003) - this node is a cross-community bridge._
- **Should `zero1code-pptx/scripts/helpers.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05075187969924812 - nodes in this community are weakly interconnected._
- **Should `skill_tool.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0546448087431694 - nodes in this community are weakly interconnected._
- **Should `C# / .NET Security Patterns` be split into smaller, more focused modules?**
  _Cohesion score 0.04081632653061224 - nodes in this community are weakly interconnected._
- **Should `C# / .NET Security Patterns` be split into smaller, more focused modules?**
  _Cohesion score 0.04081632653061224 - nodes in this community are weakly interconnected._
- **Should `Java Security Patterns` be split into smaller, more focused modules?**
  _Cohesion score 0.041666666666666664 - nodes in this community are weakly interconnected._
- **Should `Java Security Patterns` be split into smaller, more focused modules?**
  _Cohesion score 0.041666666666666664 - nodes in this community are weakly interconnected._