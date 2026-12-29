# GitHub Copilot Instructions for OTGW-firmware

<!-- AGENT-CORE START (TASK-1625: identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md; guarded by tests/test_agent_core_block.py) -->
## Core rules for every agent

This block is shared word for word by CLAUDE.md, AGENTS.md (Codex) and .github/copilot-instructions.md (Copilot). CLAUDE.md with its `.claude/rules/` files holds the full rule set; where another instruction file disagrees with it, CLAUDE.md wins. Change this block in all three files at once.

- **Lines.** `dev` is the 2.x line: ESP32-S3 only (OTGW32, and the Original OTGW with an ESP32-S3 module), async and FreeRTOS. `otgw-1.x.x` is the 1.x ESP8266 maintenance line. `release/1.x` is the 1.x release branch (formerly `main`, renamed 2026-12-29) and `release/2.x` the 2.x release branch; both are only pushed in the release flow, after Robert's go.
- **Roles.** Robert (maintainer) decides scope, priority, waivers and releases; put an open decision to him as one question with the options, their consequences and your recommendation, by Discord DM (via the coordinator), never as an interactive CLI question; without a DM channel, write it asynchronously in the session and keep working. A hard stop (release, PIC flash, push to a release branch, force-push, merging someone else's PR) needs his explicit yes for that one action, as a reply to a DM that names the action and its target; a general "go on" is no confirmation. Exception: a 2.x public beta through `/beta-release-2x` in its publish window (at most one public beta per 2 hours, always the newest build that is ready, published between 07:00 and 22:00) runs on Robert's standing permission (2026-11-14: "Ik wil dat je de release van een beta gewoon uitvoert"), invoked by the coordinator itself; a stable release (`/release-2x`, `/release`) still needs the per-action yes. Sergeant D decides SAT behaviour; our own SAT implementation with his and Robert's recorded decisions is leading, and Alex Wijn's SAT is a reference only (2026-11-21, see the SAT ground truth block). Testers give input and evidence, never decisions: their requests become tasks labelled `needs-maintainer-ok`. Inside a task the coordinator chooses the technique and reports it afterwards; scope, priority, waivers and the hard stops are asked first. The comms session (`BlueFlame Communication Officer`) is the only one that writes in public and that asks Sergeant D: it posts text the coordinator approved, adds no fact, promises nothing and decides nothing. All session roles: `docs/guides/session-roles.md`.
- **DM default.** DM is the default channel for questions to Robert. When Robert asks in the coordinator session to be asked interactively, that applies to that batch only; the coordinator stamps each answer with `date` and records "interactive, HH:MM" next to his quoted words; the default does not change.
- **Tasks.** Every change starts from a Backlog.md task. Use the `backlog` CLI for every task read and write. Never use the backlog MCP server and never edit `backlog/tasks/*.md` directly.
- **Done needs evidence.** Tick an acceptance criterion only with evidence from the session that produced it: build output, a test run, a capture, a screenshot. For a bug fix, the same reproduction fails on the old code and passes on the fix. A waiver is the maintainer's own words, quoted in the Final Summary, together with the text of the waived AC, the risk that stays and a follow-up task id or "none". Field proof instead of a bench result (Robert, 2026-12-17 and 2026-12-22) needs all three: a red/green test that proves the change, a named public beta that carries the code, and a field signal of that beta that was read back (remote telemetry or a tester's report) and is quoted in the notes. No complaint is not a signal: without one the task stays In Review (`docs/guides/agent-build-and-bench.md`, "Field proof").
- **Build ledger.** Per build one ledger, `OTGW-field-data/_builds/<build>.md` (`scripts/buildledger.py`), is the single truth: a soak, bench result, test or waiver that has no line in it is not evidence, and a different binary than the soaked one needs its own soak line or a waiver line with Robert's words verbatim.
- **Flashing and bench tests.** Only the bench-tester agent (`otgw-bench-tester`) flashes a unit, over USB or OTA, and runs bench tests. It manages every hardware unit on the laptop and chooses the tests. Other agents never flash: the developer builds, then sends the bench request (githash, absolute artifact path, behaviour to check) straight to the bench-tester with a copy to the coordinator. The bench-tester records the evidence and ticks the bench ACs; the developer pushes after its OK.
- **Firmware rules.** No ArduinoJson (ADR-146). No inbound HTTPS or WSS, and outbound TLS only on boards with PSRAM (ADR-218). On 2.x `Serial` is the USB CDC port (every env keeps `ARDUINO_USB_CDC_ON_BOOT=1`) and the PIC link is OTGWSerial on UART0: never write to UART0 (`Serial0`) outside OTGWSerial; debug output goes to telnet. PIC commands only through `addCommandToQueue()`. String literals stay in flash (`F()`, `PSTR()`, the `_P` functions). No `String` class in hot paths (ADR-180). No raw `#ifdef ESP32`/`ESP8266` outside the Platform library: use the `platformXxx()` shims and `HAS_*` flags. The web UI keeps at most the number of API calls in flight that the device reports (`rest_max_inflight`), 2 when it reports none.
- **Versions and commits.** A commit that touches `src/OTGW-firmware/**` or `src/libraries/**` bumps `_VERSION_PRERELEASE` with `bin/bump-prerelease.sh`. Every `TASK-NNN` in a commit message needs its task file staged. The git hooks in `.githooks/` enforce both (`git config core.hooksPath .githooks`).
- **Finish every lane.** Push only after the gates and announced freezes allow it, then `git fetch --prune` and bring your own tree up to date with origin. Once `git cherry origin/dev <branch>` shows your work landed, delete your lane branch locally and on the remote and remove your worktree. Touch only your own branches and worktrees: another session's local commits, dirty tree or branch go to the coordinator. Leftover directories move to `RvdB/OTGW-worktree-leftovers/`, never a blind delete. Checklist: `docs/guides/worktrees.md` (Finish a lane).
- **Gates.** `python evaluate.py --quick` shows no new FAIL. Build only through `build.bat` / `./build.sh`, never `python build.py` directly. Run the tests with `python scripts/run_tests.py`.
- **Discord.** Answer in English (in #nederlandse-ondersteuning always in Dutch, Robert 2026-11-21), answer first, with the real `<@ID>` mention. OTGW32 (OpenTherm Gateway OTGW32) may be named in public and is one of the two supported hardware configurations for firmware 2.0 (Robert, 2026-11-22 and 2026-11-27: the sales start); never state a sales date, price or shop that Robert has not given. Every SAT correction or decision by Sergeant D goes into `docs/sat/decisions/sergeant-d-corrections.md` before it is implemented.
- **Status reports.** A status message that says committed, pushed or build started quotes the output of `git rev-parse --short HEAD` (or the first line of the build log) taken after the command returned, in the same call. Never report from the plan.
<!-- AGENT-CORE END -->

## Code graph

For firmware structure use the code graph first: `python scripts/graph.py affected|explain|path|query ...`. It covers `src/` with every `.ino` file and rebuilds itself when `src/` changed (about 5 s, no tokens). It is required in three places: before you change a function (`affected <name>`, all callers go in the plan), in the second read of a diff, and for a claim of "never" or "only" together with `git grep`, because calls through macros, pointers and strings are not in it. Never call `graphify` itself.

---

## Project Overview

This is the firmware for the NodoShop OpenTherm Gateway (OTGW). It provides network connectivity (Web UI, MQTT, REST API, and TCP serial socket) for the OpenTherm Gateway hardware, with a focus on reliable Home Assistant integration. The `dev` branch is the 2.x line for the ESP32-S3 only (async and FreeRTOS); the 1.x ESP8266 firmware lives on `otgw-1.x.x`. Parts of this file below the core block were written for 1.x: where they disagree with CLAUDE.md, CLAUDE.md wins.

## ADR Workflow Reminder

**IMPORTANT:** This project maintains Architecture Decision Records (ADRs) as docs-as-code that document key architectural choices. Before making changes that affect architecture, consult the relevant ADRs:

- **Platform & Architecture:** See `docs/adr/` directory for complete ADR index
- **Key decisions documented:** ESP32-S3 platform with the Platform abstraction library, modular .ino files, HTTP-only (no HTTPS), static buffers, PROGMEM strings, WebSocket streaming (OpenTherm messages only), MQTT integration, timer-based scheduling, LittleFS persistence, hardware watchdog, PIC firmware upgrade, Arduino framework, build system, NTP/timezone, command queue, no ArduinoJson (hand-rolled JSON, ADR-146), safeboot OTA updater (ADR-191)
- **ADR Index:** `docs/adr/README.md` provides navigation and decision summaries
- **ADR Skill:** `.github/skills/adr/SKILL.md` provides comprehensive ADR creation guidance

Treat `docs/adr/README.md` as the **single source of truth** for:
- when an ADR is required
- the ADR template and naming conventions
- lifecycle, immutability, and superseding rules
- PR and code-review expectations for architectural changes

For architecturally significant changes, read the relevant ADRs before coding, follow the existing decisions, and link any applicable ADR in the PR description. Use `.github/skills/adr/SKILL.md` when you need help drafting or checking an ADR.

### ADR Hotspots

The following areas frequently look like "just a bug fix" but often cross into architecture, contracts, or NFRs. When working in these files or subsystems, explicitly ask whether an ADR is affected before coding.

- **OTA / update flow**: `OTGW-ModUpdateServer-impl.h`, `OTGW-ModUpdateServer.h`, `updateServerHtml.h`, `flash_esp.py`, `build.py`
  - Ask: does this change alter update transport, reboot verification, browser/server coordination, persistence behavior, or operator recovery workflow?
- **Settings / state model**: `OTGW-firmware.h`, `settingStuff.ino`, settings persistence helpers, boot-time settings load
  - Ask: does this change alter the configuration model, runtime state ownership, initialization ordering, or persistence format?
- **Persistence and filesystem behavior**: `LittleFS` usage, `settings.ini`, `version.hash`, streaming file serving, backup/restore during flash
  - Ask: does this change alter what survives reboot/flash, how files are written, or memory-safety patterns for file handling?
- **REST API and external contracts**: `restAPI*.ino`, JSON payload shapes, endpoint routing, HTTP status behavior
  - Ask: does this change alter an API contract, response structure, versioning behavior, or compatibility expectations?
- **MQTT and Home Assistant integration**: `MQTTstuff.ino`, topic naming, discovery payloads, source-specific topic layout
  - Ask: does this change alter published topics, retained payload structure, discovery entities, or client compatibility?
- **Network behavior and protocol choices**: HTTP/WS communication, WebSocket lifecycle, telnet diagnostics, polling/state machines
  - Ask: does this change alter transport assumptions, security model, concurrency behavior, or service coordination?
- **Build / tooling / release flow**: `build.py`, evaluation checks, artifact naming, CI/CD behavior
  - Ask: does this change alter developer workflow, build guarantees, release artifacts, or policy enforcement?
- **Memory-safety patterns tied to existing ADRs**: PROGMEM usage, static buffers, file streaming, heap protection, protocol hot paths
  - Ask: is this only an implementation cleanup, or does it change an established project-wide rule?

If the answer is unclear, stop and inspect `docs/adr/README.md` before proceeding. If a change modifies one of these project-wide behaviors, prefer documenting it with an ADR or explicitly recording why no ADR is needed.

## Technology Stack

- **Platform**: ESP32-S3 only on `dev` (OTGW32, and the Original OTGW with an ESP32-S3 module); one `esp32-combo` image picks PIC or OT-Direct at boot (ADR-127). The 1.x ESP8266 line is `otgw-1.x.x`.
- **Language**: Arduino C/C++ (.ino files, single translation unit), async and FreeRTOS
- **Platform layer**: `src/libraries/Platform/src/` (`platform.h`, `platform_esp32.h`, `boards.h` with the `HAS_*` flags)
- **Filesystem**: LittleFS, built from a minified staging copy of `src/OTGW-firmware/data/` (ADR-190)
- **Build System**: PlatformIO (ADR-083), always through `build.bat` / `./build.sh`
- **Libraries**: see `platformio.ini` and `src/libraries/`. JSON is written by hand (JsonEmit / `snprintf_P`); ArduinoJson is not allowed (ADR-146).

## Architecture

- **Main firmware**: OTGW-firmware.ino (setup and main loop)
- **Modular .ino files**: Each module handles a specific feature (MQTT, REST API, settings, etc.)
- **Communication**: Serial interface to OpenTherm Gateway PIC controller
- **Integration**: MQTT for Home Assistant Auto Discovery, REST API, TCP socket for OTmonitor

## Architecture Decision Records (ADRs)

When making decisions for refactors, feature additions, or bug fixes, always review existing ADRs first so you understand prior context and constraints. Use `docs/adr/README.md` for the canonical ADR location, template, workflow, and superseding rules; do not introduce a conflicting template here.

## Network Architecture and Security

- **Target Environment**: Local network use only (not internet-exposed)
- **HTTP Only**: The device serves HTTP only, never HTTPS
- **WebSocket Protocol**: Always uses `ws://` protocol, never `wss://`
- **TLS**: No inbound TLS. Outbound TLS client requests only on boards with PSRAM (ADR-218)
- **Reverse Proxy**: While the REST API and basic Web UI can work behind a reverse proxy with HTTPS, WebSocket-based features (live OT message log) assume plain HTTP and may not function correctly via HTTPS reverse proxy
- **Security Model**: Device should be accessed only on trusted local networks; use VPN for remote access if needed

**CRITICAL**: Never add inbound HTTPS or WSS (WebSocket Secure) protocol detection or support to this codebase. The device serves plain HTTP and WS.

## Coding Conventions

### General Guidelines

- Use Arduino conventions and the project's Platform shims (`platformXxx()`, `HAS_*` flags); no raw `#ifdef ESP32`/`ESP8266` outside the Platform library
- Follow existing code style in the repository
- Prefer bounded buffers over `String` class to reduce heap fragmentation
- Always feed the watchdog in long-running operations
- Use telnet (port 23) for debug output, NOT Serial (Serial is reserved for OTGW PIC communication)
- **Use typed internal control flow**: If a parameter selects one of a small set of internal behaviors, use an `enum class`, numeric ID, or dedicated flag instead of string tokens.
- **Do not use text as internal branch selection** unless the text is actual user/domain data. Internal discriminator strings are fragile and can hide RAM-vs-flash pointer bugs.
- **Fix layout/spacing structurally**: For Web UI rendering issues, prefer HTML/CSS structure or spacing styles over inserting ad hoc spaces into runtime-generated strings.

### Naming Conventions

- **Variables**: camelCase (e.g., `settingHostname`, `lastReset`)
- **Constants**: UPPER_CASE for defines (e.g., `ON`, `OFF`)
- **Functions**: camelCase (e.g., `startWiFi`, `readSettings`)
- **Global settings**: Prefix with `setting` (e.g., `settingMqttBroker`)

### Memory Management

- **Critical**: Avoid `String` class in performance-critical or frequently-called code
- Use `char` buffers with bounds checking for string operations
- Be mindful of heap fragmentation: the device runs for months, and the async web, MQTT and BLE stacks share one heap
- Prefer stack allocation for small, temporary buffers

#### PROGMEM Usage (CRITICAL)

**MANDATORY**: All string literals MUST use `PROGMEM` to keep them in flash memory instead of RAM.

- **Always use `F()` macro** for string literals passed to functions that support it:
  ```cpp
  DebugTln(F("Message"));           // GOOD
  httpServer.send(200, F("text/html"), content);  // GOOD
  ```

- **Always use `PSTR()` macro** for string literals with printf-style functions:
  ```cpp
  DebugTf(PSTR("Value: %d\r\n"), value);  // GOOD
  snprintf_P(buffer, size, PSTR("Format: %s"), str);  // GOOD
  ```

- **Always use `PROGMEM` keyword** for string constants and arrays:
  ```cpp
  const char myString[] PROGMEM = "Long string";  // GOOD
  const char* const table[] PROGMEM = {str1, str2};  // GOOD
  
  // BAD - wastes RAM:
  const char myString[] = "Long string";
  const char Header[] = "HTTP/1.1 303 OK\r\n...";
  ```

- **Use `_P` variants for string comparisons**:
  - Use `strcmp_P()`, `strcasecmp_P()` for comparing null-terminated strings with PROGMEM literals.
  - **CRITICAL**: Use `memcmp_P()` for comparing binary data (not `strncmp_P()` or `strstr_P()`).
  - Wrap the distinct string literal in `PSTR()`.
  - **CRITICAL**: The RAM/flash storage domain must match the helper. Never pass a `PGM_P` discriminator or flash pointer into logic that expects a RAM string.
  
  Example:
  ```cpp
  // GOOD - for null-terminated strings:
  if (strcmp_P(str, PSTR("value")) == 0) { ... }
  if (strcasecmp_P(field, PSTR("Hostname")) == 0) { ... }
  
  // GOOD - for binary data (hex files, raw buffers):
  if (memcmp_P(datamem + ptr, banner, bannerLen) == 0) { ... }
  
  // BAD - loads literal into RAM:
  if (strcmp(str, "value") == 0) { ... }
  
  // BAD - strncmp_P/strstr_P on binary data causes crashes:
  if (strncmp_P(datamem + ptr, banner, len) == 0) { ... }  // DANGEROUS!
  if (strstr_P(datamem + ptr, banner) != NULL) { ... }      // DANGEROUS!

  // BAD - using text in flash as an internal control discriminator:
  bool checkThing(PGM_P caller) {
    return strcasecmp_P(caller, PSTR("sensor")) == 0;  // FRAGILE AND EASY TO MISUSE
  }

  // GOOD - use a typed discriminator for internal behavior:
  enum class Caller : uint8_t { Sensor, Output };
  bool checkThing(Caller caller) {
    return caller == Caller::Sensor;
  }
  ```

- **Create function overloads** when existing functions don't support PROGMEM types:
  - If a function only accepts `const char*`, create an overload accepting `const __FlashStringHelper*` or `PGM_P`
  - Use `pgm_read_byte()` and related functions to read from PROGMEM
  - **Never** copy PROGMEM strings to RAM buffers just to call a function - create the overload instead
  
  Example:
  ```cpp
  // Original function
  void sendData(const char* data) { /* ... */ }
  
  // Add PROGMEM overload
  void sendData(const __FlashStringHelper* data) {
    PGM_P p = reinterpret_cast<PGM_P>(data);
    // Read from PROGMEM and process
  }
  ```

- **Refactor existing code** to use PROGMEM when you encounter RAM-based string literals
- RAM is shared by the async web server, MQTT, BLE and the FreeRTOS task stacks; heap pressure is a recurring field issue
- Every byte of string literal in RAM is a byte unavailable for runtime operations
- This is **non-negotiable** - PROGMEM usage is critical for firmware stability
- **Post-mortem rule**: If a bug involves `_P` helpers, `PGM_P`, or `__FlashStringHelper`, assume a storage-domain mismatch until proven otherwise.

#### File Serving and Streaming (CRITICAL - Prevents Memory Exhaustion)

**MANDATORY**: Never load large files entirely into RAM. Use streaming for files >2KB.

**Critical Rules**:

1. **NEVER use `File.readString()` for files >2KB**
   - `index.html` is ~11KB - loading it causes memory exhaustion
   - Each String allocation fragments the heap
   - Multiple concurrent requests can crash the device

2. **ALWAYS use streaming for unmodified files**:
   ```cpp
   // GOOD - Direct streaming (minimal memory)
   File f = LittleFS.open("/index.html", "r");
   if (!f) {
     httpServer.send(404, F("text/plain"), F("File not found"));
     return;
   }
   httpServer.streamFile(f, F("text/html; charset=UTF-8"));
   f.close();
   ```

3. **Use chunked transfer encoding for files requiring modification**:
   ```cpp
   // GOOD - Stream with line-by-line modifications
   File f = LittleFS.open("/index.html", "r");
   if (!f) {
     httpServer.send(404, F("text/plain"), F("File not found"));
     return;
   }
   
   httpServer.setContentLength(CONTENT_LENGTH_UNKNOWN);
   httpServer.send(200, F("text/html; charset=UTF-8"), F(""));
   
   while (f.available()) {
     String line = f.readStringUntil('\n');
     
     // Modify line if needed (use indexOf() before replace() for efficiency)
     if (line.indexOf(F("src=\"./index.js\"")) >= 0) {
       line.replace(F("src=\"./index.js\""), "src=\"./index.js?v=" + version);
     }
     
     httpServer.sendContent(line);
     if (f.available() || line.length() > 0) {
       httpServer.sendContent(F("\n"));
     }
   }
   httpServer.sendContent(F("")); // End chunked stream
   f.close();
   ```

4. **Eliminate code duplication with lambdas**:
   ```cpp
   // GOOD - Single handler for multiple routes
   auto sendIndex = []() {
     // Implementation here
   };
   
   httpServer.on("/", sendIndex);
   httpServer.on("/index", sendIndex);
   httpServer.on("/index.html", sendIndex);
   
   // BAD - Duplicate code for each route
   httpServer.on("/", []() { /* duplicate code */ });
   httpServer.on("/index", []() { /* duplicate code */ });
   httpServer.on("/index.html", []() { /* duplicate code */ });
   ```

5. **Cache expensive operations**:
   ```cpp
   // GOOD - Static caching for read-once data
   String getFilesystemHash() {
     static String _githash = ""; // Cached value
     
     if (_githash.length() > 0) return _githash; // Return cached
     
     // Read from file only on first call
     File f = LittleFS.open("/version.hash", "r");
     if (f && f.available()) {
       _githash = f.readStringUntil('\n');
       _githash.trim();
       f.close();
     }
     return _githash;
   }
   
   // BAD - Reading file on every call
   String getFilesystemHash() {
     File f = LittleFS.open("/version.hash", "r");
     String hash = f.readStringUntil('\n');
     f.close();
     return hash;
   }
   ```

6. **Memory impact guidelines**:
   - **<1KB files**: Can use `readString()` if absolutely necessary
   - **1-5KB files**: Use streaming if possible; `readString()` only if no alternative
   - **>5KB files**: MUST use streaming, NEVER load into memory
   - **>10KB files**: CRITICAL - Always stream, can cause crash if loaded

7. **Check for String operations that increase memory**:
   ```cpp
   // BAD - Multiple allocations and reallocations
   String html = f.readString();  // Allocation 1: 11KB
   html.replace("old", "new");    // Allocation 2: 11KB + growth
   html.replace("foo", "bar");    // Allocation 3: 11KB + growth
   httpServer.send(200, type, html); // All in memory at once
   
   // GOOD - Minimal allocations via streaming
   while (f.available()) {
     String line = f.readStringUntil('\n'); // Allocation: ~100-500 bytes
     if (line.indexOf(F("old")) >= 0) {
       line.replace(F("old"), "new");
     }
     httpServer.sendContent(line + "\n");   // Line sent and freed
   }
   ```

**Why This Matters**:
- Free heap is limited and shared by concurrent async requests
- Loading 11KB file + modifications = >22KB peak memory usage (>50% of available RAM)
- Multiple concurrent requests can easily exhaust memory
- String operations cause heap fragmentation
- Memory exhaustion leads to crashes and watchdog resets

**Reference**: See `docs/reviews/archive/2026-Q1/2026-02-01_memory-management-bug-fix/BUG_FIX_ASSESSMENT.md` for detailed analysis of a real bug caused by violating these rules.

### Binary Data Handling (CRITICAL - Prevents Exception Crashes)

**MANDATORY**: When working with binary data (hex files, raw buffers), use proper comparison functions.

- **Never use `strncmp_P()`, `strstr_P()`, or `strnlen()` on binary data**
  - These functions expect null-terminated strings and may read beyond buffer boundaries
  - Binary data from hex files does NOT have null terminators
  - This causes Exception (2) crashes when reading protected memory

- **Always use `memcmp_P()` for binary data comparison with PROGMEM**:
  ```cpp
  // CORRECT - sliding window search in binary data:
  size_t bannerLen = sizeof(banner) - 1;
  if (datasize >= bannerLen) {
      for (ptr = 0; ptr <= (datasize - bannerLen); ptr++) {
          if (memcmp_P(datamem + ptr, banner, bannerLen) == 0) {
              // Found banner in binary data
              break;
          }
      }
  }
  
  // WRONG - causes buffer overruns and crashes:
  while (ptr < datasize) {
      char *s = strstr_P(datamem + ptr, banner);  // DANGEROUS!
      if (s == nullptr) {
          ptr += strnlen(datamem + ptr, datasize - ptr) + 1;  // DANGEROUS!
      }
  }
  ```

- **Key files with binary data handling**:
  - `versionStuff.ino` - GetVersion() parses hex files
  - `src/libraries/OTGWSerial/OTGWSerial.cpp` - readHexFile() parses hex files
  - Both must use `memcmp_P()` for banner searching, not `strncmp_P()` or `strstr_P()`

- **Always add underflow protection**:
  ```cpp
  // Check buffer is large enough before loop
  if (datasize >= bannerLen) {
      for (ptr = 0; ptr <= (datasize - bannerLen); ptr++) {
          // Safe: ptr + bannerLen will never exceed datasize
      }
  }
  ```

### Security Practices

- Validate all user inputs (REST API, MQTT commands, Web UI)
- Check buffer bounds before copying data
- Sanitize URL parameters and redirects
- Never expose passwords in plain text (use masking in Web UI)
- **Use `memcmp_P()` for binary data** (see Binary Data Handling section above)

### Debug Output

- Use the Debug macros for telnet output: `DebugTln()`, `DebugTf()`, `Debugln()`, `Debugf()`
- **Never** write to Serial after OTGW initialization (Serial is for PIC communication only)
- Setup phase can use `SetupDebugTln()` family of macros
- **MANDATORY**: Always use `F()` macro for string literals: `DebugTln(F("Message"))`
- **MANDATORY**: Always use `PSTR()` macro for formatted strings: `DebugTf(PSTR("Value: %d"), val)`
- Never use plain string literals without `F()` or `PSTR()` - see Memory Management section
- **MANDATORY for operator-visible lifecycle logs**: Use `DebugT*` macros for OTA, reboot, recovery, flash, and other field-diagnostic events so timestamps are always present in telnet output.
- Use plain `Debug*` macros only when timestamp/context prefixing is intentionally unnecessary.

### Browser Compatibility (MANDATORY for Frontend Code)

**CRITICAL**: All frontend JavaScript MUST be compatible with Chrome, Firefox, and Safari (latest versions and 2 versions back).

#### Required Compatibility Checks

Before implementing or modifying frontend features, verify browser support:

1. **WebSocket API**
   - ✅ Fully supported: Chrome 16+, Firefox 11+, Safari 6+
   - Always check `readyState` before sending (OPEN = 1, CONNECTING = 0)
   - Handle connection/disconnection gracefully

2. **Fetch API**
   - ✅ Fully supported: Chrome 42+, Firefox 39+, Safari 10.1+
   - **MANDATORY**: Always include error handling with `.catch()`
   - **MANDATORY**: Check `response.ok` before processing (HTTP errors don't throw)
   - **MANDATORY**: Validate content-type before calling `response.json()`

3. **JSON APIs**
   - ✅ Fully supported: Chrome 3+, Firefox 3.5+, Safari 4+
   - **MANDATORY**: Wrap `JSON.parse()` in try-catch blocks
   - **MANDATORY**: Validate input is JSON before parsing
   - Example:
     ```javascript
     try {
       if (data && data.startsWith('{')) {
         const json = JSON.parse(data);
         // Process json
       }
     } catch (e) {
       console.error('JSON parse error:', e);
     }
     ```

4. **DOM Manipulation**
   - **MANDATORY**: Check element exists before accessing properties
   - Use `querySelector()` / `querySelectorAll()` (modern, well-supported)
   - Example:
     ```javascript
     const element = document.getElementById('myId');
     if (element) {
       element.innerText = 'Hello';
     }
     ```

#### Forbidden Patterns (Browser-Specific or Incompatible)

**NEVER** use these patterns:

- ❌ Browser-specific prefixes (`-webkit-`, `-moz-`, etc.) without fallbacks
- ❌ Relying on fetch to throw on HTTP errors (it doesn't - check `response.ok`)
- ❌ Assuming JSON without validation (always check content-type and format)
- ❌ Missing error handlers on async operations (always add `.catch()`)
- ❌ Using experimental APIs without checking support
- ❌ Vendor-specific JavaScript extensions
- ❌ Missing null/undefined checks on DOM elements

#### Best Practices (MANDATORY)

1. **Error Handling**
   ```javascript
   // GOOD - Complete error handling
   fetch('/api/v1/data')
     .then(response => {
       if (!response.ok) {
         throw new Error(`HTTP ${response.status}`);
       }
       return response.json();
     })
     .then(data => {
       // Process data
     })
     .catch(error => {
       console.error('Fetch error:', error);
       // Handle error gracefully
     });
   
   // BAD - Missing error handling
   fetch('/api/v1/data')
     .then(response => response.json())
     .then(data => {
       // Process data
     });
   ```

2. **WebSocket State Management**
   ```javascript
   // GOOD - Check state before sending
   if (webSocket && webSocket.readyState === WebSocket.OPEN) {
     webSocket.send(message);
   }
   
   // BAD - No state check
   webSocket.send(message);
   ```

3. **JSON Parsing Safety**
   ```javascript
   // GOOD - Validated parsing
   function parseJSON(data) {
     if (!data || typeof data !== 'string') return null;
     if (!data.startsWith('{') && !data.startsWith('[')) return null;
     
     try {
       return JSON.parse(data);
     } catch (e) {
       console.error('JSON parse error:', e);
       return null;
     }
   }
   
   // BAD - Unprotected parsing
   const json = JSON.parse(data);
   ```

4. **DOM Safety**
   ```javascript
   // GOOD - Existence check
   const element = document.getElementById('myId');
   if (element) {
     element.innerText = 'Value';
   }
   
   // BAD - Assuming element exists
   document.getElementById('myId').innerText = 'Value';  // May throw
   ```

#### Testing Requirements

- **MANDATORY**: Test all frontend changes in Chrome, Firefox, and Safari
- **MANDATORY**: Check browser console for errors during testing
- **MANDATORY**: Verify WebSocket connections work in all browsers
- **MANDATORY**: Test error scenarios (network failures, invalid responses)
- Use browser DevTools to verify:
  - No JavaScript errors in console
  - Network requests complete successfully
  - WebSocket connections establish and maintain
  - JSON parsing succeeds

#### Reference Resources

- **MDN Web Docs**: Authoritative source for browser compatibility
- **Can I Use**: https://caniuse.com for feature support tables
- Follow ECMAScript 5 (ES5) or later standards
- Avoid bleeding-edge features without checking support

### OpenTherm Protocol

- Message IDs are defined in `OTGW-Core.h`
- Commands sent to OTGW PIC use a command queue (see `addCommandToQueue()`)
- OTGW commands are two-letter codes (e.g., `TT` for temporary temperature override, `SW` for DHW setpoint)
- Always validate OpenTherm message format before processing

### MQTT

- Topic structure: `<mqtt-prefix>/value/<node-id>/<sensor>` for publishing
- Command structure: `<mqtt-prefix>/set/<node-id>/<command>` for subscriptions
- Support Home Assistant MQTT Auto Discovery
- Commands map to OTGW commands via the `setcmds` array in `MQTTstuff.ino`

### REST API

- API versioning: `/api/v0/` (legacy), `/api/v1/` (standard), and `/api/v2/` (optimized)
- OTGW commands: POST/PUT to `/api/v1/otgw/command/{command}`
- Check system health: `/api/v1/health` (Returns JSON map with health metrics)
  - Response format: `{"health": {"status": "UP", "uptime": "...", "heap": 12345, ...}}`
  - Access values via map: `data.health.status`, `data.health.heap`, etc.
  - **Map format** - use simple object property access
- Device time: `/api/v0/devtime` (Returns JSON array with time data)
  - Response format: `{"devtime": [{"name": "dateTime", "value": "..."}, {"name": "epoch", "value": 123}, ...]}`
  - **Array format** - use `.find()` or array iteration
- Commands use the same queue as MQTT commands
- **Reboot Verification**: WebUI must check `/api/v1/health` to confirm the device is back online.
  - Validate with: `data.health && data.health.status === 'UP'`

### Build and Test

- **Build locally**: `build.bat` (Windows) or `./build.sh` (macOS/Linux); they bootstrap the Python venv and the PlatformIO toolchain and build `esp32-combo` firmware plus LittleFS
  - Firmware only: `build.bat --firmware` / `./build.sh --firmware`
  - Clean build: `build.bat --clean` / `./build.sh --clean`
  - Never call `python build.py` directly: on an unsupported host Python it can exit 0 without building
- **Resolve merge-conflict markers before build/test**: Files containing `<<<<<<<`, `=======`, or `>>>>>>>` must be fixed before compilation. Treat merge markers as build blockers, not as downstream compiler issues.
- **Flash firmware**: `flash_otgw.bat` / `flash_otgw.sh`; prefer WiFi OTA through the safeboot updater, USB only when OTA cannot work
  - See [docs/guides/FLASH_GUIDE.md](../docs/guides/FLASH_GUIDE.md) for detailed instructions
- **Evaluate code quality**: `python evaluate.py`
  - Quick check: `python evaluate.py --quick`
  - Generate report: `python evaluate.py --report`
  - See [EVALUATION.md](../docs/process/EVALUATION.md) for evaluation framework details
- **Build artifacts**: Located in `build/` directory with versioned filenames
- **CI/CD**: Uses GitHub Actions; `build.yml` builds esp32-combo with PlatformIO
- **Always test on actual hardware when possible** (device behavior can differ from simulation)
- **Regression focus for filesystem/OTA work**: Validate both firmware and filesystem upload flows, and confirm telnet output is sufficient to distinguish upload progress, flash finalization, and reboot.

## Common Patterns

### Settings Management

- Settings are stored in LittleFS as JSON files
- Read settings with `readSettings()`
- Write settings with `writeSettings()`
- Settings structure is defined in `OTGW-firmware.h`

### Command Queue

- OTGW commands are queued to prevent overrunning the serial buffer
- Use `addCommandToQueue()` to queue commands
- Never send commands directly to Serials

### Timer Management

- Use the `DECLARE_TIMER_SEC()` and `DECLARE_TIMER_MS()` macros
- Check timers with `DUE(timer)` macro
- Timers are defined in `safeTimers.h`

### GPIO and Hardware

- LED control: `setLed(LED1, ON)` or `setLed(LED2, OFF)`
- GPIO outputs can follow OpenTherm status bits (configurable)
- Dallas sensors on configurable GPIO (default GPIO10)
- S0 pulse counter on configurable GPIO

## Documentation

- User-facing documentation lives in the wiki: https://github.com/rvdbreemen/OTGW-firmware/wiki
- Build instructions: `docs/guides/BUILD.md`
- Flash instructions: `docs/guides/FLASH_GUIDE.md`
- Update README.md for significant feature changes
- Keep release notes format consistent (see README.md)
- **OpenTherm Protocol**:
  - Documentation is found in the `docs/opentherm specification` folder
  - Version 2.2: `docs/opentherm specification/Opentherm Protocol v2.2.pdf`
  - Version 4.2: `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.pdf`
  - Other files in the `docs/opentherm specification` folder provide additional information
- **PIC Firmware & Hardware**:
  - Schelte Bron's website: https://otgw.tclcode.com/index.html#intro
  - Firmware commands: https://otgw.tclcode.com/firmware.html
  - Support Forum: https://otgw.tclcode.com/support/forum
  - **Critical source** for PIC firmware behavior and serial port communication documentation.
  - Consult this for any issues related to the PIC controller.

## Code Review and Analysis Documentation

When performing code reviews or analysis work, always preserve the documentation for historical reference.

### Review Documentation Structure

Store all review and analysis documentation in:
```
docs/reviews/YYYY-MM-DD_<review-name>/
```

Example: `docs/reviews/archive/2026-Q1/2026-01-17_dev-rc4-analysis/`

### Required Metadata Header

**MANDATORY**: All review documents MUST include a metadata header at the top:

```markdown
---
# METADATA
Document Title: [Descriptive title]
Review Date: YYYY-MM-DD HH:MM:SS UTC
Branch Reviewed: [source] → [target] (merge commit [hash])
Target Version: [version number]
Reviewer: [GitHub Copilot Advanced Agent / other]
Document Type: [type]
PR Branch: [branch name]
Commit: [commit hash]
Status: [COMPLETE/IN PROGRESS/etc.]
---
```

### Document Types to Create

1. **Main Review Document** (`*_REVIEW.md`)
   - Complete technical analysis
   - Issue-by-issue breakdown
   - Code examples and explanations
   - Security and memory safety assessment
   - Testing recommendations

2. **Executive Summary** (`REVIEW_SUMMARY.md`)
   - High-level overview for decision-makers
   - Priority matrix
   - Risk assessment
   - Quality metrics
   - Merge recommendations

3. **Action Checklist** (`ACTION_CHECKLIST.md`)
   - Step-by-step implementation guide
   - Copy/paste code snippets
   - Verification commands
   - Success criteria

4. **Fix Documentation** (e.g., `HIGH_PRIORITY_FIXES.md`)
   - Detailed fix suggestions
   - Before/after code examples
   - Implementation options

5. **Review Index** (`REVIEW_INDEX.md`)
   - Navigation hub
   - Document selector by audience
   - Quick reference guide

6. **Archive README** (`README.md`)
   - Overview of the review
   - Summary of issues found and fixed
   - Timeline of events
   - How to use the archive

### Workflow for Code Reviews

1. **Perform Analysis**
   - Analyze code changes thoroughly
   - Identify issues by priority (Critical, High, Medium, Low)
   - Document findings in structured format

2. **Create Documentation**
   - Create review directory: `docs/reviews/YYYY-MM-DD_<review-name>/`
   - Generate all required documents with metadata headers
   - Include version, branch, date/time in all documents

3. **Apply Fixes** (if applicable)
   - Implement fixes with minimal code changes
   - Document each fix with rationale
   - Update review documents to reflect fixes applied

4. **Archive Documentation**
   - Move all review documents to the archive directory
   - Remove temporary/working documents from repository root
   - Create comprehensive README.md for the archive
   - Update main README.md if needed

5. **Preservation**
   - Never delete review archives
   - Archives serve as historical reference
   - Future reviews should reference previous ones when relevant

### Example Structure

```
docs/reviews/
├── 2026-01-17_dev-rc4-analysis/
│   ├── README.md                    # Archive overview
│   ├── DEV_RC4_BRANCH_REVIEW.md    # Complete analysis
│   ├── REVIEW_SUMMARY.md           # Executive summary
│   ├── ACTION_CHECKLIST.md         # Implementation steps
│   ├── HIGH_PRIORITY_FIXES.md      # Detailed fixes
│   └── REVIEW_INDEX.md             # Navigation
└── YYYY-MM-DD_<next-review>/
    └── ...
```

### Benefits

- **Historical Context**: Future developers can understand past decisions
- **Reproducibility**: Review methodology can be replicated
- **Learning**: Patterns of issues can be identified over time
- **Accountability**: Clear record of what was reviewed and fixed
- **Knowledge Transfer**: New team members can learn from past reviews

### Tools and References

- Use evaluation framework: `python evaluate.py` (see docs/process/EVALUATION.md)
- Follow coding standards documented in this file
- Reference previous reviews for consistency
- Link to related PRs and commits in documentation

## Important Constraints

- **Never** send debug output to Serial after OTGW initialization
- **Never** flash PIC firmware over WiFi using OTmonitor (can brick the PIC)
- **Always** use the command queue for OTGW commands
- **Always** validate buffer sizes before string operations
- **Always** use `PROGMEM` (`F()` or `PSTR()`) for string literals
- **Always** test MQTT and Home Assistant integration for relevant changes
- **Always** consider backwards compatibility with existing configurations
- Target audience: Local network use only (not internet-exposed)

## Home Assistant Integration

- Primary integration method: MQTT Auto Discovery
- Alternative: Home Assistant OpenTherm Gateway integration via TCP socket (port 25238)
- All sensors should support MQTT discovery when applicable
- Use unique IDs for MQTT discovery (configurable via settings)
- Climate entity uses temporary temperature override (`TT` command)

## Testing Guidance

- Run `python scripts/run_tests.py` and `python evaluate.py --quick`; test on a bench unit (OTGW32 and Original OTGW with ESP32-S3) when the change needs hardware
- Verify MQTT publish/subscribe functionality
- Test Web UI on multiple browsers
- Verify serial communication with actual OTGW hardware
- Check memory usage and heap fragmentation during operation
- Test OTA updates

## Dependencies and Security

- Avoid adding new dependencies unless absolutely necessary
- Check library compatibility with the pinned espressif32 platform in `platformio.ini`
- Review security implications of any network-facing changes
- Consider impact on limited resources (RAM, flash, 4 MB partition layout, ADR-191)

## Contribution Workflow

- Follow existing code organization (modular .ino files)
- Bump `_VERSION_PRERELEASE` with `bin/bump-prerelease.sh` in every commit that touches `src/OTGW-firmware/**` or `src/libraries/**` (enforced by `.githooks/pre-commit`)
- Update release notes in README.md for user-facing changes
- **Run evaluation before submitting**: `python evaluate.py` to check code quality
- **Test builds**: `build.bat` / `./build.sh` before submitting (never `python build.py` directly)
- Ensure changes work with the NodoShop OTGW hardware

## Development Tools

### Build System (`build.py`)

The Python build script automates the build. Always start it through the `build.bat` / `./build.sh` wrapper, which provides a working Python venv and the PlatformIO toolchain:
- Builds the `esp32-combo` firmware and the LittleFS image (the only target built on `dev`)
- Updates version information from git
- Creates versioned artifacts in `build/` directory
- Takes a machine-wide build lock, so only one build runs at a time
- Options: `--firmware`, `--clean`

### Flash Tool (`flash_esp.py`)

Flashing goes through `flash_otgw.bat` / `flash_otgw.sh`, not `flash_esp.py` directly. Prefer WiFi OTA through the safeboot updater (ADR-191); use USB only when OTA cannot work, and then with `--migrate --host <ip>` so `settings.ini` survives.

### Evaluation Framework (`evaluate.py`)

Comprehensive code quality analysis tool:
- **Categories**: Code structure, coding standards, memory patterns, build system, dependencies, documentation, security, git health, filesystem data
- **Usage patterns**:
  - Full evaluation: `python evaluate.py`
  - Quick check: `python evaluate.py --quick` (essentials only)
  - Generate JSON report: `python evaluate.py --report`
  - Verbose output: `python evaluate.py --verbose`
- **Key checks**:
  - Detects improper `Serial.print()` usage (should use Debug macros)
  - Flags excessive `String` class usage (heap fragmentation risk)
  - Validates OpenTherm command format in MQTT mappings
  - Checks for buffer overflow vulnerabilities
  - Verifies header guards in .h files
  - Validates build system health
- **Exit codes**: Non-zero if any FAIL results (CI/CD integration)
- See [docs/process/EVALUATION.md](../docs/process/EVALUATION.md) for detailed documentation

<!-- BACKLOG.MD GUIDELINES START -->
# Instructions for the usage of Backlog.md CLI Tool

## Backlog.md: Comprehensive Project Management Tool via CLI

### Assistant Objective

Efficiently manage all project tasks, status, and documentation using the Backlog.md CLI, ensuring all project metadata
remains fully synchronized and up-to-date.

### Core Capabilities

- ✅ **Task Management**: Create, edit, assign, prioritize, and track tasks with full metadata
- ✅ **Search**: Fuzzy search across tasks, documents, and decisions with `backlog search`
- ✅ **Acceptance Criteria**: Granular control with add/remove/check/uncheck by index
- ✅ **Definition of Done checklists**: Per-task DoD items with add/remove/check/uncheck
- ✅ **Board Visualization**: Terminal-based Kanban board (`backlog board`) and web UI (`backlog browser`)
- ✅ **Git Integration**: Automatic tracking of task states across branches
- ✅ **Dependencies**: Task relationships and subtask hierarchies
- ✅ **Documentation & Decisions**: Structured docs and architectural decision records
- ✅ **Export & Reporting**: Generate markdown reports and board snapshots
- ✅ **AI-Optimized**: `--plain` flag provides clean text output for AI processing

### Why This Matters to You (AI Agent)

1. **Comprehensive system** - Full project management capabilities through CLI
2. **The CLI is the interface** - All operations go through `backlog` commands
3. **Unified interaction model** - You can use CLI for both reading (`backlog task 1 --plain`) and writing (
   `backlog task edit 1`)
4. **Metadata stays synchronized** - The CLI handles all the complex relationships

### Key Understanding

- **Tasks** live in `backlog/tasks/` as `task-<id> - <title>.md` files
- **You interact via CLI only**: `backlog task create`, `backlog task edit`, etc.
- **Use `--plain` flag** for AI-friendly output when viewing/listing
- **Never bypass the CLI** - It handles Git, metadata, file naming, and relationships

---

# ⚠️ CRITICAL: NEVER EDIT TASK FILES DIRECTLY. Edit Only via CLI

**ALL task operations MUST use the Backlog.md CLI commands**

- ✅ **DO**: Use `backlog task edit` and other CLI commands
- ✅ **DO**: Use `backlog task create` to create new tasks
- ✅ **DO**: Use `backlog task edit <id> --check-ac <index>` to mark acceptance criteria
- ❌ **DON'T**: Edit markdown files directly
- ❌ **DON'T**: Manually change checkboxes in files
- ❌ **DON'T**: Add or modify text in task files without using CLI

**Why?** Direct file editing breaks metadata synchronization, Git tracking, and task relationships.

---

## 1. Source of Truth & File Structure

### 📖 **UNDERSTANDING** (What you'll see when reading)

- Markdown task files live under **`backlog/tasks/`** (drafts under **`backlog/drafts/`**)
- Files are named: `task-<id> - <title>.md` (e.g., `task-42 - Add GraphQL resolver.md`)
- Project documentation is in **`backlog/docs/`**
- Project decisions are in **`backlog/decisions/`**

### 🔧 **ACTING** (How to change things)

- **All task operations MUST use the Backlog.md CLI tool**
- This ensures metadata is correctly updated and the project stays in sync
- **Always use `--plain` flag** when listing or viewing tasks for AI-friendly text output

---

## 2. Common Mistakes to Avoid

### ❌ **WRONG: Direct File Editing**

```markdown
# DON'T DO THIS:

1. Open backlog/tasks/task-7 - Feature.md in editor
2. Change "- [ ]" to "- [x]" manually
3. Add notes or final summary directly to the file
4. Save the file
```

### ✅ **CORRECT: Using CLI Commands**

```bash
# DO THIS INSTEAD:
backlog task edit 7 --check-ac 1  # Mark AC #1 as complete
backlog task edit 7 --notes "Implementation complete"  # Add notes
backlog task edit 7 --final-summary "PR-style summary"  # Add final summary
backlog task edit 7 -s "In Progress" -a @agent-k  # Multiple commands: change status and assign the task when you start working on the task
```

---

## 3. Understanding Task Format (Read-Only Reference)

⚠️ **FORMAT REFERENCE ONLY** - The following sections show what you'll SEE in task files.
**Never edit these directly! Use CLI commands to make changes.**

### Task Structure You'll See

```markdown
---
id: task-42
title: Add GraphQL resolver
status: To Do
assignee: [@sara]
labels: [backend, api]
---

## Description

Brief explanation of the task purpose.

## Acceptance Criteria

<!-- AC:BEGIN -->

- [ ] #1 First criterion
- [x] #2 Second criterion (completed)
- [ ] #3 Third criterion

<!-- AC:END -->

## Definition of Done

<!-- DOD:BEGIN -->

- [ ] #1 Tests pass
- [ ] #2 Docs updated

<!-- DOD:END -->

## Implementation Plan

1. Research approach
2. Implement solution

## Implementation Notes

Progress notes captured during implementation.

## Final Summary

PR-style summary of what was implemented.
```

### How to Modify Each Section

| What You Want to Change | CLI Command to Use                                       |
|-------------------------|----------------------------------------------------------|
| Title                   | `backlog task edit 42 -t "New Title"`                    |
| Status                  | `backlog task edit 42 -s "In Progress"`                  |
| Assignee                | `backlog task edit 42 -a @sara`                          |
| Labels                  | `backlog task edit 42 -l backend,api`                    |
| Description             | `backlog task edit 42 -d "New description"`              |
| Add AC                  | `backlog task edit 42 --ac "New criterion"`              |
| Add DoD                 | `backlog task edit 42 --dod "Ship notes"`                |
| Check AC #1             | `backlog task edit 42 --check-ac 1`                      |
| Check DoD #1            | `backlog task edit 42 --check-dod 1`                     |
| Uncheck AC #2           | `backlog task edit 42 --uncheck-ac 2`                    |
| Uncheck DoD #2          | `backlog task edit 42 --uncheck-dod 2`                   |
| Remove AC #3            | `backlog task edit 42 --remove-ac 3`                     |
| Remove DoD #3           | `backlog task edit 42 --remove-dod 3`                    |
| Add Plan                | `backlog task edit 42 --plan "1. Step one\n2. Step two"` |
| Add Notes (replace)     | `backlog task edit 42 --notes "What I did"`              |
| Append Notes            | `backlog task edit 42 --append-notes "Another note"` |
| Add Final Summary       | `backlog task edit 42 --final-summary "PR-style summary"` |
| Append Final Summary    | `backlog task edit 42 --append-final-summary "Another detail"` |
| Clear Final Summary     | `backlog task edit 42 --clear-final-summary` |
| Add Comment (new v1.46) | `backlog task edit 42 --comment "Review note" --comment-author "@claude"` |
| Track modified file (new v1.45) | `backlog task edit 42 --modified-file src/OTGW-firmware/MQTTstuff.ino` |
| Add label (incremental) | `backlog task edit 42 --add-label backend` |
| Remove label            | `backlog task edit 42 --remove-label api` |
| Set milestone           | `backlog task edit 42 -m "2.0.0"` |
| Clear milestone         | `backlog task edit 42 --clear-milestone` |

---

## 4. Defining Tasks

### Creating New Tasks

**Always use CLI to create tasks:**

```bash
# Example
backlog task create "Task title" -d "Description" --ac "First criterion" --ac "Second criterion"
```

### Title (one liner)

Use a clear brief title that summarizes the task.

### Description (The "why")

Provide a concise summary of the task purpose and its goal. Explains the context without implementation details.

### Acceptance Criteria (The "what")

**Understanding the Format:**

- Acceptance criteria appear as numbered checkboxes in the markdown files
- Format: `- [ ] #1 Criterion text` (unchecked) or `- [x] #1 Criterion text` (checked)

**Managing Acceptance Criteria via CLI:**

⚠️ **IMPORTANT: How AC Commands Work**

- **Adding criteria (`--ac`)** accepts multiple flags: `--ac "First" --ac "Second"` ✅
- **Checking/unchecking/removing** accept multiple flags too: `--check-ac 1 --check-ac 2` ✅
- **Mixed operations** work in a single command: `--check-ac 1 --uncheck-ac 2 --remove-ac 3` ✅

```bash
# Examples

# Add new criteria (MULTIPLE values allowed)
backlog task edit 42 --ac "User can login" --ac "Session persists"

# Check specific criteria by index (MULTIPLE values supported)
backlog task edit 42 --check-ac 1 --check-ac 2 --check-ac 3  # Check multiple ACs
# Or check them individually if you prefer:
backlog task edit 42 --check-ac 1    # Mark #1 as complete
backlog task edit 42 --check-ac 2    # Mark #2 as complete

# Mixed operations in single command
backlog task edit 42 --check-ac 1 --uncheck-ac 2 --remove-ac 3

# ❌ STILL WRONG - These formats don't work:
# backlog task edit 42 --check-ac 1,2,3  # No comma-separated values
# backlog task edit 42 --check-ac 1-3    # No ranges
# backlog task edit 42 --check 1         # Wrong flag name

# Multiple operations of same type
backlog task edit 42 --uncheck-ac 1 --uncheck-ac 2  # Uncheck multiple ACs
backlog task edit 42 --remove-ac 2 --remove-ac 4    # Remove multiple ACs (processed high-to-low)
```

### Definition of Done checklist (per-task)

Definition of Done items are a second checklist in each task. Defaults come from `definition_of_done` in `backlog/config.yml` (or Web UI Settings) and can be disabled per task.

**Managing Definition of Done via CLI:**

```bash
# Add DoD items (MULTIPLE values allowed)
backlog task edit 42 --dod "Run tests" --dod "Update docs"

# Check/uncheck DoD items by index (MULTIPLE values supported)
backlog task edit 42 --check-dod 1 --check-dod 2
backlog task edit 42 --uncheck-dod 1

# Remove DoD items by index
backlog task edit 42 --remove-dod 2

# Create without defaults
backlog task create "Feature" --no-dod-defaults
```

**Key Principles for Good ACs:**

- **Outcome-Oriented:** Focus on the result, not the method.
- **Testable/Verifiable:** Each criterion should be objectively testable
- **Clear and Concise:** Unambiguous language
- **Complete:** Collectively cover the task scope
- **User-Focused:** Frame from end-user or system behavior perspective

Good Examples:

- "User can successfully log in with valid credentials"
- "System processes 1000 requests per second without errors"
- "CLI preserves literal newlines in description/plan/notes/final summary; `\\n` sequences are not auto‑converted"

Bad Example (Implementation Step):

- "Add a new function handleLogin() in auth.ts"
- "Define expected behavior and document supported input patterns"

### Task Breakdown Strategy

1. Identify foundational components first
2. Create tasks in dependency order (foundations before features)
3. Ensure each task delivers value independently
4. Avoid creating tasks that block each other

### Task Requirements

- Tasks must be **atomic** and **testable** or **verifiable**
- Each task should represent a single unit of work for one PR
- **Never** reference future tasks (only tasks with id < current task id)
- Ensure tasks are **independent** and don't depend on future work

---

## 5. Implementing Tasks

### 5.1. First step when implementing a task

The very first things you must do when you take over a task are:

* set the task in progress
* assign it to yourself

```bash
# Example
backlog task edit 42 -s "In Progress" -a @{myself}
```

### 5.2. Review Task References and Documentation

Before planning, check if the task has any attached `references` or `documentation`:
- **References**: Related code files, GitHub issues, or URLs relevant to the implementation
- **Documentation**: Design docs, API specs, or other materials for understanding context

These are visible in the task view output. Review them to understand the full context before drafting your plan.

### 5.3. Create an Implementation Plan (The "how")

Previously created tasks contain the why and the what. Once you are familiar with that part you should think about a
plan on **HOW** to tackle the task and all its acceptance criteria. This is your **Implementation Plan**.
First do a quick check to see if all the tools that you are planning to use are available in the environment you are
working in.
When you are ready, write it down in the task so that you can refer to it later.

```bash
# Example
backlog task edit 42 --plan "1. Research codebase for references\n2Research on internet for similar cases\n3. Implement\n4. Test"
```

## 5.4. Implementation

Once you have a plan, you can start implementing the task. This is where you write code, run tests, and make sure
everything works as expected. Follow the acceptance criteria one by one and MARK THEM AS COMPLETE as soon as you
finish them.

### 5.5 Implementation Notes (Progress log)

Use Implementation Notes to log progress, decisions, and blockers as you work.
Append notes progressively during implementation using `--append-notes`:

```
backlog task edit 42 --append-notes "Investigated root cause" --append-notes "Added tests for edge case"
```

```bash
# Example
backlog task edit 42 --notes "Initial implementation done; pending integration tests"
```

### 5.6 Final Summary (PR description)

When you are done implementing a task you need to prepare a PR description for it.
Because you cannot create PRs directly, write the PR as a clean summary in the Final Summary field.

**Quality bar:** Write it like a reviewer will see it. A one‑liner is rarely enough unless the change is truly trivial.
Include the key scope so someone can understand the impact without reading the whole diff.

```bash
# Example
backlog task edit 42 --final-summary "Implemented pattern X because Reason Y; updated files Z and W; added tests"
```

**IMPORTANT**: Do NOT include an Implementation Plan when creating a task. The plan is added only after you start the
implementation.

- Creation phase: provide Title, Description, Acceptance Criteria, and optionally labels/priority/assignee.
- When you begin work, switch to edit, set the task in progress and assign to yourself
  `backlog task edit <id> -s "In Progress" -a "..."`.
- Think about how you would solve the task and add the plan: `backlog task edit <id> --plan "..."`.
- After updating the plan, share it with the user and ask for confirmation. Do not begin coding until the user approves the plan or explicitly tells you to skip the review.
- Append Implementation Notes during implementation using `--append-notes` as progress is made.
- Add Final Summary only after completing the work: `backlog task edit <id> --final-summary "..."` (replace) or append using `--append-final-summary`.

## Phase discipline: What goes where

- Creation: Title, Description, Acceptance Criteria, labels/priority/assignee.
- Implementation: Implementation Plan (after moving to In Progress and assigning to yourself) + Implementation Notes (progress log, appended as you work).
- Wrap-up: Final Summary (PR description), verify AC and Definition of Done checks.

**IMPORTANT**: Only implement what's in the Acceptance Criteria. If you need to do more, either:

1. Update the AC first: `backlog task edit 42 --ac "New requirement"`
2. Or create a new follow up task: `backlog task create "Additional feature"`

---

## 6. Typical Workflow

```bash
# 1. Identify work
backlog task list -s "To Do" --plain

# 2. Read task details
backlog task 42 --plain

# 3. Start work: assign yourself & change status
backlog task edit 42 -s "In Progress" -a @myself

# 4. Add implementation plan
backlog task edit 42 --plan "1. Analyze\n2. Refactor\n3. Test"

# 5. Share the plan with the user and wait for approval (do not write code yet)

# 6. Work on the task (write code, test, etc.)

# 7. Mark acceptance criteria as complete (supports multiple in one command)
backlog task edit 42 --check-ac 1 --check-ac 2 --check-ac 3  # Check all at once
# Or check them individually if preferred:
# backlog task edit 42 --check-ac 1
# backlog task edit 42 --check-ac 2
# backlog task edit 42 --check-ac 3

# 8. Add Final Summary (PR Description)
backlog task edit 42 --final-summary "Refactored using strategy pattern, updated tests"

# 9. Mark task as done
backlog task edit 42 -s Done
```

---

## 7. Definition of Done (DoD)

A task is **Done** only when **ALL** of the following are complete:

### ✅ Via CLI Commands:

1. **All acceptance criteria checked**: Use `backlog task edit <id> --check-ac <index>` for each
2. **All Definition of Done items checked**: Use `backlog task edit <id> --check-dod <index>` for each
3. **Final Summary added**: Use `backlog task edit <id> --final-summary "..."`
4. **Status set to Done**: Use `backlog task edit <id> -s Done`

### ✅ Via Code/Testing:

5. **Tests pass**: Run test suite and linting
6. **Documentation updated**: Update relevant docs if needed
7. **Code reviewed**: Self-review your changes
8. **No regressions**: Performance, security checks pass

⚠️ **NEVER mark a task as Done without completing ALL items above**

---

## 8. Finding Tasks and Content with Search

When users ask you to find tasks related to a topic, use the `backlog search` command with `--plain` flag:

```bash
# Search for tasks about authentication
backlog search "auth" --plain

# Search only in tasks (not docs/decisions)
backlog search "login" --type task --plain

# Search with filters
backlog search "api" --status "In Progress" --plain
backlog search "bug" --priority high --plain
```

**Key points:**
- Uses fuzzy matching - finds "authentication" when searching "auth"
- Searches task titles, descriptions, and content
- Also searches documents and decisions unless filtered with `--type task`
- Always use `--plain` flag for AI-readable output

---

## 9. Quick Reference: DO vs DON'T

### Viewing and Finding Tasks

| Task         | ✅ DO                        | ❌ DON'T                         |
|--------------|-----------------------------|---------------------------------|
| View task    | `backlog task 42 --plain`   | Open and read .md file directly |
| List tasks   | `backlog task list --plain` | Browse backlog/tasks folder     |
| Check status | `backlog task 42 --plain`   | Look at file content            |
| Find by topic| `backlog search "auth" --plain` | Manually grep through files |

### Modifying Tasks

| Task          | ✅ DO                                 | ❌ DON'T                           |
|---------------|--------------------------------------|-----------------------------------|
| Check AC      | `backlog task edit 42 --check-ac 1`  | Change `- [ ]` to `- [x]` in file |
| Add notes     | `backlog task edit 42 --notes "..."` | Type notes into .md file          |
| Add final summary | `backlog task edit 42 --final-summary "..."` | Type summary into .md file |
| Change status | `backlog task edit 42 -s Done`       | Edit status in frontmatter        |
| Add AC        | `backlog task edit 42 --ac "New"`    | Add `- [ ] New` to file           |

---

## 10. Complete CLI Command Reference

### Task Creation

| Action           | Command                                                                             |
|------------------|-------------------------------------------------------------------------------------|
| Create task      | `backlog task create "Title"`                                                       |
| With description | `backlog task create "Title" -d "Description"`                                      |
| With AC          | `backlog task create "Title" --ac "Criterion 1" --ac "Criterion 2"`                 |
| With final summary | `backlog task create "Title" --final-summary "PR-style summary"`                 |
| With references  | `backlog task create "Title" --ref src/api.ts --ref https://github.com/issue/123`   |
| With documentation | `backlog task create "Title" --doc https://design-docs.example.com`               |
| With all options | `backlog task create "Title" -d "Desc" -a @sara -s "To Do" -l auth --priority high --ref src/api.ts --doc docs/spec.md` |
| With milestone   | `backlog task create "Title" -m "2.0.0"`                                            |
| With modified files | `backlog task create "Title" --modified-file src/OTGW-firmware/MQTTstuff.ino`    |
| Create draft     | `backlog task create "Title" --draft`                                               |
| Create subtask   | `backlog task create "Title" -p 42`                                                 |

### Task Modification

| Action           | Command                                     |
|------------------|---------------------------------------------|
| Edit title       | `backlog task edit 42 -t "New Title"`       |
| Edit description | `backlog task edit 42 -d "New description"` |
| Change status    | `backlog task edit 42 -s "In Progress"`     |
| Assign           | `backlog task edit 42 -a @sara`             |
| Add labels       | `backlog task edit 42 -l backend,api`       |
| Set priority     | `backlog task edit 42 --priority high`      |

### Acceptance Criteria Management

| Action              | Command                                                                     |
|---------------------|-----------------------------------------------------------------------------|
| Add AC              | `backlog task edit 42 --ac "New criterion" --ac "Another"`                  |
| Remove AC #2        | `backlog task edit 42 --remove-ac 2`                                        |
| Remove multiple ACs | `backlog task edit 42 --remove-ac 2 --remove-ac 4`                          |
| Check AC #1         | `backlog task edit 42 --check-ac 1`                                         |
| Check multiple ACs  | `backlog task edit 42 --check-ac 1 --check-ac 3`                            |
| Uncheck AC #3       | `backlog task edit 42 --uncheck-ac 3`                                       |
| Mixed operations    | `backlog task edit 42 --check-ac 1 --uncheck-ac 2 --remove-ac 3 --ac "New"` |

### Task Content

| Action           | Command                                                  |
|------------------|----------------------------------------------------------|
| Add plan         | `backlog task edit 42 --plan "1. Step one\n2. Step two"` |
| Add notes        | `backlog task edit 42 --notes "Implementation details"`  |
| Add final summary | `backlog task edit 42 --final-summary "PR-style summary"` |
| Append final summary | `backlog task edit 42 --append-final-summary "More details"` |
| Clear final summary | `backlog task edit 42 --clear-final-summary` |
| Add dependencies | `backlog task edit 42 --dep task-1 --dep task-2`         |
| Add references   | `backlog task edit 42 --ref src/api.ts --ref https://github.com/issue/123` |
| Add documentation | `backlog task edit 42 --doc https://design-docs.example.com --doc docs/spec.md` |

### Multi‑line Input (Description/Plan/Notes/Final Summary)

The CLI preserves input literally. Shells do not convert `\n` inside normal quotes. Use one of the following to insert real newlines:

- Bash/Zsh (ANSI‑C quoting):
  - Description: `backlog task edit 42 --desc $'Line1\nLine2\n\nFinal'`
  - Plan: `backlog task edit 42 --plan $'1. A\n2. B'`
  - Notes: `backlog task edit 42 --notes $'Done A\nDoing B'`
  - Append notes: `backlog task edit 42 --append-notes $'Progress update line 1\nLine 2'`
  - Final summary: `backlog task edit 42 --final-summary $'Shipped A\nAdded B'`
  - Append final summary: `backlog task edit 42 --append-final-summary $'Added X\nAdded Y'`
- POSIX portable (printf):
  - `backlog task edit 42 --notes "$(printf 'Line1\nLine2')"`
- PowerShell (backtick n):
  - `backlog task edit 42 --notes "Line1`nLine2"`

Do not expect `"...\n..."` to become a newline. That passes the literal backslash + n to the CLI by design.

Descriptions support literal newlines; shell examples may show escaped `\\n`, but enter a single `\n` to create a newline.

### Implementation Notes Formatting

- Keep implementation notes concise and time-ordered; focus on progress, decisions, and blockers.
- Use short paragraphs or bullet lists instead of a single long line.
- Use Markdown bullets (`-` for unordered, `1.` for ordered) for readability.
- When using CLI flags like `--append-notes`, remember to include explicit
  newlines. Example:

  ```bash
  backlog task edit 42 --append-notes $'- Added new API endpoint\n- Updated tests\n- TODO: monitor staging deploy'
  ```

### Final Summary Formatting

- Treat the Final Summary as a PR description: lead with the outcome, then add key changes and tests.
- Keep it clean and structured so it can be pasted directly into GitHub.
- Prefer short paragraphs or bullet lists and avoid raw progress logs.
- Aim to cover: **what changed**, **why**, **user impact**, **tests run**, and **risks/follow‑ups** when relevant.
- Avoid single‑line summaries unless the change is truly tiny.

**Example (good, not rigid):**
```
Added Final Summary support across CLI/MCP/Web/TUI to separate PR summaries from progress notes.

Changes:
- Added `finalSummary` to task types and markdown section parsing/serialization (ordered after notes).
- CLI/MCP/Web/TUI now render and edit Final Summary; plain output includes it.

Tests:
- bun test src/test/final-summary.test.ts
- bun test src/test/cli-final-summary.test.ts
```

### Task Operations

| Action             | Command                                      |
|--------------------|----------------------------------------------|
| View task          | `backlog task 42 --plain`                    |
| List tasks         | `backlog task list --plain`                  |
| Search tasks       | `backlog search "topic" --plain`              |
| Search with filter | `backlog search "api" --status "To Do" --plain` |
| Filter by status   | `backlog task list -s "In Progress" --plain` |
| Filter by assignee | `backlog task list -a @sara --plain`         |
| Filter by milestone (new v1.40) | `backlog task list -m "2.0.0" --plain` |
| Filter by priority (new v1.45) | `backlog task list --priority high --plain` |
| Filter by parent   | `backlog task list -p 865 --plain`           |
| Sort by priority   | `backlog task list --sort priority --plain`  |
| Search by file (new v1.45) | `backlog search --modified-file MQTTstuff --plain` |
| Search with limit  | `backlog search "heap" --limit 10 --plain`   |
| Archive task       | `backlog task archive 42`                    |
| Demote to draft    | `backlog task demote 42`                     |

---

## Common Issues

| Problem              | Solution                                                           |
|----------------------|--------------------------------------------------------------------|
| Task not found       | Check task ID with `backlog task list --plain`                     |
| AC won't check       | Use correct index: `backlog task 42 --plain` to see AC numbers     |
| Changes not saving   | Ensure you're using CLI, not editing files                         |
| Metadata out of sync | Re-edit via CLI to fix: `backlog task edit 42 -s <current-status>` |

---

## Remember: The Golden Rule

**🎯 If you want to change ANYTHING in a task, use the `backlog task edit` command.**
**📖 Use CLI to read tasks, exceptionally READ task files directly, never WRITE to them.**

Full help available: `backlog --help`

<!-- BACKLOG.MD GUIDELINES END -->
