"""Run approved checks and preserve their disposition and evidence origin."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import evidence
from checkpoint import MAX_ARTIFACT_BYTES, MAX_ITEMS, text_value
from context_builder import (
    InvalidProfile, Revision, Unavailable, array, identifier, locator_path, mapping, projected_agent, read_profile,
)


VERSION = "1.0"
EXIT_CODES = {"PASS": 0, "FAIL": 3, "BLOCKED": 2, "INCOMPLETE": 2, "SKIPPED": 2, "NOT_APPLICABLE": 2}
MAX_LOG_BYTES = 64 * 1024
MAX_OUTPUT_BYTES = 2 * 1024 * 1024
CHILD_ENV = {"LANG", "LC_ALL", "PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "WINDIR"}


def seconds(value, label):
    if type(value) is not int or not 1 <= value <= 2**31 - 1:
        raise InvalidProfile(f"{label} needs positive whole seconds")
    return value


def note(value, label):
    if not text_value(value) or len(value) > 512 or any(not char.isprintable() for char in value):
        raise InvalidProfile(f"{label} needs a short printable description")
    return value


def approved_command(raw):
    command = mapping(raw, "approved command")
    argv = array(command.get("argv"), "command argv", MAX_ITEMS)
    if not argv:
        raise InvalidProfile("command argv is empty")
    identifier(argv[0], "executable name")
    if any(not isinstance(arg, str) or len(arg) > 2048
           or any(not char.isprintable() for char in arg) for arg in argv):
        raise InvalidProfile("command arguments must be short printable strings")
    cwd = command.get("cwd", ".")
    if cwd != ".":
        locator_path(cwd)
    inputs = [locator_path(path) for path in array(command.get("inputs", []), "command inputs", MAX_ITEMS)]
    if len(set(inputs)) != len(inputs):
        raise InvalidProfile("duplicate command input path")
    version = command.get("version")
    if version is not None:
        note(version, "command version")
    heavy = command.get("heavy", False)
    if type(heavy) is not bool:
        raise InvalidProfile("heavy must be boolean")
    return dict(argv=argv, cwd=cwd, inputs=sorted(inputs), version=version, heavy=heavy,
                timeout_seconds=seconds(command.get("timeout_seconds"), "command timeout"))


def planned_checks(plan, allowlist):
    checks = []
    commands = {}
    seen = set()
    for raw in array(plan.get("checks", []), "verification checks", MAX_ITEMS):
        row = mapping(raw, "verification check")
        ident = identifier(row.get("id"), "check ID")
        if ident in seen:
            raise InvalidProfile("duplicate verification check ID")
        seen.add(ident)
        command = identifier(row.get("command_id"), "command ID")
        if command in allowlist and command not in commands:
            commands[command] = approved_command(allowlist[command])
        required = row.get("required", True)
        fresh = row.get("fresh_required", True)
        applicable = row.get("applicable")
        if type(required) is not bool or type(fresh) is not bool or (applicable is not None and type(applicable) is not bool):
            raise InvalidProfile("invalid required, fresh_required or applicable setting")
        check = dict(id=ident, command_id=command, required=required, applicable=applicable, fresh_required=fresh)
        for field in ("applicability_reason", "skip_reason"):
            if field in row:
                check[field] = note(row[field], field)
        for field in ("criterion_id", "requirement_id", "evidence_id"):
            if field in row:
                check[field] = identifier(row[field], field)
        if "evidence_id" in check and not {"criterion_id", "requirement_id"} <= check.keys():
            raise InvalidProfile("a reuse candidate needs a criterion and requirement ID")
        checks.append(check)
    return checks, commands


def check_checkout(revision):
    head = revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip()
    if head != revision.sha:
        raise Unavailable("checkout HEAD differs from the requested revision")
    entries = revision.git("ls-files", "-v", "-z").split(b"\0")
    if any(entry[:1] == b"S" or entry[:1].islower() for entry in entries):
        raise Unavailable("the checkout hides tracked inputs from Git status")
    if revision.git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignore-submodules=none"):
        raise Unavailable("the agreed checkout has tracked or untracked changes")
    if revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != head:
        raise Unavailable("checkout HEAD changed while checking the revision")


def child_environment():
    env = {key: value for key, value in os.environ.items() if key.upper() in CHILD_ENV}
    path = os.pathsep.join(part for part in os.get_exec_path(env) if os.path.isabs(part))
    env.update(PATH=path, GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1")
    return env


def executable(name, env):
    if name == "python":
        return sys.executable
    result = shutil.which(name, path=env["PATH"])
    directories = {Path(path).resolve() for path in os.get_exec_path(env) if path}
    if (not result or Path(result).parent.resolve() not in directories
            or Path(result).suffix.lower() in {".cmd", ".bat"}):
        raise Unavailable("approved executable is unavailable on PATH")
    return str(Path(result).absolute())


def versioned_inputs(revision, command):
    cwd = revision.root / command["cwd"]
    if command["cwd"] != "." and revision.git("cat-file", "-t", f"{revision.sha}:{command['cwd']}") != b"tree\n":
        raise Unavailable("approved working directory is not a tree at the requested revision")
    try:
        if cwd.resolve(strict=True) != cwd or not cwd.is_dir():
            raise Unavailable("approved working directory is absent or aliases another path")
        inputs = []
        for path in command["inputs"]:
            file = revision.root / path
            if file.resolve(strict=True) != file or not file.is_file():
                raise Unavailable("a declared input is absent or aliases another path")
            data = revision.read_blob(path, max_bytes=MAX_ARTIFACT_BYTES)
            inputs.append(dict(path=path, revision=revision.sha, sha256=hashlib.sha256(data).hexdigest()))
    except (OSError, RuntimeError):
        raise Unavailable("the approved working directory or input is unavailable") from None
    return cwd, inputs


def stop_command(process):
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        if os.name == "nt" and process.poll() is None:
            taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
            try:
                subprocess.run([str(taskkill), "/PID", str(process.pid), "/T", "/F"], timeout=4,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                pass
        if process.poll() is None:
            process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        raise Unavailable("the interrupted command did not stop") from None


def run_command(argv, cwd, env, timeout):
    start = time.monotonic()
    interrupted = None
    with tempfile.TemporaryFile() as output:
        try:
            process = subprocess.Popen(
                argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                start_new_session=os.name == "posix",
            )
        except OSError:
            raise Unavailable("approved executable could not be started") from None
        try:
            while process.poll() is None:
                remaining = start + timeout - time.monotonic()
                if remaining <= 0:
                    interrupted = "timeout"
                    break
                if os.fstat(output.fileno()).st_size > MAX_OUTPUT_BYTES:
                    interrupted = "output_limit"
                    break
                try:
                    process.wait(timeout=min(remaining, 0.1))
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                stop_command(process)
            elif os.name == "posix":
                # Processes left in the check's own session must not outlive it or change
                # the checkout after the post-execution state check.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        size = os.fstat(output.fileno()).st_size
        if interrupted is None and size > MAX_OUTPUT_BYTES and process.returncode == 0:
            interrupted = "output_limit"
        output.seek(0)
        data = output.read(MAX_LOG_BYTES)
    return (None if interrupted else process.returncode), interrupted, round((time.monotonic() - start) * 1000), size, data


def set_outcome(row, outcome, reason):
    row.update(outcome=outcome, reason=reason)


def check_one(row, command, revision, profile_path, task_id, milestone, deadline, *, no_cache, allow_heavy):
    if row["applicable"] is False:
        return set_outcome(row, "NOT_APPLICABLE", row.get("applicability_reason", "The pinned protocol marks this check inapplicable."))
    if row["applicable"] is None:
        return set_outcome(row, "INCOMPLETE", row.get("applicability_reason", "Applicability is unknown."))
    if command is None:
        return set_outcome(row, "BLOCKED", "Command ID is outside the profile allowlist.")
    row["command"] = command
    if "skip_reason" in row:
        return set_outcome(row, "SKIPPED", row["skip_reason"])
    if time.monotonic() >= deadline:
        return set_outcome(row, "SKIPPED", "The suite time budget is exhausted.")
    try:
        check_checkout(revision)
    except Unavailable as exc:
        return set_outcome(row, "BLOCKED", str(exc))

    if not no_cache and not row["fresh_required"] and "evidence_id" in row:
        try:
            candidate = evidence.reuse(revision.root, revision.sha, profile_path, task_id, milestone,
                                       evidence_id=row["evidence_id"])
        except InvalidProfile:
            candidate = {"decision": "NO_REUSE", "reason_code": "reuse_input_invalid"}
        if (candidate["decision"] == "REUSE" and row["criterion_id"] in candidate["criterion_ids"]
                and row["requirement_id"] in candidate["requirement_ids"]):
            row.update(evidence_origin="reused", original_run=candidate["original_run"],
                       evidence_record=candidate["record"], evidence_artifacts=candidate["artifacts"])
            return set_outcome(row, "PASS", "Applicable evidence satisfies the selected criterion and requirement.")
        row["reuse_assessment"] = candidate.get("reason_code", "criterion_or_requirement_uncovered")

    if command["heavy"] and not allow_heavy:
        return set_outcome(row, "SKIPPED", "A heavy check requires explicit execution and a time budget.")
    try:
        cwd, inputs = versioned_inputs(revision, command)
        env = child_environment()
        name, *args = command["argv"]
        program = executable(name, env)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return set_outcome(row, "SKIPPED", "The suite time budget is exhausted.")
        row.update(inputs=inputs, tool_version=sys.version.split()[0] if name == "python" else command["version"],
                   tool_version_source="observed" if name == "python" else ("declared" if command["version"] else None))
        code, interruption, duration, size, data = run_command(
            [program, *args], cwd, env, min(command["timeout_seconds"], remaining),
        )
    except Unavailable as exc:
        return set_outcome(row, "BLOCKED", str(exc))
    except OSError:
        return set_outcome(row, "BLOCKED", "Could not capture or clean up the approved command.")

    row.update(evidence_origin="executed_now", duration_ms=duration, exit_code=code,
               log=dict(path=None, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), truncated=size > len(data)))
    if interruption:
        row["interrupted"] = interruption
    try:
        check_checkout(revision)
    except Unavailable as exc:
        set_outcome(row, "BLOCKED", f"Could not confirm the checkout after execution. {exc}")
        return data
    if interruption:
        reason = "The check exceeded its execution time." if interruption == "timeout" else "The check exceeded the capture limit."
        set_outcome(row, "INCOMPLETE", reason)
    elif code == 0:
        set_outcome(row, "PASS", "Approved command exited successfully at the requested revision.")
    else:
        set_outcome(row, "FAIL", "Approved command returned a nonzero exit code.")
    return data


def finish(checks):
    states = {row["outcome"] for row in checks}
    if "FAIL" in states:
        return "FAIL", "At least one executed check failed."
    if states == {"NOT_APPLICABLE"}:
        return "NOT_APPLICABLE", "The suite has no applicable checks."
    if states == {"SKIPPED"}:
        return "SKIPPED", "All checks were skipped."
    required = {row["outcome"] for row in checks if row["required"]} - {"PASS", "NOT_APPLICABLE"}
    if "BLOCKED" in required:
        return "BLOCKED", "An applicable required check is blocked."
    if required:
        return "INCOMPLETE", "Required checks remain unresolved."
    if not any(row["outcome"] == "PASS" and row["evidence_origin"] == "executed_now" for row in checks):
        return "INCOMPLETE", "A passing suite requires at least one successful fresh check."
    return "PASS", "All applicable required checks passed and at least one check passed in this session."


def publish(report, directory, logs):
    try:
        directory.mkdir()
        for row, name, data in logs:
            with (directory / name).open("xb") as file:
                file.write(data)
            row["log"]["path"] = name
        data = (json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
        with (directory / ".manifest.tmp").open("xb") as file:
            file.write(data)
        (directory / ".manifest.tmp").replace(directory / "manifest.json")
    except OSError:
        raise InvalidProfile("cannot write verification report to the requested new directory") from None
    return {"path": "manifest.json", "sha256": hashlib.sha256(data).hexdigest()}


def verify(root, sha, profile_path, task_id, milestone=None, *, report_dir=None, save_logs=False,
           no_cache=False, allow_heavy=False, budget=None):
    identifier(task_id, "task")
    if milestone is not None:
        identifier(milestone, "milestone")
    if save_logs and report_dir is None:
        raise InvalidProfile("--save-logs requires --report-dir")
    if allow_heavy and budget is None:
        raise InvalidProfile("--allow-heavy requires --budget-seconds")
    if budget is not None:
        seconds(budget, "execution budget")
    if report_dir is not None and (report_dir.exists() or report_dir.is_symlink() or not report_dir.parent.is_dir()):
        raise InvalidProfile("--report-dir needs a new directory under an existing parent")
    report = dict(kind="research-verification", schema_version=VERSION, revision=sha, task_id=task_id,
                  checks=[], stage_gate_decision=None)
    logs = []
    try:
        revision = Revision(root.resolve(), sha)
        profile = read_profile(revision, profile_path)
        projected_agent(profile)
        report["project"] = profile["project"]
        report["profile"] = dict(path=profile_path, revision=sha,
                                 sha256=hashlib.sha256(revision.blob(profile_path)).hexdigest())
        task = profile["tasks"].get(task_id)
        if task is None:
            raise Unavailable("map the requested task in the pinned profile")
        task = mapping(task, "task")
        mapped_milestone = task.get("milestone")
        if mapped_milestone is not None:
            identifier(mapped_milestone, "mapped milestone")
        if milestone is not None and mapped_milestone != milestone:
            raise Unavailable("the requested milestone disagrees with the task mapping")
        if task.get("verification") is None:
            raise Unavailable("map a verification plan for the requested task")
        plan = mapping(task["verification"], "verification plan")
        cap = seconds(plan.get("budget_seconds"), "suite time budget")
        cap = min(cap, budget) if budget is not None else cap
        checks, commands = planned_checks(plan, mapping(profile.get("commands", {}), "command allowlist"))
        report.update(budget_seconds=cap, milestone_id=mapped_milestone, no_cache=no_cache,
                      heavy_authorized=allow_heavy, checks=checks)
        started = time.monotonic()
        for index, row in enumerate(checks, 1):
            row.update(evidence_origin=None, exit_code=None, duration_ms=None, log=None)
            data = check_one(row, commands.get(row["command_id"]), revision, profile_path, task_id, milestone,
                             started + cap, no_cache=no_cache, allow_heavy=allow_heavy)
            if data is not None and save_logs:
                logs.append((row, f"check-{index:02}.log", data))
        report["duration_ms"] = round((time.monotonic() - started) * 1000)
        report["state"], report["reason"] = finish(checks)
    except Unavailable as exc:
        report.update(state="BLOCKED", reason=str(exc))
    summary = {field: report[field] for field in ("schema_version", "revision", "task_id", "state", "reason")}
    summary.update(kind="research-verification-summary", project=report.get("project"), manifest=None,
                   checks=[{field: row[field] for field in ("id", "outcome", "reason", "evidence_origin")}
                           for row in report["checks"]])
    if report_dir is not None:
        summary["manifest"] = publish(report, report_dir, logs)
    return summary
