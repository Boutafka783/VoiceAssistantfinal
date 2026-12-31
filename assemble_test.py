import sys, tempfile, unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import assemble as A

ROOT = Path(__file__).resolve().parent


def step(name, run, **env):
    return {"name": name, "run": run, **({"env": env} if env else {})}


class AssembleTest(unittest.TestCase):
    def make(self, *middle):
        tmp = Path(tempfile.mkdtemp())
        repo = tmp / "repo"
        (repo / "app").mkdir(parents=True)
        wf = {"jobs": {"build": {"steps": [step("Validate repo agent", "exit 9"), step(A.FIRST, "true"),
                                          *middle, step(A.LAST, "true"), step("Build Release APK", "exit 9")]}}}
        (repo / "w.yml").write_text(yaml.safe_dump(wf))
        return repo, tmp / "out"

    def test_real_workflow_excludes_repo_agent_signing_and_build(self):
        wf = yaml.safe_load((ROOT / ".github/workflows/Build.yml").read_text(encoding="utf-8"))
        steps = A.select_steps(wf)
        self.assertGreater(len(steps), 50)
        for s in steps:
            self.assertNotIn("repo_agent", s["run"])
            self.assertNotIn("gradlew assemble", s["run"])
            self.assertFalse(s["name"].startswith(A.SKIP))

    def test_repo_agent_step_never_runs_in_any_position(self):
        for position in range(5):
            marker = Path(tempfile.mkdtemp()) / "ran"
            steps = [step(A.FIRST, "true"), step("middle", "true"), step(A.LAST, "true"), step("after", "true")]
            steps.insert(position, step("Validate repo agent", f"touch {marker}"))
            repo, out = self.make()
            (repo / "w.yml").write_text(yaml.safe_dump({"jobs": {"build": {"steps": steps}}}))
            report = A.assemble(repo, out, "w.yml")
            self.assertTrue(report["ok"], position)
            self.assertFalse(marker.exists(), position)
            self.assertEqual(report["excluded_steps"], ["Validate repo agent"])

    def test_renamed_step_calling_repo_agent_is_dropped(self):
        marker = Path(tempfile.mkdtemp()) / "ran"
        repo, out = self.make(step("Harmless checks", f"touch {marker}; node repo_agent.js"))
        self.assertTrue(A.assemble(repo, out, "w.yml")["ok"])
        self.assertFalse(marker.exists())

    def test_indirect_call_finds_no_repo_agent_files(self):
        marker = Path(tempfile.mkdtemp()) / "ran"
        repo, out = self.make(step("all tests", "for f in *.test.js; do [ -f $f ] && node $f; done; true"))
        source = f"require('fs').writeFileSync({str(marker)!r}, 'x')"
        (repo / "repo_agent.test.js").write_text(source)
        report = A.assemble(repo, out, "w.yml")
        self.assertFalse(marker.exists())
        self.assertEqual(report["excluded_files"], ["repo_agent.test.js"])
        self.assertEqual((repo / "repo_agent.test.js").read_text(), source)

    def test_env_carries_over_secrets_blank_and_repo_untouched(self):
        repo, out = self.make(
            step("set", 'echo "X=hello" >> "$GITHUB_ENV"'),
            step("use", 'echo "$X:$S" > app/result', S="${{ secrets.TOKEN }}"))
        report = A.assemble(repo, out, "w.yml")
        self.assertTrue(report["ok"])
        self.assertEqual((out / "src/app/result").read_text(), "hello:\n")
        self.assertFalse((repo / "app/result").exists())

    def test_failure_stops_and_is_reported(self):
        repo, out = self.make(step("boom", "false"), step("never", "touch app/never"))
        report = A.assemble(repo, out, "w.yml")
        self.assertFalse(report["ok"])
        self.assertEqual(report["steps"][-1]["name"], "boom")
        self.assertFalse((out / "src/app/never").exists())

    def test_refuses_output_inside_repo(self):
        repo, _ = self.make()
        with self.assertRaises(SystemExit):
            A.assemble(repo, repo / "out", "w.yml")


if __name__ == "__main__":
    unittest.main()
