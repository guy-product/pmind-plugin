"""Every scheduled job prompt under core/scripts/jobs/prompts/ keeps a job inside its limits.

A job runs with nobody at the keyboard, so its front matter is the only fence: dontAsk mode,
no shell beyond exact brain-script commands, no web, and no allowed tool that can send, post or change a ticket. The brief job
also writes only its draft, the prep drafts and its recurring-reads row, and never commits.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import template  # noqa: E402

ENGINE = pathlib.Path(__file__).resolve().parents[3]
JOBS = ENGINE / "core" / "scripts" / "jobs"
PROMPTS = JOBS / "prompts"
SCOPED_BASH = re.compile(r"^Bash\((py -3|python3) core/scripts/[a-z_]+\.py [a-z]+\)$")
WRITE_WORDS = re.compile(r"send|post|create|update|delete|save|reply|forward|trash|share|respond|schedule", re.I)
READ_TOOL = re.compile(r"^(?:([a-z]+)_)?(?:get|list|search|read|fetch|find|query|view|describe)(?!.*_(?:and|or)_)", re.I)


def connector_tool_problem(tool):
    """Why an mcp__ tool may not run in a job nobody watches, or ''. A write verb is refused, and so is a name with
    no read verb in front: a new read verb goes into READ_TOOL after a look at what the tool does."""
    if tool.count("__") < 2:
        return "a whole server"
    name = tool.split("__")[-1]
    m = READ_TOOL.match(name)
    if m and m.group(1) and m.group(1).lower() not in tool.split("__")[1].lower():
        m = None   # the one word allowed before the verb is the server's own name: slack_search_public on a Slack server
    return "a write tool" if WRITE_WORDS.search(name) else "" if m else "not a read tool by its name"


def front_matter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "\n".join(lines)
    fm = {}
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fm, "\n".join(lines[i + 1:])
        key, sep, value = line.partition(":")
        if sep:
            fm[key.strip()] = value.strip()
    return None, ""


def git_bash():
    """A bash that runs the wrapper: Git Bash on Windows, never the WSL launcher in System32."""
    bash = shutil.which("bash")
    if not bash:
        return None
    if sys.platform == "win32" and "system32" in bash.lower():
        git = shutil.which("git")
        if not git:
            return None
        cand = pathlib.Path(git).resolve().parents[1] / "bin" / "bash.exe"
        return str(cand) if cand.is_file() else None
    return bash


class JobPromptTest(unittest.TestCase):
    def prompts(self):
        files = sorted(PROMPTS.glob("*.md"))
        self.assertTrue(files, "no job prompts")
        return files

    def test_every_prompt_is_fenced(self):
        for p in self.prompts():
            with self.subTest(job=p.stem):
                fm, body = front_matter(p)
                self.assertIsNotNone(fm, "no front matter block")
                self.assertEqual(fm.get("permission-mode"), "dontAsk")
                deny = [t.strip() for t in fm.get("disallowed-tools", "").split(",")]
                for tool in ("WebFetch", "WebSearch"):
                    self.assertIn(tool, deny)
                shell = [t.strip() for t in fm.get("allowed-tools", "").split(",") if t.strip().startswith("Bash")]
                if shell:  # only exact brain-script commands, never a whole shell
                    for tool in shell:
                        self.assertRegex(tool, SCOPED_BASH, f"shell not scoped to one brain script command: {tool}")
                else:
                    self.assertIn("Bash", deny)
                self.assertTrue(fm.get("max-budget-usd"), "no budget cap")
                for tool in fm.get("allowed-tools", "").split(","):
                    tool = tool.strip()
                    if tool.startswith("mcp__"):
                        self.assertEqual(connector_tool_problem(tool), "", tool)
                self.assertIn("@BRAIN@", body)
                self.assertIn("@TODAY@", body)
                self.assertIn("headless", body)
                self.assertNotIn(chr(0x2014), p.read_text(encoding="utf-8"), "em dash")

    def test_only_a_read_tool_by_name_may_run_in_a_job(self):
        for name in ("slack__slack_search_public", "slack__slack_get_channel_history", "atlassian__getJiraIssue", "linear__list_issues"):
            self.assertEqual(connector_tool_problem("mcp__" + name), "", name)
        for name in ("github__add_issue_comment", "github__push_files", "atlassian__transitionJiraIssue", "atlassian__editJiraIssue",
                     "github__merge_pull_request", "x__update_list_item", "x__delete_search_index", "slack__slack_send_message", "github", "fetch", "readwise",
                     "trello__add_list_to_board", "trello__archive_list", "gmail__mark_read", "docs__find_and_replace_text"):
            self.assertNotEqual(connector_tool_problem("mcp__" + name), "", name)

    def test_brief_job_writes_only_its_files(self):
        fm, body = front_matter(PROMPTS / "brief.md")
        self.assertIn(".claude/commands/brief.md", body)
        self.assertIn("never commits", body)
        self.assertIn("drafts/@TODAY@-brief.md", body)
        self.assertIn("knowledge/org/recurring-reads.md", body)
        self.assertIn("already run today", body)
        self.assertIn("skip step 2 of § Chat sweep", body)  # its git log: Bash is denied here
        self.assertTrue((ENGINE / ".claude/commands/brief.md").is_file())
        self.assertIn("| Daily brief |", template("knowledge/org/recurring-reads.md").read_text(encoding="utf-8"))

    def test_prune_job_runs_only_scores_and_writes_nothing_itself(self):
        fm, body = front_matter(PROMPTS / "prune.md")
        allowed = [t.strip() for t in fm["allowed-tools"].split(",")]
        for tool in allowed:
            if tool.startswith("Bash"):
                self.assertRegex(tool, r"core/scripts/(scores\.py (score|prune)|progress\.py build)\)$")
        self.assertIn("Bash(py -3 core/scripts/progress.py build)", allowed)  # the monthly local progress page
        self.assertNotIn("Write", allowed)
        self.assertNotIn("Edit", allowed)
        self.assertIn("drafts/@TODAY@-prune.md", body)
        self.assertIn("knowledge/org/scores.md", body)
        self.assertIn("already run today", body)
        self.assertIn("| Brain prune | monthly |", template("knowledge/org/recurring-reads.md").read_text(encoding="utf-8"))

    def test_corrections_job_checks_recorded_and_task_only(self):
        fm, body = front_matter(PROMPTS / "corrections.md")
        shell = [t.strip() for t in fm["allowed-tools"].split(",") if t.strip().startswith("Bash")]
        self.assertTrue(shell and all("core/scripts/corrections.py export" in t for t in shell))
        self.assertIn("drafts/@TODAY@-corrections.md", body)
        self.assertIn("already run today", body)
        # the script hands the judge what each home already holds, and the judge checks it before a date
        self.assertIn("local/corrections-homes.json", body)
        self.assertIn("`recorded`", body)
        self.assertIn("Already recorded, not picks", body)
        # long messages are quoted by their excerpt, not their first characters
        self.assertIn("`excerpt`", body)
        # an explicit test for task-only corrections, and contrast pairs for the known wrong homes
        self.assertIn("LASTING OR TASK ONLY", body)
        self.assertIn("the headings say nothing", body)
        self.assertIn("Confirmation, not a correction", body)
        self.assertIn("Real data, not invented", body)
        # every lesson pick is a complete line: the skill step by number and name, their words, the rule, the counters
        self.assertIn("`<date> | <step> | <their words verbatim> | <rule it implies> | count 1 helpful 0 harmful 0 last <date>`", body)
        self.assertIn("by number and name as that skill's SKILL.md", body)
        self.assertNotIn("in the _learn.md format", body)
        # the pick forms are the ones corrections.py apply reads
        self.assertIn("corrections.py apply", body)
        for form in ("Add `Recurred: <date>, <date>` to <file> § <heading>", "New lesson in `<lessons file>`: `<the complete lesson line>`",
                     "New rule? <the rule in one plain line>"):
            self.assertIn(form, body)

    def test_readme_lists_every_shipped_job(self):
        readme = (JOBS / "README.md").read_text(encoding="utf-8")
        for p in self.prompts():
            self.assertIn(f"| `{p.stem}` |", readme, f"{p.stem}: no row in core/scripts/jobs/README.md § Jobs that ship")

    def test_brief_dry_run(self):
        bash = git_bash()
        if not bash:
            self.skipTest("no bash to run run-job.sh")
        r = subprocess.run([bash, str(JOBS / "run-job.sh"), "--dry-run", "brief"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("job: brief", r.stdout)
        self.assertIn("--permission-mode dontAsk", r.stdout)
        self.assertIn("Daily brief for the PM Brain at", r.stdout)
        self.assertNotIn("@BRAIN@", r.stdout)

    def test_a_brain_path_with_an_ampersand_stays_whole(self):
        import tempfile
        bash = git_bash()
        if not bash:
            self.skipTest("no bash to run run-job.sh")
        top = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, top, True)
        jobs = top / "R&D" / "x" / "core" / "scripts" / "jobs"
        (jobs / "prompts").mkdir(parents=True)
        shutil.copy(JOBS / "run-job.sh", jobs / "run-job.sh")
        (jobs / "prompts" / "t.md").write_text("Job for @BRAIN@ on @TODAY@.\n", encoding="utf-8")
        r = subprocess.run([bash, str(jobs / "run-job.sh"), "--dry-run", "t"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("/R&D/x on", r.stdout)


if __name__ == "__main__":
    unittest.main()
