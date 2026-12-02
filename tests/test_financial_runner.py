import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import git
import financial_runner
import git_utils


class MainRaceTests(unittest.TestCase):
    def fake_repo(self):
        repo = MagicMock()
        repo.head.is_detached = False
        repo.active_branch.name = "main"
        repo.head.commit.hexsha = "a" * 40
        repo.git.diff.return_value = "data/index.json"
        repo.git.commit.side_effect = lambda **kwargs: setattr(repo.head.commit, "hexsha", "b" * 40)
        return repo

    def test_ci_precondition_detects_advanced_main(self):
        repo = self.fake_repo()
        with patch.object(git_utils, "ci_production_mode", return_value=True), \
                patch.object(git_utils, "remote_main_sha", return_value="c" * 40):
            with self.assertRaises(git_utils.RemoteMainAdvanced):
                git_utils.ensure_current_main(repo)
        repo.git.push.assert_not_called()

    def test_push_conflict_is_not_force_pushed(self):
        repo = self.fake_repo()
        repo.git.push.side_effect = git.exc.GitCommandError("git push", 1)
        with patch.object(git_utils, "check_git_repo", return_value=repo), \
                patch.object(git_utils, "get_generated_paths", return_value=["data"]), \
                patch.object(git_utils, "ci_production_mode", return_value=True), \
                patch.object(git_utils, "remote_main_sha", side_effect=["a" * 40, "c" * 40]):
            with self.assertRaises(git_utils.RemoteMainAdvanced):
                git_utils.commit_changes()
        repo.git.push.assert_called_once_with("origin", "HEAD:refs/heads/main")

    def test_ambiguous_push_response_can_be_confirmed(self):
        repo = self.fake_repo()
        repo.git.push.side_effect = git.exc.GitCommandError("git push", 1)
        with patch.object(git_utils, "check_git_repo", return_value=repo), \
                patch.object(git_utils, "get_generated_paths", return_value=["data"]), \
                patch.object(git_utils, "ci_production_mode", return_value=True), \
                patch.object(git_utils, "remote_main_sha", side_effect=["a" * 40, "b" * 40]):
            git_utils.commit_changes()
        repo.git.push.assert_called_once_with("origin", "HEAD:refs/heads/main")

    def test_non_race_push_failure_is_not_retried(self):
        repo = self.fake_repo()
        repo.git.push.side_effect = git.exc.GitCommandError("git push", 1)
        with patch.object(git_utils, "check_git_repo", return_value=repo), \
                patch.object(git_utils, "get_generated_paths", return_value=["data"]), \
                patch.object(git_utils, "ci_production_mode", return_value=True), \
                patch.object(git_utils, "remote_main_sha", side_effect=["a" * 40, "a" * 40]):
            with self.assertRaises(git.exc.GitCommandError):
                git_utils.commit_changes()

    def test_noop_checks_remote_before_acknowledgement(self):
        repo = self.fake_repo()
        repo.git.diff.return_value = ""
        with patch.object(git_utils, "check_git_repo", return_value=repo), \
                patch.object(git_utils, "get_generated_paths", return_value=["data"]), \
                patch.object(git_utils, "ci_production_mode", return_value=True), \
                patch.object(git_utils, "remote_main_sha", return_value="c" * 40):
            with self.assertRaises(git_utils.RemoteMainAdvanced):
                git_utils.commit_changes()
        repo.git.commit.assert_not_called()

    def test_retry_only_for_explicit_main_race_and_bounded(self):
        root = Path("/workspace")
        with patch.object(financial_runner, "check_runner"), \
                patch.object(financial_runner, "refresh_checkout") as refresh, \
                patch.object(financial_runner, "run_attempt", side_effect=[75, 0]) as attempt:
            self.assertEqual(financial_runner.run("collect", root), 0)
            self.assertEqual(attempt.call_count, 2)
            refresh.assert_called_once_with(root)
        with patch.object(financial_runner, "check_runner"), \
                patch.object(financial_runner, "refresh_checkout") as refresh, \
                patch.object(financial_runner, "run_attempt", return_value=75) as attempt:
            self.assertEqual(financial_runner.run("rebuild", root), 75)
            self.assertEqual(attempt.call_count, 2)
            refresh.assert_called_once()
        with patch.object(financial_runner, "check_runner"), \
                patch.object(financial_runner, "refresh_checkout") as refresh, \
                patch.object(financial_runner, "run_attempt", return_value=1):
            self.assertEqual(financial_runner.run("collect", root), 1)
            refresh.assert_not_called()

    def test_runner_never_resets_non_ci_workspace(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}, clear=False), \
                patch.object(financial_runner.subprocess, "run") as cmd:
            with self.assertRaises(RuntimeError):
                financial_runner.refresh_checkout(Path("/workspace"))
            cmd.assert_not_called()

    def test_validation_exit_code_does_not_signal_publish_race(self):
        with patch.object(financial_runner.subprocess, "run", return_value=SimpleNamespace(returncode=75)):
            self.assertEqual(financial_runner.run_attempt("collect", Path("/workspace")), 1)


if __name__ == "__main__":
    unittest.main()
