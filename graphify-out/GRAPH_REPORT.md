# Graph Report - zero1code-skills  (2026-12-30)

## Corpus Check
- 128 files · ~254,776 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 15 file(s) not represented in the graph (top: (none) 13, .sig 1, .0 1)

## Summary
- 3558 nodes · 6048 edges · 182 communities (144 shown, 38 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 120 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b23f175a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- pptx/scripts/helpers.py
- make_form.py
- revisions.py
- pptx_slides.py
- C# / .NET Security Patterns
- C# / .NET Security Patterns
- docx/scripts/helpers.py
- Java Security Patterns
- Java Security Patterns
- steps
- pdftool.py
- skill_tool.py
- ABAP Security Patterns
- ABAP Security Patterns
- Job
- Tracker
- Guida a zero1code
- re
- Security Misconfiguration Reference
- cmd_fill
- Insecure Deserialization Reference
- PdfTests
- set_text
- Docker Security Reference
- sync-skills.mjs
- Supply Chain Security Reference
- add_table
- die
- load
- xlsx/scripts/helpers.py
- Go Security Patterns
- Go Security Patterns
- JavaScript/TypeScript Security Patterns
- Data Protection Reference
- API Security Reference
- Error Handling Security Reference
- replace_text
- add_slide
- comments.py
- Kubernetes Security Patterns
- Guida a zero1work
- Terraform / IaC Security Patterns
- Kubernetes Security Patterns
- Terraform / IaC Security Patterns
- sync-skills.test.mjs
- Authentication Security Reference
- pdf/scripts/describe.py
- build-index.mjs
- updates
- check.yml
- run
- PptxScripts
- run
- check-upstream.mjs
- Server-Side Request Forgery (SSRF) Prevention Reference
- SkillTool
- Novità di zero1code
- Librerie e cartelle
- zipfile
- run
- zero1code-skills
- Authorization Security Reference
- Cryptographic Security Reference
- Cross-Site Scripting (XSS) Prevention Reference
- Novità di zero1work
- What You Must Do When Invoked
- sys
- File Security Reference
- Security Logging Reference
- Modern Threats Reference
- zero1work-guida/SKILL.md
- xlsx/scripts/describe.py
- PHP Security Patterns
- PHP Security Patterns
- Python Security Patterns
- zero1code-guida/SKILL.md
- build-index.test.mjs
- pptx/scripts/describe.py
- docx/scripts/render.py
- Business Logic Security Reference
- Security Review Skill
- Cross-Site Request Forgery (CSRF) Prevention Reference
- pptx_theme.py
- element
- pkg.py
- Injection Prevention Reference
- sign-index.mjs
- add_field
- overlay_spec
- excel.ps1
- make_pdf.py
- XlsxScripts
- add_bar_chart
- DocxSecondReview
- replace_text.py
- examine
- DocxFourthReview
- paint_text
- add_chart
- style
- inline
- main
- Block
- refs.py
- Fogli Excel
- DocxDesign
- DocxReview
- para
- 2. New document
- render
- PDF files with pypdf, pdfplumber and reportlab (beta)
- Documenti Word
- content_size
- volatile_cells
- fingerprint
- _even_cards
- Refused
- upstream.yml
- Documenti PDF
- os
- Presentazioni PowerPoint
- readers
- Excel workbooks with openpyxl (and pandas for analysis) (beta)
- Formule robuste
- add_field
- graphify reference: extra exports and benchmark
- _line_copy
- Creating a skill
- check
- plan
- Process
- 2. New document
- Scrittura professionale in italiano
- comment.py
- PageCount
- Revisione e controllo finale
- layout
- low_contrast
- content_changes
- track.py
- Scalette per scopo
- Editing an existing workbook
- graphify reference: query, path, explain
- Controllo finale della presentazione
- data_table
- Pulizia e analisi dei dati
- number
- contrast
- graphify reference: commit hook and native CLAUDE.md integration
- Forms
- Italian cases: signatures, PEC, invoices
- OCR, hard tables, conversion to PDF
- Design choices
- _shapes
- add_table
- Grafici e spiegazione dei risultati
- _boxes
- graphify reference: add a URL and watch a folder
- graphify reference: incremental update and cluster-only
- Designed PDFs with make_pdf.py
- from_reader
- _alt_texts
- title_block
- Installare zero1work e aprirlo la prima volta
- graphify reference: GitHub clone and cross-repo merge
- graphify reference: transcribe video and audio
- runs_of
- extraction-spec.md
- kpi_row
- move_address
- ._twins
- frames_of
- invented_fonts

## God Nodes (most connected - your core abstractions)
1. `PdfTests` - 124 edges
2. `run()` - 81 edges
3. `XlsxScripts` - 78 edges
4. `PptxScripts` - 73 edges
5. `run()` - 37 edges
6. `run()` - 34 edges
7. `run()` - 33 edges
8. `SkillTool` - 32 edges
9. `die()` - 30 edges
10. `plan()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `Aggiungere un riferimento a una skill di terzi` --references--> `hasScripts()`  [INFERRED]
  README.md → scripts/build-index.mjs
- `2. Build a new workbook` --references--> `add_chart()`  [INFERRED]
  skills/xlsx/SKILL.md → skills/xlsx/scripts/helpers.py
- `9. Strumenti` --references--> `add_comment()`  [INFERRED]
  skills/docx/zero1work/guida.md → skills/xlsx/scripts/comment.py
- `4. Comments and tracked changes (outputs are new files)` --references--> `replace_text()`  [INFERRED]
  skills/docx/SKILL.md → skills/docx/scripts/helpers.py
- `Duplicate, reorder, remove` --references--> `add_slide()`  [INFERRED]
  skills/pptx/references/recipes.md → skills/pptx/scripts/helpers.py

## Import Cycles
- None detected.

## Communities (182 total, 38 thin omitted)

### Community 0 - "pptx/scripts/helpers.py"
Cohesion: 0.06
Nodes (14): add_bullets(), add_picture_fit(), add_textbox(), _as_presentation(), _chart_props(), _column(), estimate_font_size(), new_deck() (+6 more)

### Community 1 - "make_form.py"
Cohesion: 0.14
Nodes (5): build(), check_keys(), contrast(), register(), Theme

### Community 2 - "revisions.py"
Cohesion: 0.06
Nodes (44): _clean_fields(), context(), keep(), reject(), revised(), walk(), _clean_part(), _code_runs() (+36 more)

### Community 3 - "pptx_slides.py"
Cohesion: 0.13
Nodes (28): _whole(), agenda(), _area(), _box(), chart_slide(), closing(), _common(), comparison() (+20 more)

### Community 4 - "C# / .NET Security Patterns"
Cohesion: 0.04
Nodes (48): Antiforgery (CSRF), ASP.NET Core: Razor, MVC and Pages, Blazor, C# / .NET Security Patterns, Command Execution, Common Mistakes, CORS, Cryptography and Randomness (+40 more)

### Community 5 - "C# / .NET Security Patterns"
Cohesion: 0.04
Nodes (48): Antiforgery (CSRF), ASP.NET Core: Razor, MVC and Pages, Blazor, C# / .NET Security Patterns, Command Execution, Common Mistakes, CORS, Cryptography and Randomness (+40 more)

### Community 6 - "docx/scripts/helpers.py"
Cohesion: 0.07
Nodes (13): a4(), add_hyperlink(), landscape(), new_document(), open_template(), page_break(), portrait(), repeat_header() (+5 more)

### Community 7 - "Java Security Patterns"
Cohesion: 0.04
Nodes (47): Authorization, Command Injection, Common Mistakes, Cryptography and Randomness, Dependency Notes, Deserialization, Error Handling, Expression Language Injection (SpEL, OGNL, EL) (+39 more)

### Community 8 - "Java Security Patterns"
Cohesion: 0.04
Nodes (47): Authorization, Command Injection, Common Mistakes, Cryptography and Randomness, Dependency Notes, Deserialization, Error Handling, Expression Language Injection (SpEL, OGNL, EL) (+39 more)

### Community 9 - "steps"
Cohesion: 0.06
Nodes (32): BLOCKED, GH_REPO, GH_TOKEN, GITHUB_TOKEN, KEYSTEP, PUSH, SKILLS_INDEX_SIGNING_KEY, SYNC (+24 more)

### Community 10 - "pdftool.py"
Cohesion: 0.06
Nodes (16): align(), baselines(), clear_errors(), cmd_diff(), find_program(), graphics(), launch_guard(), lock_down() (+8 more)

### Community 11 - "skill_tool.py"
Cohesion: 0.10
Nodes (33): active_root(), advice(), cmd_check(), cmd_new(), compose(), frontmatter(), header(), home() (+25 more)

### Community 12 - "ABAP Security Patterns"
Cohesion: 0.04
Nodes (44): ABAP Command Injection (Dynamic Code Generation), ABAP Security Patterns, Authorization check without effect, Back Doors and Obscured Code, Check Context, Check Context, Check Context, Check Context (+36 more)

### Community 13 - "ABAP Security Patterns"
Cohesion: 0.04
Nodes (44): ABAP Command Injection (Dynamic Code Generation), ABAP Security Patterns, Authorization check without effect, Back Doors and Obscured Code, Check Context, Check Context, Check Context, Check Context (+36 more)

### Community 16 - "Guida a zero1code"
Cohesion: 0.06
Nodes (32): Accesso, account e credito, Aggiornamenti, Archiviare e ripristinare una chat, Aree di lavoro, Attività di automazione, Ciclo dell'agente, Comandi principali, Conversazioni lunghe e «Compatta ora» (+24 more)

### Community 17 - "re"
Cohesion: 0.11
Nodes (17): available(), check_formula(), column_number(), fail(), _job(), low_integrity(), main(), powershell() (+9 more)

### Community 18 - "Security Misconfiguration Reference"
Cohesion: 0.05
Nodes (38): Admin/Debug Endpoints, Configuration Files to Check, Content Security Policy, Cookie Security, CORS Misconfiguration, Dangerous Patterns, Dangerous Patterns, Dangerous Patterns (+30 more)

### Community 19 - "cmd_fill"
Cohesion: 0.11
Nodes (20): appearance_text(), array(), burn_widgets(), check_allowed(), check_filled(), cmd_fill(), current_look(), field_list() (+12 more)

### Community 20 - "Insecure Deserialization Reference"
Cohesion: 0.06
Nodes (35): 1. Avoid Native Serialization, 2. Sign Serialized Data, 3. Type-Restricted Deserialization, 4. Input Validation, Dangerous Functions, Dangerous Patterns, Dangerous Patterns, Dangerous Patterns (+27 more)

### Community 22 - "set_text"
Cohesion: 0.15
Nodes (9): add_table_row(), _cannot_copy(), shapes(), delete_slide(), _forget_titles(), _local(), _set_run(), set_text() (+1 more)

### Community 23 - "Docker Security Reference"
Cohesion: 0.06
Nodes (32): Base Image Issues, Build-Time Secrets, COPY vs ADD, Docker Compose Security, Docker Security Reference, Docker Socket Access, Dockerfile Security, .dockerignore (+24 more)

### Community 24 - "sync-skills.mjs"
Cohesion: 0.12
Nodes (33): BINARY_OK, destModes(), destOf(), ext(), FONT_CREDIT, frontmatterKey(), gate(), head() (+25 more)

### Community 25 - "Supply Chain Security Reference"
Cohesion: 0.06
Nodes (32): Attack Vector, Build Pipeline Security, Common Typosquatting Patterns, Dependency Confusion, Detection, Detection Patterns, Generation, Grep Patterns for Detection (+24 more)

### Community 26 - "add_table"
Cohesion: 0.13
Nodes (20): add_table(), _borders(), callout(), _cant_split(), _cell_border(), _cell_margins(), color(), cover() (+12 more)

### Community 27 - "die"
Cohesion: 0.17
Nodes (30): build(), check_kind(), cmd_compress(), cmd_crop(), cmd_decrypt(), cmd_encrypt(), cmd_fields(), cmd_flatten() (+22 more)

### Community 28 - "load"
Cohesion: 0.13
Nodes (8): code_run(), DocxFifthReview, nested(), DocxSixthReview, load(), marker(), rewrite_zip(), whole_field()

### Community 30 - "Go Security Patterns"
Cohesion: 0.06
Nodes (30): Archives: Zip Slip, Attacker-Controlled vs Server-Controlled, Authentication and Sessions, Command Execution: os/exec, Common Mistakes, Concurrency, Races and Contexts, Cryptography and Randomness, Debug endpoints (+22 more)

### Community 31 - "Go Security Patterns"
Cohesion: 0.06
Nodes (30): Archives: Zip Slip, Attacker-Controlled vs Server-Controlled, Authentication and Sessions, Command Execution: os/exec, Common Mistakes, Concurrency, Races and Contexts, Cryptography and Randomness, Debug endpoints (+22 more)

### Community 32 - "JavaScript/TypeScript Security Patterns"
Cohesion: 0.06
Nodes (30): Always Flag, Angular, Any Type Warnings, Auto-Escaped (Do Not Flag), Auto-Escaped (Do Not Flag), Auto-Escaped (Do Not Flag), Check Context, Express / Node.js (+22 more)

### Community 33 - "Data Protection Reference"
Cohesion: 0.06
Nodes (30): 1. Data Classification, 2. Minimize Data Collection, 3. Encryption at Rest, 4. Encryption in Transit, API Response Filtering, Authentication Credentials, Cache Headers, Cache Security (+22 more)

### Community 34 - "API Security Reference"
Cohesion: 0.07
Nodes (29): API Key Security, API Security Reference, Authentication, Authorization, Batching Attack Prevention, Content-Type Validation, CORS Configuration, Disable Introspection in Production (+21 more)

### Community 35 - "Error Handling Security Reference"
Cohesion: 0.07
Nodes (29): Authentication Bypass on Error, Cleanup on Error, Dangerous Patterns, Dangerous Patterns, Differential Error Messages, Error-Based SQL Injection Indicators, Error Handling Security Reference, Exception Swallowing (+21 more)

### Community 36 - "replace_text"
Cohesion: 0.09
Nodes (15): attached(), _bound(), context(), _control_filled(), _drop_breaks(), elsewhere(), _field_content(), _first_copy() (+7 more)

### Community 37 - "add_slide"
Cohesion: 0.09
Nodes (17): add_footer(), add_slide(), _common_transition(), duplicate_slide(), _find_layout(), _inherited_props(), move_slide(), _new_slide() (+9 more)

### Community 38 - "comments.py"
Cohesion: 0.11
Nodes (12): add(), _anchor(), _comment_element(), _entry(), _extended(), store(), main(), reply() (+4 more)

### Community 39 - "Kubernetes Security Patterns"
Cohesion: 0.07
Nodes (27): Cluster-admin and wide bindings, Do Not Flag, Flag These (Critical / High), Grep Patterns, Helm charts, Host namespaces and ports, hostPath and sensitive mounts, Image references (+19 more)

### Community 40 - "Guida a zero1work"
Cohesion: 0.07
Nodes (29): Accesso e account, Aggiornamenti automatici, Allegati, Altro, Chat e conversazioni, Conferme prima delle modifiche ai file, Creare e modificare file dall'app, Errori di rete (+21 more)

### Community 41 - "Terraform / IaC Security Patterns"
Cohesion: 0.07
Nodes (27): CI running Terraform, Do Not Flag, Encryption, Flag These (Critical / High), Grep Patterns, Hardcoded credentials, IAM and Permissions, Logging and Detection (+19 more)

### Community 42 - "Kubernetes Security Patterns"
Cohesion: 0.07
Nodes (27): Cluster-admin and wide bindings, Do Not Flag, Flag These (Critical / High), Grep Patterns, Helm charts, Host namespaces and ports, hostPath and sensitive mounts, Image references (+19 more)

### Community 43 - "Terraform / IaC Security Patterns"
Cohesion: 0.07
Nodes (27): CI running Terraform, Do Not Flag, Encryption, Flag These (Critical / High), Grep Patterns, Hardcoded credentials, IAM and Permissions, Logging and Detection (+19 more)

### Community 44 - "sync-skills.test.mjs"
Cohesion: 0.11
Nodes (17): copyErrors(), str(), applyUpdates(), diffFolder(), readOwn(), safePath(), B(), EMPTY (+9 more)

### Community 45 - "Authentication Security Reference"
Cohesion: 0.07
Nodes (27): Account Lockout, Authentication Security Reference, Brute Force Protection, Concurrent Session Control, Cookie Security Attributes, Email Address Changes, Error Messages, Exponential Backoff (+19 more)

### Community 46 - "pdf/scripts/describe.py"
Cohesion: 0.10
Nodes (19): layout_defects(), libraries(), main(), sniff(), unembedded_fonts(), ask_password(), clean_forms(), cmd_text() (+11 more)

### Community 47 - "build-index.mjs"
Cohesion: 0.16
Nodes (22): byName(), check(), cmp(), external(), frontmatter(), hasScripts(), hosted(), newer() (+14 more)

### Community 48 - "updates"
Cohesion: 0.12
Nodes (15): patterns, patterns, prefix, default-days, actions, ci-python, interval, updates (+7 more)

### Community 49 - "check.yml"
Cohesion: 0.09
Nodes (22): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, check (+14 more)

### Community 50 - "run"
Cohesion: 0.14
Nodes (5): DocxScripts, changed(), symbol(), run(), texts()

### Community 51 - "PptxScripts"
Cohesion: 0.05
Nodes (5): PptxScripts, by(), remove(), refuse(), run()

### Community 53 - "check-upstream.mjs"
Cohesion: 0.14
Nodes (12): baseOf(), compareSource(), enc(), githubApi(), parentOf(), report(), short(), NEW (+4 more)

### Community 54 - "Server-Side Request Forgery (SSRF) Prevention Reference"
Cohesion: 0.07
Nodes (27): 1. Input Validation (Allowlist), 2. Block Internal Networks (Denylist), 3. Disable Redirects, 4. DNS Rebinding Protection, 5. Cloud Metadata Protection, Alternate Representations, Attack Scenarios, AWS IMDSv2 (+19 more)

### Community 56 - "Novità di zero1code"
Cohesion: 0.11
Nodes (17): 1.4.8, 1.4.9, 1.5.0, 1.5.11, 1.5.12, 1.5.13, 1.5.14, 1.5.9 (+9 more)

### Community 57 - "Librerie e cartelle"
Cohesion: 0.11
Nodes (18): Analizzare tabelle, Archivi Outlook (.pst), Creare e usare una libreria, Documenti della libreria, Documenti lunghi e riassunti, File singoli, Formati letti, Guida a zero1work: librerie, documenti e posta (+10 more)

### Community 58 - "zipfile"
Cohesion: 0.12
Nodes (18): _all_text(), check(), _contrast(), describe(), _fill_of(), gone_texts(), heading_level(), inventory() (+10 more)

### Community 60 - "zero1code-skills"
Cohesion: 0.07
Nodes (26): AGENTS.md — zero1code-skills, Firma del catalogo, Git, Per riprendere il lavoro, Skill, Aggiungere un riferimento a una skill di terzi, Aggiungere una skill nostra, Controlli (+18 more)

### Community 61 - "Authorization Security Reference"
Cohesion: 0.07
Nodes (26): 1. Deny by Default, 2. Enforce Least Privilege, 3. Validate Permissions on Every Request, Access Control Models, Attribute-Based Access Control (ABAC), Authorization Security Reference, Authorization Testing, Common Vulnerabilities (+18 more)

### Community 62 - "Cryptographic Security Reference"
Cohesion: 0.07
Nodes (26): Asymmetric Encryption, Cipher Modes, Common Vulnerabilities, Core Principles, Cryptographic Security Reference, Cryptographically Secure PRNGs (CSPRNG), ECB Mode Patterns, Encryption Algorithms (+18 more)

### Community 63 - "Cross-Site Scripting (XSS) Prevention Reference"
Cohesion: 0.07
Nodes (26): Angular, Content Security Policy (CSP), Cross-Site Scripting (XSS) Prevention Reference, CSS Context, Dangerous Sources, Django/Jinja2, DOM-based XSS Prevention, Framework-Specific Considerations (+18 more)

### Community 64 - "Novità di zero1work"
Cohesion: 0.20
Nodes (9): 0.12.0, 0.13.0, 0.14.0, 0.14.1, 1.0.1, 1.0.2, 1.1.0, 1.2.0 (+1 more)

### Community 65 - "What You Must Do When Invoked"
Cohesion: 0.08
Nodes (25): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Graphify Cloud (hosted), Honesty Rules, Interpreter guard for subcommands (+17 more)

### Community 66 - "sys"
Cohesion: 0.07
Nodes (23): main(), find_soffice(), glob_escape(), has_user_window(), is_svg(), layout_deck(), low_integrity(), main() (+15 more)

### Community 67 - "File Security Reference"
Cohesion: 0.08
Nodes (25): Archive (ZIP) Handling, Characters to Block, Dangerous File Types, Defense in Depth Approach, File Permissions, File Security Reference, File Upload Security, Filename Sanitization (+17 more)

### Community 68 - "Security Logging Reference"
Cohesion: 0.08
Nodes (25): Alert Configuration, Attack Vector, Audit Trail Requirements, Dangerous Patterns, Events That Must Be Logged, Grep Patterns for Detection, Immutable Audit Logs, Insecure Patterns (+17 more)

### Community 69 - "Modern Threats Reference"
Cohesion: 0.08
Nodes (25): Authentication, Cross-Site WebSocket Hijacking (CSWSH), Detection, DOM Clobbering, DOM Clobbering, Grep Patterns for Detection, LLM Prompt Injection, LLM Prompt Injection (+17 more)

### Community 71 - "xlsx/scripts/describe.py"
Cohesion: 0.13
Nodes (12): axis_problem(), cached_report(), chart_problems(), check(), describe(), layout_problems(), looks_like_code(), main() (+4 more)

### Community 72 - "PHP Security Patterns"
Cohesion: 0.08
Nodes (24): Attacker-Controlled vs Server-Controlled, Code and Command Execution, Common Mistakes, Comparison and Type Juggling, Configuration (php.ini), Deserialization, File Inclusion (LFI / RFI), File Uploads (+16 more)

### Community 73 - "PHP Security Patterns"
Cohesion: 0.08
Nodes (24): Attacker-Controlled vs Server-Controlled, Code and Command Execution, Common Mistakes, Comparison and Type Juggling, Configuration (php.ini), Deserialization, File Inclusion (LFI / RFI), File Uploads (+16 more)

### Community 74 - "Python Security Patterns"
Cohesion: 0.08
Nodes (24): Always Flag, Auto-Escaped (Do Not Flag), Check Context, Common Mistakes, Django, Django Security Settings, FastAPI, Flag These (+16 more)

### Community 77 - "build-index.test.mjs"
Cohesion: 0.24
Nodes (6): catalog, files, REF, skill(), withVersion(), zErrors()

### Community 78 - "pptx/scripts/describe.py"
Cohesion: 0.17
Nodes (7): chart_values(), _digest(), _number(), package_texts(), _parts(), unfilled(), _xlsx_strings()

### Community 79 - "docx/scripts/render.py"
Cohesion: 0.10
Nodes (21): _attr(), authors(), _chunks(), Fields, find_soffice(), form_fields(), has_word(), is_signed() (+13 more)

### Community 80 - "Business Logic Security Reference"
Cohesion: 0.08
Nodes (24): 1. Race Conditions, 2. Workflow Bypass, 3. Numeric Manipulation, 4. Price/Discount Manipulation, 5. Inventory/Resource Exhaustion, 6. Time-Based Attacks, 7. Parameter Tampering, Business Logic Security Reference (+16 more)

### Community 81 - "Security Review Skill"
Cohesion: 0.08
Nodes (23): 1. Detect Context, 2. Load Language Guide, 3. Load Infrastructure Guide (if applicable), 4. Research Before Flagging, 5. Verify Exploitability, 6. Report HIGH Confidence Only, Always Flag (Critical), Always Flag (High) (+15 more)

### Community 82 - "Cross-Site Request Forgery (CSRF) Prevention Reference"
Cohesion: 0.09
Nodes (22): 1. GET Requests for State Changes, 1. Synchronizer Token Pattern, 2. CORS Misconfiguration, 2. Double Submit Cookie Pattern (Stateless), 3. SameSite Cookie Attribute, 3. Token in URL, 4. Custom Request Headers, Attack Scenario (+14 more)

### Community 83 - "pptx_theme.py"
Cohesion: 0.20
Nodes (15): apply_theme(), contrast(), _csld(), _emu(), _fill(), _footers(), _layouts(), level() (+7 more)

### Community 84 - "element"
Cohesion: 0.13
Nodes (5): add_code(), run_with(), DocxThirdReview, split(), element()

### Community 85 - "pkg.py"
Cohesion: 0.10
Nodes (20): _local_css(), self_contained(), _bad_value(), _check_part(), content_types(), extras(), is_image(), _lambda_names() (+12 more)

### Community 86 - "Injection Prevention Reference"
Cohesion: 0.10
Nodes (20): Dangerous Characters, Injection Prevention Reference, Key Grep Patterns for Detection, Language-Specific Dangerous Functions, LDAP Injection, MongoDB Injection Patterns, NoSQL Injection, ORM Safety Considerations (+12 more)

### Community 87 - "sign-index.mjs"
Cohesion: 0.18
Nodes (15): checkIndex(), DEFAULT_INDEX, DEFAULT_PUBLIC, die(), ENV_KEY, fingerprint(), insideGitRepo(), pubKey() (+7 more)

### Community 88 - "add_field"
Cohesion: 0.11
Nodes (11): Changing an existing document, Native charts, Paragraphs, lists, headings, Table rows, Text, add_field(), add_image(), add_page_number_footer() (+3 more)

### Community 89 - "overlay_spec"
Cohesion: 0.40
Nodes (3): check_types(), overlay_spec(), printable()

### Community 90 - "excel.ps1"
Cohesion: 0.19
Nodes (12): Find-Narrow(), Get-Block(), Get-Cell(), Get-Charts(), Get-Com(), Get-Grid(), Get-Letters(), Get-Line() (+4 more)

### Community 92 - "make_pdf.py"
Cohesion: 0.12
Nodes (5): build(), check_printed(), front_matter(), Heading, missing_glyphs()

### Community 97 - "add_bar_chart"
Cohesion: 0.12
Nodes (11): Add a row to a table, Add a slide in the deck's own style, Change text without losing formatting, Duplicate, reorder, remove, Editing recipes, Translate, Update a native chart, add_bar_chart() (+3 more)

### Community 98 - "DocxSecondReview"
Cohesion: 0.23
Nodes (4): control(), DocxSecondReview, paragraphs(), problems()

### Community 99 - "replace_text.py"
Cohesion: 0.17
Nodes (6): glued(), main(), occurrences(), paragraphs(), replace_in_paragraph(), replace_in_runs()

### Community 100 - "examine"
Cohesion: 0.27
Nodes (8): chart_defects(), examine(), estimated_overflow(), has_alt(), inches(), is_picture(), overlaps(), text_height()

### Community 104 - "add_chart"
Cohesion: 0.18
Nodes (9): add_chart(), _contrast_on_white(), _distance(), _line(), _mix(), series_colors(), _text(), theme() (+1 more)

### Community 105 - "style"
Cohesion: 0.23
Nodes (10): _add_num(), apply_theme(), _find_style(), _font(), _new_num(), numbered(), _numbering(), _restart_num() (+2 more)

### Community 106 - "inline"
Cohesion: 0.34
Nodes (3): inline(), italian(), Writer

### Community 107 - "main"
Cohesion: 0.20
Nodes (7): _kind(), main(), not_checked(), package_problems(), part_changes(), contents(), signed()

### Community 109 - "refs.py"
Cohesion: 0.18
Nodes (7): _address(), check_new_line(), compare(), _equal(), explained(), _same(), _structured()

### Community 110 - "Fogli Excel"
Cohesion: 0.15
Nodes (12): 10. Cosa non fare, 11. Strumenti, 1. Prima di toccare i dati, 2. Struttura dei dati, 3. Pulizia dei dati, 4. Formule robuste, 5. Formati, 6. Grafici (+4 more)

### Community 113 - "para"
Cohesion: 0.20
Nodes (8): _auto_widths(), bullets(), heading(), letter(), block(), para(), _text_width_mm(), title_block()

### Community 114 - "2. New document"
Cohesion: 0.29
Nodes (6): 0. Check the tools first, 1. Decide: new document or existing one, 3. Read or edit an existing document, 4. Comments and tracked changes (outputs are new files), 5. Look at it before delivering (mandatory), Word documents (.docx) with python-docx (beta)

### Community 115 - "render"
Cohesion: 0.16
Nodes (10): Doc, draw(), one_line(), Pages, render(), cover(), first(), footer() (+2 more)

### Community 116 - "PDF files with pypdf, pdfplumber and reportlab (beta)"
Cohesion: 0.17
Nodes (11): 0. Tools, 1. Always start here, 2. Read, 3. Manipulate, 4. Forms (read `references/forms.md` before filling or creating), 5. Create (read `references/design.md`), 6. Compare two versions, 7. Italian cases (`references/italia.md`) (+3 more)

### Community 117 - "Documenti Word"
Cohesion: 0.18
Nodes (10): 1. Prima di scrivere, 2. Struttura, 3. Elenchi e tabelle, 4. Tono e registro, 5. Riassumere, 6. Revisioni e modifiche tracciate, 7. Controllo finale, 8. Cosa non fare (+2 more)

### Community 118 - "content_size"
Cohesion: 0.24
Nodes (7): _anchor(), _chart_box(), _col_pt(), content_size(), fit_to_page(), page_area(), _row_pt()

### Community 119 - "volatile_cells"
Cohesion: 0.40
Nodes (3): code_of(), scan(), volatile_cells()

### Community 120 - "fingerprint"
Cohesion: 0.14
Nodes (8): ancestors(), annotations(), field_of(), fingerprint(), page_print(), part(), paints(), settings_print()

### Community 121 - "_even_cards"
Cohesion: 0.22
Nodes (6): autofit_columns(), cell_length(), col_width(), _even_cards(), px(), shown_length()

### Community 123 - "Refused"
Cohesion: 0.40
Nodes (3): Refused, _retoken(), _tokens()

### Community 124 - "upstream.yml"
Cohesion: 0.20
Nodes (9): concurrency, cancel-in-progress, group, name, on, schedule, workflow_dispatch, permissions (+1 more)

### Community 125 - "Documenti PDF"
Cohesion: 0.20
Nodes (9): 1. Scegli la strada giusta, 2. Leggere e riassumere, 3. Creare un PDF, 4. Pagine: unire, dividere, riordinare, 5. Moduli, 6. Limiti da dire chiaramente, 7. Strumenti, 8. Controllo finale (+1 more)

### Community 126 - "os"
Cohesion: 0.10
Nodes (11): has_visible_window(), Job, powershell(), _started(), started_by_us(), sweep_leftovers(), sweep_words(), _win() (+3 more)

### Community 127 - "Presentazioni PowerPoint"
Cohesion: 0.17
Nodes (11): 10. Cosa non fare, 1. Prima di costruire, 2. Un messaggio per diapositiva, 3. Struttura per scopo, 4. Poco testo, 5. Note del relatore, 6. Tabelle, grafici, immagini, 7. Layout e tema (+3 more)

### Community 128 - "readers"
Cohesion: 0.33
Nodes (5): _evaluate(), readers(), add(), judge(), _references()

### Community 129 - "Excel workbooks with openpyxl (and pandas for analysis) (beta)"
Cohesion: 0.20
Nodes (9): 0. Check the tools, 1. The rules that matter most, 2. Build a new workbook, 3. Read and analyse, 4. Edit an existing workbook, 5. Verify before handing over (mandatory), CSV files, Excel workbooks with openpyxl (and pandas for analysis) (beta) (+1 more)

### Community 130 - "Formule robuste"
Cohesion: 0.20
Nodes (9): Casi limite, Formule robuste, Funzioni utili, Funzioni vietate (mai scriverle), Niente costanti magiche, Ricerche, Riferimenti, Tabella degli errori (+1 more)

### Community 132 - "graphify reference: extra exports and benchmark"
Cohesion: 0.22
Nodes (8): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7a - FalkorDB export (only if --falkordb or --falkordb-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 133 - "_line_copy"
Cohesion: 0.32
Nodes (4): _line_copy(), _name_target(), _resolve(), split_reference()

### Community 134 - "Creating a skill"
Cohesion: 0.22
Nodes (8): 1. Understand the task (ask, don't guess), 2. Write the description first, 3. Propose summary, author, groups and version, 4. Write the body, 5. Save it, 6. Test it with the user, Creating a skill, Improving an existing skill

### Community 135 - "check"
Cohesion: 0.28
Nodes (7): alternate_content(), check(), describe(), _inventory(), notes_text(), theme_of(), walk()

### Community 136 - "plan"
Cohesion: 0.23
Nodes (9): planner(), _filled(), first_data_line(), move(), plan(), area(), settle(), verdict() (+1 more)

### Community 137 - "Process"
Cohesion: 0.25
Nodes (7): 1. Pin the fixed point, 2. Identify the spec source, 3. Identify the standards sources, 4. Spawn both sub-agents in parallel, 5. Aggregate, Process, Why two axes

### Community 138 - "2. New document"
Cohesion: 0.12
Nodes (13): Charts, Document types, Look and document types, Tables, Themes, add_header(), bar_chart(), _chart_font() (+5 more)

### Community 139 - "Scrittura professionale in italiano"
Cohesion: 0.25
Nodes (7): Documenti tipici, Forme tipiche da controllare, Frasi, Registro e tono, Scrittura professionale in italiano, Terminologia, Traduzione

### Community 140 - "comment.py"
Cohesion: 0.16
Nodes (13): add_comment(), link(), read(), add_shape(), edit_comments(), fail(), free(), insert_legacy() (+5 more)

### Community 143 - "Revisione e controllo finale"
Cohesion: 0.29
Nodes (6): Checklist finale, Modifiche minime, Revisione e controllo finale, Revisioni tracciate, Riepilogo per chi legge una versione nuova, Tipi di revisione (chiedi o deduci quale)

### Community 144 - "layout"
Cohesion: 0.29
Nodes (9): layout(), foot(), height_of(), radio_rows(), room(), text(), widget(), bold_of() (+1 more)

### Community 145 - "low_contrast"
Cohesion: 0.25
Nodes (5): backdrop(), colour_of(), contrast(), _inside(), low_contrast()

### Community 146 - "content_changes"
Cohesion: 0.29
Nodes (3): chart_titles(), content_changes(), _meaning()

### Community 147 - "track.py"
Cohesion: 0.13
Nodes (7): child_text(), field_runs(), isolate(), run_text(), set_text(), split_run(), visible_text()

### Community 148 - "Scalette per scopo"
Cohesion: 0.29
Nodes (6): Formazione, Offerta, Report, Scalette per scopo, Stato di avanzamento, Titoli: da argomento a conclusione

### Community 149 - "Editing an existing workbook"
Cohesion: 0.29
Nodes (6): Add a row or a column, Choose the way, Editing an existing workbook, Other changes through COM, Saved values and comments, With openpyxl

### Community 150 - "graphify reference: query, path, explain"
Cohesion: 0.33
Nodes (5): For /graphify explain, For /graphify path, graphify reference: query, path, explain, Step 0 — Constrained query expansion (REQUIRED before traversal), Step 1 — Traversal

### Community 151 - "Controllo finale della presentazione"
Cohesion: 0.33
Nodes (5): Accessibilità e lingua, Contenuto, Controllo finale della presentazione, Grafica (sull'anteprima), Risposta all'utente

### Community 152 - "data_table"
Cohesion: 0.33
Nodes (3): data_table(), style_header(), write_rows()

### Community 153 - "Pulizia e analisi dei dati"
Cohesion: 0.33
Nodes (5): Analisi, Ispezione iniziale, Modelli tipici, Pulizia (colonne di appoggio o copia del foglio), Pulizia e analisi dei dati

### Community 156 - "graphify reference: commit hook and native CLAUDE.md integration"
Cohesion: 0.40
Nodes (4): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration, Source-read freshness

### Community 157 - "Forms"
Cohesion: 0.40
Nodes (4): A form without fields (scan or "printed" form), Create a fillable form, Fill an existing form, Forms

### Community 158 - "Italian cases: signatures, PEC, invoices"
Cohesion: 0.40
Nodes (4): Digitally signed PDF (PAdES), Italian cases: signatures, PEC, invoices, `.p7m` (CAdES), PEC and electronic invoices

### Community 159 - "OCR, hard tables, conversion to PDF"
Cohesion: 0.40
Nodes (4): Conversion to PDF, OCR, hard tables, conversion to PDF, Scanned PDFs, Tables without ruling lines

### Community 160 - "Design choices"
Cohesion: 0.40
Nodes (4): Design choices, One visual element per slide, serving the message, The user's template, Theme by subject

### Community 161 - "_shapes"
Cohesion: 0.17
Nodes (8): compare(), _links(), _moved(), _paragraphs(), _shape_changes(), inch(), _shapes(), text_changes()

### Community 162 - "add_table"
Cohesion: 0.24
Nodes (7): add_table(), _border(), _number_format(), _paint_negatives(), _scheme(), _solid(), style_chart()

### Community 163 - "Grafici e spiegazione dei risultati"
Cohesion: 0.40
Nodes (4): Grafici e spiegazione dei risultati, Preparazione, Quale grafico, Spiegare un grafico o una tabella

### Community 164 - "_boxes"
Cohesion: 0.25
Nodes (5): block_of(), _boxes(), _cells(), _covers(), _operands()

### Community 165 - "graphify reference: add a URL and watch a folder"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 166 - "graphify reference: incremental update and cluster-only"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

### Community 167 - "Designed PDFs with make_pdf.py"
Cohesion: 0.50
Nodes (3): Designed PDFs with make_pdf.py, Front matter, Types (`--type`, or `type:` in the front matter)

### Community 172 - "Installare zero1work e aprirlo la prima volta"
Cohesion: 0.25
Nodes (7): Aggiornare e disinstallare, Installare l'app, Installare l'estensione Office, Installare zero1work e aprirlo la prima volta, Prima apertura in Word, Excel e PowerPoint, Primo accesso, Se l'estensione non compare

### Community 175 - "runs_of"
Cohesion: 0.29
Nodes (4): _chain(), _first(), _props(), runs_of()

### Community 178 - "move_address"
Cohesion: 0.33
Nodes (4): now_at(), shown(), move_address(), _part()

## Knowledge Gaps
- **38 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run()` connect `run` to `PdfTests`, `sys`, `skipIf`, `.raw_form`, `.tool`, `.fill_both_ways`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Should `pptx/scripts/helpers.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06448202959830866 - nodes in this community are weakly interconnected._
- **Why does `PdfTests` connect `PdfTests` to `run`, `sys`, `skipIf`, `.raw_form`, `.tool`, `.fill_both_ways`, `.test_no_library_starts_a_program_planted_in_the_current_folder`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `make_form.py` be split into smaller, more focused modules?**
  _Cohesion score 0.13725490196078433 - nodes in this community are weakly interconnected._
- **Why does `PptxScripts` connect `PptxScripts` to `pptx/scripts/helpers.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Should `revisions.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05924978687127025 - nodes in this community are weakly interconnected._
- **Should `pptx_slides.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1276595744680851 - nodes in this community are weakly interconnected._