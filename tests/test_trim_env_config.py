#!/usr/bin/env python3
"""TASK-2980: the esp32-combo-trim experiment env (mbedTLS trim through custom_sdkconfig) is wired up and cannot leak.

Robert chose option B on 2026-11-21: trim mbedTLS through custom_sdkconfig. That makes pioarduino rebuild the IDF
libraries (a long hybrid build), so it lives in an env of its own and is measured before anything changes in the release
env. This test guards the wiring, not the size (the size needs the build):
  a  esp32-combo-trim has custom_sdkconfig lines, all of the form CONFIG_MBEDTLS_*=y|n, and no dynamic-buffer option
     (poc.10: dynamic mbedTLS buffers crashed on .63; tests/test_tlsdyn_env_config.py guards the tlsdyn env)
  b  esp32-combo and esp32-combo-tlsdyn have NO custom_sdkconfig (the release env stays on the stock libraries)
  c  every key exists in the pinned libs' sdkconfig.h of the variant we build (qio_qspi): a typo in a Kconfig name would
     otherwise show only after a long build. Skipped when the libs are not installed (PLATFORMIO_CORE_DIR / ~/.pio-tlsdyn)
  d  the kept curves (P-256, P-384, X25519) are not switched off: the telemetry host chain and the TLS handshake need them
  e  build.py knows the target, maps it to the env, keeps the default size limit of 98 %, and `all` does not build it
Run: python tests/test_trim_env_config.py
"""
import configparser
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def env_cfg():
    cp = configparser.ConfigParser(interpolation=None, strict=False, inline_comment_prefixes=(";",))
    cp.read(ROOT / "platformio.ini", encoding="utf-8")
    return cp


def sdk_lines(cp, env):
    sect = cp[f"env:{env}"]
    return [ln.strip() for ln in sect.get("custom_sdkconfig", "").splitlines() if ln.strip()]


def pinned_sdkconfig_h():
    for base in (os.environ.get("PLATFORMIO_CORE_DIR"), str(Path.home() / ".pio-tlsdyn"), str(Path.home() / ".platformio")):
        if base:
            p = Path(base) / "packages" / "framework-arduinoespressif32-libs" / "esp32s3" / "qio_qspi" / "include" / "sdkconfig.h"
            if p.is_file():
                return p
    return None


class TrimEnv(unittest.TestCase):
    def test_a_trim_env_switches_only_mbedtls_options_and_no_dynamic_buffers(self):
        lines = sdk_lines(env_cfg(), "esp32-combo-trim")
        self.assertGreaterEqual(len(lines), 10, "the trim env carries its switches")
        for ln in lines:
            self.assertRegex(ln, r"^CONFIG_MBEDTLS_[A-Z0-9_]+=(y|n)$", ln)
            self.assertNotIn("DYNAMIC", ln, "poc.10: dynamic mbedTLS buffers crashed on .63")
        self.assertIn("CONFIG_MBEDTLS_TLS_CLIENT_ONLY=y", lines)

    def test_b_the_release_envs_stay_on_the_stock_libraries(self):
        cp = env_cfg()
        for env in ("esp32", "esp32-classic", "esp32-combo", "esp32-combo-tlsdyn"):
            self.assertEqual(sdk_lines(cp, env), [], f"{env} must not start a hybrid IDF rebuild")

    def test_c_every_key_exists_in_the_pinned_libs(self):
        h = pinned_sdkconfig_h()
        if h is None:
            self.skipTest("the pinned framework libs are not installed on this machine")
        text = h.read_text(encoding="utf-8", errors="replace")
        # options that are OFF in the variant have no #define: CLIENT_ONLY and the DTLS switch are alternatives/off,
        # so for them the generic sdkconfig (which lists unset symbols) is the reference
        generic = (h.parents[2] / "sdkconfig")
        generic_text = generic.read_text(encoding="utf-8", errors="replace") if generic.is_file() else ""
        for ln in sdk_lines(env_cfg(), "esp32-combo-trim"):
            key = ln.split("=")[0]
            on = f"#define {key} " in text
            known = on or f"{key}=" in generic_text or f"# {key} is not set" in generic_text
            self.assertTrue(known, f"{key} is not a known option in the pinned libs: a typo?")
            if ln.endswith("=n"):
                self.assertTrue(on, f"{key}=n would change nothing: it is already off in the qio_qspi variant")

    def test_d_the_kept_curves_stay_on(self):
        lines = sdk_lines(env_cfg(), "esp32-combo-trim")
        for keep in ("SECP256R1", "SECP384R1", "CURVE25519"):
            self.assertFalse(any(f"ECP_DP_{keep}_ENABLED" in ln for ln in lines), keep + " must stay enabled")

    def test_e_build_py_registers_the_target(self):
        import build
        self.assertIn("esp32-combo-trim", build.TARGETS)
        self.assertEqual(build.PIO_ENV_MAP["esp32-combo-trim"], "esp32-combo-trim")
        self.assertEqual(build.app_size_fail_limit("esp32-combo-trim"), [], "default limit of 98 %: getting under it is the point")
        src = (ROOT / "build.py").read_text(encoding="utf-8")
        self.assertIn("target not in (TLS_POC_TARGET, TRIM_TARGET)", src, "`all` must not build the experiment")


if __name__ == "__main__":
    unittest.main(verbosity=2)
