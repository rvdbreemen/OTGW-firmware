/*
***************************************************************************
**  Program  : Ethernet.ino
**  Version  : v2.0.0-beta.774
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  W5500 SPI Ethernet support for OTGW32 (ESP32-S3).
**  Provides hardware detection, DHCP, and automatic WiFi↔Ethernet failover.
**
**  Guard: HAS_ETH_CAPABLE — only compiled on boards with W5500 hardware.
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE

#include <SPI.h>
#include <EthernetESP32.h>

// SPI bus instance (FSPI on ESP32-S3)
static SPIClass ethSPI(FSPI);

// W5500 driver + MAC address
// TASK-3628: no reset pin for the driver (its default -1), so it gives no pulse of its own; ethResetPulse() gives ours.
static W5500Driver w5500Driver(PIN_SPI_CS, PIN_SPI_INT);
static uint8_t ethMac[6] = {0};

// Network management state
static bool ethInitialized = false;
// Set when a mode transition to Ethernet occurred but the MQTT publish is still
// pending (MQTT reconnect is async; the publish fires on the next loopEthernet
// tick once the broker is confirmed connected).
static bool ethModePubPending = false;

//=======================================================================
// Derive a locally-administered MAC from the ESP32 eFuse MAC.
// Sets bit 1 of the first octet to mark it as local, ensuring it
// differs from the WiFi MAC while remaining unique per device.
//=======================================================================
static void deriveEthMAC() {
  uint64_t mac64 = ESP.getEfuseMac();
  for (int i = 0; i < 6; i++) {
    ethMac[5 - i] = (mac64 >> (8 * i)) & 0xFF;
  }
  ethMac[0] |= 0x02;  // locally-administered bit
}

//=======================================================================
// Start the Ethernet library ONCE and wait at most waitMs for link and address.
// Returns true when the link is up and the interface has an address.
// The first call installs the ESP-IDF W5500 driver, which resets the chip
// (RST pin + MR.RST) and polls VERSIONR for up to 100 ms before it accepts
// it; Ethernet.hardwareStatus() reports the outcome, cable or not.
//
// TASK-3641: the library's begin() runs once per boot. Called again on an interface that exists, begin(mac, timeout)
// runs config(INADDR_NONE) first, which stops the DHCP client: a bound lease is released, the DNS servers are
// cleared and DHCP starts over (tester capture 2026-12-21, fw 697: a DHCPRELEASE 2 s after the first ACK at boot).
// The DHCP client is started by the driver at link-up and keeps running, so after the one begin() this code only
// asks whether link and address are there. begin() gets timeout 0: the wait below is ours.
//=======================================================================
static bool ethBegun = false;

// TASK-3641: counters since boot for /api/v2/device/info. The boot is not on telnet (no client is connected yet), so
// these show afterwards what happened: eth_begins (library begin() calls, 1 on every healthy boot), eth_dns_renews
// (lease renew tries, 0 when the DNS table was never empty) and eth_dns_lost_at_switch (switches to the wire that
// found the DNS table at 0.0.0.0). Saturating, plain integers.
static uint16_t ethBeginCalls      = 0;
static uint16_t ethDnsRenewsTotal  = 0;
static uint16_t ethDnsLostAtSwitch = 0;
static uint16_t ethLinkBlips       = 0;   // TASK-3641: down samples on the wire that the debounce did not act on
static uint16_t ethDnsFromGotIp    = 0;   // TASK-3649: switches whose empty table was refilled from the got-IP copy
static uint32_t ethDnsRestoreMs    = 0;   // TASK-3649: last switch that needed renews: ms until a DNS server was back
static void ethCountUp(uint16_t &c) { if (c != 0xFFFF) c++; }

//=======================================================================
// TASK-3649: keep the DNS server of the Ethernet lease from the moment the address is bound. lwIP has ONE DNS table,
// and every reconnect of the WiFi station clears it (STAClass::connect() -> NetworkInterface::config(), arduino-esp32
// 3.3.5 STA.cpp:340, NetworkInterface.cpp:533-535). At boot a stored network that fails reconnects inside the 5 s
// before the poll takes the wire, so the switch found the table empty (tester, beta.702: a software reset and a power cycle).
// The Arduino got-IP event (EthernetESP32 1.0.2 Ethernet.cpp:195, :275 -> NetworkInterface.cpp:92, :305) runs in the
// "arduino_events" task. The read goes through the tcpip thread (esp_netif_get_dns_info, IDF 9bb7aa8
// esp_netif_lwip.c:2177), as from the loop. The callback stores only a non-zero server, in ethDnsKnown: one aligned
// 32-bit word that the loop task also writes, so the newest server seen is the one that is kept. A lease renewal with
// the same address posts no got-IP event; the loop then stores the server it brought. Static address: no lease, the
// callback stores nothing.
// Not covered, the renew below handles both: a clear between the DHCP ACK and the bind (the address conflict check,
// about 1 s), and a clear that lands before this callback reads (a station reconnect queued earlier, or the WiFi DHCP
// client start in the IDF event task); the callback then reads 0 and keeps nothing.
//=======================================================================
static volatile uint32_t ethDnsKnown = 0;   // the newest DNS server seen (TASK-3629), 0 = none; a plain word: an IPAddress takes 28 B
static void ethOnGotIp(arduino_event_t *ev) {
  if (!ev || ev->event_id != ARDUINO_EVENT_ETH_GOT_IP) return;
  if (settings.eth.bStaticIP) return;
  const uint32_t dns = (uint32_t)Ethernet.dnsServerIP();
  if (dns != 0) ethDnsKnown = dns;
}

// TASK-3641: link-loss debounce. The design proposal falls back to WiFi when the wire is lost for more than 5 s; the
// poll samples the link every 5 s, so one down sample is not 5 s of loss. The IDF reads the link from the W5500 PHY
// register every 2 s and a short down reading already drops the address (esp_netif_lwip.c:1848-1854); on link-up the
// IDF starts DHCP again by itself. Staying on the wire through one down sample loses nothing: while the link is down
// no interface carries traffic. Only the second consecutive down sample switches.
#define ETH_LINK_DOWN_SAMPLES 2
static uint8_t ethLinkDownSamples = 0;

// Link AND address, never the address alone: with a static address the library reports an address without a cable.
static bool ethLinkAndAddress() {
  return Ethernet.linkStatus() == LinkON && Ethernet.hasIP();
}

//=======================================================================
// TASK-3628 (ADR-364 point 5.2): the wire is held after a dead verdict. Its link never dropped, so loopEthernet() would be
// back on the dead wire within 5 s. The hold ends when the link goes down and comes up again (the cable was replugged)
// or at a restart; there is no timed return. DHCP is not blocked: the network stack starts it at every link-up.
// The poll samples every 5 s and would miss a quick replug, so the disconnect event is noted as well. It runs in the
// "arduino_events" task and only sets a flag.
//=======================================================================
static bool          ethWireHeld    = false;
static volatile bool ethLinkDropped = false;   // the link went down since the hold began
static void ethOnDisconnected(arduino_event_t *ev) {
  if (ev && ev->event_id == ARDUINO_EVENT_ETH_DISCONNECTED) ethLinkDropped = true;
}
bool ethWireIsHeld() { return ethWireHeld; }

// Called with every link sample of the poll. Returns true while nothing may switch back to the wire.
static bool ethHoldUpdate(bool linkUp) {
  if (!ethWireHeld) return false;
  if (!linkUp) ethLinkDropped = true;
  if (!linkUp || !ethLinkDropped) return true;
  ethWireHeld = false;
  DebugTln(F("Ethernet: cable was replugged, the wire may be used again"));
  return false;
}

// TASK-3628 (ADR-364 point 5.4): one reset pulse per boot, right before the driver starts. The W5500 needs RSTn low for
// at least 500 us and then 1 ms of rest; the pulse of the ESP-IDF driver is short and has no rest after it.
static void ethResetPulse() {
  pinMode(PIN_SPI_RST, OUTPUT);
  digitalWrite(PIN_SPI_RST, LOW);
  delayMicroseconds(600);
  digitalWrite(PIN_SPI_RST, HIGH);
  delayMicroseconds(1200);
}

static bool startEthernet(uint16_t waitMs) {
  if (!ethBegun) {
    ethBegun = true;
    ethCountUp(ethBeginCalls);
    Network.onEvent(ethOnGotIp, ARDUINO_EVENT_ETH_GOT_IP);   // TASK-3649: before begin(), so the first lease is seen
    Network.onEvent(ethOnDisconnected, ARDUINO_EVENT_ETH_DISCONNECTED);   // TASK-3628
    ethResetPulse();
    w5500Driver.setSPI(ethSPI);
    w5500Driver.setSpiFreq(10);  // 10 MHz
    w5500Driver.setPhyAddress(0);
    Ethernet.init(w5500Driver);

    if (settings.eth.bStaticIP) {
      // Static IP configuration
      IPAddress ip, gw, sn, dns;
      ip.fromString(settings.eth.sIPaddress);
      gw.fromString(settings.eth.sGateway);
      sn.fromString(settings.eth.sSubnet);
      dns.fromString(settings.eth.sDNS);
      // If DNS is 0.0.0.0, use gateway as DNS
      if (dns == IPAddress(0, 0, 0, 0)) dns = gw;
      Ethernet.begin(ethMac, ip, dns, gw, sn);   // waits up to 3 s for the link by itself
      DebugTf(PSTR("Ethernet: static IP=%s, GW=%s\r\n"),
              ip.toString().c_str(), gw.toString().c_str());
      waitMs = 0;
    } else {
      Ethernet.begin(ethMac, 0UL);   // DHCP; returns at once
    }
  }

  const uint32_t waitStart = millis();
  while (!ethLinkAndAddress() && (uint32_t)(millis() - waitStart) < waitMs) delay(10);

  if (!ethLinkAndAddress()) {
    DebugTln(F("Ethernet: no link or no address yet"));
    return false;
  }

  DebugTf(PSTR("Ethernet: IP=%s, link=UP\r\n"),
          Ethernet.localIP().toString().c_str());
  return true;
}

//=======================================================================
// TASK-3629: keep the Ethernet DNS server. lwIP has ONE DNS table for all interfaces, and a WiFi station (re)connect
// clears it (NetworkInterface::config() -> esp_netif dns_clear_servers), also when the entry came from the Ethernet
// DHCP. The unit then ran on the wire with DNS 0.0.0.0 until the DHCP renewal (tester capture 2026-12-21, fw 642).
// ethDnsRemember() keeps the server while it is set (a renewal with another server replaces it);
// ethDnsRestoreIfLost() puts it back when the table reads 0.0.0.0. Forgotten in switchToWiFi().
//=======================================================================
// Returns true when the table is empty but a server is known. At a switch to the wire that server came from the got-IP
// event (TASK-3649): switchToWiFi() cleared the word and the loop writes it only on the wire.
static bool ethDnsRemember() {
  const uint32_t dns = (uint32_t)Ethernet.dnsServerIP();
  if (dns == 0) return ethDnsKnown != 0;
  ethDnsKnown = dns;
  return false;
}
static bool ethDnsRestoreIfLost() {
  const uint32_t known = ethDnsKnown;
  if (known == 0) return false;
  if ((uint32_t)Ethernet.dnsServerIP() != 0) return false;
  Ethernet.setDnsServerIP(IPAddress(known));
  DebugTln(F("Ethernet: DNS server was cleared, restored"));
  return true;
}

//=======================================================================
// TASK-3641, schedule TASK-3649: on the wire with DHCP, an address, no DNS server and none remembered.
// The table can be emptied between the DHCP answer and the bind of the address (the got-IP copy is taken only at the
// bind), and then there is nothing to restore. Ask the server for the same lease again: its answer carries the DNS
// servers. A renew releases nothing and the address stays, so MQTT, the web UI and telnet keep running.
// Schedule per switch to the wire (Robert 2026-12-21: back within 60 s, sooner is better): the first try at the
// switch itself, then one try per 5 s poll pass while the table stays empty, for 60 s (12 tries). After that at most
// 3 more, a minute apart. A DHCP server that hands out no DNS server at all sees 15 renew requests per switch.
// LIMIT: this needs a server that answers. With no answer at all the unit stays on the wire without DNS; the
// counters (eth_dns_renews, eth_current_dns 0.0.0.0) show it.
//=======================================================================
static const uint32_t ETH_DNS_FAST_WINDOW_MS = 60000UL;   // the fast phase after the switch
static const uint32_t ETH_DNS_FAST_GAP_MS    = 4000UL;    // under the 5 s poll: one try per pass, never a skipped pass
static const uint32_t ETH_DNS_SLOW_GAP_MS    = 60000UL;
static const uint8_t  ETH_DNS_SLOW_MAX       = 3;
// One byte: static RAM is budgeted per byte (scripts/check_static_ram.py). At most 15 + 3 tries fit in 5 bits.
static struct {
  uint8_t tries   : 5;   // since the switch
  uint8_t slow    : 2;   // of those, after the fast phase (ETH_DNS_SLOW_MAX)
  uint8_t waiting : 1;   // renews started and no DNS server back yet
} ethDnsRenew = {0, 0, 0};
static uint32_t ethDnsSwitchMs    = 0;   // the switch to the wire
static uint32_t ethDnsRenewMarkMs = 0;   // the last try
static void ethDnsRenewReset() {
  ethDnsRenew    = {0, 0, 0};
  ethDnsSwitchMs = millis();
}
static void ethDnsRenewIfEmpty() {
  if (settings.eth.bStaticIP) return;                      // no lease to renew
  if ((uint32_t)Ethernet.dnsServerIP() != 0) {
    if (ethDnsRenew.waiting) {                             // the renew answer brought it back
      ethDnsRenew.waiting = 0;
      ethDnsRestoreMs = millis() - ethDnsSwitchMs;
      DebugTf(PSTR("Ethernet: DNS server back %lu ms after the switch\r\n"), (unsigned long)ethDnsRestoreMs);
    }
    return;
  }
  if (ethDnsKnown != 0) return;                            // a server was seen: ethDnsRestoreIfLost() handles it
  if (!ethLinkAndAddress()) return;
  const uint32_t now = millis();
  const bool fast = (uint32_t)(now - ethDnsSwitchMs) < ETH_DNS_FAST_WINDOW_MS;
  if (ethDnsRenew.tries > 0) {
    if ((uint32_t)(now - ethDnsRenewMarkMs) < (fast ? ETH_DNS_FAST_GAP_MS : ETH_DNS_SLOW_GAP_MS)) return;
    if (!fast && ethDnsRenew.slow >= ETH_DNS_SLOW_MAX) return;
  }
  if (!fast) ethDnsRenew.slow++;
  if (ethDnsRenew.tries == 0) ethDnsRestoreMs = 0;   // a new switch that needs renews: no stale time from the last one
  ethDnsRenewMarkMs = now;
  if (ethDnsRenew.tries < 31) ethDnsRenew.tries++;
  ethDnsRenew.waiting = 1;
  ethCountUp(ethDnsRenewsTotal);
  const bool sent = platformDhcpRenew(Ethernet.netif());
  DebugTf(PSTR("Ethernet: no DNS server from DHCP, lease renew %u, %lu s after the switch, %s\r\n"),
          (unsigned)ethDnsRenew.tries, (unsigned long)((now - ethDnsSwitchMs) / 1000UL), sent ? "asked" : "not sent");
}

//=======================================================================
// Switch from WiFi to Ethernet: disconnect WiFi, update state, restart services.
//=======================================================================
static void switchToEthernet() {
  DebugTln(F("Network: switching to Ethernet — disabling WiFi"));
  // Set mode FIRST so loopWifi() (gated on eMode) stops driving reconnects, then
  // power the radio down. WIFI_OFF also neutralizes the SDK setAutoReconnect(true)
  // set in startWiFi(); a bare WiFi.disconnect() would let auto-reconnect resurrect
  // the station and fight the wired link.
  state.net.eMode = NET_ETHERNET;
  if ((uint32_t)Ethernet.dnsServerIP() == 0) ethCountUp(ethDnsLostAtSwitch);   // TASK-3641: device/info counter
  const bool dnsFromCopy = ethDnsRemember();   // TASK-3629, TASK-3649: the table, else the copy taken at got-IP
  ethDnsRenewReset();                     // TASK-3649: the renew schedule counts per switch to the wire
  WiFi.setAutoReconnect(false);           // TASK-3629: no reconnect between the disconnect and WIFI_OFF (it clears the DNS table); switchToWiFi() turns it on again
  wifiLinkMarkSelf(WIFI_SELF_ETHERNET);   // TASK-1446: this drop is ours, not a field outage
  wifiRadioOff();                         // TASK-3723: ends mDNS first, startMDNS() below starts it again
  // TASK-3630: WIFI_OFF also took the SoftAP down, so forget the AP fallback a boot with stored but unreachable WiFi
  // started (startAPFallback()). Left set, device/info reported "AP Mode", the OLED kept the AP config page and
  // isNetworkUp() counted the dead AP while the unit ran on the wire.
  state.net.bAPFallback = false;
  state.net.sAPSSID[0] = '\0';
  state.net.bEthernetLink = true;
  ethInitialized = true;
  // TASK-3649: the radio is off, so nothing clears the DNS table any more. Put the server back now, or ask the lease
  // for it now: name lookups by the services started below work at once instead of after the next poll.
  if (ethDnsRestoreIfLost() && dnsFromCopy) ethCountUp(ethDnsFromGotIp);
  ethDnsRenewIfEmpty();
  // mDNS again, now that the radio is off: it looks its interfaces up afresh
  startMDNS(CSTR(settings.sHostname));
  // Restart MQTT and WebSocket on the new interface.
  // MQTT connect is async — actual broker connection happens in subsequent
  // handleMQTT() calls. Set a flag so loopEthernet() publishes the mode
  // topic on the next tick once the broker confirms the connection.
  startMQTT();
  startWebSocket();
  ethModePubPending = true;
}

//=======================================================================
// Switch from Ethernet to WiFi: re-enable WiFi, update state, restart services.
// Service restart happens in loopWifi() WIFI_RECONNECTED state once connected.
//=======================================================================
static void switchToWiFi() {
  DebugTln(F("Network: switching to WiFi — re-enabling radio"));
  state.net.eMode = NET_WIFI;
  state.net.bEthernetLink = false;
  ethInitialized = false;
  ethDnsKnown = 0;             // TASK-3629: another network may hand out another DNS server; the next lease brings its own
  // Symmetric undo of switchToEthernet()'s WIFI_OFF: power the station radio
  // back up and restore SDK auto-reconnect before begin(), otherwise begin()
  // does nothing while the radio is still off.
  WiFi.mode(WIFI_STA);
  wifiRadioOn();               // TASK-3718: the mode call returns at once after wifiRadioOff(), the radio needs its own start
  WiFi.setAutoReconnect(true);
  platformWifiPreferStrongestAp();
  applyWifiStaticIp();   // TASK-3713: as startWiFi() does. A full WIFI_OFF drops the fixed address, begin() would then start DHCP
  WiFi.begin();
  wifiStartFreshAttempt();     // TASK-3724
  // Note: MQTT/WebSocket restart happens in loopWifi()/WIFI_RECONNECTED once
  // the WiFi association is confirmed. Nothing can be published before that,
  // so loopEthernet() publishes the mode once MQTT is back (TASK-3724).
  ethModePubPending = true;
}

// TASK-3628 (ADR-364 point 5.2): leave a wire that was judged dead and hold it. The same switch as for a pulled cable.
void ethHoldWireAndUseWiFi() {
  ethLinkDropped = false;
  ethWireHeld    = true;
  switchToWiFi();
}

//=======================================================================
// initEthernet() — called once from setup() after I2C init.
// Same sequence as the OT-Thing reference (main.cpp setup()):
// 1. Starts the SPI bus and derives the MAC
// 2. Starts the W5500 driver and waits up to 1 s for link and address; the driver
//    install verifies the chip, so presence is known even without a cable
// 3. If cable is in and the address is there, switches away from WiFi;
//    otherwise loopEthernet() switches when it arrives (DHCP keeps running)
//=======================================================================
void initEthernet() {
  ethSPI.begin(PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI);
  deriveEthMAC();
  DebugTf(PSTR("Ethernet MAC: %02X:%02X:%02X:%02X:%02X:%02X\r\n"),
          ethMac[0], ethMac[1], ethMac[2], ethMac[3], ethMac[4], ethMac[5]);

  bool linkReady = startEthernet(1000);
  state.hw.bEthernetPresent = (Ethernet.hardwareStatus() == EthernetHardwareFound);
  DebugTf(PSTR("Ethernet: W5500 %s\r\n"),
          state.hw.bEthernetPresent ? "found" : "not found");
  if (!state.hw.bEthernetPresent) return;

  if (linkReady) {
    switchToEthernet();
  } else {
    DebugTln(F("Ethernet: W5500 present, no link or address yet, staying on WiFi"));
  }
}

//=======================================================================
// loopEthernet() — called from doBackgroundTasks(), every 5 seconds.
// Monitors link state and handles automatic WiFi↔Ethernet failover.
// Self-guarded: returns immediately if no W5500 hardware.
//
// Transition logic:
//   WiFi active + link up + address → switchToEthernet() (publishes "ethernet"), not while the wire is held (TASK-3628)
//   Ethernet active + cable lost  → switchToWiFi()             (publishes "wifi" via loopWifi/RECONNECTED)
//=======================================================================
void loopEthernet() {
  if (!state.hw.bEthernetPresent) return;

  DECLARE_TIMER_SEC(timerEthCheck, 5, CATCH_UP_MISSED_TICKS);
  if (!DUE(timerEthCheck)) return;

  // Drain the pending mode publish once MQTT has reconnected
  if (ethModePubPending && state.mqtt.bConnected) {
    sendMQTTData(F("otgw-firmware/network/mode"), state.net.eMode == NET_ETHERNET ? F("ethernet") : F("wifi"), true);
    ethModePubPending = false;
  }

  bool linkUp = (Ethernet.linkStatus() == LinkON);
  state.net.bEthernetLink = linkUp;
  if (linkUp) {
    if (ethLinkDownSamples > 0 && ethLinkDownSamples < ETH_LINK_DOWN_SAMPLES && state.net.eMode == NET_ETHERNET) {
      ethCountUp(ethLinkBlips);
      DebugTln(F("Ethernet: link back after one check, stayed on the wire"));
    }
    ethLinkDownSamples = 0;
  } else {
    if (ethLinkDownSamples < 0xFF) ethLinkDownSamples++;
    if (ethLinkDownSamples == 1 && state.net.eMode == NET_ETHERNET) {
      DebugTln(F("Ethernet: link down at one check, waiting for the next before falling back"));
    }
  }

  const bool held = ethHoldUpdate(linkUp);   // TASK-3628
  if (linkUp && !held && state.net.eMode == NET_WIFI) {
    // TASK-3641: link is up, so switch as soon as the interface has an address. Nothing is started here and nothing
    // waits: the DHCP client runs since the link came up (a static address is set since boot).
    if (Ethernet.hasIP()) {
      DebugTln(F("Ethernet: link and address ready"));
      switchToEthernet();
    }
  } else if (!linkUp && state.net.eMode == NET_ETHERNET && ethLinkDownSamples >= ETH_LINK_DOWN_SAMPLES) {
    // Cable unplugged (down at two checks in a row, TASK-3641): fall back to WiFi.
    DebugTln(F("Ethernet: link lost, falling back to WiFi"));
    switchToWiFi();
  }

  // Keep DHCP lease alive when on Ethernet
  // TASK-3628: the DNS reads below enter the lwIP thread and wait for it without a limit, so not while it owes an answer.
  if (state.net.eMode == NET_ETHERNET && !linkLwipSlow()) {
    Ethernet.maintain();
    ethDnsRemember();        // TASK-3629
    ethDnsRestoreIfLost();
    ethDnsRenewIfEmpty();    // TASK-3641, schedule TASK-3649
  }
}

//=======================================================================
// getEthernetIPString() / getEthernetMACString()
// Helpers called by restAPI.ino when on Ethernet to show the correct IP/MAC.
//=======================================================================
String getEthernetIPString() {
  return Ethernet.localIP().toString();
}

String getEthernetMACString() {
  char buf[18];
  snprintf_P(buf, sizeof(buf), PSTR("%02X:%02X:%02X:%02X:%02X:%02X"),
             ethMac[0], ethMac[1], ethMac[2], ethMac[3], ethMac[4], ethMac[5]);
  return String(buf);
}

// TASK-3628 U1b: what the dead-link check in networkStuff.ino needs from the wired interface.
// The gateway in lwIP byte order (0 when there is none) and the interface handle for the probe bind.
uint32_t linkProbeWiredGateway() {
  return ethInitialized ? static_cast<uint32_t>(Ethernet.gatewayIP()) : 0;
}

esp_netif_t *linkProbeWiredNetif() {
  return ethInitialized ? Ethernet.netif() : nullptr;
}

// TASK-3628: the part of the dead-link record that this file knows. Status bits and counters only: no DNS read.
void linkDeadFillWired(LinkDeadEntry &e) {
  if (Ethernet.linkStatus() == LinkON) e.flags |= LINK_DEAD_F_LINK;
  if (Ethernet.hasIP()) e.flags |= LINK_DEAD_F_ADDRESS;
  e.ethBegins       = ethBeginCalls;
  e.dnsRenews       = ethDnsRenewsTotal;
  e.dnsLostAtSwitch = ethDnsLostAtSwitch;
  e.linkBlips       = ethLinkBlips;
}

// TASK-3628: the chip registers for the record. The library call takes the SPI lock that the driver takes for each
// transfer, so it cuts through nothing, but it waits for that lock without a limit: linkChipMayRead() first. EthernetESP32
// 1.0.2 returns ESP_OK (0) as a bool, so false means no error (utility/W5500Driver.cpp); check this at a library update.
void linkDeadReadChip(LinkDeadChip &c) {
  linkChipRead(c, [](uint32_t offset, uint32_t control, void *data, uint32_t size) {
    return w5500Driver.read(offset, control, data, size);
  });
}

#endif // HAS_ETH_CAPABLE

/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
*
****************************************************************************
*/
