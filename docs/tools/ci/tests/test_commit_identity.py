import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import commit_identity  # noqa: E402


def git(repo, *args, email=None):
    env = dict(os.environ)
    if email:
        env.update(GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)
    env.update(GIT_AUTHOR_NAME="T", GIT_COMMITTER_NAME="T")
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, env=env)


class CommitIdentityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "old", email="old@example.com")
        git(self.repo, "checkout", "-q", "-b", "topic")

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_commit_passes(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "a", email="123+some-user@users.noreply.github.com")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "b", email="noreply@github.com")
        self.assertEqual(commit_identity.bad_commits("main", "topic", self.repo), [])

    def test_other_email_fails_and_old_history_is_ignored(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "a", email="someone@example.com")
        bad = commit_identity.bad_commits("main", "topic", self.repo)
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0][1], "someone@example.com")


if __name__ == "__main__":
    unittest.main()
