"""0.13.55 (p-c436b540c8): a `lista` whose session has no entry in the registry was recorded as verified.
Run: python3 -m unittest tests/test_lookout_01355.py

`puerta_vencida` gave '' when the registry had no entry for the session, so `concilia` and `--hecho` accredited the
push as verified with no gate read at all (Sonnet and codex on 0.13.47). lookout never deletes an entry (a retired one
keeps it, and its transcript is read as usual), so this needs a lost or rebuilt registry; the user chose (2026-12-04)
to say the check cannot be done instead of reading the verdict from the transcript without its task's other sessions.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lookout_f3 as f3  # noqa: E402
import test_lookout_01341 as t41  # noqa: E402

import publica  # noqa: E402
import registry  # noqa: E402

git = f3.git


class SinRegistroTest(t41.SinRevisorCase):
    def lista_sin_registro(self, e):
        self.transcript(e["session_id"], [f3.EXT, f3.a_text(f3.M_EXT + "\n" + f3.HOLD)])
        self.assertEqual(self.ask(e)[1], "LISTA")
        git(e["worktree"], "push", "-q", "origin", "HEAD:main")
        reg = registry.load(self.pid)
        del reg["agents"][e["session_id"]]
        registry.save(self.pid, reg)

    def test_concilia_says_it_cannot_be_checked(self):
        a = self.worktree("uno", "sa")
        self.lista_sin_registro(a)
        out = "\n".join(publica.concilia(self.pid))
        p = self.me(a)
        self.assertEqual(p["estado"], "publicada")
        self.assertIn("no se puede comprobar", p.get("puerta_caducada", ""))  # 0.13.54: no mark, no warning
        self.assertIn("no se puede comprobar", out)

    def test_hecho_says_it_too(self):
        a = self.worktree("uno", "sa")
        self.lista_sin_registro(a)
        ok, lines = publica.hecho(self.pid, a)
        self.assertTrue(ok, lines)
        self.assertIn("no se puede comprobar", "\n".join(lines))
        self.assertIn("no se puede comprobar", self.me(a).get("puerta_caducada", ""))

    def test_with_its_entry_a_hold_has_no_mark(self):
        a = self.worktree("uno", "sa")
        self.transcript("sa", [f3.EXT, f3.a_text(f3.M_EXT + "\n" + f3.HOLD)])
        self.assertEqual(self.ask(a)[1], "LISTA")
        git(a["worktree"], "push", "-q", "origin", "HEAD:main")
        publica.concilia(self.pid)
        p = self.me(a)
        self.assertEqual(p["estado"], "publicada")
        self.assertFalse(p.get("puerta_caducada"))


if __name__ == "__main__":
    unittest.main()
