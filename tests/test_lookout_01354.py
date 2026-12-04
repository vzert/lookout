"""0.13.54: `cierra-pestana` does not call commits unpushed when they are already on the remote branch of the same name.

Live case (3-tier, 2026-10-21 18:18, p-7ec0d884b7): `cierra-pestana pendientes-en-sessionstart` said «2 commit(s)
suyo(s) sin subir en /x/3-tier-memory». The checkout was on plan-activo-ninguno at fd372c7, and
GitHub's activity log shows origin/plan-activo-ninguno created at fd372c7 at 14:40Z, hours before (PR #60). A branch
made with `git checkout -b X origin/main` keeps origin/main as its upstream, so `@{u}..HEAD` lists every commit of
the branch until it is merged, even after `git push origin X`. In 3-tier, 9 of 24 local branches track origin/main
(measured 2026-12-04). The branch is deleted, so its upstream that day is inferred, not read; a push by URL,
which leaves no origin/X, gives the same refusal and is not covered here. Now a commit reachable from the remote branch with the branch's own name is on the remote.
A commit only on another remote branch still blocks (0.13.23: an unrelated branch is not where it has to be).
Run: python3 -m unittest tests/test_lookout_01354.py
"""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lookout_f3 as f3  # noqa: E402
from test_lookout_0130 import CierraPestanaTest  # noqa: E402


def git_out(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, check=True).stdout.strip()


class MismaRamaTest(CierraPestanaTest):
    def rama_desde_main(self, nombre="plan-activo-ninguno"):
        """A branch made from origin/main: its upstream is origin/main, not origin/<nombre>."""
        f3.git(self.repo, "fetch", "-q")
        rama_main = git_out(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
        f3.git(self.repo, "checkout", "-q", "-b", nombre, "origin/" + rama_main)
        self.assertEqual(git_out(self.repo, "rev-parse", "--abbrev-ref", "@{u}"), "origin/" + rama_main)
        return nombre

    def test_pushed_to_its_own_branch_does_not_block(self):
        rama = self.rama_desde_main()
        self.commit_de("s1")
        f3.git(self.repo, "push", "-q", "origin", rama)  # no -u: the upstream stays origin/main
        ok, msg = self.cierra()
        self.assertTrue(ok, msg)  # 0.13.53: «1 commit(s) suyo(s) sin subir»

    def test_not_pushed_still_blocks(self):
        self.rama_desde_main()
        self.commit_de("s1")
        ok, msg = self.cierra()
        self.assertFalse(ok, msg)
        self.assertIn("1 commit(s) suyo(s) sin subir", msg)

    def test_a_commit_after_the_push_still_blocks(self):
        rama = self.rama_desde_main()
        f3.git(self.repo, "commit", "-q", "--allow-empty", "-m", "antes")
        f3.git(self.repo, "push", "-q", "origin", rama)
        self.commit_de("s1")
        ok, msg = self.cierra()
        self.assertFalse(ok, msg)
        self.assertIn("1 commit(s) suyo(s) sin subir", msg)

    def test_only_on_another_remote_branch_still_blocks(self):
        rama = self.rama_desde_main()
        self.commit_de("s1")
        f3.git(self.repo, "push", "-q", "origin", "%s:refs/heads/otra-rama" % rama)
        ok, msg = self.cierra()
        self.assertFalse(ok, msg)
        self.assertIn("suyo(s) sin subir", msg)


def load_tests(loader, tests, pattern):
    # only this file's cases: the inherited ones already run in test_lookout_0130
    return unittest.TestSuite(MismaRamaTest(n) for n in MismaRamaTest.__dict__ if n.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
