/*
 * OTGW-firmware — v2 Web UI (TASK-908)
 *
 * The only Web UI on the 2.0.0 line (the classic UI was removed in
 * TASK-1223.12), served at / and /v2.html.
 * This file is the interaction shell: page navigation, Home concept chips,
 * Monitor sub-tabs, theme toggle ('otgw-theme' localStorage key) and clock.
 *
 * Data wiring (OT-log WebSocket + /api/v2 REST) is layered on in later
 * phases via window.OTGWv2 hooks; the static mockup values remain visible
 * until each page is wired. No external libraries.
 */

// ============================================================================
// ADR-184 for the v2 bundle (TASK-1210), amended by ADR-300: at most N /api/ requests in flight from
// this page. N starts at 2 and follows the number the device reports as rest_max_inflight in every
// /api/v2/health answer (an integer 1..8, applied by applyRestLimit() below; a firmware that reports none keeps 2, ADR-300 supersedes ADR-165).
// The device refuses a request beyond its own limit with a 503, and a v2 page start fires several panels at
// once. This is the same queue the former classic bundle used. Every same-origin /api/ fetch waits
// in arrival order for a free slot; other URLs go straight to the browser. A
// slot is freed when the response body has arrived, because the device holds
// its slot until the last byte is sent. A request still open after 20 s frees
// its slot without being aborted, so one stalled request cannot block the page.
(function () {
  'use strict';
  if (window.__otgwApiQueue) return;
  var nativeFetch = window.fetch.bind(window);
  var MAX_IN_FLIGHT = 2;
  var STALL_RELEASE_MS = 20000;
  var waiting = [];
  var inFlight = 0;

  function isApi(input) {
    var url = (typeof input === 'string') ? input : (input && input.url) || '';
    try {
      var u = new URL(url, window.location.href);
      // The API sits under the page's own directory: '/api/' directly, '<prefix>/api/'
      // behind a reverse proxy (TASK-1377.5). A bare '/api/' test would miss the API
      // behind a proxy path and queue every static file behind HA ingress (/api/ingress/...).
      var base = window.location.pathname.replace(/[^/]*$/, '');
      return u.origin === window.location.origin && u.pathname.indexOf(base + 'api/') === 0;
    } catch (e) {
      return false;
    }
  }

  function pump() {
    while (inFlight < MAX_IN_FLIGHT && waiting.length) {
      startJob(waiting.shift());
    }
  }

  // ADR-300: the limit the device reports. Only an integer 1..8 is taken (a string, 0, 9, null, a fraction are
  // ignored). Raising it starts waiting requests at once; lowering it takes effect as running slots free.
  function setLimit(n) {
    if (typeof n !== 'number' || n % 1 !== 0 || n < 1 || n > 8) return false;
    MAX_IN_FLIGHT = n;
    pump();
    return true;
  }

  function startJob(job) {
    inFlight++;
    var released = false;
    var valve = setTimeout(release, STALL_RELEASE_MS);
    function release() {
      if (released) return;
      released = true;
      clearTimeout(valve);
      inFlight--;
      pump();
    }
    nativeFetch(job.input, job.init).then(function (response) {
      response.clone().arrayBuffer().then(release, release);
      job.resolve(response);
    }, function (err) {
      release();
      job.reject(err);
    });
  }

  window.fetch = function (input, init) {
    if (!isApi(input)) return nativeFetch(input, init);
    return new Promise(function (resolve, reject) {
      waiting.push({ input: input, init: init, resolve: resolve, reject: reject });
      pump();
    });
  };
  window.__otgwApiQueue = {
    inFlight: function () { return inFlight; },
    waiting: function () { return waiting.length; },
    limit: function () { return MAX_IN_FLIGHT; },
    setLimit: setLimit
  };
})();

(function () {
  'use strict';

  // Directory the page was served from: '/' on direct access, the proxy prefix behind a
  // reverse proxy (e.g. '/api/ingress/otgw/' behind Home Assistant ingress). Every device
  // URL below is built on it, so the UI works on any base path (TASK-1377.5).
  var BASE = location.pathname.replace(/[^/]*$/, '');
  var APIGW = location.protocol + '//' + location.host + BASE + 'api/';

  // ---------- fetch with retry for reads (TASK-1033, TASK-3710) ----------
  // The REST backpressure gate (ADR-165) 503s transiently during load bursts, and a
  // unit short of heap can send an answer that breaks off, arrives cut or is empty.
  // A read (GET) is asked again, with doubling backoff, on a 503, a network error, a
  // body that cannot be read, or a JSON body that does not parse. Anything else is an
  // action and is sent exactly once. After the last try the final Response (or network
  // error) goes to the caller. Retries are strictly sequential, so this never adds
  // request concurrency (the N<=2 cap stays intact).
  function fetchWithRetry(url, opts, tries, delayMs) {
    tries = (tries === undefined) ? 3 : tries;
    delayMs = (delayMs === undefined) ? 400 : delayMs;
    if (opts && opts.method && String(opts.method).toUpperCase() !== 'GET') tries = 1;
    function aborted() { return !!(opts && opts.signal && opts.signal.aborted); }
    function again() {
      return new Promise(function (res) { setTimeout(res, delayMs); })
        .then(function () { return fetchWithRetry(url, opts, tries - 1, delayMs * 2); });
    }
    return fetch(url, opts).then(
      function (r) {
        if (tries <= 1) return r;
        if (r.status === 503) return again();
        if (!r.ok || typeof r.clone !== 'function') return r;
        var json = /json/i.test((r.headers && r.headers.get('content-type')) || '');
        return r.clone().text().then(function (body) { if (json) JSON.parse(body); }).then(
          function () { return r; },
          function (err) { if (aborted()) throw err; return again(); });
      },
      function (err) { if (tries > 1 && !aborted()) return again(); throw err; }
    );
  }

  // ---------- languages (TASK-1689, ADR-219/220/221) ----------
  // English is built in (I18N_EN) and is the per-key fallback. The packs of all
  // other languages (I18N_REMOTE, listed in i18n/packs.json) are fetched by the browser
  // from the firmware repo's GitHub Pages (ADR-362, ADR-428, ADR-436); without internet
  // the page stays English. A pack that packs.json lists as local would come gzipped from
  // LittleFS as i18n/<lang>.json (relative, so it also works behind a reverse proxy);
  // since TASK-3969 there is none. Packs and I18N_EN use the i18next v4 JSON format:
  // nested keys addressed as 'nav.settings', {{name}} placeholders, CLDR plural
  // suffixes (_one, _other, ...). The language is the localStorage override
  // 'otgw.lang', else the first supported navigator.languages base tag, else English.
  // HTML marks translatable text with data-i18n (text), data-i18n-title and
  // data-i18n-placeholder; JS-built text calls t().
  var I18N_EN = {
    "credits": {
      "weather": "Weather data by {{link}}",
      "search": "Place search by {{link}}",
      "geonames": "Location data based on {{link}}",
      "geojs": "Place lookup from your internet address by {{link}}",
      "data_title": "Data services"
    },
    "loc": {
      "title": "Set your location",
      "looking": "Looking up your location from your internet address…",
      "why": "Your heating control needs your location for the <b>outdoor temperature</b> and for the <b>position of the sun</b> (solar gain and the heating-curve self-tune). Without it the self-tune counts no hours.",
      "near": "We think you are near",
      "accuracy": "{{lat}}, {{lon}} · accurate to about {{km}} km",
      "rough": "<b>This is a rough guess.</b> It follows your internet provider, which can be far from home. Check it, or search for your town.",
      "use_this": "Use this location",
      "change": "Search or type another place",
      "manual": "Search or type instead",
      "later": "Ask me later",
      "cancel": "Cancel",
      "optout": "Do not use a location",
      "optout_tel_note": "Remote telemetry needs a location. Without one it stays off.",
      "optout_blocked": "Not available while remote telemetry is on, because it needs a location. Turn remote telemetry off first.",
      "step_known_title": "Is this your location?",
      "step_known_body": "This gateway uses {{lat}}, {{lon}} for the outdoor temperature and the position of the sun.",
      "step_keep": "Keep this location",
      "step_change": "Change location",
      "treq_title": "Remote telemetry needs a location",
      "treq_body": "Remote telemetry includes your location, rounded to about 11 km. Set it first, then decide about remote telemetry.",
      "treq_off": "Remote telemetry stays off until a location is set.",
      "treq_notnow": "Not now",
      "treq_next": "Next: your choice about remote telemetry.",
      "tel_on_title": "Add a location for remote telemetry",
      "tel_on_body": "Remote telemetry is on and keeps running. It includes a location, rounded to about 11 km, and this gateway has none yet.",
      "tel_on_later": "If you choose Not now, this question comes back at your next visit.",
      "tel_on_exit": "If you would rather not share a location, turn remote telemetry off under Settings > System > Remote telemetry.",
      "optout_failed": "Could not confirm that the location was removed. Check the location and try again.",
      "save_unconfirmed": "Could not confirm what the gateway saved. Check the location and try again.",
      "searching": "Searching for places…",
      "tel_title": "Remote telemetry",
      "tel": "Off unless you turned it on. If it is on, it gets only a rough location, rounded to 0.1 degree (about 11 km).",
      "sent_title": "What is sent, and to whom",
      "sent": "Your browser, not the gateway, asks geojs.io for a place based on your public internet address. If you search, what you type goes to open-meteo.com. Both services also see the address of this page (your gateway on your home network), because your browser sends it with the request. For this search the gateway sends nothing. Once a location is saved and weather compensation is on, the gateway itself asks open-meteo.com for the weather regularly (every 15 minutes by default) and sends it the saved location, over an unencrypted connection. Only the coordinates you pick are saved, on the gateway.",
      "fail": "<b>Could not look up your location.</b> A content blocker or firewall may have stopped it, or the service did not answer. Search for your town, or type your coordinates.",
      "tab_search": "Search",
      "tab_type": "Type coordinates",
      "tab_gps": "Use my device location",
      "gps_help": "Your browser asks for permission and gives the position of this device. It is rounded to 2 decimals, about 1 km.",
      "gps_btn": "Use my device location",
      "place": "Place or postcode",
      "country": "Country",
      "any_country": "Any country",
      "postcode_hint": "For a postcode type the digits only, for example 3811 with the country Netherlands.",
      "trimmed": "Searched for {{digits}}.",
      "search_btn": "Search",
      "results_n": "{{n}} places found. Choose one.",
      "none": "Nothing found for “{{q}}”. Try the nearest town, or only the digits of a postcode, or type your coordinates.",
      "lat": "Latitude (north is positive)",
      "lon": "Longitude (east is positive)",
      "err_both": "Enter both numbers.",
      "err_lat": "Latitude must be between -90 and 90.",
      "err_lon": "Longitude must be between -180 and 180.",
      "err_zero": "0, 0 is a point in the ocean. Enter your own coordinates, or choose Do not use a location.",
      "map": "Open a map to read off the coordinates (OpenStreetMap)",
      "use_coords": "Use these coordinates",
      "saved": "Location saved: {{lat}}, {{lon}}",
      "saved_tel": "Remote telemetry and gateway registration, when on, get {{lat}}, {{lon}}.",
      "save_failed": "<b>Could not save the location on the gateway.</b> Your earlier location is unchanged.",
      "retry": "Try again",
      "confirm_title": "Do not use a location?",
      "confirm_body": "Without a location the control has no outdoor temperature from the weather lookup and cannot know where the sun is. Solar gain stays off, and the heating-curve self-tune counts no hours. Remote telemetry cannot be turned on. A location you saved earlier is removed. You can set a location again under Settings > System > Location.",
      "confirm_body_nopsram": "Without a location the control has no outdoor temperature from the weather lookup and cannot know where the sun is. Solar gain stays off, and the heating-curve self-tune counts no hours. A location you saved earlier is removed. You can set a location again under Settings > System > Location.",
      "go_back": "Go back",
      "row_label": "Location",
      "row_not_set": "Not set",
      "row_not_used": "Not used",
      "row_change": "Change",
      "row_set": "Set location",
      "row_hint_set": "Remote telemetry and gateway registration, when on, get this rounded to 0.1 degree (about 11 km).",
      "row_hint_unset": "Heating-curve self-tune and sun position need it.",
      "row_hint_off": "You chose not to use a location.",
      "sat_nohours": "<b>No hours counted.</b> The self-tune needs your location to know where the sun is.",
      "sat_off": "Self-tune is off because you chose not to use a location.",
      "saving": "Saving the location on the gateway…"
    },
    "onbsat": {
      "step": "SAT",
      "title": "Smart Autotune Thermostat (SAT)",
      "body": "SAT is an optional control mode that sets the boiler flow temperature automatically. It stays off until it is turned on. Turning it on starts a short setup first.",
      "no": "No, leave it off",
      "yes": "Yes, set up SAT"
    },
    "reg": {
      "chip": "Register gateway",
      "step": "Registration",
      "title": "Register your gateway",
      "intro_finish": "When you finish, and after each firmware update, your browser sends this to the firmware maker:",
      "intro_agree": "If you agree, your browser sends this to the firmware maker, and again after each firmware update:",
      "until": "Nothing is sent unless you agree. You can change this later in Settings > System.",
      "yes": "Agree to registration",
      "no": "No, no registration for statistics",
      "intro_what": "When registration is on, your browser sends this to the firmware maker once, and again after each firmware update:",
      "off_failed": "Could not turn this off. Registration is still on. Try again.",
      "off_unknown": "No answer from the gateway. Registration may still be on. Reload this page to check.",
      "off_failed_row": "Still on. Turn it off in Settings > System.",
      "item_fw": "Firmware version and board type",
      "item_chip": "ESP32-S3 type and memory size",
      "item_net": "Wi-Fi or cable, and whether the board has a network port",
      "item_loc": "Your location, if set, rounded to about 11 km",
      "item_tel": "Whether remote telemetry is allowed",
      "item_id": "The gateway ID, also used by remote telemetry",
      "seen": "The server also sees your internet address, your operating system, and the type, version and language of your browser.",
      "separate": "No heating data is sent with the registration. While remote telemetry is on, your gateway is always registered.",
      "switch": "Register this gateway",
      "ok": "OK",
      "card_title": "Gateway registration",
      "card_hint": "Your browser sends a short list of details after each firmware update. No heating data.",
      "st_done": "Registered with {{version}}",
      "st_wait": "Not sent yet. Your browser keeps trying while this page is open.",
      "st_held": "Not sent yet.",
      "st_off": "Off. No new reports are sent.",
      "remove": "New reports stop when this switch and remote telemetry are both off. To remove earlier ones, turn both off first, then send the gateway ID to the maintainer in a private message on Discord.",
      "keep": "A registration is deleted 24 months after its last report.",
      "locked": "Always on while remote telemetry is on. Turn off remote telemetry to choose this yourself.",
      "note_title": "Your gateway has been registered",
      "note_intro": "Remote telemetry is on, and that now includes the registration. Your browser has sent this to the firmware maker, and does so again after each firmware update:",
      "note_stop": "To stop this, turn off remote telemetry in Settings > System, and check there that gateway registration is off too.",
      "tel_on_wait": "Remote telemetry is on. The registration has not been sent yet; your browser keeps trying while this page is open.",
      "tel_failed": "Your gateway is registered, but remote telemetry could not be turned on. Try again."
    },
    "rtel": {
      "registers": "Yes also registers your gateway first. Your browser then sends the firmware version, the board details, WiFi or cable, your location rounded to about 11 km if you set one, that remote telemetry is on, and the gateway ID to the firmware maker, and again after each firmware update. The server also sees your internet address.",
      "loc_hint": "Yes asks for your location first.",
      "switch_loc_hint": "Needs a location. Turning it on asks for one first.",
      "loc_needed": "Remote telemetry is still off: it needs a location.",
      "title": "Help improve the firmware? (optional)",
      "dlg_intro": "OTGW-firmware is built by volunteers, and we only see the systems we test ourselves. If you say yes, your gateway sends a diagnostic recording to a server of the firmware maker. In essence it does what a capture does when you report a problem, but automatically, without you collecting and sending files.",
      "dlg_why_lead": "Why it matters:",
      "dlg_why": "real data from real homes shows us problems we cannot reproduce on a test bench: boilers that behave differently, unusual set-ups, rare errors. It makes the SAT control and every new version better for everyone.",
      "dlg_sent_lead": "What is sent:",
      "dlg_sent": "the heating measurements and the diagnostic log of the gateway: OpenTherm messages between thermostat and boiler (temperatures including the room temperature, setpoints, flame on or off), the decisions of the SAT control, firmware error and debug lines, and gateway events such as setting changes, MQTT and REST traffic, commands sent to the boiler (also those typed into the gateway's network serial port), and weather and sensor readings. This shows when your heating runs, and so roughly when someone is home. Your settings are sent too: numbers and on/off values as they are, text values only as \"set\" or \"empty\". If you entered a location for the weather feature, it is included rounded to about 11 km.",
      "dlg_kept_lead": "Possibly still in the data:",
      "dlg_kept": "the diagnostic text is cleaned by pattern matching, which is not perfect. A name that the cleaning does not recognise, such as a host name with an unusual ending or a one- or two-letter MQTT user name, can still appear in a diagnostic line.",
      "dlg_masked_lead": "Removed or masked:",
      "dlg_masked": "passwords and tokens are masked, and your Wi-Fi name, the gateway's own MAC address and host name, IP addresses (IPv4 and IPv6), e-mail addresses, the serial numbers of connected sensors, and the MQTT broker, user name, topic prefix and NTP server name are removed from the diagnostic text. Your gateway is recognised by an ID that cannot be traced back to its MAC address. The data is pseudonymous, not anonymous: the ID, the rounded location and the times your heating runs can together point to one household.",
      "dlg_where_lead": "Where and how long:",
      "dlg_where": "the data is stored on a server of the firmware maker (a NAS at the maker's home), not at a telemetry company. The connection is encrypted and passes through Cloudflare's network (a tunnel), which relays it and can technically see it in transit. Data is deleted from the server after 30 days.",
      "dlg_choice_lead": "Your choice:",
      "dlg_choice": "it stays off unless you say yes. You can turn it off at any time under Settings > System > Remote telemetry, and sending stops at once. Data that was already sent stays on the server until it is deleted after 30 days, or sooner if you ask us to delete it: quote the gateway ID shown under Settings > System > Remote telemetry and the maintainer deletes it within 7 days. Answering No here is final: we do not ask again. If you turn it off under Settings instead, we may ask once more after a new release.",
      "toggle": "Send remote telemetry",
      "choose_hint": "Choose Yes or No to finish.",
      "step": "Remote telemetry",
      "no": "No, keep it off",
      "yes": "Yes, help out",
      "badge_on": "Telemetry online",
      "badge_paused": "Telemetry paused",
      "badge_off": "Telemetry offline",
      "badge_title": "Remote telemetry is on. You can turn it off under Settings > System > Remote telemetry.",
      "id_hint": "{{id}}",
      "card_title": "Remote telemetry",
      "switch_hint": "Off unless you say yes. Turning it off stops sending at once, but does not delete data already sent.",
      "what_is_sent": "What is sent",
      "guide_link": "Read the full explanation (opens GitHub)",
      "close": "Close",
      "state_off": "Off",
      "state_on": "On",
      "state_connecting": "On, connecting",
      "state_connected": "On, connected",
      "state_error": "On, last upload failed",
      "status_label": "Status",
      "id_label": "Gateway ID",
      "id_none": "Not available: the gateway could not save it.",
      "id_copy": "Copy",
      "id_copy_aria": "Copy gateway ID",
      "id_copied": "Copied",
      "id_copy_failed": "Select the ID and copy it by hand",
      "consent_label": "Consent",
      "consent_value": "{{date}}, text version {{ver}}",
      "consent_value_date": "{{date}}",
      "consent_value_ver": "text version {{ver}}",
      "delete_hint": "To have your data deleted, first turn off remote telemetry and gateway registration. Then send the ID shown on this page to the maintainer in a private message on Discord. The maintainer deletes all data under that ID within 7 days. Recordings are also deleted automatically after 30 days, and a registration 24 months after its last report.",
      "save_failed": "Could not save ({{reason}}). Try again.",
      "reason_http": "HTTP {{status}}",
      "reason_net": "no connection to the gateway"
    },
    "adv": {
      "pic_none": "No PIC detected: PIC firmware flashing is unavailable in OT-Direct mode.",
      "pic_checking_caps": "Checking device capabilities…",
      "pic_no_files": "No firmware files on device. Use Check for updates, or upload a .hex via the File System tab.",
      "pic_col_name": "Firmware name",
      "pic_col_version": "Version",
      "pic_col_size": "Size",
      "pic_refresh_title": "Re-download latest {{name}}",
      "pic_flash_title": "Flash {{name}} onto the PIC",
      "pic_flash_confirm": "Flash {{name}} onto the PIC?\n\nOn the PIC now: {{current}}\nIn this file: {{version}}\n\nA bad flash can brick the PIC. Keep the power on until it is finished.",
      "pic_delete_title": "Delete {{name}}",
      "pic_delete_confirm": "Delete firmware file {{name}}?",
      "pic_banner_checking": "Checking for updates…",
      "pic_update_available": "PIC firmware update available: {{current}} → {{latest}}",
      "pic_up_to_date": "✓ PIC firmware up to date ({{current}})",
      "pic_update_failed": "Update check failed",
      "pic_mode_gateway": "Gateway",
      "pic_mode_monitor": "Monitor",
      "pic_mode_detecting": "Detecting…",
      "pic_gpio_0": "Input",
      "pic_gpio_1": "Ground",
      "pic_gpio_2": "Vcc",
      "pic_gpio_3": "LED E",
      "pic_gpio_4": "LED F",
      "pic_gpio_5": "Home",
      "pic_gpio_6": "Away",
      "pic_gpio_7": "DS18x20 sensor",
      "pic_gpio_8": "DHW block",
      "pic_led_r": "Receive",
      "pic_led_x": "Transmit",
      "pic_led_t": "Master traffic",
      "pic_led_b": "Slave traffic",
      "pic_led_o": "Remote override active",
      "pic_led_f": "Flame",
      "pic_led_h": "Central heating",
      "pic_led_w": "Hot water",
      "pic_led_c": "Comfort mode",
      "pic_led_e": "Transmission error",
      "pic_led_m": "Maintenance required",
      "pic_led_p": "Raised power mode",
      "pic_dhw_0": "Off",
      "pic_dhw_1": "On",
      "pic_dhw_a": "Auto",
      "pic_dhw_p": "Push once",
      "pic_tsens_o": "Outside temperature",
      "pic_tsens_r": "Return water temperature",
      "pic_spower_l": "Low power",
      "pic_spower_m": "Medium power",
      "pic_spower_h": "High power",
      "pic_spower_n": "Normal power",
      "pic_tdet_c": "Forced: Remeha Celcia 20",
      "pic_tdet_i": "Forced: Remeha iSense",
      "pic_tdet_s": "Forced: Standard thermostat",
      "pic_tdet_d": "Auto-detect (default)",
      "pic_tdet_a": "Auto-detect",
      "pic_reset_b": "Brownout",
      "pic_reset_c": "By command (GW=R)",
      "pic_reset_e": "External reset",
      "pic_reset_l": "Stuck in loop",
      "pic_reset_o": "Stack overflow",
      "pic_reset_p": "Power-on",
      "pic_reset_s": "Serial BREAK",
      "pic_reset_u": "Stack underflow",
      "pic_reset_w": "Watchdog timer",
      "pic_high": "High",
      "pic_low": "Low",
      "pic_on": "On",
      "pic_off": "Off",
      "pic_tweak_ignore": "Ignore transitions: {{state}}",
      "pic_tweak_highbyte": "Override in high byte: {{state}}",
      "pic_ovr_none": "No override",
      "pic_ovr_temp": "Temporary override to {{temp}} °C",
      "pic_ovr_const": "Constant override to {{temp}} °C",
      "pic_ovr_temp_pending": "Temporary override to {{temp}} °C (not yet accepted by the thermostat)",
      "pic_ovr_const_pending": "Constant override to {{temp}} °C (not yet accepted by the thermostat)",
      "pic_ovr_clearing": "Override being cleared",
      "pic_vref_level": "Level {{level}}",
      "pic_vref_detail": "Level {{level}} (F88: {{f88}} V / F1847: {{f1847}} V)",
      "pic_grp_firmware": "Firmware",
      "pic_row_fwver": "PIC firmware version",
      "pic_row_mode": "Gateway/Monitor mode",
      "pic_grp_active": "Active state",
      "pic_row_setpoint": "Setpoint override",
      "pic_row_setback": "Setback temperature",
      "pic_row_dhw": "DHW override",
      "pic_grp_hw": "Hardware config",
      "pic_row_gpio": "GPIO functions",
      "pic_row_gpiost": "GPIO states",
      "pic_row_led": "LED functions",
      "pic_row_tweaks": "Tweaks",
      "pic_row_tsens": "Temp sensor",
      "pic_row_spower": "Smart power",
      "pic_row_tdet": "Thermostat detect",
      "pic_grp_diag": "Diagnostics",
      "pic_row_build": "Build date",
      "pic_row_clock": "Clock speed",
      "pic_row_reset": "Reset cause",
      "pic_row_interval": "Standalone interval",
      "pic_row_vref": "Voltage reference",
      "pic_missing_one": "{{count}} setting not read yet or not supported by this PIC firmware (a full PR= readout takes about 45 s).",
      "pic_missing_other": "{{count}} settings not read yet or not supported by this PIC firmware (a full PR= readout takes about 45 s).",
      "pic_none_available": "No PIC settings available",
      "pic_reading": "Reading PR= values…",
      "pic_read_failed": "Failed to read PIC settings",
      "pic_flash_starting": "Starting flash of {{name}}…",
      "pic_flash_start_failed": "Flash failed to start",
      "pic_flash_nostatus_poll": "No status from the device yet, still polling…",
      "pic_flash_nostatus": "No flash status from the device; check the PIC version once it settles",
      "pic_flash_progress": "Flashing {{name}}: {{percent}}%",
      "pic_flash_waiting": "Waiting for the flash to start…",
      "pic_flash_complete": "Flash complete",
      "pic_flash_complete_file": "Flash complete: {{name}}",
      "pic_flash_error": "Error: {{reason}}",
      "pic_flash_not_started": "the flash did not start",
      "pic_flash_failed": "the flash failed",
      "pic_flash_lost": "Lost contact during flash (device may be rebooting)",
      "pic_downloading": "Downloading {{name}}…",
      "fs_read_failed": "Failed to read the file system.",
      "fs_retry": "Retry",
      "fs_crumb": "Current directory: {{path}}",
      "fs_crumb_truncated": "Current directory: {{path}}  · list truncated",
      "fs_download": "Download",
      "fs_delete": "Delete",
      "fs_usage": "used {{used}} of {{total}}, {{free}} free",
      "fs_upload_hint": "{{free}} free · files land in the current directory.",
      "fs_delete_confirm": "Delete {{name}} from the file system? This cannot be undone.",
      "fs_deleted": "Deleted {{name}}",
      "fs_not_authorized": "Not authorized: open classic /FSexplorer to sign in first",
      "fs_delete_failed_status": "Delete failed: {{status}}",
      "fs_delete_failed": "Delete failed",
      "fs_choose_file": "Choose a file to upload first",
      "fs_uploaded": "Uploaded {{name}}",
      "fs_upload_failed_status": "Upload failed: {{status}}",
      "fs_upload_failed": "Upload failed",
      "sys_reboot_confirm": "Reboot the OTGW device now? The Web UI will be unavailable for a few seconds.",
      "sys_reboot_powercut": "This board cannot restart from the web page. Remove the power for 10 seconds, then switch it on again. Do not use the reset button. Unplug a USB cable too.",
      "sys_update_usb": "This board cannot be updated over Wi-Fi. Update it over USB with flash_otgw.\n\nSave a copy of the settings first. Choose Update, not Factory reset. Updating the web files clears the settings and the board choice.\n\nAfter the update, unplug the USB cable and remove the power for 10 seconds. Then choose the DIYLESS board again, save, wait 10 seconds and remove the power for 10 seconds again.",
      "sys_board_unknown": "The gateway has not answered yet. Try again in a moment.",
      "sys_rebooting": "Device is rebooting…",
      "sys_reboot_failed": "Reboot failed: {{status}}",
      "sys_wifi_confirm": "Reset Wireless settings?\n\nThis CLEARS the stored Wi-Fi network and reboots the device into AP-mode setup. You will have to reconnect it to your network afterwards.",
      "sys_wifi_confirm_powercut": "Reset Wireless settings?\n\nThis CLEARS the stored Wi-Fi network. This board cannot restart from the web page. After you confirm, wait 10 seconds, remove the power for 10 seconds, then switch it on again. It then starts in AP-mode setup, and you have to reconnect it to your network.",
      "sys_wifi_cleared": "Wi-Fi cleared: rebooting into AP-mode setup…",
      "sys_wifi_cleared_powercut": "Wi-Fi cleared: remove the power for 10 seconds, then switch it on again.",
      "sys_reset_failed": "Reset failed: {{status}}"
    },
    "conn": {
      "st_ok": "Connected",
      "st_warn": "Degraded",
      "st_down": "Disconnected",
      "st_off": "Off",
      "st_connecting": "Connecting",
      "st_not_connected": "Not connected",
      "st_unknown": "Unknown",
      "st_mode": "Mode",
      "ws_name": "Live link",
      "ws_exp": "This page has a live link to the gateway. The log updates in real time.",
      "ws_fix": "Live link dropped: the page is reconnecting; data may be paused.",
      "mode_name": "Gateway mode",
      "mode_exp": "Gateway actively rewrites OT messages (lets the UI set temperatures); Monitor passively observes only.",
      "mqtt_name": "MQTT broker",
      "mqtt_exp": "Connected to the broker; the online (birth) message is published.",
      "mqtt_fix": "Cannot reach the broker. Check address, port and credentials.",
      "wifi_name": "Wi-Fi",
      "wifi_exp": "The gateway is on your network.",
      "wifi_fix": "Weak or no signal. Move the device or add a repeater.",
      "boiler_name": "Boiler",
      "boiler_exp": "The boiler (OT slave) is answering.",
      "boiler_fix": "Boiler not answering: check the OT wiring / boiler power.",
      "therm_name": "Thermostat",
      "therm_exp": "The room thermostat (OT master) is talking to the gateway.",
      "therm_fix": "No frames from the thermostat. Check the OT wiring.",
      "ot_name": "OpenTherm interface",
      "ot_exp": "The active OpenTherm command interface (PIC gateway or OT-Direct).",
      "ot_fix": "No OT interface available. Check the hardware / board mode.",
      "ntp_name": "Time (NTP)",
      "ntp_exp": "The clock is synced; timestamps and time-to-thermostat are correct.",
      "ntp_fix": "No time sync: check the NTP server and internet access.",
      "api_name": "REST API",
      "api_detail": "polling",
      "api_exp": "Values on this page are fetched from the device API.",
      "issues_one": "{{count}} connection issue",
      "issues_other": "{{count}} connection issues",
      "degraded": "{{count}} degraded",
      "all_ok": "All systems connected",
      "health_title": "Connectivity health: open the Connection map",
      "go": "· Connection ›",
      "mode_gateway": "Gateway",
      "mode_monitor": "Monitor",
      "mode_detecting": "Detecting…",
      "mode_na": "N/A",
      "mode_unknown": "Unknown",
      "status_title": "{{state}} · {{mode}} mode",
      "hostname_fallback": "device",
      "upd_new": "New version available: {{ver}}",
      "upd_install": "Install",
      "upd_usb": "Update over USB with flash_otgw",
      "upd_dismiss": "Hide until a newer version",
      "upd_ask_title": "Check for new versions?",
      "upd_ask_body": "The web UI can show a notice when a newer firmware is on GitHub. For that, your browser asks api.github.com at most every 6 hours; the gateway itself sends nothing. You can change this later in Settings.",
      "upd_ask_yes": "Yes, check",
      "upd_ask_no": "No",
      "ip_static": "static",
      "tip_eth": "IP {{ip}} ({{mode}}) · Wired",
      "tip_ap": "IP {{ip}} · AP mode",
      "tip_wifi": "IP {{ip}} ({{mode}}) · Wi-Fi {{ssid}}"
    },
    "core": {
      "skip_to_content": "Skip to content",
      "nav_main": "Main",
      "nav_settings_sections": "Settings sections",
      "sat_switch_name": "SAT",
      "theme_to_light": "Switch to light theme",
      "theme_to_dark": "Switch to dark theme",
      "theme_light": "Light",
      "theme_dark": "Dark",
      "theme_group": "Theme",
      "view_system": "System view",
      "view_glance": "At a glance",
      "view_mission": "Mission control",
      "clock_device": "Device time {{date}} (device timezone)",
      "clock_browser": "Browser time (device time not read yet)",
      "fs_mismatch": "The web files do not match the firmware (firmware {{fw}}, web files {{fs}}).",
      "fs_unknown": "unknown",
      "fs_flash_link": "Repair them on the update page",
      "worker_start_failed": "Weather and webhook could not start. The gateway keeps trying by itself. If you still see this message when you reload the page a few minutes later, a restart usually helps.",
      "fs_flash_usb": "Repair them over USB with flash_otgw. Save a copy of the settings first. Choose Update, not Factory reset. Updating the web files clears the settings and the board choice."
    },
    "graph": {
      "series_flow": "boiler",
      "series_ret": "return",
      "series_ch_set": "control setpoint",
      "series_room_set": "thermostat setpoint",
      "series_sat_target": "SAT target",
      "series_sat_room": "SAT room",
      "series_room": "room",
      "series_room_thermostat": "room (thermostat)",
      "sat_room_note": "SAT uses {{temp}} ({{source}}). The graph shows the thermostat reading.",
      "series_outside": "outside",
      "series_dhw": "DHW temperature",
      "series_mod": "modulation",
      "series_flame": "flame",
      "series_dhw_on": "DHW mode",
      "series_ch": "boiler CH mode",
      "on": "on",
      "off": "off",
      "no_data": "no data",
      "room_no_reading": "Room temperature: no reading",
      "legend_toggle": "Show / hide",
      "mark_lost": "live link lost",
      "mark_back": "live link back",
      "mark_reboot": "gateway restarted",
      "mark_tip_lost": "The live connection to the gateway dropped here (a sleeping tab or a Wi-Fi hiccup does the same). Not a restart.",
      "mark_tip_back": "The live connection to the gateway came back here. Not a restart.",
      "mark_tip_reboot": "The gateway restarted: its boot counter went up, seen when the live connection came back.",
      "conn_pic_link": "PIC link",
      "conn_ot_interface": "OpenTherm interface",
      "conn_connected": "connected",
      "conn_checking": "checking…",
      "conn_not_connected": "not connected",
      "conn_therm_absent": "not connected",
      "conn_disabled_in_settings": "disabled in settings",
      "conn_disabled": "disabled",
      "conn_time_syncing": "time syncing",
      "conn_ws_streaming": "WebSocket · streaming",
      "conn_ws_connecting": "WebSocket · connecting…",
      "conn_ws_reconnecting": "WebSocket · reconnecting…",
      "conn_ws_paused": "WebSocket · paused after repeated drops",
      "conn_ws_resume": "Reconnect",
      "conn_ws_paused_hint": "The page stopped retrying to protect the gateway. Values still update by polling. Press Reconnect to try again.",
      "conn_no_link": "no link",
      "conn_seen_ago": "seen {{s}}s ago",
      "conn_role_recency": "{{role}} · {{recency}}",
      "conn_role_master": "master",
      "conn_role_slave": "slave",
      "conn_mode_gateway": "GATEWAY MODE",
      "conn_mode_monitor": "MONITOR MODE",
      "conn_mode_no_pic": "NO PIC",
      "conn_mode_other": "MODE: {{mode}}",
      "otd_running_now": "Running now: {{mode}}.",
      "otd_running_master": "Running now: {{mode}} (no thermostat seen at boot).",
      "otd_master_waits": "Running now: {{mode}}, because a thermostat is connected. Master mode does not start while it is connected.",
      "otd_master_waits_how": "To run Master mode with a thermostat wired, first switch off \"{{setting}}\"; the thermostat then gets no answer.",
      "otd_master_later": "Running now: {{mode}}. Master mode starts again after a restart without a thermostat, or when you switch now.",
      "otd_switch_to": "Switch to {{mode}}",
      "otd_row_mode": "Mode",
      "otd_row_ot_bus": "OT bus",
      "otd_row_thermostat": "Thermostat",
      "otd_row_boiler": "Boiler",
      "otd_row_stepup": "Step-up",
      "otd_row_schedule": "Schedule (active / total)",
      "otd_row_overrides": "Active overrides",
      "otd_online": "Online",
      "otd_offline": "Offline",
      "otd_connected": "Connected",
      "otd_none": "None",
      "otd_active": "Active",
      "otd_idle": "Idle",
      "otd_off": "Off",
      "otd_on": "On",
      "otd_schedule_disabled": "({{n}} disabled)",
      "otd_clear": "Clear",
      "otd_write": "Write",
      "otd_what_cs": "control setpoint",
      "otd_what_cooling": "cooling control",
      "otd_what_ch2": "CH2 setpoint",
      "otd_what_mm": "max modulation",
      "otd_what_room_setpoint": "room setpoint",
      "otd_what_dhw": "DHW setpoint",
      "otd_what_max_ch": "max CH setpoint",
      "otd_cmd_bs_or_mqtt": "BS or MQTT",
      "otd_cmd_refused": "{{cmd}} was refused (HTTP {{status}})",
      "otd_cmd_failed": "{{cmd}} could not be sent",
      "otd_sat_controls": "SAT controls this while SAT is enabled; switch SAT off to clear it.",
      "otd_remote_row": "Room setpoint override ({{cmd}}, {{mode}})",
      "otd_mode_temporary": "temporary",
      "otd_mode_constant": "constant",
      "otd_remote_waiting": "waiting for the thermostat to read it",
      "otd_remote_accepted": "accepted by the thermostat",
      "otd_remote_offered": "offered to the thermostat",
      "otd_no_overrides": "No active overrides"
    },
    "h_home": {
      "hdr_host_title": "Hostname · firmware version",
      "hdr_net_title": "Network connection",
      "hdr_status_title": "Connectivity status",
      "conn_strip_title": "Connectivity: tap for details",
      "sim_title": "Simulation active: values may be replayed, not live from the boiler",
      "sim_badge": "SIMULATION",
      "lang_title": "Language",
      "nav_home_sub": "opening page",
      "nav_sat_sub": "thermostat · control · technical",
      "nav_monitor_sub": "log · stats · support · graph · connection",
      "nav_settings_sub": "grouped & scannable",
      "nav_advanced_sub": "pic · debug · files · system",
      "nav_advanced_sub_otd": "debug · files · system",
      "nav_credits_sub": "makers · libraries · community",
      "nav_diagnose": "Diagnose",
      "nav_diagnose_sub": "PIC test menu",
      "viewpick_title": "Choose home view",
      "viewpick_lead": "View:",
      "view_a_name": "System view",
      "view_a_sub": "the heating system, live",
      "view_b_name": "At a glance",
      "view_b_sub": "phone-first, one dial",
      "view_c_name": "Mission control",
      "view_c_sub": "live strip chart + raw bus",
      "appl_boiler": "Boiler",
      "appl_hp": "Heat pump",
      "ovr_badge_title": "The gateway is injecting values onto the OT bus. Click for detail",
      "ovr_badge_suffix_one": "override",
      "ovr_badge_suffix_other": "overrides",
      "schem_aria": "Live diagram of the heating system",
      "svg_dhw": "DHW",
      "svg_outside": "OUTSIDE",
      "svg_modulation": "MODULATION",
      "svg_flow": "FLOW →",
      "svg_return": "← RETURN",
      "svg_room": "ROOM",
      "svg_space_heating": "SPACE HEATING",
      "tile_flame": "Flame",
      "tile_heating": "Heating",
      "tile_dhw": "Hot water",
      "tile_fault": "Fault",
      "dial_aria": "Room temperature dial",
      "target_down": "Lower target",
      "target_up": "Raise target",
      "stat_boiler": "Boiler",
      "stat_pressure": "Pressure",
      "stat_modulation": "Modulation",
      "stat_dhw": "Hot water",
      "leg_flow": "flow",
      "leg_return": "return",
      "leg_setpoint": "setpoint",
      "leg_modulation": "modulation",
      "strip_aria": "Live flow/return/setpoint/modulation strip chart",
      "ticker_aria": "Live OpenTherm frames"
    },
    "h_mon": {
      "cmd_aria": "OTGW command",
      "cmd_ph": "Command, e.g. PS=1, TT=20.5, GW=1",
      "cmd_send": "Send",
      "conn_boiler": "Boiler",
      "conn_broker": "Broker → HA",
      "conn_browser": "This browser",
      "conn_lg_down_d": "link down",
      "conn_lg_down_t": "Disconnected",
      "conn_lg_mode_d": "a setting, not health",
      "conn_lg_mode_t": "Mode",
      "conn_lg_off_d": "disabled in settings, or not expected in this mode",
      "conn_lg_off_t": "Off",
      "conn_lg_ok_d": "link up, data recent",
      "conn_lg_ok_t": "Connected",
      "conn_lg_unknown_d": "not determined yet",
      "conn_lg_unknown_t": "Unknown",
      "conn_lg_warn_d": "up but impaired / stale",
      "conn_lg_warn_t": "Degraded",
      "conn_live": "live",
      "conn_map_aria": "Connectivity map",
      "conn_otbus": "OT bus",
      "conn_ovr_aria": "Active gateway overrides: click for detail",
      "conn_router": "Router",
      "conn_thermostat": "Thermostat",
      "graph_aria": "Temperatures, modulation and flame/DHW/CH graph",
      "graph_autocsv": "Auto-CSV",
      "graph_autocsv_title": "Auto-save a CSV every 5 minutes",
      "graph_autopng": "Auto-PNG",
      "graph_autopng_title": "Auto-save a PNG every 5 minutes",
      "graph_flame": "flame",
      "graph_dhw": "DHW",
      "graph_ch": "CH",
      "graph_temps": "temperatures",
      "graph_lane_on": "on",
      "graph_lane_off": "off",
      "graph_win_10m": "10 min",
      "graph_win_1h": "1 hour",
      "graph_win_4h": "4 h",
      "graph_win_24h": "24 h",
      "graph_win_7d": "7 days",
      "graph_marks": "Disconnects",
      "graph_marks_title": "Show where the live connection dropped (red) and came back (green)",
      "log_aria": "Live OpenTherm log",
      "log_autodl": "Auto-download",
      "log_autodl_title": "Download the log automatically every 15 minutes",
      "log_autoscroll": "Auto-scroll",
      "log_capture": "Capture",
      "log_capture_title": "Capture: keep up to 200,000 lines (about a day) for Download instead of the last 2,000",
      "log_clear": "Clear",
      "log_download": "Download",
      "log_filter_ph": "Filter frames… (e.g. 19, Boiler, DHW)",
      "log_lines": "Lines:",
      "log_rate": "Rate:",
      "log_sat_only": "SAT only",
      "log_sat_only_title": "Show only SAT narration lines",
      "log_stream": "Stream to file",
      "log_timestamps": "Timestamps",
      "otd_action_aria": "Override action",
      "otd_apply": "Apply",
      "otd_cm": "CM · Clear modifier",
      "otd_cr": "CR · Clear stored response",
      "otd_ki": "KI · Mark known ID",
      "otd_msgid_aria": "OpenTherm message ID",
      "otd_overrides": "OT-Direct overrides",
      "otd_ovr_hint": "Set or clear stored responses / response modifiers on the direct OpenTherm bus.",
      "otd_rm": "RM · Set response modifier",
      "otd_sr": "SR · Set stored response",
      "otd_status": "OT-Direct status",
      "otd_ui": "UI · Mark unknown ID",
      "otd_value_aria": "Override value (hex)",
      "sat_bench_sim": "Bench simulation",
      "sat_beta_dismiss": "Dismiss for this session",
      "sat_ch_title": "Central Heating Settings",
      "sat_ctrl_status": "Control status",
      "sat_curve_title": "Heating curve",
      "sat_cycle_title": "Burner cycle mode",
      "sat_change_loc": "Change location",
      "sat_dhw_enable": "DHW enable (HW=)",
      "sat_dhw_enable_aria": "DHW enable",
      "sat_dhw_hint": "SAT sends this setpoint to the boiler only while standalone DHW control is on.",
      "sat_dhw_setpoint": "DHW setpoint",
      "sat_dhw_standalone": "Standalone DHW control",
      "sat_dial_aria": "Room thermostat",
      "sat_discard": "Discard",
      "sat_ext": "External sensors",
      "sat_zones": "Extra rooms (zones)",
      "sat_health": "Health",
      "sat_hist_hint": "SAT target and PID output since this page was opened. Full boiler history:",
      "sat_hist_link": "Monitor › Graph",
      "sat_hw_title": "Hot water",
      "sat_loop_live": "live",
      "sat_loop_title": "SAT control loop",
      "sat_lower": "lower target",
      "sat_markers": "Calibration markers",
      "sat_markers_hint": "click the curve to add",
      "sat_max_flow": "Max flow setpoint",
      "sat_max_hint": "SAT never sends a flow setpoint above this. Until you move the slider SAT uses 62 °C (50 °C underfloor) and sends nothing to the boiler; a chosen value is also sent to the boiler (SH=). Max relative modulation caps the modulation SAT sends (MM=); 100 % is no cap. Some boilers ignore it.",
      "sat_max_mod": "Max relative modulation",
      "sat_nodata": "SAT status is unavailable on this device.",
      "sat_ot_lost": "SAT paused: no OpenTherm connection, the boiler is back under normal control",
      "sat_outside_missing": "SAT paused: no outside temperature for 1 hour, your thermostat controls the boiler",
      "sat_pid": "PID controller",
      "sat_presets": "Presets",
      "sat_presets_hint": "Pick a preset or set the temperature. SAT works out the boiler.",
      "sat_push_refused": "The thermostat refuses the pushed setpoint (it keeps its own value).",
      "sat_flow_no_slot": "This thermostat never asks for the flow temperature and leaves the gateway no room to ask, so SAT cannot regulate here.",
      "sat_cs_not_delivered": "SAT's flow setpoint does not reach the boiler: the thermostat sends no control setpoint (OpenTherm MsgID 1) that the gateway can replace. SAT only switches the heating on and off.",
      "sat_cycles24": "Burner cycles",
      "sat_cycles24_sub": "last 24 h",
      "sat_pwm": "PWM & cycle tracking",
      "sat_pwm_phases": "PWM ON phases: asked vs done",
      "sat_raise": "raise target",
      "sat_rerun_setup": "Re-run setup",
      "sat_rerun_setup_hint": "Starts the setup wizard again. Your current settings stay until you finish it.",
      "sat_room_lost": "Room temperature lost: heating on the curve only",
      "sat_room_old": "The room temperature sent over MQTT or REST is too old and is not used. Let your sensor repeat its value, for example every minute.",
      "sat_save": "Save settings",
      "sat_setup_title": "Setup wizard",
      "sat_rail_aria": "SAT settings sections",
      "sat_topic_dirty": "Unsaved changes in this section",
      "sat_topic_system": "System & boiler",
      "sat_topic_system_short": "System",
      "sat_topic_system_desc": "What you heat with: the appliance type and the boiler figures SAT calculates from.",
      "sat_topic_rooms": "Rooms & sensors",
      "sat_topic_rooms_short": "Rooms",
      "sat_topic_rooms_desc": "Where SAT reads the room temperature, and which extra rooms it controls.",
      "sat_topic_thermostat": "Thermostat & presets",
      "sat_topic_thermostat_short": "Thermostat",
      "sat_topic_thermostat_desc": "How SAT works with your thermostat, and the temperatures behind the presets.",
      "sat_topic_weather": "Weather & sun",
      "sat_topic_weather_short": "Weather",
      "sat_topic_weather_desc": "Outside conditions: location, summer mode, open windows and solar gain.",
      "sat_topic_heating": "Heating curve & burner",
      "sat_topic_heating_short": "Heating",
      "sat_topic_heating_desc": "The heating curve, how SAT cycles the burner, and PV boost.",
      "sat_topic_extras": "Extras",
      "sat_topic_extras_desc": "Simulation, and any setting a newer firmware adds.",
      "sat_sim_link": "Change in SAT Settings",
      "sat_sim": "Simulation & diagnostics",
      "sat_smart": "Smart features",
      "sat_tile_outside": "Outside",
      "sat_tile_room": "Room",
      "sat_tile_setpoint": "Boiler setpoint",
      "sat_tile_setpoint_tag": "SAT → boiler",
      "sat_tile_target": "Target",
      "sat_unsaved_one": "unsaved change",
      "sat_unsaved_other": "unsaved changes",
      "sat_weather": "Weather",
      "stats_filter_ph": "Filter by name or msg id…",
      "stats_overrides": "Active gateway overrides",
      "stats_th_count": "Count",
      "stats_th_desc": "Description",
      "stats_th_dir": "Direction",
      "stats_th_interval": "Interval",
      "stats_th_value": "Value",
      "stats_unique": "Unique msgIDs:",
      "stats_unsupported": "Boiler unsupported messages",
      "sup_boiler": "Boiler only",
      "sup_both": "Thermostat + boiler",
      "sup_hint": "Click (or tap) a cell to pin its decoded message details.",
      "sup_map_aria": "OpenTherm message ID support map",
      "sup_never": "Never seen",
      "sup_observed": "Observed:",
      "sup_observed_of": "/ 128 msgIDs",
      "sup_therm": "Thermostat only",
      "sup_unsup": "Boiler: not supported",
      "sv_control": "Control",
      "sv_control_sub": "operational",
      "sv_tech": "Technical",
      "sv_tech_sub": "the control loop",
      "sv_settings": "SAT Settings",
      "sv_settings_sub": "all settings",
      "sv_thermo": "Thermostat",
      "sv_thermo_sub": "simple",
      "tab_conn": "Connection",
      "tab_graph": "Graph",
      "tab_log": "Log",
      "tab_stats": "Statistics",
      "tab_support": "OT Support",
      "tab_values": "Values",
      "val_count": "Values:",
      "val_filter_ph": "Filter values… (e.g. temperature, S0, 28FF)",
      "val_view_table": "Table",
      "val_view_grid": "Grid",
      "val_hint": "Grey rows have no data yet or have not changed for 2 minutes. Use ✎ next to a 1-Wire sensor to give it a label (max 16 characters, empty clears it).",
      "val_ps": "PS=1 summary mode",
      "val_ps_title": "The PIC sends a summary (PS=1) instead of frames; values are polled",
      "val_th_change": "Last change",
      "val_th_name": "Name",
      "val_th_unit": "Unit",
      "val_th_value": "Value"
    },
    "h_set": {
      "discard": "Discard",
      "save": "Save settings",
      "about_otgw": "OTGW makers",
      "about_software": "Software we build upon",
      "about_schelte": "Designed the",
      "about_schelte2": "and its PIC firmware.",
      "about_tim": "Designed the hardware of the Original OTGW board from Nodo Shop and the OTGW32 PCB.",
      "about_george": "Designed the SAT algorithm.",
      "about_george_code": "The SAT code in this firmware was written by Robert van den Breemen, Claude and George Ntellas.",
      "about_alex": "Developed the original",
      "about_alex_link": "SAT component for Home Assistant",
      "about_alex2": ", which the SAT controller in 2.0 is ported from.",
      "contrib_title": "Community",
      "contrib_sub": "Thank you to everyone who built, tested and supported this firmware over the years. Most contributions first.",
      "contrib_code": "Code on GitHub",
      "contrib_community": "Discord",
      "contrib_more": "And everyone in the community who reports issues, tests betas and helps others.",
      "about_makers": "Makers",
      "about_maker_role": "Author and maintainer of this independent open-source firmware.",
      "about_ai_role": "Built with help from AI coding assistants (GitHub Copilot, Claude Code, OpenAI Codex) under Robert's direction and review.",
      "about_nodo": "Sells the",
      "about_nodo_link": "OpenTherm Gateway kit",
      "about_ihor": "Wrote the OpenTherm library used for OT-Direct.",
      "about_bert": "Wrote espMqttClient, the MQTT client.",
      "about_jens": "Wrote FSexplorer, the file explorer.",
      "about_robr": "Wrote the S0 pulse counter.",
      "about_libs": "And the authors of the open-source libraries the firmware is built on, among them AsyncTCP, ESPAsyncWebServer, NimBLE-Arduino, WiFiManager, SSD1306Ascii, OneWire, DallasTemperature, AceTime, AceSorting and EthernetESP32.",
      "contrib_full": "Full list of contributors",
      "search_ph": "Search settings… (e.g. broker, ntp, pin)",
      "load_failed": "The settings could not be loaded.",
      "unsaved_suffix_one": "unsaved change",
      "unsaved_suffix_other": "unsaved changes",
      "tab_pic": "PIC firmware",
      "tab_debug": "Debug Information",
      "tab_files": "File System",
      "tab_system": "System",
      "pic_none": "No PIC detected: PIC firmware flashing is unavailable in OT-Direct mode.",
      "pic_device": "PIC Device",
      "pic_type": "PIC Type",
      "pic_fwver": "PIC Firmware Version",
      "pic_check": "Check for updates",
      "pic_ready": "Ready to flash",
      "gw_title": "Gateway settings",
      "gw_sub": "· cached PR= values",
      "rec_title": "Diagnostic recording",
      "rec_sub": "· stays on this gateway until you download it",
      "sys_actions": "System Actions",
      "sys_actions_sub": "· device-wide",
      "no_crash": "✓ No crash logs recorded since last boot.",
      "loading": "Loading…",
      "rec_start": "Start",
      "rec_stop": "Stop",
      "rec_download": "Download (.bin)",
      "rec_note": "Records OpenTherm frames, commands, MQTT values and setting changes in RAM; passwords are never recorded. Decode on a PC with scripts/diag_decode.py.",
      "raw_dump": "Raw debug dump (/api/v2/debug)",
      "fs_title": "File system (LittleFS)",
      "fs_upload_legend": "Upload file",
      "fs_upload": "Upload",
      "fs_hint": "Files land in the current directory.",
      "fs_classic": "Open classic /FSexplorer ›",
      "dev_status": "Device status",
      "conn_title": "Live WebSocket link to the gateway",
      "mode_title": "Current OpenTherm rewrite mode",
      "sim_title": "Simulation active: OT replay / sensor simulation",
      "simulation": "SIMULATION",
      "dev_note": "Live gateway link, current OT-rewrite mode, and simulation state.",
      "act_update": "Update Firmware",
      "act_reboot": "ReBoot",
      "act_wizard": "Run setup wizard",
      "act_sat": "Run SAT setup",
      "act_resetwifi": "Reset Wireless",
      "act_home": "Home",
      "act_update_desc": "OTA sketch / filesystem upload",
      "act_update_desc_usb": "over USB with flash_otgw, not over Wi-Fi",
      "act_reboot_desc": "restart the device",
      "act_reboot_desc_powercut": "remove the power for 10 seconds",
      "act_resetwifi_desc": "clear Wi-Fi & reboot into AP-mode setup",
      "act_resetwifi_desc_powercut": "clear Wi-Fi, then remove the power for 10 seconds",
      "act_home_desc": "back to the dashboard",
      "diag_title": "PIC diagnose",
      "diag_sub": "interactive test menu on the PIC serial line",
      "diag_desc": "The PIC is running diagnostic firmware, so it offers a test menu instead of speaking OpenTherm. Type a test number and press Enter. The menu reads a whole line, so send one number at a time.",
      "diag_ph": "Test number, then Enter (empty Enter ends a running test)",
      "diag_input_aria": "Diagnose test number",
      "diag_send": "Send",
      "diag_out_aria": "PIC diagnose output",
      "diag_notes": "What happens next differs per test. Tests 1, 2 and 3 keep running until you press Enter with the box empty, and test 1 produces no output at all while it runs, so a quiet screen is normal there. Test 5 ends by asking you for a reference voltage setting. Test 4 needs a loop between the two interfaces, and is the one test that interrupts communication between thermostat and boiler. Which connections each test needs, and how to read its results, is described on",
      "diag_link": "Schelte Bron's diagnostic firmware page",
      "toast_saved": "Settings saved"
    },
    "home": {
      "injected_value_tip": "This value is being injected onto the OT bus by the gateway",
      "ovr_label": "Override",
      "ovr_old": "Override {{value}}, last seen {{min}} min ago",
      "ovr_badge_old": "Last seen override",
      "ovr_measured": "measured {{value}}",
      "ovr_thermostat_asks": "thermostat asks {{value}}",
      "status_fault": "Fault reported: check the appliance display.",
      "status_dhw_charging": "Hot water demand · charging the tank",
      "status_dhw_running": "Hot water running · tap open",
      "status_heating_flame": "Heating · flame on",
      "status_heating_flame_mod": "Heating · flame on · {{pct}}% modulation",
      "status_heating_compressor": "Heating · compressor on",
      "status_heating_compressor_mod": "Heating · compressor on · {{pct}}% modulation",
      "status_idle_flame": "Heating idle · pump running, flame off",
      "status_idle_compressor": "Heating idle · pump running, compressor off",
      "status_standby": "Standby · everything quiet",
      "status_waiting": "Waiting for data from the gateway…",
      "status_no_boiler": "No boiler connected",
      "status_check_conn": "Check connection ›",
      "setpoint_set": "set {{temp}}",
      "setpoint_set_thermostat": "set {{target}} (thermostat {{thermostat}})",
      "room_sat_tip": "Room temperature SAT controls on ({{src}}); the thermostat reports {{thermostat}}",
      "room_sat_label": "ROOM · SAT",
      "room_thermostat_sub": "thermostat reads {{temp}} · via {{source}}",
      "room_thermostat_none": "thermostat: no reading",
      "tag_compressor": "COMPRESSOR",
      "tag_modulation": "MODULATION",
      "lcd_fault": "FAULT",
      "lcd_idle": "{{lead}} idle",
      "lcd_lead_ch": "CH",
      "lcd_lead_hp": "HP",
      "lcd_dhw": "DHW {{temp}}°",
      "lcd_dhw_flow": "Boiler flow {{temp}}°",
      "dhw_flow_label": "boiler flow (no DHW sensor)",
      "dhw_flow_strip": "Boiler flow",
      "dhw_flow_aria": "Boiler flow {{temp}} degrees, no DHW sensor",
      "dhw_flow_chip": "FLOW, NO SENSOR",
      "lcd_standby": "STANDBY",
      "tile_compressor": "Compressor",
      "tile_flame": "Flame",
      "on": "ON",
      "off": "OFF",
      "fault": "FAULT",
      "ok": "OK",
      "chip_flow": "Flow",
      "chip_return": "Return",
      "chip_dhw": "DHW",
      "chip_pressure": "Pressure",
      "chip_room": "Room",
      "chip_outside": "Outside",
      "target": "target {{temp}}",
      "dhw_charging": "charging",
      "dhw_running": "running",
      "dhw_standby": "standby",
      "outside_firmware": "Outside {{temp}} · OTGW firmware",
      "cell_flow": "FLOW",
      "cell_return": "RETURN",
      "cell_dhw": "DHW",
      "cell_room": "T ROOM",
      "cell_room_set": "ROOM SET",
      "cell_outside": "T OUTSIDE",
      "cell_modulation": "MODULATION",
      "cell_ch_setpoint": "CH SETPOINT",
      "cell_pressure": "PRESSURE",
      "cell_flame": "FLAME",
      "cell_status": "STATUS"
    },
    "lang": {
      "label": "Language",
      "online": "online"
    },
    "nav": {
      "home": "Home",
      "sat": "SAT",
      "monitor": "Monitor",
      "settings": "Settings",
      "advanced": "Advanced",
      "credits": "Credits"
    },
    "sat": {
      "loc_ptr_btn": "Settings",
      "loc_ptr_btn_aria": "Open in Settings",
      "loc_ptr_hint_set": "Set under Settings › Location.",
      "loc_ptr_hint_unset": "Weather and sun position need it. Set it under Settings › Location.",
      "loc_ptr_hint_off": "You chose not to use a location. Change it under Settings › Location.",
      "back": "Back",
      "continue": "Continue",
      "cancel": "Cancel",
      "not_now": "Not now",
      "retry": "Retry",
      "get_started": "Get started",
      "heat_pump": "Heat pump",
      "auto": "Auto",
      "step_of": "Step {{n}} of {{total}}",
      "discover_assign": "Assign",
      "discover_ignore": "Ignore",
      "discover_dismiss": "Dismiss",
      "discover_view": "View",
      "discover_ble_new_one": "New BLE sensor discovered",
      "discover_ble_new_other": "{{count}} new BLE sensors discovered",
      "discover_ble_view_hint": "View them in Settings › Sensors.",
      "discover_onewire_title": "New 1-Wire sensor detected",
      "setup_header": "First-time setup",
      "setup_appliance": "Appliance",
      "setup_welcome_title": "Your gateway is online",
      "setup_welcome_body": "Two quick things and you're done. Everything else is read straight from the OpenTherm bus.",
      "setup_appliance_title": "What are you heating with?",
      "setup_appliance_desc": "Sets how OpenTherm data is read and labelled. Change it anytime in Settings.",
      "setup_gas_title": "Gas boiler",
      "setup_gas_desc": "Modulating OpenTherm boiler: flow & return temperature, modulation %, flame & DHW.",
      "setup_hp_desc": "Air/water heat pump or electric heater. Compressor, COP, water temperatures & defrost.",
      "setup_mqtt_title": "Connect to Home Assistant",
      "setup_mqtt_desc": "The gateway publishes every value over MQTT; Home Assistant auto-discovers them. Optional: leave off to run standalone.",
      "setup_broker": "MQTT broker",
      "setup_port": "Port",
      "setup_username": "Username",
      "setup_password": "Password",
      "setup_unchanged": "unchanged",
      "setup_top_topic": "Top topic",
      "setup_testing": "Testing…",
      "setup_test_again": "Test again",
      "setup_test_conn": "Test connection",
      "setup_testing_conn": "Testing connection…",
      "setup_connected": "Connected",
      "setup_no_response": "No response: check broker & port",
      "setup_finish": "Finish",
      "setup_skip_finish": "Skip & finish",
      "setup_toggle": "toggle",
      "setup_done_title": "You're all set",
      "setup_done_body": "The gateway is live and reading the bus.",
      "setup_integration": "Integration",
      "setup_integration_ha": "Home Assistant · {{broker}}",
      "setup_standalone": "Standalone (no MQTT)",
      "setup_go_dashboard": "Go to dashboard",
      "onb_header": "SAT SETUP",
      "onb_step_system": "Heating system",
      "onb_step_mfr": "Manufacturer",
      "onb_step_tuning": "Tuning",
      "onb_step_sources": "Sources health",
      "onb_beta_title": "Before you enable SAT",
      "onb_beta_ack": "I understand that SAT takes over control of my boiler.",
      "onb_welcome_title": "Let's tune SAT for your system",
      "onb_welcome_body": "The {{name}} takes over control of your boiler, driving flow temperature from the room. Four short questions set it up.",
      "onb_welcome_note": "SAT stays <b>disabled</b> until you finish, nothing changes on your boiler yet.",
      "onb_system_title": "What kind of heating do you have?",
      "onb_system_desc": "Sets the heating curve and control interval SAT starts from.",
      "onb_sys_radiators": "Radiators",
      "onb_sys_radiators_desc": "High-temperature emitters. Steeper curve, faster response.",
      "onb_sys_underfloor": "Underfloor heating",
      "onb_sys_underfloor_desc": "Low-temperature, high inertia. Gentle curve, long cycles.",
      "onb_sys_hp_desc": "Air/water heat pump. Also sets the appliance source to heat pump.",
      "onb_hp_note": "Writes {{src}} alongside {{sys}}.",
      "onb_mfr_title": "Which boiler do you have?",
      "onb_mfr_desc": "Applies known modulation limits for your make.",
      "onb_auto_title": "Auto-detect",
      "onb_recommended": "RECOMMENDED",
      "onb_auto_desc": "Reads the OpenTherm member-id from the bus. Detected: {{det}}",
      "onb_auto_fallback": "read from the OT bus",
      "onb_mfr_manual": "Or set it manually",
      "onb_tuning_title": "How should SAT tune itself?",
      "onb_tuning_desc": "SAT computes its PID gains from the heating curve. Keep the current curve slope, or set it yourself.",
      "onb_tune_auto": "Automatic",
      "onb_tune_auto_desc": "SAT computes the PID gains from the heating curve. The stored curve slope is kept.",
      "onb_tune_manual": "Manual",
      "onb_tune_manual_desc": "Set the heating-curve slope yourself. SAT still computes the PID gains from that curve. For experienced users.",
      "onb_slope_title": "Heating curve slope",
      "onb_slope_desc": "Flow temp rise per °C of outdoor drop",
      "onb_slope_gentle": "Gentle · underfloor",
      "onb_slope_steep": "Steep · radiators",
      "onb_checking": "Checking sources…",
      "onb_row_ot": "OpenTherm bus",
      "onb_row_room": "Room temperature",
      "onb_row_outside": "Outside temperature",
      "onb_row_boiler": "Boiler",
      "pwr_src_setting": "your setting",
      "pwr_src_boiler": "reported by the boiler",
      "pwr_src_default": "default",
      "pwr_src_estimate": "estimate, 20 % of maximum",
      "pwr_in_use": "In use: {{value}} kW, {{source}}",
      "pwr_in_use_none": "In use: {{value}}",
      "pwr_min_high": "Higher than the maximum. SAT uses the maximum as the minimum.",
      "onb_step_boiler": "Boiler power",
      "onb_boiler_title": "How much heat can your boiler give?",
      "onb_boiler_desc": "SAT uses this to count power and energy.",
      "onb_boiler_where": "Look on the type plate or in the manual for the heat output in kW, not the gas input.",
      "onb_boiler_max": "Maximum (kW)",
      "onb_boiler_min": "Minimum (kW)",
      "onb_boiler_unknown": "I don't know",
      "onb_boiler_max_auto": "SAT uses 24 kW, unless the boiler reports its maximum.",
      "onb_boiler_min_auto": "SAT uses 20 % of the maximum, unless the boiler reports its minimum.",
      "onb_boiler_reports": "Reported by your boiler. SAT uses this value.",
      "onb_boiler_range": "Enter {{lo}} to {{hi}} kW, or tick \"I don't know\".",
      "onb_row_boiler_power": "Boiler power",
      "onb_boiler_row_value": "{{min}} to {{max}} kW",
      "onb_online": "Online",
      "onb_online_age": "Online · {{age}}s ago",
      "onb_offline": "Offline",
      "onb_not_detected": "Not detected",
      "onb_connected": "Connected",
      "onb_not_connected": "Not connected",
      "onb_unknown": "Unknown",
      "onb_sources_title": "Source health check",
      "onb_sources_desc": "SAT reads these from your existing setup. This is a read-only check, configure inputs on their own pages.",
      "onb_warn_outside": "No outside temperature. SAT will run without weather compensation until you set a location under <b>Settings > System > Location</b>. Not required to continue.",
      "onb_finish_err": "Could not save the settings, SAT was not enabled. Check the device is reachable and try again.",
      "onb_enabling": "Enabling…",
      "onb_enable": "Enable SAT",
      "onb_tune_auto_label": "Automatic (stored slope)",
      "onb_tune_manual_label": "Manual · slope {{slope}}",
      "onb_done_title": "SAT is now controlling your boiler",
      "onb_done_body": "Room-driven control is live. It may take a heating cycle or two to settle.",
      "onb_written": "Written to settings: {{keys}} plus every answer above.",
      "onb_run_again": "Run setup again",
      "onb_open_dashboard": "Open SAT dashboard",
      "sim_title": "No boiler detected",
      "sim_body": "This gateway sees no boiler or thermostat on the OpenTherm bus. Looks like a bench setup. Run in simulation mode to preview live-like data?",
      "sim_enable": "Enable simulation",
      "sim_enabled": "Simulation enabled",
      "sim_enabling": "Enabling…",
      "sim_retry": "Try again",
      "sim_failed": "Could not enable simulation ({{reason}}).",
      "sim_open_setting": "Open the simulation setting",
      "sim_close": "Close",
      "sim_reason_http": "HTTP {{status}}",
      "sim_reason_net": "no answer from the gateway",
      "log_resume": "Resume",
      "log_pause": "Pause",
      "stream_title": "Save every frame: downloads the new frames as a file every 5 minutes and when you switch it off"
    },
    "sensors": {
      "label_aria": "Label for sensor {{addr}}",
      "label_not_saved": "Label not saved ({{error}})",
      "error_generic": "error",
      "dial_sat_off": "SAT is off: the thermostat controls the temperature",
      "dial_set_failed_unknown": "set failed: SAT status unknown",
      "dial_setting_target": "set target {{value}}°…",
      "dial_target": "target {{value}}°",
      "dial_target_set": "target set {{value}}°",
      "dial_set_failed_http": "set failed (HTTP {{status}})",
      "dial_set_failed": "set failed",
      "conn_group_bus": "Heating bus (OpenTherm)",
      "conn_group_net": "Network",
      "conn_group_int": "Integrations",
      "conn_group_ses": "This browser session",
      "tip_seen": "seen",
      "tip_not_seen": "not seen",
      "save_picker_text_log": "Text log",
      "overrides_none": "No active gateway overrides",
      "unknown": "Unknown",
      "msgid_title": "MsgID {{id}} · {{name}}",
      "boiler_unsupported_none": "None: boiler supports all observed messages (or no boiler seen).",
      "mode_read": "read",
      "mode_write": "write",
      "yes": "Yes",
      "no": "No",
      "crash_no_detail": "Crash recorded (no detail).",
      "debug_none": "No debug data",
      "debug_load_failed": "Failed to load debug info",
      "rec_status_unavailable": "Status unavailable",
      "rec_recording": "Recording · ring {{size}} ({{blocks}} blocks)",
      "rec_recording_psram": "Recording · ring {{size}} ({{blocks}} blocks) in PSRAM",
      "rec_dropped_one": "{{count}} record dropped",
      "rec_dropped_other": "{{count}} records dropped",
      "rec_no_psram_warning": "no PSRAM: Stop clears the recording, download it first",
      "rec_refused": "Refused: {{reason}}",
      "rec_refused_default": "not enough memory",
      "rec_needs_psram": "Recording is not available on this board: it needs a board with PSRAM (extra memory).",
      "rec_stopped_data": "Stopped · a recording is in memory, ready to download",
      "rec_stopped_empty": "Stopped · no recording in memory",
      "rec_not_done": "not done",
      "rec_request_failed": "request failed",
      "psram_size_free": "{{size}} ({{free}} free)",
      "none": "None",
      "dbg_grp_firmware": "Firmware",
      "dbg_firmware_version": "Firmware Version",
      "dbg_compiled_on": "Compiled On",
      "dbg_pic_fw_version": "PIC Firmware Version",
      "dbg_pic_fw_type": "PIC Firmware Type",
      "dbg_pic_device_id": "PIC Device ID",
      "dbg_board_type": "Board Type",
      "dbg_grp_credits": "Credits",
      "dbg_sat_concept_by": "SAT concept by",
      "dbg_sat_python_version": "Original SAT Python version",
      "dbg_cpp_version": "C/C++ version",
      "dbg_grp_network": "Network",
      "dbg_hostname": "Hostname (.local)",
      "dbg_ip_address": "IP Address",
      "dbg_mac_address": "MAC Address",
      "dbg_wifi_ssid": "Wi-Fi Network (SSID)",
      "dbg_wifi_stored": "Wi-Fi network stored",
      "dbg_wifi_rssi": "Wi-Fi Signal Strength (dBm)",
      "dbg_wifi_quality": "Wi-Fi Quality",
      "dbg_grp_hardware": "Hardware",
      "dbg_chip_model": "Chip Model (est.)",
      "dbg_chip_id": "Unique Chip ID",
      "dbg_core_version": "Arduino Core Version",
      "dbg_sdk_version": "Espressif SDK Version",
      "dbg_cpu_speed": "CPU Speed (MHz)",
      "dbg_flash_size": "Flash Size",
      "dbg_psram": "PSRAM",
      "dbg_littlefs_size": "LittleFS Size (MB)",
      "dbg_flash_mode": "Flash Mode",
      "dbg_grp_memory": "Memory & uptime",
      "dbg_free_heap": "Free Heap Memory (bytes)",
      "dbg_max_free_block": "Max. Free Block (bytes)",
      "dbg_heap_fragmentation": "Heap Fragmentation (%)",
      "dbg_uptime": "Uptime Since Boot",
      "dbg_reboots": "Number of Reboots",
      "dbg_last_reset": "Last Reset Reason",
      "dbg_grp_integrations": "Integrations",
      "dbg_mqtt_connected": "MQTT Connected",
      "dbg_mqtt_enabled": "MQTT Enabled",
      "dbg_ntp_enabled": "NTP Enabled",
      "dbg_ntp_timezone": "NTP Timezone",
      "dbg_grp_otd": "OT-Direct (otd*)",
      "dbg_grp_hd": "Heap diagnostics (hd_*)",
      "dbg_grp_perf": "REST performance (perf_*)",
      "dbg_grp_disc": "MQTT discovery (disc_*)",
      "dbg_grp_eth": "Ethernet (eth_current_*)",
      "dbg_grp_other": "All other fields"
    },
    "settings": {
      "cat": {
        "general": {
          "desc": "Choices for the whole gateway.",
          "title": "General"
        },
        "behavior": {
          "desc": "LED, theme and restart behaviour.",
          "title": "Behavior"
        },
        "mqtt": {
          "desc": "Broker connection and Home Assistant publishing.",
          "title": "MQTT"
        },
        "network": {
          "desc": "Wi-Fi / Ethernet addressing. Changes apply after a reboot.",
          "desc_powercut": "Wi-Fi / Ethernet addressing. To apply changes: save, wait 10 seconds, remove the power for 10 seconds, then switch it on again.",
          "title": "Network"
        },
        "ntp": {
          "desc": "Clock synchronisation.",
          "title": "Time / NTP"
        },
        "otd": {
          "desc": "Direct OpenTherm control (hardware without a PIC). Not available on this board: PIC firmware updates and Bluetooth sensors.",
          "title": "OT-Direct"
        },
        "otgw": {
          "desc": "Commands sent to the PIC at boot.",
          "short": "OpenTherm",
          "title": "OpenTherm Gateway"
        },
        "outputs": {
          "desc": "Drive a GPIO from OT state.",
          "title": "GPIO Outputs"
        },
        "s0": {
          "desc": "Energy pulse counting.",
          "short": "S0 counter",
          "title": "S0 Pulse Counter"
        },
        "sat": {
          "desc": "Smart Autotune Thermostat.",
          "short": "SAT",
          "title": "SAT: Smart Thermostat"
        },
        "sensors": {
          "desc": "1-Wire / GPIO temperature sensors and the BLE roster.",
          "title": "Sensors"
        },
        "system": {
          "desc": "Device identity and access.",
          "title": "System"
        },
        "webhook": {
          "desc": "HTTP callbacks on OT state.",
          "title": "Webhook"
        }
      },
      "confirm_boardmode": "The hardware board takes effect after a reboot. Choosing the wrong board leaves the gateway non-functional until you set it back (or to Auto-detect). Continue?",
      "confirm_boardmode_powercut": "The hardware board takes effect after a power cut. Choosing the wrong board leaves the gateway non-functional until you set it back (or to Auto-detect). Save, wait 10 seconds, remove the power for 10 seconds, then switch it on again. Continue?",
      "board_banner_lolin_nopic": "This gateway runs on a LOLIN S3 Mini and no PIC answers. That is either an Original OTGW whose PIC does not respond, or DIYLESS OpenTherm shields. Auto-detect cannot tell them apart: choose the hardware board above.",
      "confirm_no_buffer": "Not recommended without a buffer tank: the room may overheat.",
      "enum_current": "{{value}} (current)",
      "enum_service_mode": "{{label}} (service mode)",
      "group_desc": {
        "averaged_room_sensors": "SAT uses the weighted average of up to 4 room sensors (DS18B20 or BLE) as the room temperature.",
        "zones": "Extra rooms with their own control; a zone can only raise the main room's heat demand."
      },
      "group": {
        "averaged_room_sensors": "Averaged room sensors",
        "your_system": "Your system",
        "boiler_data": "Boiler data",
        "thermostat_behaviour": "Thermostat behaviour",
        "room_temperature": "Room temperature",
        "summer_and_windows": "Summer and windows",
        "heating_curve": "Heating curve",
        "burner_cycling_pwm": "Burner cycling (PWM)",
        "ble_sensors": "BLE sensors",
        "zones": "Zones",
        "boiler": "Boiler",
        "connection": "Connection",
        "curve": "Curve",
        "ethernet": "Ethernet",
        "ha_publishing": "HA & publishing",
        "hot_water": "Hot water",
        "indoor_temperature": "Indoor temperature",
        "offsets": "Offsets",
        "other": "Other",
        "presets": "Presets",
        "pv_boost": "PV boost",
        "pwm": "PWM",
        "season": "Season",
        "sensors": "Sensors",
        "simulation": "Simulation",
        "solar_gain": "Solar gain",
        "summer_simmer": "Summer simmer",
        "system": "System",
        "thermal": "Thermal",
        "weather": "Weather",
        "wi_fi": "Wi-Fi"
      },
      "help_aria": "Help: {{label}}",
      "help_loading": "Loading…",
      "help_none": "No help text for this setting.",
      "pin_not_set": "not set",
      "help_unavailable": "Help not available.",
      "help": {
        "boardmode_powercut": "The board this gateway runs on. Auto-detect finds an Original OTGW by its PIC. Without a PIC a LOLIN S3 Mini starts no OpenTherm interface. DIYLESS shields: LOLIN S3 Mini only. On this board the choice applies after you remove the power for 10 seconds.",
        "nightlyrestart_powercut": "There is no nightly restart on this board.",
        "nightlyrestarthour_powercut": "No effect on this board: there is no nightly restart here.",
        "ntpenable_powercut": "Sync the clock from NTP. Needed for sending time to the gateway.",
        "satboilerratedkw": "kW gas input. Enables the gas estimate and caps it (0 = off)",
        "satmanufacturer": "Auto detects from the boiler; choose Immergas explicitly to enable its TP=11:12 modulation command",
        "satsource": "Heat source: auto (gas boiler), gas boiler, heat pump or hybrid. Sets cycle timing; heat pumps never get modulation 0. On/off heat pump, 3 h cycle (experimental): Experimental. Only for on/off heat pumps with a large thermal mass (underfloor heating or a buffer tank). Long runs of up to 3 hours."
      },
      "room_source_off": "This source is not enabled; SAT uses the next source in the auto order.",
      "confirm_no_thermostat": "The gateway sees no thermostat. After a stop nobody asks for heat; only the frost guard is left.",
      "hint": {
        "remotetelemetry": "Sends diagnostic data to the firmware maker; off by default",
        "c_below_30_off_30_60": "°C (below 30 = off, 30-60)",
        "connected_ssid_read_only": "Connected SSID (read-only)",
        "ds18b20_or_ble": "DS18B20 or BLE",
        "e_g_atc_empty_all": "e.g. ATC_ (empty = all)",
        "fraction_0_5_1_0": "fraction 0.5–1.0",
        "boardmode": "Which board this gateway runs on; applied after a reboot",
        "boardmode_powercut": "Which board this gateway runs on; save, wait 10 seconds, then remove the power for 10 seconds",
        "nightlyrestart_powercut": "No effect on this board.",
        "hours": "Hours",
        "kw_0_boiler_capacity": "kW (0 = boiler capacity)",
        "kw_0_unknown": "kW (0 = unknown)",
        "leave_empty_for_dhcp": "Leave empty for DHCP",
        "m_h_0_off": "m³/h (0 = off)",
        "mdns_name_on_your_network": "mDNS name on your network",
        "milliseconds": "Milliseconds",
        "minutes": "Minutes",
        "minutes_2_to_240_0_off": "Minutes, 2 to 240 (0 = off)",
        "optional": "Optional",
        "otgwcommands": "Semicolon separated, e.g. PS=0;GW=1",
        "protects_settings_advanced": "Protects Settings / Advanced",
        "satboilerratedkw": "kW gas input (0 = off). See (i) for details.",
        "see_i_for_details": "See (i) for details.",
        "satmaxsetpoint": "°C (0 or 20 to 80)",
        "satminstartsetpoint": "°C (10 to 80, default 22)",
        "satsource": "On/off heat pump, 3 h cycle (experimental): Experimental. Only for on/off heat pumps with a large thermal mass (underfloor heating or a buffer tank). Long runs of up to 3 hours.",
        "satsource_short": "The (i) explains each type.",
        "seconds": "Seconds",
        "tcp_port_23_no_login": "TCP port 23, no login",
        "wifinoportal": "Keeps retrying; triple reset opens the portal"
      },
      "ip_err_format": "needs four numbers separated by dots",
      "ip_err_octet": "octet {{n}} (\"{{value}}\") is not a number from 0 to 255",
      "ip_err_required": "is required for a static IP",
      "ip_field_dns": "DNS",
      "ip_field_gateway": "gateway",
      "ip_field_ip_address": "IP address",
      "ip_field_subnet_mask": "subnet mask",
      "ip_group_err": "{{group}} {{field}}: {{reason}}",
      "num_err": "{{field}}: \"{{value}}\" is not a number. Nothing was saved.",
      "num_err_whole": "{{field}}: enter a whole number. Nothing was saved.",
      "label": {
        "remotetelemetry": "Remote telemetry",
        "boardmode": "Hardware board",
        "ethdns": "DNS",
        "ethgateway": "Gateway",
        "ethipaddress": "IP address",
        "ethstaticip": "Use static IP",
        "ethsubnet": "Subnet mask",
        "gpiooutputsenabled": "Enable output",
        "gpiooutputspin": "GPIO pin",
        "gpiooutputstriggerbit": "Trigger on",
        "gpiosensorsenabled": "Enable sensors",
        "gpiosensorsinterval": "Poll interval",
        "gpiosensorslegacyformat": "Legacy topic format",
        "gpiosensorspin": "GPIO pin",
        "hostname": "Hostname",
        "httppasswd": "Admin password",
        "ledblink": "Blink status LED",
        "updatecheck": "Check GitHub for new versions",
        "updatecheckbeta": "Show beta releases",
        "legacyport25238enabled": "Legacy TCP port 25238",
        "mqttbroker": "Broker",
        "mqttbrokerport": "Port",
        "mqttenable": "Enable MQTT",
        "mqtthaforceupdate": "HA force_update (room/outside temp, external HA consumers only)",
        "mqtthaprefix": "HA discovery prefix",
        "mqttinterval": "Publish interval",
        "mqttonchangepublishing": "Publish on change",
        "mqttotmessage": "Publish raw OT messages",
        "mqttpasswd": "Password",
        "mqttseparatesources": "Separate thermostat/boiler topics",
        "mqtttoptopic": "Top topic",
        "mqttuniqueid": "Unique id",
        "mqttuselegacyottopics": "Legacy OT topic layout",
        "mqttuser": "Username",
        "nightlyrestart": "Nightly restart",
        "nightlyrestarthour": "Restart hour",
        "ntpenable": "Enable NTP",
        "ntphostname": "NTP server",
        "ntpsendtime": "Send time to thermostat",
        "ntptimezone": "Timezone",
        "otdautobypass": "Ventilation bypass: automatic",
        "otdautodetect": "Auto-detect OT-Direct mode",
        "otdenableslave": "Enable slave (thermostat) passthrough",
        "otdfailsafe": "Fail-safe on OT bus loss",
        "otdfreeventenable": "Free ventilation",
        "otdhasbypassrelay": "Bypass relay fitted",
        "otdmode": "OT-Direct mode",
        "otdmsginterval": "Message interval",
        "otdopenbypass": "Open ventilation bypass now",
        "otdsetbacktemp": "Setback temperature",
        "otdsummermode": "Summer mode (CH off)",
        "otdventenable": "Ventilation enabled",
        "otdventsetpoint": "Ventilation setpoint",
        "otgwcommandenable": "Run commands at boot",
        "otgwcommands": "Boot commands",
        "pictempsensor": "PIC temperature sensor",
        "s0counterdebouncetime": "Debounce time",
        "s0counterenabled": "Enable S0 counter",
        "s0counterinterval": "Report interval",
        "s0counterpin": "GPIO pin",
        "s0counterpulsekw": "Pulses per kWh",
        "satareaweight0": "Weight sensor 1",
        "satareaweight1": "Weight sensor 2",
        "satareaweight2": "Weight sensor 3",
        "satareaweight3": "Weight sensor 4",
        "satbleenable": "Enable BLE sensors",
        "satblefailover": "BLE failover to OT",
        "satbleinterval": "BLE poll interval",
        "satblemac": "BLE sensor MAC",
        "satblenamefilteringest": "Only ingest sensors whose name matches",
        "satblenameprefix": "Name prefix filter",
        "satbleriskack": "BLE without PSRAM: risk accepted",
        "satboilercapacity": "Boiler capacity",
        "satboilerminpower": "Boiler minimum power",
        "satboilerefficiency": "Boiler efficiency",
        "satboilerratedkw": "Boiler rated input",
        "satcoefficient": "Heating curve slope",
        "satcurveselftune": "Heating curve self-tune",
        "satafterstop": "After a heating stop (experimental)",
        "satcyclesperhour": "PWM cycle length",
        "satdhwcapacity": "DHW capacity",
        "satdhwenable": "DHW enable (HW= master)",
        "satdhwenabled": "DHW enabled (standalone)",
        "satdhwsetpoint": "DHW setpoint",
        "satenabled": "SAT enabled",
        "saterrormon": "Error monitoring",
        "satexternaltemp": "Use MQTT/REST as indoor temp source",
        "satfireplace": "Fireplace mode",
        "satflameoffset": "Flame-off offset",
        "satflowoffset": "Flow offset",
        "satflushtreshold": "Flush threshold",
        "satfollowthermostat": "Follow thermostat setpoint",
        "satheatingmode": "Heating mode",
        "sathpcycle": "PWM cycle length",
        "satinterval": "Update interval",
        "satmanufacturer": "Manufacturer",
        "satmaxconsumption": "Gas use at max modulation",
        "satmaxmodulation": "Max modulation",
        "satmaxpressdrop": "Max pressure drop",
        "satmaxpressure": "Max pressure",
        "satmaxsetpoint": "Max flow setpoint",
        "satminstartsetpoint": "Minimum start setpoint",
        "satminconsumption": "Gas use at min modulation",
        "satminpressure": "Min pressure",
        "satmodsupdelay": "Modulation suppression delay",
        "satmodsupoffset": "Modulation suppression offset",
        "satmqttfallback": "Take over when MQTT is lost",
        "satconfirmtimeout": "Confirmation timeout",
        "satmultiarea": "Average several room sensors",
        "satmultiareacount": "Number of sensors",
        "satpwmswitchmargin": "PWM switch margin",
        "satovershootprotection": "PWM overshoot protection",
        "satpresetactivity": "Activity preset",
        "satpresetaway": "Away preset",
        "satpresetcomfort": "Comfort preset",
        "satpreseteco": "Eco preset",
        "satpresethome": "Home preset",
        "satpresetsleep": "Sleep preset",
        "satpresetsync": "Sync presets via MQTT",
        "satpresetsynctopic": "Preset sync topic",
        "satpushsetpoint": "Push setpoint to thermostat",
        "satpvboostdeltac": "Setpoint boost",
        "satpvboostenabled": "Enable PV boost",
        "satpvboostholds": "Hold time",
        "satpvboostmaxdurationmin": "Max duration",
        "satpvboostmaxindoorc": "Max indoor temp",
        "satpvboostthresholdw": "Surplus threshold",
        "satpvsurplusmaxage": "Surplus max age",
        "satsensorarea0": "Sensor 1",
        "satsensorarea1": "Sensor 2",
        "satsensorarea2": "Sensor 3",
        "satsensorarea3": "Sensor 4",
        "satroomsource": "Room temperature source",
        "satsensormaxage": "Sensor max age",
        "satsimcoolrate": "Cool rate",
        "satsimheatrate": "Heat rate",
        "satsimulation": "Enable simulation",
        "satsolarfreezeint": "Solar freeze integral",
        "satsolargain": "Enable solar gain",
        "satsolarminelev": "Solar min elevation",
        "satsolarminrise": "Min rise rate",
        "satsolaroffset": "Setpoint offset",
        "satsource": "Appliance type",
        "satsummerminhours": "Min summer hours",
        "satsummersimmer": "Enable summer simmer",
        "satsummerthreshold": "Summer threshold",
        "satsystem": "Heating system",
        "sattargettemp": "Target temperature",
        "sattempstep": "Setpoint step",
        "satthermalcoeff": "Thermal-drop coefficient",
        "satvalveoffset": "Valve offset",
        "satweatherenable": "Enable weather compensation",
        "satweatherinterval": "Update interval",
        "satweatherlat": "Latitude",
        "satweatherlon": "Longitude",
        "locationlat": "Latitude",
        "locationlon": "Longitude",
        "satwindowdetect": "Window detection",
        "satwindowminsec": "Window min open time",
        "satzonecount": "Number of zones",
        "satzonetimeout": "Zone sensor timeout",
        "ssid": "Wi-Fi network",
        "telnetenabled": "Telnet debug console",
        "webhookcontenttype": "Content type",
        "webhookenable": "Enable webhook",
        "webhookpayload": "Payload template",
        "webhooktriggerbit": "Trigger on",
        "webhookurloff": "URL when OFF",
        "webhookurlon": "URL when ON",
        "wifidns1": "DNS 1",
        "wifidns2": "DNS 2",
        "wifigateway": "Gateway",
        "wifinoportal": "No setup portal when Wi-Fi is down",
        "wifistaticip": "Static IP",
        "wifisubnet": "Subnet mask"
      },
      "ovr_none": "No active overrides",
      "ovr_sees": "Thermostat sees {{value}}",
      "ovr_gets": "Boiler gets {{value}}",
      "ovr_last_seen": "Last seen",
      "ovr_response_modifier": "Response modifier",
      "ovr_stored_response": "Stored response",
      "ovr_sub": "Values the gateway is injecting onto the OT bus. The boiler/thermostat see these, not the original.",
      "ovr_title": "Active gateway overrides",
      "ovr_unknown_id": "Unknown ID",
      "ovr_remote": "Room setpoint override ({{cmd}})",
      "ovr_write": "Write",
      "pwm_help_gas": "Length of one PWM cycle in minutes. The field follows the Appliance type. Gas boiler (also Auto): 20 minutes (3 cycles per hour, default) or 15 minutes (4 cycles per hour).",
      "pwm_help_hp": "Length of one PWM cycle in minutes. The field follows the Appliance type. Heat pump: 30 minutes (default), 40 or 60 minutes. The experimental on/off heat pump type uses a fixed 3 hour cycle and has no choice here.",
      "pwm_help_hybrid": "Length of one PWM cycle in minutes. The field follows the Appliance type. Hybrid: 30 minutes (default) or 40 minutes.",
      "reboot_aria": "Changes in this category take effect after a reboot",
      "reboot_aria_powercut": "Changes in this category take effect after a power cut",
      "reboot_badge": "REBOOT",
      "reboot_badge_powercut": "POWER OFF",
      "reboot_title": "Changes in this category take effect after a reboot.",
      "reboot_title_powercut": "Changes in this category take effect after a power cut. Save, wait 10 seconds, remove the power for 10 seconds, then switch it on again.",
      "sat_moved": "The SAT settings are on the SAT page, under SAT Settings, sorted in topics.",
      "sat_off_not_saved": "SAT is off: not saved: {{names}}",
      "sat_off_note": "SAT is off: the SAT settings are locked. Switch SAT on (top right) to change them.",
      "sat_open_btn": "Open SAT Settings",
      "save_failed": "Save failed",
      "saved": "Settings saved",
      "wh_auth": "Auth required: sign in first (HTTP {{status}})",
      "wh_disabled": "Webhook disabled: enable it above first",
      "wh_error": "Error: {{message}}",
      "wh_error_http": "Error: HTTP {{status}}",
      "wh_network": "network",
      "wh_not_fired": "Not fired yet",
      "wh_send_test": "Send {{state}} test",
      "wh_send_title": "Fires the saved {{state}} webhook (POST /api/v2/webhook/test)",
      "wh_sending": "Sending {{state}}…",
      "wh_sent": "✓ {{state}} {{ack}} · {{time}}"
    },
    "stats": {
      "concl": {
        "0": "Master/slave status flags: CH and DHW demand plus the boiler's flame, fault and mode bits.",
        "1": "Thermostat's commanded boiler flow (CH water) setpoint.",
        "2": "Thermostat announces its configuration flags and OpenTherm member ID.",
        "3": "Boiler announces its configuration flags and OpenTherm member ID.",
        "4": "Thermostat sends a remote command to the boiler (e.g. boiler reset).",
        "5": "Boiler's application-specific fault flags plus an OEM fault code.",
        "6": "Boiler advertises which remote boiler parameters are transfer-enabled and read/write.",
        "7": "Thermostat's cooling demand signal to the boiler.",
        "8": "Thermostat's flow setpoint for the second CH circuit.",
        "9": "Remote-supplied room-setpoint override; a value of 0 means no override is active.",
        "10": "Number of transparent slave parameters the boiler exposes.",
        "11": "Reads or writes one transparent slave parameter by index.",
        "12": "Size of the boiler's fault-history buffer.",
        "13": "Reads one fault-history buffer entry by index.",
        "14": "Thermostat caps the boiler's maximum relative modulation.",
        "15": "Boiler reports its maximum capacity (kW) and minimum modulation level (%).",
        "16": "Thermostat's current room setpoint.",
        "17": "Boiler's actual relative modulation level (burner output, %).",
        "18": "Boiler's central-heating water pressure.",
        "19": "Domestic-hot-water flow rate through the boiler.",
        "20": "Day-of-week and time-of-day clock exchanged between thermostat and boiler.",
        "21": "Calendar month and day.",
        "22": "Calendar year.",
        "23": "Thermostat's room setpoint for the second CH circuit.",
        "24": "Thermostat's measured room temperature.",
        "25": "Boiler's actual flow (CH water) temperature.",
        "26": "Domestic-hot-water temperature.",
        "27": "Outside air temperature used for weather-compensated control.",
        "28": "Central-heating return water temperature.",
        "29": "Solar storage tank temperature.",
        "30": "Solar collector temperature.",
        "31": "Flow water temperature of the second CH circuit.",
        "32": "Second domestic-hot-water circuit temperature.",
        "33": "Boiler exhaust-gas temperature.",
        "34": "Boiler heat-exchanger temperature.",
        "35": "Boiler fan speed and its setpoint.",
        "36": "Flame-ionisation current measured at the burner.",
        "37": "Room temperature reported for the second CH circuit.",
        "38": "Relative humidity measurement.",
        "39": "Remote room-setpoint override for a second zone; 0 means no override is active.",
        "48": "Allowed upper/lower bounds for the DHW setpoint.",
        "49": "Allowed upper/lower bounds for the maximum CH setpoint.",
        "50": "Allowed upper/lower bounds for the OTC heat-curve ratio.",
        "51": "Upper/lower bounds for remote parameter 4.",
        "52": "Upper/lower bounds for remote parameter 5.",
        "53": "Upper/lower bounds for remote parameter 6.",
        "54": "Upper/lower bounds for remote parameter 7.",
        "55": "Upper/lower bounds for remote parameter 8.",
        "56": "Domestic-hot-water setpoint.",
        "57": "Maximum central-heating water setpoint.",
        "58": "Outside-temperature-compensation (weather) heat-curve ratio.",
        "59": "Value of remote parameter 4.",
        "60": "Value of remote parameter 5.",
        "61": "Value of remote parameter 6.",
        "62": "Value of remote parameter 7.",
        "63": "Value of remote parameter 8.",
        "70": "Master/slave status flags for the ventilation/heat-recovery unit.",
        "71": "Commanded ventilation/heat-recovery setpoint.",
        "72": "Ventilation/heat-recovery fault flags and OEM fault code.",
        "73": "Ventilation/heat-recovery diagnostic code.",
        "74": "Ventilation/heat-recovery configuration flags and member ID.",
        "75": "OpenTherm protocol version of the ventilation/heat-recovery unit.",
        "76": "Product version and type of the ventilation/heat-recovery unit.",
        "77": "Actual relative ventilation level.",
        "78": "Relative humidity of the exhaust air.",
        "79": "CO2 concentration of the exhaust air.",
        "80": "Ventilation supply-air inlet temperature.",
        "81": "Ventilation supply-air outlet temperature.",
        "82": "Ventilation exhaust-air inlet temperature.",
        "83": "Ventilation exhaust-air outlet temperature.",
        "84": "Measured exhaust fan speed.",
        "85": "Measured supply fan speed.",
        "86": "Transfer-enable & read/write flags for the V/H remote parameters.",
        "87": "Nominal ventilation level setting.",
        "88": "Number of transparent slave parameters for the V/H unit.",
        "89": "Reads or writes one V/H transparent slave parameter.",
        "90": "Size of the V/H fault-history buffer.",
        "91": "Reads one V/H fault-history buffer entry.",
        "93": "Boiler brand name, transferred one character at a time by index.",
        "94": "Boiler brand/version string, transferred one character at a time.",
        "95": "Boiler serial number, transferred one character at a time.",
        "96": "Cumulative hours spent in cooling mode.",
        "97": "Number of boiler power cycles.",
        "98": "RF sensor signal strength and battery level.",
        "99": "Remote override of the heating/DHW operating mode; 0 means no override is active.",
        "100": "Defines whether manual and program room-setpoint changes may overrule an active remote override.",
        "101": "Master/slave status flags for the solar-storage unit.",
        "102": "Solar-storage application-specific fault flags and OEM fault code.",
        "103": "Solar-storage configuration flags and member ID.",
        "104": "Solar-storage product version and type.",
        "105": "Number of solar-storage transparent slave parameters.",
        "106": "Reads or writes one solar-storage transparent slave parameter by index.",
        "107": "Size of the solar-storage fault-history buffer.",
        "108": "Reads one solar-storage fault-history buffer entry by index.",
        "109": "Number of micro-CHP electricity-producer starts.",
        "110": "Operating hours of the electricity producer.",
        "111": "Instantaneous electricity production.",
        "112": "Cumulative electricity produced.",
        "113": "Count of failed burner ignition attempts.",
        "114": "Count of low-flame-signal events.",
        "115": "Manufacturer-specific diagnostic/service code.",
        "116": "Total number of burner ignitions.",
        "117": "Total number of CH pump starts.",
        "118": "Total number of DHW pump/valve starts.",
        "119": "Number of burner starts while in DHW mode.",
        "120": "Total hours the burner has run (flame on).",
        "121": "Total hours the CH pump has run.",
        "122": "Total hours the DHW pump has run or the DHW valve has been open.",
        "123": "Total burner hours while in DHW mode.",
        "124": "OpenTherm protocol version implemented by the thermostat (master).",
        "125": "OpenTherm protocol version implemented by the boiler (slave).",
        "126": "Thermostat (master) product version number and type.",
        "127": "Boiler (slave) product version number and type."
      },
      "id_n": "ID {{id}}",
      "dir_read_bt": "Read · boiler → thermostat",
      "dir_write_tb": "Write · thermostat → boiler",
      "dir_read_write": "Read / Write",
      "dir_undefined": "Undefined",
      "sup_unsup": "Boiler: not supported",
      "sup_both": "Both sides",
      "sup_tonly": "Thermostat only",
      "sup_bonly": "Boiler only",
      "sup_off": "Not seen",
      "sup_load_failed": "Could not load the stored support data. The grid shows only what arrived since this page opened.",
      "sup_concl_unsup": "The thermostat asks for this, and the boiler answers that it does not support it.",
      "sup_concl_both": "Both the thermostat and the boiler use this message.",
      "sup_concl_tonly": "The thermostat asks for this, but the boiler never answers. Your boiler may not implement it.",
      "sup_concl_bonly": "The boiler reports this, but the thermostat never asks for it.",
      "sup_concl_reserved": "Reserved / undefined in the OpenTherm spec. Not used.",
      "sup_concl_unseen_with": "{{concl}} (Not seen on your bus yet.)",
      "sup_concl_unseen": "Not seen on your bus yet.",
      "sd_data_type": "Data type",
      "sd_direction": "Direction",
      "sd_unit": "Unit",
      "sd_value": "Value",
      "sd_seen": "Seen",
      "sd_thermostat": "Thermostat",
      "sd_boiler": "Boiler",
      "sd_read": "Read",
      "sd_write": "Write",
      "sd_read_ack": "Read ack",
      "sd_write_ack": "Write ack",
      "sd_no_read": "no read support",
      "sd_rejects_write": "rejects write",
      "sd_hint": "From the OpenTherm spec table, your bus traffic this session and the support history the gateway keeps across reboots."
    },
    "tools": {
      "sat_dial_off_hint": "SAT is off: switch it on (top right) to change the target.",
      "active": "Active",
      "cmd_enter": "Enter a command",
      "cmd_sent": "Sent: {{cmd}}",
      "diag_not_available": "The PIC is not running diagnostic firmware, so there is no test menu to show.",
      "disabled": "Disabled",
      "enabled": "Enabled",
      "error_status": "Error {{status}}",
      "health_cycle": "Cycle",
      "health_device": "Device",
      "health_flame": "Flame",
      "health_modulation": "Modulation",
      "health_pressure": "Pressure",
      "health_setpoint": "Setpoint",
      "heating": "Heating",
      "idle": "Idle",
      "inactive": "Inactive",
      "kv_active_preset": "Active preset",
      "kv_boiler_status": "Boiler status",
      "kv_coefficient": "Coefficient",
      "kv_control_mode": "Control mode",
      "kv_cycle_count": "Cycle count",
      "kv_cycle_max_flow": "Cycle max flow",
      "kv_cycle_overshoot": "Cycle overshoot",
      "kv_cycles_this_hour": "Cycles this hour",
      "kv_pwm_phases": "PWM ON phases since boot",
      "kv_pwm_not_ignited": "Never lit",
      "kv_pwm_ign_delay": "Ignition delay (avg / max)",
      "pwm_ph_col_started": "Started",
      "pwm_ph_col_asked": "Asked ON",
      "pwm_ph_col_lit": "Lit after",
      "pwm_ph_col_flame": "Flame on",
      "pwm_ph_col_end": "End",
      "pwm_ph_ago": "{{min}} min ago",
      "pwm_ph_not_lit": "not lit",
      "pwm_ph_end_off": "ON time done",
      "pwm_ph_end_cut": "cut short",
      "pwm_ph_none": "No PWM ON phase since boot",
      "kv_d_term": "D term",
      "kv_duty_cycle": "Duty cycle",
      "kv_error": "Error",
      "kv_external": "External",
      "kv_zone": "Zone {{n}}",
      "sat_zone_value": "{{room}}, target {{target}}, {{state}}",
      "sat_zone_waiting": "waiting for data",
      "sat_zone_on": "active",
      "sat_zone_off": "inactive",
      "kv_fallback_active": "Fallback active",
      "kv_fallback_reason": "Fallback reason",
      "sat_fb_reason_none": "None",
      "sat_fb_reason_thermostat_lost": "Thermostat lost",
      "sat_fb_reason_mqtt_lost": "MQTT lost for more than 5 minutes",
      "sat_why_takeover": "SAT took over the boiler: {{reason}}.",
      "sat_why_no_ignition": "No ignition: SAT asked for heat for 3 minutes, the boiler did not light.",
      "sat_why_heating_failure": "Heating failure? 15 minutes at the maximum, the room only went from {{start}} to {{end}} °C.",
      "sat_why_pwm_no_reply": "No on/off cycling (PWM) yet: the boiler has not answered the configuration request (MsgID 3).",
      "sat_why_pwm_denied": "No on/off cycling (PWM): the boiler reports that it does not allow it (MsgID 3 bit 4).",
      "sat_why_mod_suppressed": "On/off cycling: modulation is held low during this burner phase.",
      "sat_why_dhw": "Hot water is running: room heating waits.",
      "sat_why_valves_closed": "All radiator valves are closed: SAT does not start heating.",
      "sat_msgs_one": "{{count}} message",
      "sat_msgs_other": "{{count}} messages",
      "sat_pill_paused": "Paused",
      "sat_pill_waiting": "Waiting",
      "sat_pill_stopped": "Stopped",
      "sat_enable_takeover": "Off · takeover active",
      "sat_sub_takeover": "Home Assistant has been unreachable over MQTT for more than 5 minutes, so SAT controls the boiler. The switch stays off: SAT stops again when MQTT is back.",
      "sat_sub_stopped": "SAT lost contact with the OpenTherm interface and stopped itself. Check the connection, then switch SAT off and on again to restart it.",
      "sat_sub_stopped_takeover": "SAT lost contact with the OpenTherm interface and stopped itself. Check the connection.",
      "sat_sub_paused_ot": "SAT gets no reply from the boiler, so the boiler runs on its own control. SAT resumes by itself when the boiler answers again.",
      "sat_sub_paused_outside": "SAT needs an outside temperature less than 1 hour old; until then your thermostat controls the boiler. SAT resumes by itself when one arrives.",
      "sat_sub_source_link": "Set up a source",
      "sat_sub_waiting": "SAT waits until it can take over the boiler safely: a boiler reply, the OpenTherm interface and a valid start state.",
      "sat_sub_waiting_boiler": "SAT waits for a reply from the boiler before it takes over.",
      "sat_sub_waiting_confirm": "SAT waits for the first confirmation of the outside controller. Until then the thermostat is in control.",
      "sat_sub_expired": "The outside controller no longer confirmed, so SAT switched itself off. The thermostat is in control.",
      "sat_sub_switch_on": "Switch SAT on",
      "sat_sub_check_conn": "Check connection ›",
      "sat_card_paused": "(paused)",
      "sat_card_waiting": "(waiting)",
      "sat_card_stopped": "(stopped)",
      "sat_loop_state_paused": "paused",
      "sat_loop_state_waiting": "waiting",
      "sat_loop_state_stopped": "stopped",
      "sat_loop_state_off": "off",
      "sat_loop_empty_off": "No control data: SAT is off.",
      "sat_loop_empty_paused": "No new control data: SAT is paused.",
      "sat_loop_empty_waiting": "No control data yet: SAT is waiting to take over.",
      "sat_loop_collecting": "Collecting data…",
      "sat_curve_empty": "The heating curve appears once SAT knows its coefficient and target.",
      "sat_trend_rate": "{{rate}} °C per hour",
      "sat_room_src": "Source: {{src}}",
      "sat_room_src_ble": "BLE sensor",
      "sat_room_src_areas": "averaged room sensors",
      "sat_room_src_external": "MQTT/REST sensor",
      "sat_room_src_thermostat": "thermostat",
      "sat_room_src_simulation": "simulation",
      "sat_room_src_estimate": "estimate",
      "sat_room_src_none": "none",
      "frost_on": "Frost protection is on.",
      "frost_on_room": "The room is {{temp}} ({{src}}). The gateway asks the boiler for heat until the room is 7 °C.",
      "frost_on_noval": "The gateway asks the boiler for heat until the room is 7 °C.",
      "frost_lost": "Frost protection is on, but the room temperature is missing.",
      "frost_lost_more": "It stops at most 6 hours after the last reading. Check the room sensor or the thermostat. Switching a sensor off can stop it at once.",
      "frost_none": "The gateway gives no frost protection now: it has no room temperature that it can use. It needs a reading of at most 5 minutes old from a BLE sensor, an MQTT/REST sensor or the thermostat.",
      "kv_frost": "Frost protection",
      "kv_frost_active": "On, room {{temp}}",
      "kv_frost_lost": "On, no room temperature",
      "kv_frost_ready": "Ready, room {{temp}}",
      "kv_frost_none": "No room temperature",
      "kv_frost_off": "Not active now",
      "sat_ble_pin": "SAT uses BLE sensor {{name}} for the room temperature. Confirm it, or choose another sensor.",
      "sat_ble_pin_confirm": "Confirm",
      "sat_ble_pin_change": "Change",
      "sat_curve_rec_insufficient": "Curve advice: not enough data yet (at least 6 hours of control).",
      "sat_curve_rec_increase": "Curve advice: the room stayed below target on average; a higher curve may help.",
      "sat_curve_rec_decrease": "Curve advice: the room stayed above target on average; a lower curve may help.",
      "sat_curve_rec_hold": "Curve advice: the curve fits; keep it.",
      "kv_24h_cycles": "Cycles",
      "kv_24h_duty": "Burner on (duty)",
      "kv_24h_overshoot": "Overshoot cycles",
      "kv_24h_underheat": "Underheat cycles",
      "kv_24h_long": "Long cycles",
      "kv_fetch_errors": "Fetch errors",
      "kv_humidity": "Humidity",
      "kv_i_term": "I term",
      "kv_i_not_applied": "(not applied: curve only until a room temperature)",
      "kv_indoor_sensor": "Indoor sensor",
      "kv_last_blocked_cmd": "Last blocked cmd",
      "kv_last_cycle": "Last cycle",
      "kv_last_update": "Last update",
      "kv_manufacturer": "Manufacturer",
      "kv_max_modulation": "Max modulation",
      "kv_modulation": "Modulation sent",
      "kv_ot_bus": "OT bus",
      "kv_ot_bus_weather": "OT bus / weather",
      "kv_outdoor_sensor": "Outdoor sensor",
      "kv_outdoor_temp": "Outdoor temp",
      "kv_p_term": "P term",
      "kv_pid_output": "PID output",
      "kv_pv_boost": "PV boost",
      "kv_pwm_flame": "PWM flame",
      "kv_raw_derivative": "Raw derivative",
      "kv_requesting": "Requesting",
      "kv_sim_flame": "Sim flame",
      "kv_sim_flow": "Sim flow",
      "kv_sim_modulation": "Sim modulation",
      "kv_sim_on_bench": "On (bench)",
      "kv_sim_return": "Sim return",
      "kv_sim_room": "Sim room",
      "kv_simulation": "Simulation",
      "kv_thermal_coeff": "Thermal-drop coefficient (learned)",
      "kv_solar_gain": "Solar gain",
      "kv_summer_mode": "Summer mode",
      "kv_thermal_learning": "Thermal learning",
      "kv_weather": "Weather",
      "kv_wind": "Wind",
      "kv_window_detection": "Window detection",
      "legend_flame": "Flame",
      "legend_flow": "Flow",
      "legend_mod": "Modulation",
      "legend_outside": "Outside",
      "legend_pid": "PID",
      "legend_room": "Room",
      "legend_room_sat": "Room (SAT)",
      "sat_room_src_other": "external",
      "legend_setpoint": "Setpoint",
      "log_pause": "⏸ Pause",
      "no": "No",
      "off": "Off",
      "on": "On",
      "sat_age_min_one": "updated {{count}} min ago",
      "sat_age_min_other": "updated {{count}} min ago",
      "sat_age_now": "updated just now",
      "sat_beta_body": "Field data helps us improve it. Please run the capture tool now and then (scripts/capture-mqtt-debug.bat on Windows, scripts/capture-mqtt-debug.sh on Linux or macOS) and share the transcript in the Discord #beta-testing channel (discord.gg/zjW3ju7vGQ) or as a GitHub issue (github.com/rvdbreemen/OTGW-firmware/issues).",
      "sat_beta_head": "SAT controls your boiler. This is a beta firmware.",
      "sat_big_at_target": "Idle · room at target",
      "sat_big_idle": "Idle",
      "sat_big_idle_above": "Idle · room above target",
      "sat_big_idle_status": "Idle · {{status}}",
      "sat_big_idle_anti_cycling": "Idle · anti-cycling pause",
      "sat_big_paused_ot": "Paused: no boiler connection",
      "sat_big_paused_outside": "Paused: no outside temperature",
      "sat_big_waiting": "Waiting to take over",
      "sat_big_waiting_boiler": "Waiting: no boiler connection",
      "sat_big_waiting_confirm": "Waiting for a confirmation",
      "sat_big_expired": "SAT is off: no confirmation",
      "sat_big_heating_to": "Heating to {{temp}}",
      "sat_big_off": "SAT is off",
      "sat_big_safety": "SAT stopped: no OpenTherm interface",
      "sat_big_summer": "Summer mode",
      "sat_big_window": "Window open",
      "sat_blocked_cmd_ago": "{{cmd}} ({{seconds}}s ago)",
      "sat_boiler_anti_cycling": "Anti-cycling",
      "sat_boiler_at_setpoint": "At setpoint",
      "sat_boiler_cooling": "Cooling",
      "sat_boiler_heating": "Heating",
      "sat_boiler_heating_hot_water": "Heating hot water",
      "sat_boiler_idle": "Idle",
      "sat_boiler_ignition_surge": "Ignition surge",
      "sat_boiler_modulating_down": "Modulating down",
      "sat_boiler_modulating_up": "Modulating up",
      "sat_boiler_off": "Off",
      "sat_boiler_overshoot_cooling": "Overshoot cooling",
      "sat_boiler_post_cycle": "Post-cycle",
      "sat_boiler_preheating": "Preheating",
      "sat_boiler_pump_starting": "Pump starting",
      "sat_boiler_stalled_ignition": "Stalled ignition",
      "sat_boiler_waiting_flame": "Waiting flame",
      "sat_curve_label": "{{system}} · coeff {{coeff}} · target {{target}}",
      "sat_cycle_good": "Good",
      "sat_cycle_insufficient": "Insufficient",
      "sat_cycle_none": "None",
      "sat_cycle_overshoot": "Overshoot",
      "sat_cycle_short": "Short",
      "sat_cycle_sub_continuous": "PID drives the burner continuously. SAT chooses the mode itself.",
      "sat_cycle_sub_off": "SAT is not actively controlling.",
      "sat_cycle_sub_pwm": "PID modulates the burner in PWM bursts. SAT chooses the mode itself.",
      "sat_cycle_uncertain": "Uncertain",
      "sat_cycle_underheat": "Underheat",
      "sat_cycle_underheat_pwm": "Underheat (PWM)",
      "sat_default": "default",
      "sat_default_value": "default ({{value}}°C)",
      "sat_dhw_off": "off",
      "sat_dhw_range_boiler": "Boiler DHW range {{lb}}–{{ub}} °C (MsgID 48), usable {{lo}}–{{hi}} °C",
      "sat_dhw_range_default": "Default range {{min}}–{{max}} °C (no MsgID 48 from the boiler)",
      "sat_dial_caption": "target · room {{room}}",
      "sat_geo_denied": "Location denied: the browser blocked access",
      "sat_geo_detecting": "Detecting…",
      "sat_geo_error": "Location error",
      "sat_geo_hint": "Set your location under {{link}}, or let Home Assistant publish sat/sun_elevation.",
      "sat_geo_link": "Settings › Location",
      "sat_sun_from_ha": "Sun position from Home Assistant (sat/sun_elevation): {{deg}}°. No location needed.",
      "sat_sun_ha_weather_loc": "The weather fetch still needs a location, set under Settings › Location.",
      "sat_geo_timeout": "Location timed out",
      "sat_geo_unavailable": "Location unavailable",
      "sat_just_now": "Just now",
      "sat_learning": "Learning…",
      "sat_legend_active_curve": "active curve (c={{coeff}})",
      "sat_legend_current": "current point",
      "sat_legend_markers": "calibration markers",
      "sat_marker_added": "Marker added: {{out}}° out, {{flow}}° flow",
      "sat_marker_delete": "Delete this marker",
      "sat_marker_deleted": "Marker deleted",
      "sat_marker_error": "Marker: {{message}}",
      "sat_marker_flow": "{{value}}° flow",
      "sat_marker_max": "20 markers is the maximum; delete one first",
      "sat_marker_none": "No calibration markers yet.",
      "sat_marker_out": "{{value}}° out",
      "sat_max_chosen": "{{shown}}°C (chosen {{chosen}}°C)",
      "sat_max_range_boiler": "Boiler range {{lb}}–{{ub}} °C (MsgID 49)",
      "sat_max_range_default": "Default range {{min}}–{{max}} °C (no MsgID 49 from the boiler)",
      "sat_min_ago": "{{minutes}} min ago",
      "sat_mode_continuous": "Continuous",
      "sat_mode_off": "Off",
      "sat_mode_pwm": "PWM",
      "sat_never": "Never",
      "sat_no_location": "No location set",
      "sat_preset_activity": "Activity",
      "sat_preset_away": "Away",
      "sat_preset_comfort": "Comfort",
      "sat_preset_eco": "Eco",
      "sat_preset_home": "Home",
      "sat_preset_none": "None",
      "sat_preset_sleep": "Sleep",
      "sat_pv_boost_active": "Active {{value}}",
      "sat_raw_data": "Raw data (JSON)",
      "sat_sim_change_failed": "Could not change simulation (a real boiler may be connected).",
      "sat_sim_unavailable": "A real boiler is connected. Bench simulation is unavailable.",
      "sat_status_retrying": "Couldn’t load SAT status. Retrying…",
      "sat_status_lowheap": "The gateway is short of memory right now. Retrying…",
      "sat_noloc_nostatus": "Your location is not set (0,0), so the self-tune cannot place the sun.",
      "sat_status_unavailable": "SAT status is unavailable on this device.",
      "sat_summer_active_hours": "Active ({{hours}} h)",
      "sat_system_radiator": "radiator",
      "sat_system_underfloor": "underfloor",
      "sat_takeover": "Takeover (MQTT lost)",
      "sat_tune_days": "{{days}}/{{need}} counted hours in the window",
      "sat_tune_dec_hold": "held",
      "sat_tune_dec_lower": "lowered",
      "sat_tune_dec_raise": "raised",
      "sat_tune_excl_item": "{{reason}} {{hours}} h",
      "sat_tune_excluded": "Hours not counted: {{list}}",
      "sat_tune_excluded_none": "No hours left out",
      "sat_tune_last": "Last hour: {{decision}} ({{reason}})",
      "sat_tune_last_none": "No hour closed yet",
      "sat_tune_off": "Self-tune is off",
      "sat_tune_r_at_limit": "coefficient at its limit",
      "sat_tune_r_coeff_changed": "coefficient changed",
      "sat_tune_r_day_not_counted": "hour not counted",
      "sat_tune_r_dhw": "hot water",
      "sat_tune_r_few_days": "window not full yet",
      "sat_tune_r_few_ticks": "too few samples",
      "sat_tune_r_flame_off": "flame off",
      "sat_tune_r_inside_band": "curve fits",
      "sat_tune_r_min_mod": "at minimum modulation",
      "sat_tune_r_no_floating": "no data at target",
      "sat_tune_r_no_loc": "no location set",
      "sat_tune_r_no_phases": "no room temperature data",
      "sat_tune_r_no_room": "room temperature lost",
      "sat_tune_r_diag_event": "burner did not ignite, or heating failed",
      "sat_tune_r_no_sun": "no sun position",
      "sat_tune_r_no_ticks": "no data",
      "sat_tune_r_no_warmup": "no warm-up data",
      "sat_tune_r_not_controlling": "SAT held back",
      "sat_tune_r_not_sat": "SAT not active",
      "sat_tune_r_phases_agree": "warm-up and at-target agree",
      "sat_tune_r_phases_disagree": "warm-up and at-target disagree",
      "sat_tune_r_few_parts": "window covers too few parts of the day",
      "sat_tune_r_parts_disagree": "parts of the day disagree",
      "sat_tune_r_pending": "waiting for new hours after a step",
      "sat_tune_r_no_clock_legacy": "no clock, simple rule",
      "sat_tune_r_pwm": "PWM",
      "sat_tune_r_sun": "sun too high",
      "sat_tune_r_target_change": "target changed recently",
      "sat_tune_r_no_demand": "room above target, no heat demand",
      "sat_tune_title": "Self-tune",
      "sat_tune_back": "Set slope back to {{to}}",
      "sat_tune_back_confirm": "Set the heating curve slope back from {{from}} to {{to}}?",
      "sat_tune_back_on": "Self-tune stays on and starts counting again, so it can change the slope again. To keep your own slope, switch self-tune off in Settings.",
      "sat_tune_why_lower": "Last step down: the control asked for cooler water than the heating curve gave.",
      "sat_tune_why_raise": "Last step up: the control asked for warmer water than the heating curve gave.",
      "send_failed": "Send failed",
      "yes": "Yes"
    },
    "values": {
      "save_failed_http": "Save failed (HTTP {{status}})",
      "save_failed": "Save failed",
      "ble_needs_psram": "BLE needs PSRAM. This board has none, so BLE stays off: the scanner uses up the memory the gateway needs.",
      "ble_clearing": "Clearing roster…",
      "ble_title": "BLE sensors",
      "ble_slots": "{{used}} / {{max}} slots used",
      "ble_slots_prefix": "{{used}} / {{max}} slots used · prefix \"{{prefix}}\"",
      "ble_rescan": "Rescan",
      "ble_scanning": "Scanning…",
      "ble_scanning_toast": "Scanning for BLE sensors…",
      "ble_state_starting": "The search is starting…",
      "ble_state_idle": "The gateway is not searching, because no sensor is chosen. Press Rescan to search.",
      "ble_state_low_memory": "The search cannot start: the gateway has too little free memory. It tries again every minute. If this message stays, restart the gateway and press Rescan soon after.",
      "ble_state_failed": "Bluetooth did not start. Restart the gateway to try again.",
      "ble_state_off": "BLE is switched off, so the gateway does not search. Switch on “Enable BLE sensors” first.",
      "ble_clear": "Clear roster",
      "ble_clear_confirm": "Click again to clear all",
      "ble_none": "No BLE sensors discovered yet. Press Rescan and put a sensor in range.",
      "ble_unnamed": "(unnamed)",
      "ble_selected": "selected",
      "ble_key": "key",
      "ble_select": "Select",
      "ble_forget": "Forget",
      "ble_name_placeholder": "Name (e.g. Living room)",
      "ble_save_name": "Save name",
      "ble_name_saved": "Name saved",
      "ble_name_cleared": "Name cleared",
      "ble_bindkey_placeholder": "32-hex bindkey",
      "ble_set_key": "Set",
      "ble_add_title": "Add encrypted sensor",
      "ble_add": "Add",
      "none_option": "-- none --",
      "trigger_boiler_fault": "Boiler: fault",
      "trigger_boiler_ch": "Boiler: CH active",
      "trigger_boiler_dhw": "Boiler: DHW active",
      "trigger_boiler_flame": "Boiler: flame on",
      "trigger_boiler_cooling": "Boiler: cooling active",
      "trigger_boiler_ch2": "Boiler: CH2 active",
      "trigger_boiler_diag": "Boiler: diagnostic",
      "trigger_boiler_elec": "Boiler: electricity production",
      "trigger_tstat_ch": "Thermostat: CH enable",
      "trigger_tstat_dhw": "Thermostat: DHW enable",
      "trigger_tstat_cooling": "Thermostat: cooling enable",
      "trigger_tstat_otc": "Thermostat: OTC active",
      "trigger_tstat_ch2": "Thermostat: CH2 enable",
      "trigger_tstat_summer": "Thermostat: summer/winter",
      "trigger_tstat_dhwblock": "Thermostat: DHW blocking",
      "trigger_tstat_bit7": "Thermostat: bit 7 (reserved)",
      "enum_auto": "Auto",
      "enum_room_thermostat": "Thermostat",
      "enum_room_external": "MQTT/REST sensor",
      "enum_room_ble": "BLE sensor",
      "enum_room_areas": "Averaged room sensors",
      "enum_gas_boiler": "Gas Boiler",
      "enum_heat_pump": "Heat Pump",
      "enum_hybrid": "Hybrid",
      "enum_onoff_hp": "On/off heat pump, 3 h cycle (experimental)",
      "enum_radiators": "Radiators",
      "enum_underfloor": "Underfloor",
      "enum_min_default": "{{minutes}} min (default)",
      "enum_min": "{{minutes}} min",
      "enum_min_hp_only": "{{minutes}} min (heat pump only)",
      "enum_autodetect": "Auto-detect",
      "enum_board_classic_mini": "Original OTGW (LOLIN S3 Mini)",
      "enum_board_classic_pro": "Original OTGW (LOLIN S3 Mini Pro)",
      "enum_board_otgw32": "OTGW32",
      "enum_board_diyless": "DIYLESS shields on LOLIN S3 Mini",
      "enum_after_pwm": "Continue in PWM (default)",
      "enum_after_cont": "Start in continuous",
      "enum_comfort": "Comfort",
      "enum_eco": "Eco",
      "enum_other": "Other",
      "otmon": {
        "flamestatus": "Flame Status",
        "chenable": "Central Heating Enabled",
        "chmodus": "Central Heating Status",
        "ch2enable": "Central Heating 2 Enabled",
        "ch2modus": "Central Heating 2 Status",
        "dhwenable": "Domestic Hot Water Enabled",
        "dhwmode": "Domestic Hot Water Status",
        "diagnosticindicator": "Diagnostic Indicator",
        "faultindicator": "Fault Indicator",
        "outsidetemperature": "Outside Temperature",
        "roomtemperature": "Room Temperature",
        "roomsetpoint": "Room Temperature Setpoint",
        "remoteroomsetpoint": "Remote Room Temperature Setpoint",
        "relmodlvl": "Relative Modulation Level",
        "maxrelmodlvl": "Max. Rel. Modulation Level",
        "chwaterpressure": "Central Heating Water Pressure",
        "boilertemperature": "Boiler Temperature",
        "returnwatertemperature": "Return Water Temperature",
        "controlsetpoint": "Control Setpoint",
        "maxchwatersetpoint": "Max. CH Water Setpoint",
        "dhwtemperature": "Domestic Hot Water Temperature",
        "dhwsetpoint": "Domestic Hot Water Setpoint",
        "oemfaultcode": "OEM Fault Code",
        "oemdiagnosticcode": "OEM Diagnostic Code",
        "coolingmodus": "Cooling Enabled",
        "coolingactive": "Cooling Status",
        "otcactive": "Outside Temp Compensation",
        "servicerequest": "Service Request",
        "lockoutreset": "Lockout Reset",
        "lowwaterpressure": "Low Water Pressure",
        "gasflamefault": "Gas/Flame Fault",
        "airtemp": "Air Pressure Fault",
        "waterovertemperature": "Water Over-Temperature",
        "numberofsensors": "Number of Temperature Sensors",
        "s0powerkw": "S0 Actual Power",
        "s0intervalcount": "S0 Interval Pulses",
        "s0totalcount": "S0 Total Pulses"
      },
      "edit_label_title": "Edit label for {{id}}",
      "edit_label_aria": "Edit label for sensor {{id}}",
      "loading": "Loading…",
      "no_data": "no data",
      "age_ago": "{{age}} ago",
      "age_ago_atleast": "≥ {{age}} ago",
      "updated_ago": "Updated {{age}} ago"
    }
  };
  var I18N_LANGS = ['en', 'nl', 'de', 'el', 'it', 'es', 'pt', 'da', 'sv', 'fi', 'cs', 'sk', 'sl', 'hr', 'hu', 'ro', 'bg', 'et', 'lv', 'lt', 'mt', 'ga'];
  var I18N_REMOTE = ['nl', 'de', 'el', 'it', 'es', 'pt', 'da', 'sv', 'fi', 'cs', 'sk', 'sl', 'hr', 'hu', 'ro', 'bg', 'et', 'lv', 'lt', 'mt', 'ga'];   // ADR-362, ADR-436: must match "remote" in i18n/packs.json
  var I18N_PAGES = 'https://rvdbreemen.github.io/OTGW-firmware/';
  var i18nLang = 'en';
  var i18nPack = null;
  var i18nWanted = 'en';   // the latest requested language; a late reply for another one is dropped

  function i18nPickLang(langs, supported, override) {
    var list = [override].concat(langs || []);
    for (var i = 0; i < list.length; i++) {
      var base = String(list[i] || '').toLowerCase().split(/[-_]/)[0];
      if (base && supported.indexOf(base) >= 0) return base;
    }
    return 'en';
  }

  // ADR-428 (amends ADR-362): the user's own choice from the menu goes first; without one the page follows the
  // browser languages, also for a pack from GitHub Pages. Only an own choice is stored (setLang), never this result.
  function i18nInitialLang(override, navLangs) {
    if (override) {
      var o = i18nPickLang([], I18N_LANGS, override);
      if (o !== 'en' || String(override).toLowerCase().split(/[-_]/)[0] === 'en') return o;
    }
    return i18nPickLang(navLangs, I18N_LANGS, null);
  }

  // Release tags to try for a remote pack: the running version's own Pages folder (fwversion
  // without +build), or the tags that channels.json names (an alpha build has no folder there).
  function i18nRemoteTags(fwversion, channels) {
    var tags = [];
    var v = String(fwversion || '').split('+')[0];
    if (v) tags.push('v' + v);
    if (channels && typeof channels === 'object') {
      ['beta', 'stable'].forEach(function (c) {
        var tag = channels[c] && channels[c].tag;
        if (typeof tag === 'string' && tag && tags.indexOf(tag) < 0) tags.push(tag);
      });
    }
    return tags;
  }

  // As ADR-262/318: no cookies, no referrer; GitHub sees the browser's address and the page origin.
  function i18nFetchPack(url) {
    return fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (pack) {
        if (!pack || typeof pack !== 'object' || Array.isArray(pack)) throw new Error('not a pack');
        return pack;
      });
  }

  // Some t() output reaches innerHTML or an attribute value, so a pack from another origin may carry no markup of its
  // own (security reviews, TASK-3566): a remote string keeps only the tags of its English string, the same tags in the
  // same order, and no other '<'; outside those tags '"', '>' and '&' appear at most as often as in the English string, and
  // an apostrophe becomes the typographic one, so the string cannot close an attribute. A key without English
  // (settings.help.*, English in the firmware) counts as English without tags or those characters. Anything else is
  // dropped, so English shows for that key.
  function i18nSafeRemotePack(pack, path) {
    var out = {};
    var pre = path ? path + '.' : '';
    Object.keys(pack).forEach(function (k) {
      var v = pack[k];
      if (v && typeof v === 'object' && !Array.isArray(v)) { out[k] = i18nSafeRemotePack(v, pre + k); return; }
      if (typeof v !== 'string') return;
      var tags = v.match(/<[^<>]*>/g) || [];
      if (v.replace(/<[^<>]*>/g, '').indexOf('<') >= 0) return;
      var en = i18nLookup(I18N_EN, pre + k);
      if (en === undefined) en = '';
      var enTags = en.match(/<[^<>]*>/g) || [];
      if (tags.join('') !== enTags.join('')) return;
      var text = v.replace(/<[^<>]*>/g, ''), enText = en.replace(/<[^<>]*>/g, '');
      for (var i = 0; i < 3; i++) {
        var c = '">&'.charAt(i);
        if (text.split(c).length > enText.split(c).length) return;   // fewer is safe: the English string fits that sink
      }
      out[k] = v.replace(/\x27/g, '\u2019');   // \x27: an apostrophe; written so, a quote in a regex trips brace-matching test harnesses
    });
    return out;
  }

  // done(pack) with the first pack found, done(null) when none (offline, or nothing published).
  function loadRemotePack(lang, done) {
    withDeviceInfo(function (d) {
      var tried = [];
      function tryTags(tags, next) {
        var tag = tags.shift();
        if (!tag) { next(); return; }
        if (tried.indexOf(tag) >= 0) { tryTags(tags, next); return; }
        tried.push(tag);
        i18nFetchPack(I18N_PAGES + 'releases/' + tag + '/i18n/' + lang + '.json')
          .then(done, function () { tryTags(tags, next); });
      }
      tryTags(i18nRemoteTags(d && d.fwversion, null), function () {
        fetch(I18N_PAGES + 'channels.json', { credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-cache' })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (ch) { tryTags(i18nRemoteTags(null, ch), function () { done(null); }); },
                function () { done(null); });
      });
    });
  }

  function i18nLookup(dict, key) {
    var node = dict;
    var parts = key.split('.');
    for (var i = 0; i < parts.length; i++) {
      if (!node || typeof node !== 'object' || !Object.prototype.hasOwnProperty.call(node, parts[i])) return undefined;
      node = node[parts[i]];
    }
    return (typeof node === 'string' && node !== '') ? node : undefined;
  }

  // The pack's string, else the English one; undefined when neither has the key.
  function i18nString(key) {
    var s = i18nPack ? i18nLookup(i18nPack, key) : undefined;
    if (s === undefined) s = i18nLookup(I18N_EN, key);
    return s;
  }

  function t(key, params) {
    var p = params || {};
    var k = key;
    if (typeof p.count === 'number') {
      var form = p.count === 1 ? 'one' : 'other';
      try { form = new Intl.PluralRules(i18nLang).select(p.count); } catch (e) { }
      // A key without plural forms (for example an aria-label with a count) uses the plain key.
      k = (i18nString(key + '_' + form) !== undefined) ? key + '_' + form : (i18nString(key + '_other') !== undefined ? key + '_other' : key);
    }
    var s = i18nString(k);
    if (s === undefined) return key;   // a visible hint of a missing key
    return s.replace(/\{\{\s*(\w+)\s*\}\}/g, function (m, name) {
      return Object.prototype.hasOwnProperty.call(p, name) ? String(p[name]) : m;
    });
  }

  function applyI18n(root) {
    var scope = root || document;
    var attrs = [['data-i18n', null], ['data-i18n-title', 'title'], ['data-i18n-placeholder', 'placeholder'], ['data-i18n-aria-label', 'aria-label']];
    attrs.forEach(function (a) {
      scope.querySelectorAll('[' + a[0] + ']').forEach(function (el) {
        var text = t(el.getAttribute(a[0]));
        if (a[1]) el.setAttribute(a[1], text);
        else el.textContent = text;
      });
    });
    if (scope === document && document.documentElement) document.documentElement.lang = i18nLang;
  }

  // English renders first; the pack swaps the text in when it arrives. A failed fetch
  // (the device file queue answers 503 when busy) is tried once more, then English stays.
  function loadI18nPack(lang, done, tries) {
    if (lang === 'en') { i18nLang = 'en'; i18nPack = null; if (done) done(true); return; }
    if (I18N_REMOTE.indexOf(lang) >= 0) {   // TASK-3566: from GitHub Pages; English stays when it fails
      loadRemotePack(lang, function (pack) {
        if (lang !== i18nWanted) return;
        if (pack) { i18nPack = i18nSafeRemotePack(pack, ''); i18nLang = lang; }
        if (done) done(!!pack);
      });
      return;
    }
    tries = (tries === undefined) ? 2 : tries;
    fetch('i18n/' + lang + '.json', { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (pack) {
        if (!pack || typeof pack !== 'object') throw new Error('not an object');
        if (lang !== i18nWanted) return;
        i18nPack = pack; i18nLang = lang;
        if (done) done(true);
      })
      .catch(function () {
        if (lang !== i18nWanted) return;
        if (tries > 1) { setTimeout(function () { loadI18nPack(lang, done, tries - 1); }, 3000); return; }
        if (done) done(false);
      });
  }

  function initI18n() {
    var override = null;
    try { override = localStorage.getItem('otgw.lang'); } catch (e) { }
    var lang = i18nInitialLang(override, navigator.languages || [navigator.language]);
    applyI18n(document);
    syncLangMenu(lang);
    i18nWanted = lang;
    loadI18nPack(lang, function (ok) { if (ok && lang !== 'en') { applyI18n(document); i18nRerender(); } syncLangMenu(i18nLang); });
    initLangMenu();
  }

  // Header language dropdown (TASK-1764): the summary shows the active flag and code, the entries
  // switch the language live. The choice is the localStorage override read by initI18n().
  function syncLangMenu(lang) {
    var menu = document.getElementById('langMenu');
    if (!menu) return;
    var sum = menu.querySelector('summary');
    menu.querySelectorAll('li a').forEach(function (a) {
      var on = a.getAttribute('data-lang') === lang;
      a.classList.toggle('active', on);
      if (on) {
        a.setAttribute('aria-current', 'true');
        sum.setAttribute('aria-label', t('lang.label') + ': ' + a.querySelector('.nm').textContent);
        sum.setAttribute('title', t('lang.label'));
        sum.querySelector('.flag').className = a.querySelector('.flag').className;
        sum.querySelector('.code').textContent = a.querySelector('.code').textContent;
      } else a.removeAttribute('aria-current');
    });
  }

  // Text that JS builds once (theme button, view label, connection strip and map, tables, settings,
  // SAT and override panels) is rebuilt in the new language; each renderer keeps its own state.
  // TASK-4024: a draw that happens once, from an answer of the gateway, keeps itself in i18nAgain under its own name (the last one wins).
  // A language change, or a pack that comes in after the answer, then draws the same answer again, without a request.
  var i18nAgain = {};
  // Fixed text on an element that JS fills or changes: applyI18n() follows it. Without a key the text is not ours to
  // translate; the key then goes away, else applyI18n() puts the first text of the markup back.
  function i18nText(el, key, text) {
    if (key) el.setAttribute('data-i18n', key); else el.removeAttribute('data-i18n');
    el.textContent = key ? t(key) : text;
  }
  function i18nRerender() {
    Object.keys(i18nAgain).forEach(function (k) { try { i18nAgain[k](); } catch (e) { } });   // first: the connection map below reads the texts of the last health answer
    [function () { applyTheme(document.documentElement.getAttribute('data-theme') === 'dark'); },
         function () { var d = null; try { d = localStorage.getItem('otgw-v2-design'); } catch (e) { } showDesign(d || 'a'); },
         locRerenderAll, setLiveLink, renderCreditsPage, scrollActiveSeg, renderConnStrip, renderHdrNet, renderConnMap, renderConnDetail, renderStats, renderStatsOvr, renderSupport, renderValues,
         renderSettings, renderSatSettings, renderOvrPanel, scheduleRender, updateSaveBar, renderFsBanner, renderHomeFrost,
         function () { if (document.getElementById('regNote')) regNoteDraw(regNoteGet().split(' ')[1]); },
         syncSatBetaNotice,   // TASK-3861: the SAT beta notice text follows the language
         satRedraw, renderUpdNotice, showBleDiscoverGroup, drawLogPause, function () { if (dialOffShown) applyDialMode(); },   // TASK-4024
         function () { if (isMonitorVisible('mgraph')) renderGraph(); }   // TASK-1821: legend labels, without waiting for data
        ].forEach(function (f) { try { f(); } catch (e) { } });
  }

  function setLang(lang) {
    i18nWanted = lang;
    try { localStorage.setItem('otgw.lang', lang); } catch (e) { }   // the own choice, kept also when its pack does not load now
    loadI18nPack(lang, function (ok) {
      if (ok) {
        applyI18n(document);
        i18nRerender();
      }
      syncLangMenu(i18nLang);
    });
  }

  function initLangMenu() {
    var menu = document.getElementById('langMenu');
    if (!menu || menu.getAttribute('data-bound')) return;
    menu.setAttribute('data-bound', '1');
    menu.querySelectorAll('li a').forEach(function (a) {
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        setLang(a.getAttribute('data-lang'));
        menu.removeAttribute('open');
      });
    });
    // Language menu with many packs: the list scrolls (v2.css) and this box on top filters it by native
    // name, English name, code or country. The input is in v2.html; its label is the existing language key.
    var aliases = { en: 'english uk britain england', nl: 'dutch netherlands holland', de: 'german germany deutschland',
      el: 'greek greece', it: 'italian italy', es: 'spanish spain espana', pt: 'portuguese portugal',
      da: 'danish denmark', sv: 'swedish sweden', fi: 'finnish finland', cs: 'czech czechia', sk: 'slovak slovakia',
      sl: 'slovenian slovenia', hr: 'croatian croatia', hu: 'hungarian hungary', ro: 'romanian romania',
      bg: 'bulgarian bulgaria', et: 'estonian estonia', lv: 'latvian latvia', lt: 'lithuanian lithuania',
      mt: 'maltese malta', ga: 'irish ireland gaeilge' };
    var search = menu.querySelector('.lang-search-input');
    var langItems = [];
    menu.querySelectorAll('ul > li').forEach(function (li) {
      var a = li.querySelector('a[data-lang]');
      if (a) {
        var code = (a.getAttribute('data-lang') || '').toLowerCase();
        a.setAttribute('data-lang-hay', [li.textContent || '', code, aliases[code] || ''].join(' ').toLowerCase());
        langItems.push(li);
      }
    });
    function filterLang() {
      if (!search) return;
      var words = (search.value || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
      langItems.forEach(function (li) {
        var a = li.querySelector('a[data-lang]');
        var hay = (a && a.getAttribute('data-lang-hay')) || '';
        var ok = words.every(function (w) { return hay.indexOf(w) !== -1; });
        if (ok) li.removeAttribute('hidden'); else li.setAttribute('hidden', '');
      });
    }
    if (search) {
      search.addEventListener('input', filterLang);
      search.addEventListener('keydown', function (ev) {
        if (ev.key !== 'Enter') return;
        ev.preventDefault();
        var first = langItems.filter(function (li) { return !li.hasAttribute('hidden'); })[0];
        var pick = first && first.querySelector('a[data-lang]');
        if (pick) pick.click();
      });
    }
    menu.addEventListener('toggle', function () {
      if (menu.hasAttribute('open') && search) { search.value = ''; filterLang(); search.focus(); }
    });
    document.addEventListener('pointerdown', function (ev) {
      if (menu.hasAttribute('open') && !menu.contains(ev.target)) menu.removeAttribute('open');
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Escape' || !menu.hasAttribute('open')) return;
      menu.removeAttribute('open');
      menu.querySelector('summary').focus();
    });
  }

  // ---------- theme (localStorage key otgw-theme) ----------
  function applyTheme(dark) {
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    // TASK-1830 (replaces TASK-1692 D1): a Light/Dark segmented switch as on the OTGW site. Each button
    // keeps its label; aria-pressed tells which theme is on (WAI-ARIA button group pattern).
    document.querySelectorAll('#themeSwitch [data-theme-set]').forEach(function (b) {
      b.setAttribute('aria-pressed', (b.getAttribute('data-theme-set') === 'dark') === !!dark ? 'true' : 'false');
    });
  }
  function initTheme() {
    applyTheme(document.documentElement.getAttribute('data-theme') === 'dark');
    document.querySelectorAll('#themeSwitch [data-theme-set]').forEach(function (b) {
      b.addEventListener('click', function () {
        var dark = b.getAttribute('data-theme-set') === 'dark';
        applyTheme(dark);
        try { localStorage.setItem('otgw-theme', dark ? 'dark' : 'light'); } catch (e) { }
      });
    });
  }

  // The data services card of the Credits page (ADR-318): the same sentences as the location dialog and the SAT weather card, from the
  // credits.* pack keys, each with a link to the service. Names are not translated.
  function renderCreditsPage() {
    document.querySelectorAll('#creditsData [data-credit]').forEach(function (el) {
      el.innerHTML = locCreditHtml(el.getAttribute('data-credit'), el.getAttribute('data-credit-url'), el.getAttribute('data-credit-name'));
    });
  }

  // ---------- page navigation ----------
  // opts.tab: the caller picks the Monitor tab itself (shown, not stored, no stored-tab restore).
  // TASK-2958 (spec T3 section 2): the active item of a group carries aria-current; the others have none.
  function setAriaCurrent(el, on, val) { if (on) el.setAttribute('aria-current', val); else el.removeAttribute('aria-current'); }
  // The tab row scrolls sideways on a phone; a language pack that arrives later makes the labels wider, so this also runs after it.
  function scrollActiveSeg() {
    var a = document.querySelector('.seg.active');
    if (a && a.scrollIntoView) { try { a.scrollIntoView({ inline: 'nearest', block: 'nearest' }); } catch (e) { } }
  }
  function showPage(p, opts) {
    document.querySelectorAll('.seg').forEach(function (s) {
      s.classList.toggle('active', s.dataset.page === p);
      setAriaCurrent(s, s.dataset.page === p, 'page');   // TASK-2958
    });
    ['home', 'sat', 'monitor', 'settings', 'advanced', 'credits', 'diagnose'].forEach(function (k) {
      var el = document.getElementById('page-' + k);
      if (el) el.classList.toggle('active', k === p);
    });
    // The tab row scrolls sideways on a phone: keep the active tab in view (load, deep link, tab change).
    scrollActiveSeg();
    if (p === 'credits') renderCreditsPage();
    try { localStorage.setItem('otgw-v2-page', p); } catch (e) { }
    // TASK-986: the SAT page polls /api/v2/sat/status only while it is visible.
    // Stop the poll on every navigation, then (re)arm it when entering the page.
    satPageStop();
    if (p !== 'settings') { pendingReveal = ''; pendingRevealKey = ''; pendingRevealCard = ''; }   // a link into Settings reveals once, for that visit
    if (p === 'monitor') {
      // TASK-1312: re-assert the tab the user last clicked (validated against the tabs that exist),
      // unless the caller names the tab itself.
      var want = opts && opts.tab ? opts.tab : null;
      var mt = null; if (!want) { try { mt = localStorage.getItem('otgw-v2-montab'); } catch (e) { } }
      var mtab = null;
      document.querySelectorAll('#page-monitor .subtab').forEach(function (s) { if ((want || mt) && s.dataset.tab === (want || mt)) mtab = s; });
      if (mtab) showTab(mtab.dataset.tab);
      else {
        // TASK-2982: no stored tab; the tab marked active in the markup is the current one
        document.querySelectorAll('#page-monitor .subtab').forEach(function (s) { setAriaCurrent(s, s.classList.contains('active'), 'true'); });
        if (isMonitorLogVisible()) renderLog();
      }
    }
    if (p === 'settings') fetchSettings();
    if (p === 'sat') satPageStart();
    if (p === 'diagnose') diagnosePageEnter();
    // TASK-982: entering Advanced re-asserts its active sub-tab (restore-on-refresh,
    // TASK-808) and loads that tab's data on demand.
    if (p === 'advanced') {
      var at = null; try { at = localStorage.getItem('otgw-v2-advtab'); } catch (e) { }
      showAdvTab(at || 'pic');
      initPicTabGate();   // TASK-1843
    }
  }

  // ---------- Home concept chips (A/B/C) ----------
  var VIEW_LABEL_KEYS = { a: 'core.view_system', b: 'core.view_glance', c: 'core.view_mission' };
  function showDesign(d) {
    document.querySelectorAll('.vp-item').forEach(function (s) {
      s.classList.toggle('active', s.dataset.design === d);
    });
    ['a', 'b', 'c'].forEach(function (k) {
      var el = document.getElementById('design-' + k);
      if (el) el.classList.toggle('active', k === d);
    });
    var lbl = document.getElementById('viewPickLabel');
    if (lbl) lbl.textContent = t(VIEW_LABEL_KEYS[d] || VIEW_LABEL_KEYS.a);
    try { localStorage.setItem('otgw-v2-design', d); } catch (e) { }
    if (typeof renderActive === 'function') renderActive();
  }
  function closeViewMenu() {
    var m = document.getElementById('viewPickMenu'); if (m) m.classList.remove('show');
    var b = document.getElementById('viewPickBtn'); if (b) b.setAttribute('aria-expanded', 'false');
  }

  // ---------- Monitor sub-tabs ----------
  // Scoped to #page-monitor so the Advanced page's own .subtab/.mpanel elements
  // (TASK-982) are never toggled by this switcher, and vice-versa.
  function showTab(t, fromUser) {
    document.querySelectorAll('#page-monitor .subtab').forEach(function (s) {
      s.classList.toggle('active', s.dataset.tab === t);
      setAriaCurrent(s, s.dataset.tab === t, 'true');   // TASK-2958
    });
    // TASK-1312: only a tab the user clicked is remembered; one opened from code is shown, not stored.
    if (fromUser) { try { localStorage.setItem('otgw-v2-montab', t); } catch (e) { } }
    document.querySelectorAll('#page-monitor .mpanel').forEach(function (el) {
      el.classList.toggle('active', el.id === t);
    });
    if (t === 'mlog') renderLog();
    else if (t === 'mvalues') { renderValues(); fetchOtmonitor(); if (!dallasLabelsLoaded) loadDallasLabels(); }   // TASK-1223.14/.15
    else if (t === 'mstats') { renderStats(); fetchStatsPanels(); }
    else if (t === 'msupport') { renderSupport(); fetchOtSupport(); }
    else if (t === 'mgraph') { graphReadoutHide(); renderGraph(); gHistFails = 0; loadGraphHistory(); }   // TASK-1296, TASK-1297
    else if (t === 'mconn') {
      fetchConn();
      // TASK-1241: otdirect/overrides 503s on a PIC board; skip it only on an explicit non-OT-Direct snapshot.
      withDeviceInfo(function (d) { if (!d || d.otcommandinterface === 'OT-Direct') fetchOtdOvr(); });
    }
  }

  // ---------- Advanced sub-tabs (TASK-982): PIC / Debug / File System / System ----------
  // TASK-1843: without a PIC (OT-Direct) the PIC firmware tab has nothing to offer: hide it, and leave
  // it for Debug Information when it was the open tab. Only a known answer decides (fetchPic/initPicTabGate).
  // The board's command interface once the device has answered: true = PIC, false = OT-Direct (or another non-PIC), null = not known yet.
  // Only a known answer hides anything (an unknown one leaves the UI as it was).
  var boardIsPic = null;
  // device/info has_output_pin === false: the board has no pad for the GPIO output (TASK-3120), so its group is hidden; absent or true = shown.
  var boardNoOutputPin = false;
  // device/info module_kind (TASK-3529, eFuse): 'flash-psram' = a LOLIN S3 Mini / Mini Pro module; null = not known.
  var boardModuleKind = null;
  // ADR-357 item 5 (TASK-3525): Auto, a LOLIN module and no PIC is the one case auto-detect cannot settle
  // (a Classic whose PIC does not answer, or DIYLESS shields). Only known answers show it.
  function boardBannerShown() {
    var bm = setData && setData.boardmode;
    return !!bm && String(bm.value) === '0' && boardIsPic === false && boardModuleKind === 'flash-psram';
  }
  function boardBanner() {
    var p = document.createElement('p'); p.className = 'cat-desc board-banner'; p.id = 'boardBanner'; p.setAttribute('role', 'note');
    p.textContent = t('settings.board_banner_lolin_nopic');
    return p;
  }
  function boardHidesKey(k) {
    if (k === 'pictempsensor' && boardIsPic === false) return true;   // PIC Classic only (settingsHelp.h)
    // The boot commands are PIC commands: sendPICBootCommands() returns at once without a PIC (OTGW-Core.ino:1559-1561), so on OT-Direct both rows do nothing.
    if ((k === 'otgwcommandenable' || k === 'otgwcommands') && boardIsPic === false) return true;
    return boardNoOutputPin && SET_META[k] && SET_META[k].cat === 'outputs';
  }
  function applyPicTabGate(isPic, noOutputPin) {
    var changed = boardIsPic !== isPic; boardIsPic = isPic;
    if (noOutputPin !== undefined && boardNoOutputPin !== noOutputPin) { boardNoOutputPin = noOutputPin; changed = true; }
    var sub = document.querySelector('#nav [data-page="advanced"] small, .seg[data-page="advanced"] small');   // no PIC tab, so no 'pic' in the nav subtitle
    if (sub) { var sk = isPic ? 'h_home.nav_advanced_sub' : 'h_home.nav_advanced_sub_otd'; sub.setAttribute('data-i18n', sk); sub.textContent = t(sk); }
    if (changed && document.getElementById('setRail') && setData && Object.keys(setData).length) renderSettings();   // the settings rows depend on the board
    var tab = document.querySelector('#advTabs .subtab[data-adv="pic"]'); if (!tab) return;
    tab.hidden = !isPic;
    if (!isPic && tab.classList.contains('active')) showAdvTab('debug');
  }
  function initPicTabGate() {
    withDeviceInfo(function (d) {
      if (d && typeof d.module_kind === 'string') boardModuleKind = d.module_kind;   // TASK-3525: before the gate, whose render shows the banner
      if (d && d.otcommandinterface !== undefined) applyPicTabGate((d.otcommandinterface || '') === 'PIC', d.has_output_pin === false);
    });
  }
  function showAdvTab(k) {
    document.querySelectorAll('#advTabs .subtab').forEach(function (s) {
      s.classList.toggle('active', s.dataset.adv === k);
      setAriaCurrent(s, s.dataset.adv === k, 'true');   // TASK-2958
    });
    ['pic', 'debug', 'files', 'system'].forEach(function (x) {
      var el = document.getElementById('adv-' + x);
      if (el) el.classList.toggle('active', x === k);
    });
    try { localStorage.setItem('otgw-v2-advtab', k); } catch (e) { }
    stopPicSettingsPoll();   // TASK-1223.17: the PR= re-read loop runs only while the PIC tab is open
    // Fetch-on-demand: each sub-tab loads its own data when opened, not on page init.
    if (k === 'pic') { fetchPic(); fetchPicSettings(); picUpdatePoll(); }
    else if (k === 'debug') fetchDebug();
    else if (k === 'files') fetchFsList(fsCurrentPath);
    else if (k === 'system') fetchSystemStatus();
  }

  // ---------- boards that need a power cut (TASK-3709) ----------
  // device/info restart_needs_power_cut: the board may not come back from a software restart, and the boiler can then fire.
  // powerCut drives labels, hints and links (null = not known: today's text). A button click reads device/info again.
  var powerCut = null, powerCutInfo = null, powerCutReading = false;
  // Only a known other module rules the DIYLESS shields out.
  function diylessModule(kind) { return !kind || kind === 'unknown' || kind === 'flash-psram'; }
  // The stored board choice: '' = the firmware has no such setting, null = settings not loaded.
  function storedBoardmode(s) {
    if (!s || !Object.keys(s).length) return null;
    return s.boardmode ? String(s.boardmode.value) : '';
  }
  // {on, sent}; null = cannot tell yet. sent: the firmware itself said true, so it knows ResetWireless?powercut=1.
  // Without the field (older firmware) a stored DIYLESS board (boardmode 4) on a module that allows it counts as true too.
  function powerCutVerdict(d, boardmode) {
    if (!d) return null;
    if (typeof d.restart_needs_power_cut === 'boolean') return { on: d.restart_needs_power_cut, sent: d.restart_needs_power_cut };
    if (!diylessModule(d.module_kind)) return { on: false, sent: false };
    if (boardmode === null) return null;
    return { on: boardmode === '4', sent: false };
  }
  // Called when device/info or the settings land; re-renders only when the answer changes what is shown.
  function updatePowerCut(d) {
    if (d) powerCutInfo = d;
    var v = powerCutVerdict(powerCutInfo, storedBoardmode(setData));
    var on = v ? v.on : null, was = powerCut === true;
    powerCut = on;
    if (was !== (on === true)) renderPowerCut();
  }
  function renderUpdNotice() {   // the chip that names a newer version, when it is there
    var chip = document.getElementById('hdrUpd');
    if (chip) updShowNotice(chip.getAttribute('data-tag'), chip.getAttribute('data-label'));
  }
  function renderPowerCut() {
    [['act_update_desc', 'act_update_desc_usb'], ['act_reboot_desc', 'act_reboot_desc_powercut'],
     ['act_resetwifi_desc', 'act_resetwifi_desc_powercut']].forEach(function (p) {
      var el = document.querySelector('#adv-system [data-i18n="h_set.' + p[0] + '"], #adv-system [data-i18n="h_set.' + p[1] + '"]');
      if (!el) return;
      var key = 'h_set.' + (powerCut ? p[1] : p[0]);
      el.setAttribute('data-i18n', key); el.textContent = t(key);
    });
    renderUpdNotice();
    renderFsBanner();
    if (document.getElementById('setRail') && setData && Object.keys(setData).length) renderSettings();
  }
  // null on no answer, an error status, bad JSON or 10 s of silence.
  function fetchJsonNow(url) {
    return new Promise(function (resolve) {
      var timer = setTimeout(function () { resolve(null); }, 10000);
      function done(j) { clearTimeout(timer); resolve(j); }
      fetchWithRetry(url, { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; })
        .then(done, function () { done(null); });
    });
  }
  // A click reads device/info again, never the 8 s cache or an older answer. Without the field, a module that allows
  // DIYLESS is judged by a fresh v2/settings, never by what this tab loaded. No answer: say so and call nothing.
  function askPowerCut(cb) {
    if (powerCutReading) return;
    powerCutReading = true;
    fetchJsonNow(APIGW + 'v2/device/info').then(function (j) {
      var d = (j && j.device) || null;
      if (!d) return null;
      devInfoCache = d; devInfoTs = Date.now();
      try { updatePowerCut(d); } catch (e) { }
      var v = powerCutVerdict(d, null);
      if (v) return v;
      return fetchJsonNow(APIGW + 'v2/settings').then(function (s) { return powerCutVerdict(d, storedBoardmode(s && (s.settings || s))); });
    }).then(function (v) {
      powerCutReading = false;
      if (!v) { window.alert(t('adv.sys_board_unknown')); return; }
      cb(v);
    });
  }
  // A 409 from the firmware carries a plain English reason: show that text.
  function showRefusal(r, fallback) {
    r.text().then(function (x) { window.alert(x.trim() || fallback); }, function () { window.alert(fallback); });
  }
  // The Install chip and the mismatch link lead to /update: the same read as the Update button.
  function onUpdateLink(ev) {
    ev.preventDefault();
    var href = ev.currentTarget.getAttribute('href');
    askPowerCut(function (v) {
      if (v.on) window.alert(t('adv.sys_update_usb'));
      else window.location.href = href;
    });
  }

  // ---------- clock (TASK-1229) ----------
  // Shows the DEVICE clock, so a wrong NTP server or timezone is visible. device/time
  // gives devtime.dateTime "YYYY-MM-DD HH:MM:SS" in the device timezone
  // (restAPI.ino sendDeviceTimeV2); it is read at start and every 10 min, and ticks
  // locally in between. Until the first answer the browser clock shows, marked '~'.
  var devClockBase = 0, devClockAt = 0, devClockLastMs = 0, DEVCLOCK_SYNC_MS = 600000;
  function applyDevTime(t) {
    var m = t && typeof t.dateTime === 'string' && t.dateTime.match(/^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)/);
    if (!m) return false;
    devClockBase = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]);
    devClockAt = Date.now();
    return true;
  }
  function tick() {
    var el = document.getElementById('clock');
    if (!el) return;
    var dev = devClockBase > 0, d = new Date(dev ? devClockBase + (Date.now() - devClockAt) : Date.now());
    function p(n) { return (n < 10 ? '0' : '') + n; }
    el.textContent = (dev ? '' : '~') + (dev ? p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ':' + p(d.getUTCSeconds())
      : p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds()));
    el.title = dev ? t('core.clock_device', { date: d.toISOString().substring(0, 10) }) : t('core.clock_browser');
  }
  // Shares devTimeInflight/devTimeLastMs with psCheckTick, so the two never overlap and
  // together stay inside the device/time budget.
  function devClockTick() {
    if (document.hidden || devTimeInflight) return;
    var now = Date.now();
    if (devClockLastMs && now - devClockLastMs < DEVCLOCK_SYNC_MS) return;
    if (now - devTimeLastMs < 5000) return;
    devTimeInflight = true; devTimeLastMs = now; devClockLastMs = now;
    fetch(APIGW + 'v2/device/time').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { devTimeInflight = false; if (!applyDevTime(j && j.devtime)) devClockLastMs = 0; })
      .catch(function () { devTimeInflight = false; devClockLastMs = 0; });
  }
  // Firmware/filesystem mismatch banner (classic checkFSMismatch, index.js:3674 at 3aa1ef927).
  // filesystem/hash-check -> {filesystem_check:{match,fw_hash,fs_hash}} (restAPI.ino sendFilesystemHashCheck).
  var fsMismatchInfo = null;
  function renderFsBanner() {
    var fc = fsMismatchInfo, b = document.getElementById('fsMismatch');
    if (!fc || !b) return;
    b.textContent = '⚠ ' + t('core.fs_mismatch', { fw: fc.fw_hash, fs: fc.fs_hash || t('core.fs_unknown') }) + ' ';
    if (powerCut) b.appendChild(document.createTextNode(t('core.fs_flash_usb')));
    else {
      var a = document.createElement('a'); a.href = BASE + 'update#github'; a.textContent = t('core.fs_flash_link');
      a.addEventListener('click', onUpdateLink);
      b.appendChild(a);
    }
    b.hidden = false;
  }
  function checkFsMismatch() {
    fetchWithRetry(APIGW + 'v2/filesystem/hash-check', undefined, 2).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var fc = j && j.filesystem_check;
        if (!fc || fc.match !== false) return;
        fsMismatchInfo = fc; renderFsBanner();
      }).catch(function () { });
  }

  // TASK-3690: device/info webhook_task_failed (absent on older firmware = false). The firmware already sends true only
  // while the webhook or the weather is on, so a fresh answer decides alone. A refused call keeps the last state; no
  // request of its own. A settings load or save that shows both off clears it until the next device/info.
  var workerStartFailed = false;
  function applyWorkerFail(d) { workerStartFailed = d.webhook_task_failed === true; renderWorkerFail(); }
  function renderWorkerFail() {
    var b = document.getElementById('workerFail'); if (b) b.hidden = !workerStartFailed;
  }
  // Call only after a full settings load or a save of one of these two: else setData may be older than the last device/info.
  function clearWorkerFailIfOff() {
    var off = function (k) { return !!setData[k] && String(setData[k].value) !== 'true'; };
    if (off('webhookenable') && off('satweatherenable')) { workerStartFailed = false; renderWorkerFail(); }
  }

  // ---------- connectivity model + always-visible strip (live; fed by fetchConn) ----------
  // One five-state vocabulary used everywhere (colour + icon + text), ported from
  // the mockup. MODE (gateway/monitor) is a separate kind, never a green/red light.
  var STICON = { 'st-ok': '✓', 'st-warn': '!', 'st-down': '✕', 'st-off': '○', 'st-unknown': '?', 'st-mode': '⇄' };
  // Getters, so the label follows the active language at render time.
  var STLABEL = {
    get 'st-ok'() { return t('conn.st_ok'); }, get 'st-warn'() { return t('conn.st_warn'); },
    get 'st-down'() { return t('conn.st_down'); }, get 'st-off'() { return t('conn.st_off'); },
    get 'st-unknown'() { return t('conn.st_unknown'); }, get 'st-mode'() { return t('conn.st_mode'); }
  };
  var STV = { 'st-ok': 'var(--zone-ok)', 'st-warn': 'var(--zone-warn)', 'st-down': 'var(--zone-alert)', 'st-off': 'var(--tile-off)', 'st-unknown': 'var(--muted)', 'st-mode': 'var(--accent)' };
  // CONN: static metadata (group / icon / name / explanation / fix hint) + live
  // state (s / value / detail), bound to the real /api/v2/health + settings. The OT
  // bus is two independent links (thermostat vs boiler) so "boiler not answering"
  // is distinguishable from "thermostat not asking".
  // name / exp / fix / api detail are getters: read at render time they follow the active language.
  var CONN = {
    ws:    { grp: 'ses', s: 'st-unknown', icon: '📱', detail: '',
             get name() { return t('conn.ws_name'); },
             get exp() { return t('conn.ws_exp'); },
             get fix() { return t('conn.ws_fix'); } },
    mode:  { grp: 'bus', s: 'st-mode', icon: '⇄', value: '',
             get name() { return t('conn.mode_name'); },
             get exp() { return t('conn.mode_exp'); } },
    mqtt:  { grp: 'int', s: 'st-unknown', icon: '📡', detail: '',
             get name() { return t('conn.mqtt_name'); },
             get exp() { return t('conn.mqtt_exp'); },
             get fix() { return t('conn.mqtt_fix'); } },
    wifi:  { grp: 'net', s: 'st-unknown', icon: '📶', detail: '',
             get name() { return t('conn.wifi_name'); },
             get exp() { return t('conn.wifi_exp'); },
             get fix() { return t('conn.wifi_fix'); } },
    boiler:{ grp: 'bus', s: 'st-unknown', icon: '🔥', detail: '',
             get name() { return t('conn.boiler_name'); },
             get exp() { return t('conn.boiler_exp'); },
             get fix() { return t('conn.boiler_fix'); } },
    therm: { grp: 'bus', s: 'st-unknown', icon: '🌡️', detail: '',
             get name() { return t('conn.therm_name'); },
             get exp() { return t('conn.therm_exp'); },
             get fix() { return t('conn.therm_fix'); } },
    // name has a setter: the health refresh assigns the PIC / OT-Direct label; unset it falls back to the generic one.
    ot:    { grp: 'bus', s: 'st-unknown', icon: '🔌', detail: '', _name: null,
             get name() { return this._name !== null ? this._name : t('conn.ot_name'); },
             set name(v) { this._name = v; },
             get exp() { return t('conn.ot_exp'); },
             get fix() { return t('conn.ot_fix'); } },
    ntp:   { grp: 'int', s: 'st-unknown', icon: '🕐', detail: '',
             get name() { return t('conn.ntp_name'); },
             get exp() { return t('conn.ntp_exp'); },
             get fix() { return t('conn.ntp_fix'); } },
    api:   { grp: 'ses', s: 'st-ok', icon: '🔁',
             get name() { return t('conn.api_name'); },
             get detail() { return t('conn.api_detail'); },
             get exp() { return t('conn.api_exp'); } }
  };
  var connRssi = null;
  // ADR-300 W2 + B2 (TASK-3230): the number of /api/ requests the device admits in flight right now. Taken from every /v2/health answer
  // that carries it (fetchConn polls), because the device reports what its memory allows at that moment: the base cap while the free heap
  // holds, 1 when it does not. A firmware without the field keeps the queue at 2. setLimit() ignores anything but an integer 1..8.
  function applyRestLimit(h) {
    if (!h || h.rest_max_inflight === undefined) return;
    if (window.__otgwApiQueue && window.__otgwApiQueue.setLimit) window.__otgwApiQueue.setLimit(h.rest_max_inflight);
  }
  var healthSeen = false;   // TASK-2959 F4: the header says "checking…" until the first /v2/health answer
  var simActive = false;   // TASK-982: device/info otgwsimulation, cached via withDeviceInfo
  // TASK-983: header network chip — static identity from the one-shot device/info
  // snapshot; the Wi-Fi bars + dBm refresh live from connRssi (the /health poll).
  var hdrNet = { ip: '', ssid: '', quality: 0, kind: 'wifi' };   // kind: wifi | eth | ap
  function renderConnStrip() {
    var strip = document.getElementById('connStrip'); if (!strip) return;
    // Single worst-of health-summary pill; the per-node detail lives on Monitor › Connection.
    // Mode is excluded from the roll-up — it moved to the header status pill below.
    var nodes = ['ws', 'mqtt', 'wifi', 'boiler', 'therm'];
    var worst = 'ok', issues = 0;
    // TASK-3731: nothing counts before the first health answer, also not a live link that is already down (TASK-2959 F4)
    if (healthSeen) nodes.forEach(function (k) {
      var c = CONN[k]; if (!c) return;
      if (c.s === 'st-down') { worst = 'down'; issues++; }
      else if (c.s === 'st-warn') { if (worst !== 'down') worst = 'warn'; issues++; }
    });
    var cls = worst === 'down' ? 'down' : (worst === 'warn' ? 'warn' : '');
    var label = worst === 'down' ? t('conn.issues', { count: issues }) :
                (worst === 'warn' ? t('conn.degraded', { count: issues }) : (healthSeen && CONN.ws.s !== 'st-unknown' ? t('conn.all_ok') : t('graph.conn_checking')));   // TASK-3914: not while the live link connects
    strip.textContent = '';   // rebuild with DOM nodes (textContent — no HTML injection)
    var btn = document.createElement('button');
    btn.className = 'connsum' + (cls ? ' ' + cls : '');
    btn.title = t('conn.health_title');
    btn.addEventListener('click', function () { showPage('monitor', { tab: 'mconn' }); });
    var dot = document.createElement('span'); dot.className = 'd';
    var lbl = document.createElement('span'); lbl.textContent = label;
    var go = document.createElement('span'); go.className = 'go'; go.textContent = t('conn.go');
    btn.appendChild(dot); btn.appendChild(lbl); btn.appendChild(go);
    strip.appendChild(btn);

    // Keep the firmware-style header status pill in sync with the live CONN model.
    // v2's mode vocabulary is wider than the mockup's gateway|monitor: 'detecting'
    // (PIC, mode not yet known) and 'n/a' also occur. 'n/a' is overloaded — it is set
    // both for OT-Direct hardware and for a PIC running non-gateway firmware — so we
    // disambiguate via CONN.ot.detail rather than asserting a hardware type blindly.
    var hs = document.getElementById('hdrStatus');
    if (hs) {
      var wc = CONN.ws.s === 'st-unknown';   // TASK-3914: the first attempt is still running
      var wd = (!wc && CONN.ws.s !== 'st-ok' && CONN.ws.s !== 'st-warn');
      var down = wc ? t('conn.st_connecting') : t('conn.st_down');
      hs.classList.toggle('down', wd);
      var mv = CONN.mode.value;
      var mode;
      if (mv === 'gateway') mode = t('conn.mode_gateway');
      else if (mv === 'monitor') mode = t('conn.mode_monitor');
      else if (mv === 'detecting') mode = t('conn.mode_detecting');
      else if (mv === 'n/a') mode = (CONN.ot.detail === 'OT-Direct') ? 'OT-Direct' : t('conn.mode_na');
      else mode = mv ? (mv.charAt(0).toUpperCase() + mv.slice(1)) : t('conn.mode_unknown');
      hs.title = t('conn.status_title', { state: wd || wc ? down : t('conn.st_ok'), mode: mode });
      var md = document.getElementById('hdrStatMode');
      if (md) md.textContent = (wd || wc ? down : mode);
      // TASK-982: keep the Advanced › System 'Device status' badges in sync from the
      // SAME wd/mode mapping (no drift). sysSim reflects the cached device/info flag.
      var sc = document.getElementById('sysConn');
      if (sc) { sc.classList.toggle('down', wd); sc.textContent = '● ' + (wd || wc ? down : t('conn.st_ok')); }
      var sm = document.getElementById('sysMode');
      if (sm) sm.textContent = '⇄ ' + mode;
      var ssim = document.getElementById('sysSim');
      if (ssim) ssim.classList.toggle('hidden', !simActive);
    }
  }

  // ---------- TASK-983: header identity chips (hostname·version + IP·Wi-Fi) ----------
  function wifiQualFromRssi(rssi) {
    // Mirror of the firmware's signal_quality_perc_quad() so the live bar count
    // matches the quality% device/info reports (which /health does not carry).
    var perfect = -50, worst = -85, n = perfect - worst;   // 35
    var q = Math.trunc((100 * n * n - (perfect - rssi) * (15 * n + 62 * (perfect - rssi))) / (n * n));
    return q > 100 ? 100 : (q < 1 ? 0 : q);
  }
  // TASK-3335: the chips are filled by the first device/info that succeeds, whoever asked for it (withDeviceInfo). A start
  // that fails (a busy unit answers 503 after the 3 tries of fetchWithRetry) shows the address the page was opened on and
  // "v—" (never a guessed version) and arms a retry timer: 4, 8, 16, 32 s, then every 60 s, one device/info at a time. The
  // timer skips a hidden tab without lengthening the wait and stops once the chips are filled. Its call goes through the page's
  // REST queue (ADR-184/ADR-300), so it never runs above the limit the device reports, and withDeviceInfo keeps it to one call.
  var hdrFilled = false, hdrRetryTimer = 0, hdrRetryStep = 0;
  var HDR_RETRY_MS = [4000, 8000, 16000, 32000, 60000];
  function hdrRetryArm(repeat) {
    if (hdrFilled || hdrRetryTimer) return;
    if (!repeat) hdrRetryStep++;
    hdrRetryTimer = setTimeout(hdrRetryTick, HDR_RETRY_MS[Math.min(hdrRetryStep, HDR_RETRY_MS.length) - 1]);
  }
  function hdrRetryTick() {
    hdrRetryTimer = 0;
    if (hdrFilled) return;
    if (document.hidden) { hdrRetryArm(true); return; }
    withDeviceInfo(function () { hdrRetryArm(); });   // a success has filled the chips (withDeviceInfo); a failure waits for the next step
  }
  function hdrStartFailed() {
    if (hdrFilled) return;
    var host = document.getElementById('hdrHost');
    if (host) host.textContent = location.hostname + ' · v' + '—';   // the lone placeholder, as everywhere else
    if (!hdrNet.ip && /^\d{1,3}(\.\d{1,3}){3}$/.test(location.hostname)) hdrNet.ip = location.hostname;
    renderHdrNet();
    hdrRetryArm();
  }
  function fillHeaderIdentity(d) {
    // From the first device/info snapshot that succeeds (never polled). hostname and
    // ssid are device-sourced strings — build with textContent, never innerHTML.
    hdrFilled = true;
    if (hdrRetryTimer) { clearTimeout(hdrRetryTimer); hdrRetryTimer = 0; }
    var host = document.getElementById('hdrHost');
    if (host) {
      var hn = ('' + (d.hostname || '')).trim();
      var ver = ('' + (d.fwversion || '')).split('+')[0];   // drop +buildmetadata for a compact chip
      host.textContent = '';
      var hs = document.createElement('span'); i18nText(hs, hn ? '' : 'conn.hostname_fallback', hn); host.appendChild(hs);
      var sm = document.createElement('small'); sm.textContent = '.local';
      host.appendChild(sm);
      host.appendChild(document.createTextNode(' · ' + (ver ? 'v' + ver : '—')));
    }
    // device/info distinguishes Wi-Fi, Ethernet ("Wired") and AP-fallback — render each honestly.
    hdrNet.ip = ('' + (d.ipaddress || '')).trim();
    hdrNet.ssid = ('' + (d.ssid || '')).trim();
    hdrNet.quality = (typeof d.wifiquality === 'number') ? d.wifiquality : 0;
    hdrNet.kind = (d.apfallback === true) ? 'ap'
      : ((d.wifiquality_text === 'Wired' || d.ssid === 'Wired') ? 'eth' : 'wifi');
    renderHdrNet();
  }
  function renderHdrNet() {
    var el = document.getElementById('hdrNet'); if (!el) return;
    el.textContent = ''; el.classList.remove('ap');
    var dot = document.createElement('span'); dot.className = 'cdot'; el.appendChild(dot);
    el.appendChild(document.createTextNode(hdrNet.ip || '—'));
    // Lit-bar count: Ethernet = all 4, AP = 0; Wi-Fi from quality quartiles, with the
    // quality re-derived from the live connRssi once /health has refreshed it.
    var q = hdrNet.quality, lit;
    if (hdrNet.kind === 'eth') { lit = 4; }
    else if (hdrNet.kind === 'ap') { lit = 0; el.classList.add('ap'); }
    else { if (connRssi !== null) q = wifiQualFromRssi(connRssi); lit = q >= 75 ? 4 : q >= 50 ? 3 : q >= 25 ? 2 : q > 0 ? 1 : 0; }
    var bars = document.createElement('span'); bars.className = 'wbars'; bars.style.marginLeft = '8px';
    var hpx = [4, 7, 10, 13];
    for (var i = 0; i < 4; i++) { var b = document.createElement('i'); b.style.height = hpx[i] + 'px'; if (i >= lit) b.className = 'off'; bars.appendChild(b); }
    el.appendChild(bars);
    // Tooltip — honest per network type. DHCP-vs-static read lazily from the settings
    // cache (empty wifistaticip == DHCP); it fills in once fetchSettings() lands.
    var staticip = (setData.wifistaticip && setData.wifistaticip.value != null) ? ('' + setData.wifistaticip.value).trim() : '';
    var mode = staticip === '' ? 'DHCP' : t('conn.ip_static');
    var tip;
    if (hdrNet.kind === 'eth') tip = t('conn.tip_eth', { ip: hdrNet.ip || '—', mode: mode });
    else if (hdrNet.kind === 'ap') tip = t('conn.tip_ap', { ip: hdrNet.ip || '—' });
    else {
      tip = t('conn.tip_wifi', { ip: hdrNet.ip || '—', mode: mode, ssid: hdrNet.ssid || '—' });
      if (connRssi !== null) tip += ' · ' + connRssi + ' dBm';
      if (q > 0) tip += ' · ' + q + '%';
    }
    el.title = tip;
  }
  // SIMULATION badge. An error (404, transport failure) reads as "not simulating" and
  // hides the badge. TASK-1741: a 503 is the device's busy answer (REST in-flight cap),
  // not a state, so it leaves the badge as it is; the next poll decides.
  // TASK-1915: the SIMULATION header badge follows simulation_active in the /api/v2/health answer (one request
  // less per poll than the former /api/v2/simulate call). A firmware without the field shows no badge. A failed
  // or busy health poll does not get here, so the badge keeps its state (TASK-1741).
  function applySimBadge(h) {
    var el = document.getElementById('hdrSim'); if (!el) return;
    el.classList.toggle('hidden', h.simulation_active !== true);
    if (h.simulation_active !== true && el.helpClose) hideHelp();   // TASK-3623: no popover without its chip
  }

  // ============================================================
  // Live data layer — OT-log WebSocket → model (TASK-908 P1+)
  // ============================================================
  // The firmware streams column-formatted OT log lines on the live-log
  // WebSocket. Each line carries a 9-char raw OT frame "Xnnhhll":
  //   X  = direction/type letter (T/B/R/A...)
  //   nn = data byte 0 — its high nibble (bits 6..4) is the OT message type
  //   id, hb, lb follow. We parse the raw frame directly for precision.
  // Only boiler READ-ACK (type 4) frames carry real sensor values; the
  // matching thermostat READ request carries zero data, so we filter by
  // message type per msgid to avoid clobbering a reading with a request.

  var WS_PATH = 'ws';             // relative to BASE, so it also passes a reverse proxy
  var ws = null, wsTimer = null;
  var model = {
    flow: null, ret: null, dhw: null, outside: null, room: null,
    roomSet: null, chSet: null, mod: null, pressure: null, tsetGatewayMs: 0, picTempSensor: '',
    flame: false, ch: false, dhw_on: false, fault: false, fresh: false,
    wxValid: false   // TASK-954: weather API drives OUTSIDE when its last fetch is valid
  };

  // TASK-3976: the last own value of the thermostat (T) or the boiler (B) per MsgID, { v, t }. Never a value of the gateway (R, A), so
  // "measured" on an overridden tile is always a measurement.
  var busOwn = {}, busLastB = -1;   // busLastB: the MsgID of the last Read-Ack of the boiler, until the next question

  function f88(u16) { var v = (u16 > 32767) ? u16 - 65536 : u16; return v / 256; }

  // OT message types (data byte 0, bits 6..4): 0=READ-DATA,1=WRITE-DATA,
  // 4=READ-ACK,5=WRITE-ACK,6=DATA-INVALID,7=UNKNOWN-DATAID.
  function applyFrame(raw) {
    if (!raw || raw.length < 9) return;
    var b0 = parseInt(raw.substr(1, 2), 16);
    var id = parseInt(raw.substr(3, 2), 16);
    var hb = parseInt(raw.substr(5, 2), 16);
    var lb = parseInt(raw.substr(7, 2), 16);
    if (isNaN(b0) || isNaN(id)) return;
    var type = (b0 >> 4) & 0x7;
    var u16 = (hb << 8) | lb;
    var isAck = (type === 4 || type === 5);       // boiler answer carries data
    var changed = false, src = raw.charAt(0).toUpperCase();
    if (src === 'T' || src === 'B') {
      if (OVR_HOME[id] && type === (src === 'T' ? 1 : 4)) busOwn[id] = { v: f88(u16), t: Date.now() };
      busLastB = src === 'B' && type === 4 ? id : -1;
    } else if (src === 'A' && busLastB === id) return;   // the gateway answers the thermostat after the boiler gave its own value: the boiler's value stays, as in the firmware (ADR-096)
    // TASK-1522: a provisional thermostat TSet (see case 1) counts once 500 ms passed without an R for MsgID 1.
    if (model.tsetPending && Date.now() - model.tsetPending.t >= 500) {
      model.chSet = model.tsetPending.v; model.tsetPending = null; changed = true;
    }
    switch (id) {
      case 0:  // Status — slave status in LB
        if (isAck) {
          model.ch = !!(lb & 0x02); model.dhw_on = !!(lb & 0x04);
          model.flame = !!(lb & 0x08); model.fault = !!(lb & 0x01);
          changed = true;
        }
        break;
      case 1:  // TSet (CH setpoint): Write-Data only (T thermostat, R gateway to boiler), the same rule as
               // is_value_valid_for_master_topic() in the firmware. In a PIC exchange R follows T within
               // milliseconds and overwrites it. The Write-Ack data (B, A) is undefined: some boilers
               // answer 0, and the A echo to the thermostat showed its own value (TASK-1271).
               // A T frame counts only when no R frame for MsgID 1 came in the last 30 s, so a
               // dropped R frame cannot bring back the thermostat's own value.
               // TASK-1522: an accepted T is provisional. It counts at the first frame at least 500 ms later
               // (the firmware's T/R pairing window, OTGW-Core.ino processOT) unless an R for MsgID 1 came
               // first: the PIC sends R right after T, sometimes across a 5 s graph slot boundary.
               if (type === 5 && model.tsetPending && raw.charAt(0).toUpperCase() === 'B') {
                 // The boiler acknowledged MsgID 1 with no R in between: it got the thermostat's own value.
                 model.chSet = model.tsetPending.v; model.tsetPending = null; changed = true;
               } else if (type === 1) {
                 var nowSp = Date.now();
                 if (raw.charAt(0).toUpperCase() === 'R') {
                   model.tsetGatewayMs = nowSp; model.tsetPending = null;
                   model.chSet = f88(u16); changed = true;
                 } else if (nowSp - (model.tsetGatewayMs || 0) >= 30000) {
                   model.tsetPending = { v: f88(u16), t: nowSp };
                 }
               }
               break;
      case 16: if (type === 1) { model.roomSet = f88(u16); changed = true; } break;  // TrSet (thermostat setpoint); Write-Ack data is undefined too
      case 17: if (isAck) { model.mod = f88(u16); changed = true; } break;        // RelModLevel
      case 18: if (isAck) { model.pressure = f88(u16); changed = true; } break;   // CH water pressure
      case 24: if (type === 1) { model.room = f88(u16); model.roomAt = Date.now(); changed = true; } break; // Troom (TASK-1546: roomAt = when it was last reported); Write-Ack data is undefined
      case 25: if (isAck) { model.flow = f88(u16); changed = true; } break;       // Tboiler (flow)
      case 26: if (isAck) { model.dhw = f88(u16); changed = true; } break;        // Tdhw
      case 27: if ((type === 4 || type === 1) && !model.wxValid) { model.outside = f88(u16); changed = true; } break;    // Toutside (yields to weather API when valid, TASK-954); Write-Ack data is undefined
      case 28: if (isAck) { model.ret = f88(u16); changed = true; } break;        // Tret (return)
    }
    if (changed) { model.fresh = true; pushSample(); scheduleRender(); }
  }

  // Column offsets mirror parseLogLine() in the classic UI: the raw frame
  // sits at column 19 (after an 18-char source field + space), possibly
  // shifted by a leading "HH:MM:SS.mmmmmm " timestamp.
  function rawFromLine(line) {
    if (typeof line !== 'string') return null;
    var off = 0;
    var ts = line.match(/^(\d{2}:\d{2}:\d{2}\.\d{3,6})\s/);
    if (ts) off = ts[0].length;
    if (/^[><!*S]\s/.test(line.substring(off))) return null; // narration/event line
    var raw = line.substr(19 + off, 9).trim();
    return /^[A-Za-z][0-9A-Fa-f]{8}$/.test(raw) ? raw : null;
  }

  // TASK-981: classify a timestamped event/narration line — the lines rawFromLine
  // drops. The firmware emits these over the same WS log stream with a one-char
  // prefix after the timestamp: '>' sent command, '<' PIC response, '!' error/NG,
  // '*' system event, 'S' SAT narration. Returns the colour class for the coloured
  // kinds, 'evt' for the pushed-but-uncoloured kinds ('*'/'S'), or '' when the line
  // is not an event line (so arbitrary non-frame text is never mistaken for one).
  function eventLineClass(line) {
    if (typeof line !== 'string') return '';
    var off = 0;
    var ts = line.match(/^\d{2}:\d{2}:\d{2}\.\d{3,6}\s/);
    if (ts) off = ts[0].length;
    var m = line.substring(off).match(/^([><!*S])\s/);
    if (!m) return '';
    return m[1] === '>' ? 'cmd' : m[1] === '<' ? 'rsp' : m[1] === '!' ? 'err' : 'evt';
  }

  function onWsMessage(ev) {
    var d = ev.data;
    if (typeof d !== 'string') return;
    if (d.indexOf('"type":"keepalive"') !== -1) return;
    // TASK-1128: diagnose output rides this same socket behind an STX marker.
    // Tested BEFORE rawFromLine, which reads a fixed slice at offset 19 and
    // regex-tests it, so arbitrary menu text could otherwise be mistaken for an
    // OpenTherm frame and pollute the stats model.
    if (handleDiagnoseMessage(d)) return;
    if (d.charAt(0) === '{' || d.charAt(0) === '[') return; // JSON status, not a frame
    var raw = rawFromLine(d);
    if (raw) {
      if (!wsLastFrameMs) scheduleRender();   // TASK-2959 F4: the first frame ends Home's waiting line
      wsLastFrameMs = Date.now();   // TASK-1223.14: PS=1 detection measures socket silence
      applyFrame(raw);
      pushTicker(d);                // mission-control raw-frame ticker (concept C)
      pushLog(d);                   // Monitor > Log console
      updateStats(d, raw);          // Monitor > Stats + OT Support
      if (activeDesign() === 'c') scheduleRender();
    } else if (eventLineClass(d)) {
      pushLog(d);                   // TASK-981: sent-command echo / PIC ack / NG into the log
      if (eventLineClass(d) === 'rsp') applyPicReply(d);
    }
  }

  // TASK-1314: a PIC gateway with a wired return-water sensor refreshes it every minute
  // with PR=D / PR=E; the PIC answers 'PR: D=R' (sensor function) and 'PR: E=29.38'
  // ('PR: E=-' when it has no reading). Only function R is the return temperature.
  function applyPicReply(line) {
    var m = line.match(/PR:\s*D=([A-Z])/);
    if (m) { model.picTempSensor = m[1]; return; }
    m = line.match(/PR:\s*E=(-?\d+(?:\.\d+)?)\b/);
    if (!m || model.picTempSensor !== 'R') return;
    var v = parseFloat(m[1]);
    if (!isFinite(v) || v < -40 || v > 130) return;
    model.ret = v;
    model.fresh = true; pushSample(); scheduleRender();
  }

  function activeDesign() {
    var d = document.querySelector('.vp-item.active');
    return d ? d.dataset.design : 'a';
  }

  // Concept C buffers: strip-chart samples + raw-frame ticker.
  var SAMPLES_MAX = 1800, samples = [];
  var TICKER_MAX = 60, ticker = [];
  function pushSample() {
    samples.push({ t: Date.now(), flow: model.flow, ret: model.ret, sp: model.chSet, mod: model.mod, flame: model.flame ? 1 : 0 });   // flame: TASK-1841
    if (samples.length > SAMPLES_MAX) samples.shift();
    pushGraphSlot();   // TASK-1226: Monitor > Graph history
  }
  function pushTicker(line) {
    // store parsed {ts,dir,body} so renderTicker can colour timestamp/request/answer
    // (T/R = request, B/A = answer) without ever feeding device data to innerHTML.
    var ts = '', body = line, tm = line.match(/^(\d{2}:\d{2}:\d{2}\.\d{3,6})\s+/);
    if (tm) { ts = tm[1]; body = line.substring(tm[0].length); }
    var raw = rawFromLine(line);
    ticker.push({ ts: ts, dir: raw ? raw.charAt(0).toUpperCase() : '', body: body });
    if (ticker.length > TICKER_MAX) ticker.shift();
  }

  // ---------- Monitor > Stats + OT Support ----------
  // Per-msgID telemetry built from the decoded log lines. We reuse the
  // firmware's own "> label = value" decoding rather than a static table.
  var stats = {};            // id -> {label, value, dirT, dirB, count, lastMs, interval}
  var statsSearch = '';
  function updateStats(line, raw) {
    var id = parseInt(raw.substr(3, 2), 16);
    if (isNaN(id)) return;
    var s = stats[id] || (stats[id] = { label: '', value: '', dirT: false, dirB: false, count: 0, lastMs: 0, interval: 0 });
    // direction from the raw frame's leading letter (T/R = request, B/A = answer)
    var dl = raw.charAt(0).toUpperCase();
    if (dl === 'T' || dl === 'R') s.dirT = true;
    if (dl === 'B' || dl === 'A') s.dirB = true;
    // label = value from the part after the mark: '>' is a valid value, '*' a value that the gateway put in (TASK-3981).
    // The mark has its own place after the message type. Not the first '>' of the line: that can be the one of "<ignored>".
    var m = line.substring(line.indexOf(raw) + 9).match(/^ +\d+ +[A-Z][A-Za-z-]* *[>*] ([^]*)/);   // [^]: MsgID 101 has line ends in its text
    if (m) {
      var rest = m[1].trim();
      var eq = rest.indexOf('=');
      if (eq !== -1) { s.label = rest.substring(0, eq).trim(); s.value = rest.substring(eq + 1).trim(); }
      else if (rest) { s.label = rest; }
    }
    var now = Date.now();
    if (s.lastMs) s.interval = now - s.lastMs;
    s.lastMs = now; s.count++;
    if (isMonitorVisible('mstats')) renderStats();
    if (isMonitorVisible('msupport')) renderSupport();
  }
  function isMonitorVisible(panelId) {
    var p = document.getElementById('page-monitor');
    var el = document.getElementById(panelId);
    return p && el && p.classList.contains('active') && el.classList.contains('active');
  }
  function dirBadge(s) {
    if (s.dirT && s.dirB) return ['T+B', 'dir-tb'];
    if (s.dirT) return ['T', 'dir-t'];
    if (s.dirB) return ['B', 'dir-b'];
    return ['—', ''];
  }
  function renderStats() {
    var tb = document.querySelector('#statsTable tbody'); if (!tb) return;
    var ids = Object.keys(stats).map(Number).sort(sortStatsCmp);
    var q = statsSearch.trim().toLowerCase();
    tb.innerHTML = '';
    var shown = 0;
    ids.forEach(function (id) {
      var s = stats[id];
      if (q && ('' + id).indexOf(q) === -1 && s.label.toLowerCase().indexOf(q) === -1) return;
      shown++;
      var db = dirBadge(s);
      var tr = document.createElement('tr');
      function td(txt, cls) { var e = document.createElement('td'); if (cls) e.className = cls; e.textContent = txt; return e; }
      var idTd = document.createElement('td'); var b = document.createElement('span'); b.className = 'idbadge'; b.textContent = id; idTd.appendChild(b);
      tr.appendChild(idTd);
      tr.appendChild(td(s.label || t('stats.id_n', { id: id })));
      var dTd = document.createElement('td'); var badge = document.createElement('span'); badge.className = 'dirbadge ' + db[1]; badge.textContent = db[0]; dTd.appendChild(badge); tr.appendChild(dTd);
      tr.appendChild(td(s.interval ? (s.interval / 1000).toFixed(1) + 's' : '—'));
      tr.appendChild(td('' + s.count));
      tr.appendChild(td(s.value || '—', 'statval'));
      tr.lastChild.style.textAlign = 'right';
      tb.appendChild(tr);
    });
    var cnt = document.getElementById('statsCount'); if (cnt) cnt.textContent = shown;
    updateSortIndicators();
  }
  // Reflect the active sort column/direction on the header (aria-sort + ▲/▼ glyph)
  // so the user can see which column is sorted and which way.
  function updateSortIndicators() {
    var ths = document.querySelectorAll('#statsTable thead th');
    var cols = ['id', 'label', 'dir', 'interval', 'count', 'value'];
    ths.forEach(function (th, i) {
      var on = cols[i] === statsSort.col;
      th.classList.toggle('sorted', on);
      th.classList.toggle('asc', on && statsSort.asc);
      th.classList.toggle('desc', on && !statsSort.asc);
      if (on) th.setAttribute('aria-sort', statsSort.asc ? 'ascending' : 'descending');
      else th.removeAttribute('aria-sort');
    });
  }
  // OpenTherm message-ID metadata (msgID 0..127), extracted verbatim from the
  // firmware OTmap[] in OTGW-Core.h. Drives the OT Support map detail panel + tooltip
  // so spec name / data type / direction / conclusion are authentic even for IDs the
  // bus has never shown (TASK-933 iter 3).
  var OTMSG = [
  /*   0 */ { name: "Master and Slave status", spec: "Status", type: "flag8/flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Master/slave status flags: CH and DHW demand plus the boiler's flame, fault and mode bits." },
  /*   1 */ { name: "Control setpoint", spec: "TSet", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Thermostat's commanded boiler flow (CH water) setpoint." },
  /*   2 */ { name: "Master Config / Member ID", spec: "MasterConfigMemberIDcode", type: "flag8/u8", dir: "Write · thermostat → boiler", unit: "", concl: "Thermostat announces its configuration flags and OpenTherm member ID." },
  /*   3 */ { name: "Slave Config / Member ID", spec: "SlaveConfigMemberIDcode", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler announces its configuration flags and OpenTherm member ID." },
  /*   4 */ { name: "Command-Code", spec: "Command", type: "u8/u8", dir: "Write · thermostat → boiler", unit: "", concl: "Thermostat sends a remote command to the boiler (e.g. boiler reset)." },
  /*   5 */ { name: "Application-specific fault", spec: "ASFflags", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler's application-specific fault flags plus an OEM fault code." },
  /*   6 */ { name: "Remote-parameter flags", spec: "RBPflags", type: "flag8/flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler advertises which remote boiler parameters are transfer-enabled and read/write." },
  /*   7 */ { name: "Cooling control signal", spec: "CoolingControl", type: "f8.8", dir: "Write · thermostat → boiler", unit: "%", concl: "Thermostat's cooling demand signal to the boiler." },
  /*   8 */ { name: "Control setpoint for 2e CH circuit", spec: "TsetCH2", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Thermostat's flow setpoint for the second CH circuit." },
  /*   9 */ { name: "Remote override room setpoint", spec: "TrOverride", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Remote-supplied room-setpoint override; a value of 0 means no override is active." },
  /*  10 */ { name: "Number of TSPs", spec: "TSP", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Number of transparent slave parameters the boiler exposes." },
  /*  11 */ { name: "Index number / Value of referred-to transparent slave parameter", spec: "TSPindexTSPvalue", type: "u8/u8", dir: "Read / Write", unit: "", concl: "Reads or writes one transparent slave parameter by index." },
  /*  12 */ { name: "Size of Fault-History-Buffer supported by slave", spec: "FHBsize", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Size of the boiler's fault-history buffer." },
  /*  13 */ { name: "Index number / Value of referred-to fault-history buffer entry", spec: "FHBindexFHBvalue", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Reads one fault-history buffer entry by index." },
  /*  14 */ { name: "Maximum relative modulation level setting", spec: "MaxRelModLevelSetting", type: "f8.8", dir: "Write · thermostat → boiler", unit: "%", concl: "Thermostat caps the boiler's maximum relative modulation." },
  /*  15 */ { name: "Maximum boiler capacity (kW) / Minimum boiler modulation level(%)", spec: "MaxCapacityMinModLevel", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "kW/%", concl: "Boiler reports its maximum capacity (kW) and minimum modulation level (%)." },
  /*  16 */ { name: "Room Setpoint", spec: "TrSet", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Thermostat's current room setpoint." },
  /*  17 */ { name: "Relative Modulation Level", spec: "RelModLevel", type: "f8.8", dir: "Read · boiler → thermostat", unit: "%", concl: "Boiler's actual relative modulation level (burner output, %)." },
  /*  18 */ { name: "CH water pressure", spec: "CHPressure", type: "f8.8", dir: "Read · boiler → thermostat", unit: "bar", concl: "Boiler's central-heating water pressure." },
  /*  19 */ { name: "DHW flow rate", spec: "DHWFlowRate", type: "f8.8", dir: "Read · boiler → thermostat", unit: "L/min", concl: "Domestic-hot-water flow rate through the boiler." },
  /*  20 */ { name: "Day of Week and Time of Day", spec: "DayTime", type: "special", dir: "Read / Write", unit: "", concl: "Day-of-week and time-of-day clock exchanged between thermostat and boiler." },
  /*  21 */ { name: "Calendar date", spec: "Date", type: "u8/u8", dir: "Read / Write", unit: "", concl: "Calendar month and day." },
  /*  22 */ { name: "Calendar year", spec: "Year", type: "u16", dir: "Read / Write", unit: "", concl: "Calendar year." },
  /*  23 */ { name: "Room Setpoint CH2", spec: "TrSetCH2", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Thermostat's room setpoint for the second CH circuit." },
  /*  24 */ { name: "Room Temperature", spec: "Tr", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Thermostat's measured room temperature." },
  /*  25 */ { name: "Boiler water temperature", spec: "Tboiler", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Boiler's actual flow (CH water) temperature." },
  /*  26 */ { name: "DHW temperature", spec: "Tdhw", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Domestic-hot-water temperature." },
  /*  27 */ { name: "Outside temperature", spec: "Toutside", type: "f8.8", dir: "Read / Write", unit: "°C", concl: "Outside air temperature used for weather-compensated control." },
  /*  28 */ { name: "Return water temperature", spec: "Tret", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Central-heating return water temperature." },
  /*  29 */ { name: "Solar storage temperature", spec: "Tsolarstorage", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Solar storage tank temperature." },
  /*  30 */ { name: "Solar collector temperature", spec: "Tsolarcollector", type: "s16", dir: "Read · boiler → thermostat", unit: "°C", concl: "Solar collector temperature." },
  /*  31 */ { name: "Flow water temperature CH2", spec: "TflowCH2", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Flow water temperature of the second CH circuit." },
  /*  32 */ { name: "DHW2 temperature", spec: "Tdhw2", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Second domestic-hot-water circuit temperature." },
  /*  33 */ { name: "Exhaust temperature", spec: "Texhaust", type: "s16", dir: "Read · boiler → thermostat", unit: "°C", concl: "Boiler exhaust-gas temperature." },
  /*  34 */ { name: "Boiler heat exchanger temperature", spec: "Theatexchanger", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Boiler heat-exchanger temperature." },
  /*  35 */ { name: "Boiler fan speed and setpoint", spec: "FanSpeed", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "Hz", concl: "Boiler fan speed and its setpoint." },
  /*  36 */ { name: "Electrical current through burner flame", spec: "ElectricalCurrentBurnerFlame", type: "f8.8", dir: "Read · boiler → thermostat", unit: "µA", concl: "Flame-ionisation current measured at the burner." },
  /*  37 */ { name: "Room temperature for 2nd CH circuit", spec: "TRoomCH2", type: "f8.8", dir: "Write · thermostat → boiler", unit: "°C", concl: "Room temperature reported for the second CH circuit." },
  /*  38 */ { name: "Relative Humidity", spec: "RelativeHumidity", type: "f8.8", dir: "Read / Write", unit: "%", concl: "Relative humidity measurement." },
  /*  39 */ { name: "Remote override room setpoint 2", spec: "TrOverride2", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Remote room-setpoint override for a second zone; 0 means no override is active." },
  /*  40 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  41 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  42 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  43 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  44 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  45 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  46 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  47 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  48 */ { name: "DHW setpoint upper & lower bounds for adjustment", spec: "TdhwSetUBTdhwSetLB", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Allowed upper/lower bounds for the DHW setpoint." },
  /*  49 */ { name: "Max CH water setpoint upper & lower bounds for adjustment", spec: "MaxTSetUBMaxTSetLB", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Allowed upper/lower bounds for the maximum CH setpoint." },
  /*  50 */ { name: "OTC heat curve ratio upper & lower bounds for adjustment", spec: "HcratioUBHcratioLB", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Allowed upper/lower bounds for the OTC heat-curve ratio." },
  /*  51 */ { name: "Remote parameter 4 boundaries", spec: "Remoteparameter4boundaries", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "", concl: "Upper/lower bounds for remote parameter 4." },
  /*  52 */ { name: "Remote parameter 5 boundaries", spec: "Remoteparameter5boundaries", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "", concl: "Upper/lower bounds for remote parameter 5." },
  /*  53 */ { name: "Remote parameter 6 boundaries", spec: "Remoteparameter6boundaries", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "", concl: "Upper/lower bounds for remote parameter 6." },
  /*  54 */ { name: "Remote parameter 7 boundaries", spec: "Remoteparameter7boundaries", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "", concl: "Upper/lower bounds for remote parameter 7." },
  /*  55 */ { name: "Remote parameter 8 boundaries", spec: "Remoteparameter8boundaries", type: "s8/s8", dir: "Read · boiler → thermostat", unit: "", concl: "Upper/lower bounds for remote parameter 8." },
  /*  56 */ { name: "DHW setpoint", spec: "TdhwSet", type: "f8.8", dir: "Read / Write", unit: "°C", concl: "Domestic-hot-water setpoint." },
  /*  57 */ { name: "Max CH water setpoint", spec: "MaxTSet", type: "f8.8", dir: "Read / Write", unit: "°C", concl: "Maximum central-heating water setpoint." },
  /*  58 */ { name: "OTC heat curve ratio", spec: "Hcratio", type: "f8.8", dir: "Read / Write", unit: "°C", concl: "Outside-temperature-compensation (weather) heat-curve ratio." },
  /*  59 */ { name: "Remote parameter 4", spec: "Remoteparameter4", type: "f8.8", dir: "Read / Write", unit: "", concl: "Value of remote parameter 4." },
  /*  60 */ { name: "Remote parameter 5", spec: "Remoteparameter5", type: "f8.8", dir: "Read / Write", unit: "", concl: "Value of remote parameter 5." },
  /*  61 */ { name: "Remote parameter 6", spec: "Remoteparameter6", type: "f8.8", dir: "Read / Write", unit: "", concl: "Value of remote parameter 6." },
  /*  62 */ { name: "Remote parameter 7", spec: "Remoteparameter7", type: "f8.8", dir: "Read / Write", unit: "", concl: "Value of remote parameter 7." },
  /*  63 */ { name: "Remote parameter 8", spec: "Remoteparameter8", type: "f8.8", dir: "Read / Write", unit: "", concl: "Value of remote parameter 8." },
  /*  64 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  65 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  66 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  67 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  68 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  69 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  70 */ { name: "Status Ventilation/Heat recovery", spec: "StatusVH", type: "flag8/flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Master/slave status flags for the ventilation/heat-recovery unit." },
  /*  71 */ { name: "Control setpoint V/H", spec: "ControlSetpointVH", type: "u8", dir: "Write · thermostat → boiler", unit: "%", concl: "Commanded ventilation/heat-recovery setpoint." },
  /*  72 */ { name: "Application-specific Fault Flags/Code V/H", spec: "ASFFaultCodeVH", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Ventilation/heat-recovery fault flags and OEM fault code." },
  /*  73 */ { name: "Diagnostic code V/H", spec: "DiagnosticCodeVH", type: "u16", dir: "Read · boiler → thermostat", unit: "", concl: "Ventilation/heat-recovery diagnostic code." },
  /*  74 */ { name: "Config/Member ID V/H", spec: "ConfigMemberIDVH", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Ventilation/heat-recovery configuration flags and member ID." },
  /*  75 */ { name: "OpenTherm version V/H", spec: "OpenthermVersionVH", type: "f8.8", dir: "Read · boiler → thermostat", unit: "", concl: "OpenTherm protocol version of the ventilation/heat-recovery unit." },
  /*  76 */ { name: "Product version & type V/H", spec: "VersionTypeVH", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Product version and type of the ventilation/heat-recovery unit." },
  /*  77 */ { name: "Relative ventilation", spec: "RelativeVentilation", type: "u8", dir: "Read · boiler → thermostat", unit: "%", concl: "Actual relative ventilation level." },
  /*  78 */ { name: "Relative humidity exhaust air", spec: "RelativeHumidityExhaustAir", type: "u8", dir: "Read / Write", unit: "%", concl: "Relative humidity of the exhaust air." },
  /*  79 */ { name: "CO2 level exhaust air", spec: "CO2LevelExhaustAir", type: "u16", dir: "Read / Write", unit: "ppm", concl: "CO2 concentration of the exhaust air." },
  /*  80 */ { name: "Supply inlet temperature", spec: "SupplyInletTemperature", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Ventilation supply-air inlet temperature." },
  /*  81 */ { name: "Supply outlet temperature", spec: "SupplyOutletTemperature", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Ventilation supply-air outlet temperature." },
  /*  82 */ { name: "Exhaust inlet temperature", spec: "ExhaustInletTemperature", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Ventilation exhaust-air inlet temperature." },
  /*  83 */ { name: "Exhaust outlet temperature", spec: "ExhaustOutletTemperature", type: "f8.8", dir: "Read · boiler → thermostat", unit: "°C", concl: "Ventilation exhaust-air outlet temperature." },
  /*  84 */ { name: "Actual exhaust fan speed", spec: "ActualExhaustFanSpeed", type: "u16", dir: "Read · boiler → thermostat", unit: "rpm", concl: "Measured exhaust fan speed." },
  /*  85 */ { name: "Actual supply fan speed", spec: "ActualSupplyFanSpeed", type: "u16", dir: "Read · boiler → thermostat", unit: "rpm", concl: "Measured supply fan speed." },
  /*  86 */ { name: "Remote Parameter Setting V/H", spec: "RemoteParameterSettingVH", type: "flag8/flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Transfer-enable & read/write flags for the V/H remote parameters." },
  /*  87 */ { name: "Nominal Ventilation Value", spec: "NominalVentilationValue", type: "u8", dir: "Read / Write", unit: "%", concl: "Nominal ventilation level setting." },
  /*  88 */ { name: "TSP Number V/H", spec: "TSPNumberVH", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Number of transparent slave parameters for the V/H unit." },
  /*  89 */ { name: "TSP setting V/H", spec: "TSPEntryVH", type: "u8/u8", dir: "Read / Write", unit: "", concl: "Reads or writes one V/H transparent slave parameter." },
  /*  90 */ { name: "Fault Buffer Size V/H", spec: "FaultBufferSizeVH", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Size of the V/H fault-history buffer." },
  /*  91 */ { name: "Fault Buffer Entry V/H", spec: "FaultBufferEntryVH", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Reads one V/H fault-history buffer entry." },
  /*  92 */ { name: "Reserved", spec: "", type: "—", dir: "Undefined", unit: "", concl: "" },
  /*  93 */ { name: "Boiler brand name (index/char)", spec: "Brand", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler brand name, transferred one character at a time by index." },
  /*  94 */ { name: "Boiler brand version (index/char)", spec: "BrandVersion", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler brand/version string, transferred one character at a time." },
  /*  95 */ { name: "Boiler brand serial number (index/char)", spec: "BrandSerialNumber", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler serial number, transferred one character at a time." },
  /*  96 */ { name: "Cooling operation hours", spec: "CoolingOperationHours", type: "u16", dir: "Read / Write", unit: "hrs", concl: "Cumulative hours spent in cooling mode." },
  /*  97 */ { name: "Power cycles", spec: "PowerCycles", type: "u16", dir: "Read / Write", unit: "", concl: "Number of boiler power cycles." },
  /*  98 */ { name: "RF sensor status information", spec: "RFstrengthbatterylevel", type: "special", dir: "Write · thermostat → boiler", unit: "", concl: "RF sensor signal strength and battery level." },
  /*  99 */ { name: "Remote Override Operating Mode (Heating/DHW)", spec: "OperatingMode_HC1_HC2_DHW", type: "special", dir: "Read / Write", unit: "", concl: "Remote override of the heating/DHW operating mode; 0 means no override is active." },
  /* 100 */ { name: "Function of manual and program changes in master and remote room setpoint.", spec: "RoomRemoteOverrideFunction", type: "flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Defines whether manual and program room-setpoint changes may overrule an active remote override." },
  /* 101 */ { name: "Solar Storage Master mode", spec: "SolarStorageMaster", type: "flag8/flag8", dir: "Read · boiler → thermostat", unit: "", concl: "Master/slave status flags for the solar-storage unit." },
  /* 102 */ { name: "Solar Storage Application-specific flags and OEM fault", spec: "SolarStorageASFflags", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Solar-storage application-specific fault flags and OEM fault code." },
  /* 103 */ { name: "Solar Storage Slave Config / Member ID", spec: "SolarStorageSlaveConfigMemberIDcode", type: "flag8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Solar-storage configuration flags and member ID." },
  /* 104 */ { name: "Solar Storage product version number and type", spec: "SolarStorageVersionType", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Solar-storage product version and type." },
  /* 105 */ { name: "Solar Storage Number of Transparent-Slave-Parameters supported", spec: "SolarStorageTSP", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Number of solar-storage transparent slave parameters." },
  /* 106 */ { name: "Solar Storage Index number / Value of referred-to transparent slave parameter", spec: "SolarStorageTSPindexTSPvalue", type: "u8/u8", dir: "Read / Write", unit: "", concl: "Reads or writes one solar-storage transparent slave parameter by index." },
  /* 107 */ { name: "Solar Storage Size of Fault-History-Buffer supported by slave", spec: "SolarStorageFHBsize", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Size of the solar-storage fault-history buffer." },
  /* 108 */ { name: "Solar Storage Index number / Value of referred-to fault-history buffer entry", spec: "SolarStorageFHBindexFHBvalue", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Reads one solar-storage fault-history buffer entry by index." },
  /* 109 */ { name: "Electricity producer starts", spec: "ElectricityProducerStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Number of micro-CHP electricity-producer starts." },
  /* 110 */ { name: "Electricity producer hours", spec: "ElectricityProducerHours", type: "u16", dir: "Read / Write", unit: "", concl: "Operating hours of the electricity producer." },
  /* 111 */ { name: "Electricity production", spec: "ElectricityProduction", type: "u16", dir: "Read · boiler → thermostat", unit: "", concl: "Instantaneous electricity production." },
  /* 112 */ { name: "Cumulative Electricity production", spec: "CumulativeElectricityProduction", type: "u16", dir: "Read / Write", unit: "", concl: "Cumulative electricity produced." },
  /* 113 */ { name: "Unsuccessful burner starts", spec: "BurnerUnsuccessfulStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Count of failed burner ignition attempts." },
  /* 114 */ { name: "Flame signal too low count", spec: "FlameSignalTooLow", type: "u16", dir: "Read / Write", unit: "", concl: "Count of low-flame-signal events." },
  /* 115 */ { name: "OEM-specific diagnostic/service code", spec: "OEMDiagnosticCode", type: "u16", dir: "Read · boiler → thermostat", unit: "", concl: "Manufacturer-specific diagnostic/service code." },
  /* 116 */ { name: "Burner starts", spec: "BurnerStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Total number of burner ignitions." },
  /* 117 */ { name: "CH pump starts", spec: "CHPumpStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Total number of CH pump starts." },
  /* 118 */ { name: "DHW pump/valve starts", spec: "DHWPumpValveStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Total number of DHW pump/valve starts." },
  /* 119 */ { name: "DHW burner starts", spec: "DHWBurnerStarts", type: "u16", dir: "Read / Write", unit: "", concl: "Number of burner starts while in DHW mode." },
  /* 120 */ { name: "Burner operation hours", spec: "BurnerOperationHours", type: "u16", dir: "Read / Write", unit: "hrs", concl: "Total hours the burner has run (flame on)." },
  /* 121 */ { name: "CH pump operation hours", spec: "CHPumpOperationHours", type: "u16", dir: "Read / Write", unit: "hrs", concl: "Total hours the CH pump has run." },
  /* 122 */ { name: "DHW pump/valve operation hours", spec: "DHWPumpValveOperationHours", type: "u16", dir: "Read / Write", unit: "hrs", concl: "Total hours the DHW pump has run or the DHW valve has been open." },
  /* 123 */ { name: "DHW burner operation hours", spec: "DHWBurnerOperationHours", type: "u16", dir: "Read / Write", unit: "hrs", concl: "Total burner hours while in DHW mode." },
  /* 124 */ { name: "Master Version OpenTherm Protocol Specification", spec: "OpenThermVersionMaster", type: "f8.8", dir: "Write · thermostat → boiler", unit: "", concl: "OpenTherm protocol version implemented by the thermostat (master)." },
  /* 125 */ { name: "Slave Version OpenTherm Protocol Specification", spec: "OpenThermVersionSlave", type: "f8.8", dir: "Read · boiler → thermostat", unit: "", concl: "OpenTherm protocol version implemented by the boiler (slave)." },
  /* 126 */ { name: "Master product version number and type", spec: "MasterVersion", type: "u8/u8", dir: "Write · thermostat → boiler", unit: "", concl: "Thermostat (master) product version number and type." },
  /* 127 */ { name: "Slave product version number and type", spec: "SlaveVersion", type: "u8/u8", dir: "Read · boiler → thermostat", unit: "", concl: "Boiler (slave) product version number and type." }
  ];
  var supPinned = null;   // msgID currently shown in the detail panel
  function renderSupport() {
    var grid = document.getElementById('supMatrix'); if (!grid) return;
    if (grid.childElementCount !== 128) {
      grid.innerHTML = '';
      for (var i = 0; i < 128; i++) {
        var c = document.createElement('div'); c.className = 'mcellq'; c.dataset.id = i; c.textContent = i;
        c.addEventListener('click', (function (id) { return function () { showSupportDetail(id); renderSupport(); }; })(i));
        c.addEventListener('mouseenter', (function (id) { return function (e) { showSupTip(id, e); }; })(i));
        c.addEventListener('mousemove', (function (id) { return function (e) { showSupTip(id, e); }; })(i));
        c.addEventListener('mouseleave', hideSupTip);
        grid.appendChild(c);
      }
      var again = document.getElementById('supRetry'); if (again) again.addEventListener('click', fetchOtSupport);
      // Pin a default cell so the detail panel is never blank (mockup pins one on load).
      showSupportDetail(supPinned == null ? 0 : supPinned);
    }
    var seen = 0;
    for (var id = 0; id < 128; id++) {
      var cell = grid.children[id], st = supState(id), cls = st.cls;
      cell.className = 'mcellq' + (cls === 'off' ? '' : ' ' + cls) + (id === supPinned ? ' sel' : '');
      if (supIsSeen(st)) seen++;
    }
    var sc = document.getElementById('supCount'); if (sc) sc.textContent = seen;
    // refresh the pinned panel so observed value/count track the live bus
    if (supPinned != null) showSupportDetail(supPinned);
  }
  // TASK-1228: persisted support bitmaps from GET /api/v2/otgw/ot-support
  // ({msgids:[{id,label,tsR,tsW,blAR,blAW,blUR,blUW}]}, compact: only set rows;
  // restAPI.ino otgw/ot-support). Survives reboots, so the map is filled before the
  // bus has shown anything this session. Read on tab open, at most once per 60 s.
  var otSup = {}, otSupLastMs = 0, otSupInflight = false, otSupLoaded = false;   // TASK-3489: otSupLoaded = the persisted map arrived once
  function fetchOtSupport() {
    if (otSupInflight || (otSupLastMs && Date.now() - otSupLastMs < 60000)) return;
    otSupInflight = true; otSupLastMs = Date.now();
    // TASK-3710: asked once, never by itself again (TASK-3489 AC9): each request costs the device main loop time.
    function failed() { otSupInflight = false; otSupLastMs = 0; var e = document.getElementById('supLoadErr'); if (e) e.hidden = false; }
    fetch(APIGW + 'v2/otgw/ot-support').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        otSupInflight = false;
        if (!j || !Array.isArray(j.msgids)) { failed(); return; }
        var note = document.getElementById('supLoadErr'); if (note) note.hidden = true;
        var o = {};
        j.msgids.forEach(function (r) { if (r && r.id >= 0 && r.id < 128) o[r.id] = r; });
        otSup = o; otSupLoaded = true;
        if (isMonitorVisible('msupport')) renderSupport();
      }).catch(failed);
  }
  // Support state of a msgID: live traffic this session OR the persisted bitmaps.
  // A boiler that rejected the ID (Unknown-DataId) and never acked it is 'unsup'.
  function supState(id) {
    var s = stats[id], p = otSup[id];
    // th = seen from the thermostat side (not t: t() is the translation helper, TASK-1768)
    var th = (s && s.dirT) || (p && (p.tsR || p.tsW)), b = (s && s.dirB) || (p && (p.blAR || p.blAW));
    if (p && (p.blUR || p.blUW) && !p.blAR && !p.blAW) return { cls: 'unsup', label: t('stats.sup_unsup'), sv: 'var(--zone-alert)' };
    if (th && b) return { cls: 'both', label: t('stats.sup_both'), sv: 'var(--zone-ok)' };
    if (th) return { cls: 'tonly', label: t('stats.sup_tonly'), sv: 'var(--accent)' };
    if (b) return { cls: 'bonly', label: t('stats.sup_bonly'), sv: 'var(--zone-warn)' };
    return { cls: 'off', label: t('stats.sup_off'), sv: 'var(--tile-off)' };
  }
  // TASK-3489: the ONE 'seen' predicate. The OT support grid colours a cell from it and the DHW display (dhwView) asks it
  // about msgID 26, so the grid and the DHW box cannot disagree: a cell that is not 'off' has been seen, live or persisted.
  function supIsSeen(st) { return st.cls !== 'off'; }
  var SUP_BADGE = { both: '✓', tonly: '↑', bonly: '↓', unsup: '⚠', off: '○' };
  // Direction texts and conclusions of the OTMSG table are looked up by key; the table text is the fallback.
  var SUP_DIR_KEY = { 'Read · boiler → thermostat': 'stats.dir_read_bt', 'Write · thermostat → boiler': 'stats.dir_write_tb', 'Read / Write': 'stats.dir_read_write', 'Undefined': 'stats.dir_undefined' };
  function supDirText(d) { var k = SUP_DIR_KEY[d]; return k ? t(k) : d; }
  function supMsgConcl(id, m) {
    if (!m || !m.concl) return '';
    var k = 'stats.concl.' + id, s = t(k);
    return s === k ? m.concl : s;
  }
  function supConcl(id, st) {
    var m = (typeof OTMSG !== 'undefined' && OTMSG[id]) ? OTMSG[id] : null;
    if (st.cls === 'unsup') return t('stats.sup_concl_unsup');
    if (st.cls === 'both') return t('stats.sup_concl_both');
    if (st.cls === 'tonly') return t('stats.sup_concl_tonly');
    if (st.cls === 'bonly') return t('stats.sup_concl_bonly');
    if (m && m.spec === '') return t('stats.sup_concl_reserved');
    return (m && m.concl) ? t('stats.sup_concl_unseen_with', { concl: supMsgConcl(id, m) }) : t('stats.sup_concl_unseen');
  }
  function showSupportDetail(id) {
    var el = document.getElementById('supDetail'); if (!el) return;
    supPinned = id;
    var s = stats[id];
    var m = (typeof OTMSG !== 'undefined' && OTMSG[id]) ? OTMSG[id] : { name: 'Reserved', spec: '', type: '—', dir: 'Undefined', unit: '', concl: '' };
    var st = supState(id);
    el.style.setProperty('--s', st.sv);
    el.innerHTML = '';
    // top: decimal + hex + spec mnemonic chip
    var top = document.createElement('div'); top.className = 'sd-top';
    var num = document.createElement('span'); num.className = 'sd-num'; num.textContent = id; top.appendChild(num);
    var hex = document.createElement('span'); hex.className = 'sd-hex'; hex.textContent = '0x' + ('0' + id.toString(16).toUpperCase()).slice(-2); top.appendChild(hex);
    if (m.spec) { var sp = document.createElement('span'); sp.className = 'sd-spec'; sp.textContent = m.spec; top.appendChild(sp); }
    el.appendChild(top);
    // human name
    var h5 = document.createElement('h5'); h5.textContent = m.name || t('stats.id_n', { id: id }); el.appendChild(h5);
    // coloured support badge — after the name, matching the mockup detail order
    var badge = document.createElement('div'); badge.className = 'sd-badge'; badge.textContent = (SUP_BADGE[st.cls] || '') + ' ' + st.label; el.appendChild(badge);
    // spec + observed fields
    var dl = document.createElement('dl');
    var rows = [[t('stats.sd_data_type'), m.type || '—'], [t('stats.sd_direction'), m.dir ? supDirText(m.dir) : '—']];
    if (m.unit) rows.push([t('stats.sd_unit'), m.unit]);
    if (s) {
      rows.push([t('stats.sd_value'), s.value || '—']);
      rows.push([t('stats.sd_seen'), s.count + '×' + (s.interval ? ' · ~' + (s.interval / 1000).toFixed(1) + 's' : '')]);
    }
    var p = otSup[id];   // TASK-1228: the classic two-column view (index.js:9008-9017 at 3aa1ef927)
    if (p) {
      var tp = [], bp = [];
      if (p.tsR) tp.push(t('stats.sd_read')); if (p.tsW) tp.push(t('stats.sd_write'));
      if (p.blAR) bp.push(t('stats.sd_read_ack')); if (p.blAW) bp.push(t('stats.sd_write_ack'));
      if (p.blUR) bp.push(t('stats.sd_no_read')); if (p.blUW) bp.push(t('stats.sd_rejects_write'));
      rows.push([t('stats.sd_thermostat'), tp.join(', ') || '—']);
      rows.push([t('stats.sd_boiler'), bp.join(', ') || '—']);
    }
    rows.forEach(function (kv) { var dt = document.createElement('dt'); dt.textContent = kv[0]; var dd = document.createElement('dd'); dd.textContent = kv[1]; dl.appendChild(dt); dl.appendChild(dd); });
    el.appendChild(dl);
    // plain-language conclusion
    var concl = document.createElement('div'); concl.className = 'sd-concl'; concl.textContent = supConcl(id, st); el.appendChild(concl);
    // provenance footnote — mockup closes every detail render with this
    var hint = document.createElement('div'); hint.className = 'sd-hint'; hint.textContent = t('stats.sd_hint'); el.appendChild(hint);
  }

  // ---------- Monitor > Log ----------
  // TASK-1227: keep 2000 lines (classic default); Capture mode keeps up to 200k (about a
  // day at 2 frames/s, a few tens of MB) for Download. The console only ever renders the
  // newest LOG_SHOW matching lines, so a deep buffer does not slow the page.
  var LOG_DEF = 2000, LOG_CAPTURE = 200000, LOG_SHOW = 2000;
  var LOG_MAX = LOG_DEF, logBuf = [], logRecvTimes = [];
  var logPaused = false, logSearch = '', logShowTs = true, logAutoScroll = true;
  // TASK-970: SAT-only filter, auto-download timer, stream-to-file writer
  var logSatOnly = false, logAutoDlTimer = null, logStreamWriter = null;
  // TASK-1476: on the plain-HTTP device page showSaveFilePicker does not exist (secure
  // context only), so Stream to file collects the new frames and downloads them in parts.
  var logStreamChunk = null, logStreamTimer = null;
  var SAT_LINE_RE = /^\d{2}:\d{2}:\d{2}\s+S\s/;   // "HH:MM:SS S ..." SAT narration prefix
  function pushLog(line) {
    // WS frames arrive with a trailing "\r\n"; strip it so renderLog's join('\n')
    // produces ONE newline per frame (dense) instead of frame-newline + join-newline
    // = a blank line between every frame. Also keeps the stream-to-file output clean.
    line = ('' + line).replace(/[\r\n]+$/, '');
    var now = Date.now();
    logRecvTimes.push(now);
    while (logRecvTimes.length && now - logRecvTimes[0] > 10000) logRecvTimes.shift();
    // Stream to file captures every frame regardless of the display Pause.
    if (logStreamWriter) { try { logStreamWriter.write(line + '\n'); } catch (e) { } }
    else if (logStreamChunk) { logStreamChunk.push(line); if (logStreamChunk.length >= LOG_CAPTURE) flushStreamChunk(); }
    if (logPaused) return;
    logBuf.push(line);
    // Trim in batches: shift() on a 200k array per frame is O(n).
    if (logBuf.length > LOG_MAX + (LOG_MAX >> 4)) logBuf = logBuf.slice(-LOG_MAX);
    if (isMonitorLogVisible() && !logRenderPending) {   // one render per animation frame
      logRenderPending = true;
      // TASK-1533: with auto-scroll off the shown lines stay put (new lines wait in logBuf);
      // only the counters move until auto-scroll is switched on again.
      requestAnimationFrame(function () { logRenderPending = false; if (logAutoScroll) renderLog(); else renderLogCounts(); });
    }
  }
  function setLogAutoScroll(on) {
    logAutoScroll = !!on;
    var cs = document.getElementById('chipScroll'); if (cs) cs.classList.toggle('on', logAutoScroll);
    if (logAutoScroll && isMonitorLogVisible()) renderLog();   // catch up with the lines that arrived meanwhile
  }
  function drawLogPause() {
    var lp = document.getElementById('logPause'); if (lp) lp.textContent = logPaused ? '▶ ' + t('sat.log_resume') : '⏸ ' + t('sat.log_pause');
  }
  function renderLogCounts() {
    var cnt = document.getElementById('logCount'); if (cnt) cnt.textContent = logBuf.length;
    var rate = document.getElementById('logRate'); if (rate) rate.textContent = (logRecvTimes.length / 10).toFixed(1);
  }
  var logRenderPending = false;
  function isMonitorLogVisible() {
    var p = document.getElementById('page-monitor');
    var l = document.getElementById('mlog');
    return p && l && p.classList.contains('active') && l.classList.contains('active');
  }
  function renderLog() {
    var el = document.getElementById('monLog'); if (!el) return;
    var q = logSearch.trim().toLowerCase();
    // Newest LOG_SHOW lines that pass the filters (TASK-970 SAT-only), walking back from the end.
    var lines = [];
    for (var k = logBuf.length - 1; k >= 0 && lines.length < LOG_SHOW; k--) {
      var ln = logBuf[k];
      if (q && ln.toLowerCase().indexOf(q) === -1) continue;
      if (logSatOnly && !SAT_LINE_RE.test(ln)) continue;
      lines.push(ln);
    }
    lines.reverse();
    if (!logShowTs) lines = lines.map(function (l) { return l.replace(/^\d{2}:\d{2}:\d{2}\.\d{3,6}\s+/, ''); });
    // TASK-981: per-line DOM so command-echo lines can be coloured (.cmd/.rsp/.err)
    // without ever feeding device text to innerHTML. .console is white-space:pre-wrap,
    // so the '\n' text nodes are the line separators (matches the old join('\n')).
    // OT frames stay bare text nodes; only the coloured event kinds get a span.
    el.textContent = '';
    var frag = document.createDocumentFragment();
    for (var i = 0; i < lines.length; i++) {
      if (i > 0) frag.appendChild(document.createTextNode('\n'));
      var cls = eventLineClass(lines[i]);
      if (cls === 'cmd' || cls === 'rsp' || cls === 'err') {
        var span = document.createElement('span'); span.className = cls; span.textContent = lines[i];
        frag.appendChild(span);
      } else {
        frag.appendChild(document.createTextNode(lines[i]));
      }
    }
    el.appendChild(frag);
    if (logAutoScroll) el.scrollTop = el.scrollHeight;
    renderLogCounts();
  }

  // TASK-3914: the first attempt after the page opens or comes back is no fault: "connecting" (st-unknown) until it opens or fails.
  var wsFirst = true;
  function connectWs() {
    var url = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + BASE + WS_PATH;
    try {
      ws = new WebSocket(url);
      // TASK-3017: every message, the 30 s keepalive included, proves the stream is alive (wsWatchdogTick)
      ws.onmessage = function (ev) { wsLastMsgMs = Date.now(); onWsMessage(ev); hiddenRound(); };   // TASK-3854: a no-op on a visible page
      ws.onopen = function () { wsFirst = false; wsOpenMs = Date.now(); wsLastMsgMs = wsOpenMs; wsSockOpenedMs = wsOpenMs; wsHid = wsAway; noteWsMark(true); renderLiveLink(); };
      ws.onclose = function () { ws = null; wsFirst = wsNow; noteWsMark(false); wsHandleClose(Date.now()); renderLiveLink(); seedThrottled(); };
      ws.onerror = function () { try { if (ws) ws.close(); } catch (e) { } };
    } catch (e) { wsFirst = false; scheduleReconnect(); }
  }
  // TASK-3731: the live link shows the socket state when it changes, not at the next 15 s health poll.
  function setLiveLink() {
    var up = ws && ws.readyState === 1;
    var first = !up && wsFirst && !wsPaused;
    CONN.ws.s = up ? 'st-ok' : first ? 'st-unknown' : 'st-down';
    CONN.ws.detail = up ? t('graph.conn_ws_streaming') : first ? t('graph.conn_ws_connecting') : (wsPaused ? t('graph.conn_ws_paused') : t('graph.conn_ws_reconnecting'));
  }
  function renderLiveLink() {
    setLiveLink();
    renderConnMap(); renderConnStrip(); renderConnDetail();
    scheduleRender();
  }
  // TASK-3731: back on screen (phone unlocked, app switched back). The backoff may have grown to 60 s while away, so
  // start at the first step again and connect now when there is no socket. A paused page stays paused (TASK-3124), and
  // a closing socket is left to its onclose, which clears the shared ws and then connects at once (wsNow).
  // An open socket without a message for longer than the 30 s keepalive plus a margin died while away: close it now.
  // wsAway: the page is hidden; wsHid: it was hidden while this socket was open, so its close is no flap.
  var WS_SHOW_SILENCE_MS = 40000, wsAway = false, wsHid = false, wsNow = false;
  function wsHide() { wsAway = wsHid = true; }
  function wsShow() {
    wsAway = false;
    if (wsPaused) return;
    wsAttempt = 0;
    if (ws) {
      if (ws.readyState === 1 && !psMode && Date.now() - Math.max(wsOpenMs, wsLastMsgMs) >= WS_SHOW_SILENCE_MS) { try { ws.close(); } catch (e) { } }
      wsNow = !!ws && ws.readyState > 1;
      if (ws && ws.readyState !== 1) { wsFirst = true; renderLiveLink(); }   // closing or connecting: the first attempt since the return
      return;
    }
    if (wsTimer) { clearTimeout(wsTimer); wsTimer = null; }
    wsFirst = true;
    connectWs();
    renderLiveLink();
  }
  // TASK-3017: a socket can stay open while the stream stops (seen on .61 after ~14 min); onclose then never fires
  // and the page would wait forever. The firmware sends {"type":"keepalive"} every 30 s (webSocketStuff.ino
  // KEEPALIVE_INTERVAL_MS), so 90 s without any message (three keepalives missed) closes the socket and onclose
  // reconnects. PS=1 keeps its own check (psCheckTick); a socket that is still connecting is left alone.
  var WS_SILENCE_MS = 90000, wsLastMsgMs = 0;
  function wsWatchdogTick() {
    if (!ws || ws.readyState !== 1 || psMode) return;
    if (Date.now() - Math.max(wsOpenMs, wsLastMsgMs) < WS_SILENCE_MS) return;
    try { ws.close(); } catch (e) { }
  }
  // TASK-3124: reconnect with exponential backoff (5, 10, 20, 40 s, then 60 s, +-20 % jitter) instead of a fixed 5 s.
  // The attempt counter resets only after a socket stayed open 60 s, so a socket that opens and closes at once keeps
  // the delay growing. Three sockets that opened and closed within 60 s pause the page (no automatic reconnect, a
  // Reconnect button in the connection detail). A socket that dropped because the page was hidden does not count (TASK-3731). fetchSeed from onclose and the 20 s timer runs at most once per 30 s.
  var WS_BACKOFF_S = [5, 10, 20, 40, 60], WS_STABLE_MS = 60000, WS_FLAP_MAX = 3, WS_FLAP_WINDOW_MS = 60000, SEED_MIN_GAP_MS = 30000;
  var wsAttempt = 0, wsPaused = false, wsSockOpenedMs = 0, wsFlapCloses = [], seedLastMs = 0;
  function wsBackoffMs(attempt, rnd) {
    var s = WS_BACKOFF_S[Math.min(attempt, WS_BACKOFF_S.length - 1)];
    return Math.round(s * 1000 * (0.8 + 0.4 * rnd));
  }
  function wsHandleClose(now) {
    var wasOpen = wsSockOpenedMs > 0;
    if (wasOpen && now - wsSockOpenedMs >= WS_STABLE_MS) { wsAttempt = 0; wsFlapCloses = []; }
    else if (wasOpen && !wsHid) {
      wsFlapCloses = wsFlapCloses.filter(function (t0) { return now - t0 < WS_FLAP_WINDOW_MS; });
      wsFlapCloses.push(now);
    }
    wsSockOpenedMs = 0;
    var atOnce = wsNow; wsNow = false;
    if (wsFlapCloses.length >= WS_FLAP_MAX) { wsPaused = true; if (wsTimer) { clearTimeout(wsTimer); wsTimer = null; } renderConnDetail(); }
    else if (atOnce) connectWs();
    else scheduleReconnect();
  }
  function wsResume() {
    wsPaused = false; wsAttempt = 0; wsFlapCloses = [];
    if (wsTimer) { clearTimeout(wsTimer); wsTimer = null; }
    if (!ws) connectWs();
    renderConnDetail();
  }
  function seedThrottled() {
    if (document.hidden) return;   // TASK-3854: the hidden round asks otmonitor when there is no live link
    var now = Date.now();
    if (now - seedLastMs < SEED_MIN_GAP_MS) return;
    seedLastMs = now; fetchSeed();
  }
  function scheduleReconnect() {
    if (wsTimer || wsPaused) return;
    wsTimer = setTimeout(function () { wsTimer = null; connectWs(); }, wsBackoffMs(wsAttempt++, Math.random()));
  }

  // ---------- render scheduling ----------
  var renderPending = false;
  function scheduleRender() {
    if (renderPending) return;
    renderPending = true;
    requestAnimationFrame(function () { renderPending = false; renderActive(); });
  }
  // TASK-3249 (ADR-318): the Open-Meteo credit next to a value that came from Open-Meteo. Home shows OUTSIDE from the
  // weather fetch only while model.wxValid is true (the boiler sensor, MsgID 27, otherwise), or, while SAT owns the
  // temperature, when SAT itself uses the weather value (outsideFromSat()); the sentence is built from
  // the credits.* key by splitting on {{link}}, so no HTML sits in the language pack.
  // The sentence comes from locCreditHtml (TASK-3227, same credits.* keys); rebuilt only when the language changed, so a
  // focused link survives the polls.
  function creditFill(el) {
    if (el.getAttribute('data-lang') === i18nLang && el.firstChild) return;
    el.innerHTML = locCreditHtml('credits.weather', LOC_URL_OM, 'Open-Meteo.com'); el.setAttribute('data-lang', i18nLang);
  }
  // SAT Outside tile: sat/status outside_src (TASK-3254) is 'weather' only when the shown value is the Open-Meteo reading.
  // Absent (older firmware), 'sensor' or 'none': no credit, no guess.
  function renderSatOutCredit(d) {
    var el = document.getElementById('satOutCredit'); if (!el) return;
    var weather = d && d.outside_src === 'weather';
    if (weather) creditFill(el);
    el.hidden = !weather;
  }
  function renderWxCredit() {
    var els = document.querySelectorAll('[data-wx-credit]'), weather = outsideFromSat() ? sat.outsideWx : model.wxValid && !outsidePending();
    for (var i = 0; i < els.length; i++) {
      if (weather) creditFill(els[i]);
      els[i].hidden = !weather;
    }
  }
  function renderActive() {
    renderWxCredit();
    var ovrList = ovrNow(); ovrTiles = ovrHome(ovrList);   // TASK-3976
    var d = document.querySelector('.vp-item.active');
    var which = d ? d.dataset.design : 'a';
    if (which === 'a') renderA();
    else if (which === 'b') renderB();
    else if (which === 'c') renderC();
    renderOvrNotes(); renderOvrBadges(ovrList);
  }

  // SVG arc helper: point on a circle (deg, 0 = 12 o'clock, clockwise).
  function polar(cx, cy, r, deg) {
    var a = (deg - 90) * Math.PI / 180;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  }
  function arcPath(cx, cy, r, startDeg, endDeg) {
    var s = polar(cx, cy, r, endDeg), e = polar(cx, cy, r, startDeg);
    var large = (endDeg - startDeg) <= 180 ? 0 : 1;
    return 'M' + s[0].toFixed(1) + ' ' + s[1].toFixed(1) +
      ' A' + r + ' ' + r + ' 0 ' + large + ' 0 ' + e[0].toFixed(1) + ' ' + e[1].toFixed(1);
  }

  function txt(id, s) { var el = document.getElementById(id); if (el) el.textContent = s; }
  // TASK-3608: a schematic text line that is wider than its room (a wider fallback font, a long translation) is squeezed to maxW
  // svg units instead of running over the edge; a line that fits is left alone
  function capSvgText(el, maxW) {
    el.removeAttribute('textLength');
    try { if (el.textContent && el.getComputedTextLength() > maxW) { el.setAttribute('textLength', maxW); el.setAttribute('lengthAdjust', 'spacingAndGlyphs'); } } catch (e) { }
  }
  // TASK-3976: a value on Home that the gateway put in. ovrOn: the row of the override list for this tile, or null when the tile does
  // not show the value of the bus (the weather value, the room SAT controls on). ovrVal: what the tile shows. An active override with a
  // known value takes the place of the own value; the note under it (renderOvrNotes) says so and gives the own value.
  var ovrTiles = {};   // field of model -> row, made once per render
  function ovrOn(field) {
    if (field === 'outside' && (outsidePending() || (outsideFromSat() ? sat.outsideWx : model.wxValid))) return null;
    // TASK-4018: while SAT owns the temperature the tile shows what SAT uses. The override is on it only when that is the value SAT uses
    // (the OT= value on the bus). sat/status does not name the source, so the values are compared; 0.25 because a sensor on the
    // gateway moves, and the list (15 s) and sat/status (30 s) are not asked at the same time.
    if (field === 'outside' && outsideFromSat()) {
      var so = ovrTiles.outside;
      return so && so.value !== null && sat.outside !== null && Math.abs(so.value - sat.outside) < 0.25 ? so : null;
    }
    if (field === 'room' && roomDiffers()) return null;
    return ovrTiles[field] || null;
  }
  function ovrActive(field) { var o = ovrOn(field); return !!o && o.active; }
  function ovrVal(field, own) { var o = ovrOn(field); return o && o.active && o.value !== null ? o.value : own; }
  // a value with its unit: the Home style for a value that Home shows, else the unit of the OpenTherm table
  function ovrFmt(id, v) {
    var f = OVR_HOME[id], unit = OTMSG[id] && OTMSG[id].unit;
    if (f) return f === 'mod' ? Math.round(v) + '%' : f === 'pressure' ? fmt(v, 2, ' bar') : fmt(v, 1, '°');
    if (unit === '%') return Math.round(v * 10) / 10 + '%';   // TASK-4013
    if (unit === '°C' && id !== 58) return fmt(v, 1, '°');   // TASK-4010; 58 is a ratio
    return v.toFixed(2) + (unit ? ' ' + unit : '');
  }
  // "measured 7.2°" or, for a setpoint, "thermostat asks 20.0°"; empty without a recent own value or when it is the same
  var OVR_OWN = { chSet: 1, roomSet: 16, mod: 17, pressure: 18, room: 24, flow: 25, dhw: 26, outside: 27, ret: 28 };
  var OVR_NAME = { chSet: 'home.cell_ch_setpoint', roomSet: 'home.cell_room_set', mod: 'h_home.stat_modulation', pressure: 'h_home.stat_pressure', room: 'home.chip_room',
    flow: 'home.chip_flow', dhw: 'home.chip_dhw', outside: 'home.chip_outside', ret: 'home.chip_return' };
  function ovrOwnText(field, o) {
    var id = OVR_OWN[field], g = busOwn[id];
    if (!o.active || o.value === null || !g || Date.now() - g.t > 600000) return '';
    var own = ovrFmt(id, g.v);
    return own === ovrFmt(id, o.value) ? '' : t(field === 'chSet' || field === 'roomSet' ? 'home.ovr_thermostat_asks' : 'home.ovr_measured', { value: own });
  }
  // TASK-4009: ΔT is made from the values of the boiler, also while Flow or Return shows an override; this word next to it says so. Only when
  // it is true: the boiler itself gave the value that ΔT uses. Without an answer of the boiler model.flow can hold the value of the gateway.
  function dtOwnWord() {
    if (model.flow === null || model.ret === null) return '';
    var over = ['flow', 'ret'].filter(ovrActive);
    var known = over.every(function (f) { var g = busOwn[OVR_OWN[f]]; return !!g && Date.now() - g.t <= 600000 && Math.abs(model[f] - g.v) < 0.05; });
    return over.length && known ? t('home.ovr_measured', { value: '' }).replace(/[\s:]+$/, '') : '';   // "measured {{value}}"; Hungarian has a colon
  }
  function ovrSetText(el, s) { if (el.textContent !== s) el.textContent = s; }   // an unchanged node keeps the focus and a tap that is under way
  function renderOvrNotes() {
    var satLine = sat.active && satFresh() && sat.target !== null && !isNaN(sat.target);   // System view: this line then shows the target of SAT
    [].forEach.call(document.querySelectorAll('[data-ovr]'), function (host) {
      var field = host.getAttribute('data-ovr'), o = ovrOn(field);
      if (host.id === 'aOvrRoomSet' && satLine) o = null;
      host.hidden = !o;
      if (!o) return;
      if (!host.firstChild) {
        var nb = document.createElement('button'); nb.type = 'button'; nb.setAttribute('data-ovr-open', ''); nb.setAttribute('aria-controls', 'ovrPanel'); nb.setAttribute('aria-expanded', 'false');
        var ns = document.createElement('span'); ns.className = 'ovr-own';
        host.appendChild(nb); host.appendChild(ns);
      }
      var b = host.firstChild;
      b.className = o.active ? 'ovr-lbl' : 'ovr-lbl old';
      b.title = t('home.injected_value_tip');
      ovrSetText(b, o.active ? t('home.ovr_label') : t('home.ovr_old', { value: ovrFmt(o.id, o.value), min: Math.round(o.age / 60) }));
      var name = t(OVR_NAME[field]), own = ovrOwnText(field, o);
      b.setAttribute('aria-label', b.textContent + ', ' + name);   // the same word on every label says nothing in a screen reader
      if (host.hasAttribute('data-ovr-named')) own = own ? name + ' · ' + own : name;   // under the boiler no tile says which value this is
      ovrSetText(host.lastChild, own);
    });
  }
  // the badge in each Home view: the number of active overrides, or "Last seen override" when there are only old ones
  function renderOvrBadges(list) {
    var no = ovrCount(list), old = !no && list.some(function (o) { return !o.active; });
    ['a', 'b', 'c'].forEach(function (k) {
      var b = document.getElementById(k + 'OvrBadge'); if (!b) return;
      b.classList.toggle('hidden', !no && !old); b.classList.toggle('old', old);
      txt(k + 'OvrCount', no || '');
      txt(k + 'OvrCountSfx', old ? t('home.ovr_badge_old') : t('h_home.ovr_badge_suffix', { count: no }));
    });
  }
  // TASK-2946: while SAT owns the temperature the room readouts show the room temperature SAT controls on (sat/status
  // room_temp: BLE, areas, an external push or MsgID 24, satGetRoomTemp()), as the setpoint beside it and the HA climate
  // entity (ADR-248) already do; the thermostat's own MsgID 24, when there is one, goes in the tooltip. SAT off, or SAT without a valid room
  // temperature: MsgID 24 as before (TASK-1735).
  function satFresh() { return sat.okAt > 0 && Date.now() - sat.okAt < SAT_STALE_MS; }
  function roomFromSat() { return satFresh() && sat.owns === true && !sat.roomLost && typeof sat.room === 'number' && !isNaN(sat.room); }
  // TASK-3826: a room temperature that ended (the thermostat stopped MsgID 24, or an MQTT value hit TASK-3771's 5-minute
  // limit) is no value on Home, by the same age window the graph uses (roomAt, GROOM_STALE_MS).
  function roomThermostat() { return model.room !== null && !!model.roomAt && Date.now() - model.roomAt > GROOM_STALE_MS ? null : model.room; }
  function roomShown() { return roomFromSat() ? sat.room : roomThermostat(); }
  // TASK-3917: while SAT owns the temperature, Home and the live graph show the outside temperature SAT uses (null: it has no
  // valid one), as the Outside tile on SAT > Control does. Otherwise, or without the outside fields in sat/status, model.outside.
  // Until the first sat/status request ended the page does not know which of the two it is, and shows no value.
  function outsideFromSat() { return satFresh() && sat.owns === true && sat.outsideKnown === true; }
  function outsidePending() { return sat.owns === null && !sat.asked; }
  function outsideShown() { return outsideFromSat() ? sat.outside : outsidePending() ? null : model.outside; }
  function showRoom(id) {
    var el = document.getElementById(id); if (!el) return;
    el.textContent = fmt(ovrVal('room', roomShown()), 1, '°');
    var differs = roomDiffers(), tv = roomThermostat();
    if (differs && tv !== null) el.setAttribute('title', t('home.room_sat_tip', { src: satRoomSrcName(), thermostat: fmt(tv, 1, '°') }));
        else el.removeAttribute('title');
    // TASK-3035 (ux proposal 2026-11-25): ROOM · SAT and a visible thermostat line, only while the two can differ; otherwise the tile is as before
    var tag = id === 'aRoom' ? document.getElementById('aRoomTag') : null;
    if (tag) tag.textContent = differs ? t('home.room_sat_label') : t('h_home.svg_room');
    var sub = document.getElementById(id === 'aRoom' ? 'aRoomSub' : 'bRoomSub');
    if (sub) {
      sub.textContent = !differs ? '' : tv === null ? t('home.room_thermostat_none')
              : t('home.room_thermostat_sub', { temp: fmt(tv, 1, '°'), source: satRoomSrcName() });
      capSvgText(sub, id === 'aRoom' ? 215 : 220);   // svg units: the schematic edge and the dial width
    }
  }
  // TASK-3035: SAT room and thermostat room (MsgID 24) can differ only while SAT controls on a source other than the thermostat.
  function roomDiffers() { return roomFromSat() && sat.roomSrc !== 'thermostat'; }
  // The source SAT takes its room temperature from, named as on the SAT page; external when the firmware has not said (never an invented name).
  function satRoomSrcName() { return t('tools.sat_room_src_' + (sat.roomSrc || 'other')); }
  // TASK-3489: the DHW temperature to show. The real value (msgID 26) when there is one; else, ONLY while the DHW-active bit is set,
  // msgID 26 was never seen (supIsSeen, the OT support grid's own notion, live or persisted) and the flow is known, the flow
  // temperature flagged flow:true so every display place labels it. Until the persisted support map has loaded, or when its GET
  // failed, there is no fallback (the old dash). Display only: model.dhw, the graph and the history are never touched.
  function dhwView() {
    var dv = ovrVal('dhw', model.dhw);
    if (dv !== null) return { v: dv, flow: false };
    if (model.dhw_on && otSupLoaded && typeof model.flow === 'number' && !isNaN(model.flow) && !supIsSeen(supState(26))) return { v: model.flow, flow: true };
    return { v: null, flow: false };
  }
  function dhwText(dp) { var d = dhwView(); return d.v === null ? '—' : (dp ? d.v.toFixed(dp) : Math.round(d.v)) + '°'; }
  // the schematic chip's small caption: DHW, or the short flow label (squeezed to the chip width) while the chip shows the flow
  function dhwChipCaption(flow) {
    var sub = document.querySelector('[data-i18n="h_home.svg_dhw"]'); if (!sub) return;
    sub.textContent = flow ? t('home.dhw_flow_chip') : t('h_home.svg_dhw');
    sub.removeAttribute('textLength');
    try { if (flow && sub.getComputedTextLength() > 78) { sub.setAttribute('textLength', 78); sub.setAttribute('lengthAdjust', 'spacingAndGlyphs'); } } catch (e) { }   // TASK-3489: the rounded box is 84 wide at the baseline, a phone draws up to 3 more
    if (flow) sub.setAttribute('title', t('home.dhw_flow_label')); else sub.removeAttribute('title');
  }
  function fmt(v, dp, suffix) {
    if (v === null || v === undefined || isNaN(v)) return '—';
    return v.toFixed(dp === undefined ? 1 : dp) + (suffix || '');
  }
  function setTile(id, on, fault, text) {
    var el = document.getElementById(id); if (!el) return;
    el.classList.toggle('on', !!on && !fault);
    el.classList.toggle('fault', !!fault);
    var v = el.querySelector('.val'); if (v) v.textContent = text;
  }

  // Plain-language status line (mockup hero headline): load + action, appliance-aware.
  // TASK-2959 F4 (spec T4): no healthy words without a healthy bus. Waiting until the first
  // OpenTherm data, then the boiler link of the connection panel (CONN.boiler from /v2/health).
  // Data counts from the first otmonitor answer or the first OpenTherm frame on the socket; the boiler
  // link is only known after the first /v2/health answer, so only "No boiler connected" and "everything quiet" wait for it.
  function statusWaiting() { return !otmonLastOkMs && !wsLastFrameMs; }
  function statusNoBoiler() { return !statusWaiting() && healthSeen && !model.fault && CONN.boiler.s === 'st-down'; }
  function renderStatusLink(id) { var b = document.getElementById(id); if (b) b.hidden = !statusNoBoiler(); }
  function statusSentence(isHP) {
    if (statusWaiting()) return t('home.status_waiting');
    if (model.fault) return t('home.status_fault');
    if (statusNoBoiler()) return t('home.status_no_boiler');
    // TASK-1392: a heat pump (or any appliance with a DHW storage tank) sends the flow to the tank
    // through a 3-way valve; "tap open" would be wrong there.
    if (model.dhw_on) return (isHP || sat.tank) ? t('home.status_dhw_charging') : t('home.status_dhw_running');
    if (model.flame) return model.mod !== null
      ? t(isHP ? 'home.status_heating_compressor_mod' : 'home.status_heating_flame_mod', { pct: Math.round(model.mod) })
      : t(isHP ? 'home.status_heating_compressor' : 'home.status_heating_flame');
    if (model.ch) return t(isHP ? 'home.status_idle_compressor' : 'home.status_idle_flame');
    // "everything quiet" only with a known boiler link: before the first health answer it is still the waiting line
    return healthSeen ? t('home.status_standby') : t('home.status_waiting');
  }
  function renderA() {
    var isHP = effectiveSource() === 2;  // 2 = Heat Pump (electric → bolt + HP labels)
    var svg = document.getElementById('schem');
    if (svg) {
      svg.classList.toggle('flame-on', model.flame);
      svg.classList.toggle('ch-on', model.ch);
      svg.classList.toggle('dhw-on', model.dhw_on);
      svg.classList.toggle('fault', model.fault);
      // burner size tracks modulation: dramatic height (--fy 0.32..1.27) + a touch
      // of width (--fx) so a short bolt at 34% reads differently from a tall flame.
      var m = (model.mod === null) ? 0 : Math.max(0, Math.min(1, model.mod / 100));
      svg.style.setProperty('--fy', (0.32 + m * 0.95).toFixed(2));
      svg.style.setProperty('--fx', (0.70 + m * 0.32).toFixed(2));
    }
    txt('aFlow', fmt(ovrVal('flow', model.flow), 1, '°'));
    txt('aRet', fmt(ovrVal('ret', model.ret), 1, '°'));
    txt('aDhw', dhwText(0));
    dhwChipCaption(dhwView().flow);   // TASK-3489
    txt('aOut', fmt(ovrVal('outside', outsideShown()), 1, '°'));
    showRoom('aRoom');
    // TASK-1342: while SAT controls the boiler its target is the setpoint that counts; the
    // thermostat's own setpoint (MsgID 16) is shown second, as the thermostat may refuse a push.
    var satSet = sat.active && satFresh() && sat.target !== null && !isNaN(sat.target);
    var rs = ovrVal('roomSet', model.roomSet);
    var setBase = satSet ? (model.roomSet === null ? t('home.setpoint_set', { temp: fmt(sat.target, 1, '°') }) : t('home.setpoint_set_thermostat', { target: fmt(sat.target, 1, '°'), thermostat: fmt(model.roomSet, 1, '°') }))
                         : (rs === null ? '' : t('home.setpoint_set', { temp: fmt(rs, 1, '°') }));
    var setEl = document.getElementById('aRoomSet');
    if (setEl) { setEl.textContent = setBase; capSvgText(setEl, 215); }   // same cap as the room line under it (aRoomSub)
    var modShown = ovrVal('mod', model.mod === null ? null : model.flame ? model.mod : 0);
    txt('aModBig', modShown === null ? '—' : Math.round(modShown) + '%');
    txt('aModTag', isHP ? t('home.tag_compressor') : t('home.tag_modulation'));
    // LCD context line: FAULT / DHW xx° / HP|CH xx% / HP|CH idle
    var lead = t(isHP ? 'home.lcd_lead_hp' : 'home.lcd_lead_ch');
    var lcd = model.fault ? t('home.lcd_fault')
            : model.dhw_on ? (dhwView().flow ? t('home.lcd_dhw_flow', { temp: Math.round(dhwView().v) }) : t('home.lcd_dhw', { temp: dhwView().v === null ? '--' : Math.round(dhwView().v) }))
            : model.flame ? (lead + ' ' + (model.mod === null ? '--' : Math.round(model.mod)) + '%')
            : (model.ch ? t('home.lcd_idle', { lead: lead }) : t('home.lcd_standby'));
    txt('aLcd', lcd);
    var lcdEl = document.getElementById('aLcd'); if (lcdEl) capSvgText(lcdEl, 116);   // TASK-3489: the screen is 124 wide
    var pressShown = ovrVal('pressure', model.pressure);
    txt('aPress', fmt(pressShown, 2, ' bar'));
    txt('aDt', 'ΔT ' + (model.flow !== null && model.ret !== null ? fmt(model.flow - model.ret, 1, '°') : '—'));
    txt('aDtOwn', dtOwnWord());
    // radiator bars tint from the flow temperature (cool track → hot), but only
    // while CH is actually heating — residual boiler heat must not paint them red.
    var rads = document.querySelectorAll('#schem .rad-bar');
    if (rads.length) {
      var radFill = 'var(--gauge-track)';
      if (model.flow !== null && model.ch) {
        var radPct = Math.max(0, Math.min(100, (model.flow - 20) / 60 * 100));
        radFill = 'color-mix(in srgb, var(--hot) ' + radPct.toFixed(0) + '%, var(--gauge-track))';
      }
      for (var ri = 0; ri < rads.length; ri++) rads[ri].setAttribute('fill', radFill);
    }
    // pressure needle: 0..4 bar over the 180° top semicircle. The needle points
    // west at rotate(0); the arc runs west(low) → north(2 bar OK) → east(high), so
    // the angle is pressure/4*180 (matching the gauge geometry + the mockup).
    var needle = document.getElementById('aPressNeedle');
    if (needle && pressShown !== null) {
      var deg = Math.max(0, Math.min(4, pressShown)) / 4 * 180;
      needle.setAttribute('transform', 'rotate(' + deg.toFixed(1) + ',150,322)');
    }
    txt('aStatusTxt', statusSentence(isHP)); renderStatusLink('aStatusLink');
    var aStatus = document.getElementById('aStatus');
    if (aStatus) aStatus.classList.toggle('heating', model.flame);
    // first tile relabels to Compressor in heat-pump mode; tile values uppercase.
    var t0lbl = document.querySelector('#aTFlame .lbl'); if (t0lbl) t0lbl.textContent = isHP ? t('home.tile_compressor') : t('home.tile_flame');
    setTile('aTFlame', model.flame, false, model.flame ? t('home.on') : t('home.off'));
    setTile('aTCH', model.ch, false, model.ch ? t('home.on') : t('home.off'));
    setTile('aTDHW', model.dhw_on, false, model.dhw_on ? t('home.on') : t('home.off'));
    setTile('aTFault', false, model.fault, model.fault ? t('home.fault') : t('home.ok'));
    // mobile chip strip (≤719px) — same six values as the schematic
    var strip = document.getElementById('aStrip');
    if (strip) {
      var dv = dhwView();
      var chips = [
        { f: 'flow', l: t('home.chip_flow'), v: fmt(ovrVal('flow', model.flow), 1, '°'), c: 'var(--hot)' },
        { f: 'ret', l: t('home.chip_return'), v: fmt(ovrVal('ret', model.ret), 1, '°'), c: 'var(--cold)' },
        { f: 'dhw', l: dv.flow ? t('home.dhw_flow_strip') : t('home.chip_dhw'), v: dhwText(0), aria: dv.flow ? t('home.dhw_flow_aria', { temp: dhwText(0).replace('°', '') }) : '' },   // TASK-3489: full wording on the derived chip
        { f: 'pressure', l: t('home.chip_pressure'), v: fmt(ovrVal('pressure', model.pressure), 2, ' bar') },
        { f: 'room', l: t('home.chip_room'), v: fmt(ovrVal('room', roomShown()), 1, '°') },
        { f: 'outside', l: t('home.chip_outside'), v: fmt(ovrVal('outside', outsideShown()), 1, '°') }];
      // TASK-3976: an overridden chip is a button that opens the panel, and it comes first: the last chips are off the screen on a phone
      var over = chips.filter(function (c) { return ovrActive(c.f); });
      chips = over.concat(chips.filter(function (c) { return !ovrActive(c.f); }));
      var sig = chips.map(function (c) { return c.f; }).join() + over.length;
      if (strip.ovrSig !== sig) {   // other chips or another order: build them; else the nodes stay, so a chip keeps the focus and a tap
        strip.ovrSig = sig; strip.textContent = '';
        chips.forEach(function (c, i) {
          var ch = document.createElement(i < over.length ? 'button' : 'span'); ch.className = 'mchip';
          ch.appendChild(document.createTextNode('')); ch.appendChild(document.createElement('b'));
          if (i < over.length) {
            ch.type = 'button'; ch.setAttribute('data-ovr-open', ''); ch.setAttribute('aria-controls', 'ovrPanel'); ch.setAttribute('aria-expanded', 'false');
            var tag = document.createElement('span'); tag.className = 'ovr-lbl'; ch.appendChild(tag);
          }
          strip.appendChild(ch);
        });
      }
      chips.forEach(function (c, i) {
        var ch = strip.children[i], bb = ch.querySelector('b');
        ovrSetText(ch.firstChild, c.l + ' '); ovrSetText(bb, c.v); bb.style.color = c.c || '';
        if (i < over.length) ovrSetText(ch.lastChild, t('home.ovr_label'));
        if (c.aria) { ch.setAttribute('title', t('home.dhw_flow_label')); ch.setAttribute('aria-label', c.aria); }
        else { ch.removeAttribute('title'); ch.removeAttribute('aria-label'); }
      });
    }
  }

  // Concept B — at a glance (hero dial + stat cards).
  var B_LO = 135, B_HI = 405, B_MIN = 5, B_MAX = 30;  // 270° sweep, 5..30 °C
  function renderB() {
    var track = document.getElementById('bTrack');
    if (track && !track.getAttribute('data-init')) {
      track.setAttribute('d', arcPath(120, 120, 100, B_LO, B_HI));
      track.setAttribute('data-init', '1');
    }
    // Mockup semantics: the coloured arc fills to the SETPOINT (the target), the
    // tick marks the measured ROOM temperature.
    var arc = document.getElementById('bArc'), rs = ovrVal('roomSet', model.roomSet), mod = ovrVal('mod', model.mod), press = ovrVal('pressure', model.pressure);
    if (arc) {
      if (rs === null) arc.setAttribute('d', '');
      else {
        var f = Math.max(0, Math.min(1, (rs - B_MIN) / (B_MAX - B_MIN)));
        arc.setAttribute('d', arcPath(120, 120, 100, B_LO, B_LO + (B_HI - B_LO) * f));
      }
    }
    var tick = document.getElementById('bTick'), room = ovrVal('room', roomShown());
    if (tick) {
      if (room === null) { tick.setAttribute('x1', 0); tick.setAttribute('y1', 0); tick.setAttribute('x2', 0); tick.setAttribute('y2', 0); }
      else {
        var sf = Math.max(0, Math.min(1, (room - B_MIN) / (B_MAX - B_MIN)));
        var deg = B_LO + (B_HI - B_LO) * sf, p1 = polar(120, 120, 88, deg), p2 = polar(120, 120, 108, deg);
        tick.setAttribute('x1', p1[0].toFixed(1)); tick.setAttribute('y1', p1[1].toFixed(1));
        tick.setAttribute('x2', p2[0].toFixed(1)); tick.setAttribute('y2', p2[1].toFixed(1));
      }
    }
    showRoom('bRoom');
    txt('bSet', t('home.target', { temp: rs === null ? '—' : fmt(rs, 1, '°') }));
    txt('bFlow', fmt(ovrVal('flow', model.flow), 1, '°'));
    txt('bRet', fmt(ovrVal('ret', model.ret), 1, '°'));
    txt('bDt', 'ΔT ' + (model.flow !== null && model.ret !== null ? fmt(model.flow - model.ret, 1, '°') : '—'));
    txt('bDtOwn', dtOwnWord());
    txt('bPress', fmt(press, 2, ' bar'));
    txt('bMod', mod === null ? '—' : Math.round(mod) + '%');
    txt('bDhw', dhwText(0));
    txt('bDhwState', model.dhw_on ? ((effectiveSource() === 2 || sat.tank) ? t('home.dhw_charging') : t('home.dhw_running')) : t('home.dhw_standby'));
    if (dhwView().flow) txt('bDhwState', document.getElementById('bDhwState').textContent + ' · ' + t('home.dhw_flow_label'));   // TASK-3489
    txt('bOut', t('home.outside_firmware', { temp: fmt(ovrVal('outside', outsideShown()), 1, '°') }));
    var fill = document.getElementById('bModFill');
    if (fill) fill.style.height = (mod === null ? 0 : Math.max(0, Math.min(100, mod))) + '%';
    var dot = document.getElementById('bPressDot');
    if (dot && press !== null) dot.style.left = Math.max(0, Math.min(100, press / 4 * 100)) + '%';
    var flame = document.getElementById('bFlame'); if (flame) flame.classList.toggle('on', model.flame);
    var st = document.getElementById('bStatus'); if (st) st.classList.toggle('heating', model.flame);
    // mockup reuses the rich status sentence here (surfaces fault + modulation),
    // not a reduced 4-state string that hides a boiler fault in Concept B.
    txt('bStatusTxt', statusSentence(effectiveSource() === 2)); renderStatusLink('bStatusLink');
  }

  // Concept C — mission control: live strip chart + metric cells + frame ticker.
  // TASK-1841: the strip uses the Monitor > Graph panel style (drawPanelChart). This view is about the
  // boiler loop right now, so it shows flame (on/off), modulation and the flow, return and control setpoint
  // temperatures of the live samples; room, outside and DHW stay on Monitor > Graph.
  var C_X0 = 34, C_X1 = 772;
  function renderC() {
    var svg = document.getElementById('strip');
    if (svg) {
      var col = function (k) { return samples.map(function (r) { return r[k]; }); };
      drawPanelChart(svg, { n: samples.length, panels: [
        { title: t('h_mon.graph_flame'), kind: 'l', series: [{ vals: col('flame'), color: '#ff7b00' }] },
        { title: t('graph.series_mod'), kind: 'm', series: [{ vals: col('mod'), color: '#00bffe' }] },
        { title: t('h_mon.graph_temps'), kind: 't', unit: '°C', series: [
          { vals: col('flow'), color: satCssVar('--hot') }, { vals: col('ret'), color: satCssVar('--cold') },
          { vals: col('sp'), color: '#8b949e', dash: '5 4' }] }
      ] });
    }
    renderCGrid();
    renderTicker();
  }
  // Pressure severity (5-band, HA-style): green around the 2.0 optimum.
  function pressClass(p) {
    if (p === null || p === undefined || isNaN(p)) return '';
    if (p < 1.0 || p >= 3.0) return 'alert';
    if (p < 1.2 || p >= 2.5) return 'warn';
    return 'ok';
  }
  function renderCGrid() {
    var grid = document.getElementById('cGrid'); if (!grid) return;
    var mod = ovrVal('mod', model.mod), press = ovrVal('pressure', model.pressure);
    var cells = [
      [t('home.cell_flow'), fmt(ovrVal('flow', model.flow), 1, '°'), 'hot', 'flow'],
      [t('home.cell_return'), fmt(ovrVal('ret', model.ret), 1, '°'), 'cold', 'ret'],
      ['ΔT', (model.flow !== null && model.ret !== null) ? fmt(model.flow - model.ret, 1, '°') : '—', '', '', dtOwnWord()],
      [t('home.cell_room'), fmt(ovrVal('room', roomShown()), 1, '°'), '', 'room'],
      [t('home.cell_room_set'), fmt(ovrVal('roomSet', model.roomSet), 1, '°'), '', 'roomSet'],
      [t('home.cell_outside'), fmt(ovrVal('outside', outsideShown()), 1, '°'), '', 'outside'],
      [t('home.cell_modulation'), mod === null ? '—' : Math.round(mod) + '%', model.flame ? 'ok' : '', 'mod'],
      [t('home.cell_ch_setpoint'), fmt(ovrVal('chSet', model.chSet), 1, '°'), '', 'chSet'],
      [dhwView().flow ? t('home.cell_dhw') + ': ' + t('home.dhw_flow_label') : t('home.cell_dhw'), dhwText(1), '', 'dhw'],
      [t('home.cell_pressure'), fmt(press, 2, ' bar'), pressClass(press), 'pressure'],
      [t('home.cell_flame'), model.flame ? t('home.on') : t('home.off'), model.flame ? 'ok' : ''],
      [t('home.cell_status'), model.fault ? t('home.fault') : t('home.ok'), model.fault ? 'alert' : 'ok']
    ];
    // Build with textContent to avoid HTML injection from values. TASK-3976: the cells are made once, so a label in a cell keeps the focus.
    if (grid.children.length !== cells.length) {
      grid.textContent = '';
      cells.forEach(function (c) {
        var d = document.createElement('div'); d.className = 'mc-cell';
        var l = document.createElement('div'); l.className = 'lbl'; d.appendChild(l);
        d.appendChild(document.createElement('div'));
        if (c[3]) { var n = document.createElement('div'); n.className = 'ovr-note'; n.setAttribute('data-ovr', c[3]); n.hidden = true; d.appendChild(n); }
        if (c.length > 4) { var w = document.createElement('div'); w.className = 'ovr-own'; d.appendChild(w); }   // TASK-4009
        grid.appendChild(d);
      });
    }
    cells.forEach(function (c, i) {
      var d = grid.children[i];
      ovrSetText(d.children[0], c[0]); ovrSetText(d.children[1], c[1]); d.children[1].className = 'val ' + (c[2] || '');
      if (c.length > 4) ovrSetText(d.children[2], c[4]);
    });
  }
  function renderTicker() {
    var t = document.getElementById('cTicker'); if (!t) return;
    // One block line per frame, coloured via DOM spans (textContent on each node —
    // raw frames are device data, never innerHTML). Grey timestamp (.ts), request
    // T/R in blue (.t), answer B/A in green (.b) — the mockup's ticker palette.
    t.textContent = '';
    ticker.forEach(function (e) {
      var ln = document.createElement('div');
      if (typeof e === 'string') { ln.textContent = e; t.appendChild(ln); return; }
      if (e.ts) { var sp = document.createElement('span'); sp.className = 'ts'; sp.textContent = e.ts + ' '; ln.appendChild(sp); }
      var bd = document.createElement('span');
      bd.className = (e.dir === 'B' || e.dir === 'A') ? 'b' : (e.dir === 'T' || e.dir === 'R') ? 't' : '';
      bd.textContent = e.body;
      ln.appendChild(bd);
      t.appendChild(ln);
    });
    t.scrollTop = t.scrollHeight;
  }

  // ---------- Monitor > Graph (TASK-1226) ----------
  // Own history, separate from the Home strip's samples[]: one record per 5 s slot,
  // 24 h max = 17,280 records (a few MB), whatever the bus rate. Analog fields keep the
  // slot's last value; flame/DHW/CH are ORed so a short burner pulse survives. Dallas
  // temps come from the 25 s sensors poll (pollDallasDiscovery); no extra request.
  // TASK-1296: the live slots start at page load. When the Monitor > Graph tab opens,
  // loadGraphHistory() merges the device's own history (30 s slots for 1 h without PSRAM, 2-minute slots for 24 h with PSRAM, GET
  // /api/v2/graph/history) into them by slot time, so holes in the live range (laptop
  // asleep, WebSocket down) are filled too. Like a live record, a history record is
  // stamped at the START of its slot (the device reports the age of the slot END).
  // The device does not record Dallas sensors, so those lines still start at page load.
  var GSLOT = 5000, GHIST_MAX = 86400000 / GSLOT, GBREAK_MS = 150000, gHist = [], gDallas = null, gLastRender = 0;
  // TASK-1963 (ADR-245): the graph keeps device records (h) up to 7 days and live 5 s records up to 24 h, trimmed by
  // time, not by count: a count limit of 24 h of live slots would cut the 7-day device history away after a day.
  var GHIST_LIVE_MS = 86400000, GHIST_SPAN_MS = 7 * 86400000, gTrimN = 0;
  function graphTrim(arr, now) {
    return arr.filter(function (r) { return r.t >= now - GHIST_SPAN_MS && (r.h || r.t >= now - GHIST_LIVE_MS); });
  }
  // [key, label, colour, kind]: t = temperature line (auto-scaled), m = modulation area, l = on/off lane
  var GSER = [['flow', 'boiler', '#f85149', 't'], ['ret', 'return', '#58a6ff', 't'], ['chSet', 'control setpoint', '#8b949e', 't'],
    ['roomSet', 'thermostat setpoint', '#d29922', 't'], ['satTarget', 'SAT target', '#e0c341', 't'], ['satRoom', 'SAT room', '#2dd4bf', 't'], ['room', 'room', '#3fb950', 't'], ['outside', 'outside', '#a371f7', 't'], ['dhw', 'DHW temperature', '#f778ba', 't'],
    ['mod', 'modulation', '#00bffe', 'm'], ['flame', 'flame', '#ff7b00', 'l'], ['dhw_on', 'DHW mode', '#2f81f7', 'l'], ['ch', 'boiler CH mode', '#e5534b', 'l']];
  // 'ch' is the boiler's own CH-mode status bit (MsgID 0 slave bit 1; pump overrun keeps it on), not SAT's CH enable (Sergeant D entry 219)
  var GDCOL = ['#56d4dd', '#db61a2', '#7ee787', '#f0883e', '#79c0ff', '#bc8cff'];
  // TASK-1821: five stacked panels on one time axis, as the 1.x OTGraph: {top, h} in viewBox units, top to
  // bottom. The static axes, gridlines and titles in v2.html (#gstrip) are drawn for these bands.
  var GPANEL = { flame: { top: 22, h: 18 }, dhw_on: { top: 54, h: 18 }, ch: { top: 86, h: 18 },
    mod: { top: 120, h: 56 }, temp: { top: 192, h: 184 } };
  var GPANEL_DESK = GPANEL;   // TASK-3125: GPANEL is switched to GPANEL_PHONE on a phone
  var GPLOT_TOP = GPANEL.flame.top, GPLOT_BOT = GPANEL.temp.top + GPANEL.temp.h, GTIME_DY = 14, GLANE_H = 14, GTICK_EDGE = 7;
  var GLANE_Y = { flame: GPANEL.flame.top + GPANEL.flame.h, dhw_on: GPANEL.dhw_on.top + GPANEL.dhw_on.h, ch: GPANEL.ch.top + GPANEL.ch.h };   // lane baselines
  // TASK-3125: the phone layout. #gstrip keeps its 780 unit wide viewBox; on a 375 px phone that is a scale of about 0.41,
  // so the 10 unit axis text came out at about 4 px. With a card under 700 px wide the text is sized from the card width (about 10.5 px on screen, 12..32 units) and the
  // frame makes room for it (graphPhoneSpec): a left margin for "-10°C", tall lanes, gaps for the panel titles above the
  // panels. The desktop layout (the static markup in v2.html) is restored from 700 px.
  var GPHONE = { maxW: 700, px: 10.5, minU: 12, maxU: 32 };
  var GPANEL_PHONE = null, gPhone = false, gFrameDesk = null, gLayoutKey = '';
  var GTICK_SP = 0;   // minimum distance between two time labels in viewBox units; 0 on the desktop frame (at most 8 ticks)
  // The phone layout is for a card narrower than 700 px (the desktop text, 10 units, is about 9 px there): a phone, a phone in landscape.
  function graphWantsPhone(w) { return w > 0 && w < GPHONE.maxW; }
  // Text size in viewBox units for a card w px wide: GPHONE.px on screen (10.5 px), within 12..32 units, in steps of half a unit.
  function graphPhoneUnits(w) { return w > 0 ? Math.max(GPHONE.minU, Math.min(GPHONE.maxU, Math.round(GPHONE.px * 780 / w * 2) / 2)) : 25; }
  // Every phone dimension is the 25 unit design times s = f / 25, so the chart keeps the same size on screen at any width:
  // margin 84, lanes 52, gaps 32 (title above the panel), modulation 90, temperatures 230, time labels 38 below the plot.
  function graphPhoneSpec(f) {
    var s = f / 25, r = Math.round, lane = r(52 * s), gap = r(32 * s), y = r(30 * s), P = {};
    ['flame', 'dhw_on', 'ch'].forEach(function (k) { P[k] = { top: y, h: lane }; y += lane + gap; });
    P.mod = { top: y, h: r(90 * s) }; y += P.mod.h + gap;
    P.temp = { top: y, h: r(230 * s) };
    var dy = r(38 * s);
    return { f: f, s: s, tickEdge: Math.ceil(1.5 * f) + 2, x0: r(84 * s), panels: P, timeDy: dy, laneH: lane - r(8 * s), vbH: P.temp.top + P.temp.h + dy + r(10 * s) };
  }
  // The static frame of #gstrip: the axis, grid and band lines (no class) and the titles and labels (axis-txt).
  function graphFrameNodes(svg) {
    return [].filter.call(svg.children, function (n) {
      return (n.tagName === 'line' && !n.getAttribute('class')) || (n.tagName === 'text' && n.classList.contains('axis-txt'));
    });
  }
  // The frame for a phone spec as markup (same elements as v2.html: lines, titles with data-i18n, y labels, #gAxHi/#gAxMid/#gAxLo).
  function graphPhoneFrame(sp) {
    var P = sp.panels, x0 = sp.x0, s = sp.s, r = Math.round, o = '';
    function ln(y, op) { return '<line x1="' + x0 + '" y1="' + y + '" x2="772" y2="' + y + '" stroke="#8b949e"' + (op ? ' stroke-opacity="' + op + '"' : '') + '/>'; }
    function tx(x, y, cls, text, key, id) {
      return '<text class="axis-txt' + (cls ? ' ' + cls : '') + '" x="' + x + '" y="' + y + '"' + (id ? ' id="' + id + '"' : '') +
        (key ? ' data-i18n="' + key + '"' : '') + '>' + esc(text) + '</text>';
    }
    var lanes = [['flame', 'h_mon.graph_flame'], ['dhw_on', 'h_mon.graph_dhw'], ['ch', 'h_mon.graph_ch']], top = P.flame.top, bot = P.temp.top + P.temp.h;
    o += '<line x1="' + x0 + '" y1="' + top + '" x2="' + x0 + '" y2="' + bot + '" stroke="#8b949e"/>';
    lanes.forEach(function (l) { o += ln(P[l[0]].top + P[l[0]].h); });
    o += ln(P.mod.top, '.2') + ln(P.mod.top + P.mod.h / 2, '.2') + ln(P.mod.top + P.mod.h);
    o += ln(P.temp.top, '.2') + ln(P.temp.top + P.temp.h / 2, '.2') + ln(P.temp.top + P.temp.h);
    lanes.forEach(function (l) {
      var p = P[l[0]];
      o += tx(x0 + r(4 * s), p.top - r(8 * s), 'gtitle', t(l[1]), l[1]);
      o += tx(x0 - r(4 * s), p.top + r(18 * s), 'yl', t('h_mon.graph_lane_on'), 'h_mon.graph_lane_on') + tx(x0 - r(4 * s), p.top + p.h + r(2 * s), 'yl', t('h_mon.graph_lane_off'), 'h_mon.graph_lane_off');
    });
    o += tx(x0 + r(4 * s), P.mod.top - r(8 * s), 'gtitle', t('graph.series_mod'), 'graph.series_mod');
    o += tx(x0 - r(4 * s), P.mod.top + r(8 * s), 'yl', '100%') + tx(x0 - r(4 * s), P.mod.top + P.mod.h / 2 + r(9 * s), 'yl', '50%') + tx(x0 - r(4 * s), P.mod.top + P.mod.h + r(2 * s), 'yl', '0%');
    o += tx(x0 + r(4 * s), P.temp.top - r(8 * s), 'gtitle', t('h_mon.graph_temps'), 'h_mon.graph_temps');
    o += tx(x0 - r(4 * s), P.temp.top + r(8 * s), 'yl', '90°', null, 'gAxHi') + tx(x0 - r(4 * s), P.temp.top + P.temp.h / 2 + r(9 * s), 'yl', '50°', null, 'gAxMid') + tx(x0 - r(4 * s), P.temp.top + P.temp.h + r(2 * s), 'yl', '10°', null, 'gAxLo');
    return o;
  }
  // Switch #gstrip between the desktop and the phone layout, and re-fit the phone layout to the card width (no-op when
  // neither changed).
  function graphApplyLayout() {
    var svg = document.getElementById('gstrip'); if (!svg) return;
    var w = svg.getBoundingClientRect().width, want = graphWantsPhone(w), f = want ? graphPhoneUnits(w) : 0;
    if (!(w > 0) && gLayoutKey) return;   // a hidden tab has no width: keep the layout it has
    var key = want ? 'phone' + f : 'desk';
    if (gFrameDesk === null) gFrameDesk = graphFrameNodes(svg).map(function (n) { return n.outerHTML; }).join('');
    if (key === gLayoutKey) return;
    gLayoutKey = key; gPhone = want;
    var sp = want ? graphPhoneSpec(f) : null;
    C_X0 = want ? sp.x0 : 34; GPANEL_PHONE = want ? sp.panels : null; GPANEL = want ? sp.panels : GPANEL_DESK;
    GPLOT_TOP = GPANEL.flame.top; GPLOT_BOT = GPANEL.temp.top + GPANEL.temp.h;
    GTIME_DY = want ? sp.timeDy : 14; GLANE_H = want ? sp.laneH : 14; GTICK_EDGE = want ? sp.tickEdge : 7; GTICK_SP = want ? Math.ceil(3.8 * f) : 0;
    GLANE_Y = { flame: GPANEL.flame.top + GPANEL.flame.h, dhw_on: GPANEL.dhw_on.top + GPANEL.dhw_on.h, ch: GPANEL.ch.top + GPANEL.ch.h };
    svg.setAttribute('viewBox', '0 0 780 ' + (want ? sp.vbH : 398));
    svg.classList.toggle('gphone', want);
    if (svg.style && svg.style.setProperty) { if (want) svg.style.setProperty('--gfs', f + 'px'); else svg.style.removeProperty('--gfs'); }
    graphFrameNodes(svg).forEach(function (n) { svg.removeChild(n); });
    svg.insertAdjacentHTML('afterbegin', want ? graphPhoneFrame(sp) : gFrameDesk);
    applyI18n(svg);
    gTimeSig = '';   // the time ticks are rebuilt for the new plot bounds
    if (gCursor) { gCursor.setAttribute('y1', GPLOT_TOP); gCursor.setAttribute('y2', GPLOT_BOT); }
  }
  // A rotation or a resize redraws the graph for the new width (the page redraws it on new data too).
  try {
    var gRsT = 0;
    window.addEventListener('resize', function () {
      if (gRsT) clearTimeout(gRsT);
      gRsT = setTimeout(function () { gRsT = 0; if (isMonitorVisible('mgraph')) renderGraph(); }, 150);
    });
  } catch (e) { }
  // TASK-1821: dashed markers where the live connection (WebSocket) dropped (up 0, red) and came back (up 1,
  // green), since this page was opened. A drop counts only after an open socket; failed reconnects in one
  // outage add nothing. The chip #chipMarks hides them (remembered per browser, default on).
  var gMarks = [], gWsUp = false, gWsDown = false, gMarksOn = graphMarksPref();
  // TASK-1914: the device's boot counter as last seen (null = no baseline yet). A reconnect that finds a higher
  // count adds a restart mark, so a real restart no longer looks like any other dropped live connection.
  var gBootSeen = null;
  function noteWsMark(up) {
    var now = Date.now();
    var n = gMarks.length, back = up && gWsDown, first = up && !gWsUp && !gWsDown;
    if (up) { if (gWsDown) gMarks.push({ t: now, up: 1 }); gWsDown = false; gWsUp = true; }
    else { if (gWsUp && !gWsDown) { gMarks.push({ t: now, up: 0 }); gWsDown = true; } gWsUp = false; }
    if (gMarks.length > 512) gMarks = gMarks.slice(-256);
    if (gMarks.length !== n && isMonitorVisible('mgraph')) renderGraph();   // the graph otherwise redraws only when data arrives
    // TASK-1914: the first connect sets the baseline (device/info is cached from startup); a reconnect reads it again
    // (the cache is 8 s, an outage is longer), one request through the normal device/info path.
    if (first || back) withDeviceInfo(function (d) { if (d && noteDeviceBoot(d.bootcount, Date.now()) && isMonitorVisible('mgraph')) renderGraph(); });
  }
  // TASK-1914: true when a restart mark was added. A count that does not go up (same, missing or lower) adds none.
  function noteDeviceBoot(count, now) {
    var c = Number(count);
    if (!isFinite(c)) return false;
    if (gBootSeen === null || c <= gBootSeen) { gBootSeen = c; return false; }   // a lower count (counter reset) is the new baseline
    gBootSeen = c;
    gMarks.push({ t: now, reboot: 1 });
    return true;
  }
  // TASK-1914: the kind of a mark and how it is drawn. The tooltip says what a dashed line is not: a restart.
  function graphMarkKind(m) { return m.reboot ? 'reboot' : (m.up ? 'back' : 'lost'); }
  function graphMarkStyle(kind) {
    if (kind === 'reboot') return { stroke: '#d29922', dash: '', width: '2', label: 'graph.mark_reboot', tip: 'graph.mark_tip_reboot' };
    if (kind === 'back') return { stroke: '#3fb950', dash: '5 4', width: '1.5', label: 'graph.mark_back', tip: 'graph.mark_tip_back' };
    return { stroke: '#f85149', dash: '5 4', width: '1.5', label: 'graph.mark_lost', tip: 'graph.mark_tip_lost' };
  }
  // TASK-1914: legend entries for the kinds that are on screen, in a fixed order.
  function graphMarkLegendKinds(lines) {
    return ['lost', 'back', 'reboot'].filter(function (k) { return lines.some(function (m) { return m.kind === k; }); });
  }
  function graphMarksPref() {
    try { return localStorage.getItem('otgw-v2-gmarks') !== '0'; } catch (e) { return true; }
  }
  function setGraphMarksOn(on) {
    gMarksOn = !!on;
    try { localStorage.setItem('otgw-v2-gmarks', gMarksOn ? '1' : '0'); } catch (e) { }
    var chip = document.getElementById('chipMarks'); if (chip) chip.classList.toggle('on', gMarksOn);
    renderGraph();
  }
  // [{x, up}] for the marks inside the window [t0, t0 + win]
  function graphMarkLines(marks, t0, win) {
    var out = [];
    marks.forEach(function (m) {
      if (m.t < t0 || m.t > t0 + win) return;
      out.push({ x: C_X0 + (m.t - t0) / win * (C_X1 - C_X0), up: m.up, kind: graphMarkKind(m) });
    });
    return out;
  }
  function renderGraphMarks(t0, win) {
    var g = document.getElementById('gMarks'), lg = document.getElementById('gMarkLegend'); if (!g) return;
    g.textContent = '';
    if (lg) lg.textContent = '';
    if (!gMarksOn) return;
    var lines = graphMarkLines(gMarks, t0, win);
    lines.forEach(function (m) {
      var st = graphMarkStyle(m.kind), ln = document.createElementNS('http://www.w3.org/2000/svg', 'line'), x = m.x.toFixed(1);
      ln.setAttribute('x1', x); ln.setAttribute('x2', x); ln.setAttribute('y1', GPLOT_TOP); ln.setAttribute('y2', GPLOT_BOT);
      ln.setAttribute('stroke', st.stroke); ln.setAttribute('stroke-width', st.width);
      if (st.dash) ln.setAttribute('stroke-dasharray', st.dash);
      var tip = document.createElementNS('http://www.w3.org/2000/svg', 'title'); tip.textContent = t(st.tip); ln.appendChild(tip);
      g.appendChild(ln);
    });
    // TASK-1914: a legend line under the graph names the marks that are on screen (and says the dashed ones are no restart)
    if (lg) graphMarkLegendKinds(lines).forEach(function (k) {
      var st = graphMarkStyle(k), sp = document.createElement('span'), sw = document.createElement('i');
      sw.style.background = 'none'; sw.style.borderTop = '2px ' + (st.dash ? 'dashed ' : 'solid ') + st.stroke;
      sp.appendChild(sw); sp.appendChild(document.createTextNode(t(st.label))); sp.title = t(st.tip);
      lg.appendChild(sp);
    });
  }
  var gOff = {};
  try { gOff = JSON.parse(localStorage.getItem('otgw-v2-goff') || '{}') || {}; } catch (e) { gOff = {}; }
  // TASK-1546: no valid room temperature. With SAT on, SAT's own verdict (sat/status room_temp_lost);
  // otherwise (and as a cross-check) the thermostat has not reported MsgID 24 for GROOM_STALE_MS, the same window
  // as SAT's room timeout (about 4.5 min). A unit that never reported a room temperature has no dropout to show.
  var GROOM_STALE_MS = 270000, GROOM_X = '#ff6b9d';
  function graphRoomLost(now) {
    if (sat.roomLost) return true;
    return model.room !== null && !!model.roomAt && now - model.roomAt > GROOM_STALE_MS;
  }
  // TASK-3854: the graph samples live in one place. Only these three functions touch gHist: the record of the slot at t
  // (made when it is new), the whole list replaced after a merge with the device history, and the records since a time.
  function gStoreSlot(t, now) {
    var r = gHist[gHist.length - 1];
    if (r && r.t === t) return r;
    r = { t: t, flame: 0, dhw_on: 0, ch: 0 }; gHist.push(r);
    if (++gTrimN >= 60) { gTrimN = 0; gHist = graphTrim(gHist, now); }   // trim once per 5 minutes (TASK-1963)
    return r;
  }
  function gStoreSet(list) { gHist = list; }
  function gStoreSince(cutoff) { return gHist.filter(function (r) { return r.t >= cutoff; }); }
  // TASK-3854: a Dallas or weather value counts as live for as long as a SAT value does (SAT_STALE_MS). An older one is
  // dropped before a slot is recorded, so a page that could not ask (sleep, a busy device) records an empty value.
  var gDallasAt = 0;
  // Every other sensor the gateway has (Robert 2026-12-25: "Ook Dallas sensors en andere sensors uitlezen als die er zijn"):
  // BLE temperature and humidity, S0 power and the SAT rooms, as { 'ble_<mac>_temp': 20.1, 's0_kw': 1.2, 'zone_1_room': 19.5 }.
  // gSens is shared by the records and replaced, never changed. One answer replaces all values of its group ('ble_', 's0_',
  // 'zone_'), so a sensor that is gone leaves. They are in the CSV; the graph does not draw them.
  var gSens = null, gSensAt = {};
  function noteSensors(group, vals, now) {
    var o = {};
    Object.keys(gSens || {}).forEach(function (k) { if (k.indexOf(group) !== 0) o[k] = gSens[k]; });
    Object.keys(vals).forEach(function (k) { if (typeof vals[k] === 'number' && isFinite(vals[k])) o[group + k] = vals[k]; });
    gSens = Object.keys(o).length ? o : null; gSensAt[group] = now;
  }
  // TASK-3854: no frame and no otmonitor answer for SAT_STALE_MS: the bus values of the page are old. A Dallas answer still
  // records a slot then, and must not record those as live ones.
  function graphBusSilent(now) { return now - Math.max(wsLastFrameMs, otmonLastOkMs) >= SAT_STALE_MS; }
  function graphDropOld(now) {
    Object.keys(gSensAt).forEach(function (g) { if (now - gSensAt[g] >= SAT_STALE_MS) { noteSensors(g, {}, now); delete gSensAt[g]; } });
    if (gDallas && now - gDallasAt >= SAT_STALE_MS) gDallas = null;
    if (model.wxValid && now - wxAt >= SAT_STALE_MS) dropWeatherOutside();
  }
  function pushGraphSlot() {
    var now = Date.now(), t = now - now % GSLOT;
    graphDropOld(now);
    var r = gStoreSlot(t, now);
    var silent = graphBusSilent(now);   // TASK-3854
    ['flow', 'ret', 'chSet', 'roomSet', 'room', 'outside', 'dhw', 'mod'].forEach(function (k) { r[k] = silent && !(k === 'outside' && model.wxValid) ? null : model[k]; });   // dhw: MsgID 26, live only (TASK-1776: not in the device history)
    // TASK-3917: SAT's own outside value; outX: empty because SAT has none, so the device history must not fill it
    if (outsideFromSat()) r.outside = sat.outside; else if (outsidePending()) r.outside = null;
    r.outX = outsideFromSat() && sat.outside === null ? 1 : 0;
    // TASK-2018 (ADR-256): the SAT target while SAT is enabled, the firmware's rule for the device history column
    r.satTarget = (satEnabledLive === true && satFresh() && typeof sat.target === 'number' && !isNaN(sat.target)) ? sat.target : null;
    // TASK-3007 (ADR-291): the room SAT regulates on, while SAT is enabled and its room is not lost (the firmware's rule)
    r.satRoom = (satEnabledLive === true && satFresh() && !sat.roomLost && typeof sat.room === 'number' && !isNaN(sat.room)) ? sat.room : null;
    r.satX = satEnabledLive === true && satFresh() && sat.roomLost ? 1 : 0;   // TASK-3854: empty because SAT lost its room, not because nobody asked
    r.roomX = graphRoomLost(now) ? 1 : 0;   // TASK-1546: a dropout is no reading: the room value is empty (CSV, line break)
    if (r.roomX) r.room = null;
    ['flame', 'dhw_on', 'ch'].forEach(function (k) { if (silent) r[k] = r[k] || null; else r[k] = model[k] ? 1 : (r[k] || 0); });
    r.d = gDallas;   // shared object, replaced (never mutated) on each sensors poll
    if (gSens) r.x = gSens;   // TASK-3854
    if (now - gLastRender > 2000 && isMonitorVisible('mgraph')) renderGraph();
  }
  // TASK-1296: merge the device history `j` (GET /api/v2/graph/history) into the history
  // `hist` by slot time. Pure: returns a new array, or `hist` itself when `j` is unusable.
  // Device slot i of n covers [x, x + interval) with x = now - newest_age_ms - (n - i) * interval
  // (newest_age_ms is the age of the newest slot END); x is snapped to GSLOT and used as the
  // record's t, the same "start of the slot" stamp live records carry; `span` (the interval in
  // ms) says the record stands for data up to t + span, which renderGraph uses for its gap test.
  // A device slot is kept only when no live record falls inside its interval. When there are live records in it, the
  // device values fill the EMPTY numbers of those records (TASK-3854: a page that could not ask sat/status recorded points
  // without SAT values). A value the page has is never overwritten, a room dropout (roomX, satX) stays one, and the on/off lanes
  // are left alone (0 is a value). A filled record is a copy, marked f: 1. A slot with no
  // data at all (every value null, no flag) is dropped: it only marks a hole, which renderGraph
  // shows as a break.
  // Records from an earlier load (h: 1) are replaced, so a reload never duplicates. The result
  // is sorted ascending with one record per t (a live record wins).
  function mergeGraphHistory(hist, j, nowMs) {
    var TCOLS = ['flow', 'ret', 'chSet', 'roomSet', 'room', 'outside'], ALL = TCOLS.concat(['mod', 'flame', 'dhw_on', 'ch']);
    if (!j || typeof j !== 'object') return hist;
    var n = j.count, iv = j.interval_s, age = j.newest_age_ms, sc = j.scale;
    if (typeof n !== 'number' || typeof iv !== 'number' || typeof age !== 'number' || typeof sc !== 'number') return hist;
    if (!(n > 0) || !(iv > 0) || !(sc > 0) || !(age >= 0)) return hist;
    for (var c = 0; c < ALL.length; c++) if (!Array.isArray(j[ALL[c]]) || j[ALL[c]].length !== n) return hist;
    // TASK-1306: earlier history that ends before the oldest slot of this response stays (after a device
    // reboot the device no longer has it); history overlapping the response is replaced by it. One 5 s slot
    // of tolerance absorbs the request timing. Those kept records act like live ones in the merge below.
    var ivMs = iv * 1000, tFirst = nowMs - age - n * ivMs, out = [], li = 0;
    var live = hist.filter(function (r) { return !r.h || r.t + r.span <= tFirst + GSLOT; });
    // TASK-1578: the device stores a room dropout as a null room. When the window has room readings at all,
    // a null room in a slot that has other data is a dropout (the TASK-1546 interruption); a unit that never
    // reported a room temperature has no dropout to show.
    var hasRoom = j.room.some(function (v) { return typeof v === 'number'; });
    var satCol = Array.isArray(j.satTarget) && j.satTarget.length === n;   // TASK-2018: optional column
    var satRoomCol = Array.isArray(j.satRoom) && j.satRoom.length === n;   // TASK-3007 (ADR-291): optional column
    for (var i = 0; i < n; i++) {
      var x = nowMs - age - (n - i) * ivMs, t = x - x % GSLOT;
      while (li < live.length && live[li].t < t) li++;
      var r = { t: t, d: null, h: 1, span: ivMs }, any = false;
      for (var k = 0; k < TCOLS.length; k++) {
        var v = j[TCOLS[k]][i];
        r[TCOLS[k]] = (typeof v === 'number') ? v / sc : null;
        if (r[TCOLS[k]] !== null) any = true;
      }
      // TASK-2018 (ADR-256): satTarget is only in a response whose window held a SAT value; absent means empty
      var st = satCol ? j.satTarget[i] : null;
      r.satTarget = (typeof st === 'number') ? st / sc : null;
      if (r.satTarget !== null) any = true;
      var sr = satRoomCol ? j.satRoom[i] : null;
      r.satRoom = (typeof sr === 'number') ? sr / sc : null;
      if (r.satRoom !== null) any = true;
      var m = j.mod[i];
      r.mod = (typeof m === 'number') ? m : null;
      r.flame = j.flame[i] ? 1 : 0; r.dhw_on = j.dhw_on[i] ? 1 : 0; r.ch = j.ch[i] ? 1 : 0;
      if (!any && r.mod === null && !r.flame && !r.dhw_on && !r.ch) continue;   // pure gap slot
      if (li < live.length && live[li].t < t + ivMs) {   // live records cover this slot
        // TASK-3854: a hole in the live records (more than GBREAK_MS, it would be drawn as one) that starts or ends in this slot
        // gets the device values for its part of the slot.
        if (hasRoom && r.room === null) r.roomX = 1;
        var from = li ? live[li - 1].t + (live[li - 1].span || 0) + GSLOT : t, q = li;
        for (;; q++) {
          var inSlot = q < live.length && live[q].t < t + ivMs, to = q < live.length ? live[q].t : nowMs;
          var a0 = Math.max(from, t), a1 = Math.min(to, t + ivMs);
          if (to - from > GBREAK_MS && a1 - a0 >= GSLOT) {
            var part = {}; for (var pk in r) part[pk] = r[pk];
            part.t = a0 - a0 % GSLOT; part.span = a1 - part.t; out.push(part);
          }
          if (!inSlot) break;
          from = live[q].t + (live[q].span || 0) + GSLOT;
          if (!live[q].h) live[q] = graphFillEmpty(live[q], r);
        }
        continue;
      }
      if (hasRoom && r.room === null) r.roomX = 1;
      if (out.length && out[out.length - 1].t === t) out[out.length - 1] = r; else out.push(r);
    }
    var merged = [], a = 0, b = 0;
    while (a < out.length || b < live.length) {
      if (b >= live.length || (a < out.length && out[a].t < live[b].t)) merged.push(out[a++]);
      else if (a < out.length && out[a].t === live[b].t) { a++; }
      else merged.push(live[b++]);
    }
    return graphTrim(merged, nowMs);   // TASK-1963: by time (7 d device, 24 h live), not by count
  }
  // TASK-3854: `rec` with its empty numbers taken from the device record `dev`; `rec` itself when there is nothing to fill.
  function graphFillEmpty(rec, dev) {
    var c = null;
    ['flow', 'ret', 'chSet', 'roomSet', 'room', 'outside', 'mod', 'satTarget', 'satRoom'].forEach(function (k) {
      if (typeof dev[k] !== 'number' || (rec[k] !== null && rec[k] !== undefined) || (k === 'room' && rec.roomX) || (k === 'satRoom' && rec.satX) || (k === 'outside' && rec.outX)) return;
      if (!c) { c = {}; Object.keys(rec).forEach(function (x) { c[x] = rec[x]; }); c.f = 1; }
      c[k] = dev[k];
    });
    return c || rec;
  }
  // 'idle' -> 'loading' -> 'done' | 'unavailable' (404 on older firmware, permanent for the page).
  // A failed, empty or unusable load goes back to 'idle'; a 'done' load is repeated when the tab
  // opens and the last one is older than GHIST_RELOAD_MS (the time-based merge makes that safe).
  var gHistState = 'idle', gHistLoadedAt = 0, GHIST_RELOAD_MS = 600000, GHIST_TIMEOUT_MS = 20000, gHistHours = 0;
  // TASK-3323: a load that FAILED (503 three times, a network error, a timeout, a body that is not JSON, an error while merging:
  // everything the catch below sees; an unusable but valid answer goes to idle without a retry) is asked again by itself while the Graph tab is shown: after 4, 8, 16, 30 and 30 s, at most
  // 5 times, never two requests at once (the retry starts only from 'idle').
  // Opening the tab starts the count again. A 404 and an empty valid answer are not failures and are not retried.
  var gHistFails = 0, gHistRetryTimer = 0;
  function scheduleGraphHistoryRetry() {
    if (gHistRetryTimer || ++gHistFails > 5) return;
    gHistRetryTimer = setTimeout(function () {
      gHistRetryTimer = 0;
      if (!document.hidden && isMonitorVisible('mgraph')) loadGraphHistory();   // TASK-3854: hidden: asked again when shown
    }, Math.min(30000, 4000 * Math.pow(2, gHistFails - 1)));
  }
  function loadGraphHistory() {
    if (gHistState === 'unavailable' || gHistState === 'loading') return;
    if (gHistState === 'done' && Date.now() - gHistLoadedAt < GHIST_RELOAD_MS) return;
    gHistState = 'loading';
    // TASK-1963 (ADR-245): ask for 7 days only when a window longer than 24 h is shown; the device thins it.
    var hours = graphWindowMs > 86400000 ? 168 : 0;
    var tHead = 0, ac = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    var timer = ac ? setTimeout(function () { ac.abort(); }, GHIST_TIMEOUT_MS) : 0;
    function finish() { if (timer) clearTimeout(timer); }
    fetchWithRetry(APIGW + 'v2/graph/history' + (hours ? '?hours=' + hours : ''), ac ? { signal: ac.signal } : undefined).then(function (r) {
      tHead = Date.now();   // the device computed newest_age_ms when it handled the request
      if (r.status === 404) { gHistState = 'unavailable'; return null; }
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (j) {
      finish();
      if (!j) return;
      // TASK-1963: the 7-day chip only on a board whose ring holds days (2 min slots or longer: PSRAM).
      if (typeof j.interval_s === 'number') document.querySelectorAll('#mgraph .tchip[data-psram-only]').forEach(function (c) { c.hidden = !(j.interval_s >= 120); });
      gHistHours = hours || 24;
      var had = gStoreSince(0), merged = mergeGraphHistory(had, j, tHead);
      if (merged === had || !merged.some(function (r) { return r.h || r.f; })) { gHistState = 'idle'; return; }
      gStoreSet(merged);
      gHistState = 'done'; gHistLoadedAt = Date.now(); gHistFails = 0;
      renderGraph();
    }).catch(function () { finish(); gHistState = 'idle'; scheduleGraphHistoryRetry(); });
  }
  // TASK-3854: the page was away (hidden or asleep), so the last load no longer counts. Asked now when the graph is on
  // screen, otherwise when the Graph tab is opened.
  function graphHistoryAgain() {
    gHistLoadedAt = 0; gHistFails = 0;
    if (!document.hidden && isMonitorVisible('mgraph')) loadGraphHistory();
  }
  function windowedSamples() {
    var cutoff = Date.now() - (graphWindowMs || 3600000);
    return gStoreSince(cutoff);
  }
  // Series present in arr: the fixed set plus every Dallas address seen ('d:<addr>').
  function graphKeys(arr) {
    var keys = GSER.map(function (x) { return x[0]; }), seen = {};
    arr.forEach(function (r) { if (r.d) Object.keys(r.d).forEach(function (a) { if (!seen[a]) { seen[a] = 1; keys.push('d:' + a); } }); });
    return keys;
  }
  function gVal(r, k) { return k.charAt(1) === ':' ? (r.d ? r.d[k.substring(2)] : null) : r[k]; }
  function gMeta(k, i) {
    for (var j = 0; j < GSER.length; j++) if (GSER[j][0] === k) {
      // TASK-3035: the room series is the thermostat MsgID 24: qualified only while SAT controls on another source
      var lab = (k === 'room' && roomDiffers()) ? t('graph.series_room_thermostat') : t(GSER_LABEL_KEY[k]);
      return [GSER[j][0], lab, GSER[j][2], GSER[j][3]];
    }
    var a = k.substring(2);
    return [k, dallasLabelFor(a) || a, GDCOL[i % GDCOL.length], 't'];
  }
  // Series labels are translated at render time (the GSER labels are the English defaults).
  var GSER_LABEL_KEY = { flow: 'graph.series_flow', ret: 'graph.series_ret', chSet: 'graph.series_ch_set', roomSet: 'graph.series_room_set', satTarget: 'graph.series_sat_target', satRoom: 'graph.series_sat_room',
    room: 'graph.series_room', outside: 'graph.series_outside', dhw: 'graph.series_dhw', mod: 'graph.series_mod', flame: 'graph.series_flame', dhw_on: 'graph.series_dhw_on', ch: 'graph.series_ch' };
  // TASK-1297: values of the visible series at time tMs. arr is ascending by t. Returns null when no
  // record covers tMs (before the first record, or more than GBREAK_MS past the record's data end).
  // The time is not called t: t() is the translation helper used below (TASK-1768).
  function graphReadout(arr, keys, metas, off, tMs) {
    var lo = 0, hi = arr.length - 1, at = -1;
    while (lo <= hi) {
      var mid = (lo + hi) >> 1;
      if (arr[mid].t <= tMs) { at = mid; lo = mid + 1; } else hi = mid - 1;
    }
    if (at < 0) return null;
    var rec = arr[at];
    if (tMs > rec.t + (rec.span || 0) + GBREAK_MS) return null;
    var rows = [];
    keys.forEach(function (k, i) {
      if (off[k]) return;
      var m = metas[i], v = gVal(rec, k), kind = m[3], txt;
      if (v === null || v === undefined || isNaN(v)) txt = '–';
      else if (kind === 'm') txt = Math.round(v) + ' %';
      else if (kind === 'l') txt = v ? t('graph.on') : t('graph.off');
      else txt = Number(v).toFixed(1) + ' °C';
      rows.push([m[1], txt, m[2]]);
    });
    return { t: rec.t, rows: rows };
  }
  // SVG path data for one series. `c` is [[x, value, t, span], ...] ascending; span is how long
  // after t the point's data reaches (a device history slot: its interval; a live record: 0).
  // The line breaks (a new subpath starts) where the next point starts more than GBREAK_MS after
  // the previous point's data ends (t + span), so a
  // hole in the data is drawn as a hole: no line across it, and a lane (kind 'l', base `laneY`)
  // does not hold its value over it. kind 't' = temperature line, 'm' = modulation area, 'l' = on/off
  // area 14 high; 'm' and 'l' close each subpath on the baseline `laneY`. `y` maps a value (temperature,
  // or modulation 0-100 %) to a y coordinate.
  function graphPath(c, kind, y, laneY, laneH) {
    var d = '', seg = [], i;
    function flush() {
      if (!seg.length) return;
      var pts = [], py = null, q;
      if (kind === 'm') {
        pts.push(seg[0][0] + ',' + laneY);
        for (q = 0; q < seg.length; q++) pts.push(seg[q][0] + ',' + y(Math.max(0, Math.min(100, seg[q][1]))).toFixed(1));
        pts.push(seg[seg.length - 1][0] + ',' + laneY);
      } else if (kind === 'l') {
        pts.push(seg[0][0] + ',' + laneY);   // TASK-1821: a closed on/off area, as the 1.x step areas
        for (q = 0; q < seg.length; q++) { var yy = laneY - (seg[q][1] ? (laneH || 14) : 0); if (py !== null) pts.push(seg[q][0] + ',' + py); pts.push(seg[q][0] + ',' + yy); py = yy; }
        pts.push(seg[seg.length - 1][0] + ',' + laneY);
      } else {
        for (q = 0; q < seg.length; q++) pts.push(seg[q][0] + ',' + y(seg[q][1]).toFixed(1));
      }
      d += (d ? ' ' : '') + 'M' + pts.join(' L') + (kind === 'm' || kind === 'l' ? ' Z' : '');
      seg = [];
    }
    for (i = 0; i < c.length; i++) {
      var prev = seg[seg.length - 1];
      if (prev && c[i][2] - (prev[2] + (prev[3] || 0)) > GBREAK_MS) flush();
      seg.push(c[i]);
    }
    flush();
    return d;
  }
  // TASK-1828: temperature axis label, as the 1.x OTGraph ('{value}°C')
  function graphAxisTemp(v) { return Math.round(v) + '°C'; }
  // TASK-1841: the Monitor > Graph panel style for the smaller charts (Home > Mission control, SAT control
  // loop). spec = { n, panels: [{ title, kind, unit, series: [{ vals, color, dash }] }] }; vals are n samples,
  // oldest first, null for no reading (the line breaks there). kind 'l' = on/off area (18 high), 'm' =
  // modulation 0-100 % (56 high), 't' = auto-scaled line panel (unit on the axis, 120 high or p.h). Plot x 34..772.
  function drawPanelChart(svg, spec) {
    var C_X0 = 34;   // TASK-3125: the small charts (Home strip, SAT loop) keep their layout; only the Monitor graph has a phone one
    var n = spec.n, H = { l: 18, m: 56, t: 120 }, y = 18, out = '', lines = '';
    function X(i) { return n > 1 ? C_X0 + i * (C_X1 - C_X0) / (n - 1) : C_X1; }
    function txtEl(x, yy, s, cls) { return '<text class="axis-txt' + (cls ? ' ' + cls : '') + '" x="' + x + '" y="' + yy + '"' + (cls === 'yl' ? ' text-anchor="end"' : '') + '>' + esc(s) + '</text>'; }
    // TASK-3052: a y label is right-aligned 6 px left of the axis and is a bare number (the temperature unit is in the panel title), so it never touches the line
    function ylEl(yy, s) { return txtEl(C_X0 - 6, yy, s, 'yl'); }
    spec.panels.forEach(function (p) {
      var top = y, h = p.h || H[p.kind] || H.t, bot = top + h, lo = 0, hi = 100;
      out += txtEl(38, top - 3, p.title + (p.kind === 't' && p.unit ? ' (' + p.unit + ')' : ''), 'gtitle');
      out += '<line x1="' + C_X0 + '" y1="' + bot + '" x2="' + C_X1 + '" y2="' + bot + '" stroke="#8b949e"/>';
      if (p.kind === 't') {
        lo = Infinity; hi = -Infinity;
        p.series.forEach(function (s) { s.vals.forEach(function (v) { if (v !== null && v !== undefined && isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } }); });
        if (lo > hi) { lo = 10; hi = 90; }
        lo = Math.floor(lo / 10) * 10; hi = Math.max(Math.ceil(hi / 10) * 10, lo + 20);
        out += ylEl(top + 6, Math.round(hi)) + ylEl((top + bot) / 2 + 3, Math.round((lo + hi) / 2)) + ylEl(bot + 2, Math.round(lo));
        out += '<line x1="' + C_X0 + '" y1="' + ((top + bot) / 2) + '" x2="' + C_X1 + '" y2="' + ((top + bot) / 2) + '" stroke="#8b949e" stroke-opacity=".2"/>';
      } else if (p.kind === 'm') {
        out += ylEl(top + 6, '100%') + ylEl(bot + 2, '0%');
      } else {
        out += ylEl(top + 7, t('h_mon.graph_lane_on')) + ylEl(bot + 2, t('h_mon.graph_lane_off'));
      }
      function Y(v) { return p.kind === 'l' ? bot - (v ? 14 : 0) : bot - (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * h; }
      p.series.forEach(function (s) {
        var d = '', seg = [];
        function flush() {
          if (!seg.length) return;
          var pts = [], q;
          if (p.kind === 'l') { pts.push(seg[0][0] + ',' + bot); for (q = 0; q < seg.length; q++) { if (q) pts.push(seg[q][0] + ',' + seg[q - 1][1]); pts.push(seg[q][0] + ',' + seg[q][1]); } pts.push(seg[seg.length - 1][0] + ',' + bot); }
          else if (p.kind === 'm') { pts.push(seg[0][0] + ',' + bot); seg.forEach(function (c) { pts.push(c[0] + ',' + c[1]); }); pts.push(seg[seg.length - 1][0] + ',' + bot); }
          else seg.forEach(function (c) { pts.push(c[0] + ',' + c[1]); });
          d += (d ? ' ' : '') + 'M' + pts.join(' L') + (p.kind === 't' ? '' : ' Z');
          seg = [];
        }
        for (var i = 0; i < n; i++) {
          var v = s.vals[i];
          if (v === null || v === undefined || !isFinite(v)) { flush(); continue; }
          seg.push([X(i).toFixed(1), Y(v).toFixed(1)]);
        }
        flush();
        if (!d) return;
        if (p.kind === 't') lines += '<path d="' + d + '" fill="none" stroke="' + s.color + '" stroke-width="1.8"' + (s.dash ? ' stroke-dasharray="' + s.dash + '"' : '') + '/>';
        else lines += '<path d="' + d + '" fill="' + s.color + '" fill-opacity="' + (p.kind === 'l' ? '.3' : '.18') + '" stroke="' + s.color + '" stroke-width="1.2"/>';
      });
      y = bot + 16;
    });
    var total = y - 4;
    svg.setAttribute('viewBox', '0 0 780 ' + total);
    svg.innerHTML = '<line x1="' + C_X0 + '" y1="' + 18 + '" x2="' + C_X0 + '" y2="' + (total - 12) + '" stroke="#8b949e"/>' + out + lines;
  }
  // TASK-1828: a graph window chip's window in ms (data-win-ms); 1 h when the attribute is missing
  function graphChipWindowMs(ch) { return parseInt(ch.getAttribute('data-win-ms'), 10) || 3600000; }
  function renderGraph() {
    var g = document.getElementById('gSer'); if (!g) return;
    graphApplyLayout();   // TASK-3125
    gLastRender = Date.now();
    var win = graphWindowMs || 3600000, t0 = gLastRender - win, span = C_X1 - C_X0;
    var arr = windowedSamples(), keys = graphKeys(arr), metas = keys.map(gMeta), cols = {}, lo = Infinity, hi = -Infinity;
    // One value per pixel column (last value; max for lanes) keeps each polyline ~740 points.
    var xcol = [];   // TASK-1546: [x, 1, t, span] of the records where the room temperature is lost
    arr.forEach(function (r) {
      var x = Math.round(C_X0 + (r.t - t0) / win * span);
      if (r.roomX) { var px = xcol[xcol.length - 1]; if (px && px[0] === x) { px[2] = r.t; px[3] = r.span || 0; } else xcol.push([x, 1, r.t, r.span || 0]); }
      keys.forEach(function (k, i) {
        var v = gVal(r, k); if (v === null || v === undefined || isNaN(v)) return;
        var c = cols[k] || (cols[k] = []), p = c[c.length - 1], kind = metas[i][3];
        if (p && p[0] === x) { p[1] = kind === 'l' ? Math.max(p[1], v) : v; p[2] = r.t; p[3] = r.span || 0; } else c.push([x, v, r.t, r.span || 0]);
        if (kind === 't' && !gOff[k]) { if (v < lo) lo = v; if (v > hi) hi = v; }
      });
    });
    if (lo > hi) { lo = 10; hi = 90; }
    lo = Math.floor(lo / 10) * 10; hi = Math.max(Math.ceil(hi / 10) * 10, lo + 20);
    var TP = GPANEL.temp, MP = GPANEL.mod;   // TASK-1821: temperatures and modulation each have their own panel
    function y(v) { return TP.top + TP.h - (v - lo) / (hi - lo) * TP.h; }
    function ym(v) { return MP.top + MP.h - v / 100 * MP.h; }
    [['gAxHi', hi], ['gAxMid', (lo + hi) / 2], ['gAxLo', lo]].forEach(function (a) {
      var e = document.getElementById(a[0]); if (e) e.textContent = graphAxisTemp(a[1]);
    });
    keys.forEach(function (k, i) {
      var m = metas[i], kind = m[3], c = cols[k] || [], d = '';
      var el = g.querySelector('[data-k="' + k + '"]');
      if (!el) {
        el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        el.setAttribute('data-k', k); el.setAttribute('stroke', m[2]); el.setAttribute('stroke-width', kind === 't' ? '1.8' : '1.2');
        el.setAttribute('fill', kind === 'm' ? 'rgba(0,191,254,.18)' : (kind === 'l' ? m[2] : 'none'));
        if (kind === 'l') el.setAttribute('fill-opacity', '.3');
        if (graphSeriesDashed(k)) el.setAttribute('stroke-dasharray', '5 4');
        g.appendChild(el);
      }
      if (!gOff[k] && c.length) d = kind === 'm' ? graphPath(c, kind, ym, MP.top + MP.h) : graphPath(c, kind, y, GLANE_Y[k], GLANE_H);
      el.setAttribute('d', d);
    });
    // TASK-1546: the room dropout is its own line in a different colour along the bottom of the plot; it follows the room legend toggle
    var ex = g.querySelector('[data-k="roomX"]');
    if (!ex) {
      ex = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      ex.setAttribute('data-k', 'roomX'); ex.setAttribute('stroke', GROOM_X); ex.setAttribute('stroke-width', '2.6'); ex.setAttribute('fill', 'none');
      ex.setAttribute('stroke-dasharray', '2 3');
      ex.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'title'));
      g.appendChild(ex);
    }
    ex.firstChild.textContent = t('graph.room_no_reading');   // TASK-1820: follows a language switch
    var xd = (!gOff.room && xcol.length) ? graphPath(xcol, 't', function () { return GPLOT_BOT - 3; }) : '';
    ex.setAttribute('d', xd.replace(/M([\d.]+),([\d.]+)(?![\d.]| L)/g, function (m, a, c) { return 'M' + a + ',' + c + ' L' + (+a + 3) + ',' + c; }));
    renderGraphTime(t0, win);
    renderGraphMarks(t0, win);
    renderGraphLegend(keys, metas);
    gRArr = arr; gRKeys = keys; gRMetas = metas;   // the readout reads what was drawn
    bindGraphReadout();
    if (gTip && gTip.style.display === 'block' && gLastEv) graphReadoutAt(gLastEv, true);   // follow the shifted window
  }
  // TASK-1297: hover / touch readout on #gstrip. Same x -> time mapping as renderGraph; no re-render.
  var gReadBound = false, gCursor = null, gTip = null, gTipTimer = 0, gLastEv = null, gRArr = [], gRKeys = [], gRMetas = [];
  function gp2(n) { return (n < 10 ? '0' : '') + n; }
  function graphReadoutHide() {
    if (gTipTimer) { clearTimeout(gTipTimer); gTipTimer = 0; }
    if (gCursor) gCursor.setAttribute('visibility', 'hidden');
    if (gTip) gTip.style.display = 'none';
  }
  // A touch tap ends with pointerleave right after pointerup: keep the readout for a few
  // seconds there instead of hiding it at once. A mouse leaving the graph hides it at once.
  function graphReadoutLeave(ev) {
    if (ev && ev.pointerType === 'touch') {
      if (gTipTimer) clearTimeout(gTipTimer);
      gTipTimer = setTimeout(graphReadoutHide, 4000);
    } else graphReadoutHide();
  }
  // `refresh`: called after a re-render with the last pointer position; keeps a pending
  // touch hide timer running.
  function graphReadoutAt(ev, refresh) {
    if (!refresh && gTipTimer) { clearTimeout(gTipTimer); gTipTimer = 0; }
    gLastEv = { clientX: ev.clientX, clientY: ev.clientY, pointerType: ev.pointerType };
    var svg = document.getElementById('gstrip'), card = svg && svg.parentNode;
    if (!svg || !card || !gLastRender) return;
    var rect = svg.getBoundingClientRect(); if (!rect.width) return;
    // Screen -> viewBox through the SVG's own transform: with preserveAspectRatio the drawing
    // is scaled and centred, so a plain rect.width ratio is off when the aspect differs (phones).
    var x = (ev.clientX - rect.left) / rect.width * 780, m = svg.getScreenCTM && svg.getScreenCTM();
    if (m && svg.createSVGPoint) { var sp = svg.createSVGPoint(); sp.x = ev.clientX; sp.y = ev.clientY || 0; x = sp.matrixTransform(m.inverse()).x; }
    x = Math.max(C_X0, Math.min(C_X1, x));
    var win = graphWindowMs || 3600000, t = (gLastRender - win) + (x - C_X0) / (C_X1 - C_X0) * win;
    var res = graphReadout(gRArr, gRKeys, gRMetas, gOff, t), d = new Date(res ? res.t : t);
    if (!gCursor) {
      gCursor = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      gCursor.setAttribute('class', 'gcursor'); gCursor.setAttribute('y1', GPLOT_TOP); gCursor.setAttribute('y2', GPLOT_BOT);
      svg.appendChild(gCursor);
    }
    gCursor.setAttribute('x1', x.toFixed(1)); gCursor.setAttribute('x2', x.toFixed(1)); gCursor.setAttribute('visibility', 'visible');
    if (!gTip) { gTip = document.createElement('div'); gTip.className = 'gtip'; card.appendChild(gTip); }
    gTip.textContent = '';
    var hd = document.createElement('div'); hd.className = 'gtip-t';
    hd.textContent = gp2(d.getHours()) + ':' + gp2(d.getMinutes()) + ':' + gp2(d.getSeconds()) + (res ? '' : '  ' + t('graph.no_data'));
    gTip.appendChild(hd);
    if (res) res.rows.forEach(function (r) {
      var ln = document.createElement('div'), sw = document.createElement('i'), v = document.createElement('b');
      sw.style.background = r[2]; v.textContent = r[1];
      ln.appendChild(sw); ln.appendChild(document.createTextNode(r[0] + ' ')); ln.appendChild(v);
      gTip.appendChild(ln);
    });
    gTip.style.display = 'block';
    var cr = card.getBoundingClientRect(), px = ev.clientX - cr.left, w = gTip.offsetWidth;
    gTip.style.left = (px + 14 + w > card.clientWidth ? Math.max(0, px - 14 - w) : px + 14) + 'px';
    gTip.style.top = Math.max(0, Math.min(40, card.clientHeight - gTip.offsetHeight - 4)) + 'px';   // stay inside the card
  }
  function bindGraphReadout() {
    var svg = document.getElementById('gstrip'); if (!svg || gReadBound) return;
    gReadBound = true;
    svg.addEventListener('pointermove', graphReadoutAt);
    svg.addEventListener('pointerdown', graphReadoutAt);
    svg.addEventListener('pointerleave', graphReadoutLeave);
    svg.addEventListener('pointercancel', graphReadoutHide);   // the browser took over to scroll
  }
  // The setpoint and target series are drawn dashed (5 4); their legend swatch shows the same dash (TASK-2037).
  function graphSeriesDashed(k) { return k === 'chSet' || k === 'roomSet' || k === 'satTarget'; }
  // Clickable legend: each series can be hidden (remembered per browser).
  var gLegendSig = '';
  function renderGraphLegend(keys, metas) {
    var lg = document.getElementById('gLegend'); if (!lg) return;
    var note = document.getElementById('gSatNote');   // TASK-3035: one live line, SAT room is not in the history
    if (note) {
      var showNote = roomDiffers();
      note.hidden = !showNote;
      note.textContent = showNote ? t('graph.sat_room_note', { temp: fmt(sat.room, 1, '°'), source: satRoomSrcName() }) : '';
    }
    var sig = keys.join('|') + '#' + Object.keys(gOff).join('|') + '#' + metas.map(function (m) { return m[1]; }).join('|');
    if (sig === gLegendSig) return;
    gLegendSig = sig; lg.textContent = '';
    keys.forEach(function (k, i) {
      var m = metas[i], sp = document.createElement('span'), sw = document.createElement('i');
      if (graphSeriesDashed(k)) { sw.style.background = 'none'; sw.style.borderTop = '2px dashed ' + m[2]; }
      else sw.style.background = m[2];
      sp.appendChild(sw); sp.appendChild(document.createTextNode(m[1]));
      sp.style.cursor = 'pointer'; sp.style.opacity = gOff[k] ? '.4' : '1'; sp.title = t('graph.legend_toggle');
      sp.addEventListener('click', function () {
        if (gOff[k]) delete gOff[k]; else gOff[k] = 1;
        try { localStorage.setItem('otgw-v2-goff', JSON.stringify(gOff)); } catch (e) { }
        renderGraph();
      });
      lg.appendChild(sp);
    });
  }

  // TASK-1267: time (X) axis. Tick step: the smallest of 1, 2, 5, 10, 15, 30 min, 1, 2, 3, 6, 12,
  // 24 h that gives the window at most 8 intervals (step chosen from the window alone, so it does
  // not flip while the graph scrolls). Ticks sit on local wall-clock multiples of the step; ticks
  // closer than a label half-width to the plot edge are skipped. Returns [{t, x, label}].
  // The candidates are real instants on a UTC grid (step, or 30 min for hour steps), so they only
  // ever increase: a DST change cannot repeat or reorder ticks. Up to 30 min the UTC grid is the
  // local grid (offsets are whole half-hours); hour steps keep the instants whose local hour fits.
  function graphTimeTicks(t0, win) {
    var steps = [60000, 120000, 300000, 600000, 900000, 1800000, 3600000, 7200000, 10800000, 21600000, 43200000, 86400000];
    var step = steps[steps.length - 1], out = [], i;
    var maxN = GTICK_SP ? Math.max(2, Math.min(8, Math.floor((C_X1 - C_X0) / GTICK_SP))) : 8;   // a narrow card gets fewer ticks so the labels never touch
    for (i = 0; i < steps.length; i++) if (win / steps[i] <= maxN) { step = steps[i]; break; }
    function p2(n) { return (n < 10 ? '0' : '') + n; }
    var grid = Math.min(step, 1800000), stepH = step / 3600000;
    for (var t = Math.ceil(t0 / grid) * grid; t <= t0 + win; t += grid) {
      if (step >= 3600000) {
        var dl = new Date(t);
        if (dl.getMinutes() !== 0 || dl.getHours() % stepH !== 0) continue;
      }
      var x = C_X0 + (t - t0) / win * (C_X1 - C_X0);
      if (x < C_X0 + 16 || x > C_X1 - GTICK_EDGE) continue;
      var d = new Date(t);
      out.push({ t: t, x: x, label: (step >= 10800000 && d.getHours() === 0 && d.getMinutes() === 0)
        ? p2(d.getDate()) + '-' + p2(d.getMonth() + 1) : p2(d.getHours()) + ':' + p2(d.getMinutes()) });
    }
    return out;
  }
  // Rebuild #gTime only when the set of tick times changes; every pass just moves the x positions.
  var gTimeSig = '';
  function renderGraphTime(t0, win) {
    var g = document.getElementById('gTime'); if (!g) return;
    var ticks = graphTimeTicks(t0, win), sig = ticks.map(function (k) { return k.t; }).join('|');
    var NS = 'http://www.w3.org/2000/svg';
    if (sig !== gTimeSig || g.childNodes.length !== ticks.length * 2) {
      gTimeSig = sig; g.textContent = '';
      ticks.forEach(function (k) {
        var ln = document.createElementNS(NS, 'line'), tx = document.createElementNS(NS, 'text');
        ln.setAttribute('y1', GPLOT_TOP); ln.setAttribute('y2', GPLOT_BOT); ln.setAttribute('stroke', '#8b949e'); ln.setAttribute('stroke-opacity', '.15');
        tx.setAttribute('class', 'axis-txt'); tx.setAttribute('y', GPLOT_BOT + GTIME_DY); tx.setAttribute('text-anchor', 'middle'); tx.textContent = k.label;
        g.appendChild(ln); g.appendChild(tx);
      });
    }
    var kids = g.childNodes;
    ticks.forEach(function (k, i) {
      var x = k.x.toFixed(1);
      kids[2 * i].setAttribute('x1', x); kids[2 * i].setAttribute('x2', x); kids[2 * i + 1].setAttribute('x', x);
    });
  }

  // ---------- Monitor > Connection map + detail (live; from /health + settings) ----------
  function st5ok(b) { return b ? 'st-ok' : 'st-down'; }
  // OT-link state with recency (ADR-155 degraded/stale): connected + fresh -> ok;
  // connected but ageing past OT_STALE_S (approaching the firmware's 30 s window) ->
  // degraded (st-warn); not connected -> down. ageS null = no recency data.
  var OT_STALE_S = 20;
  function otLinkState(connected, ageS) {
    if (!connected) return 'st-down';
    if (ageS != null && ageS >= OT_STALE_S) return 'st-warn';
    return 'st-ok';
  }
  // TASK-3732 (ADR-155 amendment 2026-12-23): on OT-Direct the thermostat link reads its own flag; the bus mode says what
  // silence means. otdMode is empty until device/info has answered.
  var otdThermConnected = false;
  function otdThermState() {
    if (otdThermConnected) return 'st-ok';
    if (otdMode === 'gateway' || otdMode === 'monitor') return 'st-down';
    if (otdMode === 'master' || otdMode === 'bypass' || otdMode === 'loopback') return 'st-off';
    return 'st-unknown';
  }
  function fetchConn() {
    if (document.hidden) return;   // TASK-1741: a hidden tab does not poll
    fetch(APIGW + 'v2/health').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || !j.health) return;
      var h = j.health;
      healthSeen = true;
      applyRestLimit(h);
      applySimBadge(h);
      applyTelBadge(h);   // TASK-2937
      applyRtel(h.remote_telemetry);   // TASK-3137: ask, card
      connRssi = (typeof h.wifirssi === 'number' && h.wifirssi !== 0) ? h.wifirssi : null;
      var iface = h.otcommandinterface || '';
      var isPic = iface === 'PIC';
      // TASK-1128: picfwtype rides this poll so a PIC reflash is noticed without
      // a page reload. Absent on a board with no PIC, which reads as not-diagnose.
      applyDiagnoseAvailability(h.picfwtype);
      // Two-link OT bus: on PIC use the independent thermostat/boiler flags. On OT-Direct the thermostat link reads
      // thermostatconnected too (TASK-3732). The boiler link needs both flags there (TASK-3915): a talking thermostat keeps
      // otgwconnected true without a boiler, and boilerconnected stays true for 30 s after the last boiler frame.
      var thermOk = (isPic || iface === 'OT-Direct') ? !!h.thermostatconnected : !!h.otgwconnected;
      if (iface === 'OT-Direct') otdThermConnected = thermOk;
      var boilerOk = isPic ? !!h.boilerconnected : !!h.otgwconnected && (iface !== 'OT-Direct' || h.boilerconnected !== false);
      // Per-link recency (age in s from /health; -1 -> null = no data, e.g. OT-Direct).
      // On PIC a connected-but-ageing link degrades to st-warn; OT-Direct stays without that step (ADR-155).
      var thermAge = (typeof h.thermostat_age_s === 'number' && h.thermostat_age_s >= 0) ? h.thermostat_age_s : null;
      var boilerAge = (typeof h.boiler_age_s === 'number' && h.boiler_age_s >= 0) ? h.boiler_age_s : null;
      CONN.therm.s = isPic ? otLinkState(thermOk, thermAge) : (iface === 'OT-Direct' ? otdThermState() : st5ok(thermOk));
      CONN.boiler.s = isPic ? otLinkState(boilerOk, boilerAge) : st5ok(boilerOk);
      CONN.therm.seen = thermAge; CONN.boiler.seen = boilerAge;
      satConfirmHintRefresh();
      // OpenTherm command interface row (PIC link vs OT-Direct)
      CONN.ot.detail = iface || 'none';
      CONN.ot.s = (iface && iface !== 'None') ? 'st-ok' : 'st-down';
      // TASK-981: command-bar prompt reflects the live interface — 'OT ›' on OT-Direct,
      // 'PIC ›' otherwise (PIC gateway, or unknown/none as a sane default; never hardcoded).
      var cmdPrompt = document.getElementById('otCmdPrompt');
      if (cmdPrompt) cmdPrompt.textContent = (iface === 'OT-Direct') ? 'OT ›' : 'PIC ›';
      // TASK-964: the OT-Direct override panel is meaningful only on OT-Direct
      // hardware (there is no direct bus to override behind a PIC gateway).
      var otdOvrEl = document.getElementById('otdOvr');
      if (otdOvrEl) {
        if (iface === 'OT-Direct') { otdOvrEl.style.display = ''; wireOtdOvrApply(); }
        else otdOvrEl.style.display = 'none';
      }
      // TASK-1223.16: the OT-Direct status panel lives next to the overrides and follows
      // the same interface test; PIC boards never request otdirect/status (it 503s there).
      var otdStEl = document.getElementById('otdStatus');
      if (otdStEl) otdStEl.style.display = (iface === 'OT-Direct') ? '' : 'none';
      // Gateway MODE. otgwmode is PIC-only; on OT-Direct reuse the last known OT-Direct
      // mode (device/info otdmode at startup, then otdirect/status) so the chip does not
      // fall back to n/a on every health poll (TASK-1223.16, gap audit row 14).
      if (h.otgwmode === undefined) { CONN.mode.value = isPic ? 'detecting' : ((iface === 'OT-Direct' && otdMode) ? otdMode : 'n/a'); }
      else { var m = ('' + h.otgwmode).toLowerCase(); CONN.mode.value = (m === 'on') ? 'gateway' : (m === 'off') ? 'monitor' : m; }
      // Wi-Fi health from RSSI
      CONN.wifi.detail = (h.networkmode || '') + (connRssi !== null ? ' · ' + connRssi + ' dBm' : '');
      CONN.wifi.s = h.networkmode ? (connRssi !== null && connRssi < -72 ? 'st-warn' : 'st-ok') : 'st-down';
      // MQTT five-state: connected -> ok; otherwise off when disabled in settings,
      // down when enabled-but-unreachable, unknown when the enabled-state has not
      // loaded yet (setData is empty until Settings is opened — never show a red
      // fault for a not-yet-known integration on the first Home render).
      var mqttKnown = Object.prototype.hasOwnProperty.call(setData, 'mqttenable');
      var mqttEnabled = !mqttKnown || ('' + setData.mqttenable.value) === 'true';
      CONN.mqtt.s = h.mqttconnected ? 'st-ok' : (!mqttKnown ? 'st-unknown' : (mqttEnabled ? 'st-down' : 'st-off'));
      // NTP from ntpenable
      var ntpEnabled = (h.ntpenable === undefined) ? true : !!h.ntpenable;
      CONN.ntp.s = !ntpEnabled ? 'st-off' : 'st-ok';
      (i18nAgain.conn = function () {   // the texts of this answer in one place, so a language change makes them again
        CONN.ot.name = isPic ? t('graph.conn_pic_link') : (iface === 'OT-Direct' ? 'OT-Direct' : t('graph.conn_ot_interface'));
        CONN.mqtt.detail = h.mqttconnected ? t('graph.conn_connected') : (!mqttKnown ? t('graph.conn_checking') : (mqttEnabled ? t('graph.conn_not_connected') : t('graph.conn_disabled_in_settings')));
        CONN.ntp.detail = ntpEnabled ? t('graph.conn_time_syncing') : t('graph.conn_disabled');
      })();
      // Live link (WS) + REST API — this browser session
      setLiveLink();
      CONN.api.s = 'st-ok';
      renderConnMap(); renderConnStrip(); renderConnDetail();
      scheduleRender();   // TASK-2959 F4: the Home status line reads the boiler link
      renderHdrNet();   // TASK-983: refresh Wi-Fi bars + dBm tooltip from the live RSSI
      // TASK-984: refresh the injected-override count/list (source by interface); TASK-1223.16:
      // on OT-Direct the status read follows. TASK-1747: one request at a time, so one tab never
      // fills the device's 2-request REST cap on its own. The SIMULATION badge comes from this
      // health answer (applySimBadge, TASK-1915).
      var chain = fetchOverrides(iface);
      if (iface === 'OT-Direct') chain = chain.then(fetchOtdStatus);
    }).catch(function () { });
  }
  // ---------- Monitor > Connection > OT-Direct status (TASK-1223.16) ----------
  // /api/v2/otdirect/status (restAPI.ino sendOTDirectStatus). Same rows as the
  // former classic UI's OT-Direct panel (commit 3aa1ef927). Called only on OT-Direct boards,
  // on the fetchConn cadence (15 s) and when Monitor > Connection opens.
  var otdMode = '', otdTherm = null;   // otdTherm: the flag the firmware decides the mode with (otdirect/status), not otdThermConnected; null = no answer yet
  function setOtdMode(m, therm) {
    if (!m) return;
    m = ('' + m).toLowerCase();
    if (therm === undefined) therm = otdTherm;   // device/info gives only the mode
    var changed = m !== otdMode || therm !== otdTherm;
    otdMode = m; otdTherm = therm;
    if (changed) otdRunningRefresh();
    if (CONN.ot.detail === 'OT-Direct' || CONN.mode.value === 'n/a') {
      CONN.mode.value = otdMode;
      if (CONN.ot.detail === 'OT-Direct') { CONN.therm.s = otdThermState(); satConfirmHintRefresh(); }
      renderConnMap(); renderConnStrip();
    }
  }
  // TASK-1702: the bus can run another mode than the stored one, because the boot auto-detect
  // switches to Master in RAM only when it sees no thermostat (TASK-1694). The OT-Direct mode
  // row then says what runs now, and saving the selected mode applies it (the firmware applies
  // every OTDmode write live), also when the selection equals the stored value.
  function otdModeName(v) {
    var o = (ENUM_OPTS.otdmode || []).filter(function (p) { return ('' + p[0]) === ('' + v); })[0];
    return o ? ('' + o[1]).toLowerCase() : '';
  }
  function otdRunningDiffers(v) {
    var want = otdModeName(v);
    return !!otdMode && want !== '' && want !== otdMode;
  }
  // TASK-1728 (ADR-376 point 9): master mode chosen while a thermostat is connected is stored, and gateway mode keeps running.
  // A switch does nothing then, so none is offered. With OTDenableslave off master mode does not listen to the thermostat and starts.
  function otdSlaveOn() { return !setData.otdenableslave || /^(true|1)$/.test(curVal('otdenableslave')); }
  function otdMasterWaits(v) { return otdMode === 'gateway' && otdTherm === true && otdModeName(v) === 'master' && otdSlaveOn(); }
  function otdCanSwitch(v) { return otdRunningDiffers(v) && !otdMasterWaits(v); }
  // The firmware judges a mode by the OTDenableslave it has at that moment: the mode is handled last.
  function otdModeLast(keys) { return keys.filter(function (k) { return k !== 'otdmode'; }).concat(keys.indexOf('otdmode') >= 0 ? ['otdmode'] : []); }
  function otdRunningNote(lbl, row) {
    var cv = '' + curVal('otdmode');
    if (!otdRunningDiffers(cv)) return;
    var hs = document.createElement('span'); hs.className = 'shint'; hs.setAttribute('data-otdrun', otdMasterWaits(cv) ? 'waits' : '');
    var waits = otdMasterWaits(cv), back = otdMode === 'gateway' && otdModeName(cv) === 'master' && otdSlaveOn();
    hs.textContent = t(waits ? 'graph.otd_master_waits' : back && otdTherm === false ? 'graph.otd_master_later'
      : otdMode === 'master' ? 'graph.otd_running_master' : 'graph.otd_running_now',
      { mode: otdMode.charAt(0).toUpperCase() + otdMode.slice(1) }) + ' ';
    if (waits) hs.textContent += t('graph.otd_master_waits_how', { setting: labelFor('otdenableslave') });
    if (waits || (back && otdTherm === null)) { lbl.appendChild(hs); return; }   // null: not known yet whether a switch works
    var b = document.createElement('button'); b.type = 'button'; b.className = 'tbtn';
    b.textContent = t('graph.otd_switch_to', { mode: otdModeName(cv) });
    b.addEventListener('click', function () { markDirty('otdmode', cv, row); });
    hs.appendChild(b);
    lbl.appendChild(hs);
  }
  // TASK-3778: the running mode changed while the settings page is open. Only the note is replaced, so the row keeps its focus
  // and a choice that is not saved yet. The "Switch to" mark goes when the bus runs the stored mode by itself.
  function otdRunningRefresh() {
    if (!setData.otdmode) return;
    var row = document.querySelector('#setCols .srow[data-key="otdmode"]');
    if (fieldDirty('otdmode') && setDirty.otdmode === '' + setData.otdmode.value) markDirty('otdmode', setDirty.otdmode, row);
    if (!row) return;
    var old = row.querySelector('[data-otdrun]');
    if (old) old.remove();
    otdRunningNote(row.querySelector('.slbl'), row);
  }
  // TASK-3333: a 503 (a request that starts next to a running one, ADR-300) is retried like device/info and sensors/labels.
  function fetchOtdStatus() {
    return fetchWithRetry(APIGW + 'v2/otdirect/status').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var s = j && j.otdirect_status; if (!s) return;
      setOtdMode(s.mode, s.thermostat_connected === undefined ? undefined : !!s.thermostat_connected);
      renderOtdStatus(s);
    }).catch(function () { });
  }
  function renderOtdStatus(s) {
    var host = document.getElementById('otdStatusRows'); if (!host) return;
    i18nAgain.otdStatus = function () { renderOtdStatus(s); };
    function onoff(b, yes, no) { return (b ? '● ' : '○ ') + (b ? yes : no); }
    var rows = [
      [t('graph.otd_row_mode'), (s.mode || '—').toUpperCase(), null],
      [t('graph.otd_row_ot_bus'), onoff(s.ot_online, t('graph.otd_online'), t('graph.otd_offline')), s.ot_online],
      [t('graph.otd_row_thermostat'), onoff(s.thermostat_connected, t('graph.otd_connected'), t('graph.otd_none')), s.thermostat_connected],
      [t('graph.otd_row_boiler'), onoff(s.boiler, t('graph.otd_active'), t('graph.otd_idle')), s.boiler],
      [t('graph.otd_row_stepup'), onoff(s.stepup, t('graph.otd_on'), t('graph.otd_off')), s.stepup],
      [t('graph.otd_row_schedule'), (s.schedule_active || 0) + ' / ' + (s.schedule_total || 0) + (s.schedule_disabled ? ' ' + t('graph.otd_schedule_disabled', { n: s.schedule_disabled }) : ''), null],
      [t('graph.otd_row_overrides'), '' + (s.overrides_active || 0), null]
    ];
    host.textContent = '';
    rows.forEach(function (r) {
      var row = document.createElement('div'); row.className = 'devinforow';
      var c1 = document.createElement('div'); c1.className = 'devinfocolumn1'; c1.textContent = r[0];
      var c2 = document.createElement('div'); c2.className = 'devinfocolumn2'; c2.textContent = r[1];
      if (r[2] === true) c2.classList.add('vbool-on');
      row.appendChild(c1); row.appendChild(c2); host.appendChild(row);
    });
  }
  // ---------- Monitor > Connection > OT-Direct manual overrides (TASK-964) ----------
  function otdHex(v) { return '0x' + ('0000' + ((v >>> 0)).toString(16)).slice(-4).toUpperCase(); }
  function fetchOtdOvr() {
    fetchWithRetry(APIGW + 'v2/otdirect/overrides', undefined, 2).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j && j.overrides) renderOtdOvr(j.overrides); }).catch(function () { });
  }
  function otdOvrRow(label, msgid, valueTxt, clearAction) {
    var row = document.createElement('div'); row.className = 'ble-row';
    var nm = document.createElement('div'); nm.className = 'ble-nm';
    nm.appendChild(document.createTextNode(label + ' · MsgID ' + msgid));
    if (valueTxt) { var v = document.createElement('span'); v.className = 'ble-mac'; v.textContent = valueTxt; nm.appendChild(v); }
    row.appendChild(nm);
    if (clearAction) {
      // clearAction: an overrides action ('cr', 'cm', 'ki') or a function (TASK-1681 write rows).
      var ctr = document.createElement('div'); ctr.className = 'ble-ctrls';
      var btn = document.createElement('button'); btn.className = 'tbtn'; btn.textContent = t('graph.otd_clear');
      btn.addEventListener('click', typeof clearAction === 'function' ? clearAction : function () { otdOvrPost(clearAction, msgid); });
      ctr.appendChild(btn); row.appendChild(ctr);
    }
    return row;
  }
  // TASK-1681: a write override is a value the gateway itself writes to the boiler, set by a
  // command. Each row names that command; Clear sends the firmware's own clear command for it.
  // sat: the firmware refuses this command from other channels while SAT is enabled (TASK-1695, TASK-3781),
  // so a Clear would only be refused; the row says so instead (GET overrides: sat_owns).
  // The table holds the ids of otOverrides[] in OTDirect.ino; no other id can be a write override.
  var OTD_WRITE_CMD = {
    1: { cmd: 'CS', what: 'graph.otd_what_cs', clear: 'CS=0', sat: true },
    // TASK-1958: CL=0 holds a cooling level of 0 (PIC SetCoolLevel, gateway.asm 6.8:4454-4464; OT-Direct the same);
    // only a value that is not a number clears 7, answered "CL: -". CC= has no clear of its own.
    7: { cmd: 'CC/CL', what: 'graph.otd_what_cooling', clear: 'CL=-', sat: true },
    8: { cmd: 'C2', what: 'graph.otd_what_ch2', clear: 'C2=0', sat: true },
    14: { cmd: 'MM', what: 'graph.otd_what_mm', clear: 'MM=T', sat: true },   // a non-numeric MM= clears
    // 16 is set by BS= and the MQTT room_setpoint route (TT=/TC= only in master mode); BS=0 clears it whatever set it.
    16: { cmd: 'BS or MQTT', cmdKey: 'graph.otd_cmd_bs_or_mqtt', what: 'graph.otd_what_room_setpoint', clear: 'BS=0', sat: true },
    56: { cmd: 'SW', what: 'graph.otd_what_dhw', clear: 'SW=0' },
    57: { cmd: 'SH', what: 'graph.otd_what_max_ch', clear: 'SH=0', sat: true }
  };
  function otdOvrReason(row, text) {
    var r = document.createElement('div'); r.style.color = 'var(--muted)'; r.textContent = text;
    row.firstChild.appendChild(r);
  }
  // The command is only queued (202); the loop applies it later, so the list is read twice.
  function otdOvrSendCmd(cmd) {
    fetch(APIGW + 'v2/otgw/commands', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command: cmd }) }).then(function (r) {
      if (!r.ok) bleToast(t('graph.otd_cmd_refused', { cmd: cmd, status: r.status }), true);
      setTimeout(fetchOtdOvr, 400); setTimeout(fetchOtdOvr, 2000);
    }).catch(function () { bleToast(t('graph.otd_cmd_failed', { cmd: cmd }), true); });
  }
  function otdWriteRow(e, satOwns) {
    var c = OTD_WRITE_CMD[e.msgid];
    var satBlocked = c && c.sat && satOwns;
    var row = otdOvrRow(c ? (c.cmdKey ? t(c.cmdKey) : c.cmd) + ' · ' + t(c.what) : t('graph.otd_write'), e.msgid, otdHex(e.value),
      (c && c.clear && !satBlocked) ? function () { otdOvrSendCmd(c.clear); } : null);
    if (satBlocked) otdOvrReason(row, t('graph.otd_sat_controls'));
    return row;
  }
  // TASK-1749: in gateway mode TT=/TC= are answer state (ADR-223), not a write slot; the firmware
  // reports them as overrides.remote. Clear sends TT=0; the firmware refuses TT/TC while SAT is enabled.
  function otdRemoteRow(r, satOwns) {
    var tc = r.mode === 'constant';
    var row = otdOvrRow(t('graph.otd_remote_row', { cmd: tc ? 'TC=' : 'TT=', mode: t(tc ? 'graph.otd_mode_constant' : 'graph.otd_mode_temporary') }), 9,
      (typeof r.value === 'number') ? r.value + ' °C' : '',
      satOwns ? null : function () { otdOvrSendCmd('TT=0'); });
    otdOvrReason(row, satOwns ? t('graph.otd_sat_controls')
      : (!r.msgid9_answered ? t('graph.otd_remote_waiting')
        : (r.accepted ? t('graph.otd_remote_accepted') : t('graph.otd_remote_offered'))));
    return row;
  }
  function renderOtdOvr(ov) {
    var el = document.getElementById('otdOvrList'); if (!el) return;
    i18nAgain.otdOvr = function () { renderOtdOvr(ov); };
    el.textContent = ''; var any = false;
    if (ov.remote) { any = true; el.appendChild(otdRemoteRow(ov.remote, ov.sat_owns === true)); }
    (ov.write || []).forEach(function (e) { any = true; el.appendChild(otdWriteRow(e, ov.sat_owns === true)); });
    (ov.response || []).forEach(function (e) { any = true; el.appendChild(otdOvrRow('SR', e.msgid, otdHex(e.value), 'cr')); });
    (ov.modify || []).forEach(function (e) { any = true; el.appendChild(otdOvrRow('RM', e.msgid, otdHex(e.value), 'cm')); });
    (ov.unknown || []).forEach(function (id) { any = true; el.appendChild(otdOvrRow('UI', (id && id.msgid !== undefined) ? id.msgid : id, '', 'ki')); });
    if (!any) { var e = document.createElement('div'); e.className = 'ble-row'; e.style.color = 'var(--muted)'; e.textContent = t('graph.otd_no_overrides'); el.appendChild(e); }
  }
  function otdOvrPost(action, msgid, value) {
    var url = APIGW + 'v2/otdirect/overrides?action=' + action + '&msgid=' + encodeURIComponent(msgid);
    if ((action === 'sr' || action === 'rm') && value) url += '&value=' + encodeURIComponent(value);
    fetch(url, { method: 'POST', mode: 'cors' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j && j.overrides) renderOtdOvr(j.overrides); else fetchOtdOvr(); }).catch(function () { });
  }
  function wireOtdOvrApply() {
    var btn = document.getElementById('otdOvrApply'); if (!btn || btn._wired) return; btn._wired = true;
    var sel = document.getElementById('otdOvrAction'), vi = document.getElementById('otdOvrValue');
    // Hex value only applies to the "set" actions (SR/RM); hide it for the rest.
    if (sel && vi) { var upd = function () { vi.style.display = (sel.value === 'sr' || sel.value === 'rm') ? '' : 'none'; }; sel.addEventListener('change', upd); upd(); }
    btn.addEventListener('click', function () {
      var a = sel ? sel.value : '', mi = document.getElementById('otdOvrMsgid');
      var m = mi ? mi.value : '';
      if (!a || m === '' || m == null) return;
      otdOvrPost(a, m, vi ? vi.value : '');
      if (mi) mi.value = ''; if (vi) vi.value = '';
    });
  }
  function connRecency(c) {
    if (c.s === 'st-off') return t(c === CONN.therm ? 'graph.conn_therm_absent' : 'graph.conn_disabled');   // TASK-3732: no thermostat, nothing switched off
    if (c.s === 'st-down') return t('graph.conn_no_link');
    if (c.seen != null) return t('graph.conn_seen_ago', { s: c.seen });
    return '';
  }
  function setLink(id, flowId, state) {
    var lk = document.getElementById(id);
    if (lk) lk.setAttribute('class', 'cn-link lk-' + state.replace('st-', ''));
    var fl = document.getElementById(flowId);
    if (fl) fl.classList.toggle('on', state === 'st-ok' || state === 'st-warn');
  }
  // Colour the SVG state dots directly (the .cn-statedot CSS has no fill rule, so
  // a class alone would leave them uncoloured — set fill from the state palette).
  function setDot(id, state) { var d = document.getElementById(id); if (d) d.setAttribute('fill', STV[state] || STV['st-unknown']); }
  function renderConnMap() {
    setLink('lk-therm', 'fl-therm', CONN.therm.s); setDot('dot-therm', CONN.therm.s);
    setLink('lk-boiler', 'fl-boiler', CONN.boiler.s); setDot('dot-boiler', CONN.boiler.s);
    setLink('lk-wifi', 'fl-wifi', CONN.wifi.s); setDot('dot-wifi', CONN.wifi.s);
    setLink('lk-mqtt', 'fl-mqtt', CONN.mqtt.s); setDot('dot-mqtt', CONN.mqtt.s);
    setLink('lk-ws', 'fl-ws', CONN.ws.s); setDot('dot-ws', CONN.ws.s);
    setDot('dot-pic', CONN.ot.s);
    function roleSub(role, c) { var r = connRecency(c); return r ? t('graph.conn_role_recency', { role: role, recency: r }) : role; }
    var ts2 = document.getElementById('cnThermSub'); if (ts2) ts2.textContent = roleSub(t('graph.conn_role_master'), CONN.therm);
    var bs = document.getElementById('cnBoilerSub'); if (bs) bs.textContent = roleSub(t('graph.conn_role_slave'), CONN.boiler);
    var ps = document.getElementById('cnPicSub'); if (ps) ps.textContent = CONN.ot.name;
    var wf = document.getElementById('cnWifiSub'); if (wf) wf.textContent = connRssi !== null ? connRssi + ' dBm' : (CONN.wifi.detail || '—');
    var md = document.getElementById('cnModeTxt');
    if (md) md.textContent = CONN.mode.value === 'gateway' ? t('graph.conn_mode_gateway') : CONN.mode.value === 'monitor' ? t('graph.conn_mode_monitor') : CONN.mode.value === 'n/a' ? t('graph.conn_mode_no_pic') : t('graph.conn_mode_other', { mode: (CONN.mode.value || '?').toUpperCase() });
    // TASK-1223.16: any known mode (incl. the OT-Direct bypass/master/loopback) gets the accent.
    var mv2 = CONN.mode.value;
    var dm = document.getElementById('dot-mode'); if (dm) dm.setAttribute('fill', (mv2 && mv2 !== 'n/a' && mv2 !== 'detecting') ? STV['st-mode'] : STV['st-unknown']);
    updateCnOvr();   // TASK-984: refresh the on-bus override badge from the cached rows
    renderConnDetail();
  }

  // ---------- Override-injection visibility (TASK-984) ----------
  // The gateway can put its own values on the OT bus (ADR-118, ADR-438: the list always holds the value of the gateway) or, on
  // OT-Direct hardware, the user's stored responses and overrides. Home labels the tile, the connection map and Home show the
  // number, and a floating read-only panel and Statistics list them. Polled on the fetchConn cadence, no timer of its own.
  // TASK-3976: ovrView() is the only place that decides what counts as an override.
  var ovrRows = [], ovrIface = null, ovrKnown = false;   // rows as fetched: { id, name, side, value, raw, age, at }; ovrKnown: the gateway gave a list since the page opened
  // Older than this is "last seen", not active. Measured in 444 captures: a thermostat repeats MsgID 27 every 88 s (median) and at
  // most every 139 s. One read missed plus the 15 s poll makes 293 s; a shorter limit lets the label flicker. The firmware drops a row at 600 s.
  var OVR_ACTIVE_S = 300;
  // MsgID -> the value on Home (field of model) that it overrides. 9 = the remote override of the room setpoint, 16 = the room setpoint.
  var OVR_HOME = { 1: 'chSet', 9: 'roomSet', 16: 'roomSet', 17: 'mod', 18: 'pressure', 24: 'room', 25: 'flow', 26: 'dhw', 27: 'outside', 28: 'ret' };
  var OVR_ZERO_IS_NONE = [9, 39, 99, 100];   // 0 on these means that no override is active
  function normPicOvr(j, at) {
    var rows = (j && Array.isArray(j.overrides)) ? j.overrides : [];
    return rows.map(function (r) {
      var name = (r.friendly && r.friendly.length) ? r.friendly : (r.label || ('MsgID ' + r.id));
      return { id: r.id, name: name, side: r.kind === 'answer' ? 'answer' : 'substituted', value: typeof r.value === 'number' ? r.value : null, raw: '', age: r.age_s, at: at };
    });
  }
  function normOtdOvr(j, at) {
    var ov = (j && j.overrides) ? j.overrides : {};
    var out = [];
    function push(arr, side, label) {
      (arr || []).forEach(function (e) {
        var id = parseInt((e && e.msgid !== undefined) ? e.msgid : e, 10), has = !!e && typeof e.value === 'number';
        // the list gives the 16 data bits: a number only for a message that is f8.8 for certain, else the hex value
        out.push({ id: id, name: label, side: side, value: has && OTMSG[id] && OTMSG[id].type === 'f8.8' ? f88(e.value) : null, raw: has ? otdHex(e.value) : '', at: at });
      });
    }
    if (ov.remote) {
      var rcmd = (ov.remote.mode === 'constant') ? 'TC=' : 'TT=';
      out.push({ id: 9, name: function () { return t('settings.ovr_remote', { cmd: rcmd }); }, side: 'answer', value: ov.remote.value, raw: '', at: at });
    }
    push(ov.write, 'substituted', function () { return t('settings.ovr_write'); }); push(ov.response, 'answer', function () { return t('settings.ovr_stored_response'); });
    push(ov.modify, 'answer', function () { return t('settings.ovr_response_modifier'); }); push(ov.unknown, null, function () { return t('settings.ovr_unknown_id'); });
    return out;
  }
  // The rows that count, with their age now (null: OT-Direct gives none, such a row is active as long as it is listed), the tile on
  // Home and whether they are active. While SAT controls the boiler MsgID 1 is the work of SAT itself, so no label on Home.
  // side null: an id that the gateway reports as unknown, no value is replaced.
  function ovrView(rows, now, satOwns) {
    return rows.filter(function (r) { return !(r.value === 0 && OVR_ZERO_IS_NONE.indexOf(r.id) >= 0); }).map(function (r) {
      var age = typeof r.age === 'number' ? r.age + Math.max(0, now - r.at) / 1000 : null;
      return { id: r.id, name: r.name, side: r.side, value: r.value, raw: r.raw, age: age, active: age === null || age < OVR_ACTIVE_S,
        field: (r.side && !(satOwns && r.id === 1) && OVR_HOME[r.id]) || null };
    });
  }
  // One row per tile: active before old, then MsgID 9 (what the user asked for) before 16.
  function ovrHome(list) {
    var out = {};
    list.forEach(function (o) {
      var p = o.field && out[o.field];
      if (o.field && (!p || (o.active && !p.active) || (o.active === p.active && o.id === 9))) out[o.field] = o;
    });
    return out;
  }
  function ovrNow() { return ovrView(ovrRows, Date.now(), sat.owns === true); }
  function ovrCount(list) { return list.filter(function (o) { return o.active && o.side; }).length; }
  function fetchOverrides(iface) {
    // On OT-Direct the gateway overrides endpoint is meaningless (no PIC); read the
    // OT-Direct store instead. Both normalize into ovrRows. An error answer says nothing about the overrides,
    // so it keeps the rows shown: the busy 503 of the REST in-flight cap (TASK-1747) and every other one (TASK-4006). TASK-2914: on a starved heap the
    // device answers busy by closing the connection without a response (TASK-2910), so a failed request is
    // tried once more after 400 ms and, if it fails again, also keeps the rows; the next poll decides.
    // Returns the (never-rejecting) promise so callers can chain behind it.
    var otd = (iface === 'OT-Direct');
    var url = APIGW + (otd ? 'v2/otdirect/overrides' : 'v2/otgw/overrides');
    ovrIface = iface;
    function apply() { updateCnOvr(); scheduleRender(); if (isMonitorVisible('mstats')) renderStatsOvr(); var p = document.getElementById('ovrPanel'); if (p && p.classList.contains('show')) { renderOvrPanel(); ovrKeepPlace(p); } }
    return fetchWithRetry(url, undefined, 2).then(function (r) { return r.ok ? r.json() : undefined; })
      .then(function (j) { if (j === undefined) return; ovrKnown = true; ovrRows = otd ? normOtdOvr(j, Date.now()) : normPicOvr(j, Date.now()); apply(); })
      .catch(function () { });
  }
  // On-bus badge in the connection-map SVG (#cnOvr sits on the y=180 shared bus segment).
  function updateCnOvr() {
    var g = document.getElementById('cnOvr'); if (!g) return;
    var list = ovrNow(), n = ovrCount(list), old = !n && list.some(function (o) { return !o.active; });
    g.style.display = n || old ? '' : 'none';
    var tx = document.getElementById('cnOvrTxt');
    if (tx) { tx.textContent = old ? t('home.ovr_badge_old') : n + ' ' + t('h_home.ovr_badge_suffix', { count: n }); capSvgText(tx, 86); }   // the box is 96 wide
  }
  // One row in plain words, for the panel and Statistics: who sees which value, and when it was last seen.
  // TASK-4014: the gateway sends its names in English, so a value that a command can override has its name of Monitor > Values here (25: the name of its tile).
  // Any other id can only come from an SR= answer; it keeps the name of the gateway.
  var OVR_TEXT = { 1: 'controlsetpoint', 7: 'graph.otd_what_cooling', 8: 'graph.otd_what_ch2', 9: 'remoteroomsetpoint', 14: 'maxrelmodlvl', 16: 'roomsetpoint', 17: 'relmodlvl',
    18: 'chwaterpressure', 24: 'roomtemperature', 25: 'home.chip_flow', 26: 'dhwtemperature', 27: 'outsidetemperature', 28: 'returnwatertemperature', 56: 'dhwsetpoint', 57: 'maxchwatersetpoint' };
  function ovrName(o) {
    var k = OVR_TEXT[o.id], s;
    if (typeof o.name === 'function') return o.name();
    if (!k) return o.name;
    s = k.indexOf('.') < 0 ? valDisplayName(k) : t(k);
    return s.charAt(0).toLocaleUpperCase() + s.slice(1);   // the graph texts are written for the middle of a line
  }
  function ovrMeta(o) {
    var v = o.value !== null ? ovrFmt(o.id, o.value) : o.raw, parts = [];
    if (o.side && v) parts.push(!o.active ? v : t(o.side === 'answer' ? 'settings.ovr_sees' : 'settings.ovr_gets', { value: v }));   // an old one: who sees it now is not known
    var own = o.field && ovrOwnText(o.field, o); if (own) parts.push(own);   // the only place for it on a phone
    if (o.age !== null) parts.push(o.age < 120 ? t('graph.conn_seen_ago', { s: Math.round(o.age) }) : t('tools.pwm_ph_ago', { min: Math.round(o.age / 60) }));
    return parts.join(' · ');
  }
  // Floating read-only detail panel. There is no Clear here: the list does not say which command set the override.
  function renderOvrPanel() {
    var p = document.getElementById('ovrPanel'); if (!p) return;
    p.textContent = '';
    function add(tag, cls, text, to) { var e = document.createElement(tag); if (cls) e.className = cls; e.textContent = text; (to || p).appendChild(e); return e; }
    add('h3', '', t('settings.ovr_title')).id = 'ovrPanelT';
    add('p', 'sub', t('settings.ovr_sub'));
    var list = ovrNow(), live = list.filter(function (o) { return o.active; }), old = list.filter(function (o) { return !o.active; });
    function rows(l) {
      l.forEach(function (o) {
        var it = add('div', 'ovr-item', ''), meta = ovrMeta(o);
        add('div', 'r1', ovrName(o), it);
        add('div', 'r2', 'MsgID ' + o.id + (meta ? ' · ' + meta : ''), it);
      });
    }
    if (!live.length) add('div', 'ovr-item ovr-none', t('settings.ovr_none'));
    rows(live);
    if (old.length) { add('h4', '', t('settings.ovr_last_seen')); rows(old); }
  }
  var ovrOpener = null;   // the badge or label that opened the panel gets the focus back
  function ovrFocusTarget() {
    var l = [ovrOpener, document.getElementById(activeDesign() + 'OvrBadge')];
    for (var i = 0; i < l.length; i++) if (l[i] && l[i].isConnected && l[i].tabIndex >= 0 && l[i].getClientRects().length) return l[i];
    return null;
  }
  // TASK-3992: the panel opens under what opened it and scrolls along with the page. It never covers the value that it is about, so it
  // stays clear of an anchor: the opener itself, the card around it, or on the System view the label together with its value.
  // Below when it fits there, else above when it fits there, else below: the page then gets longer.
  function ovrPlace(a, left, w, h, vw, vh) {
    var above = h > vh - 8 - (a.bottom + 6) && h <= a.top - 6 - 8;
    return { above: above, top: above ? a.top - 6 - h : a.bottom + 6, left: Math.max(8, Math.min(left, vw - 8 - w)) };
  }
  var OVR_SCHEM = { outside: 'aOut', flow: 'aFlow', ret: 'aRet', dhw: 'aDhw', room: 'aRoom', roomSet: 'aRoomSet', mod: 'aModBig', pressure: 'aPress' };
  function ovrAnchor(op) {
    var card = op.closest('.mc-cell,.stat,.hero'), host = op.closest('.schem-ovr [data-ovr]'), els = [card || op];
    if (host) {
      var v = document.getElementById(OVR_SCHEM[host.getAttribute('data-ovr')]);
      els = [host]; if (v) els.push(v.parentNode.querySelector('rect') && v.classList.contains('chip-txt') ? v.parentNode : v);
    }
    var r = els.map(function (e) { return e.getBoundingClientRect(); });
    return { top: Math.min.apply(null, r.map(function (q) { return q.top; })), bottom: Math.max.apply(null, r.map(function (q) { return q.bottom; })) };
  }
  var ovrFoot = null;   // the panel is above its anchor: its bottom edge on the page, which stays when a row is added
  function placeOvrPanel(p) {
    var op = ovrOpener, de = document.documentElement; if (!op || !op.isConnected || !op.getClientRects().length) return;   // the label is gone: the panel stays where it was
    p.style.left = p.style.top = '0px';   // measured at 0: near the right edge the box would shrink
    var w = p.offsetWidth, h = p.offsetHeight, at = ovrPlace(ovrAnchor(op), op.getBoundingClientRect().left, w, h, de.clientWidth, de.clientHeight);
    p.style.left = at.left + window.scrollX + 'px'; p.style.top = at.top + window.scrollY + 'px';
    ovrFoot = at.above ? at.top + window.scrollY + h : null;
  }
  function ovrKeepPlace(p) { if (ovrFoot !== null) p.style.top = Math.max(0, ovrFoot - p.offsetHeight) + 'px'; }
  function closeOvrPanel() {
    var p = document.getElementById('ovrPanel');
    p.classList.remove('show'); if (ovrOpener) ovrOpener.setAttribute('aria-expanded', 'false');
  }
  function toggleOvrPanel(opener) {
    var p = document.getElementById('ovrPanel'); if (!p) return;
    var open = p.classList.contains('show'), same = ovrOpener === opener;
    if (open) closeOvrPanel();
    ovrOpener = opener;
    if (open && same) return;
    renderOvrPanel(); p.classList.add('show'); opener.setAttribute('aria-expanded', 'true');
    placeOvrPanel(p);
    p.focus({ preventScroll: true });
    if (ovrFoot === null) p.scrollIntoView({ block: 'nearest' });
  }

  // ---------- Settings (built from GET /api/v2/settings) ----------
  // Curated catalog (the mockup's SET_CATS, re-keyed to the LOWERCASE REST names
  // that GET /api/v2/settings actually emits — the mockup used the mixed-case
  // persisted spellings, which never bind by === against the GET keys). Rows show
  // human-readable labels + hints grouped into categories. Any exposed key NOT in
  // the catalog is still shown (categorised by prefix, label humanised) so nothing
  // the firmware exposes ever disappears from the page.
  // Display helpers: the catalog below keeps its English text as the fallback; the keys
  // settings.cat.*, settings.group.*, settings.label.* and settings.hint.* carry the translations.
  function setT(key, fb) { return i18nString(key) !== undefined ? t(key) : fb; }
  function gSlug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, ''); }
  function groupT(s) { return s ? setT('settings.group.' + gSlug(s), s) : s; }
  function catTitle(c) { return setT('settings.cat.' + c.id + '.title', c.title); }
  // TASK-2960 (spec T5 2): the rail uses a shorter title for three long categories; the category header keeps the full one
  function catShort(c) { return setT('settings.cat.' + c.id + '.short', catTitle(c)); }
  function catDesc(c) { return (powerCut && c.id === 'network') ? t('settings.cat.network.desc_powercut') : setT('settings.cat.' + c.id + '.desc', c.desc); }
  // Pure unit hints stay as they are; a longer hint is keyed by its text, or by the setting when long.
  var HINT_UNIT_RE = /^(°C|°|%|W|kW|bar|ms|m³\/h|°C\/min|bar\/hr|0–23)$/;
  function hintKey(k, h) { return 'settings.hint.' + (h.length <= 30 ? gSlug(h) : k); }
  var SET_CATS = [
    { id: 'system',   title: 'System',                 icon: '🖥', reboot: false, desc: 'Device identity and access.' },
    { id: 'network',  title: 'Network',                icon: '📶', reboot: true,  desc: 'Wi-Fi / Ethernet addressing. Changes apply after a reboot.' },
    { id: 'mqtt',     title: 'MQTT',                   icon: '📨', reboot: false, desc: 'Broker connection and Home Assistant publishing.' },
    { id: 'ntp',      title: 'Time / NTP',             icon: '🕐', reboot: false, desc: 'Clock synchronisation.' },
    { id: 'otgw',     title: 'OpenTherm Gateway',      icon: '🔥', reboot: false, desc: 'Commands sent to the PIC at boot.' },
    { id: 'otd',      title: 'OT-Direct',              icon: '🎚', reboot: false, desc: 'Direct OpenTherm control (hardware without a PIC). Not available on this board: PIC firmware updates and Bluetooth sensors.' },
    { id: 'sensors',  title: 'Sensors',                icon: '🌡', reboot: false, desc: '1-Wire / GPIO temperature sensors and the BLE roster.' },
    { id: 'outputs',  title: 'GPIO Outputs',           icon: '🔌', reboot: false, desc: 'Drive a GPIO from OT state.' },
    { id: 's0',       title: 'S0 Pulse Counter',       icon: '⚡', reboot: false, desc: 'Energy pulse counting.' },
    { id: 'webhook',  title: 'Webhook',                icon: '🪝', reboot: false, desc: 'HTTP callbacks on OT state.' },
    { id: 'behavior', title: 'Behavior',               icon: '🔧', reboot: false, desc: 'LED, theme and restart behaviour.' },
    { id: 'sat',      title: 'SAT: Smart Thermostat', icon: '🧠', reboot: false, desc: 'Smart Autotune Thermostat.' }
  ];
  // lowercase REST key -> { cat, sub?, label, hint?, help? }. Reboot is per-category.
  // hint = short unit line under the label. help = optional longer text that wins over
  // settings-help.json (TASK-1281); the JSON holds the text of every curated key.
  var SET_META = {
    hostname:        { cat: 'system', label: 'Hostname', hint: 'mDNS name on your network' },
    ssid:            { cat: 'system', label: 'Wi-Fi network', hint: 'Connected SSID (read-only)' },
    httppasswd:      { cat: 'system', label: 'Admin password', hint: 'Protects Settings / Advanced' },
    boardmode:       { cat: 'system', label: 'Hardware board', hint: 'Which board this gateway runs on; applied after a reboot' },   // ADR-357
    telnetenabled:   { cat: 'system', label: 'Telnet debug console', hint: 'TCP port 23, no login' },
    remotetelemetry: { cat: 'system', label: 'Remote telemetry', hint: 'Opt-in diagnostic recording; shown in its own card (rtelCard)' },   // TASK-2937, TASK-3137: the row is hidden, the help key needs the meta
    wifistaticip:    { cat: 'network', sub: 'Wi-Fi', label: 'Static IP', hint: 'Leave empty for DHCP' },
    wifisubnet:      { cat: 'network', sub: 'Wi-Fi', label: 'Subnet mask' },
    wifigateway:     { cat: 'network', sub: 'Wi-Fi', label: 'Gateway' },
    wifidns1:        { cat: 'network', sub: 'Wi-Fi', label: 'DNS 1' },
    wifidns2:        { cat: 'network', sub: 'Wi-Fi', label: 'DNS 2', hint: 'Optional' },
    wifinoportal:    { cat: 'network', sub: 'Wi-Fi', label: 'No setup portal when Wi-Fi is down', hint: 'Keeps retrying; triple reset opens the portal' },
    ethstaticip:     { cat: 'network', sub: 'Ethernet', label: 'Use static IP' },
    ethipaddress:    { cat: 'network', sub: 'Ethernet', label: 'IP address' },
    ethsubnet:       { cat: 'network', sub: 'Ethernet', label: 'Subnet mask' },
    ethgateway:      { cat: 'network', sub: 'Ethernet', label: 'Gateway' },
    ethdns:          { cat: 'network', sub: 'Ethernet', label: 'DNS' },
    mqttenable:      { cat: 'mqtt', sub: 'Connection', label: 'Enable MQTT' },
    mqttbroker:      { cat: 'mqtt', sub: 'Connection', label: 'Broker' },
    mqttbrokerport:  { cat: 'mqtt', sub: 'Connection', label: 'Port' },
    mqttuser:        { cat: 'mqtt', sub: 'Connection', label: 'Username' },
    mqttpasswd:      { cat: 'mqtt', sub: 'Connection', label: 'Password' },
    mqtttoptopic:    { cat: 'mqtt', sub: 'Connection', label: 'Top topic' },
    mqttuniqueid:    { cat: 'mqtt', sub: 'Connection', label: 'Unique id' },
    mqtthaprefix:    { cat: 'mqtt', sub: 'HA & publishing', label: 'HA discovery prefix' },
    mqttonchangepublishing: { cat: 'mqtt', sub: 'HA & publishing', label: 'Publish on change' },
    mqttinterval:    { cat: 'mqtt', sub: 'HA & publishing', label: 'Publish interval', hint: 'Seconds' },
    mqttotmessage:   { cat: 'mqtt', sub: 'HA & publishing', label: 'Publish raw OT messages' },
    mqttseparatesources:   { cat: 'mqtt', sub: 'HA & publishing', label: 'Separate thermostat/boiler topics' },
    mqtthaforceupdate:     { cat: 'mqtt', sub: 'HA & publishing', label: 'HA force_update (room/outside temp, external HA consumers only)' },
    mqttuselegacyottopics: { cat: 'mqtt', sub: 'HA & publishing', label: 'Legacy OT topic layout' },
    legacyport25238enabled:{ cat: 'otgw', label: 'Legacy TCP port 25238' },
    ntpenable:       { cat: 'ntp', label: 'Enable NTP' },
    ntptimezone:     { cat: 'ntp', label: 'Timezone' },
    ntphostname:     { cat: 'ntp', label: 'NTP server' },
    ntpsendtime:     { cat: 'ntp', label: 'Send time to thermostat' },
    otgwcommandenable: { cat: 'otgw', label: 'Run commands at boot' },
    otgwcommands:    { cat: 'otgw', label: 'Boot commands', hint: 'Semicolon separated, e.g. PS=0;GW=1' },
    pictempsensor:   { cat: 'otgw', label: 'PIC temperature sensor' },   // TASK-1940; the explanation is the i text (settingsHelp.h)
    gpiosensorsenabled:   { cat: 'sensors', label: 'Enable sensors' },
    gpiosensorspin:       { cat: 'sensors', label: 'GPIO pin' },
    gpiosensorsinterval:  { cat: 'sensors', label: 'Poll interval', hint: 'Seconds' },
    gpiosensorslegacyformat: { cat: 'sensors', label: 'Legacy topic format' },
    gpiooutputsenabled:   { cat: 'outputs', label: 'Enable output' },
    gpiooutputspin:       { cat: 'outputs', label: 'GPIO pin' },
    gpiooutputstriggerbit:{ cat: 'outputs', label: 'Trigger on' },
    s0counterenabled:     { cat: 's0', label: 'Enable S0 counter' },
    s0counterpin:         { cat: 's0', label: 'GPIO pin' },
    s0counterpulsekw:     { cat: 's0', label: 'Pulses per kWh' },
    s0counterinterval:    { cat: 's0', label: 'Report interval', hint: 'Seconds' },
    s0counterdebouncetime:{ cat: 's0', label: 'Debounce time', hint: 'Milliseconds' },
    webhookenable:   { cat: 'webhook', label: 'Enable webhook' },
    webhooktriggerbit: { cat: 'webhook', label: 'Trigger on' },
    webhookurlon:    { cat: 'webhook', label: 'URL when ON' },
    webhookurloff:   { cat: 'webhook', label: 'URL when OFF' },
    webhookcontenttype: { cat: 'webhook', label: 'Content type' },
    webhookpayload:  { cat: 'webhook', label: 'Payload template' },
    ledblink:        { cat: 'behavior', label: 'Blink status LED' },
    nightlyrestart:  { cat: 'behavior', label: 'Nightly restart' },
    nightlyrestarthour: { cat: 'behavior', label: 'Restart hour', hint: '0–23' },
    updatecheck:     { cat: 'behavior', label: 'Check GitHub for new versions' },   // TASK-2023
    updatecheckbeta: { cat: 'behavior', label: 'Show beta releases' },    // TASK-2023
    // Most-used SAT fields get curated labels; the long tail falls back to the
    // humanised key under the SAT category (Phase 2: port full SAT metadata).
    satenabled:      { cat: 'sat', label: 'SAT enabled' },
    satsystem:       { cat: 'sat', label: 'Heating system' },
    satsource:       { cat: 'sat', label: 'Appliance type', hint: 'On/off heat pump, 3 h cycle (experimental): Experimental. Only for on/off heat pumps with a large thermal mass (underfloor heating or a buffer tank). Long runs of up to 3 hours.', help: 'Heat source: auto (gas boiler), gas boiler, heat pump or hybrid. Sets cycle timing; heat pumps never get modulation 0. On/off heat pump, 3 h cycle (experimental): Experimental. Only for on/off heat pumps with a large thermal mass (underfloor heating or a buffer tank). Long runs of up to 3 hours.' },
    sattargettemp:   { cat: 'sat', label: 'Target temperature', hint: '°C' },
    sattempstep:     { cat: 'sat', label: 'Setpoint step', hint: '°C' },
    satcoefficient:  { cat: 'sat', label: 'Heating curve slope' },
    satheatingmode:  { cat: 'sat', label: 'Heating mode' },
    satmanufacturer: { cat: 'sat', label: 'Manufacturer', hint: 'See (i) for details.', help: 'Auto detects from the boiler; choose Immergas explicitly to enable its TP=11:12 modulation command' },
    satinterval:     { cat: 'sat', label: 'Update interval', hint: 'Seconds' },
    sathpcycle:      { cat: 'sat', label: 'PWM cycle length', hint: 'Minutes' },   // TASK-1550: one field for every appliance type, see helpFor()
    otdmode:         { cat: 'otd', label: 'OT-Direct mode' },
    // OT-Direct ventilation (TASK-933 Phase 2)
    otdventenable:       { cat: 'otd', label: 'Ventilation enabled' },
    otdopenbypass:       { cat: 'otd', label: 'Open ventilation bypass now' },
    otdautobypass:       { cat: 'otd', label: 'Ventilation bypass: automatic' },
    otdfreeventenable:   { cat: 'otd', label: 'Free ventilation' },
    otdventsetpoint:     { cat: 'otd', label: 'Ventilation setpoint', hint: '%' },
    otdhasbypassrelay:   { cat: 'otd', label: 'Bypass relay fitted' },
    // TASK-935: remaining OT-Direct config keys (were falling back to humanizeKey)
    otdautodetect:       { cat: 'otd', label: 'Auto-detect OT-Direct mode' },
    otdsetbacktemp:      { cat: 'otd', label: 'Setback temperature', hint: '°C' },
    otdenableslave:      { cat: 'otd', label: 'Enable slave (thermostat) passthrough' },
    otdsummermode:       { cat: 'otd', label: 'Summer mode (CH off)' },
    otdfailsafe:         { cat: 'otd', label: 'Fail-safe on OT bus loss' },
    otdmsginterval:      { cat: 'otd', label: 'Message interval', hint: 'ms' },
    // SAT: full metadata (TASK-933 Phase 2)
    satovershootprotection: { cat: 'sat', label: 'PWM overshoot protection' },
    satpushsetpoint:     { cat: 'sat', label: 'Push setpoint to thermostat' },
    satfollowthermostat: { cat: 'sat', label: 'Follow thermostat setpoint' },
    satcurveselftune:    { cat: 'sat', label: 'Heating curve self-tune' },
    satfireplace:        { cat: 'sat', label: 'Fireplace mode' },
    satmqttfallback:     { cat: 'sat', label: 'Take over when MQTT is lost' },
    satconfirmtimeout:   { cat: 'sat', label: 'Confirmation timeout', hint: 'Minutes, 2 to 240 (0 = off)' },   // ADR-439
    satwindowdetect:     { cat: 'sat', label: 'Window detection' },
    satwindowminsec:     { cat: 'sat', label: 'Window min open time', hint: 'Seconds' },
    satflushtreshold:    { cat: 'sat', label: 'Flush threshold', hint: 'Hours' },
    satdhwenabled:       { cat: 'sat', label: 'DHW enabled (standalone)' },
    satdhwenable:        { cat: 'sat', label: 'DHW enable (HW= master)' },
    satzonecount:        { cat: 'sat', label: 'Number of zones' },
    satzonetimeout:      { cat: 'sat', label: 'Zone sensor timeout', hint: 'Seconds' },
    satsensorarea0:      { cat: 'sat', label: 'Sensor 1', hint: 'DS18B20 or BLE' },
    satsensorarea1:      { cat: 'sat', label: 'Sensor 2' },
    satsensorarea2:      { cat: 'sat', label: 'Sensor 3' },
    satsensorarea3:      { cat: 'sat', label: 'Sensor 4' },
    satdhwsetpoint:      { cat: 'sat', label: 'DHW setpoint', hint: '°C (below 30 = off, 30-60)' },
    satmaxsetpoint:      { cat: 'sat', label: 'Max flow setpoint', hint: '°C (0 or 20 to 80)' },
    satminstartsetpoint: { cat: 'sat', label: 'Minimum start setpoint', hint: '°C (10 to 80, default 22)' },
    satflameoffset:      { cat: 'sat', label: 'Flame-off offset', hint: '°C' },
    satflowoffset:       { cat: 'sat', label: 'Flow offset', hint: '°C' },
    satmodsupdelay:      { cat: 'sat', label: 'Modulation suppression delay', hint: 'Seconds' },
    satmodsupoffset:     { cat: 'sat', label: 'Modulation suppression offset', hint: '°C' },
    satminpressure:      { cat: 'sat', label: 'Min pressure', hint: 'bar' },
    satmaxpressure:      { cat: 'sat', label: 'Max pressure', hint: 'bar' },
    satmaxpressdrop:     { cat: 'sat', label: 'Max pressure drop', hint: 'bar/hr' },
    satsolarminelev:     { cat: 'sat', label: 'Solar min elevation', hint: '°' },
    satboilerratedkw:    { cat: 'sat', label: 'Boiler rated input', hint: 'kW gas input (0 = off). See (i) for details.', help: 'kW gas input. Enables the gas estimate and caps it (0 = off)' },
    satboilerefficiency: { cat: 'sat', label: 'Boiler efficiency', hint: 'fraction 0.5–1.0' },
    satminconsumption:   { cat: 'sat', label: 'Gas use at min modulation', hint: 'm³/h (0 = off)' },
    satmaxconsumption:   { cat: 'sat', label: 'Gas use at max modulation', hint: 'm³/h (0 = off)' },
    // TASK-933 P2: keys that already had GET + dispatch but lacked a whitelist token
    // (now POST-able).
    satafterstop:        { cat: 'sat', label: 'After a heating stop (experimental)' },   // TASK-3738 (ADR-374)
    satcyclesperhour:    { cat: 'sat', label: 'PWM cycle length', hint: 'Minutes' },   // TASK-1550: gas / Auto; stored as cycles per hour
    satvalveoffset:      { cat: 'sat', label: 'Valve offset', hint: '°C' },
    satroomsource:       { cat: 'sat', label: 'Room temperature source' },   // TASK-3011: 0 auto, 1 thermostat, 2 external, 3 ble, 4 areas
    satsensormaxage:     { cat: 'sat', label: 'Sensor max age', hint: 'Seconds' },
    saterrormon:         { cat: 'sat', label: 'Error monitoring' },
    satsolarfreezeint:   { cat: 'sat', label: 'Solar freeze integral' },
    satmaxmodulation:    { cat: 'sat', label: 'Max modulation', hint: '%' },
    // --- SAT long-tail: curated labels + hints + sub-groups for the older SAT keys
    // the firmware GET exposes (presets / weather / solar / summer / comfort /
    // multi-area / PV-boost / auto-tune / simulation / BLE). These previously fell
    // back to humanizeKey under a flat SAT card (TASK-933 mockup-alignment). ---
    // TASK-1281: the explanation of this setting (formerly an inline 'help' block) lives in settings-help.json.
    satexternaltemp:     { cat: 'sat', label: 'Use MQTT/REST as indoor temp source' },
    satpwmswitchmargin:  { cat: 'sat', label: 'PWM switch margin', hint: '°C' },
    satboilercapacity:   { cat: 'sat', label: 'Boiler capacity', hint: 'kW' },
    satboilerminpower:   { cat: 'sat', label: 'Boiler minimum power', hint: 'kW (0 = unknown)' },   // TASK-3730
    satdhwcapacity:      { cat: 'sat', label: 'DHW capacity', hint: 'kW (0 = boiler capacity)' },
    satthermalcoeff:     { cat: 'sat', label: 'Thermal-drop coefficient' },
    satpresetcomfort:    { cat: 'sat', sub: 'Presets', label: 'Comfort preset', hint: '°C' },
    satpreseteco:        { cat: 'sat', sub: 'Presets', label: 'Eco preset', hint: '°C' },
    satpresetaway:       { cat: 'sat', sub: 'Presets', label: 'Away preset', hint: '°C' },
    satpresetsleep:      { cat: 'sat', sub: 'Presets', label: 'Sleep preset', hint: '°C' },
    satpresetactivity:   { cat: 'sat', sub: 'Presets', label: 'Activity preset', hint: '°C' },
    satpresethome:       { cat: 'sat', sub: 'Presets', label: 'Home preset', hint: '°C' },
    satpresetsync:       { cat: 'sat', sub: 'Presets', label: 'Sync presets via MQTT' },
    satpresetsynctopic:  { cat: 'sat', sub: 'Presets', label: 'Preset sync topic' },
    satweatherenable:    { cat: 'sat', sub: 'Weather', label: 'Enable weather compensation' },
    satweatherlat:       { cat: 'sat', sub: 'Weather', label: 'Latitude', hint: '°' },
    satweatherlon:       { cat: 'sat', sub: 'Weather', label: 'Longitude', hint: '°' },
    // TASK-3484: the firmware (TASK-3341, ADR-336) returns the location under locationlat/locationlon as well; without a meta row the
    // generic renderer showed them as raw "Locationlat" / "Locationlon" rows in the System card.
    locationlat:         { cat: 'sat', sub: 'Weather', label: 'Latitude', hint: '°' },
    locationlon:         { cat: 'sat', sub: 'Weather', label: 'Longitude', hint: '°' },
    satweatherinterval:  { cat: 'sat', sub: 'Weather', label: 'Update interval', hint: 'Seconds' },
    satsolargain:        { cat: 'sat', sub: 'Solar gain', label: 'Enable solar gain' },
    satsolarminrise:     { cat: 'sat', sub: 'Solar gain', label: 'Min rise rate', hint: '°C' },
    satsolaroffset:      { cat: 'sat', sub: 'Solar gain', label: 'Setpoint offset', hint: '°C' },
    satsummersimmer:     { cat: 'sat', sub: 'Summer simmer', label: 'Enable summer simmer' },
    satsummerthreshold:  { cat: 'sat', sub: 'Summer simmer', label: 'Summer threshold', hint: '°C' },
    satsummerminhours:   { cat: 'sat', sub: 'Summer simmer', label: 'Min summer hours', hint: 'Hours' },
    satmultiarea:        { cat: 'sat', sub: 'Averaged room sensors', label: 'Average several room sensors' },
    satmultiareacount:   { cat: 'sat', sub: 'Averaged room sensors', label: 'Number of sensors' },
    satareaweight0:      { cat: 'sat', sub: 'Averaged room sensors', label: 'Weight sensor 1' },
    satareaweight1:      { cat: 'sat', sub: 'Averaged room sensors', label: 'Weight sensor 2' },
    satareaweight2:      { cat: 'sat', sub: 'Averaged room sensors', label: 'Weight sensor 3' },
    satareaweight3:      { cat: 'sat', sub: 'Averaged room sensors', label: 'Weight sensor 4' },
    satpvboostenabled:   { cat: 'sat', sub: 'PV boost', label: 'Enable PV boost' },
    satpvboostthresholdw:{ cat: 'sat', sub: 'PV boost', label: 'Surplus threshold', hint: 'W' },
    satpvboostholds:     { cat: 'sat', sub: 'PV boost', label: 'Hold time', hint: 'Seconds' },
    satpvboostdeltac:    { cat: 'sat', sub: 'PV boost', label: 'Setpoint boost', hint: '°C' },
    satpvboostmaxindoorc:{ cat: 'sat', sub: 'PV boost', label: 'Max indoor temp', hint: '°C' },
    satpvboostmaxdurationmin: { cat: 'sat', sub: 'PV boost', label: 'Max duration', hint: 'Minutes' },
    satpvsurplusmaxage:  { cat: 'sat', sub: 'PV boost', label: 'Surplus max age', hint: 'Seconds' },   // TASK-3771
    satsimulation:       { cat: 'sat', sub: 'Simulation', label: 'Enable simulation' },
    satsimheatrate:      { cat: 'sat', sub: 'Simulation', label: 'Heat rate', hint: '°C/min' },
    satsimcoolrate:      { cat: 'sat', sub: 'Simulation', label: 'Cool rate', hint: '°C/min' },
    // TASK-974: BLE sensors are sensors, independent of SAT — grouped under the
    // Sensors category (not SAT) so users find the enable toggle next to the roster.
    // The firmware already scans on satbleenable alone (no satenabled needed) and
    // lazy-inits the scan at runtime, so enabling here starts it without a reboot.
    satbleenable:        { cat: 'sensors', sub: 'BLE sensors', label: 'Enable BLE sensors' },
    satblefailover:      { cat: 'sensors', sub: 'BLE sensors', label: 'BLE failover to OT' },
    satblemac:           { cat: 'sensors', sub: 'BLE sensors', label: 'BLE sensor MAC' },
    satbleinterval:      { cat: 'sensors', sub: 'BLE sensors', label: 'BLE poll interval', hint: 'Seconds' },
    satbleriskack:       { cat: 'sensors', sub: 'BLE sensors', label: 'BLE without PSRAM: risk accepted' },   // TASK-1211: was in SAT "Other"
    // TASK-1231: name-prefix filter (restAPI.ino:4087-4088). Saving either one rescans.
    satblenameprefix:    { cat: 'sensors', sub: 'BLE sensors', label: 'Name prefix filter', hint: 'e.g. ATC_ (empty = all)' },
    satblenamefilteringest: { cat: 'sensors', sub: 'BLE sensors', label: 'Only ingest sensors whose name matches' }
  };
  // TASK-3345: the SAT settings live on the SAT Settings tab in six topics behind a rail (the pattern of the Settings page). A topic is
  // [id, icon, title key, rail label key (null = the title), description key, cards]; a card is [title, keys]. satenabled is the SAT header
  // toggle, so no form shows it. A SAT key that no card lists lands in an 'Other' card of the Extras topic, so a new firmware setting is
  // never hidden. The Weather card starts with a pointer row to Settings > Location (TASK-3346); tools.sat_geo_link and the manual name that place.
  var SAT_TOPICS = [
    ['system', '🔧', 'h_mon.sat_topic_system', 'h_mon.sat_topic_system_short', 'h_mon.sat_topic_system_desc', [
      ['Your system', ['satsystem', 'satsource', 'satmanufacturer', 'satheatingmode']],
      ['Boiler data', ['satboilerratedkw', 'satboilerefficiency', 'satminconsumption', 'satmaxconsumption',
                       'satboilercapacity', 'satboilerminpower', 'satdhwcapacity', 'satmaxsetpoint', 'satminstartsetpoint', 'satminpressure', 'satmaxpressure', 'satmaxpressdrop']]]],
    ['rooms', '🌡', 'h_mon.sat_topic_rooms', 'h_mon.sat_topic_rooms_short', 'h_mon.sat_topic_rooms_desc', [
      ['Room temperature', ['satroomsource', 'satexternaltemp', 'satsensormaxage']],
      // TASK-3014: two groups side by side (gruijter, Robert approved); keys unchanged, labels numbered 1-4
      ['Averaged room sensors', ['satmultiarea', 'satmultiareacount', 'satsensorarea0', 'satareaweight0', 'satsensorarea1', 'satareaweight1',
                                 'satsensorarea2', 'satareaweight2', 'satsensorarea3', 'satareaweight3']],
      ['Zones', ['satzonecount', 'satzonetimeout']]]],
    ['thermostat', '🎚', 'h_mon.sat_topic_thermostat', 'h_mon.sat_topic_thermostat_short', 'h_mon.sat_topic_thermostat_desc', [
      ['Thermostat behaviour', ['satpushsetpoint', 'satfollowthermostat', 'satfireplace', 'satmqttfallback', 'satconfirmtimeout']],
      ['Presets', ['satpresetcomfort', 'satpreseteco', 'satpresetaway', 'satpresetsleep', 'satpresetactivity',
                   'satpresethome', 'satpresetsync', 'satpresetsynctopic']]]],
    ['weather', '☀', 'h_mon.sat_topic_weather', 'h_mon.sat_topic_weather_short', 'h_mon.sat_topic_weather_desc', [
      // TASK-3346 (ADR-336): the first row of this card points to Settings > Location; latitude and longitude stay in REST and MQTT
      ['Weather', ['satweatherenable', 'satweatherinterval']],
      ['Summer and windows', ['satsummersimmer', 'satsummerthreshold', 'satsummerminhours', 'satwindowdetect', 'satwindowminsec']],
      // Solar gain sits next to the location: without a sun elevation (computed from the Location row) solar gain is off
      ['Solar gain', ['satsolargain', 'satsolarminrise', 'satsolaroffset', 'satsolarminelev', 'satsolarfreezeint']]]],
    ['heating', '🔥', 'h_mon.sat_topic_heating', 'h_mon.sat_topic_heating_short', 'h_mon.sat_topic_heating_desc', [
      ['Heating curve', ['satcoefficient', 'satcurveselftune']],
      ['Burner cycling (PWM)', ['satpwmswitchmargin', 'satovershootprotection', 'satcyclesperhour', 'sathpcycle', 'satafterstop', 'satinterval',
                                'satflameoffset', 'satflowoffset', 'satmodsupdelay', 'satmodsupoffset']],
      ['PV boost', ['satpvboostenabled', 'satpvboostthresholdw', 'satpvboostholds', 'satpvboostdeltac',
                    'satpvboostmaxindoorc', 'satpvboostmaxdurationmin', 'satpvsurplusmaxage']]]],
    ['extras', '🧪', 'h_mon.sat_topic_extras', null, 'h_mon.sat_topic_extras_desc', [
      ['Simulation', ['satsimulation', 'satsimheatrate', 'satsimcoolrate']]]]
  ];
  var satTopic = 'system';   // the topic on show; in memory like Settings' setActiveCat, so a reload opens on the first one
  var SAT_GROUP_DESC = { 'Averaged room sensors': 'settings.group_desc.averaged_room_sensors', 'Zones': 'settings.group_desc.zones' };
  // TASK-1530: satmaxmodulation is set only by the Max relative modulation slider (Central Heating Settings).
  // TASK-1779 (Robert 2026-11-10, Sergeant D's suggestion): the hot-water settings live only on the
  // SAT Hot water card (satDhwEnabled, satDhwSlider, satDhwEnable), so no form repeats them.
  // TASK-1814 (Robert 2026-11-11, Sergeant D's proposal, entry 311): the room target is set by the Home page dial
  // (POST /api/v2/sat/target) and the SAT climate entity, so the SAT Settings card no longer repeats it.
  // TASK-3284 (Robert 2026-12-05): satweatherlat/lon are set through the Location row; satsetpointstep (sattempstep), satvalveoffset,
  // saterrormon and satflushtreshold are read by no production code, so no form shows them (the keys stay in REST); satthermalcoeff is
  // a learned value, shown read-only on the Technical tab.
  var SAT_NOT_IN_FORMS = { satenabled: 1, satmaxmodulation: 1, satdhwenabled: 1, satdhwenable: 1, satdhwsetpoint: 1,
                           sattargettemp: 1, satweatherlat: 1, satweatherlon: 1, locationlat: 1, locationlon: 1, sattempstep: 1, satvalveoffset: 1, saterrormon: 1,
                           satflushtreshold: 1, satthermalcoeff: 1 };
  // TASK-1529: the PWM card shows only the cycle setting the firmware uses for the chosen appliance type:
  // heat pump (satsource 2) and hybrid (3, entry 188) -> sathpcycle, otherwise (Auto = gas, gas) -> satcyclesperhour
  // (satGetPwmPeriodSec / satGetEffectiveHeatingSource in SATcontrol.ino).
  function satFieldShown(k) {
    if (k !== 'sathpcycle' && k !== 'satcyclesperhour') return true;
    if (satHpLongCycle()) return false;   // TASK-1542: the experimental type fixes the cycle at 3 hours
    var hp = !!setData.satsource && (curVal('satsource') === '2' || curVal('satsource') === '3');
    return (k === 'sathpcycle') === hp;
  }
  // TASK-1550: the tooltip of the one 'PWM cycle length' field names the range of the chosen appliance type.
  function satPwmHelp() {
    var src = setData.satsource ? curVal('satsource') : '0';
    if (src === '2') return t('settings.pwm_help_hp');
    if (src === '3') return t('settings.pwm_help_hybrid');
    return t('settings.pwm_help_gas');
  }
  // TASK-1542: the experimental on/off heat-pump type = heat pump (satsource 2) with the 10800 s cycle.
  function satHpLongCycle() {
    return !!setData.satsource && !!setData.sathpcycle && curVal('satsource') === '2' && curVal('sathpcycle') === '10800';
  }
  // TASK-1012: internal onboarding-completion flags. Hidden from the settings LIST only
  // (NOT from setData — satOnbNeeded()/the ui_onboarded logic read setData). Rendering them
  // as editable "Onboarded" checkboxes would let a user tick one and permanently bypass the
  // wizard + its enable-interception. Rows are hidden here, not dropped from setData.
  // TASK-1692: darktheme is never read by this UI (the theme comes from the toggle in this
  // browser, else the OS preference, see the v2.html pre-paint script); the key stays in REST
  // and in the settings file.
  // TASK-2023: updatecheckasked is the one-time question's flag, set by the UI itself.
  // TASK-2937: remotetelemetryasked and remotetelemetrypsram are read-only flags of the firmware.
  // TASK-3121: no row for otdhasbypassrelay: it does nothing in this release, its readers sit inside '#if HAS_BYPASS_RELAY' (docs ch11.2: bypass is not
  // supported). Its label and help stay in the dictionaries. The two ventilation bypass settings have a row since the gateway sends them (TASK-3877).
  var SET_HIDE_ROW = { sat_onboarded: 1, ui_onboarded: 1, darktheme: 1, updatecheckasked: 1, ui_locationoptout: 1, otdhasbypassrelay: 1, remotetelemetry: 1, remotetelemetryasked: 1, remotetelemetrypsram: 1, statistics: 1, statisticsasked: 1, statisticsreported: 1 };
  function humanizeKey(k) {
    var s = k.replace(/^(sat|otd|gpiosensors|gpiooutputs|s0counter|mqtt|wifi|eth|ntp|webhook|ui_|dallas)/, '');
    if (!s) s = k;
    s = s.replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').trim();
    return s ? s.charAt(0).toUpperCase() + s.slice(1) : k;
  }
  function catFor(k) {
    if (SET_META[k]) return SET_META[k].cat;
    if (/^wifi|^eth/.test(k)) return 'network';
    if (/^mqtt|^legacyport/.test(k)) return 'mqtt';
    if (/^ntp/.test(k)) return 'ntp';
    if (/^otgw/.test(k)) return 'otgw';
    if (/^otd/.test(k)) return 'otd';
    if (/^gpiosensors|^dallas|^sensor/.test(k)) return 'sensors';
    if (/^gpiooutputs/.test(k)) return 'outputs';
    if (/^s0/.test(k)) return 's0';
    if (/^webhook/.test(k)) return 'webhook';
    if (/^sat/.test(k)) return 'sat';
    return 'system';
  }
  function labelFor(k) { return (SET_META[k] && SET_META[k].label) ? setT('settings.label.' + k, SET_META[k].label) : humanizeKey(k); }
  // TASK-3011 (coordinator): the chosen primary room source is not switched on, so the firmware falls through to
  // the next source in the auto order. 2 external = satexternaltemp, 3 ble = BLE on with a pinned MAC, 4 areas = satmultiarea.
  function satRoomSourceOff() {
    function on(k) { return !!setData[k] && (curVal(k) === 'true' || curVal(k) === '1'); }
    var src = setData.satroomsource ? (curVal('satroomsource') | 0) : 0;
    if (src === 2) return !on('satexternaltemp');
    if (src === 3) return !(setData.satbleenable ? on('satbleenable') : true) || !(setData.satblemac && curVal('satblemac'));
    if (src === 4) return !on('satmultiarea');
    return false;
  }
  // ADR-439: the warning at the confirmation timeout. A new health answer or a new value changes the text in place: a redraw would take the focus away.
  function satConfirmHintRefresh() {
    var el = document.getElementById('shint-satconfirmtimeout'), h = el && hintFor('satconfirmtimeout');
    if (el && el.textContent !== h) el.textContent = h;
  }
  function hintFor(k) {
    // TASK-2959 F10 (option B, coordinator 2026-11-21): entry 204 (sergeant-d-corrections.md:5470) says
    // "the experimental type always shows" its warning, so the warning stays inline while that type is
    // chosen; for every other appliance type a short line, the full text in the (i).
    if (k === 'satsource' && !satHpLongCycle()) return setT('settings.hint.satsource_short', 'The (i) explains each type.');
    if (k === 'satroomsource') return satRoomSourceOff() ? t('settings.room_source_off') : '';   // TASK-3011
    if (powerCut && (k === 'boardmode' || k === 'nightlyrestart')) return t('settings.hint.' + k + '_powercut');   // TASK-3709
    var h = SET_META[k] && SET_META[k].hint;
    if (k === 'satconfirmtimeout') {
      var noTherm = parseInt(curVal(k), 10) > 0 && (CONN.therm.s === 'st-down' || CONN.therm.s === 'st-off');
      return setT(hintKey(k, h), h) + (noTherm ? '. ' + t('settings.confirm_no_thermostat') : '');
    }
    return (h && !HINT_UNIT_RE.test(h)) ? setT(hintKey(k, h), h) : h;
  }
  function subFor(k) { return (SET_META[k] && SET_META[k].sub) || ''; }
  // TASK-1281: help text of a setting. SET_META[k].help wins; otherwise settings-help.json
  // ({key: text}, loaded on the first interaction with an info icon). '' = not known (yet).
  var SETTINGS_HELP = null, helpPromise = null;
  function helpFor(k) {
    var m = SET_META[k];
    if (k === 'sathpcycle' || k === 'satcyclesperhour') return satPwmHelp();   // TASK-1550
    if (powerCut && /^(boardmode|nightlyrestart|nightlyrestarthour|ntpenable)$/.test(k)) return t('settings.help.' + k + '_powercut');   // TASK-3709
    if (m && m.help) return setT('settings.help.' + k, m.help);   // TASK-2959 F10: translated like the hints
    // TASK-2927 (ADR-219): the language pack's 'settings.help.<key>' wins, the English text of settingsHelp.h is the per-key fallback.
    var en = (SETTINGS_HELP && typeof SETTINGS_HELP[k] === 'string') ? SETTINGS_HELP[k] : '';
    return en ? setT('settings.help.' + k, en) : '';
  }
  // One GET for the whole file. The promise is kept after a success; after a failure
  // (for example a 503 from the file-serve gate) it is dropped so the next open retries.
  function loadSettingsHelp() {
    if (SETTINGS_HELP) return Promise.resolve(SETTINGS_HELP);
    if (helpPromise) return helpPromise;
    helpPromise = fetch('settings-help.json', { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (t) {
      var j = null;
      try { j = JSON.parse(t); } catch (e) { j = null; }
      if (!j || typeof j !== 'object') throw new Error('settings-help.json is not valid');
      SETTINGS_HELP = j;
      return j;
    }).catch(function (e) { helpPromise = null; throw e; });
    return helpPromise;
  }
  // One shared popover (#shelp, role=tooltip) for all info icons. Hover or focus shows it,
  // leaving hides it unless it is pinned. A click or tap pins it (aria-expanded=true);
  // Escape, a second click or a click elsewhere unpins and hides it. Text via textContent only.
  var helpPop = null, helpBtn = null, helpPinned = false, helpRefocus = false, helpOverPop = false;
  function helpPlace() {
    if (!helpPop || !helpBtn) return;
    if (!helpBtn.isConnected) { hideHelp(); return; }   // the settings list was re-rendered
    var r = helpBtn.getBoundingClientRect(), de = document.documentElement;
    var vw = de.clientWidth, vh = de.clientHeight, m = 8;
    // The icon scrolled out of view: a popover parked at the viewport edge has lost its anchor.
    if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) { hideHelp(); return; }
    // Measure at left 0: a fixed box with only `left` set shrinks to fit the space right of it,
    // so measuring at the previous left squeezed the popover on a phone (review finding).
    // TASK-3058: the popover may cover its own card (.set-group) but not the card next to it, so the limits are the
    // card's edges when the icon sits in one; an icon outside any card keeps the viewport limits.
    var card = helpBtn.closest ? helpBtn.closest('.set-group') : null, cr = card ? card.getBoundingClientRect() : null;
    var minL = cr ? Math.max(m, cr.left + 8) : m, maxR = cr ? Math.min(vw - m, cr.right - 8) : vw - m;
    helpPop.style.maxWidth = cr ? Math.min(320, Math.max(160, maxR - minL)) + 'px' : '';
    helpPop.style.left = '0px';
    var w = helpPop.offsetWidth, h = helpPop.offsetHeight;
    var top = r.bottom + 6;
    if (top + h > vh - m && r.top - 6 - h >= m) top = r.top - 6 - h;   // no room below: open above
    helpPop.style.left = Math.max(minL, Math.min(r.left, maxR - w)) + 'px';
    helpPop.style.top = Math.max(m, top) + 'px';
  }
  // TASK-3623: a tap outside closed a popover: el gets the focus back, unless the tap went to another control.
  // <main tabindex="-1"> wraps every page and is no control. Safari leaves the focus on body after a tap on a button.
  function focusAfterTapOutside(ev, el) {
    if (ev.target.closest && ev.target.closest('button,a,input,select,textarea,label,[tabindex]:not([tabindex="-1"])')) return;
    if (!document.activeElement || document.activeElement.tabIndex < 0) el.focus({ preventScroll: true });
  }
  function hideHelp() {
    helpPinned = false; helpOverPop = false;
    if (helpBtn) { helpBtn.setAttribute('aria-expanded', 'false'); helpBtn.removeAttribute('aria-describedby'); if (helpBtn.helpClose) helpBtn.helpClose(); helpBtn = null; }
    if (helpPop) helpPop.classList.remove('show');
  }
  // Keyboard focus keeps a hovered popover open; the focus a mouse click leaves behind must not,
  // or the next hover never closes (review finding). :focus-visible tells the two apart.
  function helpKbFocus(b) {
    try { return b.matches(':focus-visible'); } catch (e) { return document.activeElement === b; }
  }
  function helpPopover() {
    if (helpPop) return helpPop;
    helpPop = document.createElement('div');
    helpPop.id = 'shelp';
    helpPop.setAttribute('role', 'tooltip');
    helpPop.setAttribute('aria-live', 'polite');   // the text that replaces "Loading" is announced too
    // Hoverable (WCAG 1.4.13): moving the pointer onto the popover keeps it open.
    helpPop.addEventListener('mouseenter', function () { helpOverPop = true; });
    helpPop.addEventListener('mouseleave', function () {
      helpOverPop = false;
      if (!helpPinned && helpBtn && !helpKbFocus(helpBtn)) hideHelp();
    });
    document.body.appendChild(helpPop);
    document.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Escape' || !helpBtn) return;
      var b = helpBtn, pinned = helpPinned;
      hideHelp();
      // Only a pinned popover owns the focus; a hovered one leaves the field being edited alone.
      if (pinned && b.isConnected && document.activeElement !== b) { helpRefocus = true; b.focus(); helpRefocus = false; }
    });
    document.addEventListener('click', function (ev) {
      if (!helpPinned || !helpBtn) return;
      if (helpBtn.contains(ev.target) || helpPop.contains(ev.target)) return;
      var b = helpBtn;
      hideHelp();
      // TASK-3623: a header chip gets the focus back, unless the tap went to another control.
      if (b.isChip) focusAfterTapOutside(ev, b);
    }, true);   // TASK-3623: capture, so a control that stops propagation (override badge, view picker) still closes it
    window.addEventListener('scroll', helpPlace, true);
    window.addEventListener('resize', helpPlace);
    return helpPop;
  }
  function showHelp(btn, k, pin) {
    var pop = helpPopover();
    if (helpBtn && helpBtn !== btn) { helpBtn.setAttribute('aria-expanded', 'false'); helpBtn.removeAttribute('aria-describedby'); if (helpBtn.helpClose) helpBtn.helpClose(); helpPinned = false; }
    helpBtn = btn;
    if (pin) helpPinned = true;
    btn.setAttribute('aria-expanded', helpPinned ? 'true' : 'false');   // expanded means pinned open, not hovered
    btn.setAttribute('aria-describedby', 'shelp');
    var ht = helpFor(k);
    pop.textContent = ht || (SETTINGS_HELP ? t('settings.help_none') : t('settings.help_loading'));
    pop.classList.add('show');
    helpPlace();
    if (ht || SETTINGS_HELP) return;
    loadSettingsHelp().then(function () {
      if (helpBtn !== btn) return;
      pop.textContent = helpFor(k) || t('settings.help_none');
      helpPlace();
    }, function () {
      if (helpBtn !== btn) return;
      pop.textContent = t('settings.help_unavailable');
      helpPlace();
    });
  }
  // TASK-3623: the SIMULATION and telemetry header chips explain themselves in title=, which touch cannot reach.
  // A tap or click pins that text in #shelp. While it is open the title is off, so the native tooltip does not
  // lie on top of it; helpClose puts it back (a language switch may have written a new one meanwhile).
  function chipHelp(b) {
    if (helpBtn === b) { hideHelp(); return; }
    var pop = helpPopover();
    hideHelp();
    var tip = b.title;
    helpBtn = b; helpPinned = true;
    b.removeAttribute('title');
    b.helpClose = function () { b.helpClose = null; if (!b.title) b.title = tip; };
    b.setAttribute('aria-expanded', 'true');
    b.setAttribute('aria-describedby', 'shelp');
    pop.style.maxWidth = '';
    pop.textContent = tip;
    pop.classList.add('show');
    helpPlace();
  }
  // The info icon after a curated setting's label. A real button: Tab reaches it, Enter and
  // Space click it. No icon for keys outside SET_META (they have no help text).
  function addHelpIcon(lbl, k) {
    if (!SET_META[k]) return;
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'sinfo';
    b.setAttribute('aria-label', t('settings.help_aria', { label: labelFor(k) }));
    b.setAttribute('aria-expanded', 'false');
    b.setAttribute('aria-controls', 'shelp');
    b.addEventListener('mouseenter', function () { if (!(helpPinned && helpBtn !== b)) showHelp(b, k); });
    b.addEventListener('mouseleave', function () {
      // A short grace period lets the pointer cross the gap onto the popover.
      setTimeout(function () {
        if (!helpPinned && helpBtn === b && !helpOverPop && !helpKbFocus(b)) hideHelp();
      }, 120);
    });
    b.addEventListener('focus', function () { if (!helpRefocus) showHelp(b, k); });
    b.addEventListener('blur', function () { if (!helpPinned && helpBtn === b && !helpOverPop) hideHelp(); });
    b.addEventListener('click', function (ev) {
      ev.preventDefault();
      if (helpBtn === b && helpPinned) { hideHelp(); return; }
      showHelp(b, k, true);
    });
    lbl.appendChild(b);
  }
  function catById(id) { for (var i = 0; i < SET_CATS.length; i++) if (SET_CATS[i].id === id) return SET_CATS[i]; return null; }
  // TASK-1398: the REBOOT badge is a label, not a control. The title and aria-label say what it means.
  function rebootBadge() {
    var pc = powerCut ? '_powercut' : '';   // TASK-3709
    var b = document.createElement('span'); b.className = 'badge-reboot'; b.textContent = t('settings.reboot_badge' + pc);
    b.title = t('settings.reboot_title' + pc);
    b.setAttribute('aria-label', t('settings.reboot_aria' + pc));
    return b;
  }

  var setData = {};   // key -> {value,type,...} as fetched
  var setDirty = {};  // key -> new value (string)
  // TASK-3795: key -> value that is on its way to the gateway, null while no save runs. Until the answer is there nobody knows
  // which value is stored, so every edit of such a key counts as a change.
  var setSaving = null, setSaveAgain = false;
  var SAVE_TIMEOUT_MS = 12000;
  function savePending(k) { return !!setSaving && Object.prototype.hasOwnProperty.call(setSaving, k); }
  var setSearch = '';
  var setActiveCat = '';  // id of the currently-shown category (empty => first non-empty)
  // TASK-1743: bumped by every fetchSettings() and by every save; a response applies only while
  // it is the newest, so a late startup retry never overwrites newer data or a just-saved value.
  var setFetchSeq = 0;
  function fetchSettings() {
    // TASK-1743: the startup call is the only one until Settings is opened or a wizard finishes,
    // so one busy 503 left setData empty and the SAT page's SAT settings blank. Retry 503s and
    // network errors (400/800/1600/3200 ms, sequential, so the 2-in-flight cap holds).
    var my = ++setFetchSeq, landed = false, back = '';
    setLoadMsg(null);
    fetchWithRetry(APIGW + 'v2/settings', undefined, 5).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (my === setFetchSeq) setLandedSeq = my;   // TASK-3346: consumeReveal waits for this
      if (my !== setFetchSeq) return;
      if (!j) { setLoadMsg(true); return; }
      landed = true; back = setLoadMsg(false);
      // settings come as { key: {value, type, ...}, ... } possibly nested under a root
      var src = j.settings || j;
      var keepDirty = setDirty;   // TASK-1318: unsaved edits survive a refetch (BLE Assign / roster links)
      setData = {}; setDirty = {};
      Object.keys(src).forEach(function (k) {
        var v = src[k];
        if (v && typeof v === 'object' && 'value' in v) setData[k] = v;
      });
      // Re-apply the unsaved edits; drop one only when the device now already holds that value
      // (it was saved meanwhile) or the key no longer exists. A save or Discard clears setDirty itself.
      // TASK-1731: the otdmode "Switch to <stored mode>" mark equals the stored value on purpose
      // (saving applies it live, TASK-1702), so it stays while the bus still runs another mode.
      otdModeLast(Object.keys(keepDirty)).forEach(function (k) {
        if (!setData[k]) return;
        if (!isPwd(k) && !savePending(k) && ('' + setData[k].value) === keepDirty[k] &&
            !(k === 'otdmode' && otdCanSwitch(keepDirty[k]))) return;
        setDirty[k] = keepDirty[k];
      });
      clearWorkerFailIfOff();   // TASK-3690
      updatePowerCut();   // TASK-3709: older firmware is judged by the stored boardmode
      renderSettings();
      if (back) { var ri = document.querySelector('#' + back + ' .rail-item.active'); if (ri) ri.focus(); }   // Try again had the focus and is gone
      updateSaveBar();
      fetchBle();
      populateAreaSensorChoices();  // TASK-1153: turn the four area fields into pickers
      maybeShowOnboarding();   // TASK-997: first-time wizard, once settings (ui_onboarded) are known
      maybeLocAsk();   // TASK-3227: the location dialog while satweatherlat and satweatherlon are both 0
      if (satLastData) satRenderTune(satLastData);   // TASK-3179: the self-tune hint follows the stored location
      else satRenderNoStatusLoc();
    }).catch(function () { if (!landed && my === setFetchSeq) setLoadMsg(true); });
  }
  // TASK-3822 (the Settings page) and TASK-3823 (SAT Settings): the last try failed. What the page already shows and the unsaved edits
  // stay; the line goes when the settings are in. on: true = failed, false = loaded, null = asking again (a line that is there stays, its
  // button waits). Returns the rail next to the button that had the focus.
  function setLoadMsg(on) {
    var back = '';
    [].forEach.call(document.querySelectorAll('.set-loaderr'), function (e) {
      var b = e.querySelector('button');
      if (on === false && e.contains(document.activeElement)) back = e.getAttribute('data-rail');
      if (on !== null) e.hidden = !on;
      b.setAttribute('aria-disabled', on === null ? 'true' : 'false');
      b.onclick = function () { if (b.getAttribute('aria-disabled') !== 'true') fetchSettings(); };
    });
    return back;
  }
  function fieldDirty(k) { return Object.prototype.hasOwnProperty.call(setDirty, k); }
  // Password fields: GET returns a masked sentinel ("password=N"), never the real
  // secret. Show an empty field; only POST when the user actually typed something.
  function isPwd(k) { return setData[k] && setData[k].type === 'p'; }
  // TASK-3120: a pin that can be "not set" travels as the integer -1 (firmware: s0counterpin, range -1..48). The field shows it EMPTY with a hint,
  // and a cleared field is saved as -1.
  var NOTSET_PIN_KEYS = { s0counterpin: 1 };
  function pinShown(k, v) { return (NOTSET_PIN_KEYS[k] && ('' + v) === '-1') ? '' : '' + v; }
  function curVal(k) {
    if (fieldDirty(k)) return pinShown(k, setDirty[k]);
    if (isPwd(k)) return '';
    return pinShown(k, setData[k].value);
  }
  // keys per category, honoring the search filter
  function keysForCat(id, q) {
    return Object.keys(setData).filter(function (k) {
      if (catFor(k) !== id) return false;
      if (!q) return true;
      return labelFor(k).toLowerCase().indexOf(q) !== -1 || k.toLowerCase().indexOf(q) !== -1;
    });
  }
  // Links from elsewhere (BLE Assign, the sensor roster, a refused save) select a category and
  // scroll to a target in it. The scroll happens at the end of the render in which the target
  // exists (consumeReveal), so a slow settings or roster fetch cannot make it miss.
  var pendingReveal = '', pendingRevealKey = '';
  // TASK-3346: a link to a whole card (the Location card) waits for the settings fetch that showPage('settings') starts: its landing rebuilds
  // #setCols, so a focus set earlier would be lost. setLandedSeq is the newest fetch that has answered.
  var pendingRevealCard = '', pendingRevealSeq = 0, setLandedSeq = 0;
  function selectSettingsCat(id, key) {
    setSearch = ''; var si = document.getElementById('setSearch'); if (si) si.value = '';
    setActiveCat = id; pendingReveal = id; pendingRevealKey = key || '';
  }
  // TASK-3346 (ADR-336): the Location lives in the Settings > System Location card. Used by every link that means 'change the location'.
  function openLocationCard() {
    selectSettingsCat('system');
    showPage('settings');   // starts the settings fetch
    pendingRevealCard = 'setcard-location'; pendingRevealSeq = setFetchSeq;
    renderSettings();       // settings already loaded: the card shows now, the focus follows when the fetch has landed
  }
  function openSettingsGroup(id) {
    selectSettingsCat(id);
    showPage('settings');   // fetches the settings; that render consumes the reveal
    renderSettings();       // settings already loaded: reveal now
  }
  function consumeReveal() {
    if (!pendingReveal) return;
    if (!Object.keys(setData).length) return;   // settings not loaded yet: the fetch's render comes back here
    if (pendingRevealCard && setLandedSeq < pendingRevealSeq) return;   // the refetch is on its way: its render comes back here
    var card = null, wait = false;
    if (pendingRevealCard) {
      card = document.getElementById(pendingRevealCard);
    } else if (pendingRevealKey) {
      var rows = document.querySelectorAll('#setCols .srow');
      for (var i = 0; i < rows.length; i++) if (rows[i].dataset.key === pendingRevealKey) { card = rows[i]; break; }
    } else if (pendingReveal === 'sensors') {
      card = document.getElementById('setcard-ble');
      wait = !card && !bleData;   // keep waiting for the roster (renderBleCard calls back here)
    }
    if (wait) return;
    var target = card || document.getElementById('setCols');
    if (target && target.scrollIntoView) target.scrollIntoView({ block: card ? 'center' : 'start' });
    if (pendingRevealCard && card) { var hd = card.querySelector('h3'); if (hd && hd.focus) hd.focus(); }   // the heading is the focus target (tabindex -1)
    pendingReveal = ''; pendingRevealKey = ''; pendingRevealCard = '';
  }
  // Selects (and scrolls to) the category that holds a refused field.
  function revealSettingsGroup(id, key) {
    var pg = document.getElementById('page-settings');
    if (!pg || !pg.classList.contains('active')) return;
    selectSettingsCat(id, key);
    renderSettings();
  }
  function renderSettings() {
    var rail = document.getElementById('setRail'), cols = document.getElementById('setCols');
    if (!rail || !cols) return;
    hideHelp();   // TASK-1281: the rows are rebuilt below, so a popover on an old icon would point at nothing
    var q = setSearch.trim().toLowerCase();
    // TASK-2991: the rail is rebuilt below; remember the focused rail button so keyboard focus survives the rebuild
    var ae = document.activeElement, refocusCat = (ae && rail.contains(ae) && ae.dataset) ? ae.dataset.cat : null;
    var refocusLoc = !!ae && ae.id === 'locRowBtn';   // TASK-3819: the settings can come in after the location dialog closed
    rail.textContent = ''; cols.textContent = '';
    // Build the rail (one item per category that has at least one field), with
    // per-category counts and a REBOOT badge on reboot-sensitive categories.
    var firstNonEmpty = '';
    function catKeys(id) {   // TASK-1012: never render internal onboarding flags
      return keysForCat(id, q).filter(function (k) { return !SET_HIDE_ROW[k] && !boardHidesKey(k); });
    }
    function catShown(id) { return id === 'sat' ? keysForCat(id, q).length : catKeys(id).length + (id === 'system' && locCardMatches(q) ? 1 : 0); }
    SET_CATS.forEach(function (c) {
      var n = catShown(c.id);
      if (!n) return;
      if (!firstNonEmpty) firstNonEmpty = c.id;
      var ri = document.createElement('button'); ri.type = 'button'; ri.className = 'rail-item';   // TASK-2958: keyboard reachable (WCAG 2.1.1)
      var ric = document.createElement('span'); ric.className = 'ri-ic'; ric.setAttribute('aria-hidden', 'true'); ric.textContent = c.icon; ri.appendChild(ric);
      var rlb = document.createElement('span'); rlb.className = 'ri-lbl'; rlb.textContent = catShort(c); rlb.title = catTitle(c); ri.appendChild(rlb);
      if (c.reboot) {   // TASK-2960: a dot in the rail; the full REBOOT badge stays in the category header and on the rows
        var rrb = document.createElement('span'); rrb.className = 'ri-reboot'; rrb.setAttribute('role', 'img');
        var pc = powerCut ? '_powercut' : '';
        rrb.title = t('settings.reboot_title' + pc); rrb.setAttribute('aria-label', t('settings.reboot_aria' + pc)); ri.appendChild(rrb);
      }
      var cnt = document.createElement('span'); cnt.className = 'cnt'; cnt.textContent = n; ri.appendChild(cnt);
      ri.addEventListener('click', function () { setActiveCat = c.id; renderSettings(); });
      ri.dataset.cat = c.id;
      rail.appendChild(ri);
    });
    // When searching, show every matching category at once; otherwise show the one
    // active category (mockup's show-one-at-a-time behaviour).
    var showCats;
    if (q) { showCats = SET_CATS.filter(function (c) { return catShown(c.id); }).map(function (c) { return c.id; }); }
    else {
      var active = setActiveCat && catShown(setActiveCat) ? setActiveCat : firstNonEmpty;
      setActiveCat = active;
      showCats = active ? [active] : [];
      var act = rail.querySelector('.rail-item[data-cat="' + active + '"]'); if (act) { act.classList.add('active'); act.setAttribute('aria-current', 'true'); }
    }
    if (refocusCat) { var rf = rail.querySelector('.rail-item[data-cat="' + refocusCat + '"]'); if (rf) rf.focus(); }   // TASK-2991
    showCats.forEach(function (id) {
      var c = catById(id); if (!c) return;
      var keys = catKeys(id);
      // category header (title + REBOOT + description)
      var head = document.createElement('div');
      var title = document.createElement('div'); title.className = 'set-cat-title';
      title.appendChild(document.createTextNode(c.icon + ' ' + catTitle(c) + ' '));
      if (c.reboot) title.appendChild(rebootBadge());
      head.appendChild(title);
      if (c.desc) { var d = document.createElement('div'); d.className = 'cat-desc'; d.textContent = catDesc(c); head.appendChild(d); }
      cols.appendChild(head);
      // masonry container; cards grouped by sub-group
      var wrap = document.createElement('div'); wrap.className = 'set-cards';
      if (id === 'sat') { wrap.appendChild(satMovedCard()); cols.appendChild(wrap); return; }   // TASK-1211
      var bySub = {}; var subOrder = [];
      keys.forEach(function (k) { var s = subFor(k); if (!(s in bySub)) { bySub[s] = []; subOrder.push(s); } bySub[s].push(k); });
      if (!q && subOrder.length <= 2) wrap.classList.add('set-cards--few');   // TASK-2960: at most 2 cards, no search: one column
      subOrder.forEach(function (s) {
        var card = document.createElement('section'); card.className = 'set-group';
        if (s) { var h = document.createElement('h3'); h.textContent = groupT(s); card.appendChild(h); }
        bySub[s].forEach(function (k) {
          card.appendChild(settingRow(k));
          if (k === 'boardmode' && boardBannerShown()) card.appendChild(boardBanner());   // TASK-3525, ADR-357 item 5
        });
        wrap.appendChild(card);
      });
      // TASK-985: give the Webhook group an inline Send-test-call action. renderSettings
      // rebuilds #setCols on every render, so the row is re-appended here (not once) —
      // the webhook category has a single set-group (no sub-groups).
      if (id === 'webhook') {
        var whCard = wrap.querySelector('.set-group');
        if (whCard) whCard.appendChild(webhookTestRow());
      }
      if (id === 'system' && locCardOn() && (!q || locCardMatches(q))) wrap.appendChild(locCard());   // TASK-3346: the one place to change the location
      if (id === 'system' && rtelCardShown()) wrap.appendChild(rtelCard());   // TASK-3940: remote telemetry, with the registration block in the same card when it applies; none without PSRAM
      if (id === 'system' && regKnown(setData) && !rtelCardShown()) wrap.appendChild(regCard());   // TASK-3835: on every board; TASK-3940: alone when there is no telemetry card
      cols.appendChild(wrap);
    });
    if (refocusLoc) { var lb = document.getElementById('locRowBtn'); if (lb) lb.focus({ preventScroll: true }); }
    if (rtel && document.getElementById('telIdHint')) { showTelId(); rtelIdSync(); }
    if (bleData) renderBleCard();
    renderSatSettings();
    updateSaveBar();
    consumeReveal();
  }
  // TASK-1211: Settings keeps a pointer card for the SAT category; the fields render on
  // the SAT page (renderSatSettings), with the same rows, dirty state and save path.
  function satMovedCard() {
    var card = document.createElement('section'); card.className = 'set-group';
    var p = document.createElement('p'); p.className = 'cat-desc';
    p.textContent = t('settings.sat_moved');
    var b = document.createElement('button'); b.type = 'button'; b.className = 'tbtn'; b.textContent = t('settings.sat_open_btn');
    // TASK-3345: open the SAT Settings tab itself (not only the SAT page, which may show another view), and put the focus on the rail so
    // it does not stay on this page's hidden button
    b.addEventListener('click', function () {
      showPage('sat'); satShowView('settings');
      var a = document.querySelector('#satSetRail .rail-item.active'); if (a) a.focus();
    });
    card.appendChild(p); card.appendChild(b);
    return card;
  }
  // TASK-1737 (Robert 2026-11-08): with SAT off every SAT setting is greyed out and locked; the
  // Enable switch (#satEnable, which saves at once) and Re-run setup stay usable, and non-SAT
  // settings stay editable. The lock follows SAT's enabled setting (settings.sat.bEnabled), not the
  // fallback takeover: during a takeover the home dial controls (sat.owns) but these stay locked.
  // Source: the latest sat/status answer from either poller (satEnabledLive), else the stored
  // satenabled. Switching SAT on unlocks as soon as the switch has saved and sat/status answered.
  function satOffNote() { return t('settings.sat_off_note'); }
  var satEnabledLive = null;
  function satIsOn() {
    if (satEnabledLive !== null) return satEnabledLive;
    return !!(setData && setData.satenabled && ('' + setData.satenabled.value) === 'true');
  }
  function noteSatEnabled(en) {
    if (en === undefined) return;
    satEnabledLive = !!en;
    applySatLock();
  }
  function satLockedKey(k) { return k !== 'satenabled' && catFor(k) === 'sat' && !satIsOn(); }
  // The SAT page's own controls that change a SAT setting. satDhwSlider and satSim are enabled by
  // their own render rule, so unlocking leaves them to it.
  var SAT_LOCK_IDS = ['satUp', 'satDown', 'satDhwEnabled', 'satDhwEnable', 'satMaxSlider', 'satModSlider'];
  var SAT_LOCK_RENDERED = ['satDhwSlider', 'satSim'];
  var satLockShown = null;
  function applySatLock() {
    var off = !satIsOn();
    SAT_LOCK_IDS.forEach(function (id) { var e = document.getElementById(id); if (e) e.disabled = off; });
    if (off) SAT_LOCK_RENDERED.forEach(function (id) { var e = document.getElementById(id); if (e) e.disabled = true; });
    document.querySelectorAll('#satPresets .sat-preset').forEach(function (b) { b.disabled = off; });
    var offHint = document.getElementById('satDialOffHint'); if (offHint) offHint.hidden = !off;   // TASK-2958: why the dial does nothing
    if (satLockShown !== off) { satLockShown = off; if (setData) renderSatSettings(); }
  }
  // TASK-3284: every SAT setting, in bands of set-group cards on the SAT Settings tab. A SAT key that no card lists
  // lands in a last 'Other' card, so a new firmware setting is never hidden.
  function satSimRow() {
    var row = document.createElement('div'); row.className = 'srow'; row.dataset.key = 'satsimulation';
    var lbl = document.createElement('div'); lbl.className = 'slbl';
    lbl.appendChild(document.createTextNode(labelFor('satsimulation')));
    addHelpIcon(lbl, 'satsimulation');
    var hs = document.createElement('span'); hs.className = 'shint'; hs.id = 'satSimRowHint';
    hs.textContent = (satLastData && satLastData.sim_available === false) ? t('tools.sat_sim_unavailable') : '';
    lbl.appendChild(hs);
    row.appendChild(lbl);
    var cb = document.createElement('input'); cb.type = 'checkbox'; cb.className = 'sw'; cb.id = 'satSim';
    var on = satLastData ? !!satLastData.simulation : (curVal('satsimulation') === 'true' || curVal('satsimulation') === '1');
    cb.checked = on;
    var avail = !(satLastData && satLastData.sim_available === false);
    cb.disabled = !satIsOn() || (!avail && !on);
    // the one simulation switch: the SAT route refuses it while a boiler is on the bus (restAPI.ino, TASK-795)
    cb.addEventListener('change', function () {
      satSimPending = true;
      satPost('settings/simulation', cb.checked ? '1' : '0')
        .then(function () { satSimPending = false; setTimeout(fetchSatPage, 300); })
        .catch(function () { satSimPending = false; cb.checked = !!(satLastData && satLastData.simulation); txt('satSimHint', t('tools.sat_sim_change_failed')); });
    });
    row.appendChild(cb);
    return row;
  }
  function satRenderLearned() {
    var m = setData && setData.satthermalcoeff;
    satKv('satLearnedKv', m ? [[t('tools.kv_thermal_coeff'), '' + m.value]] : []);
  }
  // TASK-3345: the one layout function of the SAT Settings tab. Per topic: its cards (a card keeps only the rows that exist and are
  // shown for the chosen appliance type), the number of rows (the Location dialog row and the Simulation switch row count), and a
  // map of every shown key to its topic. The rail, the topic on show, the counts, the unsaved dots and satOpenSetting all read it.
  function satTopicModel() {
    var placed = {}, keyTopic = {};
    var topics = SAT_TOPICS.map(function (tp) {
      var cards = [], n = 0;
      tp[5].forEach(function (g) {
        var keys = g[1].filter(function (k) {
          if (k === 'satsimulation') { placed[k] = 1; return false; }   // its own switch row
          if (setData[k] && !satFieldShown(k)) { placed[k] = 1; return false; }   // TASK-1529, not into 'Other'
          return setData[k] && !SET_HIDE_ROW[k];
        });
        var loc = g[0] === 'Weather' && locCardOn();   // TASK-3346: the pointer row; not a setting, so not counted
        var sim = g[0] === 'Simulation' && !!setData.satsimulation;
        if (!keys.length && !loc && !sim) return;
        cards.push({ title: g[0], keys: keys, loc: loc, sim: sim });
        keys.forEach(function (k) { placed[k] = 1; keyTopic[k] = tp[0]; });
        if (loc) { keyTopic.satweatherlat = tp[0]; keyTopic.satweatherlon = tp[0]; keyTopic.locationlat = tp[0]; keyTopic.locationlon = tp[0]; }
        if (sim) keyTopic.satsimulation = tp[0];
        n += keys.length + (sim ? 1 : 0);
      });
      return { def: tp, id: tp[0], cards: cards, n: n };
    });
    var rest = Object.keys(setData).filter(function (k) {
      return catFor(k) === 'sat' && !placed[k] && !SAT_NOT_IN_FORMS[k] && !SET_HIDE_ROW[k];
    });
    if (rest.length) {
      var last = topics[topics.length - 1];
      last.cards.push({ title: 'Other', keys: rest, loc: false, sim: false });
      last.n += rest.length;
      rest.forEach(function (k) { keyTopic[k] = last.id; });
    }
    return { topics: topics, keyTopic: keyTopic };
  }
  // The topic that holds a key. Without settings (cold start) or for a key no card shows: the topic its card is listed in, else Extras.
  function satTopicOf(key) {
    var hit = setData ? satTopicModel().keyTopic[key] : null;
    if (hit) return hit;
    for (var i = 0; i < SAT_TOPICS.length; i++) {
      var cards = SAT_TOPICS[i][5];
      for (var c = 0; c < cards.length; c++) {
        if (cards[c][1].indexOf(key) >= 0) return SAT_TOPICS[i][0];
      }
    }
    return 'extras';
  }
  function satTopicShort(tp) { return t(tp[3] || tp[2]); }
  // A dot with a text alternative on every rail item whose topic holds an unsaved edit. The save bar counts the edits of every
  // page, so only SAT keys count here. Called from updateSaveBar and from the render.
  function satRailDirty(model) {
    var rail = document.getElementById('satSetRail');
    if (!rail || !setData) return;
    model = model || satTopicModel();
    var dirty = {};
    Object.keys(setDirty).forEach(function (k) { if (catFor(k) === 'sat' && model.keyTopic[k]) dirty[model.keyTopic[k]] = 1; });
    rail.querySelectorAll('.rail-item').forEach(function (ri) {
      var dot = ri.querySelector('.ri-dirty'), on = !!dirty[ri.dataset.topic];
      if (on && !dot) {
        dot = document.createElement('span'); dot.className = 'ri-dirty'; dot.setAttribute('role', 'img');
        dot.title = t('h_mon.sat_topic_dirty'); dot.setAttribute('aria-label', t('h_mon.sat_topic_dirty'));
        ri.insertBefore(dot, ri.querySelector('.cnt'));
      } else if (!on && dot) ri.removeChild(dot);
    });
  }
  function renderSatSettings() {
    var host = document.getElementById('satSetL4'), rail = document.getElementById('satSetRail');
    if (!host || !rail) return;
    hideHelp();   // TASK-1281
    // The tab is rebuilt by several callers (a settings fetch, the SAT lock flipping, a language change, four markDirty keys), so the
    // focus and the scroll position are kept: the focused rail item, or the control inside the focused row (by its place in the row)
    var ae = document.activeElement, keep = null, sy = window.scrollY;
    if (ae && ae !== document.body) {
      if (rail.contains(ae) && ae.dataset && ae.dataset.topic) keep = { topic: ae.dataset.topic };
      else if (host.contains(ae) && ae.closest && ae.closest('.srow[data-key]')) {
        var kr = ae.closest('.srow[data-key]'), fo = kr.querySelectorAll('input, select, button, textarea');
        keep = { key: kr.dataset.key, idx: [].indexOf.call(fo, ae), selS: ae.selectionStart, selE: ae.selectionEnd };
      }
    }
    var model = satTopicModel();
    var shown = model.topics.filter(function (tp) { return tp.n > 0; });
    if (shown.length && !shown.some(function (tp) { return tp.id === satTopic; })) satTopic = shown[0].id;   // no rows yet: keep the topic a deep link asked for
    // the rail: one button per topic that has rows
    rail.textContent = '';
    rail.hidden = !shown.length;
    shown.forEach(function (tp) {
      var ri = document.createElement('button'); ri.type = 'button'; ri.className = 'rail-item'; ri.dataset.topic = tp.id;
      var ric = document.createElement('span'); ric.className = 'ri-ic'; ric.setAttribute('aria-hidden', 'true'); ric.textContent = tp.def[1]; ri.appendChild(ric);
      var rlb = document.createElement('span'); rlb.className = 'ri-lbl'; rlb.textContent = satTopicShort(tp.def); rlb.title = t(tp.def[2]); ri.appendChild(rlb);
      var cnt = document.createElement('span'); cnt.className = 'cnt'; cnt.textContent = tp.n; ri.appendChild(cnt);
      if (tp.id === satTopic) { ri.classList.add('active'); ri.setAttribute('aria-current', 'true'); }
      ri.addEventListener('click', function () { satTopic = tp.id; renderSatSettings(); });   // no request: the rows come from setData
      rail.appendChild(ri);
    });
    satRailDirty(model);
    // the topic on show: header, then its cards
    host.textContent = '';
    if (!satIsOn()) { var note = document.createElement('p'); note.className = 'cat-desc'; note.textContent = satOffNote(); host.appendChild(note); }
    var act = shown.filter(function (tp) { return tp.id === satTopic; })[0];
    if (act) {
      var head = document.createElement('div');
      var title = document.createElement('div'); title.className = 'set-cat-title'; title.textContent = act.def[1] + ' ' + t(act.def[2]);
      head.appendChild(title);
      var desc = document.createElement('div'); desc.className = 'cat-desc'; desc.textContent = t(act.def[4]); head.appendChild(desc);
      host.appendChild(head);
      var wrap = document.createElement('div'); wrap.className = 'set-cards';
      if (act.cards.length <= 2) wrap.classList.add('set-cards--few');   // as the Settings page: one or two cards fill a column
      act.cards.forEach(function (c) {
        var card = document.createElement('section'); card.className = 'set-group';
        var h = document.createElement('h3'); h.textContent = groupT(c.title); card.appendChild(h);
        var dk = SAT_GROUP_DESC[c.title];   // TASK-3014: a one-line explanation under the heading
        if (dk) { var dp = document.createElement('p'); dp.className = 'set-group-desc'; dp.textContent = t(dk); card.appendChild(dp); }
        if (c.loc) card.appendChild(satLocPointerRow());
        if (c.sim) card.appendChild(satSimRow());
        c.keys.forEach(function (k) { card.appendChild(settingRow(k)); });
        wrap.appendChild(card);
      });
      host.appendChild(wrap);
    }
    satRenderLearned();
    if (keep) {
      var tgt = null;
      if (keep.topic) tgt = rail.querySelector('.rail-item[data-topic="' + keep.topic + '"]');
      else {
        var rr = host.querySelector('.srow[data-key="' + keep.key + '"]');
        if (rr && keep.idx >= 0) tgt = rr.querySelectorAll('input, select, button, textarea')[keep.idx];
      }
      if (tgt && !tgt.disabled) {
        tgt.focus({ preventScroll: true });
        if (keep.selS != null && tgt.setSelectionRange) { try { tgt.setSelectionRange(keep.selS, keep.selE); } catch (e) { /* not a text field */ } }
      }
    }
    if (Math.abs(window.scrollY - sy) > 2) window.scrollTo(0, sy);
  }
  // ---------- TASK-3730 boiler power helpers ----------
  // Text of a kW box. A comma counts as a decimal point; anything else than a plain number is NaN.
  function satKwParse(v) {
    var s = ('' + (v == null ? '' : v)).trim().replace(',', '.');
    return /^\d+(\.\d+)?$/.test(s) ? parseFloat(s) : Number.NaN;
  }
  // The line under a boiler row. which: 'max' or 'min'; d: the sat/status answer, or null when there is none.
  // null = firmware without these fields: no line.
  function satPwrInUse(which, d) {
    if (!d) return t('sat.pwr_in_use_none', { value: '—' });
    var v = d['power_' + which + '_kw'], src = d['power_' + which + '_source'];
    if (v === undefined || src === undefined) return null;
    var key = src === 'setting' ? 'sat.pwr_src_setting' : src === 'boiler' ? 'sat.pwr_src_boiler' : which === 'max' ? 'sat.pwr_src_default' : 'sat.pwr_src_estimate';
    return t('sat.pwr_in_use', { value: Number(v).toFixed(1), source: t(key) });
  }
  // The status answer carries floats with up to 6 decimals (28.3 arrives as 28.299999).
  function satKw1(v) { return Math.round(Number(v || 0) * 10) / 10; }
  function satPwrMinHigh(typed, d) {
    return !!(d && d.power_max_kw > 0 && satKwParse(typed) > satKw1(d.power_max_kw));
  }
  // TASK-3783: what the boiler itself reports (MsgID 15) in kW, 0 when it does not. It wins over the setting (TASK-3784),
  // so the page shows it read-only and never writes it: the firmware stores it.
  function satPwrReported(which, d) { return satKw1(d && d['power_' + which + '_boiler_kw']); }
  // Wizard state from a sat/status answer: 24 (maximum) and 0 (minimum) mean "not filled in".
  function satOnbBoilerPrefill(d) {
    var max = satKw1(d.boiler_capacity), min = satKw1(d.boiler_min_power);
    var maxSet = max > 0 && max !== 24, minSet = min > 0;
    return { pmax: maxSet ? '' + max : '', pmaxUnk: !maxSet, pmin: minSet ? '' + min : '', pminUnk: !minSet, stored: { max: max, min: min } };
  }
  function satOnbBoilerValue(text, unknown, fallback) {
    return (unknown || ('' + text).trim() === '') ? fallback : satKwParse(text);
  }
  function satOnbBoilerCheck(s) {
    var max = satPwrReported('max', s.pwrStatus) ? null : satOnbBoilerValue(s.pmax, s.pmaxUnk, null);
    var min = satPwrReported('min', s.pwrStatus) ? null : satOnbBoilerValue(s.pmin, s.pminUnk, null);
    var maxBad = max !== null && !(max >= 1 && max <= 100), minBad = min !== null && !(min >= 0.1 && min <= 100);
    return { ok: !maxBad && !minBad, maxBad: maxBad, minBad: minBad, warn: !maxBad && !minBad && min !== null && min > satOnbBoilerTop(s) };
  }
  // The maximum that counts: what the boiler reports, else the typed one, else 24.
  function satOnbBoilerTop(s) { return satPwrReported('max', s.pwrStatus) || satOnbBoilerValue(s.pmax, s.pmaxUnk, 24); }
  // The settings Finish writes: per box, only what differs from the stored value. While the stored value of a box is
  // not known, only a box the user touched is written, so a failed request never replaces a typed value.
  // "I don't know" is 24 (not set) for the maximum and 20 % of the maximum for the minimum (Robert, TASK-3783).
  function satOnbBoilerWrites(s) {
    var kv = [];
    [['max', 'satboilercapacity', s.pmax, s.pmaxUnk, 24], ['min', 'satboilerminpower', s.pmin, s.pminUnk, satKw1(satOnbBoilerTop(s) * 0.2)]].forEach(function (f) {
      if (satPwrReported(f[0], s.pwrStatus)) return;
      var val = satOnbBoilerValue(f[2], f[3], f[4]), had = s.stored ? s.stored[f[0]] : undefined;
      if (had === undefined ? !!s.touched[f[0]] : val !== had) kv.push([f[1], '' + val]);
    });
    return kv;
  }
  // Fill the boxes nobody touched from a prefill; what was saved in this session (stored) wins over it.
  function satOnbBoilerAdopt(s, pre) {
    ['max', 'min'].forEach(function (w) {
      if (s.stored && s.stored[w] !== undefined) return;
      if (!s.touched[w]) { s['p' + w] = pre['p' + w]; s['p' + w + 'Unk'] = pre['p' + w + 'Unk']; }
      (s.stored = s.stored || {})[w] = pre.stored[w];
    });
  }
  // Start over: the boxes show what is stored now; nothing counts as touched.
  function satOnbBoilerRestart(s) {
    var had = s.stored || {}, pre = satOnbBoilerPrefill({ boiler_capacity: had.max, boiler_min_power: had.min });
    s.touched = {}; s.pmax = pre.pmax; s.pmaxUnk = pre.pmaxUnk; s.pmin = pre.pmin; s.pminUnk = pre.pminUnk;
  }
  // ---------- end TASK-3730 helpers ----------
  // The two boiler rows in SAT Settings carry a line with the value in use. satPwrSeq/satPwrWait keep an answer that
  // was asked before a save from showing the old value next to the new one.
  var satPwrSeq = 0, satPwrWait = false, satPwrFailed = false;
  function satPwrPaint(root) {
    var d = (satPwrWait || satPwrFailed) ? null : satLastData;
    var lines = (root || document).querySelectorAll('[data-pwr]');
    for (var i = 0; i < lines.length; i++) {
      var txt = satPwrInUse(lines[i].getAttribute('data-pwr'), d);
      lines[i].textContent = txt || ''; lines[i].hidden = txt === null;
    }
    var warns = (root || document).querySelectorAll('[data-pwr-warn]');
    for (var j = 0; j < warns.length; j++) warns[j].hidden = satPwrReported('min', satLastData) > 0 || !satPwrMinHigh(curVal('satboilerminpower'), d);
    ['satboilercapacity', 'satboilerminpower'].forEach(function (k) { satPwrLock(root, k); });
  }
  // TASK-3783: while the boiler reports a value its row shows that value and cannot be edited. An edit that was not saved
  // yet is dropped: it would never be used.
  // satPwrHeld: the boiler reported this value since the last look. When the report ends the setting is the value that the firmware saved
  // meanwhile (TASK-3784), also when the row is not on the page at that moment (TASK-3795).
  var satPwrHeld = {};
  function satPwrLock(root, k) {
    var row = root && root.dataset && root.dataset.key ? root : (root || document).querySelector('.srow[data-key="' + k + '"]');
    var inp = row && row.dataset.key === k ? row.querySelector('input') : null, rep = satPwrReported(k === 'satboilercapacity' ? 'max' : 'min', satLastData);
    if (row && row.dataset.key !== k) return;   // called for the other row
    if (rep > 0) satPwrHeld[k] = true;
    else if (satPwrHeld[k]) {
      satPwrHeld[k] = false;
      var now = satLastData && satLastData[k === 'satboilercapacity' ? 'boiler_capacity' : 'boiler_min_power'];
      if (now !== undefined && now !== null && setData[k]) setData[k].value = satKw1(now);
    }
    if (!inp) return;
    if (rep > 0) {
      if (fieldDirty(k)) { delete setDirty[k]; row.classList.remove('dirty'); updateSaveBar(); }
      inp.readOnly = true; inp.style.opacity = '.55'; inp.value = rep.toFixed(1);
    } else if (inp.readOnly) {
      inp.readOnly = false; inp.style.opacity = ''; inp.value = curVal(k);
    }
  }
  function satBoilerRowExtras(k, lbl, row) {
    var line = document.createElement('span'); line.className = 'shint'; line.setAttribute('data-pwr', k === 'satboilercapacity' ? 'max' : 'min');
    lbl.appendChild(line);
    if (k === 'satboilerminpower') {
      var warn = document.createElement('span'); warn.className = 'shint satpwr-warn'; warn.setAttribute('role', 'status'); warn.setAttribute('data-pwr-warn', '');
      warn.textContent = t('sat.pwr_min_high'); warn.hidden = true; lbl.appendChild(warn);
      row.addEventListener('input', function () { satPwrPaint(row); });
    }
    satPwrPaint(row);
  }
  function settingRow(k) {
    var meta = setData[k], type = meta.type || 's';
    var row = document.createElement('div'); row.className = 'srow' + (fieldDirty(k) ? ' dirty' : '');
    row.dataset.key = k;
    var lbl = document.createElement('div'); lbl.className = 'slbl';
    lbl.appendChild(document.createTextNode(labelFor(k)));
    addHelpIcon(lbl, k);   // TASK-1281
    var hint = hintFor(k);
    if (hint) { var hs = document.createElement('span'); hs.className = 'shint'; hs.id = 'shint-' + k; hs.textContent = hint; lbl.appendChild(hs); }
    if (k === 'otdmode') otdRunningNote(lbl, row);   // TASK-1702
    row.appendChild(lbl);
    var input;
    if (type === 'b') {
      input = document.createElement('input'); input.type = 'checkbox'; input.className = 'sw';
      input.checked = curVal(k) === 'true' || curVal(k) === '1';
      input.addEventListener('change', function () {
        markDirty(k, input.checked ? 'true' : 'false', row);
        if (k === 'otdenableslave') otdRunningRefresh();   // it decides whether master mode can start (ADR-376)
        if (k === 'ethstaticip' && input.checked) ipPrefill(true);   // TASK-1230: DHCP -> static
      });
    } else if (type === 'r') {
      input = document.createElement('input'); input.type = 'text'; input.value = curVal(k); input.disabled = true;
    } else if (ENUM_OPTS[k]) {
      input = document.createElement('select');
      var cv = '' + curVal(k);
      if (k === 'satsource' && satHpLongCycle()) cv = '4';   // TASK-1542: heat pump + 10800 s shows as the experimental type
      // Match the current value against the option set. Numeric enums store "2";
      // string enums store the literal value. Try raw first, then int-normalised —
      // the old parseInt-only path coerced every string enum to the 0th option.
      var hasRaw = ENUM_OPTS[k].some(function (o) { return ('' + o[0]) === cv; });
      var cvInt = '' + parseInt(cv, 10);
      var hasInt = !hasRaw && cv !== '' && ENUM_OPTS[k].some(function (o) { return ('' + o[0]) === cvInt; });
      ENUM_OPTS[k].forEach(function (o) {
        // TASK-1557 (entry 228): 60 min is for a heat pump only; a hybrid keeps 1800 or 2400 s (entry 188)
        if (k === 'sathpcycle' && o[0] === 3600 && setData.satsource && curVal('satsource') === '3') return;
        // TASK-1716 (Robert): bypass and loopback are service modes (REST/command only); the
        // selector offers them only when one is the stored mode, so that stays visible as is.
        var svc = k === 'otdmode' && OTD_SERVICE_MODES[o[0]];
        if (svc && ('' + o[0]) !== cv) return;
        var opt = document.createElement('option'); opt.value = '' + o[0]; opt.textContent = svc ? t('settings.enum_service_mode', { label: o[1] }) : o[1]; input.appendChild(opt);
      });
      // Preserve an out-of-list current value as its own option so a custom setting
      // (e.g. a timezone not in the list) is never silently dropped to the 0th entry.
      if (!hasRaw && !hasInt && cv !== '') {
        var cur = document.createElement('option'); cur.value = cv; cur.textContent = t('settings.enum_current', { value: cv }); input.appendChild(cur);
      }
      input.value = hasRaw ? cv : hasInt ? cvInt : cv;
      var prevSel = input.value;
      input.addEventListener('change', function () {
        // TASK-1230: board mode is the one select whose wrong value bricks the gateway.
        // TASK-3709: the value being chosen counts too, the flag is still false before DIYLESS is stored
        if (k === 'boardmode' && input.value !== '' + setData[k].value &&
            !confirm(t(powerCut || (input.value === '4' && diylessModule(boardModuleKind)) ? 'settings.confirm_boardmode_powercut' : 'settings.confirm_boardmode'))) {
          input.value = prevSel; return;
        }
        // TASK-1542, entry 204 (Robert): the experimental on/off heat-pump type on radiators needs a confirmed second warning.
        if (k === 'satsource' && input.value === '4' && setData.satsystem && curVal('satsystem') === '1' &&
            !confirm(t('settings.confirm_no_buffer'))) {
          input.value = prevSel; return;
        }
        prevSel = input.value;
        markDirty(k, input.value, row);
        if (k === 'otdmode' && (otdMasterWaits(input.value) || row.querySelector('[data-otdrun="waits"]'))) otdRunningRefresh();
      });
    } else {
      input = document.createElement('input');
      // TASK-3733: a whole number is typed in a text field too. A number field drops a comma before the page sees it
      // (Chrome in English turns a typed "45,5" into 455), so saveSettings() could not refuse it.
      input.type = (type === 'p') ? 'password' : 'text';
      if (type === 'i') input.inputMode = 'numeric';
      input.value = curVal(k);
      if (type === 'p') input.placeholder = '••••••••';
      if (NOTSET_PIN_KEYS[k]) input.placeholder = t('settings.pin_not_set');   // TASK-3120
      if (meta.maxlen > 0) input.maxLength = meta.maxlen;
      var isIp = IP_KEY_RE.test(k), wasEmpty = input.value.trim() === '';
      input.addEventListener('input', function () {
        markDirty(k, input.value, row);
        if (!isIp) return;
        // TASK-1230: flag a bad octet while typing; the save gate blocks it.
        var e = input.value.trim() && ipv4Err(input.value);
        input.style.borderColor = e ? 'var(--hot,#c33)' : ''; input.title = e || '';
        // Typing into an empty Wi-Fi static IP is the switch to static: fill the rest once.
        if (k === 'wifistaticip' && wasEmpty && input.value.trim()) { wasEmpty = false; ipPrefill(false); }
      });
    }
    if (satLockedKey(k)) { input.disabled = true; row.style.opacity = '0.55'; row.title = satOffNote(); }   // TASK-1737
    if (k === 'satbleenable') bleLockSwitch(input, row);   // TASK-2025: no PSRAM, the switch cannot be touched
    input.setAttribute('aria-label', labelFor(k));   // TASK-3525: every control has a name (WCAG 4.1.2)
    if (hint) input.setAttribute('aria-describedby', 'shint-' + k + (k === 'boardmode' && boardBannerShown() ? ' boardBanner' : ''));   // TASK-3819: the notice under the row
    row.appendChild(input);
    if (k === 'satboilercapacity' || k === 'satboilerminpower') satBoilerRowExtras(k, lbl, row);   // TASK-3730; needs the input in the row (TASK-3783)
    return row;
  }
  // TASK-985/1230: Webhook test actions, appended to the Webhook settings group by
  // renderSettings(). POST /api/v2/webhook/test?state=on|off (restAPI.ino:966-984) is
  // fire-and-forget: it returns {"status":"ok"} at once and sends the SAVED ON or OFF
  // URL/payload from its own FreeRTOS task. The remote server's HTTP result is not
  // exposed, so the status line reports the endpoint's ack + a local timestamp.
  function webhookTestRow() {
    var wrap = document.createElement('div'); wrap.className = 'wh-actions';
    var status = document.createElement('span'); status.className = 'wh-status';
    status.textContent = t('settings.wh_not_fired');
    var btns = ['on', 'off'].map(function (st) {
      var b = document.createElement('button'); b.type = 'button'; b.className = 'tbtn';
      b.textContent = t('settings.wh_send_test', { state: t(st === 'on' ? 'home.on' : 'home.off') });
      b.title = t('settings.wh_send_title', { state: t(st === 'on' ? 'home.on' : 'home.off') });
      b.addEventListener('click', function () { fire(st); });
      wrap.appendChild(b);
      return b;
    });
    wrap.appendChild(status);
    function done(cls, msg) {
      btns.forEach(function (b) { b.disabled = false; });
      status.className = 'wh-status' + cls; status.textContent = msg;
    }
    function fire(st) {
      // UX gate only (the firmware fires regardless of bEnabled): block when the enable
      // checkbox is present and unchecked; an absent one (search filter) proceeds.
      var en = document.querySelector('#setCols .srow[data-key="webhookenable"] input.sw');
      if (en && !en.checked) { done('', t('settings.wh_disabled')); return; }
      btns.forEach(function (b) { b.disabled = true; });   // one test call in flight at a time
      status.className = 'wh-status'; status.textContent = t('settings.wh_sending', { state: t(st === 'on' ? 'home.on' : 'home.off') });
      // credentials:'same-origin' so HTTP Basic-Auth + CSRF same-origin (ADR-056) hold.
      fetch(APIGW + 'v2/webhook/test?state=' + st, { method: 'POST', credentials: 'same-origin' })
        .then(function (r) {
          if (r.status === 401 || r.status === 403) { done('', t('settings.wh_auth', { status: r.status })); return; }
          if (!r.ok) { done('', t('settings.wh_error_http', { status: r.status })); return; }
          return r.text().then(function (body) {
            var ack = 'ok';
            try { var j = JSON.parse(body); if (j && j.status) ack = j.status; }
            catch (e) { /* non-JSON ack still counts as sent */ }
            done(' ok', t('settings.wh_sent', { state: t(st === 'on' ? 'home.on' : 'home.off'), ack: ack, time: new Date().toTimeString().slice(0, 8) }));
          });
        })
        .catch(function (e) { done('', t('settings.wh_error', { message: (e && e.message) ? e.message : t('settings.wh_network') })); });
    }
    return wrap;
  }
  // TASK-1230: static-IP safety. A typo in a static IP locks the user out until an AP
  // reset, so every octet is checked before the save posts anything.
  var IP_KEY_RE = /^(wifistaticip|wifisubnet|wifigateway|wifidns[12]|ethipaddress|ethsubnet|ethgateway|ethdns)$/;
  // '' when s is a dotted quad of four 0-255 numbers, else the reason.
  function ipv4Err(s) {
    var p = ('' + s).trim().split('.');
    if (p.length !== 4) return t('settings.ip_err_format');
    for (var i = 0; i < 4; i++) {
      if (!/^\d{1,3}$/.test(p[i]) || +p[i] > 255) return t('settings.ip_err_octet', { n: i + 1, value: p[i] });
    }
    return '';
  }
  // TASK-3733: the text to post for an edited number field, or null when it is not a number. A decimal comma becomes a
  // point: the firmware before this task read "0,69" as 0. type: 'f' a decimal number, 'i' a whole number.
  function numText(type, v) {
    var s = ('' + v).trim();
    if (type === 'i') return /^[+-]?\d+$/.test(s) ? s : null;
    return /^[+-]?(\d+([.,]\d*)?|[.,]\d+)$/.test(s) ? s.replace(',', '.') : null;
  }
  // Checks each interface that is set to static: IP, mask and gateway are required, DNS
  // is optional but must be valid when filled. get(k) returns the effective value, or
  // undefined for a key the device does not expose (eth keys need Ethernet hardware).
  // Wi-Fi is static when wifistaticip is non-empty, Ethernet when ethstaticip is true.
  function ipGroupsErr(get) {
    var G = [['Wi-Fi', 'wifistaticip', { wifistaticip: 'IP address', wifisubnet: 'subnet mask', wifigateway: 'gateway', wifidns1: '', wifidns2: '' }],
             ['Ethernet', 'ethstaticip', { ethipaddress: 'IP address', ethsubnet: 'subnet mask', ethgateway: 'gateway', ethdns: '' }]];
    for (var i = 0; i < G.length; i++) {
      var on = get(G[i][1]);
      if (on === undefined || on === false || ('' + on).trim() === '' || on === 'false' || on === '0') continue;   // DHCP
      for (var k in G[i][2]) {
        var v = get(k), req = G[i][2][k];
        if (v === undefined) continue;
        v = ('' + v).trim();
        if (v === '' && !req) continue;
        var e = v === '' ? t('settings.ip_err_required') : ipv4Err(v);
        if (e) return t('settings.ip_group_err', { group: groupT(G[i][0]), field: setT('settings.ip_field_' + gSlug(req || 'DNS'), req || 'DNS'), reason: e });
      }
    }
    return '';
  }
  // Switching to static fills the still-empty fields from the current lease (device/info
  // wifi_current_* / eth_current_*, restAPI.ino:3227-3240). ipaddress is the ACTIVE
  // transport's IP, so it only seeds the IP of the interface that is active now.
  function ipPrefill(eth) {
    withDeviceInfo(function (d) {
      if (!d) return;
      var map = eth ? { ethsubnet: 'eth_current_subnet', ethgateway: 'eth_current_gateway', ethdns: 'eth_current_dns' }
                    : { wifisubnet: 'wifi_current_subnet', wifigateway: 'wifi_current_gateway', wifidns1: 'wifi_current_dns1', wifidns2: 'wifi_current_dns2' };
      if (eth && d.networkmode === 'Ethernet') map.ethipaddress = 'ipaddress';
      Object.keys(map).forEach(function (k) {
        var v = d[map[k]];
        if (!setData[k] || curVal(k).trim() !== '' || typeof v !== 'string' || v === '0.0.0.0' || ipv4Err(v)) return;
        var row = document.querySelector('#setCols .srow[data-key="' + k + '"]');
        var inp = row && row.querySelector('input');
        if (inp) inp.value = v;
        markDirty(k, v, row);
      });
    });
  }
  function markDirty(k, val, row) {
    if (satLockedKey(k)) return;   // TASK-1737: a locked SAT setting never becomes dirty
    // TASK-1542 (entry 195, Q-1527b B): "On/off heat pump, 3 h cycle (experimental)" is no firmware source of its own.
    // It is stored as satsource 2 (heat pump) with sathpcycle 10800; leaving it resets the cycle to the 1800 s default.
    if (k === 'satsource' && setData.sathpcycle) {
      var hpLong = (val === '4');
      if (hpLong) val = '2';
      if (hpLong || satHpLongCycle()) {
        var cyc = hpLong ? '10800' : '1800';
        if (('' + setData.sathpcycle.value) === cyc && !savePending('sathpcycle')) delete setDirty.sathpcycle; else setDirty.sathpcycle = cyc;
      }
    }
    // Password fields show empty; an empty value means "leave unchanged", so it is
    // never dirty and never POSTed (the GET-side value is a mask, not the secret).
    if (NOTSET_PIN_KEYS[k] && ('' + val).trim() === '') val = '-1';   // TASK-3120: cleared = not set
    var same = ('' + setData[k].value) === val && !savePending(k) && !(k === 'otdmode' && otdCanSwitch(val));   // TASK-1702, TASK-3795
    if ((isPwd(k) && val === '') || same) delete setDirty[k];
    else setDirty[k] = val;
    if (row) row.classList.toggle('dirty', fieldDirty(k));
    updateSaveBar();
    if (k === 'satsource' || k === 'satroomsource' || k === 'satexternaltemp' || k === 'satmultiarea') renderSatSettings();   // TASK-1529; TASK-3011 room-source hint
    if (k === 'satconfirmtimeout') satConfirmHintRefresh();
  }
  function updateSaveBar() {
    var n = Object.keys(setDirty).length;
    // TASK-1211: the SAT page has its own bar over the same dirty set.
    [['saveBar', 'dirtyCount'], ['satSaveBar', 'satDirtyCount']].forEach(function (ids) {
      var bar = document.getElementById(ids[0]), cnt = document.getElementById(ids[1]);
      if (cnt) cnt.textContent = n;
      txt(ids[1] + 'Sfx', t(ids[1] === 'dirtyCount' ? 'h_set.unsaved_suffix' : 'h_mon.sat_unsaved', { count: n }));
      if (bar) bar.classList.toggle('show', n > 0);
    });
    satRailDirty();
  }
  // One settings write. It fails when the gateway refuses it, closes the connection or gives no answer in time (TASK-3795).
  function postSetting(name, value) {
    var ctl = (typeof AbortController === 'function') ? new AbortController() : null, timer = 0;
    var late = new Promise(function (_, reject) {
      timer = setTimeout(function () { reject(new Error('save ' + name + ' -> no answer')); if (ctl) ctl.abort(); }, SAVE_TIMEOUT_MS);
    });
    var answer = fetch(APIGW + 'v2/settings', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: name, value: value }), signal: ctl ? ctl.signal : undefined
    });
    return Promise.race([answer, late]).then(function (r) { clearTimeout(timer); return r; }, function (e) { clearTimeout(timer); throw e; });
  }
  // TASK-3795: the redraw after a save replaces the field somebody may be typing in: give the new one the focus and the caret.
  // The SAT Settings tab does this itself (renderSatSettings).
  function redrawAfterSave() {
    var el = document.activeElement, row = (el && el.tagName === 'INPUT' && el.closest) ? el.closest('#setCols .srow[data-key]') : null, from = null, to = null;
    if (row) try { from = el.selectionStart; to = el.selectionEnd; } catch (e) { }
    renderSettings();
    var now = row ? document.querySelector('#setCols .srow[data-key="' + row.dataset.key + '"] input') : null;
    if (!now) return;
    now.focus({ preventScroll: true });
    if (from !== null) try { now.setSelectionRange(from, to); } catch (e) { }   // number fields have no caret position
  }
  function saveSettings() {
    if (setSaving) { setSaveAgain = true; return; }   // TASK-3795: one save at a time; the newer edits follow after it
    setFetchSeq++;   // TASK-1743: a settings GET still pending from before this save must not undo it
    // TASK-1737: a locked SAT setting is never saved while SAT is off. One edited while SAT was on
    // (SAT switched off since) is dropped with a message naming it, never silently.
    var dropped = [];
    Object.keys(setDirty).forEach(function (k) { if (satLockedKey(k)) { dropped.push(labelFor(k)); delete setDirty[k]; } });
    if (dropped.length) {
      document.querySelectorAll('.srow.dirty').forEach(function (r) { if (r.dataset.key && satLockedKey(r.dataset.key)) r.classList.remove('dirty'); });
      bleToast(t('settings.sat_off_not_saved', { names: dropped.join(', ') }), true, 4000);
    }
    var keys = Object.keys(setDirty);
    if (!keys.length) { updateSaveBar(); return; }
    // TASK-1230: refuse the whole save (post nothing) when an edited IP field has a bad
    // octet (any mode; stored values are not re-checked) or a static group is incomplete.
    var ipErr = '', ipCat = '', ipKey = '';
    keys.forEach(function (k) { var v = ('' + setDirty[k]).trim(); if (!ipErr && IP_KEY_RE.test(k) && v && ipv4Err(v)) { ipErr = t('settings.ip_group_err', { group: groupT(subFor(k)), field: labelFor(k), reason: ipv4Err(v) }); ipCat = catFor(k); ipKey = k; } });
    if (!ipErr) { ipErr = ipGroupsErr(function (k) { return setData[k] ? curVal(k) : undefined; }); ipCat = 'network'; }
    if (ipErr) { bleToast(ipErr, true); revealSettingsGroup(ipCat, ipKey); return; }
    // TASK-3733: refuse the whole save when a number field holds something else. Only typed fields: a select holds its own values.
    var numBad = '';
    keys.forEach(function (k) {
      var ty = setData[k] && setData[k].type;
      if ((ty !== 'f' && ty !== 'i') || ENUM_OPTS[k]) return;   // a cleared S0 pin is -1 here already
      var n = numText(ty, setDirty[k]);
      if (n !== null) setDirty[k] = n; else if (!numBad) numBad = k;
    });
    if (numBad) {
      bleToast(setData[numBad].type === 'i' ? t('settings.num_err_whole', { field: labelFor(numBad) })
        : t('settings.num_err', { field: labelFor(numBad), value: setDirty[numBad] }), true, 4000);
      revealSettingsGroup(catFor(numBad), numBad); return;
    }
    // TASK-1012: intercept satenabled false->on for a not-yet-onboarded SAT. Do NOT
    // enable now — run the wizard, which enables at Finish. Strip the key from this save.
    var satEnabling = ('satenabled' in setDirty) && ('' + setDirty.satenabled) === 'true' &&
      !(setData.satenabled && ('' + setData.satenabled.value) === 'true') && satOnbNeeded();
    if (satEnabling) { delete setDirty.satenabled; keys = Object.keys(setDirty); }
    // TASK-2025: BLE cannot be switched on without PSRAM (the firmware refuses it with 409): the key leaves this
    // save and a note says why. Before, a warning let the user accept the risk; on .61 the scanner then exhausted
    // the heap and the unit hung.
    var bleRefused = ('satbleenable' in setDirty) && ('' + setDirty.satbleenable) === 'true' && bleNoPsram();
    if (bleRefused) { delete setDirty.satbleenable; keys = Object.keys(setDirty); }
    var bleName = ('satblenameprefix' in setDirty) || ('satblenamefilteringest' in setDirty);
    keys = otdModeLast(keys);
    setSaving = {}; setSaveAgain = false;
    keys.forEach(function (k) { setSaving[k] = setDirty[k]; });
    var chain = Promise.resolve();
    keys.forEach(function (k) {
      chain = chain.then(function () {
        var sent = setSaving[k];
        if (!fieldDirty(k)) { delete setSaving[k]; return; }   // discarded, or made read-only (satPwrLock, TASK-3783), while the save ran: send the rest
        return postSetting(k, sent).then(function (r) {
          // audit fix: only treat as saved when the HTTP status is OK; a 401/403
          // (auth/CSRF) or 4xx/5xx must NOT report success or clear the dirty mark.
          if (!r.ok) throw new Error('save ' + k + ' -> HTTP ' + r.status);
          // TASK-3795: what was sent is stored now; an edit made since then stays unsaved
          if (setData[k]) setData[k].value = sent;
          delete setSaving[k];
          if (setDirty[k] === sent) delete setDirty[k];
          if (k === 'boardmode') dropDeviceInfo();   // TASK-3709: the flag follows the stored board
        });
      });
    });
    if (keys.indexOf('boardmode') >= 0) {
      // No answer: ask a few more times, or the labels and links keep the text of the old board.
      var tries = 3;
      var reread = function () { withDeviceInfo(function (d) { if (!d && tries-- > 0) setTimeout(reread, 3000); }); };
      chain.then(reread, reread);
    }
    chain.then(function () {
      setSaving = null;
      var pwrSaved = keys.indexOf('satboilercapacity') >= 0 || keys.indexOf('satboilerminpower') >= 0;   // TASK-3730
      if (pwrSaved) { satPwrSeq++; satPwrWait = true; }
      // TASK-1732: only when something was posted. A save that held only a key handed to the SAT
      // wizard (satenabled) or a refused BLE switch (satbleenable, TASK-2025) stored nothing yet.
      if (keys.length) bleToast(t('settings.saved'));
      if (keys.indexOf('webhookenable') >= 0 || keys.indexOf('satweatherenable') >= 0) clearWorkerFailIfOff();   // TASK-3690
      redrawAfterSave();
      updateSaveBar();
      if (pwrSaved) fetchSatPage();
      if (bleName) bleAction('rescan');   // TASK-1231: re-apply the name filter (classic parity)
      if (satEnabling) startSatOnboarding('enable');   // TASK-1012: wizard owns the actual enable
      if (bleRefused) bleToast(t('values.ble_needs_psram'), true, 5000);   // TASK-2025
      if (setSaveAgain) saveSettings();
    }).catch(function () {
      setSaving = null; setSaveAgain = false;
      document.querySelectorAll('.srow.dirty').forEach(function (r) { if (!fieldDirty(r.dataset.key)) r.classList.remove('dirty'); });
      updateSaveBar();
      bleToast(t('settings.save_failed'), true, 2500);   // TASK-1254: red error variant
    });
  }
  function discardSettings() { setDirty = {}; renderSettings(); }

  // ---------- Settings > BLE sensor roster (GET/POST /api/v2/sat/ble/*) ----------
  var bleData = null, blePollTimer = null;
  // TASK-3691 (ADR-365 point 5): scan_state in the discovery answer says why a search runs or not. Firmware before beta.845 does not
  // send it; the card then works as it always did. bleAsked: Rescan was pressed and the polls do not know the outcome yet.
  var bleAsked = 0, BLE_ASK_MS = 10000;
  function bleStateLine(s) {
    if (s === 'starting' || (s === 'idle' && bleAsked)) return t('values.ble_state_starting');
    if (s === 'low_memory') return t('values.ble_state_low_memory');
    if (s === 'failed') return t('values.ble_state_failed');
    if (s === 'off' && bleData.psram !== 0) return t('values.ble_state_off');   // without PSRAM the card has its own line
    if (s === 'idle' && (bleData.sensors || []).length) return t('values.ble_state_idle');   // an empty list says 'Press Rescan' itself
    return '';
  }
  function blePaintState() {
    var s = bleData && bleData.scan_state, line = document.getElementById('bleState'), btn = document.getElementById('bleRescan'), none = document.getElementById('bleNone');
    if (!s || !line || !btn) return;
    var txt = bleStateLine(s), bad = s === 'low_memory' || s === 'failed';
    if (line.textContent !== txt) line.textContent = txt;
    line.hidden = !txt; line.style.color = bad ? 'var(--status-warn-text)' : '';
    // Only what this line closed is opened here: the 3 s after a press while the search runs belong to the click handler.
    if (s === 'off' || s === 'starting' || (bleAsked && s !== 'running')) { btn.disabled = true; btn.dataset.held = '1'; }
    else if (btn.dataset.held) { btn.disabled = false; delete btn.dataset.held; }
    if (none) none.hidden = bad || s === 'off';   // 'Press Rescan' would not help
  }
  // An answer after Rescan: tell the outcome once. 'Scanning' only when the search really runs.
  function bleAskedDone() {
    var s = bleData.scan_state;
    if (!bleAsked || s === 'idle' || s === 'starting') return;
    bleAsked = 0;
    if (s === 'running') bleToast(t('values.ble_scanning_toast'));
    else if (bleStateLine(s)) bleToast(bleStateLine(s), true, 5000);
  }
  // TASK-1254: err=true shows the red .toast.err variant; success/info stays green.
  // The hide timer lives on the element so a new toast cancels the previous one's
  // hide (otherwise an older 2 s timer cuts a newer 'Save failed' short).
  function bleToast(msg, err, ms) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg; t.classList.toggle('err', !!err); t.classList.add('show');
    clearTimeout(t._hideTimer);
    t._hideTimer = setTimeout(function () { t.classList.remove('show'); }, ms || 2000);
  }
  function fetchBle() {
    fetch(APIGW + 'v2/sat/ble/discovery').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j) return;
        // TASK-963: re-render only when the roster actually changed, and never
        // while an input inside the card is focused (a 4s poll would otherwise
        // clobber a half-typed bindkey / steal focus).
        var changed = !bleData || bleData.populated_slots !== j.populated_slots ||
          JSON.stringify(bleData.sensors || []) !== JSON.stringify(j.sensors || []);
        var psramChanged = !bleData || (bleData.psram === 0) !== (j.psram === 0);
        bleData = j;
        if (psramChanged) {   // TASK-2025: the BLE card shows the needs-PSRAM note, and the switch locks
          changed = true;
          var sw = document.querySelector('#setCols .srow[data-key="satbleenable"] input');
          if (sw) bleLockSwitch(sw, sw.closest('.srow'));
        }
        var card = document.getElementById('setcard-ble');
        var typing = card && card.contains(document.activeElement) &&
          /^(INPUT|TEXTAREA)$/.test((document.activeElement || {}).tagName || '');
        bleAskedDone();   // TASK-3691
        if (changed && !typing) renderBleCard();
        blePaintState();
      }).catch(function () { });
  }
  // TASK-2025: BLE needs PSRAM. PSRAM comes from the BLE roster (loaded with the Sensors page), else from
  // device/info; an unknown board is not refused here (the firmware still refuses it).
  function bleNoPsram() {
    var ps = bleData && typeof bleData.psram === 'number' ? bleData.psram
           : (devInfoCache && devInfoCache.psram_found !== undefined ? +devInfoCache.psram_found : 1);
    return ps === 0;
  }
  // TASK-2025 (Robert, DM 1572613627528085586: "Niet verbergen maar disablen. Geen PSRAM dan mag je de schakelaar
  // niet aanraken."): without PSRAM the BLE switch stays visible but disabled, with the reason as its title. Called when
  // the row is built and again when the BLE poll first tells the board has no PSRAM.
  function bleLockSwitch(input, row) {
    if (!input || !bleNoPsram()) return;
    input.disabled = true;
    if (row) { row.style.opacity = '0.55'; row.title = t('values.ble_needs_psram'); }
  }
  // TASK-963: continuous detection. The firmware scans passive-continuous (ADR-151),
  // so sensors appear over time; poll the roster while the Sensors category is open
  // so they surface on their own. Self-stops when the user leaves Sensors.
  function startBlePoll() {
    if (blePollTimer) return;
    blePollTimer = setInterval(function () {
      var pg = document.getElementById('page-settings');
      if (setActiveCat !== 'sensors' || !document.getElementById('setcard-ble') || !pg || !pg.classList.contains('active')) { stopBlePoll(); return; }
      if (!document.hidden) fetchBle();   // TASK-1741
    }, 4000);
  }
  function stopBlePoll() { if (blePollTimer) { clearInterval(blePollTimer); blePollTimer = null; } }
  function bleAction(path, body) {
    return fetch(APIGW + 'v2/sat/ble/' + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined
    }).then(function () { setTimeout(fetchBle, 500); }).catch(function () { });
  }
  // TASK-975: clear the whole roster by forgetting every slot (forget also cleans
  // HA discovery). Fire SEQUENTIALLY — concurrent POSTs trip the REST in-flight cap
  // (REST_MAX_INFLIGHT=4) and some forgets 503, leaving slots behind. Re-fetch once.
  function clearBleRoster(macs) {
    if (typeof bleToast === 'function') bleToast(t('values.ble_clearing'));
    var list = (macs || []).filter(Boolean);
    (function next(i) {
      if (i >= list.length) { setTimeout(fetchBle, 500); return; }
      fetch(APIGW + 'v2/sat/ble/forget', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mac: list[i] }) })
        .then(function () { next(i + 1); }).catch(function () { next(i + 1); });
    })(0);
  }
  function renderBleCard() {
    if (!bleData) return;
    var old = document.getElementById('setcard-ble'); if (old) old.remove();
    // TASK-963: the BLE roster belongs to the Sensors category ONLY (called from renderSettings
    // AND the async fetchBle()). Bail (and stop the poll) when not on Sensors.
    var host = document.getElementById('setCols');
    if (!host || setActiveCat !== 'sensors') { stopBlePoll(); return; }
    var card = document.createElement('div'); card.className = 'set-group'; card.id = 'setcard-ble';
    var h = document.createElement('h3'); h.textContent = t('values.ble_title'); card.appendChild(h);
    var desc = document.createElement('div'); desc.className = 'ble-desc';
    desc.textContent = bleData.name_prefix
      ? t('values.ble_slots_prefix', { used: bleData.populated_slots || 0, max: bleData.max_slots || 0, prefix: bleData.name_prefix })
      : t('values.ble_slots', { used: bleData.populated_slots || 0, max: bleData.max_slots || 0 });
    card.appendChild(desc);
    // TASK-2025: a board without PSRAM cannot run BLE; say so in the card.
    if (bleData.psram === 0) {
      var hint = document.createElement('div'); hint.className = 'ble-desc';
      hint.textContent = t('values.ble_needs_psram');
      card.appendChild(hint);
    }
    var st = document.createElement('div'); st.className = 'ble-desc'; st.id = 'bleState'; st.setAttribute('role', 'status'); st.hidden = true; card.appendChild(st);   // TASK-3691
    var rescan = document.createElement('button'); rescan.id = 'bleRescan'; rescan.className = 'tbtn'; rescan.textContent = '🔄 ' + t('values.ble_rescan');
    rescan.addEventListener('click', function () {
      if (bleData.scan_state && bleData.scan_state !== 'running') {   // TASK-3691: the answer to Rescan comes before the start is tried
        var asked = bleAsked = Date.now();
        setTimeout(function () { if (bleAsked === asked) { bleAsked = 0; blePaintState(); } }, BLE_ASK_MS);
        blePaintState(); bleAction('rescan');
        return;
      }
      // TASK-963: the POST already fires (200) but gave NO visible feedback, so the
      // button read as dead. Show a scanning state + toast; the continuous poll
      // surfaces any newly-found sensors. Re-enable after a short window.
      rescan.disabled = true; rescan.textContent = '⏳ ' + t('values.ble_scanning');
      bleToast(t('values.ble_scanning_toast'));
      bleAction('rescan');
      setTimeout(function () { if (rescan.isConnected) { rescan.disabled = false; rescan.textContent = '🔄 ' + t('values.ble_rescan'); } }, 3000);
    });
    card.appendChild(rescan);
    // TASK-975: clear the whole roster (forget every slot; forget also cleans up HA
    // discovery). Two-click confirm avoids a blocking modal dialog.
    var sensorsNow = (bleData.sensors || []).filter(function (s) { return s.mac; });
    if (sensorsNow.length) {
      var clr = document.createElement('button'); clr.className = 'tbtn'; clr.textContent = '🗑 ' + t('values.ble_clear');
      clr.style.marginLeft = '6px';
      clr.addEventListener('click', function () {
        if (clr._armed) { clr._armed = false; clearBleRoster(sensorsNow.map(function (s) { return s.mac; })); return; }
        clr._armed = true; clr.textContent = '⚠ ' + t('values.ble_clear_confirm');
        clr._t = setTimeout(function () { if (clr.isConnected) { clr._armed = false; clr.textContent = '🗑 ' + t('values.ble_clear'); } }, 3000);
      });
      card.appendChild(clr);
    }
    var sensors = bleData.sensors || [];
    if (!sensors.length) {
      var empty = document.createElement('div'); empty.id = 'bleNone'; empty.className = 'ble-row'; empty.style.color = 'var(--muted)';
      empty.textContent = t('values.ble_none');
      card.appendChild(empty);
    } else {
      sensors.forEach(function (s) {
        var row = document.createElement('div'); row.className = 'ble-row';
        var nm = document.createElement('div'); nm.className = 'ble-nm';
        nm.textContent = s.name || s.label || t('values.ble_unnamed');
        var mac = document.createElement('span'); mac.className = 'ble-mac'; mac.textContent = s.mac || ''; nm.appendChild(mac);
        if (s.mac && s.mac === bleData.selected_mac) { var tag = document.createElement('span'); tag.className = 'ble-tag temp'; tag.textContent = t('values.ble_selected'); nm.appendChild(tag); }
        row.appendChild(nm);
        // Firmware emits per-sensor "temp"/"hum" (SATble roster); accept the
        // longer aliases too for forward-compat. (audit fix: was reading
        // s.temperature/s.humidity which the firmware never sends.)
        var bt = (s.temp !== undefined) ? s.temp : s.temperature;
        var bh = (s.hum !== undefined) ? s.hum : s.humidity;
        // TASK-3858: always there, so that a sensor without any value yet shows a dash and not an empty row.
        var val = document.createElement('div'); val.className = 'ble-val';
        val.textContent = (bt !== undefined ? bt + '°' : '—') + (bh !== undefined ? '  ' + (Math.round(bh * 10) / 10) + '%' : '');
        row.appendChild(val);
        // TASK-931: bindkey state — encrypted Xiaomi MiBeacon sensors show a lock
        // when a key is set. The key itself is write-only (never sent back).
        if (s.has_key) { var kt = document.createElement('span'); kt.className = 'ble-tag'; kt.textContent = '🔒 ' + t('values.ble_key'); nm.appendChild(kt); }
        var ctr = document.createElement('div'); ctr.className = 'ble-ctrls';
        var sel = document.createElement('button'); sel.className = 'tbtn'; sel.textContent = t('values.ble_select');
        sel.addEventListener('click', function () { bleAction('select', { mac: s.mac }); });
        var forget = document.createElement('button'); forget.className = 'tbtn'; forget.textContent = t('values.ble_forget');
        forget.addEventListener('click', function () { bleAction('forget', { mac: s.mac }); });
        ctr.appendChild(sel); ctr.appendChild(forget); row.appendChild(ctr);
        // TASK-996: per-row friendly-name input. The firmware persists a label per
        // roster slot (POST /sat/ble/label {mac,label} -> sBleLabel[24]); this exposes
        // it so a discovered sensor can be named and renamed. Pre-filled with the
        // current label; Enter or Save applies; clearing + Save clears the label.
        var nameRow = document.createElement('div'); nameRow.className = 'ble-ctrls';
        var nameIn = document.createElement('input'); nameIn.type = 'text';
        nameIn.placeholder = t('values.ble_name_placeholder'); nameIn.maxLength = 23;
        nameIn.value = s.label || ''; nameIn.autocomplete = 'off';
        nameIn.style.flex = '1'; nameIn.style.minWidth = '12ch';
        var nameBtn = document.createElement('button'); nameBtn.className = 'tbtn'; nameBtn.textContent = '💾 ' + t('values.ble_save_name');
        (function (mac, input) {
          function saveName() {
            var v = (input.value || '').trim();
            bleAction('label', { mac: mac, label: v });
            if (typeof bleToast === 'function') bleToast(v ? t('values.ble_name_saved') : t('values.ble_name_cleared'));
          }
          nameBtn.addEventListener('click', saveName);
          input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); saveName(); } });
        })(s.mac, nameIn);
        nameRow.appendChild(nameIn); nameRow.appendChild(nameBtn); row.appendChild(nameRow);
        // TASK-931: per-row bindkey input (encrypted MiBeacon). Paste the 32-hex
        // beaconkey from the pvvx/Xiaomi-cloud tooling; empty clears it.
        var keyRow = document.createElement('div'); keyRow.className = 'ble-ctrls';
        var keyIn = document.createElement('input'); keyIn.type = 'password'; keyIn.placeholder = t('values.ble_bindkey_placeholder');
        keyIn.maxLength = 32; keyIn.autocomplete = 'off'; keyIn.style.flex = '1'; keyIn.style.minWidth = '12ch';
        var keyBtn = document.createElement('button'); keyBtn.className = 'tbtn'; keyBtn.textContent = '🔑 ' + t('values.ble_set_key');
        keyBtn.addEventListener('click', function () {
          var k = (keyIn.value || '').trim().toLowerCase();
          if (k && !/^[0-9a-f]{32}$/.test(k)) { keyIn.style.borderColor = 'var(--hot,#c33)'; return; }
          bleAction('bindkey', { mac: s.mac, key: k }); keyIn.value = '';
        });
        keyRow.appendChild(keyIn); keyRow.appendChild(keyBtn); row.appendChild(keyRow);
        card.appendChild(row);
      });
    }
    // TASK-931: provision an ENCRYPTED sensor that is not in the roster yet — an
    // encrypted Mijia cannot self-announce until it has a key, so paste its MAC +
    // 32-hex bindkey together (both from the pvvx/Xiaomi-cloud tooling).
    var add = document.createElement('div'); add.className = 'ble-row';
    var addLbl = document.createElement('div'); addLbl.className = 'ble-nm'; addLbl.textContent = t('values.ble_add_title');
    add.appendChild(addLbl);
    var addCtr = document.createElement('div'); addCtr.className = 'ble-ctrls';
    var macIn = document.createElement('input'); macIn.type = 'text'; macIn.placeholder = 'AA:BB:CC:DD:EE:FF';
    macIn.autocomplete = 'off'; macIn.style.minWidth = '15ch';
    var bkIn = document.createElement('input'); bkIn.type = 'password'; bkIn.placeholder = t('values.ble_bindkey_placeholder');
    bkIn.maxLength = 32; bkIn.autocomplete = 'off'; bkIn.style.minWidth = '12ch';
    var addBtn = document.createElement('button'); addBtn.className = 'tbtn'; addBtn.textContent = '➕ ' + t('values.ble_add');
    addBtn.addEventListener('click', function () {
      var m = (macIn.value || '').trim().toUpperCase();
      var k = (bkIn.value || '').trim().toLowerCase();
      if (!/^[0-9A-F]{2}(:[0-9A-F]{2}){5}$/.test(m)) { macIn.style.borderColor = 'var(--hot,#c33)'; return; }
      if (!/^[0-9a-f]{32}$/.test(k)) { bkIn.style.borderColor = 'var(--hot,#c33)'; return; }
      bleAction('bindkey', { mac: m, key: k }); macIn.value = ''; bkIn.value = '';
    });
    addCtr.appendChild(macIn); addCtr.appendChild(bkIn); addCtr.appendChild(addBtn);
    add.appendChild(addCtr); card.appendChild(add);
    host.appendChild(card); blePaintState();
    if (pendingReveal === 'sensors') consumeReveal();   // a link wanted the roster: scroll to it now it exists
    startBlePoll();   // TASK-963: continuous roster polling while the Sensors category is open
  }

  // ============================================================
  // P9: heat-source control, REST seed, target steppers, conn detail,
  // support hover, graph window/export, settings enum options.
  // ============================================================
  // TASK-3321: okAt = time of the last 200 from sat/status. A busy answer (503 'low heap') leaves room and target as they were, so
  // satFresh() says whether they are still live data; the graph slots and the room tile ignore them when they are not.
  var SAT_STALE_MS = 150000;   // five 30 s polls
  var sat = { source: 0, detected: 1, target: null, room: null, active: false, roomLost: false, tank: false, owns: null, okAt: 0 };  // owns: SAT enabled or its MQTT-loss fallback (satOwnsControlSetpoint), null until sat/status answered (TASK-1717)  // tank: boiler reports a DHW storage tank (MsgID 3 HB bit 3, TASK-1392); roomLost: SAT is on and has no valid room temperature (TASK-1546); source: 0=auto,1=gas,2=hp,3=hybrid
  function effectiveSource() { return sat.source === 0 ? sat.detected : sat.source; }
  var statsSort = { col: 'id', asc: true };
  function sortStatsCmp(a, b) {
    var sa = stats[a], sb = stats[b], dir = statsSort.asc ? 1 : -1;
    switch (statsSort.col) {
      case 'label': return (sa.label || '').localeCompare(sb.label || '') * dir;
      case 'dir': return (dirBadge(sa)[0]).localeCompare(dirBadge(sb)[0]) * dir;
      case 'interval': return ((sa.interval || 0) - (sb.interval || 0)) * dir;
      case 'count': return (sa.count - sb.count) * dir;
      case 'value': return ('' + (sa.value || '')).localeCompare('' + (sb.value || '')) * dir;
      default: return (a - b) * dir;
    }
  }
  var graphWindowMs = 3600000;
  // TASK-1153: the four SAT area-sensor fields used to be raw text inputs, so you had
  // to type a Dallas address by hand and a BLE sensor could not be chosen at all.
  // They are plain settings keys, so the existing ENUM_OPTS select path renders them
  // once it has options — no new field type needed. Fetches are sequential to stay
  // within the N<=2 in-flight cap (ADR-165).
  // TASK-1223.15: the 1-Wire label (sensors/labels) is loaded first in the same
  // sequential chain and shown as the option text; the option value stays the raw
  // address, because that is what the setting stores.
  function populateAreaSensorChoices() {
    var opts = [['', enumLabel('values.none_option')]];
    loadDallasLabels()
      .then(function () { return fetchWithRetry(APIGW + 'v2/sensors', undefined, 2); })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; })
      .then(function (statusJson) {
        var devObj = statusJson && statusJson.sensors && statusJson.sensors.devices;
        if (devObj) {
          Object.keys(devObj).forEach(function (addr) {
            var up = String(addr).toUpperCase();
            var lbl = dallasLabelFor(addr);
            opts.push([up, (lbl ? lbl + ' (' + up + ')' : up) + ' [DS18B20]']);
          });
        }
        return fetchWithRetry(APIGW + 'v2/sat/ble/discovery', undefined, 2)
          .then(function (r) { return r.ok ? r.json() : null; })
          .catch(function () { return null; });
      })
      .then(function (ble) {
        if (ble && Array.isArray(ble.sensors)) {
          ble.sensors.forEach(function (b) {
            var mac = (b && b.mac ? String(b.mac) : '').toUpperCase();
            if (!mac) return;
            var name = b.label || b.name || '';
            opts.push([mac, (name ? name + ' (' + mac + ')' : mac) + ' [BLE]']);
          });
        }
        // Only take over the fields once there is something to choose from; with no
        // sensors at all the plain text input remains the more useful control.
        if (opts.length > 1) {
          for (var i = 0; i < 4; i++) ENUM_OPTS['satsensorarea' + i] = opts;
          renderSettings();
        }
      })
      .catch(function () { /* leave the text inputs in place */ });
  }

  // Option labels are lazy: a label object turns into text (the current language) when a renderer
  // coerces it, so ENUM_OPTS can stay a load-time constant.
  function enumLabel(key, params) { return { toString: function () { return t(key, params); } }; }
  var TRIGGER_BITS = [[0, enumLabel('values.trigger_boiler_fault')], [1, enumLabel('values.trigger_boiler_ch')], [2, enumLabel('values.trigger_boiler_dhw')], [3, enumLabel('values.trigger_boiler_flame')],
    [4, enumLabel('values.trigger_boiler_cooling')], [5, enumLabel('values.trigger_boiler_ch2')], [6, enumLabel('values.trigger_boiler_diag')], [7, enumLabel('values.trigger_boiler_elec')],
    [8, enumLabel('values.trigger_tstat_ch')], [9, enumLabel('values.trigger_tstat_dhw')], [10, enumLabel('values.trigger_tstat_cooling')], [11, enumLabel('values.trigger_tstat_otc')],
    [12, enumLabel('values.trigger_tstat_ch2')], [13, enumLabel('values.trigger_tstat_summer')], [14, enumLabel('values.trigger_tstat_dhwblock')], [15, enumLabel('values.trigger_tstat_bit7')]];
  var OTD_SERVICE_MODES = { 0: 1, 4: 1 };   // TASK-1716: OT-Direct bypass and loopback, not offered in the selector
  var ENUM_OPTS = {
    satroomsource: [[0, enumLabel('values.enum_auto')], [1, enumLabel('values.enum_room_thermostat')], [2, enumLabel('values.enum_room_external')],
      [3, enumLabel('values.enum_room_ble')], [4, enumLabel('values.enum_room_areas')]],   // TASK-3011
    satsource: [[0, enumLabel('values.enum_auto')], [1, enumLabel('values.enum_gas_boiler')], [2, enumLabel('values.enum_heat_pump')], [3, enumLabel('values.enum_hybrid')], [4, enumLabel('values.enum_onoff_hp')]],
    satsystem: [[0, enumLabel('values.enum_auto')], [1, enumLabel('values.enum_radiators')], [2, enumLabel('values.enum_underfloor')]],
    sathpcycle: [[1800, enumLabel('values.enum_min_default', { minutes: 30 })], [2400, enumLabel('values.enum_min', { minutes: 40 })], [3600, enumLabel('values.enum_min_hp_only', { minutes: 60 })]],   // TASK-1550: minutes, stored in seconds
    satcyclesperhour: [[3, enumLabel('values.enum_min_default', { minutes: 20 })], [4, enumLabel('values.enum_min', { minutes: 15 })]],   // TASK-1550: minutes, stored as cycles per hour (3 or 4)
    // boardmode: the hardware board (ADR-127, ADR-158, ADR-357). Values keep their meaning (0 auto, 1 Classic S3 Mini,
    // 2 OTGW32, 3 Classic S3 Mini Pro, 4 DIYLESS); the list shows them in the ADR-357 order.
    boardmode: [[0, enumLabel('values.enum_autodetect')], [1, enumLabel('values.enum_board_classic_mini')], [3, enumLabel('values.enum_board_classic_pro')],
      [2, enumLabel('values.enum_board_otgw32')], [4, enumLabel('values.enum_board_diyless')]],
    // TASK-1358 (ADR-200): the firmware tests Statusflags & (1 << n), Statusflags = (master << 8) | slave
    // (OT MsgID 0), so bits 0-7 are the boiler status and bits 8-15 the thermostat status (OT v4.2).
    gpiooutputstriggerbit: TRIGGER_BITS,
    webhooktriggerbit: TRIGGER_BITS,
    satafterstop: [[0, enumLabel('values.enum_after_pwm')], [1, enumLabel('values.enum_after_cont')]],   // TASK-3738
    satheatingmode: [[0, enumLabel('values.enum_comfort')], [1, enumLabel('values.enum_eco')]],
    // OT-Direct gateway mode — labels from OTDirecttypes.h (NOT the mockup's
    // Off/On-Off/PID list, which was a different, wrong concept).
    otdmode: [[0, 'Bypass'], [1, 'Gateway'], [2, 'Monitor'], [3, 'Master'], [4, 'Loopback']],   // TASK-1716: 0 and 4 hidden unless stored
    // SAT manufacturer presets — labels from the firmware satManufacturerTable[].
    satmanufacturer: [[0, enumLabel('values.enum_auto')], [1, 'Atag'], [2, 'Baxi'], [3, 'Brotje'], [4, 'De Dietrich'], [5, 'Ferroli'], [6, 'Geminox'], [7, 'Ideal'], [8, 'Immergas'], [9, 'Intergas'], [10, 'Itho'], [11, 'Nefit'], [12, 'Radiant'], [13, 'Remeha'], [14, 'Sime'], [15, 'Vaillant'], [16, 'Viessmann'], [17, 'Worcester'], [18, enumLabel('values.enum_other')]],
    // Webhook POST content type — standard closed set (string-valued enum; the
    // string-safe select path preserves any custom value not in this list).
    webhookcontenttype: [['application/json', 'application/json'], ['application/x-www-form-urlencoded', 'form-urlencoded'], ['text/plain', 'text/plain']]
  };

  // ---------- otmonitor: one fetcher for the Home seed, PS=1 fallback and Monitor > Values ----------
  // TASK-1223.14/.16 (gap audit rows 10-12, 16). /api/v2/otgw/otmonitor has a global
  // rate budget of 1 request per 1.5 s, burst 2 (ADR-172, restAPI.ino kApiRateLimitRoutes),
  // so every caller goes through fetchOtmonitor(): at most one request in flight, and a
  // 429 pauses all callers for the retry_after the device asks for.
  // evaluate.py::check_poll_window_coupling reads this value: the otmonitor window in
  // restAPI.ino (gApiRateLimitBudgets) must stay at 50-90% of it.
  var OTMON_POLL_MS = 2000;
  var otmonInflight = false, otmonPauseUntil = 0, otmonData = null, otmonLastOkMs = 0, otmonSeedRetryAt = 0;
  function retryAfterMs(r, dflt) {
    // 429 body is problem+json with retry_after (s); Retry-After is not CORS-readable.
    return r.json().then(function (j) {
      var s = (j && typeof j.retry_after === 'number') ? j.retry_after : 0;
      return s > 0 ? s * 1000 : dflt;
    }, function () { return dflt; });
  }
  function fetchOtmonitor() {
    if (otmonInflight || Date.now() < otmonPauseUntil) return;
    otmonInflight = true;
    return fetch(APIGW + 'v2/otgw/otmonitor').then(function (r) {
      if (r.status === 429) return retryAfterMs(r, 3000).then(function (ms) { otmonPauseUntil = Date.now() + ms; return null; });
      return r.ok ? r.json() : null;
    }).then(function (j) {
      otmonInflight = false;
      var o = j && j.otmonitor; if (!o || typeof o !== 'object') return;
      var first = !otmonLastOkMs;
      otmonData = o; otmonLastOkMs = Date.now();
      applyOtmonToModel(o);
      if (first) scheduleRender();   // TASK-2959 F4: the waiting line goes away on the first answer
      if (isMonitorVisible('mvalues')) renderValues();
    }).catch(function () { otmonInflight = false; });
  }
  function applyOtmonToModel(o) {
    function num(k) { var e = o[k]; if (!e || e.value === undefined || !e.epoch) return null; var v = parseFloat(e.value); return isNaN(v) ? null : v; }
    function on(k) { var e = o[k]; if (!e || e.value === undefined || !e.epoch) return null; return /on|true|1/i.test('' + e.value); }
    var map = { flow: 'boilertemperature', ret: 'returnwatertemperature', dhw: 'dhwtemperature', outside: 'outsidetemperature', room: 'roomtemperature', roomSet: 'roomsetpoint', chSet: 'controlsetpoint', mod: 'relmodlvl', pressure: 'chwaterpressure' };
    var changed = false;
    Object.keys(map).forEach(function (f) { if (f === 'outside' && model.wxValid) return; var v = num(map[f]); if (v !== null) { model[f] = v; changed = true; } });
    // TASK-1546: the otmonitor epoch of the room temperature is a rolling counter; a new value means the thermostat reported again
    var re = o.roomtemperature && o.roomtemperature.epoch;
    if (re && re !== model.roomEp) { model.roomEp = re; model.roomAt = Date.now(); }
    if (o.roomtemperature && o.roomtemperature.value === null && model.room !== null) { model.room = null; changed = true; }   // TASK-3771: an MQTT room temperature that ended
    var fl = on('flamestatus'); if (fl !== null) { model.flame = fl; changed = true; }
    var ch = on('chmodus'); if (ch !== null) { model.ch = ch; changed = true; }
    var dh = on('dhwmode'); if (dh !== null) { model.dhw_on = dh; changed = true; }
    var ft = on('faultindicator'); if (ft !== null) { model.fault = ft; changed = true; }
    if (changed) { pushSample(); scheduleRender(); }
  }
  // Kept as the name the startup stagger, ws.onclose and the 20 s closed-socket
  // fallback already call; it is the shared, guarded fetcher now.
  function fetchSeed() { fetchOtmonitor(); }
  // 2 s tick: polls only while Monitor > Values is open, or while the PIC is in PS=1
  // mode (the socket stays open but carries no frames, so Home would freeze). The
  // former classic UI did the same. The tick itself costs no request.
    // TASK-3826: the 2 s tick already runs; when the shown room goes to or from no value it re-renders Home once, no request.
    var roomEndedRendered = null;
    function otmonTick() {
      if (document.hidden) return;
      var roomEnded = roomShown() === null;
      if (roomEndedRendered !== null && roomEndedRendered !== roomEnded) scheduleRender();
      roomEndedRendered = roomEnded;
      var vis = isMonitorVisible('mvalues');
      // TASK-2959 F4: a failed first seed is retried every 10 s until the first answer, also while the
      // socket is open (the 20 s fallback only re-seeds a closed socket), so Home cannot wait forever.
      var reseed = !otmonLastOkMs && !wsLastFrameMs && Date.now() >= otmonSeedRetryAt;
      if (reseed) otmonSeedRetryAt = Date.now() + 10000;
      if (vis || psMode || reseed) fetchOtmonitor();
      if (vis) renderValues();   // keeps the age column and "Updated" chip moving between answers
    }

  // ---------- PS=1 detection (TASK-1223.14, gap audit row 16) ----------
  // psmode only rides /api/v2/device/time (restAPI.ino sendDeviceTimeV2), which has its
  // own budget of 1 per 4 s, burst 2. Ask only when the open socket has been silent for
  // 15 s (measured from when it opened, not from page load), and keep asking every
  // 10 s while PS=1 is on so the exit is noticed. A silent bench bus also looks quiet;
  // psmode decides. evaluate.py::check_poll_window_coupling reads DEVTIME_POLL_MS: the
  // device/time window in restAPI.ino must stay at or below 90% of it.
  var DEVTIME_POLL_MS = 10000;
  var psMode = false, wsOpenMs = 0, wsLastFrameMs = 0, devTimeInflight = false, devTimeLastMs = 0;
  function psCheckTick(bg) {
    wsWatchdogTick();   // TASK-3017: also in a hidden tab, so a stuck socket is replaced before the tab is shown again
    if ((document.hidden && bg !== true) || devTimeInflight || !ws || ws.readyState !== 1) return;
    var now = Date.now();
    var quietSince = Math.max(wsOpenMs, wsLastFrameMs);
    if (!psMode && now - quietSince < 15000) return;
    if (now - devTimeLastMs < DEVTIME_POLL_MS) return;
    devTimeInflight = true; devTimeLastMs = now;
    return fetch(APIGW + 'v2/device/time').then(function (r) {
      if (r.status === 429) return retryAfterMs(r, 5000).then(function (ms) { devTimeLastMs = Date.now() + ms - DEVTIME_POLL_MS; return null; });
      return r.ok ? r.json() : null;
    }).then(function (j) {
      devTimeInflight = false;
      var t = j && j.devtime; applyDevTime(t); if (!t || t.psmode === undefined) return;
      setPsMode(t.psmode === true || t.psmode === 'true');
    }).catch(function () { devTimeInflight = false; });
  }
  function setPsMode(on) {
    if (on === psMode) return;
    psMode = on;
    var chip = document.getElementById('valPsChip'); if (chip) chip.style.display = on ? '' : 'none';
    if (on) fetchOtmonitor();
  }

  // ---------- Monitor > Values (TASK-1223.14) ----------
  // Every entry of otmonitor, in firmware order, with unit and stale marking. Rows are
  // built once per key and updated in place, so an open label editor survives the 2 s
  // refresh. Labels match the former classic translateFields (commit 3aa1ef927).
  var OTMON_LABELS = {
    flamestatus: 'Flame Status', chenable: 'Central Heating Enabled', chmodus: 'Central Heating Status',
    ch2enable: 'Central Heating 2 Enabled', ch2modus: 'Central Heating 2 Status',
    dhwenable: 'Domestic Hot Water Enabled', dhwmode: 'Domestic Hot Water Status',
    diagnosticindicator: 'Diagnostic Indicator', faultindicator: 'Fault Indicator',
    outsidetemperature: 'Outside Temperature', roomtemperature: 'Room Temperature',
    roomsetpoint: 'Room Temperature Setpoint', remoteroomsetpoint: 'Remote Room Temperature Setpoint',
    relmodlvl: 'Relative Modulation Level', maxrelmodlvl: 'Max. Rel. Modulation Level',
    chwaterpressure: 'Central Heating Water Pressure', boilertemperature: 'Boiler Temperature',
    returnwatertemperature: 'Return Water Temperature', controlsetpoint: 'Control Setpoint',
    maxchwatersetpoint: 'Max. CH Water Setpoint', dhwtemperature: 'Domestic Hot Water Temperature',
    dhwsetpoint: 'Domestic Hot Water Setpoint', oemfaultcode: 'OEM Fault Code',
    oemdiagnosticcode: 'OEM Diagnostic Code', coolingmodus: 'Cooling Enabled', coolingactive: 'Cooling Status',
    otcactive: 'Outside Temp Compensation', servicerequest: 'Service Request', lockoutreset: 'Lockout Reset',
    lowwaterpressure: 'Low Water Pressure', gasflamefault: 'Gas/Flame Fault', airtemp: 'Air Pressure Fault',
    waterovertemperature: 'Water Over-Temperature', numberofsensors: 'Number of Temperature Sensors',
    s0powerkw: 'S0 Actual Power', s0intervalcount: 'S0 Interval Pulses', s0totalcount: 'S0 Total Pulses'
  };
  var VAL_STALE_MS = 120000;
  // OT epochs are rolling seconds-since-boot (OTGW-Core.ino getMsgLastUpdated) while
  // 1-Wire/S0 epochs are time(nullptr), so device-side ages are not comparable. Track
  // instead, per row, when this page last saw the epoch change.
  var valRows = {};          // key -> { tr, nameTd, valTd, unitTd, ageTd, epoch, firstMs, changeMs }
  var valSearch = '';
  var valView = valViewPref();   // TASK-1823: 'table' or 'grid'
  function isDallasEntry(k, e) { return (e && e.type === 'dallas') || /^[0-9A-Fa-f]{16}$/.test(k); }
  function fmtOtmonValue(v) {
    if (typeof v === 'number') return (Math.round(v * 100) / 100).toString();
    return (v === undefined || v === null) ? '' : '' + v;
  }
  function fmtAge(ms) {
    var s = Math.round(ms / 1000);
    return s < 120 ? s + 's' : (s < 7200 ? Math.round(s / 60) + 'm' : Math.round(s / 3600) + 'h');
  }
  function valDisplayName(k, e) {
    if (isDallasEntry(k, e)) return dallasLabelFor(k) || k;
    if (!OTMON_LABELS[k]) return k;
    var s = t('values.otmon.' + k);
    return s === 'values.otmon.' + k ? OTMON_LABELS[k] : s;   // a pack without the key: the English label
  }
  function buildValRow(k, e) {
    var tr = document.createElement('tr'); tr.dataset.key = k;
    var nameTd = document.createElement('td');
    var valTd = document.createElement('td'); valTd.className = 'statval'; valTd.style.textAlign = 'right';
    var unitTd = document.createElement('td');
    var ageTd = document.createElement('td');
    tr.appendChild(nameTd); tr.appendChild(valTd); tr.appendChild(unitTd); tr.appendChild(ageTd);
    var row = { tr: tr, nameTd: nameTd, valTd: valTd, unitTd: unitTd, ageTd: ageTd, epoch: null, firstMs: Date.now(), changeMs: 0, dallas: isDallasEntry(k, e), editing: false };
    fillValName(k, e, row);
    return row;
  }
  function fillValName(k, e, row) {
    if (row.editing) return;
    row.nameLang = i18nLang;   // TASK-1820: renderValues rebuilds the name when the language changed
    var td = row.nameTd; td.textContent = '';
    var nm = document.createElement('span'); nm.textContent = valDisplayName(k, e); td.appendChild(nm);
    if (row.dallas) {
      var lbl = dallasLabelFor(k);
      if (lbl) { var ad = document.createElement('span'); ad.className = 'ble-mac'; ad.style.marginLeft = '6px'; ad.textContent = k; td.appendChild(ad); }
      var b = document.createElement('button'); b.type = 'button'; b.className = 'vlbl-edit'; b.textContent = '✎';
      b.title = t('values.edit_label_title', { id: k }); b.setAttribute('aria-label', t('values.edit_label_aria', { id: k }));
      b.addEventListener('click', function () { openValLabelEditor(k, row); });
      td.appendChild(b);
    }
  }
  function renderValues() {
    var tb = document.querySelector('#valTable tbody'); if (!tb) return;
    var st = document.getElementById('valStatus');
    if (!otmonData) { if (st) st.textContent = t('values.loading'); return; }
    var now = Date.now(), q = valSearch.trim().toLowerCase(), shown = 0;
    Object.keys(otmonData).forEach(function (k) {
      var e = otmonData[k];
      if (!e || typeof e !== 'object' || k === 'sensorsimulation') return;   // classic hides the debug flag
      var row = valRows[k];
      if (!row) { row = valRows[k] = buildValRow(k, e); tb.appendChild(row.tr); }
      else if (row.nameLang !== i18nLang) fillValName(k, e, row);
      var ep =(typeof e.epoch === 'number') ? e.epoch : parseInt(e.epoch, 10) || 0;
      if (row.epoch !== null && ep !== row.epoch) row.changeMs = now;
      row.epoch = ep;
      // value: On/Off as a coloured word; fault/alarm/safety flags colour "On" as an alert
      row.valTd.textContent = '';
      if (!ep) row.valTd.textContent = '—';
      else if (e.value === 'On' || e.value === 'Off') {
        var sp = document.createElement('span');
        if (e.value === 'On') sp.className = /fault|alarm|safety|lowwater|overtemp|servicereq/.test(k) ? 'vbool-alarm' : 'vbool-on';
        sp.textContent = (e.value === 'On' ? '● ' : '○ ') + e.value;
        row.valTd.appendChild(sp);
      } else row.valTd.textContent = fmtOtmonValue(e.value);
      row.unitTd.textContent = e.unit || '';
      var age, stale;
      if (!ep) { row.ageTd.textContent = t('values.no_data'); stale = true; }
      else {
        age = row.changeMs ? (now - row.changeMs) : (now - row.firstMs);
        row.ageTd.textContent = t(row.changeMs ? 'values.age_ago' : 'values.age_ago_atleast', { age: fmtAge(age) });
        stale = age > VAL_STALE_MS;
      }
      row.tr.classList.toggle('vstale', !!stale);
      var hay = (k + ' ' + valDisplayName(k, e)).toLowerCase();
      var vis = !q || hay.indexOf(q) !== -1;
      row.tr.style.display = vis ? '' : 'none';
      if (vis) shown++;
    });
    // A key the firmware stopped sending (S0 or 1-Wire disabled, sensor gone) loses its row.
    Object.keys(valRows).forEach(function (k) {
      if (!Object.prototype.hasOwnProperty.call(otmonData, k) && !valRows[k].editing) { valRows[k].tr.remove(); delete valRows[k]; }
    });
    var cnt = document.getElementById('valCount'); if (cnt) cnt.textContent = shown;
    if (st) st.textContent = t('values.updated_ago', { age: fmtAge(now - otmonLastOkMs) });
    renderValGrid();
  }
  // TASK-1823: the compact grid view, as the 1.x Home screen (v1.7.9): every field that has data, in firmware
  // order, flowing in columns (CSS column-width); on/off as a box, numbers with their unit. Rebuilt on every
  // render (about 35 cells), so names follow a language switch and the filter applies as in the table.
  function renderValGrid() {
    var grid = document.getElementById('valGrid'), wrap = document.getElementById('valTableWrap');
    var isGrid = valView === 'grid';
    if (wrap) wrap.hidden = isGrid;
    if (!grid) return;
    grid.hidden = !isGrid;
    grid.textContent = '';
    if (!isGrid || !otmonData) return;
    var q = valSearch.trim().toLowerCase();
    Object.keys(otmonData).forEach(function (k) {
      var e = otmonData[k];
      if (!e || typeof e !== 'object' || k === 'sensorsimulation') return;
      var ep = (typeof e.epoch === 'number') ? e.epoch : parseInt(e.epoch, 10) || 0;
      if (!ep) return;   // no data yet: left out, as in 1.x
      var name = valDisplayName(k, e);
      if (q && (k + ' ' + name).toLowerCase().indexOf(q) === -1) return;
      var cell = document.createElement('div'), n = document.createElement('span'), v = document.createElement('span'), u = document.createElement('span');
      cell.className = 'vg-cell'; n.className = 'vg-n'; v.className = 'vg-v'; u.className = 'vg-u';
      n.textContent = name; n.title = name;
      if (e.value === 'On' || e.value === 'Off') {
        var b = document.createElement('span');
        b.className = e.value === 'On' ? (/fault|alarm|safety|lowwater|overtemp|servicereq/.test(k) ? 'vsq alarm' : 'vsq on') : 'vsq';
        b.setAttribute('aria-label', t(e.value === 'On' ? 'graph.on' : 'graph.off'));
        v.appendChild(b);
      } else { v.textContent = fmtOtmonValue(e.value); u.textContent = e.unit || ''; }
      cell.appendChild(n); cell.appendChild(v); cell.appendChild(u);
      grid.appendChild(cell);
    });
  }
  function valViewPref() {
    try { return localStorage.getItem('otgw-v2-valview') === 'grid' ? 'grid' : 'table'; } catch (e) { return 'table'; }
  }
  function setValView(v) {
    valView = v === 'grid' ? 'grid' : 'table';
    try { localStorage.setItem('otgw-v2-valview', valView); } catch (e) { }
    var a = document.getElementById('valViewTable'), b = document.getElementById('valViewGrid');
    var g = valView === 'grid';   // a plain boolean: the ADR-091 drift scan reads every literal in a classList call
    if (a) a.classList.toggle('on', !g);
    if (b) b.classList.toggle('on', g);
    renderValGrid();
  }

  // ---------- 1-Wire (Dallas) sensor labels (TASK-1223.15) ----------
  // GET/POST /api/v2/sensors/labels (restAPI.ino getDallasLabels / updateAllDallasLabels).
  // The POST replaces the whole /dallas_labels.ini, so a save is read-modify-write and
  // aborts when the fresh GET fails: falling back to {} would wipe every other label.
  var dallasLabels = {}, dallasLabelsLoaded = false, dallasLabelsInflight = false;
  function dallasLabelKey(addr) {
    var up = ('' + addr).toUpperCase(), keys = Object.keys(dallasLabels);
    for (var i = 0; i < keys.length; i++) if (keys[i].toUpperCase() === up) return keys[i];
    return null;
  }
  function dallasLabelFor(addr) {
    var k = dallasLabelKey(addr);
    var v = k ? dallasLabels[k] : '';
    return (typeof v === 'string' && v.trim()) ? v.trim() : '';
  }
  function parseLabelsResponse(r) {
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.text().then(function (t) {
      if (!t || !t.trim()) return {};
      var o = JSON.parse(t);   // throws on a corrupt file -> caller aborts
      if (!o || typeof o !== 'object' || Array.isArray(o)) throw new Error('labels is not an object');
      return o;
    });
  }
  // Resolves when the cache is loaded (or the attempt failed); never rejects.
  function loadDallasLabels() {
    if (dallasLabelsInflight) return Promise.resolve(dallasLabels);
    dallasLabelsInflight = true;
    return fetchWithRetry(APIGW + 'v2/sensors/labels').then(parseLabelsResponse).then(function (o) {
      dallasLabels = o; dallasLabelsLoaded = true; dallasLabelsInflight = false;
      refreshValNames();
      return dallasLabels;
    }).catch(function () { dallasLabelsInflight = false; return dallasLabels; });
  }
  function refreshValNames() {
    if (!otmonData) return;
    Object.keys(valRows).forEach(function (k) { if (valRows[k].dallas) fillValName(k, otmonData[k], valRows[k]); });
  }
  function openValLabelEditor(addr, row) {
    if (row.editing) return;
    row.editing = true;
    var td = row.nameTd, original = dallasLabelFor(addr);
    td.textContent = '';
    var inp = document.createElement('input'); inp.type = 'text'; inp.maxLength = 16; inp.className = 'vlbl-input';
    inp.value = original; inp.placeholder = addr; inp.setAttribute('aria-label', t('sensors.label_aria', { addr: addr }));
    td.appendChild(inp);
    var done = false;
    function close() { row.editing = false; fillValName(addr, otmonData ? otmonData[addr] : null, row); }
    function commit() {
      if (done) return;
      var nv = inp.value.trim().substring(0, 16);
      if (nv === original) { done = true; close(); return; }
      done = true; inp.disabled = true;
      saveDallasLabel(addr, nv).then(function () { close(); if (Object.keys(setData).length) populateAreaSensorChoices(); })
        .catch(function (err) {
          done = false; inp.disabled = false; inp.focus();
          var st = document.getElementById('valStatus'); if (st) st.textContent = t('sensors.label_not_saved', { error: (err && err.message) || t('sensors.error_generic') });
        });
    }
    inp.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter') { ev.preventDefault(); commit(); }
      else if (ev.key === 'Escape') { ev.preventDefault(); done = true; close(); }
    });
    inp.addEventListener('blur', commit);
    inp.focus(); inp.select();
  }
  // Empty label deletes the entry (the row then shows the raw address, as classic does).
  function saveDallasLabel(addr, label) {
    var url = APIGW + 'v2/sensors/labels';
    return fetchWithRetry(url).then(parseLabelsResponse).then(function (cur) {
      dallasLabels = cur;
      var key = dallasLabelKey(addr) || addr;   // keep the stored spelling of an existing key
      if (label) cur[key] = label; else delete cur[key];
      return fetchWithRetry(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cur) })
        .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); dallasLabels = cur; dallasLabelsLoaded = true; });
    });
  }

  // TASK-1741: the periodic polls skip a hidden tab. bg === true is the hidden round (TASK-3854), which may ask.
  function fetchSatStatus(bg) {
    if (document.hidden && bg !== true) return;
    return fetch(APIGW + 'v2/sat/status').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var st = j && (j.sat || j); if (!st) return;
      sat.okAt = Date.now();   // TASK-3321
      var zv = {};   // TASK-3854: the SAT rooms; null until a room has data
      (Array.isArray(st.zones) ? st.zones : []).forEach(function (z) { zv[z.index + '_room'] = z.room_temp; zv[z.index + '_set'] = z.setpoint; });
      noteSensors('zone_', zv, sat.okAt);
      if (st.heating_source !== undefined) { sat.source = st.heating_source | 0; sat.srcKnown = true; }   // TASK-1837
      if (st.heating_source_detected !== undefined) sat.detected = st.heating_source_detected | 0;
      if (st.target_temp !== undefined) sat.target = parseFloat(st.target_temp);
      sat.room = (typeof st.room_temp === 'number' && !isNaN(st.room_temp)) ? st.room_temp : null;   // TASK-2946
      // TASK-3917: age -1 is "no valid source" (outside_temp can then still hold the old bus value); outside_src is also "none" for a
      // value restored after a restart, which SAT does use, so it decides only when the age is absent.
      sat.outsideKnown = st.outside_src !== undefined;
      var outOk = typeof st.outside_temp === 'number' && (typeof st.outside_temp_age_s === 'number' ? st.outside_temp_age_s >= 0 : st.outside_src !== 'none');
      sat.outside = outOk ? st.outside_temp : null;
      sat.outsideWx = outOk && st.outside_src === 'weather';
      sat.roomSrc = SAT_ROOM_SRC[st.room_temp_source] ? st.room_temp_source : null;   // TASK-3035: named in the labels
      if (st.dhw_config_tank !== undefined) sat.tank = !!st.dhw_config_tank;   // TASK-1392
      sat.active = !!st.active;   // TASK-1342: room tile shows SAT's target while SAT controls
      sat.owns = !!(st.enabled || st.fallback_active);   // the rule of satOwnsControlSetpoint()
      applyDialMode();   // TASK-1735: dial controls only while SAT owns the temperature
      noteSatEnabled(st.enabled);   // TASK-1737: the settings lock follows the latest answer
      sat.roomLost = !!(st.enabled && st.room_temp_lost);   // TASK-1546
      applyApplianceToggle();
      if (activeDesign() === 'a') renderA();
      scheduleRender();   // TASK-3917: the outside value of SAT and its credit line, in every design
      homeFrostData = st;
    }).catch(function () { }).then(function () { if (!sat.asked) { sat.asked = true; scheduleRender(); } renderHomeFrost(); });   // also after a failed request: an old answer must not stay on the page
  }
  // TASK-3772 (ADR-379 point 6): frost protection. State, temperature and source are the guard's own fields, never SAT's room temperature.
  // A firmware without the fields, or a state this page does not know, shows nothing.
  var homeFrostData = null;
  function frostTexts(d) {
    if (d.frost_guard_state === 'active_no_room_temp') return [t('tools.frost_lost'), t('tools.frost_lost_more')];
    if (d.frost_guard_state !== 'active') return null;
    var temp = d.frost_guard_room_temp, src = d.frost_guard_room_temp_source;
    var known = typeof temp === 'number' && !isNaN(temp) && (src === 'ble' || src === 'external' || src === 'thermostat');
    return [t('tools.frost_on'), known ? t('tools.frost_on_room', { temp: satFmt(temp, 1, ' °C'), src: t('tools.sat_room_src_' + src) }) : t('tools.frost_on_noval')];
  }
  // sayId: a role="status" element that stays in the page and holds only the first sentence, so a change of 0.1 °C is not read aloud.
  function frostDraw(box, sayId, texts) {
    var say = document.getElementById(sayId), first = texts ? texts[0] : '';
    if (say && say.textContent !== first) say.textContent = first;
    var sig = texts ? texts.join('|') : '';
    if (box.getAttribute('data-sig') === sig) return;
    box.setAttribute('data-sig', sig);
    box.textContent = '';
    if (!texts) return;
    var b = document.createElement('b'); b.setAttribute('aria-hidden', 'true');
    b.textContent = (texts[2] ? texts[2] + ' ' : '') + texts[0];
    box.appendChild(b); box.appendChild(document.createTextNode(' ' + texts[1]));
  }
  function renderHomeFrost() {
    var box = document.getElementById('homeFrost'); if (!box) return;
    var x = homeFrostData && satFresh() ? frostTexts(homeFrostData) : null;
    if (x) x.push(homeFrostData.frost_guard_state === 'active' ? '❄' : '⚠');
    frostDraw(box, 'homeFrostSay', x);
    box.hidden = !x;
  }
  function satRenderFrost(d) {
    var box = document.getElementById('satFrost'); if (!box) return;
    var x = frostTexts(d), none = d.frost_guard_state === 'no_room_temp';
    if (x) x.push(d.frost_guard_state === 'active' ? '❄' : '⚠');
    frostDraw(box, 'satFrostSay', x);
    if (none) { box.textContent = t('tools.frost_none'); box.removeAttribute('data-sig'); }
    box.className = x ? 'pic-banner warn' : 'sat-hint';
    box.hidden = !x && !none;
  }
  function frostRow(d) {
    var v = { active: 'kv_frost_active', active_no_room_temp: 'kv_frost_lost', ready: 'kv_frost_ready', no_room_temp: 'kv_frost_none', off: 'kv_frost_off' }[d.frost_guard_state];
    return v ? [t('tools.kv_frost'), t('tools.' + v, { temp: satFmt(d.frost_guard_room_temp, 1, ' °C') })] : null;
  }

  // TASK-954: wire the OUTSIDE reading to the actual weather-data API. When
  // weather compensation is enabled and the last Open-Meteo fetch is valid,
  // its temperature drives OUTSIDE; otherwise OUTSIDE falls back to the OT-bus
  // Toutside (MsgID 27) / otmonitor value (the OT case 27 + fetchSeed both yield
  // to model.wxValid). Polled slowly — weather changes on the minute scale.
  // TASK-1875: a weather value that is no longer refreshed is dropped, not kept: OUTSIDE (and the
  // graph's outside column) goes empty until the OT bus (MsgID 27) or the next valid fetch fills it.
  // Before, only wxValid was cleared, so the last weather value was recorded for hours.
  function dropWeatherOutside() {
    if (model.wxValid) { model.outside = null; scheduleRender(); }
    model.wxValid = false;
  }
  var wxBusy = false;   // TASK-1875: one weather request at a time, also when hide/show toggles fast
  var wxAt = 0, wxOff = false;   // TASK-3854: when the value was asked, and whether the last answer said that the weather is switched off
  function fetchWeather(bg) {
    if ((document.hidden && bg !== true) || wxBusy) return;   // TASK-1741
    wxBusy = true;
    return fetch(APIGW + 'v2/sat/weather').then(function (r) { return r.ok ? r.json() : null; }).then(function (w) {
      if (!w) return;
      wxOff = w.enabled === false;
      if (w.enabled && w.valid) {
        var t = parseFloat(w.temperature);
        if (!isNaN(t)) { wxAt = Date.now(); model.outside = t; model.wxValid = true; scheduleRender(); return; }
      }
      dropWeatherOutside();
    }).catch(function () { }).then(function () { wxBusy = false; });
  }
  // TASK-1837: which appliance labels Home shows for the effective source (1 gas, 2 heat pump, 3 hybrid,
  // 4 on/off heat pump); nothing while sat/status has not answered. hpDrawing: the schematic's heat pump.
  function applianceTags(src, known) {
    if (!known) return { gas: false, hp: false, hpDrawing: false };
    return { gas: src === 1 || src === 3, hp: src === 2 || src === 3 || src === 4, hpDrawing: src === 2 || src === 4 };
  }
  function applyApplianceToggle() {
    var a = applianceTags(effectiveSource(), sat.srcKnown);
    var svg = document.getElementById('schem'); if (svg) svg.classList.toggle('heatpump', a.hpDrawing);
    document.querySelectorAll('#applTags .appl-tag').forEach(function (s) {
      s.hidden = !(s.dataset.appl === 'hp' ? a.hp : a.gas);
    });
  }

  // TASK-1735 (Robert 2026-11-08, reverses TASK-1717's TT= dial): the UI controls temperatures only
  // while SAT owns them. SAT on: the dial sets the SAT target. SAT off: the thermostat controls the
  // temperature and the dial only shows its values; +/- are hidden and a press sends nothing.
  // A press before sat/status has answered asks for it first.
  var dialOffShown = '';
  function applyDialMode() {
    var off = sat.owns === false;
    ['bUp', 'bDown'].forEach(function (id) { var b = document.getElementById(id); if (b) b.style.display = off ? 'none' : ''; });
    var c = document.getElementById('bCmd');
    if (c && off) { dialOffShown = t('sensors.dial_sat_off'); c.textContent = dialOffShown; }
    else if (c && dialOffShown && c.textContent === dialOffShown) c.textContent = '';
  }
  // Presses while the one sat/status ask is out add up and are applied once it answers.
  var dialAsk = null;
  function stepTarget(delta) {
    if (sat.owns === null) {
      if (dialAsk) { dialAsk.delta += delta; return; }
      dialAsk = { delta: delta };
      fetchWithRetry(APIGW + 'v2/sat/status', undefined, satLowHeap ? 1 : 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        var st = j && (j.sat || j), d = dialAsk.delta; dialAsk = null;
        sat.owns = !!(st && (st.enabled || st.fallback_active)); applyDialMode(); stepTarget(d);
      }).catch(function () { dialAsk = null; txt('bCmd', t('sensors.dial_set_failed_unknown')); });
      return;
    }
    if (!sat.owns) { applyDialMode(); return; }
    var base = (satFresh() && sat.target !== null && !isNaN(sat.target)) ? sat.target : (model.roomSet !== null ? model.roomSet : 20);
    var tv = Math.max(5, Math.min(30, Math.round((base + delta) * 2) / 2));   // not t: that is the translate function
    txt('bCmd', t('sensors.dial_setting_target', { value: tv.toFixed(1) }));
    fetch(APIGW + 'v2/sat/target', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ value: '' + tv }) })
      .then(function (r) {
        if (r.ok) { sat.target = tv; txt('bSet', t('sensors.dial_target', { value: tv.toFixed(1) })); txt('bCmd', t('sensors.dial_target_set', { value: tv.toFixed(1) })); }
        else txt('bCmd', t('sensors.dial_set_failed_http', { status: r.status }));
      }).catch(function () { txt('bCmd', t('sensors.dial_set_failed')); });
  }

  // Grouped chain map: Heating bus / Network / Integrations / This browser, each
  // row with state badge (icon + word), explanation, per-link fix hint when down,
  // and recency — the mockup's "locate the break and tell the user how to fix it".
  var CONN_GROUPS = [
    { id: 'bus', key: 'sensors.conn_group_bus' },
    { id: 'net', key: 'sensors.conn_group_net' },
    { id: 'int', key: 'sensors.conn_group_int' },
    { id: 'ses', key: 'sensors.conn_group_ses' }
  ];
  // TASK-3732: a grey thermostat is absent, not switched off
  function connBadgeLabel(c) {
    if (c.s === 'st-unknown' && c === CONN.ws) return t('conn.st_connecting');   // TASK-3914
    return (c.s === 'st-off' && c === CONN.therm) ? t('conn.st_not_connected') : (STLABEL[c.s] || '—');
  }
  function connDetailRow(key) {
    var c = CONN[key];
    var row = document.createElement('div'); row.className = 'connrow ' + c.s;
    var badge = document.createElement('span'); badge.className = 'badge';
    badge.textContent = (c.s === 'st-mode') ? ('⇄ ' + (c.value || '?').toUpperCase()) : ((STICON[c.s] || '?') + ' ' + connBadgeLabel(c));
    var body = document.createElement('div'); body.className = 'body';
    var nm = document.createElement('div'); nm.className = 'nm'; nm.textContent = c.icon + ' ' + c.name;
    body.appendChild(nm);
    var det = c.detail || (c.seen != null ? connRecency(c) : '');
    if (det) { var dd = document.createElement('div'); dd.className = 'det'; dd.textContent = det; body.appendChild(dd); }
    // The exp line describes the healthy state ("… is answering") — showing it
    // while the node is down/degraded contradicts the fix hint, so omit it there.
    // TASK-3732: an absent or not yet known thermostat is not "talking to the gateway" either.
    var noTherm = c === CONN.therm && (c.s === 'st-off' || c.s === 'st-unknown') || (c === CONN.ws && c.s === 'st-unknown');
    if (c.exp && c.s !== 'st-down' && c.s !== 'st-warn' && !noTherm) { var ex = document.createElement('div'); ex.className = 'exp'; ex.textContent = c.exp; body.appendChild(ex); }
    if (key === 'ws' && wsPaused) { var ph = document.createElement('div'); ph.className = 'exp'; ph.textContent = t('graph.conn_ws_paused_hint'); body.appendChild(ph); }
    if ((c.s === 'st-down' || c.s === 'st-warn') && c.fix && !(key === 'ws' && wsPaused)) { var fx = document.createElement('div'); fx.className = 'fix'; fx.textContent = '▸ ' + c.fix; body.appendChild(fx); }
    if (key === 'ws' && wsPaused) {
      var rb = document.createElement('button'); rb.type = 'button'; rb.className = 'fs-btn primary'; rb.id = 'wsResumeBtn';
      rb.textContent = t('graph.conn_ws_resume'); rb.addEventListener('click', wsResume); body.appendChild(rb);
    }
    row.appendChild(badge); row.appendChild(body);
    return row;
  }
  function renderConnDetail() {
    var box = document.getElementById('connDetail'); if (!box) return;
    box.textContent = '';
    CONN_GROUPS.forEach(function (g) {
      var keys = Object.keys(CONN).filter(function (k) { return CONN[k].grp === g.id; });
      if (!keys.length) return;
      var grp = document.createElement('div'); grp.className = 'conngroup';
      var h4 = document.createElement('h3'); h4.textContent = t(g.key); grp.appendChild(h4);
      keys.forEach(function (k) { grp.appendChild(connDetailRow(k)); });
      box.appendChild(grp);
    });
  }

  function showSupTip(id, e) {
    var tip = document.getElementById('supTip'); if (!tip) return;
    var sx = stats[id];
    tip.textContent = '';
    var b = document.createElement('b'); b.textContent = id; tip.appendChild(b);
    // Spec name from the firmware OTmap for ALL cells (even never-seen ones).
    var m = (typeof OTMSG !== 'undefined' && OTMSG[id]) ? OTMSG[id] : null;
    var nm = (m && m.name) ? m.name : (sx ? (sx.label || t('sensors.tip_seen')) : t('sensors.tip_not_seen'));
    tip.appendChild(document.createTextNode(' ' + nm));
    tip.style.left = e.clientX + 'px'; tip.style.top = e.clientY + 'px'; tip.style.opacity = '1';
  }
  function hideSupTip() { var tip = document.getElementById('supTip'); if (tip) tip.style.opacity = '0'; }

  function downloadBlob(blob, name) {
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  function ts() { var d = new Date(); function p(n) { return (n < 10 ? '0' : '') + n; } return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' + p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds()); }
  function exportCsv() {
    var arr = windowedSamples(), keys = graphKeys(arr), more = [];
    arr.forEach(function (s) { Object.keys(s.x || {}).forEach(function (k) { if (more.indexOf(k) < 0) more.push(k); }); });   // TASK-3854: BLE, S0, SAT rooms
    more.sort();
    function cell(x) { return x === null || x === undefined ? '' : x; }
    var lines = ['epoch_ms,' + keys.map(function (k) { return k.replace(':', '_'); }).concat(more).join(',')];
    arr.forEach(function (s) { lines.push(s.t + ',' + keys.map(function (k) { return cell(gVal(s, k)); }).concat(more.map(function (k) { return s.x ? cell(s.x[k]) : ''; })).join(',')); });
    downloadBlob(new Blob([lines.join('\n')], { type: 'text/csv' }), 'otgw-graph-' + ts() + '.csv');
  }
  // TASK-1267: an SVG drawn as an image cannot load v2-bundle.css, so .axis-txt text rendered
  // black on the dark canvas. Copy the computed paint and font of every <text> onto the clone.
  // A computed colour, or the fallback when it is empty or transparent.
  function paintOr(v, fb) { return v && v !== 'transparent' && !/^rgba\(.*,\s*0\)$/.test(v) ? v : fb; }
  function inlineSvgTextStyles(src, clone) {
    var a = src.querySelectorAll('text'), b = clone.querySelectorAll('text');
    for (var i = 0; i < a.length && i < b.length; i++) {
      var cs = getComputedStyle(a[i]), fill = cs.fill;
      b[i].setAttribute('fill', paintOr(fill !== 'none' ? fill : '', '#8b949e'));
      b[i].setAttribute('font-size', cs.fontSize || '10px');
      b[i].setAttribute('font-family', cs.fontFamily || 'monospace');
      if (cs.fontWeight && cs.fontWeight !== '400' && cs.fontWeight !== 'normal') b[i].setAttribute('font-weight', cs.fontWeight);   // TASK-1821: panel titles
    }
  }
  // Visible legend entries ([{color, label}]); a series hidden with a click (opacity .4) is left out.
  function legendEntries() {
    var lg = document.getElementById('gLegend'), out = [];
    if (!lg) return out;
    for (var i = 0; i < lg.children.length; i++) {
      var sp = lg.children[i], sw = sp.firstChild;
      if (parseFloat(sp.style.opacity) < 1) continue;   // the browser reads '.4' back as '0.4'
      // A dashed swatch (dashed series, TASK-2037; dashed marks, TASK-1914) carries its colour in the top border.
      var st = (sw && sw.style) || {}, bgc = st.background && st.background !== 'none' ? st.background : '';
      out.push({ color: bgc || st.borderTopColor || '#8b949e', dash: st.borderTopStyle === 'dashed', label: sp.textContent });
    }
    return out;
  }
  // Flow the entries left to right, wrapping at width w. measure(label) gives the text width.
  // Swatch 14 px + 5 px gap, 14 px between entries, 16 px per row, 5 px padding top and bottom.
  function layoutLegend(entries, w, measure) {
    var x = 6, row = 0, items = [];
    entries.forEach(function (e) {
      var need = 14 + 5 + measure(e.label);
      if (x > 6 && x + need > w - 6) { x = 6; row++; }
      items.push({ x: x, row: row, color: e.color, dash: !!e.dash, label: e.label });
      x += need + 14;
    });
    return { items: items, height: entries.length ? row * 16 + 26 : 0 };
  }
  function exportPng() {
    var svg = document.getElementById('gstrip'); if (!svg) return;
    var vb = svg.viewBox && svg.viewBox.baseVal, W = (vb && vb.width) || 780, H = (vb && vb.height) || 262, SC = 2;
    var clone = svg.cloneNode(true);
    var gc = clone.querySelector && clone.querySelector('.gcursor'); if (gc && gc.parentNode) gc.parentNode.removeChild(gc);   // TASK-1297: no readout cursor in the PNG
    inlineSvgTextStyles(svg, clone);
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    clone.setAttribute('width', W); clone.setAttribute('height', H);
    var xml = new XMLSerializer().serializeToString(clone);
    // Same theme as on screen: card background and legend label colour are the computed values.
    var card = (svg.closest && svg.closest('.graphcard')) || svg.parentNode;
    var bg = paintOr(card ? getComputedStyle(card).backgroundColor : '', '#0d1117');
    var lgEl = document.getElementById('gLegend'), lcs = lgEl ? getComputedStyle(lgEl.firstChild || lgEl) : null;
    var lcol = paintOr(lcs && lcs.color, '#c9d1d9'), lfont = '11px ' + ((lcs && lcs.fontFamily) || 'monospace');
    var entries = legendEntries();
    var img = new Image();
    img.onload = function () {
      var c = document.createElement('canvas'), ctx = c.getContext('2d');
      ctx.font = lfont;
      var lay = layoutLegend(entries, W, function (t) { return ctx.measureText(t).width; });
      c.width = W * SC; c.height = (lay.height + H) * SC;
      ctx.scale(SC, SC);
      ctx.fillStyle = bg; ctx.fillRect(0, 0, W, lay.height + H);
      ctx.font = lfont; ctx.textBaseline = 'middle';
      lay.items.forEach(function (it) {
        var cy = 5 + it.row * 16 + 8;
        ctx.fillStyle = it.color;
        if (it.dash) { ctx.fillRect(it.x, cy - 1, 5, 2); ctx.fillRect(it.x + 9, cy - 1, 5, 2); }   // 5 4 dash, like the line
        else ctx.fillRect(it.x, cy - 1.5, 14, 3);
        ctx.fillStyle = lcol; ctx.fillText(it.label, it.x + 19, cy);
      });
      ctx.drawImage(img, 0, lay.height, W, H);
      c.toBlob(function (blob) { if (blob) downloadBlob(blob, 'otgw-graph-' + ts() + '.png'); });
    };
    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(xml)));
  }
  // ---------- Monitor > Graph auto-save (TASK-971) ----------
  var gAutoPngTimer = null, gAutoCsvTimer = null;
  function toggleAutoPng(chip) {
    if (gAutoPngTimer) { clearInterval(gAutoPngTimer); gAutoPngTimer = null; chip.classList.remove('on'); }
    else { gAutoPngTimer = setInterval(exportPng, 300000); chip.classList.add('on'); }   // every 5 min
  }
  function toggleAutoCsv(chip) {
    if (gAutoCsvTimer) { clearInterval(gAutoCsvTimer); gAutoCsvTimer = null; chip.classList.remove('on'); }
    else { gAutoCsvTimer = setInterval(exportCsv, 300000); chip.classList.add('on'); }   // every 5 min
  }

  // ---------- Monitor > Log power-features (TASK-970) ----------
  function downloadLog() {
    downloadBlob(new Blob([logBuf.join('\n')], { type: 'text/plain' }), 'otgw-log-' + ts() + '.txt');
  }
  function toggleCapture(chip) {   // TASK-1227
    // Leaving Capture trims to 2000 lines on the next frame: save the capture first.
    if (LOG_MAX === LOG_CAPTURE && logBuf.length > LOG_DEF) downloadLog();
    LOG_MAX = LOG_MAX === LOG_DEF ? LOG_CAPTURE : LOG_DEF;
    chip.classList.toggle('on', LOG_MAX === LOG_CAPTURE);
  }
  function toggleAutoDl(chip) {
    if (logAutoDlTimer) { clearInterval(logAutoDlTimer); logAutoDlTimer = null; chip.classList.remove('on'); }
    else { logAutoDlTimer = setInterval(downloadLog, 900000); chip.classList.add('on'); }   // every 15 min
  }
  function flushStreamChunk() {   // TASK-1476: download the frames since the last part
    if (!logStreamChunk || !logStreamChunk.length) return;
    downloadBlob(new Blob([logStreamChunk.join('\n') + '\n'], { type: 'text/plain' }), 'otgw-stream-' + ts() + '.txt');
    logStreamChunk = [];
  }
  function toggleStream(chip) {
    if (logStreamWriter) { try { logStreamWriter.close(); } catch (e) { } logStreamWriter = null; chip.classList.remove('on'); return; }
    if (logStreamChunk) { clearInterval(logStreamTimer); logStreamTimer = null; flushStreamChunk(); logStreamChunk = null; chip.classList.remove('on'); return; }
    if (!window.showSaveFilePicker) {   // plain HTTP (or Firefox/Safari): part files every 5 min
      logStreamChunk = []; logStreamTimer = setInterval(flushStreamChunk, 300000); chip.classList.add('on'); return;
    }
    window.showSaveFilePicker({ suggestedName: 'otgw-log-' + ts() + '.txt', types: [{ description: t('sensors.save_picker_text_log'), accept: { 'text/plain': ['.txt'] } }] })
      .then(function (h) { return h.createWritable(); })
      .then(function (w) { logStreamWriter = w; chip.classList.add('on'); })
      .catch(function () { });
  }

  // ---------- Monitor > Statistics > gateway overrides + boiler-unsupported (TASK-969) ----------
  function statMuted(t) { var d = document.createElement('div'); d.className = 'ble-row'; d.style.color = 'var(--muted)'; d.textContent = t; return d; }
  function statRow(title, meta) {
    var row = document.createElement('div'); row.className = 'ble-row';
    var nm = document.createElement('div'); nm.className = 'ble-nm'; nm.textContent = title;
    if (meta) { var m = document.createElement('span'); m.className = 'ble-mac'; m.textContent = meta; nm.appendChild(m); }
    row.appendChild(nm); return row;
  }
  // The same rows as Home and the panel, also on OT-Direct (TASK-3976). fetchOverrides() draws them again after every answer while
  // this tab is open, so with the 15 s health poll (TASK-4006). Before the first list it is not known whether there are overrides.
  function renderStatsOvr() {
    var el = document.getElementById('ovStatList'); if (!el) return; el.textContent = '';
    if (!ovrKnown) { el.appendChild(statMuted(t('graph.conn_checking'))); return; }
    var list = ovrNow();
    if (!list.length) { el.appendChild(statMuted(t('sensors.overrides_none'))); return; }
    list.forEach(function (o) { el.appendChild(statRow(t('sensors.msgid_title', { id: o.id, name: ovrName(o) }), ovrMeta(o))); });
  }
  // The last list the gateway gave. An error answer says nothing about the boiler, so it keeps the rows; without a list yet the
  // answer is unknown, not "None" (TASK-4008).
  var boilerUnsup = null;
  function fetchStatsPanels() {
    renderStatsOvr();
    if (ovrIface !== null) fetchOverrides(ovrIface);   // null: the first health answer names the board and asks for the list (fetchConn)
    fetchWithRetry(APIGW + 'v2/otgw/boiler-support', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }).then(function (j) {
      if (j && Array.isArray(j.unsupported_read) && Array.isArray(j.unsupported_write)) boilerUnsup = j;
      (i18nAgain.boilerUnsup = function () {
        var el = document.getElementById('boilerUnsupList'); if (!el) return; el.textContent = '';
        if (!boilerUnsup) { el.appendChild(statMuted(t('sensors.unknown'))); return; }
        var rd = boilerUnsup.unsupported_read, wr = boilerUnsup.unsupported_write;
        if (!rd.length && !wr.length) { el.appendChild(statMuted(t('sensors.boiler_unsupported_none'))); return; }
        function add(arr, mode) { arr.forEach(function (e) { var name = (e.friendly && e.friendly.length) ? e.friendly : (e.label || t('sensors.unknown')); el.appendChild(statRow(t('sensors.msgid_title', { id: e.id, name: name }), mode)); }); }
        add(rd, t('sensors.mode_read')); add(wr, t('sensors.mode_write'));
      })();
    }).catch(function () { });
  }

  // ---------- Advanced: shared device/info snapshot ----------
  // device/info is the heavy chunked endpoint (heap-gated). Fetch it once and
  // cache for a few seconds so opening PIC → Debug → System in quick succession
  // does not hammer it. Never polled — only fetched on Advanced sub-tab open.
  var devInfoCache = null, devInfoTs = 0, devInfoInflight = null;
  var devInfoGen = 0;
  function dropDeviceInfo() { devInfoGen++; devInfoCache = null; devInfoTs = 0; devInfoInflight = null; powerCutInfo = null; }
  function withDeviceInfo(cb) {
    var now = Date.now();
    if (devInfoCache && (now - devInfoTs) < 8000) { cb(devInfoCache); return; }
    if (devInfoInflight) { devInfoInflight.push(cb); return; }
    var waiting = devInfoInflight = [cb], gen = devInfoGen;
    fetchWithRetry(APIGW + 'v2/device/info').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var d = (j && j.device) || null;
      if (d && gen === devInfoGen) {
        devInfoCache = d; devInfoTs = Date.now();
        applyWorkerFail(d);   // TASK-3690: fresh answers only, never the stale cache
        simActive = (d.otgwsimulation === true || d.otgwsimulation === 'true');
        if (!hdrFilled) { try { fillHeaderIdentity(d); if (d.otdmode) setOtdMode(d.otdmode); } catch (e) { } }   // TASK-3335
        try { updatePowerCut(d); } catch (e) { }   // TASK-3709
      }
      var cbs = waiting; if (devInfoInflight === waiting) devInfoInflight = null;
      // A failed/empty answer passes the stale cache if we have one, else null
      // ("unknown"): callers must never derive a negative capability verdict
      // (e.g. "No PIC") from null — only from an explicit successful snapshot.
      cbs.forEach(function (fn) { try { fn(d || devInfoCache); } catch (e) { } });
    }).catch(function () {
      var cbs = waiting; if (devInfoInflight === waiting) devInfoInflight = null;
      cbs.forEach(function (fn) { try { fn(devInfoCache); } catch (e) { } });
    });
  }
  function yesno(b) { return (b === undefined || b === null) ? undefined : (b === false || b === 'false' || b === 0) ? t('sensors.no') : t('sensors.yes'); }

  // ---------- Advanced > Debug Information (TASK-967/982) ----------
  function fetchDebug() {
    // Grouped device info (mockup devinfo-groups), from the cached device/info snapshot.
    withDeviceInfo(function (d) { renderDebugGroups(d || {}); });
    // Crashlog: green ok-banner when clean; the detail <pre> only when a crash exists.
    fetchWithRetry(APIGW + 'v2/device/crashlog', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var c = (j && j.crashlog) || {};
      var ok = document.getElementById('dbgCrashOk'), pre = document.getElementById('dbgCrash');
      if (!c.available) { if (ok) ok.style.display = ''; if (pre) pre.style.display = 'none'; }
      else { if (ok) ok.style.display = 'none'; if (pre) { pre.style.display = ''; var ct = ((c.summary || '') + '\n\n' + (c.details || '')).trim(); i18nText(pre, ct ? '' : 'sensors.crash_no_detail', ct); } }
    }).catch(function () {
      var ok = document.getElementById('dbgCrashOk'), pre = document.getElementById('dbgCrash');
      if (ok) ok.style.display = 'none'; if (pre) { pre.style.display = ''; i18nText(pre, '', '—'); }
    });
    // Raw /api/v2/debug dump preserved behind the collapsible (nothing lost from the old tab).
    fetchWithRetry(APIGW + 'v2/debug', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var el = document.getElementById('dbgInfo'); if (!el) return;
      var d = (j && j.debug) || j || {};
      var keys = Object.keys(d);
      i18nText(el, keys.length ? '' : 'sensors.debug_none', keys.map(function (k) { return k + '  =  ' + d[k]; }).join('\n'));
    }).catch(function () { var el = document.getElementById('dbgInfo'); if (el) i18nText(el, 'sensors.debug_load_failed'); })
      // The recording status goes after the two reads above, so this panel keeps ADR-165's two calls in flight.
      .then(function () { diagRecCall('GET', '/status'); });
  }

  // ---------- Advanced > Debug: diagnostic recording (TASK-1700, ADR-213) ----------
  // Start/stop through POST /api/v2/diag/recording/start|stop, status from .../status, download as one
  // GET of /api/v2/diag/recording through a download link (the browser streams it; no fetch, no burst).
  // One diag call at a time: a click while a call runs is ignored.
  var diagRecBusy = false, diagRecWired = false;
  function diagRecSize(bytes) {
    return bytes >= 1048576 ? (bytes / 1048576).toFixed(1) + ' MB' : Math.round(bytes / 1024) + ' KB';
  }
  function renderDiagRec(r, note) {
    var st = document.getElementById('diagRecStatus'), start = document.getElementById('diagRecStart');
    var stop = document.getElementById('diagRecStop'), dl = document.getElementById('diagRecDownload');
    if (!st) return;
    i18nAgain.diagRec = function () { renderDiagRec(r, note); };
    var text;
    if (!r) text = t('sensors.rec_status_unavailable');
    else if (r.state === 'recording') {
      var recParts = [t(r.psram ? 'sensors.rec_recording_psram' : 'sensors.rec_recording', { size: diagRecSize(r.ring_bytes || 0), blocks: r.ring_blocks || 0 })];
      if (r.dropped) recParts.push(t('sensors.rec_dropped', { count: r.dropped }));
      // ADR-213: without PSRAM the ring is a heap block that Stop frees, so the data goes with it
      if (!r.psram) recParts.push(t('sensors.rec_no_psram_warning'));
      text = recParts.join(' · ');
    } else if (r.psram === false) text = t('sensors.rec_needs_psram');   // TASK-3350: no PSRAM, the recorder is unavailable; Start stays disabled below
    else if (r.state === 'refused') text = t('sensors.rec_refused', { reason: r.reason || t('sensors.rec_refused_default') });
    else text = t(r.has_data ? 'sensors.rec_stopped_data' : 'sensors.rec_stopped_empty');
    var extra = note ? note() : '';   // a function, so this part follows the language too
    st.textContent = extra ? text + ' — ' + extra : text;
    var active = !!(r && r.active);
    if (start) start.disabled = diagRecBusy || active || !!(r && r.psram === false);
    if (stop) stop.disabled = diagRecBusy || !active;
    if (dl) {
      var canDl = !diagRecBusy && !!(r && r.has_data);
      dl.setAttribute('aria-disabled', canDl ? 'false' : 'true');
      dl.style.opacity = canDl ? '' : '.5';
      dl.style.pointerEvents = canDl ? '' : 'none';
      dl.setAttribute('href', APIGW + 'v2/diag/recording');
      dl.setAttribute('download', 'otgw-recording-' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.bin');
    }
  }
  function diagRecCall(method, path) {
    wireDiagRec();
    if (diagRecBusy) return;
    diagRecBusy = true;
    var opts = method === 'POST' ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' } : undefined;
    fetchWithRetry(APIGW + 'v2/diag/recording' + path, opts, 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      diagRecBusy = false;
      var note = (j && j.ok === false && j.result !== 'refused') ? function () { return j.result || t('sensors.rec_not_done'); } : null;
      renderDiagRec((j && j.recording) || null, note);
    }).catch(function () { diagRecBusy = false; renderDiagRec(null, function () { return t('sensors.rec_request_failed'); }); });
  }
  function wireDiagRec() {
    if (diagRecWired) return;
    var start = document.getElementById('diagRecStart'), stop = document.getElementById('diagRecStop');
    if (!start || !stop) return;
    diagRecWired = true;
    start.addEventListener('click', function () { diagRecCall('POST', '/start'); });
    stop.addEventListener('click', function () { diagRecCall('POST', '/stop'); });
  }
  function renderDebugGroups(d) {
    var host = document.getElementById('dbgGroups'); if (!host) return;
    i18nAgain.dbgGroups = function () { renderDebugGroups(d); };
    host.textContent = '';
    var mqttEn;
    if (Object.prototype.hasOwnProperty.call(setData, 'mqttenable')) mqttEn = (('' + setData.mqttenable.value) === 'true') ? t('sensors.yes') : t('sensors.no');
    var wifiQ;
    if (d.wifiquality_text !== undefined) wifiQ = d.wifiquality_text + (d.wifiquality !== undefined ? ' (' + d.wifiquality + '%)' : '');
    // TASK-995: format a byte count as MB (whole when exact) for the Hardware group.
    function fmtMB(b) { if (b === undefined || b === null) return undefined; var m = b / 1048576; return (m % 1 ? m.toFixed(1) : m) + ' MB'; }
    var psramStr = d.psram_found ? t('sensors.psram_size_free', { size: fmtMB(d.psram_size), free: fmtMB(d.psram_free) }) : t('sensors.none');
    var groups = [
      [t('sensors.dbg_grp_firmware'), [
        [t('sensors.dbg_firmware_version'), d.fwversion], [t('sensors.dbg_compiled_on'), d.compiled],
        [t('sensors.dbg_pic_fw_version'), d.picfwversion], [t('sensors.dbg_pic_fw_type'), d.picfwtype],
        [t('sensors.dbg_pic_device_id'), d.picdeviceid], [t('sensors.dbg_board_type'), d.board]
      ]],
      [t('sensors.dbg_grp_network'), [
        [t('sensors.dbg_hostname'), d.hostname], [t('sensors.dbg_ip_address'), d.ipaddress], [t('sensors.dbg_mac_address'), d.macaddress],
        [t('sensors.dbg_wifi_ssid'), d.ssid], [t('sensors.dbg_wifi_stored'), yesno(d.wifi_stored)], [t('sensors.dbg_wifi_rssi'), d.wifirssi], [t('sensors.dbg_wifi_quality'), wifiQ]
      ]],
      [t('sensors.dbg_grp_hardware'), [
        [t('sensors.dbg_chip_model'), (d.chip_model && d.chip_model !== 'unknown') ? d.chip_model : d.chip_model_est], [t('sensors.dbg_chip_id'), d.chipid],
        [t('sensors.dbg_core_version'), d.coreversion], [t('sensors.dbg_sdk_version'), d.sdkversion],
        [t('sensors.dbg_cpu_speed'), d.cpufreq], [t('sensors.dbg_flash_size'), d.flash_size ? fmtMB(d.flash_size) : (d.flashchipsize ? d.flashchipsize + ' MB' : undefined)],
        [t('sensors.dbg_psram'), psramStr], [t('sensors.dbg_littlefs_size'), d.LittleFSsize], [t('sensors.dbg_flash_mode'), d.flashchipmode]
      ]],
      [t('sensors.dbg_grp_memory'), [
        [t('sensors.dbg_free_heap'), d.freeheap], [t('sensors.dbg_max_free_block'), d.maxfreeblock], [t('sensors.dbg_heap_fragmentation'), d.hd_fragmentation_pct],
        [t('sensors.dbg_uptime'), d.uptime], [t('sensors.dbg_reboots'), d.bootcount], [t('sensors.dbg_last_reset'), d.lastreset]
      ]],
      [t('sensors.dbg_grp_integrations'), [
        [t('sensors.dbg_mqtt_connected'), yesno(d.mqttconnected)], [t('sensors.dbg_mqtt_enabled'), mqttEn], [t('sensors.dbg_ntp_enabled'), yesno(d.ntpenable)], [t('sensors.dbg_ntp_timezone'), d.ntptimezone]
      ]]
    ];
    // TASK-1223.18 (gap audit row 36): every device/info field the curated groups above
    // do not show, grouped by prefix like the former classic UI's generic loop.
    // Raw key as the label: the hd_* counters match the MQTT stats topic names. Zero and
    // false are kept (a zero counter is information); otgwsimulation is skipped as classic did.
    var CURATED = ['fwversion', 'compiled', 'picfwversion', 'picfwtype', 'picdeviceid', 'board',
      'hostname', 'ipaddress', 'macaddress', 'ssid', 'wifi_stored', 'wifirssi', 'wifiquality', 'wifiquality_text',
      'chip_model', 'module_kind', 'chip_model_est', 'chipid', 'coreversion', 'sdkversion', 'cpufreq', 'flash_size', 'flashchipsize',
      'psram_found', 'psram_size', 'psram_free', 'LittleFSsize', 'flashchipmode',
      'freeheap', 'maxfreeblock', 'hd_fragmentation_pct', 'uptime', 'bootcount', 'lastreset',
      'mqttconnected', 'ntpenable', 'ntptimezone', 'otgwsimulation'];
    var OTHER = [
      [t('sensors.dbg_grp_otd'), /^otd/, []],
      [t('sensors.dbg_grp_hd'), /^hd_/, []],
      [t('sensors.dbg_grp_perf'), /^perf_/, []],
      [t('sensors.dbg_grp_disc'), /^disc_/, []],
      [t('sensors.dbg_grp_eth'), /^eth_current_/, []],
      [t('sensors.dbg_grp_other'), /^/, []]
    ];
    Object.keys(d).forEach(function (k) {
      if (CURATED.indexOf(k) !== -1) return;
      if (/^otd/.test(k) && !d.otdirectavailable) return;   // TASK-1719: no OT-Direct group in PIC mode
      var v = d[k];
      if (v === undefined || v === null || typeof v === 'object') return;
      for (var i = 0; i < OTHER.length; i++) {
        if (OTHER[i][1].test(k)) { OTHER[i][2].push([k, '' + v]); break; }
      }
    });
    OTHER.forEach(function (g) { if (g[2].length) groups.push([g[0], g[2]]); });
    groups.forEach(function (g) {
      var rows = g[1].filter(function (r) { return r[1] !== undefined && r[1] !== null && r[1] !== ''; });
      if (!rows.length) return;
      var wrap = document.createElement('div'); wrap.className = 'devinfo-group';
      var h = document.createElement('h3'); h.textContent = g[0]; wrap.appendChild(h);
      var bodyEl = document.createElement('div'); bodyEl.className = 'devinfo-rows';
      rows.forEach(function (r) {
        var row = document.createElement('div'); row.className = 'devinforow';
        var c1 = document.createElement('div'); c1.className = 'devinfocolumn1'; c1.textContent = r[0];
        var c2 = document.createElement('div'); c2.className = 'devinfocolumn2'; c2.textContent = '' + r[1];
        row.appendChild(c1); row.appendChild(c2); bodyEl.appendChild(row);
      });
      wrap.appendChild(bodyEl); host.appendChild(wrap);
    });
  }

  // ---------- Advanced > PIC firmware flash (TASK-972/982) ----------
  var PICBASE = location.protocol + '//' + location.host + BASE;   // /pic is a top-level route, not under /api/v2
  var picPollTimer = null, picBusy = false, picDevVer = '', picDevType = '';
  var picGateRetries = 0;
  // done (optional) runs once the header and file list are refreshed, so a caller
  // can chain the next request instead of firing it alongside (TASK-1255).
  function fetchPic(done) {
    var fin = function () { if (typeof done === 'function') done(); };
    var wrap = document.getElementById('picFlash'), none = document.getElementById('picNone');
    withDeviceInfo(function (d) {
      if (!d || d.otcommandinterface === undefined) {
        // Gating snapshot unknown (device/info failed even after retries): never
        // conclude "No PIC" from a missing answer. Show a neutral checking state
        // and re-poll a few times; only a successful snapshot decides the card.
        if (wrap) wrap.style.display = 'none';
        if (none) { none.style.display = ''; i18nText(none, 'adv.pic_checking_caps'); }
        if (picGateRetries < 5) { picGateRetries++; setTimeout(function () { fetchPic(done); }, 2000); }
        else fin();
        return;
      }
      picGateRetries = 0;
      var isPic = (d.otcommandinterface || '') === 'PIC';
      applyPicTabGate(isPic);
      if (wrap) wrap.style.display = isPic ? '' : 'none';      // hidden on OTGW32 / OT-Direct
      if (none) { none.style.display = isPic ? 'none' : ''; if (!isPic) i18nText(none, 'adv.pic_none'); }
      var ssim = document.getElementById('sysSim'); if (ssim) ssim.classList.toggle('hidden', !simActive);
      if (!isPic) { fin(); return; }
      picDevVer = ('' + (d.picfwversion || '')).trim();        // for the .newer highlight
      picDevType = d.picfwtype;
      txt('picHeadDev', d.picdeviceid || '?');
      txt('picHeadType', d.picfwtype || '?');
      txt('picHeadVer', d.picfwversion || '?');
      fetchPicFiles(fin);
    });
  }
  function fetchPicFiles(done) {
    var fin = function () { if (typeof done === 'function') done(); };
    fetchWithRetry(APIGW + 'v2/firmware/files', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (files) {
      renderPicFiles(Array.isArray(files) ? files : ((files && files.files) || []));   // firmware/files is a bare array
      fin();
    }).catch(function () { fin(); });
  }
  function picIcon(sym, title, cls) {
    var b = document.createElement('span'); b.className = 'picbtn' + (cls ? ' ' + cls : '');
    b.textContent = sym; b.title = title; b.setAttribute('role', 'button'); b.tabIndex = 0;
    return b;
  }
  // TASK-3840: one question before a PIC flash. A value the gateway does not know ("?", "unknown", "no pic found") is left out.
  function picKnown(v) { v = ('' + (v || '')).trim(); return /^(\?|unknown|no pic found)$/i.test(v) ? '' : v; }
  function picFlashQuestion(f) {
    return t('adv.pic_flash_confirm', { name: f.name || '',
      current: [picKnown(picDevType), picKnown(picDevVer)].filter(Boolean).join(' ') || t('core.fs_unknown'),
      version: picKnown(f.version).replace(/^v/i, '') || t('core.fs_unknown') });
  }
  function newerThanDevice(fver) {
    var a = parseFloat(fver), b = parseFloat(picDevVer);
    return (!isNaN(a) && !isNaN(b) && a > b);
  }
  function renderPicFiles(files) {
    var el = document.getElementById('picFiles'); if (!el) return; el.textContent = '';
    i18nAgain.picFiles = function () { renderPicFiles(files); };
    if (!files.length) {
      var em = document.createElement('div'); em.className = 'picempty';
      em.textContent = t('adv.pic_no_files');
      el.appendChild(em); return;
    }
    var head = document.createElement('div'); head.className = 'picrow head';
    ['adv.pic_col_name', 'adv.pic_col_version', 'adv.pic_col_size', '', '', ''].forEach(function (k) { var s = document.createElement('span'); s.textContent = k ? t(k) : ''; head.appendChild(s); });
    el.appendChild(head);
    files.forEach(function (f) {
      var row = document.createElement('div'); row.className = 'picrow' + (newerThanDevice(f.version) ? ' newer' : '');
      var nm = document.createElement('span'); nm.className = 'fname'; nm.textContent = f.name || '?';
      var ver = document.createElement('span'); ver.className = 'fver'; ver.textContent = 'v' + (f.version || '?');
      var sz = document.createElement('span'); sz.className = 'fsize'; sz.textContent = ((f.size || 0) >= 1024 ? (f.size / 1024).toFixed(1) + ' KB' : (f.size || 0) + ' B');
      row.appendChild(nm); row.appendChild(ver); row.appendChild(sz);
      var refr = picIcon('⟳', t('adv.pic_refresh_title', { name: f.name || '' }), '');
      refr.addEventListener('click', function () { if (!picBusy) picRefresh(f.name, f.version); });
      var flash = picIcon('⇩', t('adv.pic_flash_title', { name: f.name || '' }), '');
      flash.addEventListener('click', function () {
        if (!picBusy && window.confirm(picFlashQuestion(f)) && !picBusy) startPicFlash(f.name);
      });
      var del = picIcon('🗑', t('adv.pic_delete_title', { name: f.name || '' }), 'del');
      del.addEventListener('click', function () { if (!picBusy && window.confirm(t('adv.pic_delete_confirm', { name: f.name || '' }))) picDelete(f.name); });
      row.appendChild(refr); row.appendChild(flash); row.appendChild(del);
      el.appendChild(row);
    });
  }
  // Update banner. Manual button forces a fresh check (recheck=1); the auto path on
  // PIC-tab open (picUpdatePoll) reads the cached result without re-triggering.
  function renderPicBanner(u) {
    var b = document.getElementById('picBanner'); if (!b) return;
    i18nAgain.picBanner = function () { renderPicBanner(u); };
    b.className = 'pic-banner';
    if (u.failed) { b.textContent = t('adv.pic_update_failed'); return; }
    if (u.status === 'checking') { b.style.display = ''; b.textContent = t('adv.pic_banner_checking'); return; }
    if (u.update_available) { b.style.display = ''; b.classList.add('warn'); b.textContent = t('adv.pic_update_available', { current: u.current || '?', latest: u.latest || '?' }); }
    else if (u.status === 'ready' || u.current) { b.style.display = ''; b.classList.add('ok'); b.textContent = t('adv.pic_up_to_date', { current: u.current || '?' }); }
    else { b.style.display = 'none'; b.textContent = ''; }
  }
  // recheck: drop the cached latest version first (after a flash the PIC type can differ).
  // TASK-1255: a network error during the poll is retried (up to 3 times, 2.5 s apart) and then
  // shown as "Update check failed"; before, one timed-out GET left the banner on "Checking…".
  function picUpdatePoll(done, recheck, tries) {
    var fin = function () { if (typeof done === 'function') done(); };
    tries = tries || 0;
    fetch(APIGW + 'v2/pic/update-check' + (recheck ? '?recheck=1' : '')).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var u = (j && j.pic_update) || {};
      if (u.status === 'checking') { setTimeout(function () { picUpdatePoll(done); }, 2500); renderPicBanner(u); return; }
      renderPicBanner(u);
      fin();
    }).catch(function () {
      if (tries < 3) { setTimeout(function () { picUpdatePoll(done, recheck, tries + 1); }, 2500); return; }
      renderPicBanner({ failed: true });
      fin();
    });
  }
  function checkPicUpdate() {
    renderPicBanner({ status: 'checking' });
    fetch(APIGW + 'v2/pic/update-check?recheck=1').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var u = (j && j.pic_update) || {};
      if (u.status === 'checking') { setTimeout(picUpdatePoll, 2500); return; }
      renderPicBanner(u);
    }).catch(function () { renderPicBanner({ failed: true }); });
  }
  // Gateway settings · PR= values (TASK-1223.17, gap audit row 35). Renders every field
  // of /api/v2/pic/settings (restAPI.ino sendPICsettings) with the former classic
  // UI's decoding (commit 3aa1ef927). Each GET returns the cache AND starts a ~45 s PR= readout cycle
  // on the PIC (a GET during a running cycle is ignored by triggerPICsettingsReadout).
  // So: one GET on tab open, then re-read every 5 s for at most 45 s while the PIC tab
  // stays open, stopping early once every field has arrived. One request at a time.
  // Empty or '--' means "not read yet / not supported": that row is hidden.
  var picSetTimer = null, picSetIter = 0, PICSET_MAX_ITER = 9, PICSET_POLL_MS = 5000;
  function picModeText(m) {
    if (m === undefined || m === null || m === '') return '';
    var s = ('' + m).toLowerCase();
    return s === 'on' ? t('adv.pic_mode_gateway') : s === 'off' ? t('adv.pic_mode_monitor') : s === 'detecting' ? t('adv.pic_mode_detecting') : ('' + m);
  }
  // table values are i18n keys; an unknown code is shown as received.
  function picCode(v, table) { return Object.prototype.hasOwnProperty.call(table, v) ? t(table[v]) : v; }
  function picLetters(v, labels, fn) {
    var out = [];
    for (var i = 0; i < v.length && i < labels.length; i++) out.push(labels[i] + ': ' + fn(v.charAt(i)));
    return out.length ? out.join('\n') : v;
  }
  var PIC_GPIO = { '0': 'adv.pic_gpio_0', '1': 'adv.pic_gpio_1', '2': 'adv.pic_gpio_2', '3': 'adv.pic_gpio_3', '4': 'adv.pic_gpio_4', '5': 'adv.pic_gpio_5', '6': 'adv.pic_gpio_6', '7': 'adv.pic_gpio_7', '8': 'adv.pic_gpio_8' };
  var PIC_LED = { R: 'adv.pic_led_r', X: 'adv.pic_led_x', T: 'adv.pic_led_t', B: 'adv.pic_led_b', O: 'adv.pic_led_o', F: 'adv.pic_led_f', H: 'adv.pic_led_h', W: 'adv.pic_led_w', C: 'adv.pic_led_c', E: 'adv.pic_led_e', M: 'adv.pic_led_m', P: 'adv.pic_led_p' };
  var PIC_VREF_F88 = [0.625, 0.833, 1.042, 1.250, 1.458, 1.667, 1.875, 2.083, 2.292, 2.500];
  var PIC_VREF_F1847 = [0.832, 0.960, 1.088, 1.216, 1.344, 1.472, 1.600, 1.728, 1.856, 1.984];
  function fmtPicSetting(key, v) {
    var tw, lv;
    switch (key) {
      case 'setpoint_override':
        if (v === 'N' || v === '0') return t('adv.pic_ovr_none');
        if (v.length > 1 && v.charAt(0) === 'T') return t('adv.pic_ovr_temp', { temp: v.slice(1) });
        if (v.length > 1 && v.charAt(0) === 'C') return t('adv.pic_ovr_const', { temp: v.slice(1) });
        // TASK-1939: the PIC (PrintOverride, gateway.asm 6.6:2198-2222) prints t/c in lowercase while the thermostat has
        // not yet accepted the TT=/TC= override, and n while a cleared override waits to be released.
        if (v.length > 1 && v.charAt(0) === 't') return t('adv.pic_ovr_temp_pending', { temp: v.slice(1) });
        if (v.length > 1 && v.charAt(0) === 'c') return t('adv.pic_ovr_const_pending', { temp: v.slice(1) });
        if (v === 'n') return t('adv.pic_ovr_clearing');
        return v;
      case 'dhw_override': return picCode(v, { '0': 'adv.pic_dhw_0', '1': 'adv.pic_dhw_1', A: 'adv.pic_dhw_a', P: 'adv.pic_dhw_p' });
      case 'gpio': return picLetters(v, ['A', 'B'], function (c) { return picCode(c, PIC_GPIO); });
      case 'gpio_states': return picLetters(v, ['A', 'B'], function (c) { return c === '1' ? t('adv.pic_high') : t('adv.pic_low'); });
      case 'led': return picLetters(v, ['A', 'B', 'C', 'D', 'E', 'F'], function (c) { return picCode(c, PIC_LED); });
      case 'tweaks':
        tw = [];
        if (v.length >= 1) tw.push(t('adv.pic_tweak_ignore', { state: t(v.charAt(0) === '1' ? 'adv.pic_on' : 'adv.pic_off') }));
        if (v.length >= 2) tw.push(t('adv.pic_tweak_highbyte', { state: t(v.charAt(1) === '1' ? 'adv.pic_on' : 'adv.pic_off') }));
        return tw.length ? tw.join('\n') : v;
      case 'temp_sensor': return picCode(v, { O: 'adv.pic_tsens_o', R: 'adv.pic_tsens_r' });
      case 'smart_power': return picCode(v, { L: 'adv.pic_spower_l', M: 'adv.pic_spower_m', H: 'adv.pic_spower_h', N: 'adv.pic_spower_n' });
      case 'thermostat_detect': return picCode(v, { C: 'adv.pic_tdet_c', I: 'adv.pic_tdet_i', S: 'adv.pic_tdet_s', D: 'adv.pic_tdet_d', A: 'adv.pic_tdet_a' });
      case 'reset_cause': return picCode(v, { B: 'adv.pic_reset_b', C: 'adv.pic_reset_c', E: 'adv.pic_reset_e', L: 'adv.pic_reset_l', O: 'adv.pic_reset_o', P: 'adv.pic_reset_p', S: 'adv.pic_reset_s', U: 'adv.pic_reset_u', W: 'adv.pic_reset_w' });
      case 'voltage_ref':
        lv = parseInt(v, 10);
        if (isNaN(lv) || lv < 0 || lv > 9) return t('adv.pic_vref_level', { level: v });
        return t('adv.pic_vref_detail', { level: lv, f88: PIC_VREF_F88[lv].toFixed(3), f1847: PIC_VREF_F1847[lv].toFixed(3) });
      default: return v;
    }
  }
  // [title, [[label, key, unit]]]; a 'dev:<field>' key reads the device/info snapshot.
  var PIC_SET_GROUPS = [
    ['adv.pic_grp_firmware', [['adv.pic_row_fwver', 'dev:picfwversion', ''], ['adv.pic_row_mode', 'dev:otgwmode', '']]],
    ['adv.pic_grp_active', [['adv.pic_row_setpoint', 'setpoint_override', ''], ['adv.pic_row_setback', 'setback', '°C'], ['adv.pic_row_dhw', 'dhw_override', '']]],
    ['adv.pic_grp_hw', [['adv.pic_row_gpio', 'gpio', ''], ['adv.pic_row_gpiost', 'gpio_states', ''], ['adv.pic_row_led', 'led', ''], ['adv.pic_row_tweaks', 'tweaks', ''],
      ['adv.pic_row_tsens', 'temp_sensor', ''], ['adv.pic_row_spower', 'smart_power', ''], ['adv.pic_row_tdet', 'thermostat_detect', '']]],
    ['adv.pic_grp_diag', [['adv.pic_row_build', 'builddate', ''], ['adv.pic_row_clock', 'clock_mhz', ''], ['adv.pic_row_reset', 'reset_cause', ''],
      ['adv.pic_row_interval', 'standalone_interval', 's'], ['adv.pic_row_vref', 'voltage_ref', '']]]
  ];
  function picSetPresent(v) { return typeof v === 'string' && v.trim() !== '' && v.trim() !== '--'; }
  // Renders and returns how many PR= fields are still missing.
  function renderPicSettings(s, d) {
    var el = document.getElementById('picPrTable'); if (!el) return 0;
    i18nAgain.picSettings = function () { renderPicSettings(s, d); };
    el.textContent = '';
    var missing = 0, shown = 0;
    PIC_SET_GROUPS.forEach(function (g) {
      var rows = [];
      g[1].forEach(function (r) {
        var key = r[1], raw, val;
        if (key.indexOf('dev:') === 0) {
          raw = d[key.slice(4)];
          val = (key === 'dev:otgwmode') ? picModeText(raw) : ((raw === undefined || raw === null) ? '' : ('' + raw).trim());
        } else {
          raw = s[key];
          if (!picSetPresent(raw)) { missing++; return; }
          val = fmtPicSetting(key, ('' + raw).trim());
        }
        if (val === '') return;
        rows.push([t(r[0]), val + (r[2] ? ' ' + r[2] : '')]);
      });
      if (!rows.length) return;
      var h = document.createElement('span'); h.className = 'prg'; h.textContent = t(g[0]); el.appendChild(h);
      rows.forEach(function (r) {
        var k = document.createElement('span'); k.className = 'prk'; k.textContent = r[0];
        var v = document.createElement('span'); v.className = 'prv'; v.textContent = r[1];
        el.appendChild(k); el.appendChild(v); shown++;
      });
    });
    if (missing) {
      var note = document.createElement('span'); note.className = 'prk'; note.style.gridColumn = '1/-1';
      note.textContent = t('adv.pic_missing', { count: missing });
      el.appendChild(note);
    } else if (!shown) {
      var e = document.createElement('span'); e.className = 'prk'; e.textContent = t('adv.pic_none_available'); el.appendChild(e);
    }
    return missing;
  }
  function isAdvVisible(k) {
    var p = document.getElementById('page-advanced'), el = document.getElementById('adv-' + k);
    return !!(p && el && p.classList.contains('active') && el.classList.contains('active'));
  }
  function stopPicSettingsPoll() { if (picSetTimer) { clearTimeout(picSetTimer); picSetTimer = null; } }
  // full: after a PIC flash (TASK-1255). The firmware restarts the PR= cycle then, but
  // the cache still holds the old firmware's values, so nothing reads as missing. Keep
  // re-reading for the whole window, plus 3 reads (15 s) of margin for PR= ticks the
  // firmware defers (status bursts, drip), instead of stopping. Registers that still
  // arrive after the last read show on the next tab open.
  function fetchPicSettings(full) {
    full = (full === true);
    stopPicSettingsPoll();
    picSetIter = 0;
    var el = document.getElementById('picPrTable'); if (!el) return;
    picSettingsNote('adv.pic_reading');
    // device/info once per tab open (cached 8 s); the re-reads below reuse this snapshot.
    withDeviceInfo(function (d) { readPicSettings(d || {}, full); });
  }
  function picSettingsNote(key) {   // one line in place of the table
    var el = document.getElementById('picPrTable'); if (!el) return;
    i18nAgain.picSettings = function () { picSettingsNote(key); };
    el.textContent = '';
    var e = document.createElement('span'); e.className = 'prk'; e.textContent = t(key); el.appendChild(e);
  }
  function readPicSettings(d, full) {
    picSetTimer = null;
    // Plain fetch, no 503 retry: a board without a PIC answers 503 by design.
    fetch(APIGW + 'v2/pic/settings').then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(function (j) {
      if (!isAdvVisible('pic')) return;
      var missing = renderPicSettings((j && j.pic_settings) || {}, d);
      picSetIter++;
      if ((missing || full) && picSetIter < (full ? PICSET_MAX_ITER + 3 : PICSET_MAX_ITER) && !document.hidden) {
        picSetTimer = setTimeout(function () { picSetTimer = null; if (isAdvVisible('pic')) readPicSettings(d, full); }, PICSET_POLL_MS);
      }
    }).catch(function () { picSettingsNote('adv.pic_read_failed'); });
  }
  // Outcome of one /api/v2/pic/flash-status answer (TASK-1255): 'running', 'success',
  // 'error' or 'pending' (not started yet: the firmware starts the flash from loop()
  // after the /pic request has answered). The firmware sets progress 100 on success
  // and -1 on failure, and fills error on failure only. Firmware before TASK-1255 also
  // put PIC_FLASH_LEGACY_OK in error on success and did not clear it when the next
  // flash was requested, so that text counts as success only once this flash was seen
  // running (sawRunning), and as 'pending' before that.
  var PIC_FLASH_LEGACY_OK = 'PIC upgrade was successful';
  function picFlashOutcome(s, sawRunning) {
    s = s || {};
    if (s.flashing) return 'running';
    var err = (s.error === undefined || s.error === null) ? '' : ('' + s.error).trim();
    if (err === PIC_FLASH_LEGACY_OK) return sawRunning ? 'success' : 'pending';
    if (err) return 'error';
    if (s.progress === 100) return 'success';
    if (s.progress === -1) return 'error';
    return 'pending';
  }
  // After a good flash: drop the cached device/info (it still holds the old
  // picfwversion), then refresh header + file list, update banner and PR= table
  // one after another, never side by side (max-2 API rule).
  function picAfterFlash() {
    devInfoTs = 0;
    fetchPic(function () { picUpdatePoll(function () { fetchPicSettings(true); }, true); });
  }
  // picPendingPolls counts valid "not started" answers (cap 10 s). picNoStatusPolls
  // counts polls without a usable answer (a non-OK reply such as a 503 from the REST
  // gate) under their own, longer cap, so a gated burst during a real flash does not
  // end as "the flash did not start".
  var picPendingPolls = 0, PIC_PENDING_MAX = 10, picNoStatusPolls = 0, PIC_NOSTATUS_MAX = 60, picSawRunning = false;
  // The line under the progress bar. The text is a function, so a language change keeps the progress (TASK-4024).
  function picSay(text) {
    i18nAgain.picProg = function () { var e = document.getElementById('picProgTxt'); if (e) e.textContent = text(); };
    i18nAgain.picProg();
  }
  function startPicFlash(name) {
    picBusy = true;
    picPendingPolls = 0; picNoStatusPolls = 0; picSawRunning = false;
    var prog = document.getElementById('picProg'), bar = document.getElementById('picProgBar');
    if (prog) prog.style.display = '';
    if (bar) { bar.style.width = '0%'; bar.style.background = 'var(--accent)'; }
    picSay(function () { return t('adv.pic_flash_starting', { name: name }); });
    fetch(PICBASE + 'pic?action=upgrade&name=' + encodeURIComponent(name)).then(function (r) {
      if (!r.ok) throw 0;
      pollPicFlash();
    }).catch(function () { picSay(function () { return t('adv.pic_flash_start_failed'); }); picBusy = false; });
  }
  function pollPicFlash() {
    if (picPollTimer) clearTimeout(picPollTimer);
    fetch(APIGW + 'v2/pic/flash-status').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var bar = document.getElementById('picProgBar');
      if (!j || !j.flashstatus) {
        if (picNoStatusPolls < PIC_NOSTATUS_MAX) {
          picNoStatusPolls++;
          picSay(function () { return t('adv.pic_flash_nostatus_poll'); });
          picPollTimer = setTimeout(pollPicFlash, 1000);
          return;
        }
        picNoStatusPolls = 0; picSawRunning = false; picBusy = false;
        picSay(function () { return t('adv.pic_flash_nostatus'); });
        setTimeout(fetchPic, 2500);
        return;
      }
      picNoStatusPolls = 0;
      var s = j.flashstatus;
      var p = (typeof s.progress === 'number') ? s.progress : 0;
      var o = picFlashOutcome(s, picSawRunning);
      if (o === 'running') {
        picPendingPolls = 0; picSawRunning = true;
        if (bar) bar.style.width = Math.max(0, Math.min(100, p)) + '%';
        picSay(function () { return t('adv.pic_flash_progress', { name: s.filename || '', percent: p }); });
        picPollTimer = setTimeout(pollPicFlash, 1000);
        return;
      }
      if (o === 'pending' && picPendingPolls < PIC_PENDING_MAX) {
        picPendingPolls++;
        picSay(function () { return t('adv.pic_flash_waiting'); });
        picPollTimer = setTimeout(pollPicFlash, 1000);
        return;
      }
      picPendingPolls = 0; picSawRunning = false;
      picBusy = false;
      if (o === 'success') {
        if (bar) { bar.style.width = '100%'; bar.style.background = 'var(--accent)'; }
        picSay(function () { return s.filename ? t('adv.pic_flash_complete_file', { name: s.filename }) : t('adv.pic_flash_complete'); });
        // The PIC restarts after the flash; give its banner time to report the new version.
        setTimeout(picAfterFlash, 2500);
      } else {
        var err = (s.error === undefined || s.error === null) ? '' : ('' + s.error).trim();
        if (err === PIC_FLASH_LEGACY_OK) err = '';   // a previous flash's result, never this one's error
        if (bar) { bar.style.width = '100%'; bar.style.background = 'var(--hot,#c33)'; }   // progress is -1 on failure
        picSay(function () { return t('adv.pic_flash_error', { reason: err || t(o === 'pending' ? 'adv.pic_flash_not_started' : 'adv.pic_flash_failed') }); });
        setTimeout(fetchPic, 2500);
      }
    }).catch(function () { picBusy = false; picSay(function () { return t('adv.pic_flash_lost'); }); });
  }
  function picRefresh(name, version) {
    (i18nAgain.picBanner = function () { var b = document.getElementById('picBanner'); if (b) b.textContent = t('adv.pic_downloading', { name: name }); })();
    fetch(PICBASE + 'pic?action=refresh&name=' + encodeURIComponent(name) + '&version=' + encodeURIComponent(version || '')).then(function () { setTimeout(fetchPicFiles, 2000); }).catch(function () { });
  }
  function picDelete(name) {
    fetch(PICBASE + 'pic?action=delete&name=' + encodeURIComponent(name)).then(function () { setTimeout(fetchPicFiles, 600); }).catch(function () { });
  }

  // ---------- Advanced > File System — in-page FSexplorer (TASK-982) ----------
  // Mirrors FSexplorer.html against /api/v2/filesystem/files. The listing
  // is a heterogeneous JSON array: file/dir entries {name,size,type} followed by ONE
  // trailing storage-summary {usedBytes,totalBytes,freeBytes,truncated}. All names are
  // device-sourced -> DOM-built with textContent only, never innerHTML.
  var fsCurrentPath = '/';
  // Core UI assets: deleting any of these bricks the very page you are looking at, so
  // the Delete affordance is withheld (parity with the FSexplorer.html protectedFiles guard).
  var FS_PROTECTED = ['v2.html.gz', 'FSexplorer.html.gz', 'favicon.ico', 'settings.png'];
  function fsFmtBytes(n) {
    n = +n || 0;
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1048576).toFixed(2) + ' MB';
  }
  function fsFullPath(name) {
    var p = (fsCurrentPath === '/') ? name : (fsCurrentPath + '/' + name);
    return (p.charAt(0) === '/') ? p : ('/' + p);   // root-absolute so it serves regardless of the page path
  }
  function fetchFsList(path) {
    if (typeof path === 'string') fsCurrentPath = path;
    fetchWithRetry(APIGW + 'v2/filesystem/files?path=' + encodeURIComponent(fsCurrentPath))
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (json) {
        if (!Array.isArray(json)) { renderFsError(); return; }
        var summary = json.length ? json[json.length - 1] : null;
        var files = json.slice(0, -1);
        // LittleFS drops empty directories; if this one vanished, fall back to root.
        if (files.length === 0 && fsCurrentPath !== '/') { fetchFsList('/'); return; }
        files.sort(function (a, b) {
          if (a.type === 'dir' && b.type !== 'dir') return -1;
          if (a.type !== 'dir' && b.type === 'dir') return 1;
          return ('' + a.name).localeCompare('' + b.name, undefined, { sensitivity: 'base' });
        });
        renderFsList(files, summary);
      })
      .catch(function () { renderFsError(); });
  }
  function renderFsError() {
    var body = document.getElementById('fsTableBody'); if (!body) return;
    i18nAgain.fsList = renderFsError;
    body.textContent = '';
    var tr = document.createElement('tr'); var td = document.createElement('td');
    td.colSpan = 4; td.style.color = 'var(--muted)'; td.style.padding = '12px'; td.textContent = t('adv.fs_read_failed') + ' ';
    var retry = document.createElement('button'); retry.className = 'tbtn'; retry.textContent = t('adv.fs_retry');
    retry.addEventListener('click', function () { fetchFsList(); });
    td.appendChild(retry);
    tr.appendChild(td); body.appendChild(tr);
  }
  function renderFsList(files, summary) {
    var body = document.getElementById('fsTableBody'); if (!body) return;
    i18nAgain.fsList = function () { renderFsList(files, summary); };
    body.textContent = '';
    var crumb = document.getElementById('fsCrumb');
    if (crumb) crumb.textContent = t(summary && summary.truncated ? 'adv.fs_crumb_truncated' : 'adv.fs_crumb', { path: fsCurrentPath });

    // Parent row (navigates up one level) whenever we are below root.
    if (fsCurrentPath !== '/') {
      var pr = document.createElement('tr');
      var pc = document.createElement('td'); pc.className = 'fn dir'; pc.textContent = '.. (parent)';
      pc.addEventListener('click', function () { fsNavigate('..'); });
      pr.appendChild(pc);
      var ps = document.createElement('td'); ps.className = 'fsz'; ps.textContent = '<DIR>'; pr.appendChild(ps);
      pr.appendChild(document.createElement('td')); pr.appendChild(document.createElement('td'));
      body.appendChild(pr);
    }

    files.forEach(function (f) {
      var name = '' + (f.name || '');
      var tr = document.createElement('tr');
      if (f.type === 'dir') {
        var dn = document.createElement('td'); dn.className = 'fn dir'; dn.textContent = name + '/';
        dn.addEventListener('click', function () { fsNavigate(name); });
        tr.appendChild(dn);
        var dz = document.createElement('td'); dz.className = 'fsz'; dz.textContent = '<DIR>'; tr.appendChild(dz);
        tr.appendChild(document.createElement('td')); tr.appendChild(document.createElement('td'));
      } else {
        var nn = document.createElement('td'); nn.className = 'fn'; nn.textContent = name; tr.appendChild(nn);
        var sz = document.createElement('td'); sz.className = 'fsz'; sz.textContent = fsFmtBytes(f.size); tr.appendChild(sz);
        var dl = document.createElement('td');
        var a = document.createElement('a'); a.className = 'fsact'; a.textContent = t('adv.fs_download');
        a.href = fsFullPath(name); a.setAttribute('download', name); a.target = '_blank'; a.rel = 'noopener';
        dl.appendChild(a); tr.appendChild(dl);
        var dc = document.createElement('td');
        if (FS_PROTECTED.indexOf(name) === -1) {
          var del = document.createElement('a'); del.className = 'fsact del'; del.href = '#'; del.textContent = t('adv.fs_delete');
          del.addEventListener('click', function (e) { e.preventDefault(); fsDelete(fsFullPath(name), name); });
          dc.appendChild(del);
        }
        tr.appendChild(dc);
      }
      body.appendChild(tr);
    });

    if (summary && summary.usedBytes !== undefined) {
      var usage = document.getElementById('fsUsage');
      if (usage) {
        usage.textContent = '';
        var b = document.createElement('b'); b.textContent = 'LittleFS'; usage.appendChild(b);
        usage.appendChild(document.createTextNode(
          ' ' + t('adv.fs_usage', { used: fsFmtBytes(summary.usedBytes), total: fsFmtBytes(summary.totalBytes), free: fsFmtBytes(summary.freeBytes) })));
      }
      var bar = document.getElementById('fsBar');
      if (bar) {
        var pct = summary.totalBytes ? (summary.usedBytes / summary.totalBytes) * 100 : 0;
        bar.style.width = Math.max(0, Math.min(100, pct)).toFixed(0) + '%';
      }
      var hint = document.getElementById('fsUploadHint');
      if (hint) hint.textContent = t('adv.fs_upload_hint', { free: fsFmtBytes(summary.freeBytes) });
    }
  }
  function fsNavigate(name) {
    if (name === '..') {
      var parts = fsCurrentPath.split('/'); parts.pop();
      fsCurrentPath = (parts.length <= 1) ? '/' : parts.join('/');
      if (fsCurrentPath === '') fsCurrentPath = '/';
    } else {
      fsCurrentPath = (fsCurrentPath === '/') ? ('/' + name) : (fsCurrentPath + '/' + name);
    }
    fetchFsList();
  }
  function fsDelete(fullPath, name) {
    if (!window.confirm(t('adv.fs_delete_confirm', { name: name }))) return;
    fetch(APIGW + 'v2/filesystem/files?delete=' + encodeURIComponent(fullPath), { credentials: 'same-origin' })
      .then(function (r) {
        if (r.ok) { bleToast(t('adv.fs_deleted', { name: name })); fetchFsList(); return; }
        if (r.status === 401 || r.status === 403) bleToast(t('adv.fs_not_authorized'), true);
        else bleToast(t('adv.fs_delete_failed_status', { status: r.status }), true);
      })
      .catch(function () { bleToast(t('adv.fs_delete_failed'), true); });
  }
  function fsDoUpload() {
    var inp = document.getElementById('fsFile'), btn = document.getElementById('fsUpload');
    if (!inp || !inp.files || !inp.files.length) { bleToast(t('adv.fs_choose_file'), true); return; }
    var fd = new FormData(); fd.append('file', inp.files[0], inp.files[0].name);
    if (btn) btn.disabled = true;
    // /upload replies 303 -> FSexplorer.html; redirect:'manual' keeps us here and we
    // refresh the listing ourselves instead of following the redirect.
    fetch(BASE + 'upload?path=' + encodeURIComponent(fsCurrentPath), {
      method: 'POST', body: fd, credentials: 'same-origin', redirect: 'manual'
    }).then(function (r) {
      // An opaqueredirect (type 'opaqueredirect', status 0) is the success path here.
      if (r.type === 'opaqueredirect' || r.ok || r.status === 0) { bleToast(t('adv.fs_uploaded', { name: inp.files[0].name })); }
      else if (r.status === 401 || r.status === 403) { bleToast(t('adv.fs_not_authorized'), true); }
      else if (r.status === 400) { r.text().then(function (why) { bleToast(t('adv.fs_upload_failed_status', { status: why }), true); }); }
      else { bleToast(t('adv.fs_upload_failed_status', { status: r.status }), true); }
      inp.value = ''; if (btn) btn.disabled = true;
      setTimeout(fetchFsList, 400);
    }).catch(function () {
      bleToast(t('adv.fs_upload_failed'), true); if (btn) btn.disabled = false;
    });
  }

  // ---------- Advanced > System — device status + system actions (TASK-982) ----------
  // The three status badges are driven from renderConnStrip() (the SAME wd/mode mapping
  // as the TASK-980 header pill), so there is no vocabulary drift. Opening the tab just
  // re-asserts them and refreshes the cached simulation flag.
  function fetchSystemStatus() {
    renderConnStrip();
    withDeviceInfo(function () { renderConnStrip(); });
  }
  function advAction(act) {
    if (act === 'home') { showPage('home'); return; }
    if (act === 'onboarding') { startOnboarding(); return; }   // TASK-997: re-run the first-time setup wizard on demand
    if (act === 'sat-onboarding') { _satOnbShown = false; startSatOnboarding('rerun'); return; }   // TASK-1012: re-run the SAT setup wizard on demand
    // TASK-3709: these three read device/info at the click; a board that needs a power cut is never restarted from here.
    if (act === 'update') {
      askPowerCut(function (v) {
        if (v.on) window.alert(t('adv.sys_update_usb'));
        else window.location.href = BASE + 'update';   // OTA sketch / filesystem upload page
      });
      return;
    }
    if (act === 'reboot') {
      askPowerCut(function (v) {
        if (v.on) { window.alert(t('adv.sys_reboot_powercut')); return; }
        if (!window.confirm(t('adv.sys_reboot_confirm'))) return;
        bleToast(t('adv.sys_rebooting'));
        fetch(BASE + 'ReBoot', { credentials: 'same-origin' })
          .then(function (r) {
            if (r.ok) return;
            var failed = t('adv.sys_reboot_failed', { status: r.status });
            if (r.status === 409) showRefusal(r, failed); else bleToast(failed, true);
          })
          .catch(function () { });   // socket drops as the device restarts: expected
      });
      return;
    }
    if (act === 'resetwifi') {
      askPowerCut(function (v) {
        // Older firmware judged by boardmode 4 would restart after clearing Wi-Fi: send nothing.
        if (v.on && !v.sent) { window.alert(t('adv.sys_reboot_powercut')); return; }
        if (!window.confirm(t(v.on ? 'adv.sys_wifi_confirm_powercut' : 'adv.sys_wifi_confirm'))) return;
        function cleared() { if (v.on) bleToast(t('adv.sys_wifi_cleared_powercut'), false, 15000); }
        if (!v.on) bleToast(t('adv.sys_wifi_cleared'));
        fetch(BASE + 'ResetWireless' + (v.on ? '?powercut=1' : ''), { credentials: 'same-origin' })
          .then(function (r) {
            if (r.ok) { cleared(); return; }
            var failed = t('adv.sys_reset_failed', { status: r.status });
            if (r.status === 409) showRefusal(r, failed); else bleToast(failed, true);
          })
          .catch(cleared);   // socket drops as the Wi-Fi goes away: expected
      });
    }
  }

  // ---------- Monitor > Log > send raw OTGW command (TASK-965) ----------
  function showCmdStatus(msg, ok) {
    var st = document.getElementById('otCmdStatus'); if (!st) return;
    st.textContent = msg; st.style.display = ''; st.classList.toggle('on', !!ok);
    clearTimeout(st._t); st._t = setTimeout(function () { st.style.display = 'none'; }, 2600);
  }
  function sendOtgwCmd() {
    var inp = document.getElementById('otCmdInput');
    var cmd = ((inp && inp.value) || '').trim();
    if (!cmd) { showCmdStatus(t('tools.cmd_enter'), false); return; }
    // OTGW convention: the two-letter command code is upper-case (tt=20.5 -> TT=20.5).
    // Only the leading code is forced; the value is sent verbatim.
    cmd = cmd.replace(/^([a-zA-Z]{2})/, function (m) { return m.toUpperCase(); });
    // TASK-981: unpause the log so the firmware's '>' echo and the PIC ack are visible.
    // Do it before the POST so a paused pushLog can't swallow an echo that races the
    // response. Restore the Pause button label exactly like its own click handler.
    if (logPaused) {
      logPaused = false;
      drawLogPause();
      if (isMonitorLogVisible()) renderLog();
    }
    fetch(APIGW + 'v2/otgw/commands', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command: cmd })
    }).then(function (r) {
      if (r.status === 202 || r.ok) { showCmdStatus(t('tools.cmd_sent', { cmd: cmd }), true); if (inp) inp.value = ''; return; }
      // TASK-981: surface the firmware's error text ({"error":{"message":...}}) rather
      // than a bare status code (e.g. 413 "Command too long", 503 "No OT interface").
      r.json().then(function (j) {
        var msg = (j && j.error && j.error.message) ? j.error.message : t('tools.error_status', { status: r.status });
        showCmdStatus(msg, false);
      }).catch(function () { showCmdStatus(t('tools.error_status', { status: r.status }), false); });
    }).catch(function () { showCmdStatus(t('tools.send_failed'), false); });
  }

  // ======================= Diagnose page (TASK-1128) =======================
  // Owns #page-diagnose. The page exists only while the PIC runs diagnostic
  // firmware, reported as picfwtype "diagnose" by device/info and by the health
  // poll. A board with no PIC never sends that field at all, so this one test
  // also covers the hardware gate and no board-class check is needed.
  var DIAG_WS_PREFIX = '\x02DIAG';
  var DIAG_MAX_CHARS = 8000;
  var diagAvailable = false;
  var diagAutoShown = false;
  var diagDropInvalid = false;

  function showDiagStatus(msg, ok) {
    var st = document.getElementById('diagStatus'); if (!st) return;
    st.textContent = msg; st.style.display = ''; st.classList.toggle('on', !!ok);
    clearTimeout(st._t); st._t = setTimeout(function () { st.style.display = 'none'; }, 2600);
  }

  // Device text never touches innerHTML. .console is white-space:pre-wrap, so a
  // plain textContent append renders the menu exactly as the PIC sent it.
  function appendDiagnoseOutput(text) {
    var pane = document.getElementById('diagOut');
    if (!pane || !text) return;
    var clean = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    var next = pane.textContent + clean;
    if (diagDropInvalid) {
      // Our own menu request is a bare CR, which the prompt rejects before
      // redrawing. Opening the screen is not the user making a mistake, so drop
      // that one complaint. Trimmed on the accumulated text rather than on this
      // chunk: the reply arrives over several socket frames and the first is
      // often just the newline, which would spend the flag too early.
      next = next.replace(/^\s*Invalid test\n/, '');
      if (next.indexOf('diagnostics - Version') !== -1) diagDropInvalid = false;
    }
    if (next.length > DIAG_MAX_CHARS) next = next.slice(next.length - DIAG_MAX_CHARS);
    pane.textContent = next;
    pane.scrollTop = pane.scrollHeight;
  }

  // Returns true when the frame was diagnose output and has been consumed.
  function handleDiagnoseMessage(d) {
    if (typeof d !== 'string' || d.indexOf(DIAG_WS_PREFIX) !== 0) return false;
    appendDiagnoseOutput(d.substring(DIAG_WS_PREFIX.length));
    return true;
  }

  function sendDiagnoseData(data) {
    return fetch(APIGW + 'v2/otgw/diagnose', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data: data })
    }).then(function (r) {
      if (r.status === 202 || r.ok) return true;
      return r.json().then(function (j) {
        showDiagStatus((j && j.error && j.error.message) ? j.error.message : t('tools.error_status', { status: r.status }), false);
        return false;
      }).catch(function () { showDiagStatus(t('tools.error_status', { status: r.status }), false); return false; });
    }).catch(function () { showDiagStatus(t('tools.send_failed'), false); return false; });
  }

  function sendDiagnoseLine() {
    var inp = document.getElementById('diagInput'); if (!inp) return;
    // CR only. The menu acts on CR, and an LF would submit a second, empty
    // choice and redraw the menu unasked.
    sendDiagnoseData(inp.value + '\r');
    inp.value = '';
    inp.focus();
  }

  // The PIC prints its menu only when asked, so a screen opened after the menu
  // scrolled past would show nothing at all. Ask once, and ONLY while the pane
  // is still empty: a bare CR ends a running test, and a user who started test 2
  // and came back to this page must not have it cancelled underneath them.
  function requestDiagnoseMenu() {
    var pane = document.getElementById('diagOut');
    if (!pane || pane.textContent.length) return;
    setTimeout(function () {
      var p = document.getElementById('diagOut');
      if (!p || p.textContent.length) return;
      diagDropInvalid = true;
      sendDiagnoseData('\r');
      // If no banner ever arrives the flag would stay armed and swallow a real
      // complaint much later. Five seconds is far past any answer this prompt gives.
      setTimeout(function () { diagDropInvalid = false; }, 5000);
    }, 800);
  }

  function wireDiagnoseControls() {
    var inp = document.getElementById('diagInput');
    var btn = document.getElementById('diagSend');
    if (inp && !inp.dataset.wired) {
      inp.dataset.wired = '1';
      inp.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter') { ev.preventDefault(); sendDiagnoseLine(); }
      });
    }
    if (btn && !btn.dataset.wired) {
      btn.dataset.wired = '1';
      btn.addEventListener('click', sendDiagnoseLine);
    }
  }

  function diagnosePageEnter() {
    wireDiagnoseControls();
    var banner = document.getElementById('diagBanner');
    if (banner) {
      // Reachable through a stale localStorage page restore, or by staying put
      // while the PIC is reflashed back to gateway.
      banner.style.display = diagAvailable ? 'none' : '';
      if (!diagAvailable) i18nText(banner, 'tools.diag_not_available');
    }
    if (!diagAvailable) return;
    requestDiagnoseMenu();
    var inp = document.getElementById('diagInput');
    if (inp) inp.focus();
  }

  // Called from the health poll. Reveals the nav entry, and on the first
  // detection brings the screen up by itself, which is the point: on diagnostic
  // firmware there is no OpenTherm telemetry, so every other page is empty.
  // Auto-navigation happens ONCE per page load so it cannot fight the user.
  function applyDiagnoseAvailability(picfwtype) {
    var now = (typeof picfwtype === 'string' && picfwtype.toLowerCase() === 'diagnose');
    if (now === diagAvailable) return;
    diagAvailable = now;
    var seg = document.querySelector('.seg[data-page="diagnose"]');
    if (seg) seg.classList.toggle('hidden', !diagAvailable);
    if (diagAvailable && !diagAutoShown) {
      diagAutoShown = true;
      showPage('diagnose');
    } else if (!diagAvailable) {
      var pg = document.getElementById('page-diagnose');
      if (pg && pg.classList.contains('active')) showPage('home');
    }
  }

  // ======================= SAT page (TASK-986) =======================
  // Owns #page-sat. Polls GET /api/v2/sat/status every 5 s ONLY while the page
  // is visible (satPageStart/Stop, driven by showPage). Renders three cumulative
  // depth layers (Thermostat / Control / Technical) and writes back via the SAT
  // POST routes verified in restAPI.ino: /sat/enable, /sat/target, /sat/preset,
  // /sat/mode, /sat/settings/<name>. Temperature history accumulates client-side
  // across polls (no firmware history endpoint, by design — as in the former classic SAT page).
  var satPollTimer = null;
  var satLastData = null;
  var satLastWeather = null;   // TASK-2015: the last v2/sat/weather answer, for the location hint
  // TASK-1507: SAT beta notice. One text for the wizard's first step and the SAT page notice.
  var SAT_BETA_HEAD = 'SAT controls your boiler. This is a beta firmware.';
  var SAT_BETA_BODY = 'Field data helps us improve it. Please run the capture tool now and then (scripts/capture-mqtt-debug.bat on Windows, scripts/capture-mqtt-debug.sh on Linux or macOS) and share the transcript in the Discord #beta-testing channel (discord.gg/zjW3ju7vGQ) or as a GitHub issue (github.com/rvdbreemen/OTGW-firmware/issues).';
  var SAT_BETA_DISMISS_KEY = 'otgw-v2-satbeta-dismissed';
  // A prerelease firmware has a "-alpha.N" / "-beta.N" part after major.minor.patch (+build metadata dropped).
  function isPrereleaseFw(v) {
    return /^\d+\.\d+\.\d+-[A-Za-z]/.test(('' + (v || '')).trim().replace(/^v/i, '').split('+')[0]);
  }
    // TASK-3861: the notice text is built by JS, so syncSatBetaNotice() runs again on a language change (i18nRerender).
    // _satBetaPrerelease is null until device/info answers (the only place that is asked), then true or false.
    var _satBetaPrerelease = null;
  function syncSatBetaNotice() {
      var box = document.getElementById('satBetaNotice'), tx = document.getElementById('satBetaNoticeText');
      if (!box || !tx) return;
      var closed = false;
      try { closed = sessionStorage.getItem(SAT_BETA_DISMISS_KEY) === '1'; } catch (e) { }
      var cb = document.getElementById('satBetaNoticeClose');
      if (cb && !cb._wired) {
        cb._wired = true;
        cb.addEventListener('click', function () {
          box.style.display = 'none';
          try { sessionStorage.setItem(SAT_BETA_DISMISS_KEY, '1'); } catch (e) { }
        });
      }
      if (closed) { box.style.display = 'none'; return; }
      function paint() {
        var shut = false;
        try { shut = sessionStorage.getItem(SAT_BETA_DISMISS_KEY) === '1'; } catch (e) { }
        if (shut) { box.style.display = 'none'; return; }
        if (_satBetaPrerelease !== true) return;
        tx.textContent = t('tools.sat_beta_head') + ' ' + t('tools.sat_beta_body');
        box.style.display = '';
      }
      if (_satBetaPrerelease === null) {
        withDeviceInfo(function (d) {   // existing device/info snapshot (cached), no extra request path
          if (!d) return;   // unknown: try again on the next poll
          _satBetaPrerelease = isPrereleaseFw(d.fwversion);
          paint();
        });
        return;
      }
      paint();
    }
  var satMarkers = [];
  var satMarkersLoaded = false;
  var satHist = { set: [], flow: [], curve: [], mod: [], flame: [], room: [], out: [], pid: [] };   // TASK-1885: flow = the boiler's actual flow
  var SAT_HIST_MAX = 720;               // ~1 h at the 5 s poll cadence
  var satDhwDirty = false;              // user dragging the DHW slider — defer status echo
  var satEnPending = false, satDhwEnPending = false, satDhwEnabledPending = false, satSimPending = false;  // in-flight POST guards
  var SAT_DHW_SETPOINT_MIN = 30, SAT_DHW_SETPOINT_MAX = 60;   // = SAT_DHW_SETPOINT_MIN/MAX in SATtypes.h (below MIN = off)
  var SAT_MAXTSET_MIN = 20, SAT_MAXTSET_MAX = 80;             // = SAT_MAXTSET_MIN/MAX in SATtypes.h (TASK-1373)
  var satMaxDirty = false;              // user dragging the Max flow slider — defer status echo
  var satModDirty = false;              // user dragging the Max relative modulation slider (TASK-1514)
  var SAT_MODE_LABELS = ['Off', 'Continuous', 'PWM'];      // control_mode enum (the English names are lookup keys, shown through satLbl)
  var SAT_CYCLE_LABELS = ['None', 'Good', 'Overshoot', 'Underheat', 'Short', 'Uncertain', 'Underheat (PWM)', 'Insufficient'];  // last_cycle_class (6/7 added TASK-891.4)
  var SAT_PRESET_NAMES = ['None', 'Away', 'Eco', 'Comfort', 'Sleep', 'Activity', 'Home'];   // active_preset enum
  var SAT_PRESETS = [['home', '🏠'], ['away', '🚪'], ['eco', '🌱'], ['comfort', '🛋'], ['sleep', '🌙'], ['activity', '🏃']];   // [id, emoji]; the text is satLbl('sat_preset', id)
  var SAT_BOILER_LABELS = {
    off: 'Off', idle: 'Idle', preheating: 'Preheating', at_setpoint: 'At setpoint',
    modulating_up: 'Modulating up', modulating_down: 'Modulating down', ignition_surge: 'Ignition surge',
    stalled_ignition: 'Stalled ignition', anti_cycling: 'Anti-cycling', pump_starting: 'Pump starting',
    waiting_flame: 'Waiting flame', overshoot_cooling: 'Overshoot cooling', post_cycle: 'Post-cycle',
    heating: 'Heating', cooling: 'Cooling', heating_hot_water: 'Heating hot water'
  };
  // HTML-escape a text for innerHTML templates (translated strings may contain & < "). The SAT
  // wizard and the BLE roster keep their own local esc(); everywhere else uses this one.
  function esc(s) { return ('' + (s == null ? '' : s)).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }
  // Display text of an enum value: key = tools.<prefix>_<english name, lower-case, non-alphanumerics as _>.
  function satLbl(prefix, name) {
    if (!name) return '—';
    return t('tools.' + prefix + '_' + String(name).toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, ''));
  }
  // Boiler states in which the burner produces no heat. Everything else counts as firing.
  var SAT_BOILER_IDLE = { off: 1, idle: 1, anti_cycling: 1, post_cycle: 1, overshoot_cooling: 1 };
  // Is the burner actually running? Falls back to the control-loop flag only when the
  // firmware did not send boiler_status.
  function satBurnerIsFiring(d) {
    if (!d || d.boiler_status === undefined) return !!(d && d.active);
    return !SAT_BOILER_IDLE[d.boiler_status];
  }
  // TASK-2957 (spec T2 section 2): one display state per status poll; the first match wins.
  // Display only: it reads fields /api/v2/sat/status already sends and changes nothing SAT does.
  function satDisplayState(d, boilerLinkDown) {
    var userEnabled = !!d.enabled, takeover = !userEnabled && !!d.fallback_active;
    if (!userEnabled && !takeover) return d.confirm_state === 'expired' ? 'expired' : 'off';   // ADR-439
    if (d.safety_tripped) return 'stopped';
    if (d.ot_link_lost) return 'paused_ot';
    if (d.outside_temp_missing) return 'paused_outside';
    if (takeover) return 'takeover';
    if (!d.active && d.confirm_state === 'waiting') return 'waiting_confirm';   // ADR-439
    if (!d.active) return boilerLinkDown ? 'waiting_boiler' : 'waiting';
    if (d.window_open) return 'window';
    if (d.summer_active) return 'summer';
    if (satBurnerIsFiring(d)) return 'heating';
    return 'idle';
  }
  // States in which the control loop is not running: the live cards are muted and say why.
  var SAT_STALE_STATES = { stopped: 'stopped', paused_ot: 'paused', paused_outside: 'paused', waiting: 'waiting', waiting_boiler: 'waiting', waiting_confirm: 'waiting', expired: 'stopped' };
  // Spec T2 section 3.1: the IDLE headline uses the tolerance band (stop at target + 0.1,
  // SATchEnable.h) and a display-only 'above target' step at + 1.0.
  function satIdleHeadline(d) {
    var room = satNum(d.room_temp), target = satNum(d.target_temp);
    if (room === null || target === null) return t('tools.sat_big_idle');
    var over = Math.round((room - target) * 100) / 100;
    if (over >= 1.0) return t('tools.sat_big_idle_above');
    if (over >= 0.1) return t('tools.sat_big_at_target');
    var bs = d.boiler_status;
    if (bs === 'anti_cycling') return t('tools.sat_big_idle_anti_cycling');   // TASK-3012: spec T2 3.1 wording
    if (bs && bs !== 'idle' && bs !== 'off' && SAT_BOILER_LABELS[bs]) return t('tools.sat_big_idle_status', { status: satLbl('sat_boiler', SAT_BOILER_LABELS[bs]) });
    return t('tools.sat_big_idle');
  }
  // The boiler link the connection panel shows (CONN.boiler.s from /v2/health).
  function satBoilerLinkDown() { return CONN.boiler.s === 'st-down'; }
  // TASK-3346: two callers, two destinations. 'Set up a source' (state paused_outside) opens the SAT Weather topic on its weather switch
  // (the pointer row sits next to it); every location link (the Technical hint, the pointer button) opens the Settings > Location card.
  function satOpenWeatherSettings() { satOpenSetting('satweatherenable'); }
  function satOpenLocation() { openLocationCard(); }
  // Opens a SAT setting on the SAT Settings tab (TASK-3284): the row's control gets the focus; while SAT is off the
  // fields are locked, so the card heading gets it instead. Only a key of a SAT topic card: the Location has its own card in Settings.
  function satOpenSetting(key) {
    showPage('sat');
    var body = document.getElementById('satBody');
    if (!body || body.className !== 'sv-settings') satShowView('settings');
    // TASK-3345: only the topic on show is in the DOM, so show the topic that holds the key before looking for its row; on a cold
    // start (no settings yet) the topic is remembered and the first render shows it
    var want = satTopicOf(key);
    if (want !== satTopic) { satTopic = want; if (setData) renderSatSettings(); }
    var row = document.querySelector('#satSetL4 .srow[data-key="' + key + '"]');
    var input = row && row.querySelector('input, select');
    var target = (input && !input.disabled) ? input : null;
    if (!target) {
      var grp = row ? row.closest('.set-group') : null;
      target = grp ? grp.querySelector('h3') : document.getElementById('satSetL4');
      if (target) target.setAttribute('tabindex', '-1');
    }
    if (target) { if (target.scrollIntoView) target.scrollIntoView({ block: 'center' }); target.focus(); }
  }
  function satOpenConnection() {
    showPage('monitor', { tab: 'mconn' });   // without a tab Monitor restores its last tab (Log hides the map)
    var m = document.getElementById('connMap');
    if (m && m.scrollIntoView) m.scrollIntoView({ block: 'center' });
  }
  // Sub-line under the headline: one sentence, plus an optional link button.
  function satRenderStateSub(state, takeoverStop) {
    var box = document.getElementById('satStateSub'); if (!box) return;
    var key = { stopped: takeoverStop ? 'sat_sub_stopped_takeover' : 'sat_sub_stopped', paused_ot: 'sat_sub_paused_ot', paused_outside: 'sat_sub_paused_outside',
      takeover: 'sat_sub_takeover', waiting: 'sat_sub_waiting', waiting_boiler: 'sat_sub_waiting_boiler',
      waiting_confirm: 'sat_sub_waiting_confirm', expired: 'sat_sub_expired' }[state];
    var link = { paused_outside: ['sat_sub_source_link', satOpenWeatherSettings], waiting_boiler: ['sat_sub_check_conn', satOpenConnection],
      expired: ['sat_sub_switch_on', function () { var en = document.getElementById('satEnable'); if (!en.checked) en.click(); }] }[state];
    var sig = key ? key + '|' + i18nLang : '';   // TASK-3012: the key, not the state: STOPPED has two wordings
    if (box.getAttribute('data-sig') === sig) return;   // rebuild only on a change, so a focused link keeps its focus
    box.setAttribute('data-sig', sig);
    box.textContent = '';
    box.hidden = !key;
    if (!key) return;
    box.appendChild(document.createTextNode(t('tools.' + key)));
    if (link) {
      var a = document.createElement('button'); a.type = 'button'; a.className = 'sat-link';
      a.textContent = t('tools.' + link[0]); a.addEventListener('click', link[1]);
      box.appendChild(document.createTextNode(' ')); box.appendChild(a);
    }
  }
  // Spec T2 section 3.2: mute the live cards and name the state in their title.
  function satRenderStale(state) {
    var why = SAT_STALE_STATES[state] || '';
    ['satControlStatus', 'satPidKv', 'satPwmKv', 'satCycleMode', 'satHistChart'].forEach(function (id) {
      var el = document.getElementById(id); var card = el && el.closest('.card'); if (!card) return;
      card.classList.toggle('is-stale', !!why);
      var suf = card.querySelector('.sat-card-state'); if (suf) suf.textContent = why ? ' ' + t('tools.sat_card_' + why) : '';
    });
    var live = document.getElementById('satLoopState');
    if (live) live.textContent = why ? t('tools.sat_loop_state_' + why) : (state === 'off' ? t('tools.sat_loop_state_off') : t('h_mon.sat_loop_live'));
  }
  // Heating-curve constants — JS port of satCalcHeatingCurve() in SATcontrol.ino.
  var SAT_HC_FLOOR = 20.0, SAT_HC_RAD = 27.2, SAT_HC_REF = 20.0;

  function satCssVar(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || '#888'; }
  function satNum(v) { return (v !== null && v !== undefined && !isNaN(v)) ? +v : null; }
  function satFmt(v, dp, suf) { var n = satNum(v); return n === null ? '—' : n.toFixed(dp === undefined ? 1 : dp) + (suf || ''); }

  function satPageStart() {
    fetchSatPage();
    // Markers once, then the DHW bounds on every visit, one after the other (no burst).
    var mk = satMarkersLoaded ? Promise.resolve() : fetchSatMarkers();
    satMarkersLoaded = true;
    mk.then(fetchDhwBounds).then(fetchMaxTSetBounds);   // one after the other: at most 2 API calls in flight
    if (satPollTimer) clearInterval(satPollTimer);
    satPollTimer = setInterval(function () { if (!document.hidden) fetchSatPage(); }, 5000);   // TASK-1741
    // TASK-1012: existing SAT users see the wizard once on first SAT-page visit.
    if (setData && setData.satenabled && ('' + setData.satenabled.value) === 'true') maybeShowSatOnboarding('migrate');
    // Wire the "Re-run setup" button (guarded so re-entry doesn't double-bind).
    var rb = document.getElementById('satRerunSetup');
    if (rb && !rb._wired) { rb._wired = true; rb.addEventListener('click', function () { _satOnbShown = false; startSatOnboarding('rerun'); }); }
  }
  function satPageStop() { if (satPollTimer) { clearInterval(satPollTimer); satPollTimer = null; } }

  // POST helper for the /api/v2/sat/* write routes. Default content-type text/plain
  // (matches how the routes parse the body via satExtractPostValue).
  function satPost(sub, value, ctype) {
    return fetch(APIGW + 'v2/sat/' + sub, {
      method: 'POST', headers: { 'Content-Type': ctype || 'text/plain' }, body: String(value)
    }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r; });
  }

  // TASK-3179: while the device answers sat/status 503 "low heap", ask once per poll (not 3 tries) so the page adds no load to a starved device.
  // A device that is starved further closes the connection without a body (restAPI.ino sendApiBusy): that is a network error here and keeps the generic text.
  var satLowHeap = false;
  function fetchSatPage() {
    var pwrSeq = satPwrSeq;   // TASK-3730
    fetchWithRetry(APIGW + 'v2/sat/status', undefined, satLowHeap ? 1 : undefined)
      .then(function (r) {
        if (r.ok) return r.json().catch(function () { return null; }).then(function (j) { satLowHeap = false; return { status: r.status, json: j }; });
        return r.json().catch(function () { return null; }).then(function (j) {
          var m = j && j.error && j.error.message;
          satLowHeap = (r.status === 503 && m === 'low heap');
          return { status: r.status, json: null, lowHeap: satLowHeap };
        });
      })
      .then(function (res) {
        var d = res.json;
        var nd = document.getElementById('satNoData'), body = document.getElementById('satBody');
        if (!d || typeof d !== 'object') {
          satPwrFailed = true; satPwrPaint();   // TASK-3730
          // TASK-1741: a transient failure (load-shed 503) after good data keeps the page and
          // its last data on screen; the next 5 s poll refreshes it. The banner is for the
          // first paint and for a device without SAT (404).
          if (res.status !== 404 && satLastData) return;
          // Distinguish "this device has no SAT endpoint" (404) from a transient
          // load-shed 503: the latter self-heals on the 5 s poll, so say so.
          if (nd) {
            var nm = document.getElementById('satNoDataMsg') || nd;
            i18nText(nm, (res.status === 404)
              ? 'tools.sat_status_unavailable'
              : (res.lowHeap ? 'tools.sat_status_lowheap' : 'tools.sat_status_retrying'));
            nd.style.display = '';
          }
          if (body) body.style.display = 'none';
          satRenderNoStatusLoc();
          return;
        }
        if (nd) nd.style.display = 'none'; if (body) body.style.display = '';
        satLastData = d;
        satPwrFailed = false; if (pwrSeq === satPwrSeq) satPwrWait = false; satPwrPaint();
        satRenderNoStatusLoc();   // TASK-3179: status is here, the banner line goes
        if (d.enabled !== undefined) satEnabledLive = !!d.enabled;   // TASK-1737 (renderSatPage applies the lock)
        syncSatBetaNotice();   // TASK-1507: once per page load
        try { renderSatPage(d); } catch (e) { }
        try { satUpdateLocHint(); } catch (e) { }   // TASK-2015: the hint follows the sun elevation source
      })
      .catch(function () {
        satPwrFailed = true; satPwrPaint();
        // Hard failure (device unreachable) at first paint: show the no-data banner
        // instead of a wall of dashes. Self-heals on the next poll once reachable.
        if (!satLastData) {
          var nd = document.getElementById('satNoData'), body = document.getElementById('satBody');
          var nm2 = document.getElementById('satNoDataMsg');
          if (nm2) i18nText(nm2, 'tools.sat_status_retrying');   // the markup text says "unavailable on this device": not true for a device that does not answer now
          if (nd) nd.style.display = ''; if (body) body.style.display = 'none';
          satRenderNoStatusLoc();
        }
      });
    fetchSatPageWeather();
  }

  // TASK-3179: no status answer yet (satBody is hidden, so the self-tune card is too): the banner still says what the settings already show,
  // location 0,0 with SAT and the self-tune on. Status is not needed for that, but it is for a sun elevation from Home Assistant, so the text claims no more.
  function satRenderNoStatusLoc() {
    var el = document.getElementById('satNoDataLoc'); if (!el) return;
    var w = satLastWeather, lat = parseFloat(w && w.latitude), lon = parseFloat(w && w.longitude);
    var zero = (!isNaN(lat) && !isNaN(lon)) ? (lat === 0 && lon === 0) : locIsUnset();
    var on = function (k) { return !!(setData[k] && ('' + setData[k].value) === 'true'); };
    var show = !satLastData && zero && on('satenabled') && on('satcurveselftune') && !locOptedOut();
    if (!show) { el.hidden = true; el.textContent = ''; el.removeAttribute('data-sig'); return; }
    var sig = 'noloc|' + i18nLang;
    if (!el.hidden && el.getAttribute('data-sig') === sig) return;   // keep the button (and its focus) while nothing changed
    el.setAttribute('data-sig', sig); el.textContent = ''; el.hidden = false;
    var sp = document.createElement('span'); sp.textContent = t('tools.sat_noloc_nostatus') + ' ';
    var a = document.createElement('button'); a.type = 'button'; a.className = 'sat-link';
    a.textContent = t('loc.row_set'); a.addEventListener('click', locOpenDialog);
    el.appendChild(sp); el.appendChild(a);
  }

  function fetchSatPageWeather() {
    fetchWithRetry(APIGW + 'v2/sat/weather', undefined, 2)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (w) { if (w) renderSatWeather(w); })
      .catch(function () { });
  }

  // TASK-1232: DHW slider bounds from boiler MsgID 48. GET otgw/messages/48 answers
  // {label,value,unit} with value = UB<<8 | LB, 0 = never reported (restAPI.ino:753-760,
  // 2879-2906); without a valid range the slider keeps 30-60 (TASK-1279). The setpoint itself
  // stays the persistent sat/settings/dhw_setpoint (maintainer decision, not SW=).
  function fetchDhwBounds() {
    return fetchWithRetry(APIGW + 'v2/otgw/messages/48', undefined, 2)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var s = document.getElementById('satDhwSlider'); if (!s || !j) return;
        var raw = parseInt(j.value, 10) || 0, ub = (raw >> 8) & 0xFF, lb = raw & 0xFF;
        var ok = raw > 0 && ub > lb && ub <= 100;
        // TASK-1279: intersect the boiler range with what SAT can send (30-60); an empty intersection falls back to 30-60.
        var lo = ok ? Math.max(lb, SAT_DHW_SETPOINT_MIN) : SAT_DHW_SETPOINT_MIN;
        var hi = ok ? Math.min(ub, SAT_DHW_SETPOINT_MAX) : SAT_DHW_SETPOINT_MAX;
        if (lo > hi) { lo = SAT_DHW_SETPOINT_MIN; hi = SAT_DHW_SETPOINT_MAX; }
        s.min = lo; s.max = hi;
        (i18nAgain.satDhwRange = function () {
          s.title = ok ? t('tools.sat_dhw_range_boiler', { lb: lb, ub: ub, lo: lo, hi: hi })
                       : t('tools.sat_dhw_range_default', { min: SAT_DHW_SETPOINT_MIN, max: SAT_DHW_SETPOINT_MAX });
        })();
        if (satLastData) satRenderDhw(satLastData);
      })
      .catch(function () { });
  }

  // TASK-1881 (U9): heating curve self-tune progress from the status object curve_tune: counted hours in the window
  // (ADR-260), the last hourly decision record and the hours each reason kept out of the window. Hidden on a firmware without curve_tune.
  function satTuneReasonText(code, noLoc) {
    if (noLoc && code === 'no_sun') code = 'no_loc';   // TASK-3179: the cause is the missing location, not the sun
    var k = 'tools.sat_tune_r_' + code, s = t(k);
    return s === k ? String(code) : s;   // a reason this page does not know yet shows its code
  }
  // TASK-3179: self-tune cannot place the sun while Latitude and Longitude are both 0 and Home Assistant gives no sun elevation.
  // Unknown (the weather settings were not read) is not missing: no hint then.
  function satTuneNeedsLoc(d, w) {
    if (!d || d.sun_elevation_source === 'external') return false;
    var lat = parseFloat(w && w.latitude), lon = parseFloat(w && w.longitude);
    if (!isNaN(lat) && !isNaN(lon)) return lat === 0 && lon === 0;
    return locIsUnset();   // no weather answer yet (a busy device answers 503): the settings the page already holds say it
  }
  // TASK-3179 bench diagnosis: read-only snapshot of what the self-tune hint decides on (console: __satDbg()). Remove once the flake is explained.
  window.__satDbg = function () {
    var b = document.getElementById('satTuneProgress');
    return { weather: satLastWeather ? JSON.parse(JSON.stringify(satLastWeather)) : null, needsLoc: satTuneNeedsLoc(satLastData, satLastWeather), source: satLastData && satLastData.sun_elevation_source,
      vis: document.visibilityState, hidden: document.hidden, lowHeap: satLowHeap, selfTune: satLastData && satLastData.curve_self_tune, running: !!(satLastData && satLastData.curve_tune && satLastData.curve_tune.running),
      unsetInSettings: locIsUnset(), sig: b && b._tuneSig ? String(b._tuneSig).slice(-40) : null, html: b ? b.innerHTML.slice(0, 300) : null };
  };
  // TASK-3949: what the self-tune did with the slope. The last unbroken run of its steps in curve_tune.steps.history that ends at the
  // slope in use, compared in hundredths as the firmware stores them; null: no such run (no steps, or the slope was set by hand after
  // them). `from` is the slope before that run. A break (new of a step is not old of the next) is a change by hand in between.
  function satTuneRun(ct, coeff) {
    function c100(v) { return Math.round(v * 100); }
    var h = ct.steps.history || [], n = h.length, i = n - 1, now = c100(coeff);
    if (!n || c100(h[i]['new']) !== now) return null;
    while (i > 0 && c100(h[i - 1]['new']) === c100(h[i].old)) i--;
    if (c100(h[i].old) === now) return null;
    return { from: h[i].old, first: h[i].at, last: h[n - 1].at, up: h[n - 1]['new'] > h[n - 1].old };
  }
  function satTuneDay(at) {   // browser time, YYYY-MM-DD
    var d = new Date(at * 1000);
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }
  var satTuneSaving = false;
  function satTuneStory(d, ct) {
    var c = d.coefficient;
    if (typeof c !== 'number' || isNaN(c) || !ct.steps || d.simulation) return '';   // simulated steps, or a firmware without the history
    var r = satTuneRun(ct, c), c100 = Math.round(c * 100);
    var h = '<div class="sat-tune-now">' + esc(t('settings.label.satcoefficient') + ': ' + (r ? r.from.toFixed(2) + ' → ' : '') + c.toFixed(2) +
      (c100 <= 10 || c100 >= 500 ? ' (' + t('tools.sat_tune_r_at_limit') + ')' : '')) + '</div>';
    if (!r) return h;
    if (r.first && r.last) {
      var a = satTuneDay(r.first), b = satTuneDay(r.last);
      h += '<div>' + esc(a === b ? a : a + ' - ' + b) + '</div>';
    }
    h += '<div>' + esc(t(r.up ? 'tools.sat_tune_why_raise' : 'tools.sat_tune_why_lower')) + '</div>';
    // aria-disabled, not disabled: a disabled button would lose the keyboard focus while the save runs
    return h + '<button type="button" class="tbtn" id="satTuneBack" aria-disabled="' + satTuneSaving + '">' + esc(t('tools.sat_tune_back', { to: r.from.toFixed(2) })) + '</button>';
  }
  function satTuneBack() {
    var d = satLastData, r = d && d.curve_tune && d.curve_tune.steps && !satTuneSaving ? satTuneRun(d.curve_tune, d.coefficient) : null;
    if (!r) return;
    var to = r.from.toFixed(2);
    if (!window.confirm(t('tools.sat_tune_back_confirm', { from: d.coefficient.toFixed(2), to: to }) + (d.curve_self_tune ? '\n\n' + t('tools.sat_tune_back_on') : ''))) return;
    satTuneSaving = true; satRenderTune(satLastData);
    postSetting('satcoefficient', to).then(function (a) {
      if (!a.ok) throw new Error('save satcoefficient -> HTTP ' + a.status);
    }).then(function () {
      satTuneSaving = false;
      satLastData.coefficient = r.from; satRenderTune(satLastData);
      if (setData.satcoefficient) { setData.satcoefficient.value = to; redrawAfterSave(); }   // an unsaved edit in setDirty stays
      bleToast(t('settings.saved'));
      fetchSatPage();
    }, function () {
      satTuneSaving = false; satRenderTune(satLastData);
      bleToast(t('settings.save_failed'), true, 2500);
    });
  }
  // Writes the card only when it changed. The focus stays on the button; when the button went away the card itself takes it.
  function satTuneDraw(box, h, sig) {
    if (box._tuneSig === sig) return false;
    var had = !!document.activeElement && document.activeElement.id === 'satTuneBack';
    box._tuneSig = sig; box.innerHTML = h;
    var b = box.querySelector ? box.querySelector('#satTuneBack') : null;
    if (b) b.addEventListener('click', satTuneBack);
    if (had && b) b.focus({ preventScroll: true });
    else if (had) { box.tabIndex = -1; box.focus({ preventScroll: true }); }
    return true;
  }
  function satRenderTune(d) {
    var box = document.getElementById('satTuneProgress'); if (!box) return;
    var ct = d && d.curve_tune;
    if (!ct || typeof ct !== 'object') { box.hidden = true; box.innerHTML = ''; box._tuneSig = null; return; }
    box.hidden = false;
    var h = '<div class="marker-head">' + esc(t('tools.sat_tune_title')) + '</div>' + satTuneStory(d, ct);
    if (!d.curve_self_tune || !ct.running) {
      h += '<div>' + esc(t('tools.sat_tune_off')) + '</div>'; satTuneDraw(box, h, h); return;
    }
    var noLoc = satTuneNeedsLoc(d, satLastWeather);
    if (noLoc) h += '<div class="sat-hint" id="satTuneNeedsLoc"></div>';
    // TASK-1889 (ADR-260): the window counts hours (window_hours / window_hours_needed)
    h += '<div>' + esc(t('tools.sat_tune_days', { days: ct.window_hours | 0, need: ct.window_hours_needed | 0 })) + '</div>';
    var dec = ct.last_decision;
    h += '<div>' + esc(dec === 'raise' || dec === 'lower' || dec === 'hold'
      ? t('tools.sat_tune_last', { decision: t('tools.sat_tune_dec_' + dec), reason: satTuneReasonText(ct.last_reason, noLoc) })
      : t('tools.sat_tune_last_none')) + '</div>';
    var ex = ct.excluded_hours || {}, items = [];
    Object.keys(ex).forEach(function (r) {
      var n = ex[r] | 0;
      if (n > 0) items.push({ r: r, n: n });
    });
    items.sort(function (a, b) { return b.n - a.n; });
    h += '<div>' + esc(items.length
      ? t('tools.sat_tune_excluded', { list: items.map(function (it) {
          return t('tools.sat_tune_excl_item', { reason: satTuneReasonText(it.r, noLoc), hours: it.n });
        }).join(', ') })
      : t('tools.sat_tune_excluded_none')) + '</div>';
    // The card is redrawn on every poll; a redraw would drop the keyboard focus from the link, so an unchanged card is left alone.
    var sig = h + (noLoc ? '|' + (locOptedOut() ? 1 : 0) + '|' + i18nLang : '');
    if (!satTuneDraw(box, h, sig)) return;
    var nlBox = noLoc && box.querySelector ? box.querySelector('#satTuneNeedsLoc') : null;
    if (nlBox) {   // the consequence (translated loc.* text) and one button that opens the location dialog (TASK-3227 entrance 4)
      var sp = document.createElement('span'); sp.innerHTML = t(locOptedOut() ? 'loc.sat_off' : 'loc.sat_nohours') + ' ';
      var a = document.createElement('button'); a.type = 'button'; a.className = 'sat-link';
      a.textContent = t('loc.row_set'); a.addEventListener('click', locOpenDialog);
      nlBox.appendChild(sp); nlBox.appendChild(a);
    }
  }

  // TASK-1373: Max flow slider bounds from boiler MsgID 49 (value = UB<<8 | LB, 0 = never reported).
  // Same validity rule as the firmware (satMaxTSetBounds): raw != 0, UB > LB, UB <= 100; otherwise 20-80.
  function fetchMaxTSetBounds() {
    return fetchWithRetry(APIGW + 'v2/otgw/messages/49', undefined, 2)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var s = document.getElementById('satMaxSlider'); if (!s || !j) return;
        var raw = parseInt(j.value, 10) || 0, ub = (raw >> 8) & 0xFF, lb = raw & 0xFF;
        var ok = raw > 0 && ub > lb && ub <= 100;
        var lo = ok ? lb : SAT_MAXTSET_MIN, hi = ok ? ub : SAT_MAXTSET_MAX;
        s.min = lo; s.max = hi;
        (i18nAgain.satMaxRange = function () {
          s.title = ok ? t('tools.sat_max_range_boiler', { lb: lb, ub: ub })
                       : t('tools.sat_max_range_default', { min: SAT_MAXTSET_MIN, max: SAT_MAXTSET_MAX });
        })();
        if (satLastData) satRenderMaxTSet(satLastData);
      })
      .catch(function () { });
  }

  // TASK-1373: Max flow slider. max_setpoint_user 0 = not chosen: the slider shows the ceiling SAT works
  // with (max_setpoint_system) and the readout says "default".
  function satRenderMaxTSet(d) {
    var slider = document.getElementById('satMaxSlider');
    if (!slider || satMaxDirty) return;
    var user = satNum(d.max_setpoint_user), eff = satNum(d.max_setpoint_system);
    if (user === null) { txt('satMaxR', '—'); return; }
    if (user <= 0) {
      if (eff !== null) slider.value = Math.round(eff);
      txt('satMaxR', eff !== null ? t('tools.sat_default_value', { value: Math.round(eff) }) : t('tools.sat_default'));
    } else {
      // Chosen: show the ceiling SAT really works with (the boiler bounds and the heating system
      // can cut the chosen value); name the chosen value when it differs.
      var shown = eff !== null ? Math.round(eff) : Math.round(user);
      slider.value = shown;
      txt('satMaxR', shown !== Math.round(user) ? t('tools.sat_max_chosen', { shown: shown, chosen: Math.round(user) }) : shown + '°C');
    }
  }

  // TASK-1514: Max relative modulation slider, 0-100 %. 100 = no cap (there is no "not chosen" state).
  function satRenderMaxMod(d) {
    var slider = document.getElementById('satModSlider');
    if (!slider || satModDirty) return;
    var v = satNum(d.max_rel_modulation);
    if (v === null) { txt('satModR', '—'); return; }
    slider.value = Math.round(v);
    txt('satModR', Math.round(v) + ' %');
  }

  // TASK-1232: a click on the curve plot adds a calibration marker; the list deletes
  // them. POST sat/markers {outside_temp,flow_temp,label} -> 201 {status,id}, 400 out of
  // range (-15..25 / 10..90), 409 at 20; DELETE sat/markers/<id> -> 200, 404 unknown id
  // (restAPI.ino:1806-1920). One marker request at a time; the list refetches after it.
  var satMarkerBusy = false;
  function satMarkerReq(url, opts, okMsg) {
    if (satMarkerBusy) return;
    satMarkerBusy = true;
    fetch(url, opts)
      .then(function (r) {
        if (r.status === 409) throw new Error(t('tools.sat_marker_max'));
        if (!r.ok) throw new Error('HTTP ' + r.status);
        bleToast(okMsg);
        return fetchSatMarkers();
      })
      .catch(function (e) { bleToast(t('tools.sat_marker_error', { message: e.message }), true); })
      .then(function () { satMarkerBusy = false; });
  }
  function satCurveClick(ev) {
    if (!satIsOn()) return;   // TASK-1737: the curve is a SAT setting
    var svg = ev.currentTarget, m = svg.getScreenCTM && svg.getScreenCTM();
    if (!m) return;
    var pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    pt = pt.matrixTransform(m.inverse());
    if (pt.x < 50 || pt.x > 580 || pt.y < 30 || pt.y > 270) return;   // plot area of satDrawCurve
    var o = Math.round((-15 + (pt.x - 50) / 530 * 40) * 10) / 10;
    var f = Math.round((20 + (270 - pt.y) / 240 * 65) * 10) / 10;
    satMarkerReq(APIGW + 'v2/sat/markers', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ outside_temp: o, flow_temp: f, label: 'Marker ' + new Date().toTimeString().slice(0, 5) })
    }, t('tools.sat_marker_added', { out: o, flow: f }));
  }

  function fetchSatMarkers() {
    return fetchWithRetry(APIGW + 'v2/sat/markers', undefined, 2)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        satMarkers = Array.isArray(data) ? data : (data && Array.isArray(data.markers) ? data.markers : []);
        satRenderMarkerList();
        if (satLastData) satDrawCurve(satLastData);
      })
      .catch(function () { satMarkers = []; });
  }

  // Build a .kv card via DOM (textContent — safe for device-provided strings like manufacturer).
  // TASK-3019: one row per extra room from sat/status zones[] (index, room_temp, setpoint, active; temperatures are null until the zone has data).
  // The card is hidden while the array is missing or empty (no extra rooms, or an older firmware).
  function satRenderZones(d) {
    var card = document.getElementById('satZonesCard'); if (!card) return;
    var z = d && Array.isArray(d.zones) ? d.zones : [];
    card.style.display = z.length ? '' : 'none';
    satKv('satZonesKv', z.map(function (o) {
      var room = satNum(o.room_temp), tgt = satNum(o.setpoint);
      var state = (room === null && tgt === null) ? t('tools.sat_zone_waiting') : (o.active ? t('tools.sat_zone_on') : t('tools.sat_zone_off'));
      return [t('tools.kv_zone', { n: o.index }), t('tools.sat_zone_value', { room: satFmt(o.room_temp, 1, ' °C'), target: satFmt(o.setpoint, 1, ' °C'), state: state })];
    }));
  }

  function satKv(id, rows) {
    var box = document.getElementById(id); if (!box) return;
    box.textContent = '';
    rows.forEach(function (r) {
      if (!r) return;
      var row = document.createElement('div'); row.className = 'kv-row';
      var k = document.createElement('span'); k.className = 'kv-k'; k.textContent = r[0];
      var v = document.createElement('span'); v.className = 'kv-v'; v.textContent = r[1];
      row.appendChild(k); row.appendChild(v); box.appendChild(row);
    });
  }

  // TASK-1884 U1: fallback_reason enum (SATtypes.h SATFallbackReason) as text.
  var SAT_FB_REASONS = ['none', 'thermostat_lost', 'mqtt_lost'];
  function satFbReasonText(r) {
    var k = SAT_FB_REASONS[r | 0];
    return k ? t('tools.sat_fb_reason_' + k) : String(r);
  }
  // TASK-1884 U2: the reasons the page can explain from sat/status, highest priority first.
  // Each says what the gateway does now. pwm_veto_reason is the last refusal and stays set, so the
  // live MsgID 3 flags decide whether PWM is refused now.
  function satWhyReasons(d) {
    var out = [];
    if (d.fallback_active) out.push({ text: t('tools.sat_why_takeover', { reason: satFbReasonText(d.fallback_reason) }), warn: true });
    // TASK-1882: diagnostic events (no control action)
    if (d.no_ignition) out.push({ text: t('tools.sat_why_no_ignition'), warn: true });
    if (d.heating_failure) out.push({ text: t('tools.sat_why_heating_failure', { start: fmt(d.heating_failure_room_start, 1), end: fmt(d.heating_failure_room_end, 1) }), warn: true });
    var veto = d.pwm_veto_reason | 0;
    if (veto === 1 && d.slave_cfg_valid === false) out.push({ text: t('tools.sat_why_pwm_no_reply') });
    else if (veto === 2 && d.slave_low_off_denied) out.push({ text: t('tools.sat_why_pwm_denied') });
    if (d.mod_suppressed) out.push({ text: t('tools.sat_why_mod_suppressed') });
    if (d.dhw_active) out.push({ text: t('tools.sat_why_dhw') });
    if (d.valves_open === false) out.push({ text: t('tools.sat_why_valves_closed') });
    return out;
  }
  var satMsgUserOpen = false;   // the user's choice on the messages button; a warning opens the panel anyway
  // TASK-1884 U2+U3: the why-line shows the first reason; the panel lists every active message
  // (the four hint lines plus the reasons). It opens by itself while a warning is active.
  function satRenderMessages(d, enabled) {
    var reasons = enabled ? satWhyReasons(d) : [];
    var why = document.getElementById('satWhy');
    if (why) { why.textContent = reasons.length ? reasons[0].text : ''; why.hidden = !reasons.length; }
    var info = document.getElementById('satMsgInfo');
    if (info) {
      info.textContent = '';
      reasons.forEach(function (r) {
        var e = document.createElement('div'); e.className = 'sat-hint' + (r.warn ? ' warn' : ''); e.textContent = r.text;
        info.appendChild(e);
      });
    }
    var warns = 0, count = reasons.length;
    ['satRoomLost', 'satRoomOld', 'satOtLost', 'satOutsideMissing', 'satFlowNoSlot', 'satPushRefused', 'satCsNotDelivered'].forEach(function (id) {
      var e = document.getElementById(id); if (e && !e.hidden) { warns++; count++; }
    });
    reasons.forEach(function (r) { if (r.warn) warns++; });
    var open = count > 0 && (warns > 0 || satMsgUserOpen);
    var panel = document.getElementById('satMsgs'); if (panel) panel.hidden = !open;
    var btn = document.getElementById('satMsgBtn');
    if (btn) {
      btn.hidden = !count;
      btn.className = 'sat-msg-btn' + (warns ? ' warn' : '');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', t('tools.sat_msgs', { count: count }));   // TASK-3012: the name contains the visible text (WCAG 2.5.3)
      txt('satMsgIco', warns ? '!' : 'i');
      txt('satMsgCount', t('tools.sat_msgs', { count: count }));
    }
  }
  // TASK-1884 U4: room trend from indoor_rise_rate (°C/h, EMA). The firmware computes it only while
  // solar-gain detection is on and sends 0 otherwise, so a small value shows no arrow.
  // TASK-3011: where SAT's room temperature comes from (room_temp_source, the firmware's resolve).
  var SAT_ROOM_SRC = { ble: 1, areas: 1, external: 1, thermostat: 1, simulation: 1, estimate: 1, none: 1 };
  function satRenderRoomSource(d) {
    var e = document.getElementById('satRoomSrc'); if (!e) return;
    var s = d.room_temp_source;
    e.hidden = !SAT_ROOM_SRC[s];
    e.textContent = SAT_ROOM_SRC[s] ? t('tools.sat_room_src', { src: t('tools.sat_room_src_' + s) }) : '';
  }
  // TASK-3011 (Robert Q3 C): the upgrade kept a BLE pin the user never chose; ask once to confirm or change it.
  // Confirm writes the same MAC (any ble_mac write clears the notice in the firmware); Change opens Settings > Sensors.
  var satBlePinPending = false;
  function satBleNameFor(mac) {
    var list = (bleData && bleData.sensors) || [];
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].mac === mac && list[i].name) return list[i].name + ' (' + mac + ')';
    return mac;
  }
  function satRenderBlePin(d) {
    var box = document.getElementById('satBlePin'); if (!box) return;
    var show = !!(d.ble_pin_notice && d.ble_mac) && !satBlePinPending;
    box.hidden = !show;
    if (!show) return;
    var sig = d.ble_mac + '|' + i18nLang;
    if (box.getAttribute('data-sig') === sig) return;   // rebuild only on a change, so a focused button keeps its focus
    box.setAttribute('data-sig', sig);
    box.textContent = '';
    var p = document.createElement('span'); p.textContent = t('tools.sat_ble_pin', { name: satBleNameFor(d.ble_mac) });
    var ok = document.createElement('button'); ok.type = 'button'; ok.className = 'sat-link'; ok.textContent = t('tools.sat_ble_pin_confirm');
    var ch = document.createElement('button'); ch.type = 'button'; ch.className = 'sat-link'; ch.textContent = t('tools.sat_ble_pin_change');
    var mac = d.ble_mac;
    ok.addEventListener('click', function () {
      satBlePinPending = true; box.hidden = true;
      satPost('settings/ble_mac', mac).catch(function () { satBlePinPending = false; box.removeAttribute('data-sig'); if (satLastData) satRenderBlePin(satLastData); });
    });
    ch.addEventListener('click', function () { goToSensorRoster(); });
    box.appendChild(p); box.appendChild(document.createTextNode(' ')); box.appendChild(ok); box.appendChild(document.createTextNode(' ')); box.appendChild(ch);
  }
  function satRenderRoomTrend(d) {
    var e = document.getElementById('satRoomTrend'); if (!e) return;
    var r = satNum(d.indoor_rise_rate), room = satNum(d.room_temp);
    var arrow = (r === null || room === null) ? '' : (r >= 0.2 ? '↑' : (r <= -0.2 ? '↓' : ''));
    e.textContent = arrow;
    e.title = arrow ? t('tools.sat_trend_rate', { rate: (r > 0 ? '+' : '') + r.toFixed(1) }) : '';
  }
  // TASK-1884 U5: curve_recommendation (hourly mean room error against twice the PID deadband).
  var SAT_CURVE_RECS = { insufficient: 1, increase: 1, decrease: 1, hold: 1 };
  function satRenderCurveRec(d) {
    var r = d.curve_recommendation;
    txt('satCurveRec', SAT_CURVE_RECS[r] ? t('tools.sat_curve_rec_' + r) : '');
  }
  // TASK-1884 U6: the 24 h cycle statistics.
  function satPct(v) { var n = satNum(v); return n === null ? '—' : Math.round(n * 100) + ' %'; }
  function satRenderCycles24(d) {
    satKv('satCycles24Kv', [
      [t('tools.kv_24h_cycles'), d['24h_cycles'] != null ? String(d['24h_cycles']) : '—'],
      [t('tools.kv_24h_duty'), satPct(d['24h_duty_ratio'])],
      [t('tools.kv_24h_overshoot'), satPct(d['24h_overshoot_fraction'])],
      [t('tools.kv_24h_underheat'), satPct(d['24h_underheat_fraction'])],
      [t('tools.kv_24h_long'), satPct(d['24h_long_cycle_fraction'])]
    ]);
  }

  // TASK-1880 (U10): the last PWM ON phases from /api/v2/sat/status pwm_phases[] (newest first): asked ON time, how long
  // until the burner lit (or "not lit"), CH flame seconds and how the phase ended. Telemetry only.
  function satRenderPwmPhases(d) {
    var avg = d.pwm_ignition_delay_avg_s, max = d.pwm_ignition_delay_max_s;
    satKv('satPwmPhaseKv', [
      [t('tools.kv_pwm_phases'), d.pwm_phases_total != null ? String(d.pwm_phases_total) : '—'],
      [t('tools.kv_pwm_not_ignited'), d.pwm_phases_not_ignited != null ? String(d.pwm_phases_not_ignited) : '—'],
      [t('tools.kv_pwm_ign_delay'), (avg != null ? Math.round(avg) + ' s' : '—') + ' / ' + (max != null && d.pwm_phases_ignited ? max + ' s' : '—')]
    ]);
    var box = document.getElementById('satPwmPhaseList'); if (!box) return;
    box.textContent = '';
    var list = Array.isArray(d.pwm_phases) ? d.pwm_phases : [];
    if (!list.length) {
      var none = document.createElement('div'); none.className = 'kv-row'; none.textContent = t('tools.pwm_ph_none');
      box.appendChild(none);
      return;
    }
    var tbl = document.createElement('table'); tbl.className = 'stats';   // the design-system table (v2.css table.stats)
    var head = document.createElement('tr');
    ['pwm_ph_col_started', 'pwm_ph_col_asked', 'pwm_ph_col_lit', 'pwm_ph_col_flame', 'pwm_ph_col_end'].forEach(function (k) {
      var th = document.createElement('th'); th.textContent = t('tools.' + k); head.appendChild(th);
    });
    tbl.appendChild(head);
    list.forEach(function (p) {
      var tr = document.createElement('tr');
      [t('tools.pwm_ph_ago', { min: Math.round((p.age_s || 0) / 60) }),
       p.cmd_on_s + ' s',
       p.ignited ? p.ignition_delay_s + ' s' : t('tools.pwm_ph_not_lit'),
       p.flame_on_s + ' s',
       p.end === 'off' ? t('tools.pwm_ph_end_off') : t('tools.pwm_ph_end_cut')].forEach(function (v) {
        var td = document.createElement('td'); td.textContent = v; tr.appendChild(td);
      });
      tbl.appendChild(tr);
    });
    box.appendChild(tbl);
  }

  // TASK-4024: the SAT page again from the answers it already has; nothing is asked and no point is added to the chart.
  function satRedraw() {
    if (satLastWeather) renderSatWeather(satLastWeather); else satRenderNoStatusLoc();
    if (!satLastData) return;
    renderSatPage(satLastData, true);
    satUpdateLocHint();
  }
  // redraw: the same answer again, which can be an old one. It changes text only: no new point in the chart, nothing in sat.*
  function renderSatPage(d, redraw) {
    // `active` means the SAT control loop is engaged; it does NOT mean the burner is
    // running. Deriving "heating" from it made the pill read Heating with a cold boiler.
    var userEnabled = !!d.enabled, takeover = !userEnabled && !!d.fallback_active;
    var enabled = userEnabled || takeover, active = !!d.active, heating = enabled && satBurnerIsFiring(d);
    var state = satDisplayState(d, satBoilerLinkDown());

    var pill = document.getElementById('satPill');
    if (pill) {
      var pTxt, pCls;
      if (state === 'off') { pTxt = t('tools.off'); pCls = ' off'; }
      else if (state === 'stopped' || state === 'expired') { pTxt = t('tools.sat_pill_stopped'); pCls = ' warn'; }
      else if (state === 'paused_ot' || state === 'paused_outside') { pTxt = t('tools.sat_pill_paused'); pCls = ' warn'; }
      else if (state === 'waiting' || state === 'waiting_confirm') { pTxt = t('tools.sat_pill_waiting'); pCls = ' idle'; }
      else if (state === 'waiting_boiler') { pTxt = t('tools.sat_pill_waiting'); pCls = ' warn'; }
      else if (state === 'takeover') { pTxt = heating ? t('tools.heating') : t('tools.idle'); pCls = ' warn'; }
      else { pTxt = heating ? t('tools.heating') : t('tools.idle'); pCls = heating ? '' : ' idle'; }
      pill.textContent = pTxt;
      pill.className = 'sat-pill' + pCls;
    }
    txt('satEnableLbl', userEnabled ? t('tools.enabled') : (takeover ? t('tools.sat_enable_takeover') : t('tools.disabled')));
    var enCb = document.getElementById('satEnable'); if (enCb && !satEnPending) enCb.checked = userEnabled;

    // L1 — dial + status + presets
    satDialDraw(d);
    var big = {
      off: 'tools.sat_big_off', stopped: 'tools.sat_big_safety', paused_ot: 'tools.sat_big_paused_ot',
      paused_outside: 'tools.sat_big_paused_outside', takeover: 'tools.sat_takeover', waiting: 'tools.sat_big_waiting',
      waiting_boiler: 'tools.sat_big_waiting_boiler', waiting_confirm: 'tools.sat_big_waiting_confirm', expired: 'tools.sat_big_expired', window: 'tools.sat_big_window', summer: 'tools.sat_big_summer'
    }[state];
    if (big) big = t(big);
    else if (state === 'heating') big = t('tools.sat_big_heating_to', { temp: satFmt(d.target_temp, 1, '°') });
    else big = satIdleHeadline(d);
    txt('satStatusBig', big);
    satRenderStateSub(state, !d.enabled && !!d.fallback_active);   // TASK-3012
    satRenderStale(state);
    var pr = document.getElementById('satPushRefused'); if (pr) pr.hidden = !(enabled && d.push_refused);
    var fns = document.getElementById('satFlowNoSlot'); if (fns) fns.hidden = !(enabled && d.flow_temp_missing && d.pm25_no_slot && !d.pm25_last_unanswered);   // TASK-3779, ADR-383: only when no slot was found
    var cnd = document.getElementById('satCsNotDelivered'); if (cnd) cnd.hidden = !(enabled && d.cs_not_delivered);   // TASK-3601
    var rl = document.getElementById('satRoomLost'); if (rl) rl.hidden = !(enabled && d.room_temp_lost);
    var ro = document.getElementById('satRoomOld'); if (ro) ro.hidden = !d.external_temp_expired;   // TASK-3771: also with SAT off, the frost guard uses this temperature
    if (!redraw) sat.roomLost = !!(userEnabled && d.room_temp_lost);   // TASK-1546: the graph reads it, and Home
    // TASK-3012: in PAUSED_OT / PAUSED_OUTSIDE the headline and sub-line say it; the hint stays for a state that does not cover it (STOPPED, ...)
    var ol = document.getElementById('satOtLost'); if (ol) ol.hidden = !(enabled && d.ot_link_lost) || state === 'paused_ot';
    var om = document.getElementById('satOutsideMissing'); if (om) om.hidden = !(enabled && d.outside_temp_missing) || state === 'paused_outside';
    satRenderMessages(d, enabled);
    satRenderPresets(d);

    // L2 — history + tiles + dhw + burner cycle + curve + control status
    if (!redraw) satHistPush(d);
    satDrawHistory(); satRenderHistEmpty(state);
    txt('satOut', satFmt(d.outside_temp, 1, '°'));
    txt('satFlowSet', satFmt(d.final_setpoint, 1, '°'));
    txt('satRoom', satFmt(d.room_temp, 1, '°'));
    satRenderRoomTrend(d);
    renderSatOutCredit(d);   // TASK-3249: the Open-Meteo credit only when SAT says the value came from the weather fetch
    satRenderAge('satOutAge', d.outside_temp_age_s);   // TASK-1885 (U8): how old the reading is, in plain minutes
    satRenderAge('satRoomAge', d.room_temp_age_s);
    satRenderRoomSource(d);   // TASK-3011
    satRenderBlePin(d);
    satRenderFrost(d);
    txt('satTargetT', satFmt(d.target_temp, 1, '°'));
    satRenderDhw(d);
    satRenderMaxTSet(d);
    satRenderMaxMod(d);
    satRenderTune(d);   // TASK-1881
    satRenderCycle(d, state);
    satDrawCurve(d);
    satRenderCurveRec(d);
    satKv('satControlStatus', [
      [t('tools.kv_control_mode'), satLbl('sat_mode', SAT_MODE_LABELS[d.control_mode | 0])],
      [t('tools.kv_boiler_status'), (SAT_BOILER_LABELS[d.boiler_status] ? satLbl('sat_boiler', d.boiler_status) : '—')],
      [t('tools.kv_active_preset'), satLbl('sat_preset', SAT_PRESET_NAMES[d.active_preset | 0])],
      [t('tools.kv_manufacturer'), d.manufacturer || '—'],
      [t('tools.kv_coefficient'), satFmt(d.coefficient, 2)],
      [t('tools.kv_pid_output'), active ? satFmt(d.pid_output, 1, ' °C') : '—'],
      [t('tools.kv_error'), active ? satFmt(d.error, 2, ' °C') : '—'],
      [t('tools.kv_modulation'), (active && d.current_modulation != null) ? d.current_modulation + ' %' : '—'],
      [t('tools.kv_max_modulation'), d.max_rel_modulation != null ? d.max_rel_modulation + ' %' : '—']
    ]);

    // L3 — health + PID + PWM/cycle + smart + external + simulation + raw JSON
    satRenderHealth(d);
    satRenderCycles24(d);
    satKv('satPidKv', [
      [t('tools.kv_p_term'), active ? satFmt(d.pid_p, 2) : '—'], [t('tools.kv_i_term'), active ? satFmt(d.pid_i, 2) + (d.pid_curve_only ? ' ' + t('tools.kv_i_not_applied') : '') : '—'], [t('tools.kv_d_term'), active ? satFmt(d.pid_d, 2) : '—'],
      ['Kp', satFmt(d.kp, 4)], ['Ki', satFmt(d.ki, 4)], ['Kd', satFmt(d.kd, 4)],
      [t('tools.kv_raw_derivative'), satFmt(d.raw_derivative, 4)]
    ]);
    satKv('satPwmKv', [
      [t('tools.kv_duty_cycle'), d.pwm_duty != null ? Math.round(d.pwm_duty * 100) + ' %' : '—'],
      [t('tools.kv_pwm_flame'), d.pwm_flame_req ? t('tools.kv_requesting') : t('tools.off')],
      [t('tools.kv_cycle_count'), d.cycle_count != null ? String(d.cycle_count) : '—'],
      [t('tools.kv_cycles_this_hour'), d.cycles_this_hour != null ? String(d.cycles_this_hour) : '—'],
      [t('tools.kv_last_cycle'), satLbl('sat_cycle', SAT_CYCLE_LABELS[d.last_cycle_class | 0])],
      [t('tools.kv_cycle_max_flow'), satFmt(d.cycle_max_flow, 1, ' °C')],
      [t('tools.kv_cycle_overshoot'), d.cycle_overshoot_sec != null ? Math.round(d.cycle_overshoot_sec) + ' s' : '—']
    ]);
    satRenderPwmPhases(d);
    var summer = d.summer_active ? (d.summer_hours_above != null ? t('tools.sat_summer_active_hours', { hours: Math.round(d.summer_hours_above) }) : t('tools.active')) : t('tools.inactive');
    var thermal = (d.thermal_model_valid && d.thermal_coeff != null) ? satFmt(d.thermal_coeff, 3) : t('tools.sat_learning');
    satKv('satSmartKv', [
      [t('tools.kv_solar_gain'), d.solar_gain_active ? t('tools.active') : t('tools.inactive')],
      [t('tools.kv_summer_mode'), summer],
      frostRow(d),   // TASK-3772; no row on older firmware
      [t('tools.kv_thermal_learning'), thermal],
      [t('tools.kv_pv_boost'), d.pv_boost_active ? t('tools.sat_pv_boost_active', { value: satFmt(d.pv_boost_applied_c, 1, ' °C') }) : t('tools.off')],
      [t('tools.kv_window_detection'), d.window_detection ? t('tools.on') : t('tools.off')]
    ]);
    satRenderZones(d);
    satKv('satExtKv', [
      [t('tools.kv_indoor_sensor'), d.external_temp_valid ? t('tools.kv_external') : t('tools.kv_ot_bus')],
      [t('tools.kv_outdoor_sensor'), d.external_outdoor_valid ? t('tools.kv_external') : t('tools.kv_ot_bus_weather')]
    ]);
    satRenderSim(d);
    applySatLock();   // TASK-1737: after the sub-renders, so the lock wins over their enable rules
    var raw = document.getElementById('satRawJson');
    if (raw && raw.style.display !== 'none') raw.textContent = JSON.stringify(d, null, 2);
  }

  function satDialDraw(d) {
    var svg = document.getElementById('satDial'); if (!svg) return;
    var lo = 5, hi = 30, startDeg = -135, sweepDeg = 270;
    function ang(v) { return startDeg + (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * sweepDeg; }
    var track = satCssVar('--gauge-track'), accent = satCssVar('--accent'), ok = satCssVar('--zone-ok'),
      txtc = satCssVar('--gauge-text'), muted = satCssVar('--muted');
    var tgt = satNum(d.target_temp), room = satNum(d.room_temp);
    var g = '<path d="' + arcPath(120, 120, 92, startDeg, startDeg + sweepDeg) + '" fill="none" stroke="' + track + '" stroke-width="14" stroke-linecap="round"/>';
    if (tgt !== null) g += '<path d="' + arcPath(120, 120, 92, startDeg, ang(tgt)) + '" fill="none" stroke="' + accent + '" stroke-width="14" stroke-linecap="round"/>';
    if (room !== null) {
      var a = polar(120, 120, 79, ang(room)), b = polar(120, 120, 105, ang(room));
      g += '<line x1="' + a[0].toFixed(1) + '" y1="' + a[1].toFixed(1) + '" x2="' + b[0].toFixed(1) + '" y2="' + b[1].toFixed(1) + '" stroke="' + ok + '" stroke-width="4" stroke-linecap="round"/>';
    }
    g += '<text x="120" y="116" text-anchor="middle" font-size="44" font-weight="700" fill="' + txtc + '" font-family="var(--font-sans)">' + (tgt !== null ? tgt.toFixed(1) + '°' : '—') + '</text>';
    g += '<text x="120" y="140" text-anchor="middle" font-size="13" fill="' + muted + '" font-family="var(--font-sans)">' + esc(t('tools.sat_dial_caption', { room: room !== null ? room.toFixed(1) + '°' : '—' })) + '</text>';
    svg.innerHTML = g;
  }

  function satRenderPresets(d) {
    var box = document.getElementById('satPresets'); if (!box) return;
    var an = SAT_PRESET_NAMES[d.active_preset | 0];
    var activeName = an ? an.toLowerCase() : '';
    box.textContent = '';
    SAT_PRESETS.forEach(function (p) {
      var b = document.createElement('button');
      b.className = 'sat-preset' + (p[0] === activeName ? ' active' : '');
      b.textContent = p[1] + ' ' + satLbl('sat_preset', p[0]);
      b.dataset.preset = p[0];
      b.addEventListener('click', function () {
        satPost('preset', p[0]).then(function () { setTimeout(fetchSatPage, 300); }).catch(function () { });
        document.querySelectorAll('#satPresets .sat-preset').forEach(function (x) { x.classList.toggle('active', x === b); });
      });
      box.appendChild(b);
    });
  }

  // TASK-1885: "updated N min ago" under a tile; hidden when the firmware knows no age (-1) or sends none (older firmware).
  function satRenderAge(id, ageS) {
    var el = document.getElementById(id); if (!el) return;
    var a = satNum(ageS);
    el.hidden = a === null || a < 0;
    if (el.hidden) { el.textContent = ''; return; }
    var m = Math.floor(a / 60);
    el.textContent = m < 1 ? t('tools.sat_age_now') : t('tools.sat_age_min', { count: m });
  }

  // TASK-2959 F13 (spec T4): the control-loop chart says why it is empty or no longer moving. Points
  // drawn before a pause stay; the note then sits in the top-left corner instead of the centre.
  function satRenderHistEmpty(state) {
    var box = document.getElementById('satHistEmpty'); if (!box) return;
    var n = satHist.set.length, why = SAT_STALE_STATES[state], key = '';
    if (state === 'off' || state === 'expired') key = 'sat_loop_empty_off';
    else if (why === 'waiting') key = 'sat_loop_empty_waiting';
    else if (why) key = 'sat_loop_empty_paused';
    else if (n < 2) key = 'sat_loop_collecting';
    box.textContent = key ? t('tools.' + key) : '';
    box.hidden = !key;
    box.classList.toggle('corner', !!key && n >= 2);
    var live = document.getElementById('satLoopState'); if (live) live.hidden = (key === 'sat_loop_collecting');
  }
  function satHistPush(d) {
    satHist.set.push(satNum(d.final_setpoint));
    satHist.flow.push(satNum(d.flow_temp));
    satHist.curve.push(satNum(d.heating_curve));
    var run = !!d.active;   // TASK-3012: current_modulation / pid_output do not belong to SAT while the loop is inactive (100 % at the MM=T hand-back)
    satHist.mod.push(run ? satNum(d.current_modulation) : null);
    satHist.flame.push(d.flame_on == null ? null : (d.flame_on ? 1 : 0));
    satHist.room.push(satNum(d.room_temp));
    satHist.out.push(satNum(d.outside_temp));
    satHist.pid.push(run ? satNum(d.pid_output) : null);
    ['set', 'flow', 'curve', 'mod', 'flame', 'room', 'out', 'pid'].forEach(function (k) { if (satHist[k].length > SAT_HIST_MAX) satHist[k].shift(); });
  }

  function satDrawHistory() {
    var svg = document.getElementById('satHistChart'); if (!svg) return;
    var accent = satCssVar('--accent'), hot = satCssVar('--hot'), ok = satCssVar('--zone-ok'),
      cold = satCssVar('--cold'), muted = satCssVar('--muted');
    // TASK-1841: the Monitor > Graph panel style. The SAT loop on its own scales: room and outside (what SAT
    // controls on), the flow it asks (setpoint) against the actual boiler flow with the heating curve dashed
    // (TASK-1885), modulation and flame as in Mission control, and the PID output (no unit shown).
    drawPanelChart(svg, { n: satHist.set.length, panels: [
      { title: t('tools.legend_room_sat') + ' · ' + t('tools.legend_outside'), kind: 't', unit: '°C', h: 90,
        series: [{ vals: satHist.room, color: ok }, { vals: satHist.out, color: cold, dash: '6 4' }] },
      { title: t('tools.legend_setpoint') + ' · ' + t('tools.legend_flow') + ' · ' + t('h_mon.sat_curve_title'), kind: 't', unit: '°C', h: 90,
        series: [{ vals: satHist.set, color: accent }, { vals: satHist.flow, color: hot }, { vals: satHist.curve, color: muted, dash: '5 4' }] },
      { title: t('tools.legend_mod'), kind: 'm', h: 50, series: [{ vals: satHist.mod, color: '#00bffe' }] },
      { title: t('tools.legend_flame'), kind: 'l', series: [{ vals: satHist.flame, color: '#ff7b00' }] },
      { title: t('tools.legend_pid'), kind: 't', h: 60, series: [{ vals: satHist.pid, color: muted }] }
    ] });
    var lg = document.getElementById('satHistLegend');
    if (lg) lg.innerHTML =
      '<span><i style="background:' + accent + '"></i>' + esc(t('tools.legend_setpoint')) + '</span><span><i style="background:' + hot + '"></i>' + esc(t('tools.legend_flow')) + '</span>' +
      '<span><i style="background:' + muted + '"></i>' + esc(t('h_mon.sat_curve_title')) + '</span>' +
      '<span><i style="background:#00bffe"></i>' + esc(t('tools.legend_mod')) + '</span><span><i style="background:#ff7b00"></i>' + esc(t('tools.legend_flame')) + '</span>' +
      '<span><i style="background:' + ok + '"></i>' + esc(t('tools.legend_room_sat')) + '</span><span><i style="background:' + cold + '"></i>' + esc(t('tools.legend_outside')) + '</span>' +
      '<span><i style="background:' + muted + '"></i>' + esc(t('tools.legend_pid')) + '</span>';
  }

  function satRenderDhw(d) {
    var slider = document.getElementById('satDhwSlider');
    var sp = satNum(d.dhw_setpoint);
    // TASK-1279: SAT sends dhw_setpoint only while standalone DHW control is on; below the minimum it is inactive.
    // A firmware without the dhw_enabled field (older than this UI) leaves the slider usable.
    var known = d.dhw_enabled !== undefined, dhwOn = !!d.dhw_enabled;
    var cbOn = document.getElementById('satDhwEnabled');
    if (cbOn && !satDhwEnabledPending && known) cbOn.checked = dhwOn;
    if (slider) slider.disabled = known && !dhwOn;
    if (slider && !satDhwDirty) {
      if (sp === null) txt('satDhwR', '—');
      else if (sp < SAT_DHW_SETPOINT_MIN) { slider.value = slider.min; txt('satDhwR', t('tools.sat_dhw_off')); }
      else { slider.value = Math.round(sp); txt('satDhwR', Math.round(sp) + '°C'); }
    }
    var row = document.getElementById('satDhwEnableRow');
    if (row) row.style.display = d.dhw_config_tank ? '' : 'none';
    var cb = document.getElementById('satDhwEnable');
    if (cb && !satDhwEnPending && d.dhw_enable !== undefined) cb.checked = !!d.dhw_enable;
  }

  function satRenderCycle(d, state) {
    var cm = d.control_mode | 0;
    // Spec T2 section 3.3: control_mode can read Continuous while the loop is not active, so a
    // not-active state shows a dash and the Off sub-line whatever the mode says.
    if (SAT_STALE_STATES[state]) { txt('satCycleMode', '—'); txt('satCycleSub', t('tools.sat_cycle_sub_off')); return; }
    txt('satCycleMode', t(cm === 2 ? 'tools.sat_mode_pwm' : (cm === 1 ? 'tools.sat_mode_continuous' : 'tools.sat_mode_off')));
    txt('satCycleSub', t(cm === 2 ? 'tools.sat_cycle_sub_pwm' : (cm === 1 ? 'tools.sat_cycle_sub_continuous' : 'tools.sat_cycle_sub_off')));
  }

  function satRenderHealth(d) {
    var box = document.getElementById('satHealth'); if (!box) return;
    var lc = d.last_cycle_class | 0, badCycle = (lc === 2 || lc === 3 || lc === 4 || lc === 6); // 6 = UNDERHEAT_PWM (TASK-891.4)
    var items = [
      [t('tools.health_device'), (d.boiler_status && d.boiler_status !== 'off') ? 'ok' : 'idle'],
      [t('tools.health_cycle'), badCycle ? 'warn' : 'ok'],
      [t('tools.health_flame'), d.safety_tripped ? 'alert' : 'ok'],
      [t('tools.health_pressure'), d.pressure_alarm ? 'alert' : 'ok'],
      [t('tools.health_setpoint'), d.setpoint_mismatch ? 'warn' : 'ok'],
      [t('tools.health_modulation'), d.modulation_reliable ? 'ok' : 'warn']
    ];
    box.textContent = '';
    items.forEach(function (it) {
      var span = document.createElement('span'); span.className = 'health-item';
      var dot = document.createElement('span'); dot.className = 'hdot ' + it[1];
      span.appendChild(dot); span.appendChild(document.createTextNode(it[0]));
      box.appendChild(span);
    });
  }

  function satRenderSim(d) {
    var on = !!d.simulation, avail = (d.sim_available !== false);
    var cb = document.getElementById('satSim');
    if (cb && !satSimPending) cb.checked = on;
    if (cb) cb.disabled = (!avail && !on);
    txt('satSimHint', avail ? '' : t('tools.sat_sim_unavailable'));
    txt('satSimRowHint', avail ? '' : t('tools.sat_sim_unavailable'));
    satKv('satSimKv', [
      [t('tools.kv_simulation'), on ? t('tools.kv_sim_on_bench') : t('tools.off')],
      [t('tools.kv_sim_room'), on ? satFmt(d.sim_room_temp, 1, ' °C') : '—'],
      [t('tools.kv_sim_flow'), on ? satFmt(d.sim_flow_temp, 1, ' °C') : '—'],
      [t('tools.kv_sim_return'), on ? satFmt(d.sim_return_temp, 1, ' °C') : '—'],
      [t('tools.kv_sim_flame'), on ? (d.sim_flame_on ? t('tools.on') : t('tools.off')) : '—'],
      [t('tools.kv_sim_modulation'), on && d.sim_modulation != null ? d.sim_modulation + ' %' : '—'],
      [t('tools.kv_last_blocked_cmd'), (on && d.last_blocked_cmd) ? (d.last_blocked_cmd_age_ms != null ? t('tools.sat_blocked_cmd_ago', { cmd: d.last_blocked_cmd, seconds: Math.round(d.last_blocked_cmd_age_ms / 1000) }) : d.last_blocked_cmd) : '—'],
      [t('tools.kv_fallback_active'), d.fallback_active ? t('tools.yes') : t('tools.no')],
      [t('tools.kv_fallback_reason'), d.fallback_reason != null ? satFbReasonText(d.fallback_reason) : '—']
    ]);
  }

  function renderSatWeather(w) {
    satLastWeather = w || null;
    satUpdateLocHint();
    var wc = document.getElementById('satWeatherCredit');
    if (wc) { wc.hidden = !(w && w.enabled); if (!wc.hidden) wc.innerHTML = locCreditHtml('credits.weather', LOC_URL_OM, 'Open-Meteo.com'); }
    if (satLastData) satRenderTune(satLastData);   // TASK-3179: the self-tune hint follows the location
    else satRenderNoStatusLoc();
    if (!w || !w.enabled) { satKv('satWeatherKv', [[t('tools.kv_weather'), t('tools.disabled')]]); txt('satCoords', ''); return; }
    var valid = !!w.valid;
    var mins = (valid && w.age_seconds >= 0) ? Math.floor(w.age_seconds / 60) : null;
    satKv('satWeatherKv', [
      [t('tools.kv_outdoor_temp'), valid ? satFmt(w.temperature, 1, ' °C') : '—'],
      [t('tools.kv_humidity'), valid && w.humidity != null ? Math.round(w.humidity) + ' %' : '—'],
      [t('tools.kv_wind'), valid && w.wind_speed != null ? satFmt(w.wind_speed, 1, ' km/h') : '—'],
      [t('tools.kv_last_update'), mins === null ? t('tools.sat_never') : (mins < 1 ? t('tools.sat_just_now') : t('tools.sat_min_ago', { minutes: mins }))],
      [t('tools.kv_fetch_errors'), String(w.fetch_errors || 0)]
    ]);
    var lat = parseFloat(w.latitude), lon = parseFloat(w.longitude);
    txt('satCoords', (!isNaN(lat) && !isNaN(lon) && (lat !== 0 || lon !== 0)) ? lat.toFixed(3) + ', ' + lon.toFixed(3) : t('tools.sat_no_location'));
  }

  // JS port of satCalcHeatingCurve() (SATcontrol.ino): base offset + (coeff/4)·curve.
  function satCalcCurve(outside, target, coeff, system) {
    var base = (system === 2) ? SAT_HC_FLOOR : SAT_HC_RAD;   // 2 = underfloor
    var diff = outside - SAT_HC_REF;
    // Rounded to 0.1 C as the firmware and thermo-nova heating_curve.py:39 (entry 257).
    return Math.round((base + (coeff / 4.0) * (4.0 * (target - SAT_HC_REF) + 0.03 * diff * diff - 0.4 * diff)) * 10) / 10;
  }

  function satDrawCurve(d) {
    var svg = document.getElementById('satCurveBig'); if (!svg) return;
    var coeff = satNum(d.coefficient), target = satNum(d.target_temp), system = d.heating_system | 0,
      outside = satNum(d.outside_temp), setp = satNum(d.final_setpoint);
    // TASK-2959 F13: one line at 120 px instead of an empty 400 px card.
    var empty = document.getElementById('satCurveEmpty'), none = (coeff === null || target === null);
    if (empty) { empty.hidden = !none; empty.textContent = none ? t('tools.sat_curve_empty') : ''; }
    svg.style.display = none ? 'none' : '';
    if (none) { svg.innerHTML = ''; return; }
    var xmin = -15, xmax = 25, ymin = 20, ymax = 85;
    function X(o) { return 50 + (o - xmin) / (xmax - xmin) * 530; }
    function Y(f) { return 270 - (Math.max(ymin, Math.min(ymax, f)) - ymin) / (ymax - ymin) * 240; }
    var muted = satCssVar('--muted'), border = satCssVar('--border'), accent = satCssVar('--accent'),
      ok = satCssVar('--zone-ok'), hot = satCssVar('--hot'), panel = satCssVar('--panel');
    var g = '';
    [20, 40, 60, 80].forEach(function (f) { var y = Y(f).toFixed(1); g += '<line x1="50" y1="' + y + '" x2="580" y2="' + y + '" stroke="' + border + '" stroke-width="1"/><text x="44" y="' + (+y + 4) + '" text-anchor="end" font-size="11" fill="' + muted + '">' + f + '°</text>'; });
    [-10, 0, 10, 20].forEach(function (o) { var x = X(o).toFixed(1); g += '<line x1="' + x + '" y1="30" x2="' + x + '" y2="270" stroke="' + border + '" stroke-width="1" stroke-dasharray="2 5"/><text x="' + x + '" y="288" text-anchor="middle" font-size="11" fill="' + muted + '">' + o + '°</text>'; });
    var refs = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0], matched = false;
    refs.forEach(function (c) {
      var pts = [], activeC = Math.abs(c - coeff) < 0.05; if (activeC) matched = true;
      for (var o = xmin; o <= xmax; o++) pts.push(X(o).toFixed(1) + ',' + Y(satCalcCurve(o, target, c, system)).toFixed(1));
      g += '<polyline points="' + pts.join(' ') + '" fill="none" stroke="' + (activeC ? accent : border) + '" stroke-width="' + (activeC ? 3 : 1.2) + '" opacity="' + (activeC ? 1 : 0.65) + '"/>';
    });
    if (!matched) {
      var apts = [];
      for (var o2 = xmin; o2 <= xmax; o2++) apts.push(X(o2).toFixed(1) + ',' + Y(satCalcCurve(o2, target, coeff, system)).toFixed(1));
      g += '<polyline points="' + apts.join(' ') + '" fill="none" stroke="' + accent + '" stroke-width="3"/>';
    }
    satMarkers.forEach(function (m) {
      var mo = satNum(m.outside_temp), mf = satNum(m.flow_temp);
      if (mo !== null && mf !== null) g += '<circle cx="' + X(mo).toFixed(1) + '" cy="' + Y(mf).toFixed(1) + '" r="4.5" fill="' + ok + '" stroke="' + panel + '" stroke-width="1.5"/>';
    });
    if (outside !== null && setp !== null) g += '<circle cx="' + X(outside).toFixed(1) + '" cy="' + Y(setp).toFixed(1) + '" r="6.5" fill="' + hot + '" stroke="' + panel + '" stroke-width="2"/>';
    svg.innerHTML = g;
    txt('satCurveLbl', t('tools.sat_curve_label', { system: t(system === 2 ? 'tools.sat_system_underfloor' : 'tools.sat_system_radiator'), coeff: coeff.toFixed(1), target: target.toFixed(1) + '°' }));
    var lg = document.getElementById('satCurveLegend');
    if (lg) lg.innerHTML =
      '<span><i style="background:' + accent + '"></i>' + esc(t('tools.sat_legend_active_curve', { coeff: coeff.toFixed(1) })) + '</span>' +
      '<span><i style="background:' + ok + '"></i>' + esc(t('tools.sat_legend_markers')) + '</span>' +
      '<span><i style="background:' + hot + '"></i>' + esc(t('tools.sat_legend_current')) + '</span>';
  }

  function satRenderMarkerList() {
    var list = document.getElementById('satMarkerList'); if (!list) return;
    i18nAgain.satMarkers = satRenderMarkerList;
    list.textContent = '';
    if (!satMarkers.length) {
      var li0 = document.createElement('li'); li0.textContent = t('tools.sat_marker_none'); li0.style.color = 'var(--muted)';
      list.appendChild(li0); return;
    }
    satMarkers.forEach(function (m) {
      var li = document.createElement('li');
      var s = document.createElement('span'); s.textContent = satNum(m.outside_temp) === null ? '—' : t('tools.sat_marker_out', { value: satFmt(m.outside_temp, 0) });
      var b = document.createElement('b'); b.textContent = satNum(m.flow_temp) === null ? '—' : t('tools.sat_marker_flow', { value: satFmt(m.flow_temp, 0) });
      li.appendChild(s); li.appendChild(b);
      if (m.label) li.title = m.label;
      if ((m.id | 0) > 0) {
        var x = document.createElement('button'); x.type = 'button'; x.className = 'tbtn'; x.textContent = '✕';
        x.title = t('tools.sat_marker_delete'); x.style.padding = '0 6px';
        x.addEventListener('click', function () { satMarkerReq(APIGW + 'v2/sat/markers/' + (m.id | 0), { method: 'DELETE' }, t('tools.sat_marker_deleted')); });
        li.appendChild(x);
      }
      list.appendChild(li);
    });
  }

  function satShowView(v) {
    if (['simple', 'control', 'technical', 'settings'].indexOf(v) === -1) v = 'simple';
    document.querySelectorAll('.satview-btn').forEach(function (b) { b.classList.toggle('active', b.dataset.sv === v); setAriaCurrent(b, b.dataset.sv === v, 'true'); });   // TASK-2958
    var body = document.getElementById('satBody'); var cls = 'sv-' + v; if (body) body.className = cls;
    try { localStorage.setItem('otgw-v2-satview', v); } catch (e) { }
    // Redraw charts: a layer that was display:none has no layout, so its SVG must
    // be regenerated once it becomes visible.
    if (satLastData) { satDrawHistory(); satDrawCurve(satLastData); }
  }

  function satStep(delta) {
    var base = (satLastData && satNum(satLastData.target_temp) !== null) ? satNum(satLastData.target_temp) : 20;
    var t = Math.max(5, Math.min(30, Math.round((base + delta) * 2) / 2));
    satPost('target', t.toFixed(1)).then(function () {
      if (satLastData) { satLastData.target_temp = t; satDialDraw(satLastData); }
      setTimeout(fetchSatPage, 300);
    }).catch(function () { });
  }

  // Browsers only allow geolocation in a secure context (HTTPS or localhost). The device serves plain HTTP, so there the
  // location dialog offers no device-location tab; behind an HTTPS reverse proxy it does (TASK-1257, TASK-3284).
  function satGeoUsable() {
    return window.isSecureContext !== false && !!navigator.geolocation;
  }
  var SAT_GEO_ERR = { 1: 'tools.sat_geo_denied', 2: 'tools.sat_geo_unavailable', 3: 'tools.sat_geo_timeout' };   // geolocation error code -> key

  // Wire the SAT page controls once (elements exist at load; the page is just hidden).
  function wireSat() {
    var msgBtn = document.getElementById('satMsgBtn');
    if (msgBtn) msgBtn.addEventListener('click', function () {
      satMsgUserOpen = !satMsgUserOpen;
      if (satLastData) renderSatPage(satLastData, true);
    });
    document.querySelectorAll('.satview-btn').forEach(function (b) {
      b.addEventListener('click', function () { satShowView(b.dataset.sv); });
    });
    // TASK-1311: the SAT chart shows the loop (target, PID); the boiler history lives on Monitor > Graph.
    ['aStatusLink', 'bStatusLink'].forEach(function (id) {   // TASK-2959 F4
      var b = document.getElementById(id); if (b) b.addEventListener('click', function () { showPage('monitor', { tab: 'mconn' }); });
    });
    var histLink = document.getElementById('satHistMonitorLink');
    if (histLink) histLink.addEventListener('click', function () { showPage('monitor', { tab: 'mgraph' }); });
    var sv = 'simple'; try { sv = localStorage.getItem('otgw-v2-satview') || 'simple'; } catch (e) { }
    satShowView(sv);

    // TASK-1310: SAT groups (<details class="grp">) are closed by default. satOpen (a Set of
    // group ids) is the source of truth, applied once here; localStorage only persists it and
    // it changes ONLY on a user click on a summary, never from the 'toggle' event (concept rule 4).
    var satOpen = new Set();
    try {
      var sa = JSON.parse(localStorage.getItem('otgw-v2-satopen'));
      if (Array.isArray(sa)) sa.forEach(function (x) { if (typeof x === 'string') satOpen.add(x); });
    } catch (e) { }
    document.querySelectorAll('#satBody details.grp[data-grp]').forEach(function (det) {
      if (satOpen.has(det.dataset.grp)) det.open = true;
      var sum = det.querySelector('summary');
      if (sum) sum.addEventListener('click', function () {
        var willOpen = !det.open;   // the click handler runs before the native toggle
        if (willOpen) satOpen.add(det.dataset.grp); else satOpen.delete(det.dataset.grp);
        try { localStorage.setItem('otgw-v2-satopen', JSON.stringify(Array.from(satOpen))); } catch (e) { }
      });
    });

    var en = document.getElementById('satEnable');
    if (en) en.addEventListener('change', function () {
      // TASK-1012: intercept enabling a not-yet-onboarded SAT — run the wizard instead
      // of enabling now (it enables at Finish). Revert the toggle meanwhile.
      if (en.checked && !(satLastData && satLastData.enabled) && satOnbNeeded()) {
        en.checked = false; startSatOnboarding('enable'); return;
      }
      satEnPending = true;
      satPost('enable', en.checked ? '1' : '0')
        .then(function () { satEnPending = false; setTimeout(fetchSatPage, 300); })
        .catch(function () { satEnPending = false; if (satLastData) en.checked = !!satLastData.enabled; });
    });

    var up = document.getElementById('satUp'), dn = document.getElementById('satDown');
    if (up) up.addEventListener('click', function () { satStep(0.5); });
    if (dn) dn.addEventListener('click', function () { satStep(-0.5); });

    var cv = document.getElementById('satCurveBig');   // TASK-1232: bound on the <svg>, survives innerHTML redraws
    if (cv) { cv.style.cursor = 'crosshair'; cv.addEventListener('click', satCurveClick); }

    var ds = document.getElementById('satDhwSlider');
    if (ds) {
      ds.addEventListener('input', function () { satDhwDirty = true; txt('satDhwR', ds.value + '°C'); });
      ds.addEventListener('change', function () {
        satDhwDirty = false;
        satPost('settings/dhw_setpoint', ds.value).then(function () { setTimeout(fetchSatPage, 300); }).catch(function () { });
      });
    }

    var ms = document.getElementById('satMaxSlider');
    if (ms) {
      ms.addEventListener('input', function () { satMaxDirty = true; txt('satMaxR', ms.value + '°C'); });
      ms.addEventListener('change', function () {
        satMaxDirty = false;
        satPost('settings/max_setpoint', ms.value).then(function () { setTimeout(fetchSatPage, 300); fetchSettings(); }).catch(function () { });   // TASK-3414: the SAT Settings row reads the settings model: refresh it
      });
    }

    var mm = document.getElementById('satModSlider');
    if (mm) {
      mm.addEventListener('input', function () { satModDirty = true; txt('satModR', mm.value + ' %'); });
      mm.addEventListener('change', function () {
        satModDirty = false;
        satPost('settings/max_modulation', mm.value).then(function () { setTimeout(fetchSatPage, 300); }).catch(function () { });
      });
    }

    var dsOn = document.getElementById('satDhwEnabled');
    if (dsOn) dsOn.addEventListener('change', function () {
      satDhwEnabledPending = true;
      satPost('settings/dhw_enabled', dsOn.checked ? 'true' : 'false')
        .then(function () { satDhwEnabledPending = false; setTimeout(fetchSatPage, 300); })
        .catch(function () { satDhwEnabledPending = false; if (satLastData) dsOn.checked = !!satLastData.dhw_enabled; });
    });

    var de = document.getElementById('satDhwEnable');
    if (de) de.addEventListener('change', function () {
      satDhwEnPending = true;
      satPost('settings/dhw_enable', de.checked ? 'true' : 'false')
        .then(function () { satDhwEnPending = false; setTimeout(fetchSatPage, 300); })
        .catch(function () { satDhwEnPending = false; if (satLastData) de.checked = !!satLastData.dhw_enable; });
    });

    var simLink = document.getElementById('satSimLink');
    if (simLink) simLink.addEventListener('click', function () { satOpenSetting('satsimulation'); });

    var rt = document.getElementById('satRawToggle');
    if (rt) rt.addEventListener('click', function () {
      var pre = document.getElementById('satRawJson'); if (!pre) return;
      var open = pre.style.display === 'none';
      pre.style.display = open ? 'block' : 'none';
      rt.firstChild.nodeValue = open ? '▾ ' : '▸ ';   // only the arrow: the text beside it keeps its data-i18n
      rt.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open && satLastData) pre.textContent = JSON.stringify(satLastData, null, 2);
    });

    satWireDetectLocation();
  }

  // The Change location button on the SAT Technical card opens the location dialog (TASK-3284: the one place to set the
  // location). The hint under it follows the polled status and weather (satUpdateLocHint, TASK-2015).
  function satWireDetectLocation() {
    var dl = document.getElementById('satChangeLoc');
    if (!dl) return;
    dl.addEventListener('click', locOpenDialog);   // TASK-3284: the one place to set the location
    satUpdateLocHint();
  }

  // TASK-2015 (Robert, 2026-11-18): not everyone uses Home Assistant, so asking for a location stays the
  // default; when HA publishes a fresh sat/sun_elevation (sun_elevation_source "external" in the
  // SAT status, the firmware's 1 h rule of TASK-1410) the card names that source and asks for no
  // location, unless the weather fetch is on without a location (the fetch itself needs one).
  // Returns 'ha', 'ha_weather_loc', 'hint' (ask for a location) or '' (nothing to say).
  function satLocHintKind(sunSource, weatherOn, hasLocation, geoUsable) {
    if (sunSource === 'external') return (weatherOn && !hasLocation) ? 'ha_weather_loc' : 'ha';
    return geoUsable ? '' : 'hint';
  }
  function satUpdateLocHint() {
    var d = satLastData || {}, w = satLastWeather || {};
    var lat = parseFloat(w.latitude), lon = parseFloat(w.longitude);
    var hasLoc = !isNaN(lat) && !isNaN(lon) && (lat !== 0 || lon !== 0);
    var kind = satLocHintKind(d.sun_elevation_source, !!w.enabled, hasLoc, satGeoUsable());
    var dl = document.getElementById('satChangeLoc');
    if (dl) dl.hidden = kind === 'ha';
    var lh = document.getElementById('satLocHint');
    if (!lh) return;
    var deg = (typeof d.sun_elevation === 'number') ? d.sun_elevation.toFixed(1) : '—';
    var msg = '';
    if (kind === 'hint') {
      // TASK-2959 F11 (spec T4): no HTTPS dead end; the words "SAT settings › Weather" open that group.
      var sig = 'hint|' + i18nLang;
      if (lh.getAttribute('data-sig') !== sig) {
        lh.setAttribute('data-sig', sig); lh.textContent = '';
        var parts = t('tools.sat_geo_hint').split('{{link}}');
        var a = document.createElement('button'); a.type = 'button'; a.className = 'sat-link';
        a.textContent = t('tools.sat_geo_link'); a.addEventListener('click', satOpenLocation);
        lh.appendChild(document.createTextNode(parts[0])); lh.appendChild(a); lh.appendChild(document.createTextNode(parts[1] || ''));
        // TASK-3227: one button opens the location dialog (automatic from the internet address, or typed)
        lh.appendChild(document.createTextNode(' '));
        var sl = document.createElement('button'); sl.type = 'button'; sl.className = 'sat-link'; sl.id = 'satSetLoc';
        sl.textContent = t('loc.row_set'); sl.addEventListener('click', locOpenDialog); lh.appendChild(sl);
      }
      lh.hidden = false;
      return;
    }
    lh.removeAttribute('data-sig');
    if (kind === 'ha') msg = t('tools.sat_sun_from_ha', { deg: deg });
    else if (kind === 'ha_weather_loc') msg = t('tools.sat_sun_from_ha', { deg: deg }) + ' ' + t('tools.sat_sun_ha_weather_loc');
    lh.textContent = msg;
    lh.hidden = !msg;
  }

  // ---------- TASK-990: sensor-discovery toast (PR-649 "OTGW Patterns and Tokens") ----------
  // A newly discovered, still-unassigned BLE sensor surfaces as a floating card
  // (bottom-right, .discover-stack) with one-tap Assign (jump to the Sensors roster)
  // or Ignore, then dismiss/auto-expire. Runs GLOBALLY off the same
  // GET /api/v2/sat/ble/discovery poll the roster uses, so a background discovery is
  // never silent. Each MAC surfaces once (persisted in localStorage otgw-ble-seen).
  // t() text for HTML built by string concatenation: values in params are escaped, raw holds
  // trusted HTML fragments (code spans, bold) for {{placeholders}}; the key text itself may
  // carry <b>..</b> and plain "&".
  function satH(key, params, raw) {
    var p = {};
    Object.keys(params || {}).forEach(function (k) { p[k] = ('' + params[k]).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); });
    Object.keys(raw || {}).forEach(function (k) { p[k] = raw[k]; });
    return t(key, p);
  }
  var discoverSeen = null;
  function discoverSeenSet() {
    if (discoverSeen) return discoverSeen;
    discoverSeen = {};
    try { (JSON.parse(localStorage.getItem('otgw-ble-seen') || '[]') || []).forEach(function (m) { discoverSeen[m] = 1; }); } catch (e) {}
    return discoverSeen;
  }
  function markDiscoverSeen(mac) {
    discoverSeenSet()[mac] = 1;
    try { localStorage.setItem('otgw-ble-seen', JSON.stringify(Object.keys(discoverSeen))); } catch (e) {}
  }
  function getDiscoverStack() {
    var s = document.getElementById('discoverStack');
    if (!s) { s = document.createElement('div'); s.id = 'discoverStack'; s.className = 'discover-stack'; document.body.appendChild(s); }
    return s;
  }
  function dropDiscoverCard(card, mac) {
    markDiscoverSeen(mac);
    if (card && card.parentNode) card.parentNode.removeChild(card);
  }
  // o = { id, bus:'ble'|'dallas', titleKey, sub }. Bus-agnostic so BLE and 1-Wire
  // (Dallas) both surface through the same card, colour-coded by CSS (.ble/.dallas).
  // TASK-2959 F15: MAC and 1-Wire addresses inside a discovery hint render as <code>, the rest as text.
  function discoverSub(el, text) {
    el.textContent = '';
    String(text == null ? '' : text).split(/((?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}|28-[0-9A-Fa-f]{12})/).forEach(function (part, i) {
      if (!part) return;
      if (i % 2) { var c = document.createElement('code'); c.textContent = part; el.appendChild(c); }
      else el.appendChild(document.createTextNode(part));
    });
  }
  function showDiscoverCard(o) {
    var id = o.id; if (!id) return;
    var stack = getDiscoverStack();
    if (stack.querySelector('[data-mac="' + id + '"]')) return;   // already shown
    if (stack.children.length >= 4) return;                       // cap the visible stack
    var card = document.createElement('div');
    card.className = 'discover-card ' + (o.bus || 'ble');
    card.setAttribute('data-mac', id);
    var ic = document.createElement('span'); ic.className = 'discover-ic';
    var bd = document.createElement('div'); bd.className = 'discover-bd';
    var tt = document.createElement('div'); tt.className = 't'; i18nText(tt, o.titleKey);
    var ss = document.createElement('div'); ss.className = 's'; discoverSub(ss, o.sub);
    var act = document.createElement('div'); act.className = 'discover-act';
    var assign = document.createElement('button'); assign.className = 'primary'; i18nText(assign, 'sat.discover_assign');
    assign.addEventListener('click', function () {
      dropDiscoverCard(card, id);
      openSettingsGroup('sensors');
    });
    var ign = document.createElement('button'); i18nText(ign, 'sat.discover_ignore');
    ign.addEventListener('click', function () { dropDiscoverCard(card, id); });
    act.appendChild(assign); act.appendChild(ign);
    bd.appendChild(tt); bd.appendChild(ss); bd.appendChild(act);
    var x = document.createElement('button'); x.className = 'discover-x'; x.setAttribute('aria-label', t('sat.discover_dismiss')); x.setAttribute('data-i18n-aria-label', 'sat.discover_dismiss'); x.textContent = '×';
    x.addEventListener('click', function () { dropDiscoverCard(card, id); });
    card.appendChild(ic); card.appendChild(bd); card.appendChild(x);
    stack.appendChild(card);
    // No auto-expire: the card stays until the user acts on it (Assign / Ignore / ×).
  }
  // TASK-1034: BLE discoveries collapse into ONE grouped card ("N new BLE sensors
  // discovered") with a single View action — the Sensors roster is the place to
  // act — and auto-dismiss after 15 s. Nothing is lost: the roster keeps them.
  var bleDiscoverPending = {};   // mac -> sub line of the pending (unshown-seen) sensor
  var bleDiscoverTimer = null;
  function bleDiscoverDismiss() {
    if (bleDiscoverTimer) { clearTimeout(bleDiscoverTimer); bleDiscoverTimer = null; }
    Object.keys(bleDiscoverPending).forEach(function (m) { markDiscoverSeen(m); });
    bleDiscoverPending = {};
    var stack = document.getElementById('discoverStack');
    var card = stack && stack.querySelector('[data-ble-group]');
    if (card && card.parentNode) card.parentNode.removeChild(card);
  }
  function goToSensorRoster() {
    openSettingsGroup('sensors');
  }
  function showBleDiscoverGroup() {
    var macs = Object.keys(bleDiscoverPending);
    if (!macs.length) return;
    var stack = getDiscoverStack();
    var card = stack.querySelector('[data-ble-group]');
    if (!card) {
      card = document.createElement('div');
      card.className = 'discover-card ble';
      card.setAttribute('data-ble-group', '1');
      var ic = document.createElement('span'); ic.className = 'discover-ic';
      var bd = document.createElement('div'); bd.className = 'discover-bd';
      var tt = document.createElement('div'); tt.className = 't';
      var ss = document.createElement('div'); ss.className = 's';
      var act = document.createElement('div'); act.className = 'discover-act';
      var view = document.createElement('button'); view.className = 'primary'; i18nText(view, 'sat.discover_view');
      view.addEventListener('click', function () { bleDiscoverDismiss(); goToSensorRoster(); });
      act.appendChild(view);
      bd.appendChild(tt); bd.appendChild(ss); bd.appendChild(act);
      var x = document.createElement('button'); x.className = 'discover-x'; x.setAttribute('aria-label', t('sat.discover_dismiss')); x.setAttribute('data-i18n-aria-label', 'sat.discover_dismiss'); x.textContent = '×';
      x.addEventListener('click', bleDiscoverDismiss);
      card.appendChild(ic); card.appendChild(bd); card.appendChild(x);
      stack.appendChild(card);
    }
    var tEl = card.querySelector('.t'), sEl = card.querySelector('.s');
    if (tEl) tEl.textContent = t('sat.discover_ble_new', { count: macs.length });
    if (sEl) discoverSub(sEl, (macs.length === 1) ? bleDiscoverPending[macs[0]] : t('sat.discover_ble_view_hint'));
    if (bleDiscoverTimer) clearTimeout(bleDiscoverTimer);
    bleDiscoverTimer = setTimeout(bleDiscoverDismiss, 15000);
  }
  // BLE discovery: /api/v2/sat/ble/discovery (mac + temp/hum).
  // bg === true (the hidden round, TASK-3854): only the values for the samples; a discovery card would come and go unseen.
  var bleOff = false;   // the last answer said that BLE is switched off or cannot run (no PSRAM)
  function pollDiscovery(retriesLeft, bg) {
    if (document.hidden && bg !== true) return;   // TASK-1741
    return fetch(APIGW + 'v2/sat/ble/discovery', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (j) {
        if (!j) return;
        bleOff = j.ble_enable === false || j.psram === 0 || j.psram === false;
        if (!Array.isArray(j.sensors)) return;
        var bv = {};
        j.sensors.forEach(function (s) { if (s && s.valid && s.mac) { bv[s.mac + '_temp'] = s.temp; bv[s.mac + '_hum'] = s.hum; } });
        noteSensors('ble_', bv, Date.now());
        if (bg === true) return;
        var seen = discoverSeenSet();
        var fresh = false;
        j.sensors.forEach(function (s) {
          if (!s || !s.valid || !s.mac || seen[s.mac] || bleDiscoverPending[s.mac]) return;
          if (s.label && s.label.trim()) { markDiscoverSeen(s.mac); return; }   // already named -> not "new"
          var nm = (s.name && s.name.trim()) || '';
          var sub = (nm ? nm + ' · ' : '') + s.mac;
          if (typeof s.temp === 'number') sub += ' · ' + s.temp.toFixed(1) + '°C';
          if (typeof s.hum === 'number') sub += ' / ' + Math.round(s.hum) + '%';
          bleDiscoverPending[s.mac] = sub;
          fresh = true;
        });
        if (fresh) showBleDiscoverGroup();
      })
      .catch(function () {
        // Board momentarily saturated under the page's concurrent load (the
        // discovery fetch colliding with the health/SAT polls + WS starved it).
        // Retry once shortly; the board recovers between bursts.
        if ((retriesLeft | 0) > 0) setTimeout(function () { pollDiscovery(retriesLeft - 1); }, 4000);
      });
  }
  // 1-Wire/Dallas discovery: /api/v2/sensors returns sensors.devices as an object
  // keyed by address: {"<addr>":{"temp":..,"epoch":..}} (restAPI.ino sendSensorStatus).
  // Each detected address surfaces once (seen-tracked, shared with BLE).
  var sensorsNone = false;   // the last answer had no Dallas sensor and the S0 counter is off
  function pollDallasDiscovery(retriesLeft, bg) {
    if (document.hidden && bg !== true) return;   // TASK-1741
    return fetch(APIGW + 'v2/sensors', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (j) {
        var d = j && j.sensors && j.sensors.devices, s0 = j && j.sensors && j.sensors.s0;
        if (j && j.sensors) sensorsNone = !Object.keys(d || {}).length && !(s0 && s0.enabled);
        if (s0) noteSensors('s0_', s0.enabled && s0.epoch ? { kw: s0.power_kw, pulses: s0.total } : {}, Date.now());   // TASK-3854
        if (!d || typeof d !== 'object') return;
        var dt = {};   // TASK-1226: Dallas temps for the graph
        Object.keys(d).forEach(function (a) { if (d[a] && typeof d[a].temp === 'number') dt[a] = d[a].temp; });
        gDallas = dt; gDallasAt = Date.now(); pushGraphSlot();
        if (bg === true) return;
        var seen = discoverSeenSet();
        Object.keys(d).forEach(function (addr) {
          var s = d[addr] || {}; if (!addr || seen[addr]) return;
          var sub = 'DS18B20 · ' + addr;
          if (typeof s.temp === 'number') sub += ' · ' + s.temp.toFixed(1) + '°C';
          showDiscoverCard({ id: addr, bus: 'dallas', titleKey: 'sat.discover_onewire_title', sub: sub });
        });
      })
      .catch(function () { if ((retriesLeft | 0) > 0) setTimeout(function () { pollDallasDiscovery(retriesLeft - 1); }, 4000); });
  }
  // TASK-1741: spread the periodic pollers. The device admits 2 REST requests in flight
  // (ADR-165) and 4 connections holding TX (ADR-188) for ALL tabs together, while each tab
  // queues its own 2. So each tab gets a random phase, and inside it the pollers sit at fixed
  // offsets that never coincide (all periods are multiples of 5 s): health +0, device/time
  // +1.25 s, sat/status +7.5 s, weather +22.5 s, BLE discovery +3.75 s, Dallas +1.25 s on the
  // 25 s cycle (device/time asks the device only once per 600 s). The fast otmonitor (2 s)
  // and PS=1 check (5 s) ticks take the phase modulo their period. every() makes the first
  // periodic call one full period plus the offset after start.
  var TAB_PHASE_MS = Math.floor(Math.random() * 15000);
  function every(fn, periodMs, offsetMs) {
    setTimeout(function () { fn(); setInterval(fn, periodMs); }, periodMs + offsetMs);
  }

  // TASK-3854 (Robert 2026-12-25: a hidden page keeps fetching, so the graph can be redrawn with everything). A hidden tab
  // asks what the live link does not carry (SAT status, weather, and the sensors it has: Dallas, S0, BLE) in ONE round, strictly one request after the other,
  // so it has at most one request in flight. It is not a loosened guard per poller: a browser checks the timers of a tab that
  // is hidden for some minutes once a minute and all together (Chrome 88, intensive throttling), so those would all fire at
  // once and bring back the 503s of TASK-1741. A round is due 45 s after the last one: checked once a minute that is 60 s, and
  // one refused request (no retry) still leaves the values younger than SAT_STALE_MS. With 60 s a check that comes a moment
  // too early would make it 120 s, too long for one refusal. Messages on the live link do the check too.
  // PS=1: the socket carries no frames, so the round also asks device/time and otmonitor.
  var HID_DUE_MS = 45000, HID_CHECK_MS = 15000, HID_STUCK_MS = 120000, HID_FIRST_MS = 15000, SLEPT_MS = 90000;
  var hidLastMs = 0, hidBusy = 0, hidTickMs = 0;
  function hiddenRound() {
    var now = Date.now();
    if (!document.hidden || now - hidLastMs < HID_DUE_MS || (hidBusy && now - hidBusy < HID_STUCK_MS)) return;
    hidLastMs = now; hidBusy = now;
    var steps = [function () { return fetchSatStatus(true); }];
    if (!wxOff) steps.push(function () { return fetchWeather(true); });
    if (!sensorsNone) steps.push(function () { return pollDallasDiscovery(0, true); });   // Dallas and S0 are one answer
    if (!bleOff) steps.push(function () { return pollDiscovery(0, true); });
    steps.push(function () { return psCheckTick(true); }, function () { if (psMode || !ws || ws.readyState !== 1) return fetchOtmonitor(); });   // no frames: PS=1 or no live link
    steps.reduce(function (p, step) {
      return p.then(function () { return document.hidden && hidBusy === now ? step() : null; });   // shown again: the normal polls take over; a round that hung stops when a newer one runs
    }, Promise.resolve()).catch(function () { }).then(function () { if (hidBusy === now) hidBusy = 0; });
  }
  // Also notices that the page itself stood still (a laptop that slept, a frozen tab): a check once a minute is normal in a
  // hidden tab, a longer pause is not. Then the device history has what the page missed, also when the tab was never hidden.
  function hiddenTick() {
    var now = Date.now(), slept = hidTickMs && now - hidTickMs >= SLEPT_MS;
    hidTickMs = now;
    if (slept) graphHistoryAgain();
    hiddenRound();
  }

  // Discovery scheduler: skip the boot asset-burst, then poll on a 25 s cycle in the free slots
  // of the spread above: BLE at +13.75 s, Dallas 12.5 s later. Each tick retries once.
  function startDiscoveryPolling() {
    setTimeout(function () {
      pollDiscovery(1);
      setInterval(function () { pollDiscovery(1); }, 25000);
    }, 13750 + TAB_PHASE_MS);
    setTimeout(function () {
      pollDallasDiscovery(1);
      setInterval(function () { pollDallasDiscovery(1); }, 25000);
    }, 26250 + TAB_PHASE_MS);
  }

  // ---------- TASK-991: bench-mode -> simulation prompt ----------
  // No boiler AND no thermostat on the OT bus == a bench setup. On PIC boards
  // (where /api/v2/simulate exists) offer once to enable simulation mode. The
  // firmware itself refuses simulation when a real boiler is present
  // (satBoilerHardwarePresent), so this can never clobber a live rig.
  // ── TASK-3227 (ADR-318): the location dialog ──
  // Every unit needs a location for SAT (outdoor temperature, sun position). The UI asks until one is saved or the user
  // deliberately chooses "Do not use a location" (stored on the gateway as ui_locationoptout). Stage 1 calls GeoJS from
  // the BROWSER for a place by public IP (no click, only while satweatherlat and satweatherlon are both 0); stage 2 is
  // Open-Meteo place search (the user's initiative) or typed coordinates. The gateway makes no call (ADR-003). Saved
  // values are 2 decimals; a failure never overwrites a saved location; no service answer is kept.
  var LOC_GEO_URL = 'https://get.geojs.io/v1/ip/geo.json';
  var LOC_SEARCH_URL = 'https://geocoding-api.open-meteo.com/v1/search';
  var LOC_TIMEOUT_MS = 6000, LOC_ROUGH_KM = 50, LOC_RESULTS = 8;
  var LOC_REGIONS = 'AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ');
  var locAskedThisView = false;

  // a number from a service or a typed field: point or comma, digits only (not a number otherwise)
  function locNum(v) {
    if (typeof v === 'number') return isFinite(v) ? v : (0 / 0);   // not a number
    var s = ('' + (v == null ? '' : v)).replace(/^\s+|\s+$/g, '').replace(',', '.');
    return /^-?\d+(\.\d+)?$/.test(s) ? Number(s) : (0 / 0);
  }
  function locRound2(n) { return Math.round(n * 100) / 100; }
  // The "open a map" link: OpenStreetMap, opened by the user's click only (nothing is fetched by our code), centred on the typed
  // coordinates when they are valid. Robert, 2026-12-03 ("Ja doe maar open street map").
  var LOC_MAP_HOST = 'https://www.openstreetmap.org/';
  // A credit sentence from a pack key with {{link}}: the sentence is split on the link so no HTML sits in the pack. Used by the
  // location dialog and the SAT weather card (ADR-318: a screen with Open-Meteo or GeoNames data shows the credit, with a link).
  var LOC_URL_OM = 'https://open-meteo.com/', LOC_URL_GN = 'https://www.geonames.org/';
  function locCreditHtml(key, url, name) {
    var p = t(key, { link: '\u0001' }).split('\u0001');
    return locEsc(p[0]) + '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + locEsc(name) + '</a>' + locEsc(p[1] || '');
  }
  function locMapUrl(latV, lonV) {
    var c = locCheck(latV, lonV);
    return c.err ? LOC_MAP_HOST : LOC_MAP_HOST + '?mlat=' + c.lat + '&mlon=' + c.lon + '#map=12/' + c.lat + '/' + c.lon;
  }
  // err: both (missing or not a number), lat, lon, zero (0 and 0 together is the "not set" value)
  function locCheck(latV, lonV) {
    var a = locNum(latV), b = locNum(lonV);
    if (isNaN(a) || isNaN(b)) return { err: 'both' };
    if (a < -90 || a > 90) return { err: 'lat' };
    if (b < -180 || b > 180) return { err: 'lon' };
    a = locRound2(a); b = locRound2(b);
    if (a === 0 && b === 0) return { err: 'zero' };
    return { lat: a, lon: b };
  }
  // TASK-3484: the location keys. The gateway returns locationlat/locationlon (TASK-3341, ADR-336) and, for clients from before that
  // change, the old pair satweatherlat/satweatherlon with the same value. The new pair is used when the gateway sent it; a firmware
  // that predates it only has the old pair.
  function locKey(which) {
    var n = (setData.locationlat && setData.locationlon) ? 'location' : 'satweather';
    return n + which;
  }
  function locIsSet() {
    var a = setData[locKey('lat')], b = setData[locKey('lon')];
    return !!(a && b) && !(Number(a.value) === 0 && Number(b.value) === 0);
  }
  // unknown (settings not loaded, or a firmware without the keys) is not 0,0
  function locIsUnset() {
    var a = setData[locKey('lat')], b = setData[locKey('lon')];
    return !!(a && b) && Number(a.value) === 0 && Number(b.value) === 0;
  }
  function locOptedOut() { return !!(setData.ui_locationoptout && ('' + setData.ui_locationoptout.value) === 'true'); }
  function locFmt(n) { return (Math.round(n * 100) / 100).toFixed(2); }

  // TASK-3342 (ADR-336 Decision 5): remote telemetry needs a location. The health answer says whether the board can do it;
  // before it arrives the settings flag decides behaviour, and no telemetry TEXT is shown (rtelCardShown()).
  var telAnswer = null;   // TASK-3835: the last answer that the gateway accepted, for regConsent()
  function telPsram() { return rtel ? rtel.psram !== false : telFlag(setData, 'remotetelemetrypsram'); }
  function telOnNow() { return telPsram() && ((rtel && typeof rtel.optin === 'number') ? rtel.optin === 1 : telFlag(setData, 'remotetelemetry')); }
  function telAccepted(on) { telAnswer = { on: !!on, at: Date.now() }; if (rtel) rtel.optin = on ? 1 : 0; }   // telOnNow() reads this until the next health poll
  function telNeedsLoc() { return locIsUnset() || locOptedOut(); }
  // onOk runs at once when there is a location, else after it is saved in the location dialog; "Not now" runs onNotNow.
  function locGate(onOk, onNotNow) {
    if (!telNeedsLoc()) { onOk(); return; }
    locOpenDialog({ tel: 'gate', onSaved: onOk, onNotNow: onNotNow });
  }

  // One request to one of the two named services: no cookies, no Referer, no cache, 6 s limit. Rejects with { why }.
  function locFetch(url) {
    return new Promise(function (resolve, reject) {
      var ctl = (typeof AbortController === 'function') ? new AbortController() : null, done = false;
      var timer = setTimeout(function () { if (!done) { done = true; if (ctl) ctl.abort(); reject({ why: 'timeout' }); } }, LOC_TIMEOUT_MS);
      function fin(ok, v) { if (done) return; done = true; clearTimeout(timer); (ok ? resolve : reject)(v); }
      fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', signal: ctl ? ctl.signal : undefined })
        .then(function (r) {
          if (!r.ok) throw { why: r.status === 429 ? 'rate' : 'http' };
          return r.json().catch(function () { throw { why: 'json' }; });
        })
        .then(function (j) { fin(true, j); }, function (e) { fin(false, (e && e.why) ? e : { why: 'net' }); });
    });
  }
  // GeoJS: the place for the browser's public IP. A 0,0 or malformed answer is a failure.
  function locGeo() {
    return locFetch(LOC_GEO_URL).then(function (j) {
      var c = locCheck(j && j.latitude, j && j.longitude);
      if (c.err) throw { why: c.err === 'zero' ? 'zero' : 'json' };
      var km = locNum(j.accuracy), cc = ('' + (j.country_code || '')).toUpperCase();
      return { lat: c.lat, lon: c.lon, place: ('' + (j.city || j.region || '')).slice(0, 80), country: ('' + (j.country || '')).slice(0, 80),
               cc: /^[A-Z]{2}$/.test(cc) ? cc : '', km: isNaN(km) ? null : Math.max(1, Math.round(km)) };
    });
  }
  // a full Dutch postcode (3811AB) finds nothing at Open-Meteo, its digits (3811, with the country) do
  function locQueryText(q) { var s = ('' + q).replace(/^\s+|\s+$/g, ''), m = /^(\d{4})\s?[A-Za-z]{2}$/.exec(s); return m ? m[1] : s; }
  function locSearch(q, cc) {
    var url = LOC_SEARCH_URL + '?name=' + encodeURIComponent(q) + '&count=' + LOC_RESULTS + '&language=' + encodeURIComponent(i18nLang || 'en') +
      '&format=json' + (cc ? '&countryCode=' + encodeURIComponent(cc) : '');
    return locFetch(url).then(function (j) {
      var rs = j && j.results;
      if (rs === undefined || rs === null) return [];   // Open-Meteo leaves "results" out when nothing matches
      if (!Array.isArray(rs)) throw { why: 'json' };
      return rs.slice(0, LOC_RESULTS).map(function (r) {
        var c = locCheck(r && r.latitude, r && r.longitude);
        return c.err ? null : { lat: c.lat, lon: c.lon, name: ('' + (r.name || '')).slice(0, 80), admin: ('' + (r.admin1 || '')).slice(0, 80), country: ('' + (r.country || '')).slice(0, 80) };
      }).filter(function (r) { return !!r; });
    });
  }
  function locPost(name, value) {
    return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name, value: value }) })
      .then(function (r) { if (!r.ok) throw { http: r.status }; return r; });
  }
  function locReadBack() {
    return fetchWithRetry(APIGW + 'v2/settings', undefined, 2).then(function (r) { if (!r.ok) throw { http: r.status }; return r.json(); }).then(function (j) {
      var src = j.settings || j;
      ['locationlat', 'locationlon', 'satweatherlat', 'satweatherlon', 'ui_locationoptout'].forEach(function (k) { if (src[k] && typeof src[k] === 'object' && 'value' in src[k] && setData[k]) setData[k] = src[k]; });
      return src;
    });
  }
  // While a user is opted out the gateway ignores every place write (TASK-3341), so an opted-out save clears the flag FIRST, then
  // posts both coordinates one after the other (REST backpressure, never a burst), then reads back.
  // When a later POST fails the opt-out is set again (best effort), so a half save never leaves the user un-opted-out without a
  // place: a refused flag POST (HTTP error) changed nothing, a lost answer may have changed it. When the second coordinate fails
  // the first is put back, so a refused write never leaves a half-changed location. The caller always gets the original error; it is
  // marked unconfirmed when what the gateway holds now is not certain (a lost answer, a read back that differs or fails).
  function locSave(lat, lon) {
    var kLat = locKey('lat'), kLon = locKey('lon');   // TASK-3484: write under the name the gateway sent
    var oldLat = setData[kLat] ? setData[kLat].value : 0, oldLon = setData[kLon] ? setData[kLon].value : 0, wasOut = locOptedOut(), cleared = false, posted = false;
    function unsure(e) { return Object.defineProperty(e || { net: true }, 'unconfirmed', { value: true, configurable: true }); }
    function fail(e) { e = posted ? unsure(e) : (e || { net: true }); return locReadBack().then(function () { throw e; }, function () { throw e; }); }
    function undo(e) {
      var lost = !e || e.http === undefined;   // no answer to a write: the gateway may have stored it
      return (cleared ? locPost('ui_locationoptout', true) : Promise.resolve()).then(function () { throw lost ? unsure(e) : e; }, function () { throw unsure(e); });
    }
    var first = wasOut
      ? locPost('ui_locationoptout', false).then(function () { cleared = true; }, function (e) { if (!e || e.http === undefined) cleared = true; throw e; })
      : Promise.resolve();
    return first.then(function () { return locPost(kLat, lat); }).then(function () {
      return locPost(kLon, lon).catch(function (e) {
        return locPost(kLat, oldLat).then(function () { throw e; }, function () { throw unsure(e); });
      });
    }).catch(undo)
      .then(function () { posted = true; return locReadBack(); })
      .then(function (src) {
        var a = locNum(src[kLat] && src[kLat].value), b = locNum(src[kLon] && src[kLon].value);
        if (isNaN(a) || isNaN(b) || Math.abs(a - lat) > 0.005 || Math.abs(b - lon) > 0.005) throw unsure({ readback: true });
        return { lat: a, lon: b };
      }, fail);
  }
  // The accepted POST decides the flag. The settings are read back after it because the gateway empties the stored place on an
  // opt-out (TASK-3341) and the Location rows draw from the model; a failing read back changes nothing (the flag stays set).
  function locOptOut() {
    return locPost('ui_locationoptout', true).then(function () {
      if (setData.ui_locationoptout) setData.ui_locationoptout.value = true;
      return locReadBack().then(function () {}, function () {});
    });
  }

  function locEsc(s) { return ('' + (s == null ? '' : s)).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').split('"').join('&quot;'); }
  function locRegionName(cc) {
    try { return new Intl.DisplayNames([i18nLang || 'en'], { type: 'region' }).of(cc) || cc; } catch (e) { return cc; }
  }
  // The shared body of the dialog and the wizard step. host: the element to fill. o: { embedded, initial, onSaved(lat, lon), onOptOut(), onLater(), onClose() }.
  // Returns { destroy, focus }. State changes re-render the host; typing does not (values are read into S on input).
  var locMounts = [], onbRerenderFn = null;   // open location views and the wizard: rebuilt when the language pack arrives after their first render
  function locRerenderAll() { locMounts.forEach(function (m) { m.rerender(); }); if (onbRerenderFn) onbRerenderFn(); }
  function locMount(host, o) {
    var S = { v: 'looking', geo: null, why: '', tab: 'search', q: '', cc: '', results: null, picked: -1, searched: '', busy: false,
              latS: '', lonS: '', err: '', saved: null, back: 'form', alive: true, focusId: '', gps: '' };
    var set = setData[locKey('lat')] && setData[locKey('lon')];
    if (locIsSet()) { S.v = 'form'; S.latS = locFmt(Number(setData[locKey('lat')].value)); S.lonS = locFmt(Number(setData[locKey('lon')].value)); }
    else if (!set || locOptedOut()) S.v = 'form';   // no keys known, or opted out (ADR-318): no lookup without a click
    // the live region stays in the page while the view is rebuilt (TASK-3342: searching and saving are announced)
    host.textContent = '';
    var liveEl = document.createElement('p'); liveEl.className = 'loc-sr'; liveEl.setAttribute('role', 'status'); liveEl.setAttribute('data-loc-live', '');
    var viewEl = document.createElement('div');
    host.appendChild(liveEl); host.appendChild(viewEl);
    function live(msg) { liveEl.textContent = msg; }
    function lookup() {
      S.v = 'looking'; S.geo = null; locRender();
      locGeo().then(function (g) {
        if (!S.alive || S.v !== 'looking') return;
        S.geo = g; S.cc = g.cc || ''; S.v = 'found'; S.focusId = 'locUse'; locRender(); live(t('loc.near') + ' ' + g.place + ' ' + g.country);
      }, function (e) {
        if (!S.alive || S.v !== 'looking') return;
        S.why = e && e.why || 'net'; S.v = 'fail'; S.focusId = ''; locRender();
      });
    }
    function field(id, label, val, extra) {
      return '<div class="loc-f"><label for="' + id + '">' + locEsc(label) + '</label><input id="' + id + '" value="' + locEsc(val) + '" autocomplete="off" spellcheck="false"' + (extra || '') + '></div>';
    }
    function whyHtml() { return '<p class="loc-why">' + t('loc.why') + '</p>'; }
    function warnHtml(key) { return '<div class="loc-warn" role="alert">' + t(key) + '</div>'; }
    function coordForm() {
      var msg =S.err ? t(S.err === 'both' ? 'loc.err_both' : S.err === 'lat' ? 'loc.err_lat' : S.err === 'lon' ? 'loc.err_lon' : 'loc.err_zero') : '';
      return '<div class="loc-coords">' +
        field('locLat', t('loc.lat'), S.latS, ' inputmode="decimal"' + (S.err ? ' aria-invalid="true" aria-describedby="locErr"' : '')) +
        field('locLon', t('loc.lon'), S.lonS, ' inputmode="decimal"' + (S.err ? ' aria-invalid="true" aria-describedby="locErr"' : '')) +
        '<p class="loc-help loc-map"><a id="locMap" href="' + locEsc(locMapUrl(S.latS, S.lonS)) + '" target="_blank" rel="noopener noreferrer">' + locEsc(t('loc.map')) + '</a></p>' +
        (msg ? '<p class="loc-err" id="locErr" role="alert">' + locEsc(msg) + '</p>' : '') +
        '<div class="loc-btns"><button type="button" class="loc-prim" data-loc="use-coords">' + locEsc(t('loc.use_coords')) + '</button></div></div>';
    }
    function searchCredit() {
      return '<p class="loc-credit" id="locCredit">' + locCreditHtml('credits.search', LOC_URL_OM, 'Open-Meteo.com') + '. ' + locCreditHtml('credits.geonames', LOC_URL_GN, 'GeoNames') + '.</p>';
    }
    function searchForm() {
      var opts = '<option value="">' + locEsc(t('loc.any_country')) + '</option>' + LOC_REGIONS.map(function (c) {
        return { c: c, n: locRegionName(c) };
      }).sort(function (a, b) { return a.n < b.n ? -1 : a.n > b.n ? 1 : 0; }).map(function (r) {
        return '<option value="' + r.c + '"' + (r.c === S.cc ? ' selected' : '') + '>' + locEsc(r.n) + '</option>';
      }).join('');
      var h = '<form class="loc-search" data-loc-form="search">' + field('locQ', t('loc.place'), S.q, ' enterkeyhint="search"') +
        '<div class="loc-f"><label for="locCc">' + locEsc(t('loc.country')) + '</label><select id="locCc">' + opts + '</select></div>' +
        '<p class="loc-help">' + locEsc(t('loc.postcode_hint')) + '</p>' +
        '<div class="loc-btns"><button type="submit" class="loc-prim"' + (S.busy ? ' disabled' : '') + '>' + locEsc(t('loc.search_btn')) + '</button></div></form>';
      if (S.searched) h += '<p class="loc-help">' + locEsc(t('loc.trimmed', { digits: S.searched })) + '</p>';
      if (S.results && S.results.length) {
        h += '<p class="loc-help">' + locEsc(t('loc.results_n', { n: S.results.length })) + '</p><div role="radiogroup" class="loc-res" aria-label="' + locEsc(t('loc.place')) + '">' +
          S.results.map(function (r, i) {
            return '<button type="button" role="radio" aria-checked="' + (S.picked === i) + '" class="loc-r' + (S.picked === i ? ' on' : '') + '" data-loc="pick" data-i="' + i + '" tabindex="' + (S.picked === i || (S.picked < 0 && i === 0) ? 0 : -1) + '">' +
              '<span class="loc-dot" aria-hidden="true"></span><span><b>' + locEsc(r.name) + '</b> ' + locEsc([r.admin, r.country].filter(function (x) { return !!x; }).join(', ')) + '<br><small>' + locFmt(r.lat) + ', ' + locFmt(r.lon) + '</small></span></button>';
          }).join('') + '</div>' + searchCredit() + '<div class="loc-btns"><button type="button" class="loc-prim" data-loc="use-pick"' + (S.picked < 0 ? ' disabled' : '') + '>' + locEsc(t('loc.use_this')) + '</button></div>';
      } else if (S.results && !S.results.length) {
        h += '<p class="loc-err" role="alert">' + locEsc(t('loc.none', { q: S.q })) + '</p>' + searchCredit();
      }
      return h;
    }
    function gpsForm() {
      return '<p class="loc-help">' + locEsc(t('loc.gps_help')) + '</p>' +
        (S.gps ? '<p class="loc-help" role="status" id="locGpsMsg">' + locEsc(S.gps) + '</p>' : '') +
        '<div class="loc-btns"><button type="button" class="loc-prim" id="locGps" data-loc="gps-go">' + locEsc(t('loc.gps_btn')) + '</button></div>';
    }
    function useGps() {
      if (!satGeoUsable()) { S.gps = t('tools.sat_geo_error'); locRender(); return; }
      S.gps = t('tools.sat_geo_detecting'); S.focusId = 'locGps'; locRender();
      navigator.geolocation.getCurrentPosition(function (pos) {
        if (!S.alive) return;
        var c = locCheck(pos.coords.latitude, pos.coords.longitude);   // 2 decimals, about 1 km (ADR-318)
        if (c.err) { S.gps = t('tools.sat_geo_error'); S.focusId = 'locGps'; locRender(); return; }
        S.gps = ''; save(c.lat, c.lon);
      }, function (err) {
        if (!S.alive) return;
        S.gps = t((err && SAT_GEO_ERR[err.code]) || 'tools.sat_geo_error'); S.focusId = 'locGps'; locRender();
      }, { timeout: 10000 });
    }
    function tabs() {
      var list = [['search', 'loc.tab_search'], ['type', 'loc.tab_type']];
      if (satGeoUsable()) list.push(['gps', 'loc.tab_gps']);
      return '<div class="loc-tabs" role="group">' + list.map(function (x) {
        return '<button type="button" data-loc="tab" data-tab="' + x[0] + '" aria-pressed="' + (S.tab === x[0]) + '">' + locEsc(t(x[1])) + '</button>';
      }).join('') + '</div>';
    }
    function quiet() {
      function btn(a, key) { return '<button type="button" class="loc-link" data-loc="' + a + '">' + locEsc(t(key)) + '</button>'; }
      if (o.tel) return (o.tel === 'gate' ? '<p class="loc-help">' + locEsc(t('loc.treq_off')) + '</p>' : '') + '<div class="loc-quiet">' + btn('later', 'loc.treq_notnow') + '</div>';
      var later = o.onLater ? btn('later', locIsSet() ? 'loc.cancel' : 'loc.later') : '';
      if (telOnNow()) return '<div class="loc-quiet">' + later + '</div>' + (rtelCardShown() ? '<p class="loc-help" data-loc-blocked>' + locEsc(t('loc.optout_blocked')) + '</p>' : '');
      return '<div class="loc-quiet">' + later + btn('optout', 'loc.optout') + '</div>' + (rtelCardShown() ? '<p class="loc-help">' + locEsc(t('loc.optout_tel_note')) + '</p>' : '');
    }
    function body() {
      if (S.v === 'looking') {
        return '<p class="loc-looking" tabindex="-1"><span class="loc-ring" aria-hidden="true"></span>' + locEsc(t('loc.looking')) + '</p>' +
          '<div class="loc-btns"><button type="button" class="loc-sec" data-loc="manual">' + locEsc(t('loc.manual')) + '</button></div>';
      }
      if (S.v === 'found' && S.geo) {
        var g = S.geo, rough = g.km === null || g.km >= LOC_ROUGH_KM;   // an IP result is a rough guess unless its radius is known and under 50 km (an unknown radius or exactly 50 km also warns)
        var card = '<div class="loc-card"><div class="loc-near">' + locEsc(t('loc.near')) + '</div><div class="loc-place">' + locEsc(g.place || '') + (g.place && g.country ? ', ' : '') + locEsc(g.country || '') + '</div>' +
          '<div class="loc-sub">' + locEsc(t('loc.accuracy', { lat: locFmt(g.lat), lon: locFmt(g.lon), km: g.km === null ? '?' : g.km })) + '</div></div>';
        var use = '<button type="button" class="loc-prim" id="locUse" data-loc="use-geo">' + locEsc(t('loc.use_this')) + '</button>';
        var chg = '<button type="button" class="loc-sec" data-loc="manual">' + locEsc(t('loc.change')) + '</button>';
        return card + (rough ? warnHtml('loc.rough') : '') + '<div class="loc-btns">' + (rough ? chg + use : use + chg) + '</div>' + quiet();
      }
      if (S.v === 'saving') return '<p class="loc-looking" tabindex="-1"><span class="loc-ring" aria-hidden="true"></span>' + locEsc(t('loc.saving')) + '</p>';
      if (S.v === 'saved' && S.saved) {
        return '<p class="loc-ok" role="status">' + locEsc(t('loc.saved', { lat: locFmt(S.saved.lat), lon: locFmt(S.saved.lon) })) + '</p>' + (o.tel === 'gate' ? '<p class="loc-help">' + locEsc(t('loc.treq_next')) + '</p>'
          : rtelCardShown() || regKnown(setData) ? '<p class="loc-help">' + locEsc(t('loc.saved_tel', { lat: (Math.round(S.saved.lat * 10) / 10).toFixed(1), lon: (Math.round(S.saved.lon * 10) / 10).toFixed(1) })) + '</p>' : '');
      }
      if (S.v === 'savefail') {
        return warnHtml(S.failKey) + '<div class="loc-btns"><button type="button" class="loc-prim" data-loc="retry">' + locEsc(t('loc.retry')) + '</button><button type="button" class="loc-sec" data-loc="cancel-fail">' + locEsc(t('loc.go_back')) + '</button></div>';
      }
      if (S.v === 'confirm') {
        return '<div class="loc-card"><h3 id="locConfirmTitle" tabindex="-1">' + locEsc(t('loc.confirm_title')) + '</h3><p>' + locEsc(t(rtelCardShown() ? 'loc.confirm_body' : 'loc.confirm_body_nopsram')) + '</p>' +
          '<div class="loc-btns"><button type="button" class="loc-prim" id="locBack" data-loc="back">' + locEsc(t('loc.go_back')) + '</button><button type="button" class="loc-sec" data-loc="optout-yes">' + locEsc(t('loc.optout')) + '</button></div></div>';
      }
      // form (and fail): a failed lookup says so in one sentence, then the form follows at once
      var h = S.v === 'fail' ? warnHtml('loc.fail') : '';
      return h + tabs() + (S.tab === 'search' ? searchForm() : S.tab === 'gps' ? gpsForm() : coordForm()) + quiet();
    }
    function footer() {
      return '<div class="loc-long">' + (rtelCardShown() ? '<h4>' + locEsc(t('loc.tel_title')) + '</h4><p>' + locEsc(t('loc.tel')) + '</p>' : '') +
        '<h4>' + locEsc(t('loc.sent_title')) + '</h4><p>' + locEsc(t('loc.sent')) + '</p>' +
        '</div>';
    }
    function locRender() {
      if (!S.alive) return;
      var had = viewEl.contains(document.activeElement), keepId = had ? document.activeElement.id : '';
      var title = o.tel === 'gate' ? 'loc.treq_title' : o.tel === 'onnow' ? 'loc.tel_on_title' : 'loc.title';
      var why = !o.tel ? whyHtml() : o.tel === 'gate' ? '<p class="loc-why">' + locEsc(t('loc.treq_body')) + '</p>'
        : ['loc.tel_on_body', 'loc.tel_on_later', 'loc.tel_on_exit'].map(function (k) { return '<p class="loc-why">' + locEsc(t(k)) + '</p>'; }).join('');
      viewEl.innerHTML = (o.embedded ? '' : '<h2 id="locTitle" tabindex="-1">' + locEsc(t(title)) + '</h2>') +
        (S.v === 'confirm' ? '' : why) + body() + footer();
      var f = (S.focusId || keepId) && viewEl.querySelector('#' + (S.focusId || keepId));
      S.focusId = '';
      // a rebuild drops the focused control: give the focus to the new state, never to the page behind the dialog
      if (!f && had) f = viewEl.querySelector('.loc-looking') || viewEl.querySelector('[data-loc="retry"]') || viewEl.querySelector('#locTitle') || viewEl.querySelector('button, input, select');
      if (f && f.focus) f.focus();
    }
    function readInputs() {
      var a = host.querySelector('#locLat'), b = host.querySelector('#locLon'), q = host.querySelector('#locQ'), c = host.querySelector('#locCc');
      if (a) S.latS = a.value; if (b) S.lonS = b.value; if (q) S.q = q.value; if (c) S.cc = c.value;
    }
    function save(lat, lon) {
      S.v = 'saving'; S.lastTry = { lat: lat, lon: lon }; locRender(); live(t('loc.saving'));
      locSave(lat, lon).then(function (r) {
        if (!S.alive) return;
        S.saved = r; S.v = 'saved'; locRender();
        live(t('loc.saved', { lat: locFmt(r.lat), lon: locFmt(r.lon) }));
        if (o.onSaved) o.onSaved(r.lat, r.lon);
      }, function (e) { if (!S.alive) return; S.v = 'savefail'; S.failOpt = false; S.failKey = e && e.unconfirmed ? 'loc.save_unconfirmed' : 'loc.save_failed'; S.focusId = ''; locRender(); });
    }
    function optOut() {
      locOptOut().then(function () { if (!S.alive) return; if (o.onOptOut) o.onOptOut(); },
        function () { if (!S.alive) return; S.v = 'savefail'; S.failOpt = true; S.failKey = 'loc.optout_failed'; locRender(); });
    }
    function useCoords() {
      readInputs();
      var c = locCheck(S.latS, S.lonS);
      if (c.err) { S.err = c.err; S.focusId = c.err === 'lon' ? 'locLon' : 'locLat'; locRender(); return; }
      save(c.lat, c.lon);
    }
    function toForm() { S.v = 'form'; S.err = ''; S.focusId = S.tab === 'search' ? 'locQ' : 'locLat'; locRender(); }
    function runSearch() {
      readInputs();
      var q = locQueryText(S.q);
      if (!q) { S.focusId = 'locQ'; locRender(); return; }
      S.searched = (q !== ('' + S.q).replace(/^\s+|\s+$/g, '')) ? q : '';
      S.busy = true; S.results = null; S.picked = -1; live(t('loc.searching'));
      locSearch(q, S.cc).then(function (rs) { if (!S.alive) return; S.busy = false; S.results = rs; S.focusId = rs.length ? '' : 'locQ'; locRender(); live(rs.length ? t('loc.results_n', { n: rs.length }) : t('loc.none', { q: S.q })); },
        function () { if (!S.alive) return; S.busy = false; S.results = null; S.v = 'fail'; S.tab = 'type'; locRender(); });
    }
    function onClick(ev) {
      var el = ev.target.closest ? ev.target.closest('[data-loc]') : null;
      if (!el || !host.contains(el)) return;
      var a = el.getAttribute('data-loc');
      readInputs();
      if (a === 'use-geo' && S.geo) save(S.geo.lat, S.geo.lon);
      else if (a === 'manual') { S.v = 'form'; S.tab = 'search'; S.err = ''; S.focusId = 'locQ'; locRender(); }
      else if (a === 'tab') { S.tab = el.getAttribute('data-tab'); S.err = ''; S.gps = ''; S.focusId = S.tab === 'search' ? 'locQ' : S.tab === 'gps' ? 'locGps' : 'locLat'; locRender(); }
      else if (a === 'gps-go') useGps();
      else if (a === 'use-coords') useCoords();
      else if (a === 'pick') { S.picked = +el.getAttribute('data-i'); locRender(); var r = host.querySelector('[data-i="' + S.picked + '"]'); if (r && r.focus) r.focus(); }
      else if (a === 'use-pick') { var p = S.results && S.results[S.picked]; if (p) save(p.lat, p.lon); }
      else if (a === 'retry' && S.failOpt) optOut();
      else if (a === 'retry' && S.lastTry) save(S.lastTry.lat, S.lastTry.lon);
      else if (a === 'cancel-fail') {   // the stored values were re-read: show them, not what was typed
        if (locIsSet()) { S.latS = locFmt(Number(setData[locKey('lat')].value)); S.lonS = locFmt(Number(setData[locKey('lon')].value)); }
        toForm();
      }
      else if (a === 'optout') { S.back = S.v; S.v = 'confirm'; S.focusId = 'locBack'; locRender(); }
      else if (a === 'back') { S.v = S.back; S.focusId = ''; locRender(); }
      else if (a === 'optout-yes') optOut();
      else if (a === 'later') { if (o.onLater) o.onLater(); }
    }
    function onSubmit(ev) { ev.preventDefault(); if (ev.target && ev.target.getAttribute && ev.target.getAttribute('data-loc-form') === 'search') runSearch(); }
    function onKey(ev) {
      var step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[ev.key];
      if (step && S.results && ev.target && ev.target.getAttribute && ev.target.getAttribute('data-loc') === 'pick') {
        ev.preventDefault();
        var n = S.results.length;
        S.picked = (+ev.target.getAttribute('data-i') + step + n) % n; locRender();
        var r = viewEl.querySelector('[data-i="' + S.picked + '"]'); if (r) r.focus();
        return;
      }
      if (ev.key !== 'Enter' || !ev.target || (ev.target.id !== 'locLat' && ev.target.id !== 'locLon')) return;
      ev.preventDefault(); useCoords();
    }
    function onInput(ev) {
      if (!ev.target || (ev.target.id !== 'locLat' && ev.target.id !== 'locLon')) return;
      readInputs();
      var m = host.querySelector('#locMap'); if (m) m.setAttribute('href', locMapUrl(S.latS, S.lonS));
    }
    host.addEventListener('click', onClick); host.addEventListener('submit', onSubmit); host.addEventListener('keydown', onKey); host.addEventListener('input', onInput);
    var api = {
      rerender: function () { if (S.alive) { readInputs(); locRender(); } },
      destroy: function () { S.alive = false; var i = locMounts.indexOf(api); if (i >= 0) locMounts.splice(i, 1); host.removeEventListener('click', onClick); host.removeEventListener('submit', onSubmit); host.removeEventListener('keydown', onKey); host.removeEventListener('input', onInput); },
      // Esc in the opt-out question goes back (the safe choice); returns true when it handled the key
      escape: function () { if (S.v === 'confirm') { S.v = S.back; locRender(); return true; } return false; },
      state: function () { return S.v; }
    };
    locMounts.push(api);
    if (S.v === 'looking') { locRender(); lookup(); } else locRender();
    return api;
  }

  // the dialog (Settings row, page load, SAT card); one at a time
  function locOpenDialog(opts) {
    if (document.getElementById('locDlg')) return;
    var o = (opts && opts.tel) ? opts : {};   // a click handler passes its event
    var back = document.activeElement, backId = back && back.id, saved = false;
    var dlg = document.createElement('dialog'); dlg.id = 'locDlg'; dlg.className = 'loc-dlg';
    dlg.setAttribute('aria-labelledby', 'locTitle');
    var inner = document.createElement('div'); inner.className = 'loc-in'; dlg.appendChild(inner);
    document.body.appendChild(dlg);
    var m = null, closed = false;
    function close() {
      if (closed) return; closed = true;
      if (m) m.destroy();
      try { if (dlg.close) dlg.close(); } catch (e) { }
      if (dlg.parentNode) dlg.parentNode.removeChild(dlg);
      var f = (back && back.isConnected) ? back : (backId && document.getElementById(backId));
      if (f && f.focus) f.focus();
    }
    function refresh() {
      if (typeof renderSettings === 'function' && document.getElementById('setCols')) renderSettings();
      if (typeof satUpdateLocHint === 'function') satUpdateLocHint();
      if (typeof fetchSatPageWeather === 'function') setTimeout(fetchSatPageWeather, 1500);
    }
    m = locMount(inner, {
      tel: o.tel,
      onSaved: function () { saved = true; refresh(); setTimeout(dismiss, 1500); },
      onOptOut: function () { refresh(); close(); },
      onLater: function () { dismiss(); }
    });
    // one way out, once: after a save the follow-up runs, also when Escape beats the timer; without one it is "Not now"
    function dismiss() { if (closed) return; close(); var next = saved ? o.onSaved : o.onNotNow; if (next) next(); }
    dlg.addEventListener('cancel', function (ev) { ev.preventDefault(); if (!(m && m.escape())) dismiss(); });   // Esc: back in the opt-out question, else close = ask again next load
    if (dlg.showModal) { try { dlg.showModal(); } catch (e) { dlg.setAttribute('open', ''); } } else dlg.setAttribute('open', '');
    var hd = inner.querySelector('#locTitle'); if (hd && hd.focus) hd.focus();
  }
  // Page load: the location is always asked while it is 0,0 and not deliberately switched off. Once per page view; never over the
  // wizard or another dialog, never when the settings are unknown, and not before the first-time wizard has run.
  function maybeLocAsk() {
    var tel = telOnNow();   // telemetry without a location asks at the next visit, also after an opt-out (ADR-336)
    if (locAskedThisView || !(tel ? telNeedsLoc() : (locIsUnset() && !locOptedOut()))) return;
    if (setData.ui_onboarded && ('' + setData.ui_onboarded.value) !== 'true') return;   // the wizard has its own step
    if (document.getElementById('onbBack') || document.getElementById('satOnbBack') || document.getElementById('simBackdrop') || document.getElementById('locDlg')) return;
    locAskedThisView = true;
    locOpenDialog(tel ? { tel: 'onnow' } : null);
  }
  // The Location row: value, a hint, one button. Two uses, one look (TASK-3346): the Settings > System Location card (the button opens the
  // dialog) and the pointer row on top of the SAT Weather card (the button opens that card; it is not a setting: no data-key, never dirty).
  function locCardOn() { return !!(setData[locKey('lat')] && setData[locKey('lon')]); }   // unknown settings: no card
  function locCardMatches(q) { return !!q && locCardOn() && (t('loc.row_label').toLowerCase().indexOf(q) !== -1 || 'location'.indexOf(q) !== -1); }
  function locCard() {
    var card = document.createElement('section'); card.className = 'set-group'; card.id = 'setcard-location';
    var h = document.createElement('h3'); h.textContent = t('loc.row_label'); h.setAttribute('tabindex', '-1'); card.appendChild(h);
    card.appendChild(locRow(false));
    return card;
  }
  function satLocPointerRow() { return locRow(true); }
  function locRow(pointer) {
    var set = locIsSet(), out = !set && locOptedOut();
    var row = document.createElement('div'); row.className = 'srow loc-row';
    var lbl = document.createElement('div'); lbl.className = 'slbl';
    lbl.appendChild(document.createTextNode(t('loc.row_label')));
    var hs = document.createElement('span'); hs.className = 'shint';
    hs.textContent = pointer ? t(set ? 'sat.loc_ptr_hint_set' : out ? 'sat.loc_ptr_hint_off' : 'sat.loc_ptr_hint_unset')
      : t(set ? 'loc.row_hint_set' : out ? 'loc.row_hint_off' : 'loc.row_hint_unset');
    if (pointer || !set || rtelCardShown() || regKnown(setData)) lbl.appendChild(hs);
    row.appendChild(lbl);
    var val = document.createElement('div'); val.className = 'loc-val';
    var txt = document.createElement('span'); txt.className = 'loc-val-txt';
    txt.textContent = set ? locFmt(Number(setData[locKey('lat')].value)) + ', ' + locFmt(Number(setData[locKey('lon')].value)) : t(out ? 'loc.row_not_used' : 'loc.row_not_set');
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'loc-rowbtn';
    if (!pointer) btn.id = 'locRowBtn';   // TASK-3819: the dialog finds it again after the page was redrawn; the SAT row is a second one, without the id
    btn.textContent = pointer ? t('sat.loc_ptr_btn') : t(set ? 'loc.row_change' : 'loc.row_set');
    if (pointer) btn.setAttribute('aria-label', t('sat.loc_ptr_btn_aria'));   // the visible word 'Settings' is inside the accessible name (WCAG 2.5.3)
    btn.addEventListener('click', pointer ? satOpenLocation : locOpenDialog);
    val.appendChild(txt); val.appendChild(btn); row.appendChild(val);
    return row;
  }

  // ── TASK-997: first-time-setup onboarding wizard (design OTGW Onboarding.dc.html) ──
  // Shown ONCE on a genuinely fresh device (firmware ui_onboarded=false; existing
  // installs are migrated to onboarded so it never appears again). Welcome ->
  // Appliance -> Home Assistant -> Done; writes SATsource + mqtt*, then persists
  // ui_onboarded=true. Re-runnable from Settings > System (see renderSettings).
  var _onbShown = false;
  function maybeShowOnboarding() {
    if (_onbShown || document.getElementById('onbBack')) return;
    var ob = setData.ui_onboarded;
    if (!ob || ('' + ob.value) === 'true') return;   // already onboarded / old firmware
    _onbShown = true; startOnboarding();
  }
  function startOnboarding() {
    var st = {
      screen: 'welcome',
      appliance: (setData.satsource && ('' + setData.satsource.value) === '2') ? 'hp' : 'gas',
      mqtt: !!(setData.mqttenable && ('' + setData.mqttenable.value) === 'true'),
      discovery: true, test: 'idle',
      broker: (setData.mqttbroker && setData.mqttbroker.value) || 'homeassistant.local',
      port: (setData.mqttbrokerport && setData.mqttbrokerport.value) || '1883',
      user: (setData.mqttuser && setData.mqttuser.value) || '', pass: '',
      topic: (setData.mqtttoptopic && setData.mqtttoptopic.value) || 'otgw',
      // TASK-2937: the remote telemetry step, last, only on a board that can upload; off unless the user turns it on.
      // Robert 2026-11-21: an active choice between two equal options; nothing chosen yet (null) when never asked.
      telOn: telOffered(setData), tel: telFlag(setData, 'remotetelemetryasked') ? telFlag(setData, 'remotetelemetry') : null,
      // TASK-3227/3342: the location step, between Appliance and Home Assistant, on every run: set it, or confirm what is known
      locOn: !!(setData[locKey('lat')] && setData[locKey('lon')]), locKnown: locIsSet() || locOptedOut(), locChange: false,
      locDone: locIsSet() || locOptedOut(), locMount: null,
      // TASK-3282: the last question, opt-in: asked only while SAT is off and never set up; nothing is chosen for the user
      satOn: satOffered(setData), committing: false,
      // TASK-3835: the registration step, after remote telemetry; null = no answer yet (TASK-3955). A firmware without the keys has no step.
      regOn: regKnown(setData), reg: telFlag(setData, 'statisticsasked') ? telFlag(setData, 'statistics') : null
    };
    // The location step starts from what is stored now. Change location closes Continue until a save, so a typed place is never dropped silently.
    function locFresh() { st.locChange = false; st.locKnown = st.locDone = locIsSet() || locOptedOut(); }
    if (st.locOn) locAskedThisView = true;   // the page-load dialog does not follow the wizard at once
    var back = document.createElement('div'); back.id = 'onbBack';
    back.setAttribute('style', 'position:fixed;inset:0;z-index:200;background:var(--bg);display:flex;flex-direction:column;overflow:auto');
    document.body.appendChild(back);
    var CARD = 'background:var(--panel);border:1px solid var(--border);border-radius:16px;box-shadow:0 8px 26px rgba(0,0,0,.32);padding:28px 26px';
    var PRIM = 'background:var(--accent);border:0;color:var(--on-accent);font-weight:700;font-size:14px;border-radius:11px;padding:12px 26px;cursor:pointer;min-height:46px';
    var GHOST = 'background:none;border:1px solid var(--border);color:var(--text);font-weight:600;font-size:13.5px;border-radius:10px;padding:11px 18px;cursor:pointer;min-height:44px';
    var IN = 'width:100%;border:1px solid var(--border);background:var(--bg);color:var(--text);border-radius:8px;padding:10px 12px;font:400 13.5px inherit';
    var LBL = 'font-weight:600;font-size:11.5px;color:var(--muted);display:block;margin-bottom:5px';
    function esc(s) { return ('' + (s == null ? '' : s)).replace(/"/g, '&quot;').replace(/</g, '&lt;'); }
    function post(name, value) { return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(name === 'statistics' ? { name: name, value: value, source: 'wizard' } : telBody(name, value, 'prompt')) }); }
    function close() { if (back.parentNode) back.parentNode.removeChild(back); }
    function syncInputs() {
      var b = back.querySelector('#onbBroker'); if (b) st.broker = b.value;
      var p = back.querySelector('#onbPort'); if (p) st.port = p.value;
      var u = back.querySelector('#onbUser'); if (u) st.user = u.value;
      var pw = back.querySelector('#onbPass'); if (pw) st.pass = pw.value;
      var t = back.querySelector('#onbTopic'); if (t) st.topic = t.value;
    }
    function commit(then) {
      var kv = [['satsource', st.appliance === 'hp' ? 2 : 1], ['mqttenable', st.mqtt]];
      if (st.mqtt) {
        kv.push(['mqttbroker', st.broker], ['mqttbrokerport', parseInt(st.port, 10) || 1883], ['mqttuser', st.user], ['mqtttoptopic', st.topic]);
        if (st.pass) kv.push(['mqttpasswd', st.pass]);
      }
      if (st.telOn && !(st.tel && telNeedsLoc())) kv.push(['remotetelemetry', !!st.tel]);   // TASK-2937: also marks the question answered; TASK-3342: never on without a place
      var ownReg = st.regOn && !telAfter() && st.reg !== null;   // with telemetry on there was no choice, and no answer is not a no: then none is stored
      if (ownReg) kv.push(['statistics', st.reg]);   // TASK-3835
      kv.push(['ui_onboarded', true]);   // onboarding flag last
      // One POST at a time (never a concurrent burst) so the REST backpressure
      // gate (restAPI.ino, TASK-884) is never tripped by the settings write.
      // TASK-2937: every key is still posted in this order; then(ok) learns whether any POST failed.
      var failed = false;
      if (ownReg) regOff = !st.reg;
      var regWas = regShared(setData), regHttp = 0; st.telFailed = false; st.regErr = ''; st.regFirst = undefined;
      function fail(p) { failed = true; if (p[0] === 'remotetelemetry') st.telFailed = true; }
      kv.reduce(function (c, p) {
        return c.then(function () {
          if (p[0] !== 'remotetelemetry' || !p[1]) return post(p[0], p[1]);
          return telOnFirst(function () { return post(p[0], true).then(function (r) { if (r && r.ok === false) throw { http: r.status }; telAccepted(true); return r; }); })
            .then(function (r) { st.regFirst = r.reg; }, function (e) { st.regFirst = e.reg; throw e; });
        }).then(function (r) { if (r && r.ok === false) { if (p[0] === 'statistics') regHttp = r.status; fail(p); } else if (p[0] === 'remotetelemetry') telAccepted(p[1]); },
                                                                     function () { if (p[0] !== 'statistics') fail(p); });   // a lost answer about registration: the read back below decides
      }, Promise.resolve()).then(function () {
        // The wizard goes on at once. The report waits until the gateway has really stored the choice; a choice that was not stored shows on the Done screen.
        if (ownReg) {
          if (regHttp) st.regErr = t('settings.save_failed');
          (regHttp ? regRefused(regHttp) : regStored(st.reg, 'wizard')).catch(function (e) {
            st.regErr = regOffText(e, regWas, st.reg, true) || t('settings.save_failed');
            var v = document.getElementById('onbRegVal'); if (v) v.textContent = st.regErr;
          });
        }
        then(!failed);
      });
    }
    // The questions after Home Assistant, in this order; each step is there only when it applies to this gateway.
    function nextOf(from) {
      var order = [['telemetry', st.telOn], ['registration', st.regOn], ['sat', st.satOn]], i = from === 'mqtt' ? 0 : from === 'telemetry' ? 1 : 2;
      for (; i < order.length; i++) if (order[i][1]) return order[i][0];
      return '';
    }
    function testConn() {
      if (st.test === 'testing') return; syncInputs(); st.test = 'testing'; render();
      var kv = [['mqttenable', true], ['mqttbroker', st.broker], ['mqttbrokerport', parseInt(st.port, 10) || 1883], ['mqttuser', st.user]];
      if (st.pass) kv.push(['mqttpasswd', st.pass]);
      // Land the credentials one at a time (never a burst) before polling for the connection.
      kv.reduce(function (c, p) { return c.then(function () { return post(p[0], p[1]); }); }, Promise.resolve()).then(function () {
        var tries = 0;
        (function poll() {
          fetch(APIGW + 'v2/device/info').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
            var c = j && j.device && j.device.mqttconnected;
            if (c === true || c === 'true') { st.test = 'ok'; render(); }
            else if (++tries < 6) setTimeout(poll, 1300); else { st.test = 'fail'; render(); }
          }).catch(function () { if (++tries < 6) setTimeout(poll, 1300); else { st.test = 'fail'; render(); } });
        })();
      });
    }
    function choiceCard(kind, title, desc) {
      var sel = st.appliance === kind;
      return '<button data-act="pick-' + kind + '" style="flex:1;min-width:210px;text-align:left;border-radius:12px;padding:16px;cursor:pointer;font-family:inherit;' +
        (sel ? 'background:color-mix(in srgb,var(--accent) 12%,var(--panel));border:2px solid var(--accent)' : 'background:var(--bg);border:1.5px solid var(--border)') + '">' +
        '<div style="display:flex;align-items:center;gap:9px"><span style="width:16px;height:16px;border-radius:50%;box-sizing:border-box;flex:0 0 auto;' +
        (sel ? 'border:5px solid var(--accent)' : 'border:1.5px solid var(--muted)') + '"></span><span style="font-weight:700;font-size:15px;color:var(--text)">' + title + '</span></div>' +
        '<p style="font:400 11.5px/1.5 inherit;color:var(--muted);margin:9px 0 0">' + desc + '</p></button>';
    }
    // TASK-2937 (Robert 2026-11-21, DM 1573608896529047634): Yes and No look the same: the card of choiceCard(), the same
    // radio mark on the chosen one, nothing faded, No first as in the header question.
    function telCard(act, sel, label) {
      return '<button data-act="' + act + '" role="radio" aria-checked="' + sel + '" style="flex:1 1 140px;text-align:left;border-radius:12px;padding:14px 16px;cursor:pointer;font-family:inherit;' +
        (sel ? 'background:color-mix(in srgb,var(--accent) 12%,var(--panel));border:2px solid var(--accent)' : 'background:var(--bg);border:1.5px solid var(--border)') + '">' +
        '<span style="display:flex;align-items:center;gap:9px"><span aria-hidden="true" style="width:16px;height:16px;border-radius:50%;box-sizing:border-box;flex:0 0 auto;' +
        (sel ? 'border:5px solid var(--accent)' : 'border:1.5px solid var(--muted)') + '"></span><span style="font-weight:700;font-size:14px;color:var(--text)">' + label + '</span></span></button>';
    }
    function toggle(on, act) {
      return '<button data-act="' + act + '" aria-label="' + satH('sat.setup_toggle') + '" style="width:44px;height:24px;border-radius:12px;position:relative;flex:0 0 auto;cursor:pointer;border:0;padding:0;background:' + (on ? 'var(--accent)' : 'var(--border)') + '">' +
        '<span style="position:absolute;top:2px;width:20px;height:20px;background:#fff;border-radius:50%;left:' + (on ? '22px' : '2px') + '"></span></button>';
    }
    // ADR-429: is telemetry on after this wizard? Then the registration is not a choice, and it goes before telemetry.
    function telAfter() { return st.telOn ? (st.tel && telNeedsLoc() ? telOnNow() : !!st.tel) : telOnNow(); }
    function regDoneText() {
      if (st.regErr) return st.regErr;
      if (!telAfter()) return t(st.reg ? 'rtel.state_on' : 'rtel.state_off');
      return st.telFailed ? t(regOwn(setData) ? 'rtel.state_on' : st.regFirst ? 'reg.tel_failed' : 'rtel.state_off') : t(st.regFirst === false ? 'reg.st_wait' : 'rtel.state_on');
    }
    function render(keepLoc) {
      syncInputs();   // TASK-3830: keep what was typed when a late answer or a late language pack rebuilds the step
      var ae = document.activeElement, keepSel = (ae && back.contains(ae)) ? (ae.id ? '#' + ae.id : (ae.getAttribute('data-act') ? '[data-act="' + ae.getAttribute('data-act') + '"]' : '')) : '';
      var h = '';
      h += '<div style="display:flex;align-items:center;gap:11px;padding:12px 18px;background:var(--panel);border-bottom:1px solid var(--border)">' +
        '<span style="font-weight:700;font-size:15px;color:var(--text)">OTGW firmware</span>' +
        '<span style="font-weight:600;font-size:10px;color:var(--muted);letter-spacing:.06em;text-transform:uppercase">' + satH('sat.setup_header') + '</span></div>';
      h += '<div style="flex:1;display:flex;align-items:flex-start;justify-content:center;padding:44px 18px 60px"><div style="width:100%;max-width:560px">';
      if (st.screen === 'appliance' || st.screen === 'location' || st.screen === 'mqtt' || st.screen === 'telemetry' || st.screen === 'registration' || st.screen === 'sat') {
        var isM = st.screen === 'mqtt', isT = st.screen === 'telemetry', isL = st.screen === 'location', isS = st.screen === 'sat', isR = st.screen === 'registration', lo = st.locOn ? 1 : 0, te = st.telOn ? 1 : 0, re = st.regOn ? 1 : 0;
        var stepN = isS ? 3 + lo + te + re : isR ? 3 + lo + te : isT ? 3 + lo : isM ? 2 + lo : isL ? 2 : 1, stepTot = 2 + lo + te + re + (st.satOn ? 1 : 0);
        h += '<div style="margin:0 0 20px"><div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px">' +
          '<span style="font-weight:700;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)">' + satH('sat.step_of', { n: stepN, total: stepTot }) + '</span>' +
          '<span style="font-weight:600;font-size:12px;color:var(--text)">' + (isS ? esc(t('onbsat.step')) : isR ? esc(t('reg.step')) : isT ? esc(t('rtel.step')) : isM ? 'Home Assistant' : isL ? esc(t('loc.row_label')) : satH('sat.setup_appliance')) + '</span></div>' +
          '<div style="height:5px;border-radius:3px;background:var(--border);overflow:hidden"><span style="display:block;height:100%;border-radius:3px;background:var(--accent);width:' + Math.round(stepN * 100 / stepTot) + '%"></span></div></div>';
      }
      if (st.screen === 'welcome') {
        h += '<div style="' + CARD + ';text-align:center">' +
          '<div style="width:54px;height:54px;border-radius:50%;background:color-mix(in srgb,var(--status-ok) 18%,transparent);display:flex;align-items:center;justify-content:center;margin:0 auto 18px"><span style="width:16px;height:16px;border-radius:50%;background:var(--status-ok);box-shadow:0 0 10px var(--status-ok)"></span></div>' +
          '<h1 style="font-weight:700;font-size:25px;color:var(--text);margin:0 0 8px">' + satH('sat.setup_welcome_title') + '</h1>' +
          '<p style="font:400 13px/1.65 inherit;color:var(--muted);margin:0 auto 24px;max-width:400px">' + satH('sat.setup_welcome_body') + '</p>' +
          '<button data-act="begin" style="' + PRIM + ';font-size:15px;padding:13px 30px">' + satH('sat.get_started') + '</button></div>';
      } else if (st.screen === 'appliance') {
        h += '<div style="' + CARD + '"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.setup_appliance_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.setup_appliance_desc') + '</p>' +
          '<div style="display:flex;gap:12px;flex-wrap:wrap">' + choiceCard('gas', satH('sat.setup_gas_title'), satH('sat.setup_gas_desc')) + choiceCard('hp', satH('sat.heat_pump'), satH('sat.setup_hp_desc')) + '</div>' +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:24px"><button data-act="back-welcome" style="' + GHOST + '">' + satH('sat.back') + '</button>' +
          '<button data-act="to-mqtt" style="margin-left:auto;' + PRIM + '">' + satH('sat.continue') + '</button></div></div>';
      } else if (st.screen === 'location') {   // TASK-3227: the shared location body is mounted into #onbLocHost after the page is built
        var confirm = st.locKnown && !st.locChange, known = locIsSet();
        h += '<div style="' + CARD + '"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + esc(t(confirm && known ? 'loc.step_known_title' : 'loc.title')) + '</h1>' +
          (confirm ? '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:10px 0 0">' + esc(known
              ? t('loc.step_known_body', { lat: locFmt(Number(setData[locKey('lat')].value)), lon: locFmt(Number(setData[locKey('lon')].value)) }) : t('loc.row_hint_off')) + '</p>' +
            '<div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px"><button data-act="loc-keep" style="' + GHOST + ';flex:1 1 140px">' + esc(t(known ? 'loc.step_keep' : 'sat.continue')) + '</button>' +
            '<button data-act="loc-change" style="' + GHOST + ';flex:1 1 140px">' + esc(t('loc.step_change')) + '</button></div>'
          : '<div id="onbLocHost" class="loc-in loc-wiz"></div>') +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-act="back-appliance" style="' + GHOST + '">' + satH('sat.back') + '</button>' +
          (confirm ? '' : '<button data-act="loc-next"' + (st.locDone ? '' : ' disabled') + ' style="margin-left:auto;' + PRIM + (st.locDone ? '' : ';opacity:.5;cursor:not-allowed') + '">' + satH('sat.continue') + '</button>') + '</div></div>';
      } else if (st.screen === 'mqtt') {
        h += '<div style="' + CARD + '"><div style="display:flex;align-items:flex-start;gap:12px"><div style="flex:1">' +
          '<h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.setup_mqtt_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0">' + satH('sat.setup_mqtt_desc') + '</p></div>' +
          toggle(st.mqtt, 'toggle-mqtt') + '</div>';
        if (st.mqtt) {
          h += '<div style="margin-top:18px;display:flex;flex-direction:column;gap:12px">' +
            '<div style="display:flex;gap:12px"><div style="flex:1"><label style="' + LBL + '">' + satH('sat.setup_broker') + '</label><input id="onbBroker" value="' + esc(st.broker) + '" style="' + IN + '"></div>' +
            '<div style="width:116px"><label style="' + LBL + '">' + satH('sat.setup_port') + '</label><input id="onbPort" value="' + esc(st.port) + '" style="' + IN + '"></div></div>' +
            '<div style="display:flex;gap:12px"><div style="flex:1"><label style="' + LBL + '">' + satH('sat.setup_username') + '</label><input id="onbUser" value="' + esc(st.user) + '" style="' + IN + '"></div>' +
            '<div style="flex:1"><label style="' + LBL + '">' + satH('sat.setup_password') + '</label><input id="onbPass" type="password" placeholder="' + satH('sat.setup_unchanged') + '" style="' + IN + '"></div></div>' +
            '<div style="flex:1"><label style="' + LBL + '">' + satH('sat.setup_top_topic') + '</label><input id="onbTopic" value="' + esc(st.topic) + '" style="' + IN + '"></div>' +
            '<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;min-height:40px">' +
            '<button data-act="test" style="background:none;color:var(--accent);font-weight:600;font-size:12.5px;border-radius:9px;padding:9px 15px;min-height:40px;border:1px solid var(--accent);cursor:pointer">' + (st.test === 'testing' ? satH('sat.setup_testing') : (st.test === 'ok' || st.test === 'fail') ? satH('sat.setup_test_again') : satH('sat.setup_test_conn')) + '</button>' +
            (st.test === 'testing' ? '<span style="font:500 12px inherit;color:var(--muted)">' + satH('sat.setup_testing_conn') + '</span>' : '') +
            (st.test === 'ok' ? '<span style="font-weight:600;font-size:12px;color:var(--status-ok-text)">✓ ' + satH('sat.setup_connected') + '</span>' : '') +
            (st.test === 'fail' ? '<span style="font-weight:600;font-size:12px;color:var(--status-warn-text)">' + satH('sat.setup_no_response') + '</span>' : '') +
            '</div></div>';
        }
        h += '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-act="back-appliance" style="' + GHOST + '">' + satH('sat.back') + '</button>' +
          '<button data-act="finish" style="margin-left:auto;' + PRIM + '">' + (nextOf('mqtt') ? satH('sat.continue') : st.mqtt ? satH('sat.setup_finish') : satH('sat.setup_skip_finish')) + '</button></div></div>';
      } else if (st.screen === 'telemetry') {   // TASK-2937: the approved text; No and Yes look the same, none preselected
        h += '<div style="' + CARD + '"><div style="display:flex;align-items:flex-start;gap:12px"><div style="flex:1">' +
          '<h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + esc(t('rtel.title')) + '</h1>' +
          '</div></div>' +
          telParas().map(function (pp) { return '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:10px 0 0">' + (pp[0] ? '<strong style="color:var(--text)">' + esc(pp[0]) + '</strong> ' : '') + esc(pp[1]) + '</p>'; }).join('') +
          '<p id="telRegLine" style="font:400 12.5px/1.55 inherit;color:var(--text);margin:12px 0 0">' + esc(t('rtel.registers')) + '</p>' +
          '<div role="radiogroup" aria-label="' + esc(t('rtel.toggle')) + '" style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px">' +
          telCard('tel-no', st.tel === false, esc(t('rtel.no'))) + telCard('tel-yes', st.tel === true, esc(t('rtel.yes'))) + '</div>' +
          (telNeedsLoc() ? '<p style="font:400 12px/1.5 inherit;color:var(--muted);margin:8px 0 0">' + esc(t(st.telNeedLoc ? 'rtel.loc_needed' : 'rtel.loc_hint')) + '</p>' : '') +
          (st.tel === null ? '<p id="telChooseHint" style="font:400 12px/1.5 inherit;color:var(--muted);margin:8px 0 0">' + esc(t('rtel.choose_hint')) + '</p>' : '') +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-act="back-mqtt" style="' + GHOST + '">' + satH('sat.back') + '</button>' +
          '<button data-act="finish-tel"' + (st.tel === null ? ' disabled aria-describedby="telChooseHint"' : '') + ' style="margin-left:auto;' + PRIM + (st.tel === null ? ';opacity:.45;cursor:not-allowed' : '') + '">' + (nextOf('telemetry') ? satH('sat.continue') : satH('sat.setup_finish')) + '</button></div></div>';
      } else if (st.screen === 'registration') {   // TASK-3955 (Robert 2026-12-30, option 2): the two buttons of the header card; a press is the answer and goes on
        var regLock = telAfter();   // remote telemetry was answered with Yes: nothing to choose (ADR-429)
        h += '<div role="group" class="onb-reg" aria-labelledby="onbRegTitle" style="' + CARD + '"><h1 id="onbRegTitle" style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + esc(t('reg.title')) + '</h1>' + regBodyHtml(regLock ? 'reg.intro_finish' : 'reg.intro_agree') +
          (regLock ? '<div class="reg-body"><p class="reg-until">' + esc(t('reg.locked')) + '</p></div>' : regButtonsHtml(st.reg)) +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:18px"><button data-act="back-reg" style="' + GHOST + '">' + satH('sat.back') + '</button>' +
          (regLock ? '<button data-act="finish-reg" style="margin-left:auto;' + PRIM + '">' + satH(nextOf('registration') ? 'sat.continue' : 'sat.setup_finish') + '</button>' : '') + '</div></div>';
      } else if (st.screen === 'sat') {   // TASK-3282 (Robert 2026-12-05: SAT is opt-in): neutral text, two equal buttons, focus on No, Escape is No
        h += '<div role="group" aria-labelledby="onbSatTitle" style="' + CARD + '"><h1 id="onbSatTitle" style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + esc(t('onbsat.title')) + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:10px 0 0">' + esc(t('onbsat.body')) + '</p>' +
          '<div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px"><button data-act="sat-no" style="' + GHOST + ';flex:1 1 140px">' + esc(t('onbsat.no')) + '</button>' +
          '<button data-act="sat-yes" style="' + GHOST + ';flex:1 1 140px">' + esc(t('onbsat.yes')) + '</button></div>' +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-act="back-sat" style="' + GHOST + '">' + satH('sat.back') + '</button></div></div>';
      } else if (st.screen === 'done') {
        h += '<div style="' + CARD + ';text-align:center">' +
          '<div style="width:54px;height:54px;border-radius:50%;background:var(--accent);display:flex;align-items:center;justify-content:center;margin:0 auto 18px;font-weight:700;font-size:24px;color:var(--on-accent)">✓</div>' +
          '<h1 style="font-weight:700;font-size:24px;color:var(--text);margin:0 0 6px">' + satH('sat.setup_done_title') + '</h1>' +
          '<p style="font:400 13px/1.6 inherit;color:var(--muted);margin:0 auto 20px;max-width:400px">' + satH('sat.setup_done_body') + '</p>' +
          '<div style="text-align:left;background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:6px 16px;margin:0 0 20px">' +
          '<div style="display:flex;align-items:center;padding:11px 0;border-bottom:1px solid var(--border)"><span style="font:500 12.5px inherit;color:var(--muted)">' + satH('sat.setup_appliance') + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + (st.appliance === 'hp' ? satH('sat.heat_pump') : satH('sat.setup_gas_title')) + '</span></div>' +
          '<div style="display:flex;align-items:center;padding:11px 0' + (st.telOn || st.regOn ? ';border-bottom:1px solid var(--border)' : '') + '"><span style="font:500 12.5px inherit;color:var(--muted)">' + satH('sat.setup_integration') + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + (st.mqtt ? satH('sat.setup_integration_ha', { broker: st.broker }) : satH('sat.setup_standalone')) + '</span></div>' +
          (st.telOn ? '<div style="display:flex;align-items:center;padding:11px 0' + (st.regOn ? ';border-bottom:1px solid var(--border)' : '') + '"><span style="font:500 12.5px inherit;color:var(--muted)">' + esc(t('rtel.step')) + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + esc(t(st.telFailed ? 'settings.save_failed' : (st.tel && telNeedsLoc() ? telOnNow() : st.tel) ? 'rtel.yes' : 'rtel.no')) + '</span></div>' : '') +
          (st.regOn ? '<div style="display:flex;align-items:center;padding:11px 0"><span style="font:500 12.5px inherit;color:var(--muted)">' + esc(t('reg.step')) + '</span><span id="onbRegVal" role="status" style="margin-left:auto;padding-left:12px;text-align:right;font-weight:600;font-size:12.5px;color:var(--text)">' + esc(regDoneText()) + '</span></div>' : '') + '</div>' +
          (st.saveFailed ? '<p role="alert" style="font:600 12.5px/1.5 inherit;color:var(--zone-alert);margin:0 0 14px">' + esc(t('settings.save_failed')) + '</p>' : '') +
          '<button data-act="go" style="' + PRIM + ';font-size:15px;padding:13px 30px">' + satH('sat.setup_go_dashboard') + '</button></div>';
      }
      h += '</div></div>';
            var keepHost = null;   // a language pack that arrives late rebuilds the text around the location view and keeps its state and its lookup
      if (keepLoc && st.locMount && st.screen === 'location') { keepHost = back.querySelector('#onbLocHost'); if (keepHost && keepHost.parentNode) keepHost.parentNode.removeChild(keepHost); }
      if (st.locMount && !keepHost) { st.locMount.destroy(); st.locMount = null; }
      back.innerHTML = h;
      if (st.screen === 'sat') { var fb = back.querySelector('[data-act="sat-no"]'); if (fb && fb.focus) fb.focus(); }   // Enter means No
      var lh = back.querySelector('#onbLocHost');
      if (keepHost && lh) { lh.parentNode.replaceChild(keepHost, lh); st.locMount.rerender(); }
            else if (lh) st.locMount = locMount(lh, {
              embedded: true,
              onSaved: function () { st.locDone = true; var nb = back.querySelector('[data-act="loc-next"]'); if (nb) { nb.disabled = false; nb.style.opacity = ''; nb.style.cursor = ''; if (!document.activeElement || document.activeElement === document.body) nb.focus(); } },   // TASK-3819: the saved view has no control of its own
              onOptOut: function () { st.locDone = true; if (st.tel) { st.tel = null; st.telNeedLoc = true; } st.screen = 'mqtt'; render(); },   // a Yes given for the old place is withdrawn
              onLater: function () { st.screen = 'mqtt'; render(); }
            });
            // TASK-3830: render() replaces the page, so the focus goes back to the control that was pressed, else to the heading of this step (the SAT step keeps No, above)
            if (st.screen !== 'sat') {
              var kf = keepSel ? back.querySelector(keepSel) : null;
              if (!kf) { kf = back.querySelector('h1'); if (kf && !kf.hasAttribute('tabindex')) kf.setAttribute('tabindex', '-1'); }
              if (kf && kf.focus) kf.focus();
            }
    }
    function focusOn(sel) { var f = back.querySelector(sel); if (f && f.focus) f.focus(); }   // render() replaces the page and drops the focus
    back.addEventListener('click', function (ev) {
      var t = ev.target.closest && ev.target.closest('[data-act]'); if (!t) return;
      var a = t.getAttribute('data-act');
      if (a === 'begin') { st.screen = 'appliance'; render(); }
      else if (a === 'pick-gas') { st.appliance = 'gas'; render(); }
      else if (a === 'pick-hp') { st.appliance = 'hp'; render(); }
      else if (a === 'back-welcome') { st.screen = 'welcome'; render(); }
      else if (a === 'to-mqtt') { st.screen = st.locOn ? 'location' : 'mqtt'; render(); }
      else if (a === 'loc-next') { if (st.locDone) { st.screen = 'mqtt'; render(); } }
      else if (a === 'loc-keep') { st.screen = 'mqtt'; render(); focusOn('[data-act="toggle-mqtt"]'); }
      else if (a === 'loc-change') { st.locChange = true; st.locDone = false; render(); focusOn('#locQ'); }
      else if (a === 'back-appliance') { syncInputs(); locFresh(); st.screen = (st.screen === 'mqtt' && st.locOn) ? 'location' : 'appliance'; render(); }
      else if (a === 'toggle-mqtt') { syncInputs(); st.mqtt = !st.mqtt; st.test = 'idle'; render(); }
      else if (a === 'test') { testConn(); }
      else if (a === 'finish') { syncInputs(); if (nextOf('mqtt')) { st.screen = nextOf('mqtt'); render(); } else commit(function () { st.screen = 'done'; render(); }); }
      else if (a === 'tel-yes' || a === 'tel-no') {           // TASK-2937: an active choice (Robert 2026-11-21)
        var choose = function (v) {
          st.tel = v; render(); focusOn('[data-act="' + (v ? 'tel-yes' : 'tel-no') + '"]');
        };
        var stays = function () { st.telNeedLoc = false; choose(true); };
        // already on (ADR-336): it keeps running without a location, so the dialog says that and Yes stands either way
        if (a === 'tel-yes' && telOnNow() && telNeedsLoc()) locOpenDialog({ tel: 'onnow', onSaved: stays, onNotNow: stays });
        else if (a === 'tel-yes') locGate(function () { choose(true); }, function () { st.tel = null; st.telNeedLoc = true; render(); focusOn('[data-act="tel-yes"]'); });
        else choose(false);
      }
      else if (a === 'back-mqtt') { st.screen = 'mqtt'; render(); }
      else if (a === 'finish-tel') { if (st.tel === null) return; if (nextOf('telemetry')) { st.screen = nextOf('telemetry'); render(); return; } if (st.committing) return; st.committing = true; commit(function (ok) { st.committing = false; st.saveFailed = !ok; st.screen = 'done'; render(); }); }
      else if (a === 'back-reg') { st.screen = st.telOn ? 'telemetry' : 'mqtt'; render(); }
      else if (a === 'finish-reg' || a === 'reg-yes' || a === 'reg-no') {
        if (st.committing) return;
        if (a !== 'finish-reg') st.reg = a === 'reg-yes';
        if (st.satOn) { st.screen = 'sat'; render(); return; }
        st.committing = true;
        commit(function (ok) { st.committing = false; st.saveFailed = !ok; st.screen = 'done'; render(); });
      }
      else if (a === 'back-sat') { st.screen = st.regOn ? 'registration' : st.telOn ? 'telemetry' : 'mqtt'; render(); }
      else if (a === 'sat-no') { satAnswer(false); }
      else if (a === 'sat-yes') { satAnswer(true); }
      // TASK-1318: the keys this wizard just saved win over older unsaved edits of them.
      else if (a === 'go') { ['satsource', 'mqttenable', 'mqttbroker', 'mqttbrokerport', 'mqttuser', 'mqtttoptopic', 'mqttpasswd', 'remotetelemetry', 'statistics', 'ui_onboarded'].forEach(function (k) { delete setDirty[k]; }); close(); fetchSettings(); showPage('home'); }
    });
    // TASK-3282: the answer to the SAT question. No finishes the wizard as before and writes nothing for SAT. Yes saves the first-run answers, closes this wizard and
    // starts the SAT setup wizard; satenabled is written only by that wizard's own Finish, so cancelling it leaves SAT off.
    function satAnswer(yes) {
      if (st.committing) return; st.committing = true;
      commit(function (ok) {
        st.committing = false; st.saveFailed = !ok;
        if (!(yes && ok)) { st.screen = 'done'; render(); return; }
        ['satsource', 'mqttenable', 'mqttbroker', 'mqttbrokerport', 'mqttuser', 'mqtttoptopic', 'mqttpasswd', 'remotetelemetry', 'statistics', 'ui_onboarded'].forEach(function (k) { delete setDirty[k]; });
        if (setData.satsource) setData.satsource.value = st.appliance === 'hp' ? 2 : 1;   // the SAT wizard preselects its system from what was just saved
        if (setData.ui_onboarded) setData.ui_onboarded.value = true;
        close(); showPage('home'); fetchSettings(); startSatOnboarding('enable');
      });
    }
    back.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && st.screen === 'sat') { ev.preventDefault(); satAnswer(false); } });
    render();
    onbRerenderFn = function () { if (!back.parentNode) { onbRerenderFn = null; return; } syncInputs(); render(true); };
  }

  // ── TASK-1012: SAT onboarding wizard (design "SAT Onboarding.dc.html") ──
  // Fires when a not-yet-onboarded SAT is enabled (Settings save OR SAT-page toggle,
  // both intercepted so SAT is NOT enabled until Finish), and once for existing SAT
  // users on their first SAT-page visit (migrate). Six screens: Welcome, Heating
  // system, Manufacturer, Tuning, Sources-health (read-only), Done. Writes only
  // existing keys + sat_onboarded. Second instance of the startOnboarding engine.
  var _satOnbShown = false;
  // System choice -> satsystem value. The wizard never presets the heating-curve slope:
  // a stored satcoefficient stays, a fresh unit has the firmware default 2.0 (Sergeant D,
  // entry 24; TASK-1347). Only the Manual tuning choice writes the slope the user set.
  var SAT_SYS = { radiators: { sys: '1' }, underfloor: { sys: '2' }, hp: { sys: '0' } };
  function satOnbNeeded() {
    var ob = setData.sat_onboarded;
    return !(ob && ('' + ob.value) === 'true');   // falsy / absent (old firmware) => needed
  }
  // reason: 'enable' (just switched on) | 'migrate' (existing user, SAT-page visit) | 'rerun' (manual)
  function maybeShowSatOnboarding(reason) {
    if (_satOnbShown || document.getElementById('satOnbBack')) return;
    if (reason !== 'rerun' && !satOnbNeeded()) return;
    startSatOnboarding(reason);
  }
  function startSatOnboarding(reason) {
    if (document.getElementById('satOnbBack')) return;
    _satOnbShown = true;
    var migrate = (reason === 'migrate');
    var curSys = setData.satsystem ? ('' + setData.satsystem.value) : '0';
    var curSrc = setData.satsource ? ('' + setData.satsource.value) : '1';
    var st = {
      screen: (reason === 'enable') ? 'beta' : 'welcome',   // TASK-1507: enabling SAT starts with the beta notice
      system: curSys === '1' ? 'radiators' : curSys === '2' ? 'underfloor' : (curSrc === '2' ? 'hp' : 'radiators'),
      mfr: setData.satmanufacturer ? ('' + setData.satmanufacturer.value) : '0',
      tuning: 'auto',
      slope: (setData.satcoefficient && setData.satcoefficient.value != null && !isNaN(parseFloat(setData.satcoefficient.value))) ? parseFloat(setData.satcoefficient.value) : 2.0,   // current stored slope (TASK-1347)
      finishing: false
    };
    // TASK-3730: the boiler power step starts from the stored settings; sat/status adds what the boiler reports
    st.pmax = st.pmin = ''; st.pmaxUnk = st.pminUnk = true; st.stored = null; st.touched = {}; st.pwrStatus = null; st.done = null;
    if (setData.satboilercapacity && setData.satboilerminpower) {
      var pre = satOnbBoilerPrefill({ boiler_capacity: setData.satboilercapacity.value, boiler_min_power: setData.satboilerminpower.value });
      for (var pk in pre) st[pk] = pre[pk];
    }

    var back = document.createElement('div'); back.id = 'satOnbBack';
    back.setAttribute('style', 'position:fixed;inset:0;z-index:200;background:var(--bg);display:flex;flex-direction:column;overflow:auto');
    document.body.appendChild(back);

    var CARD = 'background:var(--panel);border:1px solid var(--border);border-radius:16px;box-shadow:0 8px 26px rgba(0,0,0,.32)';
    var PRIM = 'margin-left:auto;background:var(--accent);border:0;color:var(--on-accent);font-weight:700;font-size:13.5px;border-radius:10px;padding:11px 24px;cursor:pointer;min-height:44px';
    var GHOST = 'background:none;border:1px solid var(--border);color:var(--text);font-weight:600;font-size:13.5px;border-radius:10px;padding:11px 18px;cursor:pointer;min-height:44px';
    var MONO = 'font-family:ui-monospace,SFMono-Regular,Menlo,monospace';
    function esc(s) { return ('' + (s == null ? '' : s)).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }
    // Reject on non-ok so a 503 (ADR-147 heap-gate under the finish burst), 401/403
    // or reboot does NOT masquerade as success (mirrors the saveSettings r.ok audit fix).
    function post(name, value) {
      return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name, value: value }) })
        .then(function (r) { if (!r.ok) throw new Error('POST ' + name + ' -> ' + r.status); return r; });
    }
    function close() {
      if (back.parentNode) back.parentNode.removeChild(back);
      // TASK-3607: a wizard started from the SAT Settings button hands focus back to it
      if (reason === 'rerun') { var rb2 = document.getElementById('satRerunSetup'); if (rb2 && rb2.offsetParent !== null) rb2.focus(); }
    }
    function dismiss() { if (migrate) { post('sat_onboarded', true).then(function () { }, function () { }); } close(); }
    function slopePct(v) { return Math.round(((v - 0.1) / (5.0 - 0.1)) * 100); }   // TASK-1359: slider 0.1-5.0, the setting's range
    function syncInputs() {
      var mf = back.querySelector('#satOnbMfr'); if (mf) st.mfr = mf.value;
      var sl = back.querySelector('#satOnbSlope'); if (sl) st.slope = parseFloat(sl.value);
    }
    function optCard(sel) {
      return 'display:flex;align-items:center;gap:13px;width:100%;text-align:left;border-radius:12px;padding:14px 15px;cursor:pointer;font-family:inherit;' +
        (sel ? 'background:color-mix(in srgb,var(--accent) 12%,var(--panel));border:2px solid var(--accent)' : 'background:var(--bg);border:1.5px solid var(--border)');
    }
    function dot(sel) { return 'width:18px;height:18px;border-radius:50%;box-sizing:border-box;flex:0 0 auto;' + (sel ? 'border:5px solid var(--accent)' : 'border:1.5px solid var(--muted)'); }
    function recBadge() { return '<span style="font-weight:600;font-size:9.5px;letter-spacing:.05em;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 8px">' + satH('sat.onb_recommended') + '</span>'; }

    // Written at Finish: satsystem + satmanufacturer + satcoefficient (Manual only) +
    // satenabled + sat_onboarded. Heat pump also writes satsource=2.
    function commit(then) {
      var m = SAT_SYS[st.system] || SAT_SYS.radiators;
      // Land the settings ONE AT A TIME (never a concurrent burst). The REST
      // backpressure gate (restAPI.ino, TASK-884) caps concurrent /api requests
      // at 4 and tightens toward 1 under heap pressure, so firing all 6-7 writes
      // via Promise.all made the excess 503 and the commit fail ("SAT was not
      // enabled") -- often dropping satenabled itself, leaving a partial write.
      // Sequential keeps exactly one POST in flight, so the gate is never tripped
      // and the write order is guaranteed.
      var kv = [['satsystem', m.sys], ['satmanufacturer', st.mfr]];
      if (st.tuning === 'manual') kv.push(['satcoefficient', '' + st.slope]);   // Automatic keeps the stored slope (TASK-1347)
      if (st.system === 'hp') kv.push(['satsource', 2]);
      kv = kv.concat(satOnbBoilerWrites(st));   // TASK-3730: before satenabled
      kv.push(['satenabled', true]);       // SAT enabled ONLY here, after the tuning writes land
      kv.push(['sat_onboarded', true]);    // onboarding flag last, once everything else persisted
      // then(true)=all persisted, then(false)=a POST failed (any reject aborts the chain,
      // so a failed write must NOT advance to the "SAT is now controlling your boiler" screen).
      kv.reduce(function (c, p) { return c.then(function () { return post(p[0], p[1]); }).then(function () {
        var w = { satboilercapacity: 'max', satboilerminpower: 'min' }[p[0]];
        if (w) (st.stored = st.stored || {})[w] = Number(p[1]);   // TASK-3730: a second Finish writes only what is still different
      }); }, Promise.resolve())
        .then(function () { then(true); }, function () { then(false); });
    }

    var health = null, healthErr = false;
    function loadHealth() {
      health = null; healthErr = false;
      // One request at a time -- fetch /health, then /sat/status only after it
      // resolves. No concurrent burst (see the REST backpressure gate, TASK-884).
      fetchWithRetry(APIGW + 'v2/health', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
        .then(function (h0) {
          return fetchWithRetry(APIGW + 'v2/sat/status', undefined, satLowHeap ? 1 : 2).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
            .then(function (s0) { return [h0, s0]; });
        }).then(function (res) {
        var h = (res[0] && res[0].health) || res[0] || {}, s = res[1] || {};
        takeBoilerStatus(res[1]);   // TASK-3783: the last answer before Finish says which values the boiler reports
        health = {
          ot: !!h.otgwconnected,
          otAge: (typeof h.boiler_age_s === 'number' && h.boiler_age_s >= 0) ? h.boiler_age_s : null,
          mqtt: !!h.mqttconnected,
          room: (s.room_temp == null) ? null : s.room_temp,
          outside: (s.outside_temp == null) ? null : s.outside_temp,
          // TASK-1741: a request that failed (a busy 503) says nothing about the source, so its
          // rows show 'Unknown' in grey, not a false 'Offline' or 'Not connected' warning.
          hUnk: !res[0], sUnk: !res[1]
        };
        if (back.querySelector('#satOnbHealth')) render();
      }).catch(function () { healthErr = true; if (back.querySelector('#satOnbHealth')) render(); });
    }
    function healthRow(label, ok, valHtml, last) {
      // ok === null: unknown (TASK-1741), grey; otherwise theme-aware (--ok/--warn are not defined)
      var c = (ok === null) ? 'var(--muted)' : ok ? 'var(--zone-ok)' : 'var(--zone-warn)';
      if (ok === null) valHtml = satH('sat.onb_unknown');
      return '<div style="display:flex;align-items:center;gap:12px;padding:13px 0;' + (last ? '' : 'border-bottom:1px solid var(--border)') + '">' +
        '<span style="width:9px;height:9px;border-radius:50%;flex:0 0 auto;background:' + c + ';box-shadow:0 0 7px ' + c + '"></span>' +
        '<span style="font-weight:600;font-size:13px;color:var(--text)">' + label + '</span>' +
        '<span style="margin-left:auto;font-size:11.5px;color:' + c + '">' + valHtml + '</span></div>';
    }

    // TASK-3730: step 3, the boiler's maximum and minimum heat output.
    function boilerField(which, label, val, unk) {
      var rep = satPwrReported(which, st.pwrStatus), note = rep > 0 ? satH('sat.onb_boiler_reports') : unk ? satH('sat.onb_boiler_' + which + '_auto') : '';
      return '<div style="margin-bottom:14px"><label for="satOnbP' + which + '" style="font-weight:600;font-size:12px;color:var(--text);display:block;margin-bottom:6px">' + label + '</label>' +
        '<input id="satOnbP' + which + '" type="text" inputmode="decimal" autocomplete="off" value="' + esc(rep > 0 ? rep.toFixed(1) : unk ? '' : val) + '"' + (rep > 0 ? ' readonly' : unk ? ' disabled' : '') +
        ' style="width:100%;box-sizing:border-box;min-height:44px;border:1px solid var(--border);background:var(--bg);color:var(--text);border-radius:8px;padding:11px 12px;font-weight:500;font-size:13.5px' + (unk || rep > 0 ? ';opacity:.55' : '') + '">' +
        (rep > 0 ? '' : '<label style="display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer;font-weight:500;font-size:12.5px;color:var(--text)">' +
        '<input type="checkbox" id="satOnbP' + which + 'Unk"' + (unk ? ' checked' : '') + ' style="width:18px;height:18px;flex:0 0 auto"> <span>' + satH('sat.onb_boiler_unknown') + '</span></label>') +
        (note ? '<p style="font:400 11.5px/1.45 inherit;color:var(--muted);margin:0">' + note + '</p>' : '') + '</div>';
    }
    function boilerMsg(c) {
      if (c.maxBad) return satH('sat.onb_boiler_range', { lo: 1, hi: 100 });
      if (c.minBad) return satH('sat.onb_boiler_range', { lo: '0.1', hi: 100 });
      return c.warn ? satH('sat.pwr_min_high') : '';
    }
    function boilerStep() {
      var c = satOnbBoilerCheck(st);
      return '<div style="' + CARD + ';padding:26px 26px 22px"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.onb_boiler_title') + '</h1>' +
        '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.onb_boiler_desc') + '</p>' +
        boilerField('max', satH('sat.onb_boiler_max'), st.pmax, st.pmaxUnk) + boilerField('min', satH('sat.onb_boiler_min'), st.pmin, st.pminUnk) +
        '<p id="satOnbPwrMsg" role="alert" style="font:600 12px/1.45 inherit;color:var(--zone-warn);margin:0 0 10px">' + boilerMsg(c) + '</p>' +
        '<p style="font:400 11.5px/1.5 inherit;color:var(--muted);margin:0">' + satH('sat.onb_boiler_where') + '</p>' +
        '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-sa="back-mfr" style="' + GHOST + '">' + satH('sat.back') + '</button><button data-sa="to-tuning" id="satOnbPwrGo" style="' + PRIM + (c.ok ? '' : ';opacity:.5') + '"' + (c.ok ? '' : ' disabled') + '>' + satH('sat.continue') + '</button></div></div>';
    }
    function donePower() {
      var d = st.done;
      if (!d || d.power_min_kw === undefined || d.power_max_kw === undefined) return '—';
      return satH('sat.onb_boiler_row_value', { min: Number(d.power_min_kw).toFixed(1), max: Number(d.power_max_kw).toFixed(1) });
    }
    function satStatusOnce() {
      return fetchWithRetry(APIGW + 'v2/sat/status', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    }
    function takeBoilerStatus(d) {
      if (!d) return;
      st.pwrStatus = d;
      if (d.boiler_capacity !== undefined) satOnbBoilerAdopt(st, satOnbBoilerPrefill(d));
    }
    function loadBoiler() {
      satStatusOnce().then(function (d) {
        if (!d) return;
        takeBoilerStatus(d);
        if (st.screen === 'boiler') {
          var a = document.activeElement, id = a && back.contains(a) ? a.id : '';
          render();
          if (id) { var again = back.querySelector('#' + id) || back.querySelector('#' + id.replace(/Unk$/, '')); if (again) again.focus(); }
        }
      });
    }

    function render() {
      var steps = ['system', 'mfr', 'boiler', 'tuning', 'sources'];
      var idx = steps.indexOf(st.screen), total = steps.length;
      var h = '';
      h += '<div style="background:var(--nav);display:flex;align-items:center;gap:11px;padding:12px 18px">' +
        '<span style="width:16px;height:16px;border-radius:4px;background:var(--accent);box-shadow:0 0 8px var(--accent);flex:0 0 auto"></span>' +
        '<span style="font-weight:700;font-size:15px;color:#fff">OTGW firmware</span>' +
        '<span style="font-weight:600;font-size:10px;color:rgba(255,255,255,.6);letter-spacing:.05em;' + MONO + '">' + satH('sat.onb_header') + '</span></div>';
      h += '<div style="flex:1;display:flex;align-items:flex-start;justify-content:center;padding:44px 18px 60px"><div style="width:100%;max-width:580px">';
      if (idx >= 0) {
        h += '<div style="margin:0 0 20px"><div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px">' +
          '<span style="font-weight:700;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)">' + satH('sat.step_of', { n: idx + 1, total: total }) + '</span>' +
          '<span style="font-weight:600;font-size:12px;color:var(--text)">' + satH(['sat.onb_step_system', 'sat.onb_step_mfr', 'sat.onb_step_boiler', 'sat.onb_step_tuning', 'sat.onb_step_sources'][idx]) + '</span></div>' +
          '<div style="height:5px;border-radius:3px;background:var(--bg);overflow:hidden"><span style="display:block;height:100%;border-radius:3px;background:var(--accent);transition:width .25s;width:' + Math.round(((idx + 1) / total) * 100) + '%"></span></div></div>';
      }
      if (st.screen === 'beta') {
        h += '<div style="' + CARD + ';padding:30px 28px"><h1 style="font-weight:700;font-size:23px;color:var(--text);margin:0 0 10px">' + satH('sat.onb_beta_title') + '</h1>' +
          '<p style="font:400 13.5px/1.65 inherit;color:var(--text);margin:0 0 8px"><b>' + esc(t('tools.sat_beta_head')) + '</b></p>' +
          '<p style="font:400 13px/1.65 inherit;color:var(--muted);margin:0 0 16px">' + esc(t('tools.sat_beta_body')) + '</p>' +
          '<label style="display:flex;align-items:flex-start;gap:10px;margin:0 0 22px;cursor:pointer;font-weight:600;font-size:13px;color:var(--text)">' +
          '<input type="checkbox" id="satOnbBetaOk" style="margin-top:3px;width:18px;height:18px;flex:0 0 auto"> <span>' + satH('sat.onb_beta_ack') + '</span></label>' +
          '<div style="display:flex;gap:10px;align-items:center"><button data-sa="notnow" style="' + GHOST + '">' + satH('sat.cancel') + '</button>' +
          '<button data-sa="beta-ok" id="satOnbBetaGo" disabled style="' + PRIM + ';opacity:.5">' + satH('sat.continue') + '</button></div></div>';
      } else if (st.screen === 'welcome') {
        h += '<div style="' + CARD + ';padding:34px 30px;text-align:center">' +
          '<div style="width:54px;height:54px;border-radius:14px;background:color-mix(in srgb,var(--accent) 18%,transparent);display:flex;align-items:center;justify-content:center;margin:0 auto 18px"><span style="width:16px;height:16px;border-radius:4px;background:var(--accent);box-shadow:0 0 12px var(--accent)"></span></div>' +
          '<h1 style="font-weight:700;font-size:25px;color:var(--text);margin:0 0 8px">' + satH('sat.onb_welcome_title') + '</h1>' +
          '<p style="font:400 13.5px/1.65 inherit;color:var(--muted);margin:0 auto 8px;max-width:440px">' + satH('sat.onb_welcome_body', null, { name: '<b style="color:var(--text)">Smart Autotune Thermostat</b>' }) + '</p>' +
          '<div style="display:inline-flex;align-items:center;gap:8px;margin:6px auto 22px;padding:8px 14px;background:var(--bg);border:1px solid var(--border);border-radius:10px"><span style="width:9px;height:9px;border-radius:50%;background:var(--zone-warn);box-shadow:0 0 7px var(--zone-warn);flex:0 0 auto"></span><span style="font-weight:500;font-size:12px;color:var(--text)">' + satH('sat.onb_welcome_note') + '</span></div>' +
          '<div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap"><button data-sa="notnow" style="' + GHOST + '">' + satH('sat.not_now') + '</button>' +
          '<button data-sa="begin" style="background:var(--accent);border:0;color:var(--on-accent);font-weight:700;font-size:15px;border-radius:11px;padding:13px 30px;cursor:pointer;min-height:48px">' + satH('sat.get_started') + '</button></div></div>';
      } else if (st.screen === 'system') {
        function sysCard(k, title, desc) {
          return '<button data-sa="sys-' + k + '" style="' + optCard(st.system === k) + '"><span style="' + dot(st.system === k) + '"></span>' +
            '<div style="text-align:left"><span style="font-weight:700;font-size:14.5px;color:var(--text)">' + title + '</span><p style="font:400 11.5px/1.45 inherit;color:var(--muted);margin:3px 0 0">' + desc + '</p></div></button>';
        }
        h += '<div style="' + CARD + ';padding:26px 26px 22px"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.onb_system_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.onb_system_desc') + ' <span style="' + MONO + '">satsystem</span></p>' +
          '<div style="display:flex;flex-direction:column;gap:10px">' +
          sysCard('radiators', satH('sat.onb_sys_radiators'), satH('sat.onb_sys_radiators_desc')) +
          sysCard('underfloor', satH('sat.onb_sys_underfloor'), satH('sat.onb_sys_underfloor_desc')) +
          sysCard('hp', satH('sat.heat_pump'), satH('sat.onb_sys_hp_desc')) + '</div>' +
          (st.system === 'hp' ? '<div style="display:flex;align-items:flex-start;gap:9px;margin-top:14px;padding:10px 13px;background:var(--bg);border:1px solid var(--border);border-radius:10px"><span style="width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 6px var(--accent);margin-top:3px;flex:0 0 auto"></span><span style="font-weight:500;font-size:11.5px;line-height:1.5;color:var(--muted)">' + satH('sat.onb_hp_note', null, { src: '<span style="' + MONO + ';color:var(--text)">satsource = heat pump</span>', sys: '<span style="' + MONO + ';color:var(--text)">satsystem</span>' }) + '</span></div>' : '') +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-sa="back-welcome" style="' + GHOST + '">' + satH('sat.back') + '</button><button data-sa="to-mfr" style="' + PRIM + '">' + satH('sat.continue') + '</button></div></div>';
      } else if (st.screen === 'mfr') {
        var mopts = (typeof ENUM_OPTS !== 'undefined' && ENUM_OPTS.satmanufacturer ? ENUM_OPTS.satmanufacturer : [[0, t('sat.auto')]]).map(function (o) {
          return '<option value="' + o[0] + '"' + (('' + st.mfr) === ('' + o[0]) ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
        }).join('');
        var det = (satLastData && satLastData.manufacturer) ? esc(satLastData.manufacturer) : satH('sat.onb_auto_fallback');
        h += '<div style="' + CARD + ';padding:26px 26px 22px"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.onb_mfr_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.onb_mfr_desc') + ' <span style="' + MONO + '">satmanufacturer</span></p>' +
          '<button data-sa="pick-auto" style="' + optCard(st.mfr === '0') + '"><span style="' + dot(st.mfr === '0') + '"></span>' +
          '<div style="text-align:left;flex:1"><div style="display:flex;align-items:center;gap:8px"><span style="font-weight:700;font-size:14.5px;color:var(--text)">' + satH('sat.onb_auto_title') + '</span>' + recBadge() + '</div>' +
          '<p style="font:400 11.5px/1.45 inherit;color:var(--muted);margin:4px 0 0">' + satH('sat.onb_auto_desc', null, { det: '<span style="' + MONO + ';color:var(--text)">' + det + '</span>' }) + '</p></div></button>' +
          '<div style="margin-top:14px"><label style="font-weight:600;font-size:11.5px;color:var(--muted);display:block;margin-bottom:6px">' + satH('sat.onb_mfr_manual') + '</label>' +
          '<select id="satOnbMfr" style="width:100%;min-height:44px;-webkit-appearance:none;appearance:none;border:1px solid var(--border);background:var(--bg);color:var(--text);border-radius:8px;padding:11px 34px 11px 12px;font-weight:500;font-size:13.5px;cursor:pointer">' + mopts + '</select></div>' +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-sa="back-system" style="' + GHOST + '">' + satH('sat.back') + '</button><button data-sa="to-boiler" style="' + PRIM + '">' + satH('sat.continue') + '</button></div></div>';
      } else if (st.screen === 'boiler') {
        h += boilerStep();
      } else if (st.screen === 'tuning') {
        h += '<div style="' + CARD + ';padding:26px 26px 22px"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.onb_tuning_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.onb_tuning_desc') + '</p>' +
          '<div style="display:flex;flex-direction:column;gap:10px">' +
          '<button data-sa="tune-auto" style="' + optCard(st.tuning === 'auto') + '"><span style="' + dot(st.tuning === 'auto') + '"></span><div style="text-align:left;flex:1"><div style="display:flex;align-items:center;gap:8px"><span style="font-weight:700;font-size:14.5px;color:var(--text)">' + satH('sat.onb_tune_auto') + '</span>' + recBadge() + '</div><p style="font:400 11.5px/1.45 inherit;color:var(--muted);margin:4px 0 0">' + satH('sat.onb_tune_auto_desc') + ' <span style="' + MONO + '">satcoefficient</span></p></div></button>' +
          '<button data-sa="tune-manual" style="' + optCard(st.tuning === 'manual') + '"><span style="' + dot(st.tuning === 'manual') + '"></span><div style="text-align:left;flex:1"><span style="font-weight:700;font-size:14.5px;color:var(--text)">' + satH('sat.onb_tune_manual') + '</span><p style="font:400 11.5px/1.45 inherit;color:var(--muted);margin:4px 0 0">' + satH('sat.onb_tune_manual_desc') + '</p></div></button></div>';
        if (st.tuning === 'manual') {
          var pct = slopePct(st.slope);
          h += '<div style="margin-top:16px;background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:16px">' +
            '<div style="display:flex;align-items:baseline;margin-bottom:12px"><div><span style="font-weight:600;font-size:13px;color:var(--text)">' + satH('sat.onb_slope_title') + '</span><p style="font:400 11px inherit;color:var(--muted);margin:2px 0 0">' + satH('sat.onb_slope_desc') + ' · <span style="' + MONO + '">satcoefficient</span></p></div>' +
            '<span id="satOnbSlopeVal" style="margin-left:auto;font-weight:600;font-size:17px;' + MONO + ';color:var(--accent)">' + st.slope.toFixed(1) + '</span></div>' +
            '<input id="satOnbSlope" type="range" class="satonb-slope" min="0.1" max="5.0" step="0.1" value="' + st.slope + '" style="width:100%;background-image:linear-gradient(90deg,var(--accent) ' + pct + '%,var(--tile-off,#54565a) ' + pct + '%)">' +
            '<div style="display:flex;justify-content:space-between;margin-top:7px;font-weight:500;font-size:10px;color:var(--muted)"><span>' + satH('sat.onb_slope_gentle') + '</span><span>' + satH('sat.onb_slope_steep') + '</span></div></div>';
        }
        h += '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-sa="back-boiler" style="' + GHOST + '">' + satH('sat.back') + '</button><button data-sa="to-sources" style="' + PRIM + '">' + satH('sat.continue') + '</button></div></div>';
      } else if (st.screen === 'sources') {
        var rows;
        if (health == null && !healthErr) {
          rows = '<div style="padding:22px 0;text-align:center;color:var(--muted);font-size:12.5px">' + satH('sat.onb_checking') + '</div>';
        } else {
          var hh = health || {};
          var hU = hh.hUnk ? null : undefined, sU = hh.sUnk ? null : undefined;   // TASK-1741: null = unknown
          rows = healthRow(satH('sat.onb_row_ot'), hU !== undefined ? hU : !!hh.ot, hh.ot ? (hh.otAge != null ? satH('sat.onb_online_age', { age: hh.otAge }) : satH('sat.onb_online')) : satH('sat.onb_offline')) +
            healthRow(satH('sat.onb_row_room'), sU !== undefined ? sU : hh.room != null, hh.room != null ? (hh.room.toFixed(1) + ' °C') : satH('sat.onb_not_detected')) +
            healthRow(satH('sat.onb_row_outside'), sU !== undefined ? sU : hh.outside != null, hh.outside != null ? (hh.outside.toFixed(1) + ' °C') : satH('sat.onb_not_detected')) +
            healthRow('MQTT', hU !== undefined ? hU : !!hh.mqtt, hh.mqtt ? satH('sat.onb_connected') : satH('sat.onb_not_connected'), true);
        }
        var warnOutside = health && !health.sUnk && health.outside == null;
        h += '<div style="' + CARD + ';padding:26px 26px 22px"><h1 style="font-weight:700;font-size:21px;color:var(--text);margin:0 0 5px">' + satH('sat.onb_sources_title') + '</h1>' +
          '<p style="font:400 12.5px/1.55 inherit;color:var(--muted);margin:0 0 18px">' + satH('sat.onb_sources_desc') + ' <span style="' + MONO + '">/api/v2/health</span></p>' +
          '<div id="satOnbHealth" style="background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:2px 16px">' + rows + '</div>' +
          (warnOutside ? '<div style="display:flex;align-items:flex-start;gap:9px;margin-top:14px;padding:11px 13px;background:color-mix(in srgb,var(--zone-warn) 12%,var(--bg));border:1px solid color-mix(in srgb,var(--zone-warn) 40%,var(--border));border-radius:10px"><span style="width:8px;height:8px;border-radius:50%;background:var(--zone-warn);box-shadow:0 0 7px var(--zone-warn);margin-top:3px;flex:0 0 auto"></span><span style="font-weight:500;font-size:12px;line-height:1.5;color:var(--text)">' + satH('sat.onb_warn_outside') + '</span></div>' : '') +
          (st.finishErr ? '<div style="margin-top:14px;padding:11px 13px;background:color-mix(in srgb,var(--zone-alert) 12%,var(--bg));border:1px solid color-mix(in srgb,var(--zone-alert) 45%,var(--border));border-radius:10px;font-weight:500;font-size:12px;line-height:1.5;color:var(--text)">' + satH('sat.onb_finish_err') + '</div>' : '') +
          '<div style="display:flex;align-items:center;gap:12px;margin-top:22px"><button data-sa="back-tuning" style="' + GHOST + '">' + satH('sat.back') + '</button><button data-sa="finish" style="' + PRIM + '"' + (st.finishing ? ' disabled' : '') + '>' + (st.finishing ? satH('sat.onb_enabling') : (st.finishErr ? satH('sat.retry') : satH('sat.onb_enable'))) + '</button></div></div>';
      } else if (st.screen === 'done') {
        var sysL = { radiators: satH('sat.onb_sys_radiators'), underfloor: satH('sat.onb_sys_underfloor'), hp: satH('sat.heat_pump') }[st.system];
        var mfrL = (typeof ENUM_OPTS !== 'undefined' && ENUM_OPTS.satmanufacturer ? (ENUM_OPTS.satmanufacturer.filter(function (o) { return ('' + o[0]) === ('' + st.mfr); })[0] || [0, t('sat.auto')])[1] : t('sat.auto'));
        var tuneL = st.tuning === 'auto' ? satH('sat.onb_tune_auto_label') : satH('sat.onb_tune_manual_label', { slope: st.slope.toFixed(1) });
        h += '<div style="' + CARD + ';padding:30px 28px;text-align:center"><div style="width:54px;height:54px;border-radius:50%;background:var(--accent);display:flex;align-items:center;justify-content:center;margin:0 auto 18px;font-weight:700;font-size:24px;color:var(--on-accent)">✓</div>' +
          '<h1 style="font-weight:700;font-size:24px;color:var(--text);margin:0 0 6px">' + satH('sat.onb_done_title') + '</h1>' +
          '<p style="font:400 13px/1.6 inherit;color:var(--muted);margin:0 auto 20px;max-width:420px">' + satH('sat.onb_done_body') + '</p>' +
          '<div style="text-align:left;background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:6px 16px;margin:0 0 20px">' +
          '<div style="display:flex;align-items:center;padding:11px 0;border-bottom:1px solid var(--border)"><span style="font-weight:500;font-size:12.5px;color:var(--muted)">' + satH('sat.onb_step_system') + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + sysL + '</span></div>' +
          '<div style="display:flex;align-items:center;padding:11px 0;border-bottom:1px solid var(--border)"><span style="font-weight:500;font-size:12.5px;color:var(--muted)">' + satH('sat.onb_row_boiler') + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + esc(mfrL) + '</span></div>' +
          '<div style="display:flex;align-items:center;padding:11px 0"><span style="font-weight:500;font-size:12.5px;color:var(--muted)">' + satH('sat.onb_step_tuning') + '</span><span style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + tuneL + '</span></div>' +
          '<div style="display:flex;align-items:center;padding:11px 0;border-top:1px solid var(--border)"><span style="font-weight:500;font-size:12.5px;color:var(--muted)">' + satH('sat.onb_row_boiler_power') + '</span><span id="satOnbPwrRow" style="margin-left:auto;font-weight:600;font-size:12.5px;color:var(--text)">' + donePower() + '</span></div></div>' +
          '<p style="font:400 11px/1.6 inherit;color:var(--muted);margin:0 0 20px;text-align:left">' + satH('sat.onb_written', null, { keys: '<span style="' + MONO + '">satenabled=on · sat_onboarded=on</span>' }) + '</p>' +
          '<div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap"><button data-sa="restart" style="' + GHOST + '">' + satH('sat.onb_run_again') + '</button>' +
          '<button data-sa="go" style="background:var(--accent);border:0;color:var(--on-accent);font-weight:700;font-size:15px;border-radius:11px;padding:13px 28px;cursor:pointer;min-height:48px">' + satH('sat.onb_open_dashboard') + '</button></div></div>';
      }
      h += '</div></div>';
      back.innerHTML = h;
      // live-update slope without a full re-render (keeps thumb focus)
      var sl = back.querySelector('#satOnbSlope');
      if (sl) sl.addEventListener('input', function () {
        st.slope = parseFloat(sl.value);
        var v = back.querySelector('#satOnbSlopeVal'); if (v) v.textContent = st.slope.toFixed(1);
        sl.style.backgroundImage = 'linear-gradient(90deg,var(--accent) ' + slopePct(st.slope) + '%,var(--tile-off,#54565a) ' + slopePct(st.slope) + '%)';
      });
      var mf = back.querySelector('#satOnbMfr');
      if (mf) mf.addEventListener('change', function () { st.mfr = mf.value; render(); });
      ['max', 'min'].forEach(function (w) {
        var inp = back.querySelector('#satOnbP' + w), unk = back.querySelector('#satOnbP' + w + 'Unk');
        if (!inp) return;
        // typing updates the message and Continue in place: a re-render would drop the caret
        inp.addEventListener('input', function () {
          st['p' + w] = inp.value; st.touched[w] = true;
          var c = satOnbBoilerCheck(st), go = back.querySelector('#satOnbPwrGo'), msg = back.querySelector('#satOnbPwrMsg');
          msg.innerHTML = boilerMsg(c); go.disabled = !c.ok; go.style.opacity = c.ok ? '' : '.5';
        });
        if (unk) unk.addEventListener('change', function () {   // no box while the boiler reports the value
          st['p' + w + 'Unk'] = unk.checked; st.touched[w] = true; render();
          var again = back.querySelector('#satOnbP' + w + (unk.checked ? 'Unk' : '')); if (again) again.focus();
        });
      });
    }

    // TASK-1507: the beta step's Continue stays disabled until the box is ticked (no re-render, keeps focus).
    back.addEventListener('change', function (ev) {
      if (!ev.target || ev.target.id !== 'satOnbBetaOk') return;
      var go = back.querySelector('#satOnbBetaGo');
      if (go) { go.disabled = !ev.target.checked; go.style.opacity = ev.target.checked ? '' : '.5'; }
    });
    back.addEventListener('click', function (ev) {
      var t = ev.target.closest && ev.target.closest('[data-sa]'); if (!t) return;
      var a = t.getAttribute('data-sa');
      if (a === 'beta-ok') { var bk = back.querySelector('#satOnbBetaOk'); if (bk && bk.checked) { st.screen = 'welcome'; render(); } }
      else if (a === 'begin') { st.screen = 'system'; render(); }
      else if (a === 'notnow') { dismiss(); }
      else if (a === 'sys-radiators' || a === 'sys-underfloor' || a === 'sys-hp') { st.system = a.slice(4); render(); }
      else if (a === 'back-welcome') { st.screen = 'welcome'; render(); }
      else if (a === 'to-mfr') { st.screen = 'mfr'; render(); }
      else if (a === 'pick-auto') { st.mfr = '0'; render(); }
      else if (a === 'back-system') { syncInputs(); st.screen = 'system'; render(); }
      else if (a === 'to-boiler') { syncInputs(); st.screen = 'boiler'; render(); loadBoiler(); }
      else if (a === 'back-boiler') { syncInputs(); st.screen = 'boiler'; render(); }
      else if (a === 'to-tuning') { syncInputs(); st.screen = 'tuning'; render(); }
      else if (a === 'tune-auto') { syncInputs(); st.tuning = 'auto'; render(); }
      else if (a === 'tune-manual') { syncInputs(); st.tuning = 'manual'; render(); }
      else if (a === 'back-mfr') { syncInputs(); st.screen = 'mfr'; render(); }
      else if (a === 'to-sources') { syncInputs(); st.screen = 'sources'; render(); loadHealth(); }
      else if (a === 'back-tuning') { st.screen = 'tuning'; render(); }
      else if (a === 'finish') {
        if (st.finishing) return; st.finishing = true; st.finishErr = false; render();
        commit(function (ok) {
          if (!ok) { st.finishing = false; st.finishErr = true; render(); return; }
          // TASK-3730: the done screen shows the power range from a fresh status read
          satStatusOnce().then(function (d) { st.done = d; st.finishing = false; st.screen = 'done'; render(); });
        });
      }
      else if (a === 'restart') { st.screen = 'welcome'; st.system = 'radiators'; st.mfr = '0'; st.tuning = 'auto'; satOnbBoilerRestart(st); st.done = null; render(); }
      // TASK-1318: the keys this wizard just saved win over older unsaved edits of them.
      else if (a === 'go') { ['satsystem', 'satmanufacturer', 'satboilercapacity', 'satboilerminpower', 'satcoefficient', 'satsource', 'satenabled', 'sat_onboarded'].forEach(function (k) { delete setDirty[k]; }); close(); fetchSettings(); showPage('sat'); }
    });
    render();
  }

  function showSimModal() {
    if (document.getElementById('simBackdrop')) return;
    var bd = document.createElement('div'); var backEl = document.activeElement;   // TASK-3861: the control that had the keyboard before this question
        bd.id = 'simBackdrop'; bd.className = 'sim-backdrop';
    var m = document.createElement('div'); m.className = 'sim-modal';
    m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'simTitle'); m.tabIndex = -1;
    var h = document.createElement('h3'); h.id = 'simTitle'; h.textContent = '⚙ ' + t('sat.sim_title');
    var p = document.createElement('p'); p.textContent = t('sat.sim_body');
    // TASK-2959 F6 (spec T4): wait for the answer; a failure keeps the modal open and says why.
    var err = document.createElement('p'); err.className = 'sim-err'; err.setAttribute('role', 'alert'); err.hidden = true;
    var errMsg = document.createElement('span');
    var link = document.createElement('button'); link.type = 'button'; link.className = 'sat-link sim-err-link'; link.hidden = true;
    link.textContent = t('sat.sim_open_setting');
    err.appendChild(errMsg); err.appendChild(document.createTextNode(' ')); err.appendChild(link);
    var closeOnYes = false;   // a 409 with a reason cannot succeed on a retry: the primary button closes
    var acts = document.createElement('div'); acts.className = 'acts';
    var no = document.createElement('button'); no.textContent = t('sat.not_now');
    var yes = document.createElement('button'); yes.className = 'primary'; yes.textContent = t('sat.sim_enable');
    var pending = false;
    function closeSim() { try { localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { } if (bd.parentNode) bd.parentNode.removeChild(bd); if (backEl && backEl.isConnected && backEl.focus) backEl.focus(); }   // TASK-3861: give the keyboard back
    function setPending(on) {
      pending = on; yes.disabled = on; no.disabled = on;
      if (on) { yes.setAttribute('aria-busy', 'true'); yes.textContent = t('sat.sim_enabling'); err.hidden = true; m.focus(); }   // keep focus inside the dialog
      else yes.removeAttribute('aria-busy');
    }
    function fail(reason, final) {
      setPending(false); closeOnYes = !!final;
      yes.textContent = final ? t('sat.sim_close') : t('sat.sim_retry');
      errMsg.textContent = t('sat.sim_failed', { reason: reason }); link.hidden = false; err.hidden = false;
      yes.focus();
    }
    link.addEventListener('click', function () { closeSim(); satOpenSetting('satsimulation'); });
    no.addEventListener('click', function () { if (!pending) closeSim(); });
    m.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !pending) closeSim(); });
    yes.addEventListener('click', function () {
      if (pending) return;
      if (closeOnYes) { closeSim(); return; }
      setPending(true);
      var ctl = (typeof AbortController === 'function') ? new AbortController() : null;
      var timer = ctl ? setTimeout(function () { ctl.abort(); }, 15000) : 0;
      fetch(APIGW + 'v2/sat/settings/simulation', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: '1', signal: ctl ? ctl.signal : undefined })   // TASK-3284 AC9: the key the SAT route knows, with its boiler-present refusal
        .then(function (r) {
          clearTimeout(timer);
          if (!r.ok) {
            var st = r.status;
            r.json().then(function (j) { return j && j.error && j.error.message; }, function () { return ''; })
              .then(function (msg) { fail(msg || t('sat.sim_reason_http', { status: st }), st === 409 && !!msg); });
            return;
          }
          pending = false; closeSim();
          if (typeof bleToast === 'function') bleToast(t('sat.sim_enabled'));
        })
        .catch(function () { clearTimeout(timer); fail(t('sat.sim_reason_net')); });
    });
    bd.addEventListener('click', function (e) { if (e.target === bd && !pending) closeSim(); });
    acts.appendChild(no); acts.appendChild(yes);
    m.appendChild(h); m.appendChild(p); m.appendChild(err); m.appendChild(acts); bd.appendChild(m);
    document.body.appendChild(bd);
    no.focus();   // TASK-3861: the safe answer No has the keyboard when the question opens
  }
  function maybePromptSimulation() {
    try { if (localStorage.getItem('otgw-sim-prompted') === '1') return; } catch (e) { }
    withDeviceInfo(function (d) {
      if (!d) return;
      if (d.otcommandinterface !== 'PIC') return;                                  // /simulate is PIC-path only
      if (d.otgwsimulation) return;                                                // already simulating
      if (d.boilerconnected || d.thermostatconnected || d.otgwconnected) return;   // something on the bus -> not a bench
      showSimModal();
    });
  }

  // ---------- TASK-2023 (ADR-262): 'new version available' from the GitHub releases API ----------
  // The BROWSER asks GitHub; the gateway makes no outbound request (it stays HTTP-only, ADR-003). The request is not
  // same-origin /api/, so the ADR-184 queue lets it pass and it never takes one of the device's 2 REST slots.
  // /releases/latest is not usable: it names the 1.x stable line (main), so the list is filtered to the running major.
  // The answer is cached in this browser for 6 h (GitHub allows 60 unauthenticated requests per hour per IP); a
  // failure (403/429 rate limit, network, CORS) shows nothing and keeps the cached answer. Device settings: updatecheck
  // (on/off), updatecheckasked (the one-time question of UI_UPDATE_CHECK_DEFAULT_MODE 1 was answered), updatecheckbeta.
  var UPD_API = 'https://api.github.com/repos/rvdbreemen/OTGW-firmware/releases?per_page=30';
  var UPD_PAGE = 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/';
  var UPD_CACHE_KEY = 'otgw-upd-cache', UPD_DISMISS_KEY = 'otgw-upd-dismissed';
  var UPD_MAX_AGE_MS = 6 * 3600 * 1000;
  function updParse(v) {
    var m = /^v?(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?$/.exec(('' + (v || '')).trim().split('+')[0]);
    return m ? { maj: +m[1], min: +m[2], pat: +m[3], beta: m[4] === undefined ? null : +m[4] } : null;
  }
  function updCmp(a, b) {   // semver for X.Y.Z[-beta.N]: a stable X.Y.Z ranks above every X.Y.Z-beta.N
    if (a.maj !== b.maj) return a.maj - b.maj;
    if (a.min !== b.min) return a.min - b.min;
    if (a.pat !== b.pat) return a.pat - b.pat;
    if (a.beta === b.beta) return 0;
    if (a.beta === null) return 1;
    if (b.beta === null) return -1;
    return a.beta - b.beta;
  }
  // The newest release tag above the running version, or null. A beta (or alpha) build is told about newer betas and
  // stable releases; a stable build only about stable releases, unless includeBeta (team decision, TASK-2023 AC3).
  function updPickNewer(releases, running, includeBeta) {
    var cur = updParse(running);
    if (!cur || !Array.isArray(releases)) return null;
    var wantBeta = !!includeBeta || cur.beta !== null;
    var best = null, bestTag = null;
    releases.forEach(function (r) {
      if (!r || r.draft) return;
      var tag = '' + (r.tag_name || '');
      if (!/^v\d+\.\d+\.\d+(-beta\.\d+)?$/.test(tag)) return;
      var p = updParse(tag);
      if (!p || p.maj !== cur.maj) return;
      if ((p.beta !== null || r.prerelease === true) && !wantBeta) return;
      if (best === null || updCmp(p, best) > 0) { best = p; bestTag = tag; }
    });
    return (best && updCmp(best, cur) > 0) ? bestTag : null;
  }
  // TASK-3824: the name of a release candidate. beta_publish.py --label puts it in the release title: 'v2.0.0-beta.N (RC3, theme)'.
  function updLabel(name, tag) {
    var m = /^(v\S+) \((RC\d{1,2})[,)]/.exec('' + (name || ''));
    return m && m[1] === tag ? m[2] : '';
  }
  function updLabelOf(releases, tag) {   // checked again: the list can come from localStorage
    var l = '';
    releases.forEach(function (r) { if (r && r.tag_name === tag && /^RC\d{1,2}$/.test(r.label)) l = r.label; });
    return l;
  }
  function updFlag(k) { return !!(setData && setData[k] && ('' + setData[k].value) === 'true'); }
  function updShowNotice(tag, label) {
    var old = document.getElementById('hdrUpd');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    if (!tag) return;
    try { if (localStorage.getItem(UPD_DISMISS_KEY) === tag) return; } catch (e) { }
    // In the header, not inside the identity group (.hdr-net): v2.css hides that one at <= 480 px (TASK-2918).
    var grp = updHdrGroup();
    if (!grp) return;
    var box = document.createElement('span'); box.className = 'hdr-id'; box.id = 'hdrUpd'; box.setAttribute('data-tag', tag); box.setAttribute('data-label', label || '');
    var a = document.createElement('a');
    a.href = UPD_PAGE + encodeURIComponent(tag); a.target = '_blank'; a.rel = 'noopener noreferrer';
    a.textContent = t('conn.upd_new', { ver: label ? label + ' (' + tag.slice(1) + ')' : tag });   // both passed a filter; text only, never HTML
    var x = document.createElement('button'); x.type = 'button'; x.textContent = '×';
    x.title = t('conn.upd_dismiss'); x.setAttribute('aria-label', t('conn.upd_dismiss'));
    x.addEventListener('click', function () {
      try { localStorage.setItem(UPD_DISMISS_KEY, tag); } catch (e) { }
      if (box.parentNode) box.parentNode.removeChild(box);
    });
    // TASK-3242: Install opens the update page, which fetches, checks and installs the release (ADR-321). The page does
    // the work; this link only goes there, so the chip makes no extra request and the link needs no tag.
    // TASK-3709: on a board that needs a power cut it is plain text with the USB route.
    var inst = document.createElement(powerCut ? 'span' : 'a'); inst.id = 'hdrUpdInstall';
    inst.textContent = t(powerCut ? 'conn.upd_usb' : 'conn.upd_install');
    if (!powerCut) { inst.href = BASE + 'update#github'; inst.addEventListener('click', function (ev) { onUpdateLink(ev); }); }
    box.appendChild(a); box.appendChild(inst); box.appendChild(x);
    grp.parentNode.appendChild(box);   // TASK-3999: the last row of the header, so the Tab order is the order on the screen
  }
  function updHdrGroup() {
    var host = document.getElementById('hdrHost');
    return (host && host.parentNode && host.parentNode.parentNode) ? host.parentNode : null;
  }
  function updPost(name, value) {
    return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name, value: value }) });
  }
  // TASK-2918: the one-time question is a header chip right after the identity chips, not a modal: it opens about 30 s
  // after page load on whatever page is open, so a modal covered what the user was looking at. The text (who is
  // contacted) and the two buttons sit in a popover that opens only on a click; closing it again is "not now".
  function updAsk() {
    if (document.getElementById('updAsk')) return;
    var POP_STYLE = 'position:absolute;top:calc(100% + 6px);left:0;z-index:60;width:min(380px,calc(100vw - 32px));' +
      'padding:14px 16px;text-align:left;white-space:normal;font-family:var(--font-sans);font-weight:400;font-size:.9rem;';
    var grp = updHdrGroup();
    if (!grp) return;
    var box = document.createElement('span'); box.className = 'hdr-id'; box.id = 'updAsk';
    // z-index + opacity:1: .hdr-id has opacity .95, a stacking context that would trap the popover under the next chips.
    box.setAttribute('style', 'position:relative;z-index:61;opacity:1');
    var q = document.createElement('button'); q.type = 'button'; i18nText(q, 'conn.upd_ask_title');
    q.setAttribute('aria-expanded', 'false');
    q.setAttribute('style', 'background:none;border:0;color:inherit;cursor:pointer;padding:0;font:inherit');
    var pop = document.createElement('div'); pop.id = 'updAskPop'; pop.className = 'sim-modal';
    pop.setAttribute('style', POP_STYLE + 'display:none');
    var p = document.createElement('p'); i18nText(p, 'conn.upd_ask_body');
    var acts = document.createElement('div'); acts.className = 'acts';
    var no = document.createElement('button'); no.type = 'button'; i18nText(no, 'conn.upd_ask_no');
    var yes = document.createElement('button'); yes.type = 'button'; yes.className = 'primary'; i18nText(yes, 'conn.upd_ask_yes');
    var open = false;
    function show(on) {
      open = on;
      pop.setAttribute('style', POP_STYLE + (on ? 'display:block' : 'display:none'));
      q.setAttribute('aria-expanded', on ? 'true' : 'false');
      // Keep the open popover inside the screen (on a phone the chip sits mid-row, so left:0 runs off the right edge).
      // Measure against documentElement.clientWidth, not innerWidth: on a phone the overflowing popover itself widens
      // the visual viewport (innerWidth 390 -> 533 on .63), so innerWidth no longer says where the screen ends.
      if (on && pop.getBoundingClientRect && box.getBoundingClientRect) {
        var de = document.documentElement, vw = (de && de.clientWidth) || (typeof window !== 'undefined' && window.innerWidth) || 0;
        var bl = box.getBoundingClientRect().left, pw = pop.getBoundingClientRect().width;
        var left = vw ? Math.round(Math.max(8, Math.min(bl, vw - 8 - pw)) - bl) : 0;
        if (left) pop.setAttribute('style', POP_STYLE.replace('left:0;', 'left:' + left + 'px;') + 'display:block');
      }
    }
    function close() { if (box.parentNode) box.parentNode.removeChild(box); }
    function answer(on) {
      close();
      // One POST at a time (never a burst, REST backpressure TASK-884); the setting first, the asked flag last.
      updPost('updatecheck', on).then(function () { return updPost('updatecheckasked', true); }).then(function () {
        if (setData.updatecheck) setData.updatecheck.value = on;
        if (setData.updatecheckasked) setData.updatecheckasked.value = true;
        if (on) maybeUpdateCheck();
      }).catch(function () { });
    }
    no.addEventListener('click', function () { answer(false); });
    yes.addEventListener('click', function () { answer(true); });
    q.addEventListener('click', function () { show(!open); });   // closing again is "not now": the chip stays
    pop.addEventListener('keydown', function (e) { if (e && e.key === 'Escape') { show(false); q.focus(); } });
    acts.appendChild(no); acts.appendChild(yes);
    pop.appendChild(p); pop.appendChild(acts);
    box.appendChild(q); box.appendChild(pop);
    grp.parentNode.insertBefore(box, grp.nextSibling);
  }
  function maybeUpdateCheck() {
    if (!setData || !setData.updatecheck) return;   // settings not loaded, or a firmware without the setting
    if (!updFlag('updatecheck')) {
      // Off: nothing goes to GitHub. Ask once, after the first-time wizard and never over another dialog.
      if (!updFlag('updatecheckasked') && (!setData.ui_onboarded || updFlag('ui_onboarded')) &&
          !document.getElementById('onbBack') && !document.getElementById('simBackdrop')) updAsk();
      return;
    }
    if (setData.updatecheckasked && !updFlag('updatecheckasked')) {   // switched on in Settings: never ask afterwards
      setData.updatecheckasked.value = true;
      updPost('updatecheckasked', true).catch(function () { });
    }
    withDeviceInfo(function (d) {
      if (!d || !d.fwversion) return;
      var beta = updFlag('updatecheckbeta');
      var cache = null;
      try { cache = JSON.parse(localStorage.getItem(UPD_CACHE_KEY) || 'null'); } catch (e) { cache = null; }
      var fresh = cache && Array.isArray(cache.rel) && typeof cache.ts === 'number' && (Date.now() - cache.ts) < UPD_MAX_AGE_MS;
      var tell = function (rel) { var tag = updPickNewer(rel, d.fwversion, beta); updShowNotice(tag, tag ? updLabelOf(rel, tag) : ''); };
      if (fresh) { tell(cache.rel); return; }
      fetch(UPD_API, { cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer', headers: { Accept: 'application/vnd.github+json' } })
        .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.json(); })
        .then(function (j) {
          if (!Array.isArray(j)) throw new Error('not a list');
          var rel = j.map(function (r) { return { tag_name: r && r.tag_name, draft: !!(r && r.draft), prerelease: !!(r && r.prerelease), label: updLabel(r && r.name, r && r.tag_name) }; });
          try { localStorage.setItem(UPD_CACHE_KEY, JSON.stringify({ ts: Date.now(), rel: rel })); } catch (e) { }
          tell(rel);
        })
        .catch(function () {   // quiet: no notice from the failure itself, and the next try also waits 6 h (no retry loop)
          var rel = (cache && Array.isArray(cache.rel)) ? cache.rel : [];   // an older cached answer still counts
          try { localStorage.setItem(UPD_CACHE_KEY, JSON.stringify({ ts: Date.now(), rel: rel })); } catch (e) { }
          tell(rel);
        });
    });
  }

  // ---------- TASK-2937: remote telemetry opt-in (default off) and its header badge ----------
  // Settings keys (only on builds with the feature): remotetelemetry (opted in), remotetelemetryasked (answered once)
  // and remotetelemetrypsram (the board can upload). POSTing remotetelemetry also marks it asked in the firmware.
  // The question is the last step of the first-time wizard; an onboarded device that was never asked gets the same
  // question once as a header chip, like the TASK-2023 one. Without PSRAM it is never asked.
  function telFlag(sd, k) { return !!(sd && sd[k] && ('' + sd[k].value) === 'true'); }
  // TASK-3282: the first-run wizard offers SAT only while SAT is off and was never set up (both settings known). Never turns anything on by itself.
  function satOffered(sd) { return !!(sd && sd.satenabled && sd.sat_onboarded && !telFlag(sd, 'satenabled') && !telFlag(sd, 'sat_onboarded')); }
  function telOffered(sd) { return !!(sd && sd.remotetelemetry && telFlag(sd, 'remotetelemetrypsram')); }
  function telAskNeeded(sd) {
    // TASK-3342: until the location keys have arrived the location is unknown, never "has a location": no question yet,
    // because Yes would post without one (the firmware checks only the consent version). The next health poll asks again.
    if (!sd || !((sd.locationlat && sd.locationlon) || (sd.satweatherlat && sd.satweatherlon))) return false;
    var onboarded = !sd.ui_onboarded || telFlag(sd, 'ui_onboarded');
    // ADR-299: the device computes when to ask and says so in /api/v2/health remote_telemetry.ask; the UI does not recompute it
    if (rtel && typeof rtel.ask === 'boolean') return rtel.ask && rtel.psram !== false && onboarded;
    return telOffered(sd) && !!sd.remotetelemetryasked && !telFlag(sd, 'remotetelemetryasked') && onboarded;
  }
  // /api/v2/health remote_telemetry -> badge state. optin 0 off, 1 on, 2 never asked; svc 0 probe, 1 up, 2 backoff,
  // 3 uid taken, 4 off. Hidden unless opted in; ok = uploading; warn = recording while the link probes or backs off;
  // alert = everything else (uid taken, or on but not recording).
  function telBadgeState(rt) {
    if (!rt || rt.psram === false || +rt.optin !== 1) return 'hidden';   // TASK-3214: no PSRAM = no remote telemetry, so no chip that implies a service
    var svc = +rt.svc;
    if (svc === 1) return 'ok';
    if (rt.capturing === true && (svc === 0 || svc === 2)) return 'warn';
    return 'alert';
  }
  var TEL_BADGE = { ok: ['tel-ok', 'rtel.badge_on'], warn: ['tel-warn', 'rtel.badge_paused'], alert: ['tel-alert', 'rtel.badge_off'] };
  // Fed by fetchConn (the existing 15 s health poll); a failed or busy poll does not get here, so the badge keeps its state.
  // TASK-3010: the telemetry ID (10 characters, not the MAC) from the health poll, shown under the setting
  var telId = '';
  var telIdAsked = false;
  // TASK-3010: the settings row can be built before any health poll has reached this page (a tab that is hidden does not
  // poll, and the first poll comes 400 ms after load): ask /api/v2/health once for the ID instead of waiting for the poll.
  // A board without PSRAM has no ID (empty string): that answer is final for this page load.
  function showTelId() {
    var e = document.getElementById('telIdHint'); if (!e) return;
    if (!telId && !telIdAsked) {
      telIdAsked = true;
      fetchWithRetry(APIGW + 'v2/health', undefined, 2).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        var rt = j && j.health && j.health.remote_telemetry;
        if (!rt) { telIdAsked = false; return; }   // a 503 (low heap) or an old firmware: the next call may ask again
        if (typeof rt.id === 'string' && rt.id && rt.id !== telId) { telId = rt.id; showTelId(); }
      }).catch(function () { telIdAsked = false; });
    }
    e.textContent = telId ? t('rtel.id_hint', { id: telId }) : '';
    e.classList.toggle('hidden', !telId);
  }
  function applyTelBadge(h) {
    var rt0 = h && h.remote_telemetry;
    if (rt0 && typeof rt0.id === 'string' && rt0.id !== telId) { telId = rt0.id; showTelId(); }
    var el = document.getElementById('hdrTel'); if (!el) return;
    var st = telBadgeState(h && h.remote_telemetry);
    el.classList.remove('tel-ok', 'tel-warn', 'tel-alert');
    el.classList.toggle('hidden', st === 'hidden');
    if (st === 'hidden') { if (el.helpClose) hideHelp(); return; }   // TASK-3623: no popover without its chip
    el.classList.add(TEL_BADGE[st][0]);
    el.setAttribute('data-i18n', TEL_BADGE[st][1]);   // a language switch relabels it via applyI18n
    el.textContent = t(TEL_BADGE[st][1]);
  }
  // The approved text (draft 2, Robert 2026-11-26), as DOM nodes with textContent only.
  function telInfoNodes() {
    var frag = document.createDocumentFragment();
    telParas().forEach(function (pp) {
      var p = document.createElement('p');
      if (pp[0]) { var b = document.createElement('strong'); b.textContent = pp[0]; p.appendChild(b); var sp = document.createElement('span'); sp.textContent = ' ' + pp[1]; p.appendChild(sp); } else p.textContent = pp[1];
      frag.appendChild(p);
    });
    return frag;
  }
  // ADR-429: that Yes also registers. Beside the consent text and not in it: that text has a version that the firmware checks.
  function telRegLine() { var p = document.createElement('p'); p.className = 'rtel-reg'; p.textContent = t('rtel.registers'); p.setAttribute('data-i18n', 'rtel.registers'); return p; }
  function telOnText(e, ok) { return ok ? (ok.reg ? '' : t('reg.tel_on_wait')) : e.reg ? t('reg.tel_failed') : t('rtel.save_failed', { reason: rtelReason(e) }); }
  // TASK-3136: both dialogs end with a link to the guide, under the approved text and outside it (the consent text itself is unchanged).
  var TEL_GUIDE_URL = 'https://github.com/rvdbreemen/OTGW-firmware/blob/dev/docs/guides/remote-telemetry.md#what-is-sent';
  function telGuideLink() {
    var p = document.createElement('p'); p.className = 'rtel-guide';
    var a = document.createElement('a'); a.id = 'rtelGuide'; a.href = TEL_GUIDE_URL; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = t('rtel.guide_link'); a.setAttribute('data-i18n', 'rtel.guide_link');
    p.appendChild(a); return p;
  }
  function telPost(on) {
    return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(telBody('remotetelemetry', on, 'prompt')) }).then(function (r) {
      if (r && r.ok === false) throw { http: r.status };
      telAccepted(on);
      if (setData.remotetelemetry) setData.remotetelemetry.value = on;
      if (setData.remotetelemetryasked) setData.remotetelemetryasked.value = true;
    });
  }
  // Header chip + popover, the same pattern as updAsk (TASK-2918). Closing the popover is "not now": nothing is sent
  // and the setting stays off. "No" comes first and gets the focus.
  function telAsk() {
    if (document.getElementById('telAsk')) return;
    var POP_STYLE = 'position:absolute;top:calc(100% + 6px);left:0;z-index:60;width:min(420px,calc(100vw - 32px));' +
      'max-height:70vh;overflow:auto;padding:14px 16px;text-align:left;white-space:normal;font-family:var(--font-sans);font-weight:400;font-size:.9rem;';
    var grp = updHdrGroup();
    if (!grp) return;
    var box = document.createElement('span'); box.className = 'hdr-id'; box.id = 'telAsk';
    box.setAttribute('style', 'position:relative;z-index:61;opacity:1');
    var q = document.createElement('button'); q.type = 'button'; q.textContent = t('rtel.step'); q.setAttribute('data-i18n', 'rtel.step');   // short: fits a 390 px header; full title in the popover
    q.setAttribute('aria-expanded', 'false'); q.setAttribute('aria-haspopup', 'dialog'); q.setAttribute('aria-controls', 'telAskPop'); q.className = 'tel-q';
    q.setAttribute('style', 'background:none;border:0;color:inherit;cursor:pointer;padding:0;font:inherit');
    var pop = document.createElement('div'); pop.id = 'telAskPop'; pop.className = 'sim-modal';
    pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-labelledby', 'telAskTitle');   // not modal: the page behind stays usable
    pop.setAttribute('style', POP_STYLE + 'display:none');
    var acts = document.createElement('div'); acts.className = 'acts';
    var no = document.createElement('button'); no.type = 'button'; no.textContent = t('rtel.no'); no.setAttribute('data-i18n', 'rtel.no');
    var yes = document.createElement('button'); yes.type = 'button'; yes.textContent = t('rtel.yes'); yes.setAttribute('data-i18n', 'rtel.yes');   // same style as No (Robert 2026-11-21)
    var open = false;
    function show(on) {
      open = on;
      pop.setAttribute('style', POP_STYLE + (on ? 'display:block' : 'display:none'));
      q.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on && pop.getBoundingClientRect && box.getBoundingClientRect) {
        var de = document.documentElement, vw = (de && de.clientWidth) || (typeof window !== 'undefined' && window.innerWidth) || 0;
        var bl = box.getBoundingClientRect().left, pw = pop.getBoundingClientRect().width;
        var left = vw ? Math.round(Math.max(8, Math.min(bl, vw - 8 - pw)) - bl) : 0;
        if (left) pop.setAttribute('style', POP_STYLE.replace('left:0;', 'left:' + left + 'px;') + 'display:block');
      }
      if (on) { pop.scrollTop = 0; if (no.focus) no.focus({ preventScroll: true }); pop.scrollTop = 0; document.addEventListener('keydown', onDocKey); document.addEventListener('click', onDocClick, true); }
      else { document.removeEventListener('keydown', onDocKey); document.removeEventListener('click', onDocClick, true); }
    }
    // closing without an answer is "not now": nothing is sent, the chip stays
    function onDocKey(e) { if (e && e.key === 'Escape' && open) { show(false); q.focus(); } }
    function onDocClick(e) { if (open && e && e.target && !box.contains(e.target)) show(false); }
    function close() { show(false); if (box.parentNode) box.parentNode.removeChild(box); }
    function answer(on) {
      close();
      if (!on) { telPost(false).catch(function () { bleToast(t('settings.save_failed'), true, 3000); }); return; }
      telOnFirst(function () { return telPost(true); }).then(function (r) { if (!r.reg) bleToast(telOnText(null, r), true, 6000); }, function (e) { bleToast(telOnText(e), true, 6000); });
    }
    no.addEventListener('click', function () { answer(false); });
    yes.addEventListener('click', function () {
      if (!telNeedsLoc()) { answer(true); return; }
      show(false);   // "Not now" keeps the chip
      // the location dialog says "then decide", so after the save the same question comes back and only its Yes posts
      locGate(function () { if (!box.isConnected) return; if (lh && lh.parentNode) lh.parentNode.removeChild(lh); show(true); }, function () { bleToast(t('rtel.loc_needed'), true, 5000); q.focus(); });
    });
    q.addEventListener('click', function () { show(!open); });
    pop.addEventListener('keydown', function (e) { if (e && e.key === 'Escape') { show(false); q.focus(); } });
    acts.appendChild(no); acts.appendChild(yes);
    var h = document.createElement('h3'); h.id = 'telAskTitle'; h.textContent = t('rtel.title');
    pop.appendChild(h); pop.appendChild(telInfoNodes()); pop.appendChild(telRegLine()); pop.appendChild(acts);
    if (telNeedsLoc()) { var lh = document.createElement('p'); lh.className = 'cat-desc'; lh.textContent = t('rtel.loc_hint'); lh.setAttribute('data-i18n', 'rtel.loc_hint'); pop.appendChild(lh); }
    box.appendChild(q); box.appendChild(pop);
    grp.parentNode.insertBefore(box, grp.nextSibling);
  }
  // One question chip at a time: while the TASK-2023 chip (or a dialog) is up, look again in 20 s (a DOM check, no request).
  function maybeTelAsk() {
    if (!telAskNeeded(setData) || document.getElementById('telAsk')) return;
    if (document.getElementById('onbBack') || document.getElementById('simBackdrop') || document.getElementById('updAsk')) {
      setTimeout(maybeTelAsk, 20000); return;
    }
    telAsk();
  }

  // ---------- Registration (TASK-3835, ADR-401) ----------
  // The browser tells the project's server which gateway runs which firmware: once, and again after every firmware change, only
  // while the gateway says that sharing is on. The page picks named fields and never forwards a whole answer. Never sent: chip id,
  // MAC address, host name, network name, IP address, login secret.
  var REG_URL = 'https://telemetry.vandenbreemen.net/api/collections/registrations/records';
  var REG_TIMEOUT_MS = 6000, REG_START_MS = 10000, REG_AGAIN_MS = 15000, REG_TRIES = 8, REG_ANSWER_MS = 60000,
    REG_LIMIT_MS = 90000,   // a gateway that never answers does not hold an attempt for ever
    REG_WAITS_MS = [60000, 180000, 300000, 600000, 900000];   // TASK-3870, ADR-415: 1, 3, 5 and 10 minutes after a failure, and then every 15
  // TASK-3870 (ADR-407): one timer, and at most one attempt at a time (regRun is its number, 0 = none).
  var regTimer = null, regRun = 0, regRuns = 0, regTries = 0, regFails = 0;   // regFails: which of REG_WAITS_MS is next
  var regRetry = false, regAgain = false;   // regRetry: an attempt has failed. regAgain: turned on while an attempt was under way
  // What the server has accepted, as '<ID> <version>': only storing it on the gateway is left, it is not sent again. It is kept in the
  // browser, so also after a new page load (ADR-415). localStorage belongs to the address, so the ID says which gateway it was.
  // regGot is for a browser that blocks localStorage. Known limit: another browser reported a newer version and the gateway went back to
  // the one held here; then nothing is sent and the server keeps the newer one until the next version.
  var REG_GOT_KEY = 'otgw-reg-accepted', regGot = '';
  function regAccepted(rec) {
    var k = rec.uid + ' ' + rec.fw;
    if (regGot === k) return true;
    try { return localStorage.getItem(REG_GOT_KEY) === k; } catch (e) { return false; }
  }
  function regKeep(rec) { regGot = rec.uid + ' ' + rec.fw; try { localStorage.setItem(REG_GOT_KEY, regGot); } catch (e) { } }
  var regForce = false, regSending = false, regSource = 'card';   // regForce: the user has just turned it on, so do not wait for a wizard that is still open
  // The last choice given on this page is off. A settings answer from just before that choice still says on, so this counts too: it only holds a report back.
  var regOff = false;
  // ADR-429: remote telemetry on means registered, whatever the own choice is. The own choice is not changed, so it counts again when
  // telemetry goes off. telGoing: the user has said Yes to telemetry on this page and the registration goes first.
  // regResend: this version may be registered already, but with the old answer about telemetry. regFix: the server was told "yes" and
  // the gateway then refused telemetry, so one more report puts that right, also when the own choice is off.
  var telGoing = false, telRun = null, regWaiter = null, regResend = false, regFix = false, REG_FIRST_MS = 12000;
  function regByTel() {
    if (telGoing) return true;
    if (!telPsram()) return false;
    return telAnswer && Date.now() - telAnswer.at < REG_ANSWER_MS ? telAnswer.on : telOnNow();
  }
  // TASK-3955 (Robert 2026-12-30: only the green button registers): only a stored yes counts. The gateway reports statistics true for a
  // unit that was never asked, so statisticsasked is part of the condition; no answer sends nothing.
  function regOwn(s) { return regKnown(s) && telFlag(s, 'statisticsasked') && telFlag(s, 'statistics'); }
  function regShared(s) { return regByTel() || regOwn(s); }
  function regHeld() { return regOff && !regByTel() && !regFix; }
  // Registers and then runs post(), which turns telemetry on. Telemetry does not wait for a server that does not answer: the
  // attempts of ADR-415 go on. Gives { reg: true when the server has the registration }, or rejects with the error of post() and the same reg.
  function telOnFirst(post) {
    if (telRun) return telRun;   // a second Yes while the first is under way
    telGoing = regResend = regTold = true; regFix = false;
    var chip = document.getElementById('regAsk'); if (chip) chip.parentNode.removeChild(chip);
    return telRun = new Promise(function (res) {
      var timer = setTimeout(function () { regWaiter(false); }, REG_FIRST_MS);
      regWaiter = function (ok) { clearTimeout(timer); regWaiter = null; res(ok); };
      regKick('settings');
    }).then(function (reg) {
      return post().then(function () { telGoing = false; telRun = null; refreshRegCard(); return { reg: reg }; },
        function (e) { telGoing = false; telRun = null; regResend = regFix = reg; if (reg) regKick('settings'); refreshRegCard(); throw { http: e && e.http, net: !(e && e.http), reg: reg }; });
    });
  }
  function regKick(source) { regTries = regFails = 0; regRetry = false; regForce = true; regSource = source; if (regRun) regAgain = true; else maybeRegister(); }
  function regRelease(d) { return ('' + ((d && d.fwversion) || '')).split('+')[0]; }
  function regDue(s, d) { var rel = regRelease(d); return !!rel && (regShared(s) || regFix) && !!s.statisticsreported && (regResend || ('' + s.statisticsreported.value) !== rel); }
  // A health answer from just before an answer was stored still has the old value, so an accepted answer counts first for a minute.
  function regConsent(rt) {
    if (rt.psram === false) return 'not_possible';
    if (telGoing) return 'yes';
    if (telAnswer && Date.now() - telAnswer.at < REG_ANSWER_MS) return telAnswer.on ? 'yes' : 'no';
    if (rt.optin === 0) return 'no';
    if (rt.optin === 1 && rt.consent_ver === RTEL_CONSENT_VERSION) return 'yes';
    return (rt.optin === 1 || rt.optin === 2) ? 'not_asked' : '';   // agreed to an older text = the question is open again
  }
  // null = not ready or a value is missing: nothing is sent. 0 MB of PSRAM and an empty place are real values.
  function regRecord(d, s, rt) {
    if (!d || !rt || (d.hardwaremode !== 'PIC' && d.hardwaremode !== 'OT-Direct') || d.apfallback === true || d.apfallback === 'true') return null;
    if (!/^[a-z2-7]{10}$/.test('' + rt.id)) return null;
    function mb(v) { return (v === undefined || v === null || isNaN(Number(v))) ? '' : '' + Math.round(Number(v) / 1048576); }
    function place(k) { var n = Number(s[locKey(k)].value); return isNaN(n) ? '' : (Math.round(n * 10) / 10).toFixed(1); }
    var psram = mb(d.psram_size), net = ('' + d.networkmode).toLowerCase(), eth = '' + d.ethernetpresent, here = locIsSet() && !locOptedOut();
    if (psram === '0') psram = '' + ({ 1: 8, 2: 2, 3: 16, 4: 4 }[d.efuse_psram_cap] || 0);   // in the chip but not started (module_kind.h)
    var rec = { uid: rt.id, fw: regRelease(d), board: d.hardware_type, flash_mb: mb(d.flash_size), psram_mb: psram, chip: d.chip_model,
      net: (net === 'ethernet' || net === 'wifi') ? net : '', wired: eth === 'true' ? 'yes' : eth === 'false' ? 'no' : '', consent: regConsent(rt) };
    for (var k in rec) if (!rec[k]) return null;
    rec.lat = here ? place('lat') : ''; rec.lon = here ? place('lon') : '';
    if (!rec.lat || !rec.lon) rec.lat = rec.lon = '';
    return rec;
  }
  // A plain fetch to another server carries the Origin header, which is the address of the gateway. A worker from a data: URL has
  // no origin of its own, so the server gets "Origin: null". Do not make it a blob: URL: that worker inherits the origin of the page
  // and sends the address again (measured in Chromium, Firefox and WebKit; test R2 of registration-3835.test.mjs goes red).
  // Resolves true at any 2xx, else false; it never rejects.
  function regSend(rec) {
    return new Promise(function (resolve) {
      var w = null, timer = setTimeout(function () { fin(false); }, REG_TIMEOUT_MS);
      function fin(ok) { clearTimeout(timer); if (w) { w.terminate(); w = null; } resolve(ok); }
      var src = 'onmessage=function(e){var f=new FormData(),r=e.data.rec;for(var k in r)f.append(k,r[k]);' +
        'fetch(e.data.url,{method:"POST",body:f,credentials:"omit",referrerPolicy:"no-referrer",cache:"no-store"})' +
        '.then(function(a){postMessage(a.ok)},function(){postMessage(false)})}';
      try {
        w = new Worker('data:text/javascript,' + encodeURIComponent(src));
        w.onmessage = function (e) { fin(e.data === true); };
        w.onerror = function (e) { if (e && e.preventDefault) e.preventDefault(); fin(false); };
        w.postMessage({ url: REG_URL, rec: rec });
      } catch (e) { fin(false); }   // no plain fetch instead: that would send the address
    });
  }
  // The settings of this moment, without a redraw: the switch can have changed in another browser. A gateway that leaves a key out
  // cannot read its choice, or has older firmware: that is no answer, never the "on" that this page read before.
  function regReadSettings() {
    return locReadBack().then(function (src) {
      var keys = ['statistics', 'statisticsasked', 'statisticsreported'];
      if (!keys.every(function (k) { return !!src[k]; })) throw { net: true };
      keys.forEach(function (k) { setData[k] = src[k]; });
      // telemetry can have changed in another browser as well; an answer given here less than a minute ago is newer than this one
      if (src.remotetelemetry && !(telAnswer && Date.now() - telAnswer.at < REG_ANSWER_MS)) {
        setData.remotetelemetry = src.remotetelemetry;
        if (rtel && typeof rtel.optin === 'number') { if (telFlag(src, 'remotetelemetry')) rtel.optin = 1; else if (rtel.optin === 1) rtel.optin = 0; }
      }
    });
  }
  // An answer that was read for this attempt. withDeviceInfo gives its old answer when a read fails, and that can name the version
  // from before an update, so an old answer counts as none here.
  function regReadDevice() {
    return new Promise(function (resolve, reject) {
      withDeviceInfo(function (d) { if (d && Date.now() - devInfoTs <= 8000) resolve(d); else reject({ net: true }); });
    });
  }
  // The ID and the consent for remote telemetry. The health poll can be old by the time of a later attempt.
  function regReadHealth() {
    return fetchWithRetry(APIGW + 'v2/health', undefined, 2).then(function (r) { if (!r.ok) throw { http: r.status }; return r.json(); }).then(function (j) {
      var rt = j && j.health && j.health.remote_telemetry;
      if (!rt) throw { net: true };
      return rt;
    });
  }
  // The gateway answers a POST at once and stores the value later, so the settings answer decides (as in regStored).
  function regStoreVersion(fw) {
    function look(i) {
      return new Promise(function (r) { setTimeout(r, REG_READ_MS[i]); }).then(regReadSettings).catch(function () { }).then(function () {
        if (setData.statisticsreported && '' + setData.statisticsreported.value === fw) return 'done';
        return i + 1 < REG_READ_MS.length ? look(i + 1) : 'retry';
      });
    }
    return regPost('statisticsreported', fw, regSource).then(function () { return look(0); }, function (e) { return e && e.http ? 'retry' : look(0); });   // a lost answer: it may be stored
  }
  // One attempt. It reads the gateway again first, one request after the other, with the switch last. live() is false when this
  // attempt has been given up. Resolves 'done', 'stop' (no report is due), 'look' (not ready, or no answer) or 'retry' (failed).
  function regAttempt(live, limit) {
    var rt = rtel;
    return (regRetry || regResend ? regReadHealth().then(function (x) { rt = x; }) : Promise.resolve()).then(regReadDevice).then(function (d) {
      regRel = regRelease(d);   // the card compares with the version that runs now
      if (!regDue(setData, d)) return 'stop';
      if (!regRecord(d, setData, rt)) return 'look';
      return regReadSettings().then(function () {
        if (!live() || regHeld() || !regDue(setData, d)) return 'stop';
        var rec = regRecord(d, setData, rt);
        if (!rec) return 'look';
        limit('retry');
        if (!regResend && regAccepted(rec)) return regStoreVersion(rec.fw);
        // TASK-3941: the remote-telemetry note is only for telemetry-on registration without an own "on" answer.
        var unasked = !regTold && regByTel() && !(telFlag(setData, 'statisticsasked') && telFlag(setData, 'statistics'));
        regSending = true;
        return regSend(rec).then(function (ok) {
          if (!ok) return 'retry';
          regKeep(rec); limit('retry');   // first the browser, then the gateway
          if (rec.consent === 'yes' || !telGoing) regResend = regFix = false;   // else this report was made before the Yes, and one more follows
          if (regWaiter && rec.consent === 'yes') regWaiter(true);
          if (unasked) regNoteAdd(rec.uid); else if (regTold && regNoteGet().split(' ')[1] !== rec.uid) regNoteSet('done ' + rec.uid);   // told beside the Yes: no message later
          return regStoreVersion(rec.fw);
        });
      });
    }).catch(function () { return 'look'; });
  }
  function regPlan(ms) { clearTimeout(regTimer); regTimer = setTimeout(maybeRegister, ms); }
  // The report after a firmware change: no question, and quiet when it fails. After a failure it tries again, with growing waits,
  // while the page is open, also in a hidden tab; the first attempt waits for a page in view and a closed wizard.
  function maybeRegister() {
    clearTimeout(regTimer); regTimer = null;
    if (regRun || regHeld()) return;
    function later() { regPlan(REG_WAITS_MS[Math.min(regFails++, REG_WAITS_MS.length - 1)]); }
    function lookAgain() {
      if (!regRetry && ++regTries >= REG_TRIES) regRetry = true;   // still not ready after the quick looks counts as a failure (ADR-407)
      if (regRetry) later(); else regPlan(REG_AGAIN_MS);
    }
    if (!regForce && !regRetry && (document.hidden || document.getElementById('onbBack'))) { regPlan(REG_AGAIN_MS); return; }   // waiting, no request
    if (!setData.ui_onboarded) {   // the settings are not in yet; the page itself stops asking for them after a few seconds
      if (document.hidden && !regForce) { regPlan(REG_AGAIN_MS); return; }   // fetchSettings() also asks for the sensors: only for a page in view
      if (regTries >= REG_TRIES && !Object.keys(setData).length) fetchSettings();
      lookAgain(); return;
    }
    if (!regShared(setData) && !regFix) return;
    var run = regRun = ++regRuns, guard;
    function live() { return regRun === run; }
    // how: what it means when the time is over. The next attempt then asks for the device info itself, instead of waiting for a dead request.
    function limit(how) { clearTimeout(guard); guard = setTimeout(function () { devInfoInflight = null; end(how); }, REG_LIMIT_MS); }
    function end(how) {
      if (!live()) return;
      clearTimeout(guard);
      var again = regAgain; regRun = 0; regSending = regAgain = false;
      if (how === 'done' || how === 'retry') { regForce = false; regRetry = how === 'retry'; }
      var rerun = again && (how === 'stop' || (how === 'done' && regResend));
      if (regWaiter && !rerun) regWaiter(how === 'done');
      if (rerun) regForce = true;
      if (how === 'retry') later();
      else if (how === 'look') lookAgain();
      else if (rerun) maybeRegister();   // off and on again while this attempt was reading
      if (how !== 'look') refreshRegCard();
    }
    limit('look');
    regAttempt(live, limit).then(end);
  }
  // The gateway takes these two keys only with a source, so a posted settings dump cannot switch sharing on.
  function regPost(name, value, source) {
    return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name, value: value, source: source }) })
      .then(function (r) { if (!r.ok) throw { http: r.status }; return r; });
  }

  // ---------- Registration: the wizard step, the one-time card and the card in Settings > System (TASK-3835, ADR-401) ----------
  // The gateway keeps statistics (on or off) and statisticsasked (answered once). It answers a POST at once and stores the value later,
  // so the settings answer decides, not the code of the POST. Nothing is sent before that answer has the new value.
  var REG_READ_MS = [1000, 1000, 2000, 3000, 3000], REG_ASK_MS = 35000, REG_ASK_AGAIN_MS = 20000;   // read back at 1, 2, 4, 7 and 10 s
  var REG_ITEMS = ['reg.item_fw', 'reg.item_chip', 'reg.item_net', 'reg.item_loc', 'reg.item_tel', 'reg.item_id'];
  var regBusy = false, regWant = false, regErr = '', regHadFocus = false, regRel = '', regShownId = '', regShownTel = false;
  function regKnown(s) { return !!(s && s.statistics && s.statisticsasked); }
  function regStored(on, source) {
    function look(i) {
      return new Promise(function (r) { setTimeout(r, REG_READ_MS[i]); }).then(regReadSettings).then(function () {
        return telFlag(setData, 'statistics') === on && telFlag(setData, 'statisticsasked');
      }, function () { return null; }).then(function (ok) {   // a failed or cut off answer is no answer: look again
        if (ok) return;
        if (i + 1 < REG_READ_MS.length) return look(i + 1);
        throw { late: true, read: ok === false };   // read: the gateway answered, so the page knows what it has
      });
    }
    return look(0).then(function () {
      var chip = document.getElementById('regAsk'); if (chip) chip.parentNode.removeChild(chip);   // answered in another place
      if (on) regKick(source);
    });
  }
  function regAnswer(on, source) {
    var wasOwn = regOwn(setData);
    regOff = !on;
    if (on && !wasOwn) regResend = true;   // TASK-3941: turning registration back on registers this release again
    var timer, slow = new Promise(function (r, no) { timer = setTimeout(function () { no({ net: true }); }, 15000); });
    return Promise.race([regPost('statistics', on, source), slow]).then(function () { clearTimeout(timer); return regStored(on, source); }, function (e) {
      clearTimeout(timer); if (e && e.http) return regRefused(e.http);
      return regStored(on, source).catch(function (l) { throw { net: true, read: l.read }; });   // the answer was lost, but the gateway may have stored the choice
    });
  }
  function regRefused(status) { return regReadSettings().then(function () { throw { http: status, read: true }; }, function () { throw { http: status, read: false }; }); }
  // "Off" that was not stored on a gateway that shares: say that sharing is still on, or that the page does not know. '' = not this case.
  function regOffText(e, wasOn, on, row) {
    if (!wasOn || on) return '';
    return !e.read ? t('reg.off_unknown') : regShared(setData) ? t(row ? 'reg.off_failed_row' : 'reg.off_failed') : '';
  }
  function regFailText(e) { return e && e.late ? t('settings.save_failed') : t('rtel.save_failed', { reason: rtelReason(e) }); }
  // The approved text (Robert, 2026-12-24): the same list in the step, the card and "What is sent".
  function regBodyHtml(intro, end) {
    return '<div class="reg-body"><p>' + locEsc(t(intro)) + '</p><ul>' + REG_ITEMS.map(function (k) { return '<li>' + locEsc(t(k)) + '</li>'; }).join('') + '</ul>' +
      '<p>' + locEsc(t('reg.seen')) + '</p><p>' + locEsc(t(end || 'reg.separate')) + '</p></div>';
  }
  // TASK-3955: the two answers, green and grey, in the header card and in the wizard. chosen: the answer the gateway already has (a run again, or Back).
  function regButtonsHtml(chosen) {
    function b(act, on) {
      return '<button type="button" class="' + act + '" data-act="' + act + '"' + (on ? ' aria-pressed="true"><span aria-hidden="true">✓ </span>' : '>') + locEsc(t(act.replace('-', '.'))) + '</button>';
    }
    return '<div class="reg-body"><p class="reg-until">' + locEsc(t('reg.until')) + '</p></div><div class="acts reg-acts">' + b('reg-yes', chosen === true) + b('reg-no', chosen === false) + '</div>';
  }
  // A gateway without an answer: a header chip with the card. The card opens by itself once per browser session (maybeRegAsk).
  // TASK-3955: green stores yes and registers, grey stores no. Closing the card is no answer: nothing is stored or sent, the chip stays.
  function regAsk(openNow) {
    var grp = updHdrGroup(); if (!grp || document.getElementById('regAsk')) return false;
    var box = document.createElement('span'); box.className = 'hdr-id'; box.id = 'regAsk';
    var q = document.createElement('button'); q.type = 'button'; q.className = 'tel-q'; q.textContent = t('reg.chip'); q.setAttribute('data-i18n', 'reg.chip');
    q.setAttribute('aria-expanded', 'false'); q.setAttribute('aria-haspopup', 'dialog'); q.setAttribute('aria-controls', 'regAskPop');
    var pop = document.createElement('div'); pop.id = 'regAskPop'; pop.className = 'sim-modal'; pop.hidden = true;
    pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-labelledby', 'regAskTitle');   // not modal: the page behind stays usable
    var open = false;
    function show(v) {
      open = v; pop.hidden = !v; box.classList.toggle('open', v); q.setAttribute('aria-expanded', v ? 'true' : 'false');
      if (!v) { document.removeEventListener('keydown', onKey); document.removeEventListener('click', onOut, true); return; }
      pop.innerHTML = '<h3 id="regAskTitle" tabindex="-1">' + locEsc(t('reg.title')) + '</h3><button type="button" class="discover-x reg-x" data-act="reg-close" aria-label="' + locEsc(t('rtel.close')) + '">×</button>' + regBodyHtml('reg.intro_agree') + regButtonsHtml();
      pop.style.left = '0px';   // keep the card inside the screen; 16 px on both sides of a phone, as its width in v2.css
      var vw = document.documentElement.clientWidth, bl = box.getBoundingClientRect().left, pw = pop.getBoundingClientRect().width;
      pop.style.left = Math.round(Math.max(8, Math.min(bl, vw - 16 - pw)) - bl) + 'px';
      pop.style.maxHeight = Math.round(Math.max(240, window.innerHeight - pop.getBoundingClientRect().top - 12)) + 'px';   // down to the edge of the screen, so the last sentence is not behind the buttons
      pop.scrollTop = 0; document.getElementById('regAskTitle').focus({ preventScroll: true });
      document.addEventListener('keydown', onKey); document.addEventListener('click', onOut, true);
    }
    function onKey(e) { if (e.key === 'Escape' && open) { show(false); q.focus(); } }
    // a card that opened by itself does not close on the first click elsewhere: only with its own buttons, the chip or Escape
    function onOut(e) { if (open && !openNow && !box.contains(e.target)) show(false); }
    q.addEventListener('click', function () { openNow = false; show(!open); });
    pop.addEventListener('click', function (e) {
      var b = e.target.closest('[data-act]'); if (!b) return;
      show(false); if (b.getAttribute('data-act') === 'reg-close') { q.focus(); return; }
      box.parentNode.removeChild(box);
      regAnswer(b.getAttribute('data-act') === 'reg-yes', 'card').then(refreshRegCard, function (err) { bleToast(regFailText(err), true, 5000); refreshRegCard(); if (!telFlag(setData, 'statisticsasked')) regAsk(); });
    });
    box.appendChild(q); box.appendChild(pop);
    grp.parentNode.insertBefore(box, grp.nextSibling);
    if (openNow) show(true);
    return true;
  }
  // ADR-429: once per gateway in this browser, after a registration that nobody pressed a button for. It stays until OK, also after a reload.
  var REG_NOTE_KEY = 'otgw-reg-note', regTold = false;   // regTold: on this page the user was told before the registration
  function regNoteGet() { try { return localStorage.getItem(REG_NOTE_KEY) || ''; } catch (e) { return ''; } }
  function regNoteSet(v) { try { localStorage.setItem(REG_NOTE_KEY, v); } catch (e) { } }
  function regNoteAdd(uid) { if (regNoteGet().split(' ')[1] === uid) return; regNoteSet('show ' + uid); regNoteDraw(uid); }
  function regNoteDraw(uid) {
    var old = document.getElementById('regNote'), at = document.getElementById('fsMismatch'); if (!at) return;
    var box = document.createElement('section'); box.id = 'regNote'; box.className = 'reg-note'; box.setAttribute('role', 'status');
    box.innerHTML = '<h3>' + locEsc(t('reg.note_title')) + '</h3>' + regBodyHtml('reg.note_intro', 'reg.note_stop') +
      '<div class="acts"><button type="button" class="tbtn">' + locEsc(t('reg.ok')) + '</button></div>';
    box.querySelector('button').addEventListener('click', function () { regNoteSet('done ' + uid); box.parentNode.removeChild(box); });
    if (old) old.parentNode.replaceChild(box, old); else at.parentNode.insertBefore(box, at.nextSibling);
  }
  // TASK-3955: the question comes back until this gateway has an answer (statisticsasked, in the gateway itself, so for every browser).
  // The browser only remembers that the card already opened by itself in this session: the page reloads after a restart or an update.
  var REG_OPEN_KEY = 'otgw-reg-opened', regOpened = false;
  function regOpenOnce() {
    try { if (sessionStorage.getItem(REG_OPEN_KEY)) regOpened = true; sessionStorage.setItem(REG_OPEN_KEY, '1'); } catch (e) { }
    var first = !regOpened; regOpened = true; return first;
  }
  // Not over a wizard or another card, not while the user types, and only where it can be seen.
  function regAskBlocked() {
    var a = document.activeElement, grp = updHdrGroup();
    return document.hidden || (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)) || (grp && grp.getBoundingClientRect().bottom < 0) || document.querySelector('.hdr-id.open') ||
      ['onbBack', 'satOnbBack', 'simBackdrop', 'rtelBackdrop', 'locDlg'].some(function (id) { return document.getElementById(id); });
  }
  function maybeRegAsk() {
    if (regByTel()) return;   // telemetry on locks registration; no choice here (ADR-429)
    if (document.getElementById('regAsk') || (setData.ui_onboarded && !regKnown(setData)) || telFlag(setData, 'statisticsasked')) return;   // answered, or a firmware without the keys
    // waiting is a look at the page, no request: the settings are not in yet, or a wizard or dialog is open
    if (!telFlag(setData, 'ui_onboarded') || regAskBlocked()) { setTimeout(maybeRegAsk, REG_ASK_AGAIN_MS); return; }
    regReadSettings().then(function () {   // another browser can have answered since this page was loaded
      if (telFlag(setData, 'statisticsasked') || regByTel()) return;
      if (regAskBlocked()) setTimeout(maybeRegAsk, REG_ASK_AGAIN_MS); else if (updHdrGroup() && !document.getElementById('regAsk')) regAsk(regOpenOnce());
    }, function () { setTimeout(maybeRegAsk, REG_ASK_AGAIN_MS); });
  }
  function regIdNow() { return rtel ? ('' + (rtel.id || '')) || '-' : ''; }   // '' = no health answer yet, '-' = the gateway has no ID
  function refreshRegCard() {
    var old = document.getElementById('setcard-reg'); if (!old || !old.parentNode) return;
    var had = old.contains(document.activeElement) ? document.activeElement.id : '';
    old.parentNode.replaceChild(old.parentNode.id === 'setcard-rtel' ? regInner() : regCard(), old);
    // a switch that is disabled while its choice is stored loses the focus: it gets it back, unless the user went to another control (TASK-3819)
    if (!had && !regBusy && regHadFocus && (!document.activeElement || document.activeElement === document.body)) had = 'regSwitch';
    if (!regBusy) regHadFocus = false;
    var f = had && document.getElementById(had); if (f) f.focus({ preventScroll: true });
  }
  function regCard() {
    var card = document.createElement('section'); card.className = 'set-group'; card.id = 'setcard-reg';
    fillRegBlock(card);
    return card;
  }
  // TASK-3940: the same registration block inside the Remote telemetry card (one card); #setcard-reg stays the block's id inside #setcard-rtel
  function regInner() {
    var card = document.createElement('div'); card.className = 'rtel-reg'; card.id = 'setcard-reg';
    fillRegBlock(card);
    return card;
  }
  function fillRegBlock(card) {
    function el(tag, cls, text, id) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; if (id) e.id = id; return e; }
    function row(label, node) { var d = el('div', 'rtel-row'); d.appendChild(el('span', 'rtel-k', label)); d.appendChild(node); card.appendChild(d); }
    var on = regShared(setData), locked = regByTel(), rep = setData.statisticsreported ? '' + setData.statisticsreported.value : '', id = regShownId = regIdNow();
    card.appendChild(el('h3', '', t('reg.card_title')));
    var lab = el('label', 'rtel-switch'), cb = el('input', '', '', 'regSwitch'); cb.type = 'checkbox'; cb.setAttribute('role', 'switch');
    cb.checked = regBusy && !locked ? regWant : on; cb.disabled = regBusy || locked;
    regShownTel = locked;
    lab.appendChild(cb); lab.appendChild(el('span', '', t('reg.switch'))); card.appendChild(lab);
    cb.addEventListener('change', function () {
      if (regBusy) return;
      var wasOn = regShared(setData); regHadFocus = document.activeElement === cb; regBusy = true; regWant = cb.checked; regErr = ''; cb.disabled = true;
      regAnswer(regWant, 'settings').catch(function (e) { regErr = regOffText(e, wasOn, regWant) || regFailText(e); }).then(function () { regBusy = false; refreshRegCard(); });
    });
    if (locked) { card.appendChild(el('p', 'cat-desc', t('reg.locked'), 'regLocked')); cb.setAttribute('aria-describedby', 'regLocked'); }
    card.appendChild(el('p', 'cat-desc', t('reg.card_hint')));
    if (regErr) { var er = el('p', 'sim-err', regErr); er.setAttribute('role', 'alert'); card.appendChild(er); }
    if (!regRel) withDeviceInfo(function (d) { var r = regRelease(d); if (r && !regRel) { regRel = r; setTimeout(refreshRegCard, 0); } });
    // st_held: no attempt is planned, for example when the gateway refused to store "off". The page does not send against that wish.
    // an older release in rep means that the report of this release still has to go out
    row(t('rtel.status_label'), el('span', 'rtel-v', !on ? t('reg.st_off') : rep && (!regRel || rep === regRel) ? t('reg.st_done', { version: rep }) : regSending ? t('rtel.state_on') : t(!regHeld() && (regTimer || regRun) ? 'reg.st_wait' : 'reg.st_held'), 'regStatus'));
    if (id) {
      var v = el('span', 'rtel-v');
      if (id === '-') v.appendChild(el('span', '', t('rtel.id_none'), 'regIdNone'));
      else {
        var cp = el('button', 'tbtn', t('rtel.id_copy'), 'regCopy'), cs = el('span', 'rtel-copystatus'); cp.type = 'button'; cp.style.marginLeft = '8px';
        cp.setAttribute('aria-label', t('rtel.id_copy_aria')); cs.setAttribute('role', 'status');
        cp.addEventListener('click', function () { rtelCopy(id, function (ok) { cs.textContent = t(ok ? 'rtel.id_copied' : 'rtel.id_copy_failed'); setTimeout(function () { cs.textContent = ''; }, 3000); }); });
        v.appendChild(el('code', '', id, 'regId')); v.appendChild(cp); v.appendChild(cs);
      }
      row(t('rtel.id_label'), v);
    }
    var more = el('button', 'sat-link', t('rtel.what_is_sent'), 'regMore'); more.type = 'button';
    more.addEventListener('click', function () { var b = document.createElement('div'); b.innerHTML = regBodyHtml('reg.intro_what'); showInfoDialog(t('reg.card_title'), b, 'regMore'); });
    card.appendChild(more);
    card.appendChild(el('p', 'cat-desc', t('reg.remove') + ' ' + t('reg.keep'), 'regRemove'));
  }

  // ---------- Remote telemetry card in Settings > System (ADR-299; contract: health.remote_telemetry + POST /v2/settings remotetelemetry) ----------
  // The device decides when to ask (health ask === true, see telAskNeeded); the card is the always-available switch and the facts:
  // status, the gateway ID with a copy button, consent date and release, the full text behind "What is sent".
  // Answers carry the consent contract: a No from the question is final (source "prompt"), a switch-off here is source "settings",
  // a Yes carries the version of the consent text the firmware accepts (RTEL_CONSENT_VERSION, 400 otherwise).
  var RTEL_CONSENT_VERSION = 1;   // version of the consent text; raise it together with the firmware constant when the text changes
  var rtel = null, rtelBusy = false, rtelWant = false, rtelErr = '', rtelNeedLoc = false, rtelHadFocus = false;   // rtelWant: the choice being sent, valid while rtelBusy
  // Robert, 2026-12-10 ("to avoid discussions with users"): a board without PSRAM has no Remote telemetry card at all. TASK-3214 had the card say
  // so (title + notice); now nothing is rendered, and a card that was shown goes away when health says psram false.
  function rtelCardShown() { return !!rtel && rtel.psram !== false; }
  function telBody(name, value, source) {
    var b = { name: name, value: value };
    if (name === 'remotetelemetry') { if (value === true) b.consentVersion = RTEL_CONSENT_VERSION; else if (source) b.source = source; }
    return b;
  }
  function applyRtel(r) {
    var had = !!rtel, shown = rtelCardShown();
    rtel = (r && typeof r === 'object') ? r : null;
    if (rtelCardShown() !== shown) locMounts.forEach(function (m) { m.rerender(); });   // TASK-3342: telemetry text follows the board
    if (rtel && typeof rtel.ask === 'boolean') maybeTelAsk();
    if (!rtelBusy && (had !== !!rtel || document.getElementById('setcard-rtel'))) refreshRtelCard();
    if (document.getElementById('telIdHint')) { showTelId(); rtelIdSync(); }
    if (regShownId !== regIdNow() || regShownTel !== regByTel()) refreshRegCard();   // TASK-3835: the ID came in; ADR-429: the lock follows telemetry
  }
  // the ID is filled into #telIdHint by showTelId once the card is in the page; this shows the copy button and hides the placeholder
  function rtelIdSync() {
    var none = document.getElementById('rtelIdNone'), cp = document.getElementById('rtelCopy');
    if (none) none.hidden = !!telId;
    if (cp) cp.hidden = !telId;
  }
  function refreshRtelCard() {
    var old = document.getElementById('setcard-rtel');
    if (old && !rtelCardShown()) {
      old.parentNode.removeChild(old);
      // TASK-3940: the registration block went with the merged card; it stays alone, as before
      if (regKnown(setData) && !document.getElementById('setcard-reg') && setActiveCat === 'system' && document.getElementById('setCols')) renderSettings();
      return;
    }
    if (old) {
      var had = old.contains(document.activeElement) ? document.activeElement.id : '';
      old.parentNode.replaceChild(rtelCard(), old);
      // TASK-3342: the new card keeps the keyboard focus. TASK-3819: a switch that is disabled while its choice is sent loses it, so it
      // gets it back when the answer is in, unless the user went to another control.
      if (!had && !rtelBusy && rtelHadFocus && (!document.activeElement || document.activeElement === document.body)) had = 'rtelSwitch';
      if (!rtelBusy) rtelHadFocus = false;
      var f = had && document.getElementById(had);
      if (f) f.focus({ preventScroll: true });
      return;
    }
    if (rtelCardShown() && setActiveCat === 'system' && document.getElementById('setCols')) renderSettings();
  }
  function rtelPost(value, source) {
    var ctl = (typeof AbortController === 'function') ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { ctl.abort(); }, 15000) : 0;
    return fetch(APIGW + 'v2/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(telBody('remotetelemetry', value, source)), signal: ctl ? ctl.signal : undefined })
      .then(function (r) { clearTimeout(timer); if (!r.ok) throw { http: r.status }; telAccepted(value); return r; },
            function () { clearTimeout(timer); throw { net: true }; });
  }
  function rtelReason(e) { return (e && e.http) ? t('rtel.reason_http', { status: e.http }) : t('rtel.reason_net'); }
  // The write is stored a moment later by the loop task: read health again after a short wait, not in the same breath.
  function rtelRefreshSoon() { setTimeout(function () { rtelBusy = false; fetchConn(); }, 1500); }
  var TEL_PARAS = [['dlg_intro'], ['dlg_why_lead', 'dlg_why'], ['dlg_sent_lead', 'dlg_sent'], ['dlg_masked_lead', 'dlg_masked'], ['dlg_kept_lead', 'dlg_kept'], ['dlg_where_lead', 'dlg_where'], ['dlg_choice_lead', 'dlg_choice']];
  // The approved consent text (draft 2, Robert 2026-11-26) as plain strings: [lead, body] per paragraph, lead empty for the intro.
  function telParas() { return TEL_PARAS.map(function (k) { return k.length === 2 ? [t('rtel.' + k[0]), t('rtel.' + k[1])] : ['', t('rtel.' + k[0])]; }); }
  // "What is sent" in Settings: the same text, read only, with a Close button and no answer.
  function showRtelInfo() {
    var b = document.createElement('div'); b.appendChild(telInfoNodes()); b.appendChild(telRegLine()); b.appendChild(telGuideLink());
    showInfoDialog(t('rtel.title'), b, 'rtelMore');
  }
  function showInfoDialog(title, body, backId) {   // backId: the link that opened it gets the focus back
    if (document.getElementById('rtelBackdrop')) return;
    var bd = document.createElement('div'); bd.id = 'rtelBackdrop'; bd.className = 'sim-backdrop';
    var m = document.createElement('div'); m.className = 'sim-modal rtel-modal';
    m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'rtelTitle'); m.tabIndex = -1;
    var h = document.createElement('h3'); h.id = 'rtelTitle'; h.textContent = title;
    body.className = 'rtel-body';
    var acts = document.createElement('div'); acts.className = 'acts';
    function closeDlg() { if (bd.parentNode) bd.parentNode.removeChild(bd); var back = document.getElementById(backId); if (back && back.focus) back.focus(); }
    var cl = document.createElement('button'); cl.className = 'primary'; cl.textContent = t('rtel.close');
    cl.addEventListener('click', closeDlg);
    // Esc closes; Tab stays inside (the one button and the dialog itself); focus returns to the link that opened it
    m.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeDlg();
      else if (e.key === 'Tab') { e.preventDefault(); if (document.activeElement === cl) m.focus(); else cl.focus(); }
    });
    bd.addEventListener('click', function (e) { if (e.target === bd) closeDlg(); });
    acts.appendChild(cl); m.appendChild(h); m.appendChild(body); m.appendChild(acts); bd.appendChild(m); document.body.appendChild(bd); cl.focus();
  }
  // The consent dialog for the Settings switch: the same text as showRtelInfo (telInfoNodes) with the same two answers as the question chip, No first.
  function showRtelConsent(onYes) {
    if (document.getElementById('rtelBackdrop')) return;
    var bd = document.createElement('div'); bd.id = 'rtelBackdrop'; bd.className = 'sim-backdrop';
    var m = document.createElement('div'); m.className = 'sim-modal rtel-modal';
    m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'rtelTitle'); m.tabIndex = -1;
    var h = document.createElement('h3'); h.id = 'rtelTitle'; h.textContent = t('rtel.title');
    var body = document.createElement('div'); body.className = 'rtel-body'; body.appendChild(telInfoNodes()); body.appendChild(telRegLine()); body.appendChild(telGuideLink());
    var acts = document.createElement('div'); acts.className = 'acts';
    function closeDlg() { if (bd.parentNode) bd.parentNode.removeChild(bd); var sw = document.getElementById('rtelSwitch'); if (sw && sw.focus) sw.focus(); }
    var no = document.createElement('button'); no.type = 'button'; no.id = 'rtelConsentNo'; no.textContent = t('rtel.no'); no.setAttribute('data-i18n', 'rtel.no');
    var yes = document.createElement('button'); yes.type = 'button'; yes.id = 'rtelConsentYes'; yes.textContent = t('rtel.yes'); yes.setAttribute('data-i18n', 'rtel.yes');   // same style as No
    no.addEventListener('click', closeDlg);
    yes.addEventListener('click', function () { closeDlg(); onYes(); });
    m.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeDlg();
      else if (e.key === 'Tab') { e.preventDefault(); var order = [no, yes], i = order.indexOf(document.activeElement); order[(i + (e.shiftKey ? order.length - 1 : 1)) % order.length].focus(); }
    });
    bd.addEventListener('click', function (e) { if (e.target === bd) closeDlg(); });
    acts.appendChild(no); acts.appendChild(yes); m.appendChild(h); m.appendChild(body); m.appendChild(acts); bd.appendChild(m); document.body.appendChild(bd); no.focus();
  }
  function rtelCopy(text, done) {
    function fallback() {
      var ta = document.createElement('textarea'); ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select(); var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(ta); done(ok);
    }
    // the device serves plain http: navigator.clipboard exists only in a secure context, so the textarea fallback is the normal path
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(function () { done(true); }, fallback); else fallback();
  }
  function rtelCard() {
    var r = rtel || {};
    var card = document.createElement('section'); card.className = 'set-group'; card.id = 'setcard-rtel';
    var h = document.createElement('h3'); h.textContent = t('rtel.card_title'); card.appendChild(h);
    var on = r.optin === 1;
    function row(label, node) {
      var d = document.createElement('div'); d.className = 'rtel-row';
      var l = document.createElement('span'); l.className = 'rtel-k'; l.textContent = label; d.appendChild(l);
      d.appendChild(node); card.appendChild(d); return d;
    }
    var lab = document.createElement('label'); lab.className = 'rtel-switch';
    var cb = document.createElement('input'); cb.type = 'checkbox'; cb.id = 'rtelSwitch'; cb.checked = rtelBusy ? rtelWant : on; cb.disabled = rtelBusy;
    var lt = document.createElement('span'); lt.textContent = t('rtel.toggle');
    lab.appendChild(cb); lab.appendChild(lt); card.appendChild(lab);
    // Off to On never posts by itself: the same consent text as the question and the wizard comes first (flip review S3), so a stored consent always
    // means the text was shown. A No (or Esc) leaves the switch off and posts nothing. Turning off stays direct.
    function rtelSwitch(value) {
      rtelBusy = true; rtelWant = value; rtelErr = '';
      var sw = document.getElementById('rtelSwitch') || cb;   // TASK-3819: a health answer may have redrawn the card while a dialog was open
      rtelHadFocus = document.activeElement === sw;
      sw.checked = value; sw.disabled = true;
      (value ? telOnFirst(function () { return rtelPost(true, 'settings'); }) : rtelPost(false, 'settings')).then(function () { refreshRegCard(); rtelRefreshSoon(); },
        function (e) { rtelBusy = false; rtelErr = telOnText(e); refreshRtelCard(); });
    }
    cb.addEventListener('change', function () {
      if (rtelBusy) return;
      if (cb.checked) {
        cb.checked = false; rtelNeedLoc = false;
        locGate(function () { showRtelConsent(function () { rtelSwitch(true); }); }, function () { rtelNeedLoc = true; refreshRtelCard(); });
        return;
      }
      rtelSwitch(false);
    });
    var hint = document.createElement('p'); hint.className = 'cat-desc'; hint.textContent = t('rtel.switch_hint'); card.appendChild(hint);
    card.appendChild(telRegLine()); card.lastChild.className = 'cat-desc';
    if (!on && telNeedsLoc()) { var nl = document.createElement('p'); nl.className = 'cat-desc'; nl.id = 'rtelLocHint'; if (rtelNeedLoc) nl.setAttribute('role', 'status'); nl.textContent = t(rtelNeedLoc ? 'rtel.loc_needed' : 'rtel.switch_loc_hint'); card.appendChild(nl); }
    if (rtelErr) { var er = document.createElement('p'); er.className = 'sim-err'; er.setAttribute('role', 'alert'); er.textContent = rtelErr; card.appendChild(er); }
    // status line: the device field state (off, connecting, connected, error); without it the line reads On or Off
    var st = r.state, stKey = on ? 'rtel.state_on' : 'rtel.state_off';
    if (on && st === 'connecting') stKey = 'rtel.state_connecting'; else if (on && st === 'connected') stKey = 'rtel.state_connected'; else if (on && st === 'error') stKey = 'rtel.state_error';
    var sv = document.createElement('span'); sv.id = 'rtelStatus'; sv.className = 'rtel-v'; sv.textContent = t(stKey); row(t('rtel.status_label'), sv);
    // the gateway ID: #telIdHint is filled by showTelId (health poll, TASK-3010); the copy button needs the raw ID
    var idv = document.createElement('span'); idv.className = 'rtel-v';
    var code = document.createElement('code'); code.className = 'shint hidden'; code.id = 'telIdHint'; idv.appendChild(code);
    var none = document.createElement('span'); none.id = 'rtelIdNone'; none.textContent = t('rtel.id_none'); idv.appendChild(none);
    var cp = document.createElement('button'); cp.type = 'button'; cp.className = 'tbtn'; cp.id = 'rtelCopy'; cp.textContent = t('rtel.id_copy'); cp.style.marginLeft = '8px'; cp.hidden = true;
    cp.setAttribute('aria-label', t('rtel.id_copy_aria'));
    var cs = document.createElement('span'); cs.id = 'rtelCopyStatus'; cs.className = 'rtel-copystatus'; cs.setAttribute('role', 'status'); cs.setAttribute('aria-live', 'polite');
    cp.addEventListener('click', function () {
      rtelCopy(telId, function (ok) {
        cs.textContent = ok ? t('rtel.id_copied') : t('rtel.id_copy_failed');
        setTimeout(function () { if (cs.isConnected) cs.textContent = ''; }, 3000);
      });
    });
    idv.appendChild(cp); idv.appendChild(cs);
    row(t('rtel.id_label'), idv);
    if (telId) { none.hidden = true; cp.hidden = false; }
    var hasAt = typeof r.consent_at === 'number' && r.consent_at > 0, hasVer = typeof r.consent_ver === 'number' && r.consent_ver > 0;   // consent_ver: integer text version, 0 = never consented
    if (on && (hasAt || hasVer)) {   // not shown after a switch-off: it would read as consent still on record
      var cv = document.createElement('span'); cv.id = 'rtelConsent'; cv.className = 'rtel-v';
      var ds = hasAt ? new Date(r.consent_at * 1000).toISOString().slice(0, 10) : '';   // YYYY-MM-DD, unambiguous
      cv.textContent = ds && hasVer ? t('rtel.consent_value', { date: ds, ver: r.consent_ver }) : (ds ? t('rtel.consent_value_date', { date: ds }) : t('rtel.consent_value_ver', { ver: r.consent_ver }));
      row(t('rtel.consent_label'), cv);
    }
    var more = document.createElement('button'); more.type = 'button'; more.className = 'sat-link'; more.id = 'rtelMore'; more.textContent = t('rtel.what_is_sent');
    more.addEventListener('click', showRtelInfo);
    card.appendChild(more);
    var dh = document.createElement('p'); dh.className = 'cat-desc'; dh.id = 'rtelDelete'; dh.textContent = t('rtel.delete_hint'); card.appendChild(dh);
    // TASK-3940: one card: the gateway registration block follows the remote telemetry controls when it applies
    if (regKnown(setData)) card.appendChild(regInner());
    return card;
  }

  // ---------- TASK-992: hide the Advanced > PIC sub-tab when no PIC is present ----------
  // OT-Direct boards (OTGW32) have no PIC firmware, so the PIC tab is dead there.
  function applyPicTabVisibility() {
    withDeviceInfo(function (d) {
      if (!d) return;   // snapshot unknown — keep the tab as-is rather than hide it on a failed fetch
      var isPic = (d.otcommandinterface === 'PIC');
      var btn = document.querySelector('#advTabs [data-adv="pic"]');
      var panel = document.getElementById('adv-pic');
      if (btn) btn.classList.toggle('hidden', !isPic);
      if (!isPic) {
        var wasActive = (btn && btn.classList.contains('active')) || (panel && panel.classList.contains('active'));
        if (panel) panel.classList.remove('active');
        if (wasActive && typeof showAdvTab === 'function') showAdvTab('debug');
      }
    });
  }

  // ---------- init ----------
  // TASK-2960 (spec T5 1): a strip that scrolls sideways shows an edge fade on the side with hidden content (data-overflow
  // end, start or both, styled by .hscroll in v2.css) and keeps its active item in view after a page or view change.
  function syncHScroll(el) {
    var max = el.scrollWidth - el.clientWidth, x = el.scrollLeft, st = '';
    if (max > 1) { var more = x < max - 1, before = x > 1; st = more && before ? 'both' : more ? 'end' : before ? 'start' : ''; }
    if (st) el.setAttribute('data-overflow', st); else el.removeAttribute('data-overflow');
  }
  function hscrollActiveIntoView(el) {   // sideways only: the page itself does not scroll
    var a = el.querySelector('.active, [aria-current="true"]'); if (!a) return;
    var ar = a.getBoundingClientRect(), er = el.getBoundingClientRect(), dx = 0;
    if (ar.left < er.left) dx = ar.left - er.left - 8; else if (ar.right > er.right) dx = ar.right - er.right + 8;
    if (!dx) return;
    var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (el.scrollTo) el.scrollTo({ left: el.scrollLeft + dx, behavior: calm ? 'auto' : 'smooth' }); else el.scrollLeft += dx;
  }
  function hscrollInit() {
    Array.prototype.forEach.call(document.querySelectorAll('.hscroll'), function (el) {
      var last = null;
      function sync() {
        var a = el.querySelector('.active, [aria-current="true"]');
        if (a && a !== last) { last = a; hscrollActiveIntoView(el); }
        syncHScroll(el);
      }
      el.addEventListener('scroll', function () { syncHScroll(el); }, { passive: true });
      window.addEventListener('resize', function () { syncHScroll(el); });
      if (window.ResizeObserver) new ResizeObserver(function () { syncHScroll(el); }).observe(el);
      if (window.MutationObserver) new MutationObserver(sync).observe(el, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class', 'aria-current'] });
      sync();
    });
  }
  function init() {
    initTheme();
    initI18n();   // TASK-1689
    hscrollInit();   // TASK-2960
    document.querySelectorAll('.seg').forEach(function (s) {
      s.addEventListener('click', function () { showPage(s.dataset.page); });
    });
    document.querySelectorAll('.vp-item').forEach(function (s) {
      s.addEventListener('click', function () { showDesign(s.dataset.design); closeViewMenu(); });
    });
    (function () {
      var btn = document.getElementById('viewPickBtn'), menu = document.getElementById('viewPickMenu');
      if (!btn || !menu) return;
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        var open = menu.classList.toggle('show');
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
      document.addEventListener('click', function (e) {
        if (!e.target.closest || !e.target.closest('#viewPick')) closeViewMenu();
      });
    })();
    // Monitor sub-tabs only (scoped so Advanced's own .subtab elements are wired separately).
    document.querySelectorAll('#page-monitor .subtab').forEach(function (s) {
      s.addEventListener('click', function () { showTab(s.dataset.tab, true); });
    });
    // TASK-982: Advanced sub-tabs (PIC / Debug / File System / System).
    document.querySelectorAll('#advTabs .subtab').forEach(function (s) {
      s.addEventListener('click', function () { showAdvTab(s.dataset.adv); });
    });
    // TASK-982: Advanced > System action buttons.
    document.querySelectorAll('#adv-system [data-act]').forEach(function (b) {
      b.addEventListener('click', function () { advAction(b.dataset.act); });
    });
    // TASK-982: Advanced > File System upload (button enables once a file is chosen).
    var fsFileInp = document.getElementById('fsFile');
    if (fsFileInp) fsFileInp.addEventListener('change', function () {
      var u = document.getElementById('fsUpload'); if (u) u.disabled = !(fsFileInp.files && fsFileInp.files.length);
    });
    var fsUpBtn = document.getElementById('fsUpload');
    if (fsUpBtn) fsUpBtn.addEventListener('click', fsDoUpload);

    // Monitor > Log controls
    var lp = document.getElementById('logPause');
    if (lp) lp.addEventListener('click', function () { logPaused = !logPaused; drawLogPause(); });
    var ls = document.getElementById('logSearch');
    if (ls) ls.addEventListener('input', function () { logSearch = ls.value; if (isMonitorLogVisible()) renderLog(); });
    // TASK-965: send raw OTGW command (button + Enter key)
    var ocs = document.getElementById('otCmdSend'), oci = document.getElementById('otCmdInput');
    if (ocs) ocs.addEventListener('click', sendOtgwCmd);
    if (oci) oci.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); sendOtgwCmd(); } });
    // TASK-970: Clear + Download (were rendered but unwired) + SAT-only / auto-download / stream chips
    var lcl = document.getElementById('logClear');
    if (lcl) lcl.addEventListener('click', function () { logBuf = []; logRecvTimes = []; renderLog(); });
    var ldl = document.getElementById('logDownload');
    if (ldl) ldl.addEventListener('click', downloadLog);
    var cso = document.getElementById('chipSatOnly');
    if (cso) cso.addEventListener('click', function () { logSatOnly = !logSatOnly; cso.classList.toggle('on', logSatOnly); if (isMonitorLogVisible()) renderLog(); });
    var ccp = document.getElementById('chipCapture');
    if (ccp) ccp.addEventListener('click', function () { toggleCapture(ccp); });
    var cad = document.getElementById('chipAutoDl');
    if (cad) cad.addEventListener('click', function () { toggleAutoDl(cad); });
    var cst = document.getElementById('chipStream');
    if (cst) { if (!window.showSaveFilePicker) cst.title = t('sat.stream_title'); cst.setAttribute('data-i18n-title', 'sat.stream_title'); cst.addEventListener('click', function () { toggleStream(cst); }); }
    var cs = document.getElementById('chipScroll');
    if (cs) cs.addEventListener('click', function () { setLogAutoScroll(!logAutoScroll); });
    var ct = document.getElementById('chipTs');
    if (ct) ct.addEventListener('click', function () { logShowTs = !logShowTs; ct.classList.toggle('on', logShowTs); if (isMonitorLogVisible()) renderLog(); });
    var vs = document.getElementById('valSearch');   // TASK-1223.14
    if (vs) vs.addEventListener('input', function () { valSearch = vs.value; if (isMonitorVisible('mvalues')) renderValues(); });
    ['valViewTable', 'valViewGrid'].forEach(function (id) {   // TASK-1823
      var c = document.getElementById(id); if (c) c.addEventListener('click', function () { setValView(id === 'valViewGrid' ? 'grid' : 'table'); });
    });
    setValView(valView);
    var ss = document.getElementById('statsSearch');
    if (ss) ss.addEventListener('input', function () { statsSearch = ss.value; if (isMonitorVisible('mstats')) renderStats(); });

    // Settings controls
    var setS = document.getElementById('setSearch');
    if (setS) setS.addEventListener('input', function () { setSearch = setS.value; renderSettings(); });
    var bSave = document.getElementById('btnSave'); if (bSave) bSave.addEventListener('click', saveSettings);
    var pcu = document.getElementById('picCheckUpd'); if (pcu) pcu.addEventListener('click', checkPicUpdate);   // TASK-972
    var bDisc = document.getElementById('btnDiscard'); if (bDisc) bDisc.addEventListener('click', discardSettings);
    var sSave = document.getElementById('satBtnSave'); if (sSave) sSave.addEventListener('click', saveSettings);         // TASK-1211
    var sDisc = document.getElementById('satBtnDiscard'); if (sDisc) sDisc.addEventListener('click', discardSettings);

    wireSat();   // TASK-986: bind SAT-page controls before the page is restored below
    // TASK-1128: the restore runs well before the first health poll says whether
    // a diagnose PIC is present, so a board reflashed back to gateway would drop
    // the user on a dead page. Let the poll re-open it if it is still warranted.
    var sp = localStorage.getItem('otgw-v2-page');
    if (sp === 'diagnose') sp = null;
    var hp = (window.location.hash || '').replace(/^#/, '');   // a deep link such as #credits opens that page
    if (['home', 'sat', 'monitor', 'settings', 'advanced', 'credits'].indexOf(hp) >= 0) sp = hp;
    showPage(sp || 'home');
    var sd = localStorage.getItem('otgw-v2-design'); showDesign(sd || 'a');
    renderConnStrip();
    tick();
    setInterval(tick, 1000);

    // Live OT data: connect the log WebSocket and render the active Home concept.
    connectWs();
    renderActive();

    // Connectivity: poll device health for the strip + connection map. Prefetch
    // settings once so the connectivity model knows which integrations are disabled
    // (MQTT off must read grey "Off", not a red "Disconnected", on the first Home
    // render — setData is otherwise empty until the Settings page is opened).
    // TASK-989: STAGGER the startup API calls. Firing them all at once (plus the
    // three big assets) is the parallel burst that collapses the S3 heap under
    // concurrent serving. Settings first (the connectivity model needs it), then
    // conn shortly after for the first strip render; the heavier device/info and
    // the seed/SAT/weather cluster trickle in behind (see below).
    fetchSettings();
    setTimeout(fetchConn, 400);
    every(fetchConn, 15000, TAB_PHASE_MS);   // TASK-1741: spread, see every()
    // TASK-990: surface newly discovered BLE + 1-Wire sensors as discovery toasts
    // (any page), via a gentle retrying scheduler that stays out of the boot burst.
    startDiscoveryPolling();
    // TASK-983/992: one delayed device/info fetch feeds BOTH the header identity
    // chips and the PIC-tab visibility (withDeviceInfo dedups + caches 8s).
    // TASK-1223.16: the same snapshot seeds the OT-Direct mode chip (otdmode) before the
    // first otdirect/status read.
    setTimeout(function () { applyPicTabVisibility(); initPicTabGate(); withDeviceInfo(function () { hdrStartFailed(); }); }, 1200);
    // TASK-991: on a bench setup (no boiler/thermostat on the bus, PIC board), offer
    // simulation mode once. Delayed past the boot burst so the bus state has settled.
    setTimeout(maybePromptSimulation, 12000);
    // TASK-2023: the GitHub version check (or its one-time question), well after the boot burst and the sim prompt.
    setTimeout(maybeUpdateCheck, 30000);
    setTimeout(fetchOtSupport, 2600);   // TASK-3489: the persisted support map, once, through the single-flight queue; the DHW fallback waits for it
    setTimeout(maybeRegAsk, REG_ASK_MS);   // TASK-3835: the one-time question, after the other two chips
    if (/^show /.test(regNoteGet())) regNoteDraw(regNoteGet().split(' ')[1]);
    regPlan(REG_START_MS);   // TASK-3835: the report after a firmware change, after the boot burst
    setTimeout(maybeTelAsk, 30000);   // TASK-2937: queued after maybeUpdateCheck, so an update chip goes first

    // TASK-984, TASK-3976: every [data-ovr-open] (the badges, the labels on Home, the number on the connection map) opens the
    // panel; a click elsewhere closes it, Escape too (TASK-3623), and the focus goes back to what opened it.
    document.addEventListener('click', function (e) {
      var p = document.getElementById('ovrPanel'); if (!p) return;
      var op = e.target.closest && e.target.closest('[data-ovr-open]');
      if (op) { toggleOvrPanel(op); return; }
      if (!p.classList.contains('show') || p.contains(e.target)) return;
      closeOvrPanel();
      var ob = ovrFocusTarget(); if (ob) focusAfterTapOutside(e, ob);
    });
    window.addEventListener('resize', function () { var p = document.getElementById('ovrPanel'); if (p && p.classList.contains('show')) placeOvrPanel(p); });
    document.addEventListener('keydown', function (e) {
      var on = document.activeElement;
      if ((e.key === 'Enter' || e.key === ' ') && on && on.id === 'cnOvr') { e.preventDefault(); toggleOvrPanel(on); return; }   // an svg group gives no click on a key
      var p = document.getElementById('ovrPanel'); if ((e.key !== 'Escape' && !(e.key === 'Tab' && on === p)) || !p || !p.classList.contains('show')) return;
      closeOvrPanel();   // Tab goes on from the opener
      var b = ovrFocusTarget(); if (b) b.focus({ preventScroll: true });
    });
    // TASK-3623: the header chips open their title text on tap.
    ['hdrSim', 'hdrTel'].forEach(function (id) {
      var chip = document.getElementById(id); if (!chip) return;
      chip.isChip = true;
      chip.setAttribute('aria-controls', 'shelp');
      chip.addEventListener('click', function () { chipHelp(chip); });
    });

    // P9 wiring -----------------------------------------------------------
    var bU = document.getElementById('bUp'); if (bU) bU.addEventListener('click', function () { stepTarget(0.5); });
    var bD = document.getElementById('bDown'); if (bD) bD.addEventListener('click', function () { stepTarget(-0.5); });
    document.querySelectorAll('#statsTable thead th').forEach(function (th, idx) {
      var cols = ['id', 'label', 'dir', 'interval', 'count', 'value'];
      th.style.cursor = 'pointer';
      th.addEventListener('click', function () {
        var col = cols[idx] || 'id';
        if (statsSort.col === col) statsSort.asc = !statsSort.asc; else { statsSort.col = col; statsSort.asc = true; }
        if (isMonitorVisible('mstats')) renderStats();
      });
    });
    document.querySelectorAll('#mgraph .tchip:not([id])').forEach(function (ch) {
      ch.addEventListener('click', function () {
        graphWindowMs = graphChipWindowMs(ch);   // TASK-1828: from data-win-ms, not the (translated) chip text
        if (graphWindowMs > 86400000 && gHistHours < 168 && gHistState !== 'loading') { gHistState = 'idle'; loadGraphHistory(); }   // TASK-1963
        document.querySelectorAll('#mgraph .tchip:not([id])').forEach(function (x) { x.classList.toggle('on', x === ch); });
        if (isMonitorVisible('mgraph')) renderGraph();
      });
    });
    document.querySelectorAll('#mgraph .tbtn').forEach(function (b) {
      if (/png/i.test(b.textContent)) b.addEventListener('click', exportPng);
      else if (/csv/i.test(b.textContent)) b.addEventListener('click', exportCsv);
    });
    var apng = document.getElementById('chipAutoPng');   // TASK-971
    if (apng) apng.addEventListener('click', function () { toggleAutoPng(apng); });
    var acsv = document.getElementById('chipAutoCsv');
    if (acsv) acsv.addEventListener('click', function () { toggleAutoCsv(acsv); });
    var cmk = document.getElementById('chipMarks');   // TASK-1821
    if (cmk) { cmk.classList.toggle('on', gMarksOn); cmk.addEventListener('click', function () { setGraphMarksOn(!gMarksOn); }); }
    // TASK-989: staggered (see the startup-burst note above) — seed/SAT/weather
    // trail the first-paint fetches one at a time instead of bursting together.
    setTimeout(fetchSeed, 2000); setTimeout(fetchSatStatus, 2800); setTimeout(fetchWeather, 3600);
    setInterval(function () { if (!ws || ws.readyState !== 1) seedThrottled(); }, 20000);
    // TASK-1223.14: Monitor > Values / PS=1 otmonitor poll (no request unless needed),
    // and the PS=1 check (asks device/time only after 15 s of socket silence).
    // TASK-1741: these two get the tab's phase as well, so two tabs on Monitor > Values do not
    // ask otmonitor (about half of all requests) in the same moment every 2 s.
    every(otmonTick, OTMON_POLL_MS, TAB_PHASE_MS % OTMON_POLL_MS);
    every(psCheckTick, 5000, TAB_PHASE_MS % 5000);
    setTimeout(devClockTick, 4400); every(devClockTick, 30000, TAB_PHASE_MS + 1250);   // TASK-1229, TASK-1741
    setTimeout(checkFsMismatch, 5200);
    every(fetchSatStatus, 30000, TAB_PHASE_MS + 7500);   // TASK-1741: spread, see every()
    every(fetchWeather, 60000, TAB_PHASE_MS + 22500);   // TASK-954: refresh weather-API OUTSIDE
    every(hiddenTick, HID_CHECK_MS, TAB_PHASE_MS);   // TASK-3854
    // TASK-1741: the pollers skip a hidden tab; the hidden round (TASK-3854) keeps the values of the graph fresh, the first
    // one 15 s after the hide. When the tab is shown after at least 15 s, the pollers are refreshed once, staggered like the
    // startup burst. The graph is drawn at once from the page's own samples; after a minute away the device history is
    // asked again, for what the browser did not let the page collect.
    var hiddenSince = 0;
    document.addEventListener('visibilitychange', function () {
      var now = Date.now();
      if (document.hidden) { wsHide(); hiddenSince = now; hidLastMs = now - HID_DUE_MS + HID_FIRST_MS; return; }
      wsShow();   // TASK-3731: before the 15 s shortcut, a short app switch can drop the socket too
      if (isMonitorVisible('mgraph')) renderGraph();
      if (now - hiddenSince >= 60000 || gHistFails) { hidTickMs = now; graphHistoryAgain(); }   // hidTickMs: a sleep in this time is covered, hiddenTick must not ask again
      if (now - hiddenSince < 15000) return;
      fetchConn();
      if (satPollTimer) setTimeout(fetchSatPage, 700);   // the SAT page asks sat/status itself
      else setTimeout(fetchSatStatus, 700);
      setTimeout(fetchWeather, 1400);
      setTimeout(function () { pollDallasDiscovery(0); }, 2100);
      if (blePollTimer) setTimeout(fetchBle, 2800);   // Settings > Sensors is open
    });

    // Hooks for later phases to attach live-data renderers.
    window.OTGWv2 = {
      APIGW: APIGW, showPage: showPage, showDesign: showDesign, showTab: showTab,
      model: model, renderActive: renderActive
    };
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
