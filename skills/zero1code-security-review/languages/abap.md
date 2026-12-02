<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Sources: SAP ABAP Keyword Documentation, Security Notes (help.sap.com), linked below; text written by zero1code, not copied.
This file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# ABAP Security Patterns

Scope: classic ABAP on AS ABAP (reports, classes, function modules, BSP, ICF handlers).
Every pattern below is backed by a page of the SAP ABAP Keyword Documentation (see References).
SAP's own wording is the reference: when in doubt, open the linked page.

## Detection

| Indicator | Context |
|-----------|---------|
| `REPORT`, `START-OF-SELECTION`, `PARAMETERS`, `SELECT-OPTIONS` | Executable report (input from the selection screen) |
| `CLASS ... DEFINITION`, `METHOD`, `ENDMETHOD` | ABAP Objects |
| `FUNCTION`, `ENDFUNCTION`, `FUNCTION-POOL` | Function module (check the "remote-enabled" attribute) |
| `FORM`, `PERFORM` | Subroutines |
| Handler classes registered in `SICF` that write HTML themselves | ICF handler (generates HTTP output itself) |
| `<%@page language="abap"`, `<htmlb:` | Business Server Pages (BSP) |
| `EXEC SQL`, `cl_sql_statement`, `BY DATABASE PROCEDURE` | Native SQL, ADBC, AMDP |
| `*.abap`, `*.clas.abap`, `*.prog.abap`, abapGit layout | Source files |

Where input comes from outside the program (treat as attacker-controlled until proven otherwise):
selection screen fields (`PARAMETERS`, `SELECT-OPTIONS`), dynpro fields, RFC/function module importing
parameters, HTTP request data (ICF, BSP), files read with `READ DATASET`, and database content that
users were able to write.

---

## Core idea

Most ABAP risks listed in the SAP Security Notes appear when a **full statement, a part of a
statement, or the name of an object** is built dynamically from content that comes from outside the
program, so that static checks cannot see it. The rule that SAP gives is the same everywhere: check
the input (include list, allow list), escape it where needed, and keep the dynamic part as small as
possible.

---

## SQL Injection

### Safe Patterns (Do Not Flag)

```abap
" SAFE: static ABAP SQL with host variables (@) - the value is never part of the statement text
SELECT SINGLE * FROM scarr WHERE carrid = @carrid INTO @DATA(wa).

" SAFE: dynamic WHERE, but the external value is referenced by name (host variable), not pasted in
DATA(cond) = `CARRID = @input`.
SELECT SINGLE * FROM scarr WHERE (cond) INTO @wa.

" SAFE: external value escaped and quoted with CL_ABAP_DYN_PRG=>QUOTE before it is appended
FINAL(cond) = `country = 'DE' AND name = ` &&
              cl_abap_dyn_prg=>quote( CONV scustom-name( name ) ).
SELECT * FROM scustom WHERE (cond) INTO TABLE @customers.

" SAFE: dynamic table name checked against an allowed package
dbtab = cl_abap_dyn_prg=>check_table_name_str(
          val      = to_upper( dbtab )
          packages = 'SAPBC_DATAMODEL' ).

" SAFE: ADBC with ? placeholders and SET_PARAM instead of string chaining
sql->set_param( REF #( key ) ).
```

### Flag These

```abap
" VULNERABLE: external value concatenated into a dynamic WHERE condition
DATA(cond) = `CARRID = '` && input && `'`.
SELECT SINGLE * FROM scarr WHERE (cond) INTO @wa.        " FLAG

" VULNERABLE: dynamic table name straight from input (user reads tables he may not read)
SELECT * FROM (dbtab) INTO TABLE @<itab>.                " FLAG unless dbtab is checked

" VULNERABLE: dynamic column list from input (unauthorized columns, renames, aggregates)
SELECT (column_list) FROM scustom INTO TABLE @DATA(res). " FLAG unless column_list is checked
" same advice for GROUP BY columns and for a dynamic HAVING condition

" VULNERABLE: dynamic SET expression of UPDATE from input
UPDATE scustom SET (set_expr) WHERE id = @id.            " FLAG

" VULNERABLE: fully dynamic statements (WITH, OPEN CURSOR with the whole SELECT in one token)
OPEN CURSOR @cur FOR (full_select).                       " CHECK every external part

" VULNERABLE: ADBC statement text built by chaining external input
NEW cl_sql_statement( )->execute_query(
  `SELECT * FROM sflight WHERE carrid = '` && key && `'` ).   " FLAG

" VULNERABLE: Object Services query filter built from input
query = query_manager->create_query(
  i_filter = `AIRPFROM = '` && airpfrom && `'` ).             " FLAG
```

