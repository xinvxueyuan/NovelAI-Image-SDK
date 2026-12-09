import unittest

from prepare_github_packages import resolve_run


class ResolveRunTest(unittest.TestCase):
    repo = "xinvxueyuan/NovelAI-Image-SDK"
    sample_run = {
        "path": ".github/workflows/release.yml@refs/tags/v0.3.3",
        "event": "push",
        "status": "completed",
        "conclusion": "success",
        "head_branch": "v0.3.3",
        "head_sha": "a" * 40,
        "repository": {"full_name": repo},
        "head_repository": {"full_name": repo},
    }

    def test_exact_release(self):
        self.assertEqual(resolve_run(self.sample_run, self.repo, "v0.3.3"), ("v0.3.3", "a" * 40))

    def test_reject_untrusted_run(self):
        cases = {
            "event": "pull_request",
            "status": "in_progress",
            "conclusion": "failure",
            "head_branch": "main",
            "head_sha": "HEAD",
            "path": ".github/workflows/unrelated.yml",
            "head_repository": {"full_name": "another/NovelAI-Image-SDK"},
            "repository": {"full_name": "another/NovelAI-Image-SDK"},
        }
        for key, value in cases.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                resolve_run({**self.sample_run, key: value}, self.repo)

    def test_reject_requested_version_mismatch(self):
        with self.assertRaises(ValueError):
            resolve_run(self.sample_run, self.repo, "v0.3.4")


if __name__ == "__main__":
    unittest.main()
