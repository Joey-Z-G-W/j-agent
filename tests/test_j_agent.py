"""j-agent 入口离线测试，只使用临时目录和模拟成员。"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from test_agent_cast import FAKE_CLAUDE_SCRIPT, init_git_repo, write_exec

CAST_PY = Path(__file__).resolve().parents[1] / "j_agent.py"

# 用就绪文件同步两次派发，验证同一个任务的并发轮次。
FAKE_CLAUDE = FAKE_CLAUDE_SCRIPT.replace('if mode == "echo_prompt":', r'''if mode == "wait_then_fail":
    import time
    from pathlib import Path
    ready = Path(__file__).with_suffix(".ready")
    ready.touch()
    deadline = time.monotonic() + 15
    while ready.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    mode = "fail_error"
if mode == "echo_prompt":''', 1)


class JAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = self.root / "cfg" / "config.json"
        self.repo = self.root / "repo"
        self.repo.mkdir()
        init_git_repo(self.repo)
        self.fake_claude = write_exec(self.root / "fake_claude.py", FAKE_CLAUDE)
        self.fake_claude_cmd = [sys.executable, self.fake_claude]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cast(self, *args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env.pop("AGENT_CAST_SCENES", None)
        env.pop("AGENT_CAST_TASK", None)
        for k in ("AGENT_CAST_ACTIVE", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_THREAD_ID", "CODEX_CI", "CODEX_SANDBOX"):
            env.pop(k, None)
        env["AGENT_CAST_CONFIG"] = str(self.cfg)
        env["PYTHONUTF8"] = "1"
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [sys.executable, str(CAST_PY), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )

    def write_config(self, data: dict) -> None:
        self.cfg.parent.mkdir(parents=True, exist_ok=True)
        self.cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def write_scene(self, name: str, header: str) -> None:
        folder = self.cfg.parent / "scenes"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.md").write_text(f"---\naccess: read\n{header}---\n看一眼。\n", encoding="utf-8")

    def configure_pair(self) -> None:
        """两个可回显提示词的本地模拟成员，默认先选 a。"""
        self.write_config({
            "members": {n: {"kind": "claude", "cmd": self.fake_claude_cmd, "model": f"model-{n}"} for n in ("a", "b")},
            "tested": {}, "scenes": {},
        })

    # 正面测试 · L3 场景和任务
    # 场景：从多个目录按优先级加载同名卡片
    # 条件：环境变量含空段、家目录和绝对路径，最后添加用户卡片
    # 预期：用户目录优先，其次按环境变量顺序，最后用内置卡片
    def test_scene_folder_priority(self) -> None:
        self.configure_pair()
        env = {"HOME": str(self.root), "USERPROFILE": str(self.root),
               "AGENT_CAST_SCENES": os.pathsep.join(["", "~/first", "", str(self.root / "second")])}
        self.assertIn("随便问", self.run_cast("show", "ask", extra_env=env).stdout)
        for folder in ("second", "first"):
            path = self.root / folder
            path.mkdir()
            (path / "ask.md").write_text(f"---\naccess: read\nname: {folder}\n---\n正文", encoding="utf-8")
            self.assertIn(f"「{folder}」", self.run_cast("show", "ask", extra_env=env).stdout)
        self.write_scene("ask", "name: 用户卡片\n")
        overview = self.run_cast("show", extra_env=env)
        self.assertEqual(overview.stdout.count("场景 ask「"), 1)
        self.assertIn("场景 ask「用户卡片」", overview.stdout)

    # 场景：按需查看一个场景
    # 条件：卡片声明了执行边界、必填项、外部引用和后续提示
    # 预期：详情只列本场景，不读取引用内容，总览保留原有引导
    def test_show_one_scene_and_overview(self) -> None:
        self.configure_pair()
        self.write_scene("mine", "name: 核查\nwhen: 发布前\nexec: false\ntask: 目标 范围\ninclude: ../rules.md\nafter: 核对来源\n")
        detail = self.run_cast("show", "mine")
        self.assertEqual(detail.returncode, 0, detail.stderr)
        for item in ("mine", "核查", "发布前", "只看不改", "不运行", "目标", "范围", "rules.md", "核对来源",
                     "a → b", "model-a", "model-b", "--me"):
            self.assertIn(item, detail.stdout)
        known = self.run_cast("show", "mine", "--me", "a").stdout
        self.assertIn("找谁：b", known)
        self.assertNotIn("--me", known)
        overview = self.run_cast("show", "--me", "a").stdout
        for item in ("【讲给用户听】", "场景 review「"):
            self.assertNotIn(item, detail.stdout)
            self.assertIn(item, overview)
        self.assertNotIn("rules.md", overview)
        missing = self.run_cast("show", "missing")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("没有 missing 这个场景", missing.stderr)

    # 场景：首轮内联多份规范
    # 条件：引用相对路径和家目录文件，续聊前移走第一份
    # 预期：首轮保留正文顺序和内部分隔线，续聊无需再读文件
    def test_include_only_on_first_prompt(self) -> None:
        self.configure_pair()
        self.write_scene("mine", "include: ../one.md ~/two.md\n")
        first = self.cfg.parent / "one.md"
        first.write_text("---\ntitle: 元信息\n---\n第一份\n---\n正文", encoding="utf-8")
        (self.root / "two.md").write_text("第二份", encoding="utf-8")
        env = {"HOME": str(self.root), "USERPROFILE": str(self.root), "MOCK_MODE": "echo_prompt"}
        args = ("run", "mine", str(self.repo), "检查")
        result = self.run_cast(*args, extra_env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("元信息", result.stdout)
        self.assertIn("看一眼。\n\n[参考规范：one.md]\n第一份\n---\n正文\n\n[参考规范：two.md]\n第二份\n\n项目目录：", result.stdout)
        first.rename(self.root / "moved.md")
        follow = self.run_cast(*args, "--resume", "a:sess-1", extra_env=env)
        self.assertEqual(follow.returncode, 0, follow.stderr)
        self.assertNotIn("参考规范", follow.stdout)
        self.assertNotIn("第二份", follow.stdout)

    # 场景：用任务白名单筛选默认成员，再清空限制
    # 条件：旧状态没有 tasks，环境变量指定任务，显式参数可切换任务
    # 预期：清空只影响白名单，旧会话与任务轮次均保留
    def test_task_allow_and_clear(self) -> None:
        self.configure_pair()
        state = self.cfg.parent / "state.json"
        state.write_text('{"rounds":{"old:s":2},"failed":{}}', encoding="utf-8")
        self.assertIn("不限", self.run_cast("task", "demo").stdout)
        self.assertEqual(self.run_cast("task", "demo", "--allow", "b").returncode, 0)
        self.assertIn("白名单：b", self.run_cast("task", "demo").stdout)
        args = ("run", "check", str(self.repo), "看方案")
        env = {"AGENT_CAST_TASK": "demo"}
        self.assertIn("会话 ID：b:", self.run_cast(*args, extra_env=env).stdout)
        self.assertIn("会话 ID：a:", self.run_cast(*args, "--task", "other", extra_env=env).stdout)
        cleared = self.run_cast("task", "demo", "--allow", "default")
        self.assertIn("不限", cleared.stdout)
        self.assertIn("check：1", self.run_cast("task", "demo").stdout)
        saved = json.loads(state.read_text(encoding="utf-8"))
        self.assertEqual(saved["rounds"]["old:s"], 2)
        self.assertEqual(saved["tasks"]["demo"], {"allow": [], "rounds": {"check": 1}})
        self.assertIn("会话 ID：a:", self.run_cast(*args, extra_env=env).stdout)

    # 反面测试 · L3 场景和任务
    # 场景：规范不可用
    # 条件：路径不存在、指向目录或内容无法按 UTF-8 解码
    # 预期：派发前指出场景和具体路径
    def test_include_errors_stop_dispatch(self) -> None:
        self.configure_pair()
        (self.cfg.parent / "bad.txt").write_bytes(b"\xff")
        for filename in ("absent.md", "scenes", "bad.txt"):
            self.write_scene("mine", f"include: ../{filename}\n")
            result = self.run_cast("run", "mine", str(self.repo), "检查")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("mine", result.stderr)
            self.assertIn(str(self.cfg.parent / filename), result.stderr)
            self.assertNotIn("已交给", result.stderr)

    # 场景：限制任务可用成员
    # 条件：非法参数、点名或续聊越界、默认顺位无交集
    # 预期：保留原白名单，强制运行也不派发、不扣轮次
    def test_task_rejects_invalid_and_disallowed_members(self) -> None:
        self.configure_pair()
        self.assertEqual(self.run_cast("task", "demo", "--allow", "b").returncode, 0)
        for bad in ("", "a b"):
            self.assertEqual(self.run_cast("task", bad).returncode, 1)
            self.assertEqual(self.run_cast("run", "check", str(self.repo), "看方案", "--task", bad).returncode, 1)
        self.assertEqual(self.run_cast("task", "demo", "--allow", "a,missing").returncode, 1)
        self.assertEqual(self.run_cast("set", "check", "--order", "a").returncode, 0)
        for opts in (("--to", "a", "--force"), ("--resume", "a:s"), ()):
            result = self.run_cast("run", "check", str(self.repo), "看方案", "--task", "demo", *opts)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("白名单", result.stderr)
            self.assertNotIn("已交给", result.stderr)
        state = json.loads((self.cfg.parent / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["tasks"]["demo"], {"allow": ["b"], "rounds": {}})

    # 场景：切换成员和模型复核同一任务
    # 条件：失败、空回答和超时后依次拿到两个有效回答
    # 预期：只计成功轮次，第三次拦截，强制继续仍计数
    def test_task_rounds_across_members(self) -> None:
        self.configure_pair()
        self.assertEqual(self.run_cast("task", "demo", "--allow", "a,b").returncode, 0)
        args = ("run", "check", str(self.repo), "看方案", "--task", "demo")
        env = {"AGENT_CAST_RETRY_COOLDOWN": "0"}
        for mode in ("fail_error", "empty", "slow_ok"):
            failed = self.run_cast(*args, extra_env={**env, "MOCK_MODE": mode, "AGENT_CAST_TIMEOUT": "0.01"})
            self.assertEqual(failed.returncode, 2, failed.stderr)
        for member in ("a", "b"):
            result = self.run_cast(*args, "--to", member, extra_env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("任务 demo", result.stderr)
        self.assertIn("上限", result.stderr)
        self.assertNotIn("追问或复核请用", result.stderr)
        blocked = self.run_cast(*args, "--to", "a", "--model", "another")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("任务 demo", blocked.stderr)
        self.assertNotIn("已交给", blocked.stderr)
        self.assertEqual(self.run_cast(*args, "--force").returncode, 0)
        self.assertIn("check：3", self.run_cast("task", "demo").stdout)

    # 场景：两个成员争用最后一次复核机会
    # 条件：第一位尚未回答，随后调用失败
    # 预期：第二位先被拦住，失败后可重新使用这轮
    def test_task_last_round_is_not_dispatched_twice(self) -> None:
        self.configure_pair()
        args = ("run", "check", str(self.repo), "复核", "--task", "shared")
        self.assertEqual(self.run_cast(*args, "--to", "b").returncode, 0)
        env = dict(os.environ, AGENT_CAST_CONFIG=str(self.cfg), MOCK_MODE="wait_then_fail", PYTHONUTF8="1")
        env.pop("AGENT_CAST_ACTIVE", None)
        env.pop("AGENT_CAST_SCENES", None)
        ready = Path(self.fake_claude).with_suffix(".ready")
        with subprocess.Popen([sys.executable, str(CAST_PY), *args, "--to", "a"], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as pending:
            try:
                deadline = time.monotonic() + 10
                while not ready.exists() and pending.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(ready.exists())
                blocked = self.run_cast(*args, "--to", "b")
                self.assertEqual(blocked.returncode, 1, blocked.stderr)
                self.assertNotIn("已交给", blocked.stderr)
            finally:
                ready.unlink(missing_ok=True)
                pending.communicate(timeout=20)
        self.assertEqual(pending.returncode, 2)
        self.assertEqual(self.run_cast(*args, "--to", "b").returncode, 0)
        self.assertIn("check：2", self.run_cast("task", "shared").stdout)

    def test_run_codex_sandbox_args_and_header(self) -> None:
        fake = write_exec(
            self.root / "fake_codex.py",
            "import os, sys\n"
            "print('sandbox:', os.environ.get('MOCK_SANDBOX', 'danger-full-access'), file=sys.stderr)\n"
            "print(' '.join(sys.argv[1:]))\n",
        )
        self.write_config({
            "members": {"c": {"kind": "codex", "cmd": [sys.executable, fake]}},
            "tested": {}, "scenes": {},
        })
        args = ("run", "ask", str(self.repo), "hi", "--to", "c")
        bypass = "--dangerously-bypass-approvals-and-sandbox"
        for resume in ((), ("--resume", "c:session")):
            with self.subTest(resume=resume):
                default = self.run_cast(*args, *resume)
                self.assertEqual(default.returncode, 0, default.stderr)
                self.assertIn(bypass, default.stdout)
                self.assertNotIn("sandbox_mode=", default.stdout)

                isolated = self.run_cast(*args, *resume, "--sandbox", extra_env={"MOCK_SANDBOX": "workspace-write"})
                self.assertEqual(isolated.returncode, 0, isolated.stderr)
                self.assertIn('-c sandbox_mode="workspace-write"', isolated.stdout)
                self.assertNotIn(bypass, isolated.stdout)

        mismatch = self.run_cast(*args, "--sandbox")
        self.assertEqual(mismatch.returncode, 3, mismatch.stderr)
        self.assertIn("要 workspace-write，实际 danger-full-access", mismatch.stderr)

    def test_run_claude_sandbox_permissions(self) -> None:
        self.configure_pair()
        args = ("run", "ask", str(self.repo), "hi", "--to", "a")
        for flags in ((), ("--sandbox",)):
            with self.subTest(flags=flags):
                result = self.run_cast(*args, *flags, extra_env={"MOCK_MODE": "echo_args"})
                self.assertEqual(result.returncode, 0, result.stderr)
                command = result.stdout.splitlines()[0]
                if flags and os.name != "nt":
                    self.assertIn("--permission-mode acceptEdits", command)
                    self.assertNotIn("bypassPermissions", command)
                    self.assertEqual(json.loads(command.split("--settings ")[1]), {
                        "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True},
                    })
                else:
                    self.assertIn("--permission-mode bypassPermissions", command)
                    self.assertNotIn("--settings", command)

    # 场景：配置目录已有任务、会话、冷却记录和用户偏好
    # 条件：新入口执行场景设置和无任务派发，用户卡片覆盖内置卡片
    # 预期：原卡片不变，新偏好生效，历史记录与新会话均保留
    def test_existing_state_and_scene_preferences(self):
        self.configure_pair()
        self.write_scene("ask", "include: ../rules.md\n")
        card = self.cfg.parent / "scenes/ask.md"
        contents = card.read_bytes()
        (self.cfg.parent / "rules.md").write_text("原始要求", encoding="utf-8")
        state = self.cfg.parent / "state.json"
        tasks = {"old": {"allow": ["a"], "rounds": {"review": 1}}}
        failed = {"a": {"at": 1, "why": "old"}}
        state.write_text(json.dumps({"tasks": tasks, "rounds": {"a:prev": 1}, "failed": failed}))
        result = self.run_cast("set", "ask", "--order", "b")
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.run_cast("run", "ask", str(self.repo), "核实", extra_env={"MOCK_MODE": "echo_prompt"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("原始要求", result.stdout)
        self.assertEqual(card.read_bytes(), contents)
        self.assertEqual(json.loads(state.read_text()), {
            "tasks": tasks, "rounds": {"a:prev": 1, "b:sess-1": 1}, "failed": failed
        })
        config = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual(config["scenes"]["ask"]["order"], ["b"])
        self.assertTrue(config["tested"]["b"]["answers"])

    def configure_panel(self):
        fake = write_exec(self.root / "agy.py",
                          "import json,sys\nprint(json.dumps({'response':' '.join(sys.argv[1:]),'conversation_id':'discussion'}))")
        self.write_config({
            "members": {"other": {"kind": "claude", "cmd": self.fake_claude_cmd},
                        "antigravity": {"kind": "agy", "cmd": [sys.executable, fake]}},
            "tested": {}, "scenes": {"panel": {"order": ["other"]}},
        })
        self.write_scene("panel", "prefer: antigravity\nexec: false\n")
        return {"CODEX_HOME": str(self.root), "CODEX_THREAD_ID": "11111111-1111-1111-1111-111111111111"}

    # 场景：Codex 请 Neon 会审并补充一次澄清
    # 条件：原会话含可见问答、工具输出和内部消息，另一个成员排在首位
    # 预期：只把当前会话可见问答交给 Neon High 一次，其他场景不带原会话
    def test_panel_codex_messages_and_resume(self):
        env = self.configure_panel()
        folder = self.root / "sessions/2026/12/31"
        folder.mkdir(parents=True)
        thread = env["CODEX_THREAD_ID"]
        source = folder / f"rollout-2026-12-31T12-00-00-{thread}_part.jsonl"
        rows = [{"type": "session_meta", "payload": {"id": thread, "base_instructions": "PRIVATE"}}]
        for role, phase, text in [
            ("user", None, "# AGENTS.md instructions\nPRIVATE"), ("user", None, "用户原话"),
            ("assistant", "final_answer", "已交付的答复"), ("assistant", "commentary", "PRIVATE"),
            ("developer", None, "PRIVATE"), ("system", None, "PRIVATE"),
        ]:
            rows.append({"type": "response_item", "payload": {
                "type": "message", "role": role, "phase": phase,
                "content": [{"type": "input_text" if role == "user" else "output_text", "text": text}],
            }})
        rows.append({"type": "response_item", "payload": {"type": "function_call_output", "output": "PRIVATE"}})
        source.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        args = ("run", "panel", str(self.repo))
        result = self.run_cast(*args, "现实约束", extra_env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in ("--model gemini-4-neon-high", "用户原话", "已交付的答复", "现实约束", "antigravity:discussion"):
            self.assertIn(value, result.stdout)
        self.assertNotIn("PRIVATE", result.stdout)
        self.assertNotIn("--effort", result.stdout)
        other = self.run_cast("run", "ask", str(self.repo), "咨询", "--to", "antigravity", extra_env=env)
        self.assertEqual(other.returncode, 0, other.stderr)
        self.assertNotIn("用户原话", other.stdout)
        source.unlink()
        follow = self.run_cast(*args, "澄清", "--resume", "antigravity:discussion", extra_env=env)
        self.assertEqual(follow.returncode, 0, follow.stderr)
        self.assertIn("--conversation discussion", follow.stdout)
        self.assertNotIn("用户原话", follow.stdout)

    # 场景：会审目标不符或本地缺失当前会话
    # 条件：点名其他接收者、切换模型、找不到原会话或缺少 Antigravity
    # 预期：停止派发，不把会话带给其他成员
    def test_panel_refuses_other_recipient_or_missing_source(self):
        env = self.configure_panel()
        args = ("run", "panel", str(self.repo), "会审")
        for flags in (("--to", "other"), ("--resume", "other:s"), ("--model", "other"), ()):
            result = self.run_cast(*args, *flags, extra_env=env)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("已交给", result.stderr)
            self.assertIn("Neon High" if flags else "Codex", result.stderr)
        self.configure_pair()
        result = self.run_cast(*args, extra_env=env)
        self.assertIn("需要 Antigravity", result.stderr)
        self.assertNotIn("已交给", result.stderr)