### Check Context

- Dynamic tokens (`(tabname)`, `(columns)`, `(cond)`, `(set_expr)`): the SAP page lists table names,
  column lists, WHERE/HAVING conditions, SET expressions and fully dynamic `SELECT` as separate risks.
  Trace each token back to its source. A token built only from literals or constants is not a finding.
- For names (tables, columns) the fix is an include list check (`CL_ABAP_DYN_PRG`), not escaping.
  For values in conditions the fix is escaping/quoting, or better a host variable.
- Generic programming (a program that builds code with `GENERATE SUBROUTINE POOL` and runs SQL in it)
  is the hardest case: SAP shows the key escaped with `ESCAPE_QUOTES` and says host variables are
  preferable in real code.
- ADBC: prefer `?` and `SET_PARAM`; only if that is impossible, check/escape with `CL_ABAP_DYN_PRG`.
- AMDP (SQLScript on HANA): the ABAP side cannot check what the procedure does. `EXEC` with a merged
  input string and `APPLY_FILTER` with an unvalidated condition are the risky cases. Callers must
  validate values first (for example `CHECK_INT_VALUE`, `CHECK_COLUMN_NAME`, `QUOTE`).
  The same reasoning applies to any other language called from ABAP.

---

## Insufficient Authorization Checks

### Safe Patterns (Do Not Flag)

```abap
" SAFE: explicit check, sy-subrc is evaluated
AUTHORITY-CHECK OBJECT 'S_TCODE' ID 'TCD' FIELD 'SU01'.
IF sy-subrc <> 0.
  RAISE EXCEPTION TYPE zcx_not_authorized.
ENDIF.

" SAFE: CALL TRANSACTION with the built-in check (S_TCODE + object from SE93)
CALL TRANSACTION 'SU01' WITH AUTHORITY-CHECK.

" SAFE (explicit decision): the author states that no check is wanted
CALL TRANSACTION 'ZPUBLIC' WITHOUT AUTHORITY-CHECK.     " intentional; confirm the transaction is harmless
```

### Flag These

```abap
" VULNERABLE: AUTHORITY-CHECK without looking at sy-subrc
AUTHORITY-CHECK OBJECT 'ZOBJ' ID 'ACTVT' FIELD '03'.
SELECT * FROM zsecret INTO TABLE @DATA(rows).                 " FLAG: result of the check ignored

" VULNERABLE: obsolete form, no check at all (no WITH / WITHOUT AUTHORITY-CHECK)
CALL TRANSACTION tcode.                                       " FLAG if tcode is not harmless

" VULNERABLE: checking another user, or the current user via sy-uname
AUTHORITY-CHECK OBJECT 'ZOBJ' FOR USER request_user
  ID 'ACTVT' FIELD '03'.                                      " FLAG if the user name comes from outside
AUTHORITY-CHECK OBJECT 'ZOBJ' FOR USER sy-uname ID 'ACTVT' FIELD '03'.   " FLAG: redundant, sy-uname can be changed in the debugger

" VULNERABLE: critical statement reachable without any check
SUBMIT zhr_payroll_export AND RETURN.   " CHECK: the called program needs an authorization group (S_PROGRAM)
SELECT * FROM zsalary INTO TABLE @DATA(pay).  " CHECK: SQL reads do not check anything by themselves
```

### Check Context

- SAP's point: every place a user can reach without enough authorization and without an implicit
  check needs an explicit `AUTHORITY-CHECK` whose result is evaluated (anything other than 0 means
  not authorized). Implicit checks exist for: `CALL TRANSACTION ... WITH AUTHORITY-CHECK`,
  `LEAVE TO TRANSACTION`, `SUBMIT` (program authorization group, object `S_PROGRAM`), and the ABAP file
  interface (`S_DATASET`). Plain SQL reads have none.
- `AUTHORITY-CHECK ... FOR USER` can be abused to pass the check as a powerful user. Flag it when the
  user name is external. The function modules `AUTHORITY_CHECK` and `SU_RAUTH_CHECK_FOR_USER` carry
  the same risk.
- SAP also says the check indicator of the check must be set correctly so that all required checks
  run, and that all parts of the authorization concept (authorizations, objects, profiles) must exist.
  Both are configuration, not visible in source.

---

## Dynamic Calls

### Safe Patterns (Do Not Flag)

