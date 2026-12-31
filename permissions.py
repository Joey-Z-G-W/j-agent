"""j-agent 的非沙箱启动方式。显式 --sandbox 时完全沿用 agent-cast。"""
import json
from pathlib import Path
import re
import tempfile
import time

import cast


def invoke(member, args, folder, prompt, log, deadline):
    start = log.tell()
    code, output = cast._run_subprocess(
        member["cmd"] + args, cwd=folder, env=cast.environment(member),
        stdin_data=prompt or "", stderr=log, timeout=max(1.0, deadline - time.time()),
    )
    return code, output, start


def codex(member, model, effort, folder, prompt, write, resume, log, deadline):
    args = ["exec"] + (["resume"] if resume else [])
    args += ["--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox"]
    for key, value in (("model", model), ("model_reasoning_effort", effort)):
        if value:
            args += ["-c", f"{key}={json.dumps(value)}"]
    with tempfile.TemporaryDirectory(prefix="j-agent-") as tmp:
        out = Path(tmp) / "answer"
        args += ["-o", str(out)] + ([resume] if resume else []) + ["-"]
        code, stdout, start = invoke(member, args, folder, prompt, log, deadline)
        answer = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
    if not answer.strip():
        if code or not stdout.strip():
            tail = cast._log_tail(log, start) or cast._strip_ansi(stdout).strip()[-400:]
            msg = "它还没登录，请用户自己在终端里登录一次：" if cast.AUTH_ERROR_RE.search(tail) else f"Codex 运行失败（退出码 {code}）："
            raise cast.Fail(msg + (tail or "看进度日志"))
        answer = stdout

    header = cast._strip_ansi(cast._log_slice(log, start, 65536))
    sid = re.search(r"^session id: (\S+)", header, re.M)
    problems = []
    for key, expected in (("model", model), ("reasoning effort", effort)):
        actual = re.search(rf"^{key}: (\S+)", header, re.M)
        if expected and (not actual or actual[1] != expected):
            problems.append(f"没跑在预期的 {key} 上：要 {expected}，实际 {actual[1] if actual else '读不到'}")
    return {"answer": answer, "session": resume or (sid[1] if sid else ""), "problems": problems}


def claude(member, model, effort, folder, prompt, write, resume, log, deadline):
    args = ["-p", "--output-format", "json", "--permission-mode", "bypassPermissions"]
    for flag, value in (("--model", model), ("--effort", effort), ("--resume", resume)):
        if value:
            args += [flag, value]
    _, stdout, start = invoke(member, args, folder, prompt, log, deadline)
    data = cast._extract_json_object(stdout)
    if not data or data.get("is_error"):
        reason = str(data.get("result") or data)[:400] if data else cast._strip_ansi(stdout).strip()[-400:] or cast._log_tail(log, start)
        msg = "它还没登录，请用户自己在终端里登录一次：" if cast.AUTH_ERROR_RE.search(reason) else "Claude Code 报错："
        raise cast.Fail(msg + (reason or "看进度日志"))
    return {"answer": str(data.get("result", "")), "session": str(data.get("session_id", resume or "")), "problems": []}
