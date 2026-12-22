#!/usr/bin/env python3
"""TASK-3472 and TASK-3683: one ledger name for every reader, and a second copy that is compared.   python tests/test_ledger_backup.py"""
import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name + "_t", REPO / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LB, BL, BP = load("ledger_backup"), load("buildledger"), load("beta_publish")
LABEL, FULL = "2.0.0-beta.440", "2.0.0-beta.440+1d0c5e4"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dest, self.build = (Path(tmp.name) / n for n in ("_builds", "nas", "build"))
        for d in (self.src, self.dest, self.build):
            d.mkdir()
        env = mock.patch.dict(os.environ, {"OTGW_BUILD_LEDGER_DIR": str(self.src), "OTGW_BUILD_LEDGER": "1"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("OTGW_LEDGER_BACKUP_DIR", None)

    def run_tool(self, *a):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = LB.main(list(a))
        return rc, out.getvalue() + err.getvalue()


class OneName(Case):
    def test_a_bare_label_finds_the_ledger_with_the_githash(self):
        BL.open_ledger(FULL)
        self.assertEqual(BL.ledger_path(LABEL).name, FULL + ".md")
        self.assertIsNotNone(BL.add(LABEL, "me", "note", "written through the bare name"))
        self.assertEqual(len(BL.read_rows(self.src / (FULL + ".md"))), 1)
        self.assertEqual([p.name for p in self.src.glob("*.md")], [FULL + ".md"], "no second ledger under the bare name")

    def test_two_builds_of_one_label_need_the_githash_or_the_reservation(self):
        BL.open_ledger(FULL)
        BL.open_ledger(LABEL + "+abcdef1")
        self.assertFalse(BL.ledger_path(LABEL).exists())
        BL.reserve(LABEL, "lane", githash="abcdef1")
        self.assertEqual(BL.ledger_path(LABEL).stem, LABEL + "+abcdef1")

    def test_a_longer_number_is_another_build(self):
        BL.open_ledger("2.0.0-beta.4400+1d0c5e4")
        self.assertFalse(BL.ledger_path(LABEL).exists())

    def test_beta_publish_reads_the_ledger_of_the_build_it_publishes(self):
        BL.open_ledger(FULL)
        BL.open_ledger(LABEL + "+abcdef1")
        for name in BP.asset_names(FULL).values():
            (self.build / name).write_bytes(b"x")
        self.assertEqual(BP.build_ledger_name(self.build, LABEL), FULL)
        self.assertEqual(BP.build_ledger_name(self.build.parent / "none", LABEL), LABEL)


class Backup(Case):
    def filled(self):
        (self.src / "_backup_dir.txt").write_text(str(self.dest) + "\n")
        BL.open_ledger(FULL)
        old = self.src / "archive" / "2026"
        old.mkdir(parents=True)
        (old / "2.0.0-beta.400+aaaaaaa.md").write_text("old ledger\n")

    def test_without_a_place_it_says_so(self):
        BL.open_ledger(FULL)
        rc, text = self.run_tool()
        self.assertEqual(rc, 2)
        self.assertIn("no destination", text)
        with mock.patch.dict(os.environ, {"OTGW_LEDGER_BACKUP_DIR": str(self.dest / "gone")}):
            self.assertEqual(self.run_tool()[0], 2)

    def test_copy_change_verify(self):
        self.filled()
        self.assertEqual(self.run_tool("--verify")[0], 1)
        self.assertIn("2 copied", self.run_tool()[1])
        self.assertIn("0 copied, 2 already equal", self.run_tool()[1])
        BL.add(FULL, "me", "note", "more")
        rc, text = self.run_tool("--verify")
        self.assertEqual(rc, 1)
        self.assertIn("differs", text)
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.run_tool("--verify")[0], 0)

    def test_a_cut_ledger_does_not_replace_its_copy(self):
        self.filled()
        self.run_tool()
        good = (self.dest / (FULL + ".md")).read_bytes()
        (self.src / (FULL + ".md")).write_text("cut")
        rc, text = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertIn("fewer Log rows", text)
        self.assertEqual((self.dest / (FULL + ".md")).read_bytes(), good)

    def test_a_shorter_status_block_is_copied_and_a_lost_row_is_not(self):
        self.filled()
        BL.add(FULL, "me", "note", "one")
        BL.add(FULL, "me", "note", "two")
        self.run_tool()
        p = self.src / (FULL + ".md")
        text = p.read_text(encoding="utf-8")
        p.write_text(text.replace("- NOT verified:\n", ""), encoding="utf-8")
        self.assertEqual(self.run_tool()[0], 0)
        p.write_text("\n".join(text.splitlines()[:-1]) + "\n", encoding="utf-8")
        self.assertEqual(self.run_tool()[0], 1)

    def test_a_removed_ledger_keeps_its_copy_and_can_be_restored(self):
        self.filled()
        self.run_tool()
        p = self.src / (FULL + ".md")
        text = p.read_bytes()
        p.unlink()
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.run_tool("--restore", LABEL)[0], 0)
        self.assertEqual((self.src / "_restored" / p.name).read_bytes(), text)
        self.assertEqual(self.run_tool("--restore", "2.0.0-beta.4")[0], 1)


if __name__ == "__main__":
    unittest.main()