```abap
" SAFE: name comes from a literal, a constant or a static class attribute
CALL FUNCTION 'Z_EXPORT_ORDERS' ...
SUBMIT zorders_report AND RETURN.
CALL METHOD zcl_handler=>run.

" SAFE: dynamic name checked against an include list built from the repository
DATA include_list TYPE HASHED TABLE OF string WITH UNIQUE KEY table_line.
SELECT obj_name FROM tadir
  WHERE pgmid = 'R3TR' AND object = 'TRAN' AND devclass = 'ZALLOWED'
  INTO TABLE @include_list.
TRY.
    transaction = cl_abap_dyn_prg=>check_whitelist_tab(
                    val       = transaction
                    whitelist = include_list ).
  CATCH cx_root.            " the check method raises an exception for a name not in the list
    RETURN.
ENDTRY.
CALL TRANSACTION transaction WITH AUTHORITY-CHECK.
```

### Flag These

```abap
" VULNERABLE: the called unit is chosen by external input
SUBMIT (program_name) AND RETURN.                      " FLAG
CALL TRANSACTION tcode.                                " FLAG (and no authorization addition)
LEAVE TO TRANSACTION tcode.                            " FLAG
CALL FUNCTION func_name ... .                          " FLAG, worse with RFC (DESTINATION)
CALL METHOD (class_name)=>(method_name).               " FLAG
CREATE OBJECT obj TYPE (class_name).                   " FLAG
PERFORM (form_name) IN PROGRAM (prog_name).            " FLAG
```

### Check Context

- SAP's guidance: compare external names with an include list (`CL_ABAP_DYN_PRG` offers
  `CHECK_WHITELIST_STR` and `CHECK_WHITELIST_TAB`) and do a sufficient authorization check of the
  current user for program calls.
- On the `SUBMIT` page SAP states that a program name passed from outside is a serious risk and
  must be checked before use.
- A dynamic name that comes from a constant, a customizing table that only administrators can edit,
  or a static dispatch table in the same class is not attacker-controlled.

---

## File Access and Directory Traversal

### Safe Patterns (Do Not Flag)

```abap
" SAFE: logical file name resolved with FILE_GET_NAME (no user text in the physical path)
CALL FUNCTION 'FILE_GET_NAME'
  ...                         " logical file name in, physical name out (see SE37 for the interface)
IF sy-subrc = 0.
  OPEN DATASET lv_path FOR OUTPUT IN TEXT MODE ENCODING UTF-8.
ENDIF.

" SAFE: constant path
OPEN DATASET '/usr/sap/trans/zlog.txt' FOR APPENDING IN TEXT MODE ENCODING UTF-8.
```

### Flag These

```abap
" VULNERABLE: file name or path from input, used as is
PARAMETERS p_file TYPE string.
OPEN DATASET p_file FOR INPUT IN TEXT MODE ENCODING UTF-8.    " FLAG: ../ traversal
DELETE DATASET p_file.                                        " FLAG

" VULNERABLE: base directory + external part
lv_path = `/usr/sap/shared/` && p_name.
OPEN DATASET lv_path FOR OUTPUT IN BINARY MODE.               " FLAG: p_name = ../../etc/x
```

### Check Context

- SAP names two statements for this risk: `OPEN DATASET` and `DELETE DATASET`. The risk exists
  whenever part of a character-like physical file name comes from outside the program.
- Countermeasures documented by SAP, in the order of preference:
  1. Use logical file names only and build the physical name with the function module
     `FILE_GET_NAME`; validation is then usually not needed.
  2. Validate the physical name: your own validation or the function module `FILE_VALIDATE_NAME`
     (checks the name against a logical file name or a valid directory).
  3. Always keep the authorization check for file access alongside the name validation.
- Automatic checks: before each `OPEN DATASET` / `DELETE DATASET` the system checks the authorization
  object `S_DATASET` (program, file name, activity). Extra checks come from the `SPTH` table
  (`S_PATH`). SAP no longer recommends calling `AUTHORITY_CHECK_DATASET`.
  These checks do not replace name validation: a traversal inside an allowed prefix still works.
- `OPEN DATASET ... FILTER` is also an OS command surface, see the next section.

---

## System Command Injection

### Safe Patterns (Do Not Flag)

```abap
" SAFE: predefined logical command (SXPG framework), arguments checked, count limited
CALL FUNCTION 'SXPG_CALL_SYSTEM'
  EXPORTING
    " logical command name 'PING', parameter text built only from validated values
    " (here: a count validated to be at most 10); exact parameter names: see the
    " function module interface in SE37
  ...
```

