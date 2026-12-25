#!/usr/bin/env python3
"""TASK-3135 AC3: the telemetry ID cannot be derived back to the MAC by a reader of the stored data.

The ID is the first 50 bits of SHA-256(MAC || a 16-byte random secret kept in NVS "telemetry"/"idsalt"), base32
(TASK-3010, RemoteTelemetryPolicy.h). A reader of PocketBase sees the ID, never the secret. So a reader who guesses the
exact MAC (the worst case: the vendor prefix is public, the rest is 24 bits) can only confirm the guess if the ID can be
computed from the MAC alone. This test compiles the REAL remoteTelemetryIdentity() (cut from RemoteTelemetryDevice.h)
and the REAL rtel::telemetryIdFromDigest() (RemoteTelemetryPolicy.h) on the host, with a real SHA-256 and a Preferences
stub, and checks:
  a  the ID equals base32(SHA-256(MAC || the secret stored in NVS))[:10] (the formula of TASK-3010 holds)
  b  the ID differs from every derivation from the MAC alone: SHA-256(MAC), SHA-256(MAC || 16 zero bytes), the MAC hex
  c  the secret is random: two units with the same MAC and different random streams get different secrets and IDs
  d  the secret never leaves remoteTelemetryIdentity(): "idsalt" occurs in src/OTGW-firmware only there and in the one
     prefs.remove() of the opt-out reset, and the identity function writes the secret to no global
Each mutant of the identity function must fail exactly the checks it breaks (without the secret the ID no longer
follows the formula, equals a MAC-only value and is the same on every unit with that MAC):
  no-secret-bytes   the digest input takes zeros instead of the secret      -> a, b, c
  mac-only-digest   SHA-256 runs over the MAC only                           -> a, b, c
  constant-secret   the secret is not random                                 -> c
  secret-to-global  the secret is copied into a global (a path out)          -> d
Not covered here: the upload bodies themselves (they carry remoteTelemetryUid and remoteTelemetrySecret, read by
tests/test_remote_telemetry_privacy_wiring.py and the code review of TASK-3135); a unit on the bench.
Run: python tests/test_remote_telemetry_id_not_from_mac.py
"""
import base64
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

FW = HERE.parent / "src" / "OTGW-firmware"
DEVICE_H = FW / "RemoteTelemetryDevice.h"
POLICY_H = FW / "RemoteTelemetryPolicy.h"
MAC = bytes.fromhex("ac276ece45d8")

PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>
#include <map>
#define PSTR(s) (s)
#define snprintf_P snprintf
static std::map<std::string, std::string> g_nvs;
static uint32_t g_rand = 1;
// TASK-3833: the salt is read and written with the nvs_* calls, the secret with Preferences; one store.
typedef int esp_err_t; typedef int nvs_handle_t;
enum { ESP_OK = 0, ESP_ERR_NVS_NOT_FOUND = 0x1102, NVS_READWRITE = 1 };
#define DebugTf(...) ((void)0)
static esp_err_t nvs_open(const char *, int, nvs_handle_t *h) { *h = 1; return ESP_OK; }
static void nvs_close(nvs_handle_t) {}
static esp_err_t nvs_commit(nvs_handle_t) { return ESP_OK; }
static esp_err_t nvs_get_blob(nvs_handle_t, const char *k, void *b, size_t *n) {
  auto it = g_nvs.find(k);
  if (it == g_nvs.end()) return ESP_ERR_NVS_NOT_FOUND;
  *n = it->second.size(); memcpy(b, it->second.data(), *n); return ESP_OK;
}
static esp_err_t nvs_set_blob(nvs_handle_t, const char *k, const void *b, size_t n) { g_nvs[k] = std::string((const char *)b, n); return ESP_OK; }
struct Preferences {
  bool begin(const char *, bool) { return true; }
  void end() {}
  size_t getString(const char *key, char *value, size_t maxLen) {
    auto it = g_nvs.find(key);
    if (it == g_nvs.end() || it->second.size() + 1 > maxLen) return 0;
    memcpy(value, it->second.c_str(), it->second.size() + 1);
    return it->second.size() + 1;
  }
  size_t putString(const char *key, const char *value) { g_nvs[key] = value; return strlen(value); }
  size_t getBytes(const char *key, void *buf, size_t maxLen) {
    auto it = g_nvs.find(key);
    if (it == g_nvs.end() || it->second.size() != maxLen) return 0;
    memcpy(buf, it->second.data(), maxLen);
    return maxLen;
  }
  size_t putBytes(const char *key, const void *buf, size_t len) { g_nvs[key] = std::string((const char *)buf, len); return len; }
};
// A plain SHA-256 (FIPS 180-4), so the ID can be checked against Python's hashlib.
static const uint32_t K256[64] = {
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,
  0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,
  0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,
  0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,
  0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,
  0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static uint32_t ror(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
static void mbedtls_sha256(const uint8_t *in, size_t n, uint8_t *out, int) {
  uint32_t h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
  std::string m((const char *)in, n);
  m += (char)0x80;
  while (m.size() % 64 != 56) m += (char)0;
  uint64_t bits = (uint64_t)n * 8;
  for (int i = 7; i >= 0; i--) m += (char)(bits >> (i * 8));
  for (size_t off = 0; off < m.size(); off += 64) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++)
      w[i] = ((uint32_t)(uint8_t)m[off + 4 * i] << 24) | ((uint32_t)(uint8_t)m[off + 4 * i + 1] << 16) |
             ((uint32_t)(uint8_t)m[off + 4 * i + 2] << 8) | (uint32_t)(uint8_t)m[off + 4 * i + 3];
    for (int i = 16; i < 64; i++) {
      uint32_t s0 = ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ (w[i - 15] >> 3);
      uint32_t s1 = ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
    for (int i = 0; i < 64; i++) {
      uint32_t t1 = hh + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & f) ^ (~e & g)) + K256[i] + w[i];
      uint32_t t2 = (ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
      hh = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
    }
    h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
  }
  for (int i = 0; i < 8; i++) { out[4 * i] = h[i] >> 24; out[4 * i + 1] = h[i] >> 16; out[4 * i + 2] = h[i] >> 8; out[4 * i + 3] = h[i]; }
}
static void remoteTelemetryScrubWordsInit() {}
static void platformGetMacAddress(uint8_t *mac) { const uint8_t m[6] = {0xac, 0x27, 0x6e, 0xce, 0x45, 0xd8}; memcpy(mac, m, 6); }
static uint32_t platformHardwareRandom() { g_rand = g_rand * 1664525u + 1013904223u; return g_rand; }
static char remoteTelemetryUid[18] = "";
static char remoteTelemetrySecret[33] = "";
static uint8_t g_leak[16];   // only a mutant writes here
"""

MAIN = r"""
int main(int argc, char **argv) {
  g_rand = argc > 1 ? (uint32_t)strtoul(argv[1], nullptr, 10) : 1u;
  remoteTelemetryIdentity();
  const std::string &s = g_nvs["idsalt"];
  printf("uid %s salt ", remoteTelemetryUid);
  for (unsigned char c : s) printf("%02x", c);
  int leaked = 0;
  for (size_t i = 0; i < sizeof(g_leak); i++) leaked |= g_leak[i];
  printf(" leak %d\n", leaked ? 1 : 0);
  return 0;
}
"""


def b32id(digest):
    return base64.b32encode(digest).decode().lower()[:10]


def policy_source():
    pol = POLICY_H.read_text(encoding="utf-8").replace("\r\n", "\n")
    i = pol.index("static const size_t TELEMETRY_ID_LEN")
    return "namespace rtel {\n" + pol[i:pol.index("\n}\n", i) + 3] + "}\n"


def identity_source(text):
    text = text.replace("\r\n", "\n")
    start = text.index("static bool remoteTelemetryMakeId() {")     # TASK-3833: the ID part, then the rest
    return text[start:text.index("\n}\n", text.index("static void remoteTelemetryIdentity() {")) + 3]


def build(identity_text):
    """Compile the identity function once; return the exe path and its work dir, or None without a host compiler."""
    work = Path(tempfile.mkdtemp(prefix="idmac_"))
    (work / "main.cpp").write_text(PRELUDE + policy_source() + identity_text + MAIN, encoding="utf-8")
    exe = hostcc.compile_cpp(work / "main.cpp", work / "t.exe", std="c++20")
    return (exe, work) if exe else None


def run(exe, seed):
    out = subprocess.run([str(exe), str(seed)], capture_output=True, text=True, timeout=60).stdout.split()
    return dict(zip(out[0::2], out[1::2]))


def idsalt_uses(src_dir):
    """Every line in src_dir/*.{h,ino,cpp} that names the NVS key "idsalt"."""
    hits = []
    for p in sorted(src_dir.iterdir()):
        if p.suffix in (".h", ".ino", ".cpp"):
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if '"idsalt"' in line:
                    hits.append((p.name, n, line.strip()))
    return hits


def check(identity_text, src_hits=None):
    """Run checks a-d on one copy of the identity function; return the set of failed check letters."""
    built = build(identity_text)
    if built is None:
        return None
    exe, work = built
    try:
        r1, r2 = run(exe, 1), run(exe, 7)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    failed = set()
    salt = bytes.fromhex(r1["salt"])
    if len(salt) != 16 or r1["uid"] != b32id(hashlib.sha256(MAC + salt).digest()):
        failed.add("a")
    mac_only = {b32id(hashlib.sha256(MAC).digest()), b32id(hashlib.sha256(MAC + bytes(16)).digest()),
                MAC.hex()[:10], MAC.hex().upper()[:10]}
    if r1["uid"] in mac_only or r2["uid"] in mac_only:
        failed.add("b")
    if r1["salt"] == r2["salt"] or r1["uid"] == r2["uid"]:
        failed.add("c")
    # d: the secret has no path out of the identity function.
    if r1["leak"] != "0":
        failed.add("d")
    if src_hits is not None:
        allowed = [h for h in src_hits if h[0] == "RemoteTelemetryDevice.h" and
                   (h[2].startswith("removed = prefs.remove(\"idsalt\")") or "_blob(nvs, \"idsalt\", salt, " in h[2])]
        if len(src_hits) != len(allowed) or len(allowed) != 3:
            failed.add("d")
    return failed


MUTANTS = [
    ("no-secret-bytes", "memcpy(in + sizeof(mac), salt, sizeof(salt));", "memset(in + sizeof(mac), 0, sizeof(salt));", {"a", "b", "c"}),
    ("mac-only-digest", "mbedtls_sha256(in, sizeof(in), digest, 0);", "mbedtls_sha256(in, sizeof(mac), digest, 0);", {"a", "b", "c"}),
    ("constant-secret", "const uint32_t r = platformHardwareRandom();", "const uint32_t r = 0x5a5a5a5au;", {"c"}),
    ("secret-to-global", "rtel::telemetryIdFromDigest(digest, remoteTelemetryUid);",
     "rtel::telemetryIdFromDigest(digest, remoteTelemetryUid);\n  memcpy(g_leak, salt, sizeof(g_leak));", {"d"}),
]


class TelemetryIdNotFromMac(unittest.TestCase):
    def test_real_identity_passes_every_check(self):
        text = DEVICE_H.read_text(encoding="utf-8")
        hits = idsalt_uses(FW)
        failed = check(identity_source(text), hits)
        if failed is None:
            self.skipTest("no host C++ compiler")
        self.assertEqual(failed, set(), f"failed checks {sorted(failed)}; idsalt uses: {hits}")

    def test_each_mutant_fails_exactly_its_check(self):
        real = identity_source(DEVICE_H.read_text(encoding="utf-8"))
        for name, old, new, expect in MUTANTS:
            with self.subTest(mutant=name):
                self.assertEqual(real.count(old), 1, f"{name}: anchor not found once")
                failed = check(real.replace(old, new))
                if failed is None:
                    self.skipTest("no host C++ compiler")
                self.assertEqual(failed, expect, name)

    def test_an_extra_idsalt_reader_is_caught(self):
        hits = idsalt_uses(FW) + [("restAPI.ino", 1, 'prefs.getBytes("idsalt", buf, 16);')]
        failed = check(identity_source(DEVICE_H.read_text(encoding="utf-8")), src_hits=hits)
        if failed is None:
            self.skipTest("no host C++ compiler")
        self.assertEqual(failed, {"d"})


if __name__ == "__main__":
    unittest.main()
