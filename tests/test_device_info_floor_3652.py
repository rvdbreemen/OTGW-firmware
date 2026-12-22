"""TASK-3652: the /api/v2/device/info floor comes from what the handler really allocates, not from the old 8192 B constant.

Bench .63, beta.705+84239ef: 3 of 7 boots had a largest free block of 7668 B (a fixed region, the same number on other builds and
boards) and device/info answered 503 on every call, because the handler refused below 8192 B. The handler needs one block that
holds the snapshot (std::make_shared<DeviceInfoSnap>, 3128 B in the beta.705 elf, gdb sizeof; it throws when it fails) and the
response's send buffer (ESPAsyncWebServer ASYNC_RESPONCE_BUFF_SIZE = 2 x CONFIG_LWIP_TCP_MSS 1436 = 2872 B), plus a 1024 B margin.

Compiles the REAL rule in restGateDiag.h on the host with those measured sizes: the floor is 7024 B, 7668 and 7024 are admitted,
7023 is refused; the old 8192 floor refuses 7668 (the bench failure). Mutants of the header (drop the send-buffer term, drop the
margin) go red. Source checks: restAPI.ino builds DEVICE_INFO_MIN_HEAP_BLOCK from deviceInfoFloor(sizeof(DeviceInfoSnap),
ASYNC_RESPONCE_BUFF_SIZE) with both static_asserts, the handler admits through deviceInfoAdmit() with that constant, and the 8192
define is gone; the beta.705 source fails that check. The boot samples of the largest block are set before startWiFi() and at the end
of setup() and are shown in device/info, /api/v2/debug/restgate and the telnet banner.
What it cannot reach: whether the allocations succeed on a real 7668 boot (bench: device/info 200 on a bad .63 boot, 20 reads).
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SNAP_705 = 3128      # gdb: print sizeof(DeviceInfoSnap), OTGW-firmware-esp32-combo-2.0.0-beta.705+84239ef.elf
SENDBUF = 2 * 1436   # ASYNC_RESPONCE_BUFF_SIZE = CONFIG_LWIP_TCP_MSS * 2 (WebResponseImpl.h:27, sdkconfig MSS 1436)

PROG = r"""
#include <cstdio>
#include "restGateDiag.h"
int main() {
  const unsigned f = deviceInfoFloor(%(snap)d, %(buf)d);
  std::printf("floor %%u\n", f);
  std::printf("admit7668 %%d admit7024 %%d admit7023 %%d\n", (int)deviceInfoAdmit(7668, f), (int)deviceInfoAdmit(7024, f), (int)deviceInfoAdmit(7023, f));
  std::printf("old8192_admit7668 %%d\n", (int)deviceInfoAdmit(7668, 8192));
  return 0;
}
"""


def run(header_text):
    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        (wd / "restGateDiag.h").write_text(header_text, encoding="utf-8")
        cpp = wd / "p.cpp"
        cpp.write_text(PROG % {"snap": SNAP_705, "buf": SENDBUF}, encoding="utf-8")
        exe = compile_cpp(cpp, wd / "p.exe")
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        return dict(ln.split(" ", 1) for ln in out.splitlines() if " " in ln) | {"raw": out}


def source_problems(rest_src):
    probs = []
    if re.search(r"#define\s+DEVICE_INFO_MIN_HEAP_BLOCK\s+8192", rest_src):
        probs.append("old 8192 define still present")
    if not re.search(r"static constexpr uint32_t DEVICE_INFO_MIN_HEAP_BLOCK = deviceInfoFloor\(\(uint32_t\)sizeof\(DeviceInfoSnap\), "
                     r"\(uint32_t\)ASYNC_RESPONCE_BUFF_SIZE\);", rest_src):
        probs.append("floor not built from sizeof(DeviceInfoSnap) and ASYNC_RESPONCE_BUFF_SIZE")
    if not re.search(r"static_assert\(DEVICE_INFO_MIN_HEAP_BLOCK >= sizeof\(DeviceInfoSnap\) \+ ASYNC_RESPONCE_BUFF_SIZE", rest_src):
        probs.append("missing static_assert: floor holds both allocations")
    if not re.search(r"static_assert\(DEVICE_INFO_MIN_HEAP_BLOCK <= 7168", rest_src):
        probs.append("missing static_assert: floor stays under the 7668 region")
    m = re.search(r"^void sendDeviceInfoV2\(\)\s*\{(.{0,300})", rest_src, re.S | re.M)
    if m is None or "if (!deviceInfoAdmit(platformMaxFreeBlock(), DEVICE_INFO_MIN_HEAP_BLOCK))" not in m.group(1):
        probs.append("handler does not admit through deviceInfoAdmit with the floor")
    return probs


class FloorRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hdr = (SRC / "restGateDiag.h").read_text(encoding="utf-8")
        cls.res = run(cls.hdr)

    def setUp(self):
        if self.res is None:
            self.skipTest("no host C++ compiler")

    def test_floor_is_snapshot_plus_send_buffer_plus_margin(self):
        self.assertEqual(self.res["floor"], "7024")

    def test_7668_and_7024_admitted_7023_refused(self):
        self.assertEqual(self.res["admit7668"], "1 admit7024 1 admit7023 0")

    def test_old_8192_floor_refuses_the_7668_boot(self):
        # the bench failure, kept as the red half of the evidence
        self.assertEqual(self.res["old8192_admit7668"], "0")

    def test_mutants_go_red(self):
        no_buf = self.hdr.replace("return snapBytes + sendBufBytes + DEVICE_INFO_FLOOR_MARGIN;", "return snapBytes + DEVICE_INFO_FLOOR_MARGIN;")
        no_margin = self.hdr.replace("return snapBytes + sendBufBytes + DEVICE_INFO_FLOOR_MARGIN;", "return snapBytes + sendBufBytes;")
        for name, mut in (("no send buffer", no_buf), ("no margin", no_margin)):
            self.assertNotEqual(mut, self.hdr, name)
            r = run(mut)
            self.assertNotEqual(r["floor"], "7024", name)
            self.assertNotEqual(r["admit7668"], "1 admit7024 1 admit7023 0", name)


class Source(unittest.TestCase):
    def test_rest_api_uses_the_measured_floor(self):
        s = (SRC / "restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(source_problems(s), [])

    def test_floor_constant_is_defined_after_the_snapshot_struct(self):
        s = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        self.assertLess(s.index("struct DeviceInfoSnap {"), s.index("static constexpr uint32_t DEVICE_INFO_MIN_HEAP_BLOCK"))
        self.assertLess(s.index("static constexpr uint32_t DEVICE_INFO_MIN_HEAP_BLOCK"), s.index("void sendDeviceInfoV2()"))

    def test_boot_samples_are_set_and_shown(self):
        ino = (SRC / "OTGW-firmware.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertRegex(ino, r"state\.heapdiag\.iBootBlkPreWifi = platformMaxFreeBlock\(\);[^\n]*\n\s*startWiFi\(")
        self.assertRegex(ino, r"bootHeapPhase\(PSTR\(\"wait-mqtt\"\)\);[^\n]*\n\s*state\.heapdiag\.iBootBlkSetupEnd = platformMaxFreeBlock\(\);")
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        for f in ('F("hd_boot_blk_prewifi")', 'F("hd_boot_blk_setupend")', 'F("boot_blk_prewifi")', 'F("boot_blk_setupend")'):
            self.assertIn(f, rest)
        net = (SRC / "networkStuff.ino").read_text(encoding="utf-8")
        self.assertIn("Boot heap: maxBlk before WiFi", net)


if __name__ == "__main__":
    unittest.main()