### Flag These

```abap
" VULNERABLE: system function SYSTEM called directly with external text
CALL 'SYSTEM' ID 'COMMAND' FIELD |ping { dbserver }| ...   " FLAG (input: x; ls -l /etc)

" VULNERABLE: OPEN DATASET with FILTER and an external part
OPEN DATASET lv_file FOR INPUT IN TEXT MODE ENCODING DEFAULT
  FILTER |gzip -d { p_opt }|.                                 " FLAG

" VULNERABLE: arguments to SXPG function modules taken from input unchecked
CALL FUNCTION 'SXPG_CALL_SYSTEM' ...    " CHECK: are the parameters built from external text validated?
```

### Check Context

- SAP's recommendation: the SXPG framework is the only advised way to run OS statements on the host
  of the application server. Pass predefined logical command names, so the allowed commands are an
  include list and are independent of the operating system.
- Even with SXPG, external values passed in the parameters of the function modules must be checked.
  SAP's example also limits the number of pings (denial of service) and replaces the predefined
  logical name `PING` with a user-defined one that has an absolute path per operating system, so a
  command cannot be smuggled in through the `PATH` variable.
- Direct `CALL 'SYSTEM'` can be switched off with the profile parameter `rdisp/call_system`;
  its presence in code is a finding even if the profile blocks it today.
