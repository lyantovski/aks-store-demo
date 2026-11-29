import os
import unittest
from unittest.mock import patch

import release


class ReleaseTest(unittest.TestCase):
    def run_release(self, head, smoke_fails=False, conflict=False):
        sha = "a" * 40
        old = release.REPO + "@sha256:" + "0" * 64
        new = release.REPO + "@sha256:" + "1" * 64
        d = {"metadata": {"uid": "store"}}
        states = [(d, old), (d, old), (d, "other" if conflict else new)]
        checks = [None, RuntimeError("health"), None] if smoke_fails else [None] * 2
        with (patch.dict(os.environ, GITHUB_SHA=sha, DIGEST=new.split("@")[1]),
              patch.object(release, "state", side_effect=states),
              patch.object(release, "command", return_value=head.encode()),
              patch.object(release, "healthy", side_effect=checks),
              patch.object(release, "change") as change):
            if smoke_fails or head != sha:
                with self.assertRaises(RuntimeError):
                    release.promote()
            else:
                release.promote()
            return [(c.args[1] == old, c.args[2] == new) for c in change.call_args_list]

    def test_promotes_only_current_sha(self):
        self.assertEqual(self.run_release("b" * 40), [])
        self.assertEqual(self.run_release("a" * 40), [(True, True)])

    def test_health_failure_restores_old_pin_unless_superseded(self):
        self.assertEqual(self.run_release("a" * 40, True), [(True, True), (False, False)])
        self.assertEqual(self.run_release("a" * 40, True, True), [(True, True)])