- Commands on the presentation server (the user's front end) need the same check of the parameters
  passed to the method or function module that runs them.

---

## ABAP Command Injection (Dynamic Code Generation)

### Safe Patterns (Do Not Flag)

```abap
" SAFE: persisted template, only placeholders replaced, each value checked for its use in the template
" (SAP: keep the dynamic part as small as possible, prefer other dynamic techniques first)
DATA(code) = lt_template.                         " static, reviewed source lines
REPLACE '<TABLE>' IN TABLE code WITH lv_checked_table.   " lv_checked_table passed CL_ABAP_DYN_PRG check
GENERATE SUBROUTINE POOL code NAME DATA(prog).
```

### Flag These

```abap
" VULNERABLE: whole program text, or large parts of it, come from outside
APPEND p_source_line TO lt_code.
GENERATE SUBROUTINE POOL lt_code NAME DATA(prog).             " FLAG: critical
INSERT REPORT p_name FROM lt_code.                            " FLAG: critical
DELETE REPORT p_name.                                          " FLAG if name is external
```

### Check Context

- SAP names `GENERATE SUBROUTINE POOL` and `INSERT REPORT` as the two main statements, `DELETE REPORT`
  belongs to the same logging scope. They turn external text into executable code.
- SAP's advice: try every other dynamic technique first; if generation cannot be avoided keep dynamic
  parts minimal, use stored templates with placeholders, and check placeholder content for the way it
  is used. Checking free program text is described as very hard, especially when the whole program is
  modifiable.
- Minimum precondition in the program: check the development authorization of the user, or check that
  the system is a development system rather than a production one.
- Detection aid: the profile parameter `abap/dyn_abap_log` logs dynamic source changes
  (table `DYNABAPHDR`, displayed with `RDYNABAP_SHOW`). SAP notes the log is only useful in
  non-development systems, since development tools use the same statements.
- These statements also appear in the "obscured code" topic below: a legitimate generator and a back
  door look alike, so read who controls the generated text.

---

## Cross Site Scripting (BSP, ICF, own HTML output)

### Scope

SAPUI5 and Web Dynpro take care of output encoding themselves; SAP says ABAP developers there are
usually not concerned with creating web pages. The risk is in code that writes HTML itself:
ICF handlers (transaction `SICF`) and Business Server Pages.

### Safe Patterns (Do Not Flag)

```abap
" Schematic ICF code: only the escape call is SAP-documented, the response API is illustrative
" SAFE: input escaped for the context it is written into (markup)
DATA(html) = |<p>{ escape( val = input format = cl_abap_format=>e_xss_ml ) }</p>|.
server->response->append_cdata( html ).

" SAFE: other contexts have their own format
DATA(js)  = escape( val = input format = cl_abap_format=>e_xss_js ).
DATA(url) = escape( val = input format = cl_abap_format=>e_xss_url ).
DATA(css) = escape( val = input format = cl_abap_format=>e_xss_css ).
```

```html
<%-- SAFE: BSP with forced encoding in the HTMLB library --%>
<htmlb:content forceEncode="ENABLED">
```

### Flag These

```abap
" VULNERABLE: ICF handler writes request data into HTML without escape
DATA(name) = server->request->get_form_field( 'name' ).
server->response->append_cdata( |<h1>Hello { name }</h1>| ).   " FLAG

" VULNERABLE: wrong context (markup escape used inside a script block)
server->response->append_cdata( |<script>var x = '{ escape( val = in format = cl_abap_format=>e_xss_ml ) }';</script>| ).  " CHECK: needs E_XSS_JS

" VULNERABLE: JavaScript built dynamically from unsafe sources
lv_js = |doIt('{ input }');|.                                  " FLAG
```

### Check Context

- The built-in function `escape` with the XSS formats is SAP's main tool: `E_XSS_ML` (markup),
  `E_XSS_JS` (JavaScript), `E_XSS_URL` (URL parts), `E_XSS_CSS` (CSS). Pick the format that
  matches the place where the value is written.
- SAP's own caveat: `escape` may not be enough in every case. An unsafe URL should also be checked
  against an include list (phishing), and JavaScript should never be generated dynamically from
  unsafe sources.
- BSP: set `forceEncode="ENABLED"` on `htmlb:content`; obsolete `design` values such as `CLASSIC` and
  `DESIGN2002` are no longer allowed.
- `CL_HTTP_UTILITY`, `CL_HTTP_SERVER` and `CL_HTTP_CLIENT` are marked obsolete by SAP for this purpose.

---

## Back Doors and Obscured Code

### Flag These

```abap
" VULNERABLE: program flow depends on the user name
IF sy-uname = 'DEVELOPER1'.
  " skip authorization / extra data access
ENDIF.                                                         " FLAG: back door

" VULNERABLE: program flow depends on system or client
IF sy-sysid = 'PRD' AND sy-mandt = '100'.                      " FLAG
IF sy-host = 'saphost01'.                                      " FLAG

" VULNERABLE: static information hidden behind dynamic programming to dodge checks
ASSIGN (lv_name_built_from_pieces) TO <fs>.                    " CHECK: why dynamic?
```

### Check Context

- SAP treats `sy-uname`, `sy-host`, `sy-sysid` and `sy-mandt` in logical expressions as a security
  risk (back doors, forgotten test code). The expected fix is to remove the code; where it cannot be
  removed the program needs a documented exemption.
- If the current user name is really needed, SAP says to read it with `GET_USER_NAME` of
  `CL_ABAP_SYST`, because `sy-uname` is easier to manipulate (for example in the debugger).
- Obscured code is any detour that hides the real purpose. SAP says it is often found when something
  that could be written statically is written with dynamic programming, and that it can usually be
  found only by code review by a second person (two-man rule). False positives of the static checks
  should be handled with exemptions, not by obscuring the code.
- BAdI `SLIN_BADI_SEC_BACKDOOR` lets a customer add more system fields to the back door check;
  use it as a hint for review, not as a finding.

---

## Cross-Client Access

### Flag These

```abap
" VULNERABLE: reading another client with a client taken from input
SELECT * FROM scustom USING CLIENT @client INTO TABLE @DATA(customers).    " FLAG if client is external

" VULNERABLE: obsolete addition that turns off implicit client handling
SELECT * FROM scustom CLIENT SPECIFIED INTO TABLE @customers.            " FLAG

" VULNERABLE: native SQL / AMDP have no implicit client handling
EXEC SQL.
  SELECT * FROM scustom WHERE mandt = :client
ENDEXEC.                                                                 " CHECK: client must be the current one
```

### Check Context

- ABAP SQL restricts access to the current client by default. SAP calls `USING` to other clients and
  `CLIENT SPECIFIED` a critical attack on data in other clients. In Native SQL and AMDP the client
  must be given explicitly, and a client other than the current one means foreign data.
- SAP allows cross-client access only in system programs in the system client. Everything else is a
  finding unless it is such a system program.

---

## Common Mistakes

### Authorization check without effect

```abap
" VULNERABLE: check is there, result is not used
AUTHORITY-CHECK OBJECT 'ZOBJ' ID 'ACTVT' FIELD '02'.
UPDATE zdata SET status = 'X' WHERE id = @id.
" SAFE
AUTHORITY-CHECK OBJECT 'ZOBJ' ID 'ACTVT' FIELD '02'.
IF sy-subrc <> 0. RETURN. ENDIF.
```

### Escaping for the wrong place

A value escaped for markup is not safe inside a script block, a URL or a CSS value. Look at where
the value ends up, then at which `escape` format was used.

### Check result not used

The `CL_ABAP_DYN_PRG` check methods return the validated value (see the SAP examples:
`transaction = cl_abap_dyn_prg=>check_whitelist_tab( ... )`) and raise an exception for a value
that is not allowed. Calling a check method and then using the original variable, or swallowing
the exception and continuing, leaves the injection open.

---

## Grep Patterns

```bash
# Dynamic SQL tokens
grep -rniE "WHERE\s*\(|FROM\s*\(|SELECT\s*\(|SET\s*\(|OPEN CURSOR .*\(" --include="*.abap"

# ADBC and Object Services
grep -rniE "cl_sql_statement|execute_query|execute_update|create_query" --include="*.abap"

# Dynamic calls
grep -rniE "SUBMIT\s*\(|CALL TRANSACTION|LEAVE TO TRANSACTION|CALL METHOD\s*\(|CREATE OBJECT .*TYPE\s*\(|PERFORM\s*\(|CALL FUNCTION\s+[a-z_]" --include="*.abap"

# Authorization
grep -rniE "AUTHORITY-CHECK|FOR USER|AUTHORITY_CHECK|SU_RAUTH_CHECK_FOR_USER|WITHOUT AUTHORITY-CHECK" --include="*.abap"

# Files and OS commands
grep -rniE "OPEN DATASET|DELETE DATASET|FILTER|CALL 'SYSTEM'|SXPG_CALL_SYSTEM|FILE_VALIDATE_NAME|FILE_GET_NAME" --include="*.abap"

# Dynamic code generation
grep -rniE "GENERATE SUBROUTINE POOL|INSERT REPORT|DELETE REPORT" --include="*.abap"

# XSS surface
grep -rniE "append_cdata|set_cdata|escape\(|e_xss_|forceEncode|cl_http_utility" --include="*.abap" --include="*.htm" --include="*.bsp"

# Back doors and cross-client
grep -rniE "sy-uname\s*(=|EQ|IN)|sy-sysid\s*(=|EQ)|sy-host\s*(=|EQ)|sy-mandt\s*(=|EQ)|CLIENT SPECIFIED|USING CLIENT" --include="*.abap"
```

---

## References

All pages are part of the SAP ABAP Keyword Documentation, release 8.16, English.
Base: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/

- Security Notes (index): https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/abenabap_security.html
- Input from outside, overview: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENDYNAMIC_PROGRAMMING_SCRTY.html
- Further security risks, overview: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENOTHER_PROGRAMMING_SCRTY.html
- SQL injections, overview: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJECTIONS_SCRTY.html
- SQL injections using dynamic tokens: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJ_DYN_TOKENS_SCRTY.html
- SQL injections using ADBC: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJ_ADBC_SCRTY.html
- SQL injections using AMDP: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJ_AMDP_SCRTY.html
- SQL injections using Object Services: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJ_OS_QUERY_SCRTY.html
- SQL injections using generic programming: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSQL_INJ_GEN_PROG_SCRTY.html
- Insufficient authorization checks: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENAUTHORITY_SCRTY.html
- AUTHORITY-CHECK: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABAPAUTHORITY-CHECK.html
- CALL TRANSACTION, authority check additions: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABAPCALL_TRANSACTION_AUTHORITY.html
- SUBMIT: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABAPSUBMIT.html
- Dynamic calls: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENDYN_CALL_SCRTY.html
- Directory traversal: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENDYN_FILE_SCRTY.html
- OPEN DATASET: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABAPOPEN_DATASET.html
- Authorization for file access (S_DATASET, SPTH): https://help.sap.com/docs/ABAP_PLATFORM_NEW/7bfe8cdcfbb040dcb6702dada8c3e2f0/dc545b5a743047b6b468bbadd0085ce2.html
- System command injections: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSYS_COMM_INJECTIONS_SCRTY.html
- ABAP command injections: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENGENERIC_PROG_SCRTY.html
- Cross site scripting: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENXSS_SCRTY.html
- String function escape (XSS formats): https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENESCAPE_FUNCTIONS.html
- escape for XSS, example: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSTRING_FUNCTION_ESC_XSS_ABEXA.html
- User-dependent program flow: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENUSER_DEPENDENT_SCRTY.html
- System-dependent program flow: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENSYSTEM_DEPENDENT_SCRTY.html
- Cross-client database access: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENCLIENT_DEPENDENT_SCRTY.html
- Obscuring ABAP source code: https://help.sap.com/doc/abapdocu_816_index_htm/8.16/en-US/ABENOBSCURE_CODE_SCRTY.html
