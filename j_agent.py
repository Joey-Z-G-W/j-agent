#!/usr/bin/env python3
"""JoeySkills 入口。场景、任务与权限策略归 j-agent，调度和模型通信复用 agent-cast。"""
from __future__ import annotations

import contextlib
import glob
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agent-cast"))
import cast
from cast import Fail, config_path, fcntl, load, options, state_lock
import permissions
import panel


def scene_sources():
    # 先列低优先级目录。同名文件由用户配置覆盖仓库配置，最后才回落到内置卡片。
    extra = os.environ.get("AGENT_CAST_SCENES", "").split(os.pathsep)
    folders = [Path(config_path()).parent / "scenes", *(Path(p).expanduser() for p in extra if p)]
    return {p.stem: p for folder in reversed(folders) for p in folder.glob("*.md")}


def scene_text(path, expand=False):
    text = path.read_text(encoding="utf-8")
    header, sep, body = text.partition("\n---\n")
    refs = []
    for line in header.splitlines():
        if line.strip().startswith("include:"):
            refs.extend((path.parent / Path(p).expanduser()).resolve() for p in line.split(":", 1)[1].split())
    header = re.sub(r"^[ \t]*include:.*\n?", "", header, flags=re.M).rstrip()
    if expand and refs:
        first, again, rest = body.partition("\n=== 再来一轮 ===\n")
        for ref in refs:
            try:
                content = ref.read_text(encoding="utf-8")
            except (OSError, ValueError) as err:
                raise Fail(f"场景 {path.stem} 无法读取 {ref}：{err}", 1)
            content = re.sub(r"\A---\n.*?^---\n", "", content, count=1, flags=re.M | re.S)
            first = f"{first.rstrip()}\n\n[参考规范：{ref.name}]\n{content.rstrip()}"
        body = first + again + rest
    return header + sep + body, refs


def show_one(args):
    me_arg = options(args, "--me").get("me")
    if len(args) != 1:
        raise Fail("用法：show [场景] [--me <成员>]", 1)
    config = load()
    if args[0] == "panel":
        panel.configure(config)
    me = cast.detect_me(config, me_arg)
    if me and me not in config["members"]:
        raise Fail(f"没有 {me} 这个成员", 1)
    source = scene_sources().get(args[0])
    if source:
        text, refs = scene_text(source)
        scene = cast.parse_scene_text(source.stem, text)
    else:
        scene, refs = cast.scene_of(args[0]), []
    print(f"场景 {scene['id']}「{scene['name']}」：{scene['when']}")
    access = "仅可修改项目目录内的文件，不提交" if scene["write"] else "只看不改"
    print(f"边界：{access}，{'可运行' if scene['exec'] else '不运行'}项目代码和测试。")
    if scene["task"]:
        print(f"任务要素：{'、'.join(scene['task'])}")
    if refs:
        print("引用文件（include）：\n  " + "\n  ".join(map(str, refs)))
    print(f"接下来：{scene['after'] or cast.AFTER}")
    print(cast.scene_line(config, scene, me))
    if not me:
        print("未自动认出当前成员，调用 show/run 时请加 --me <成员>。")


def read_state():
    path = Path(cast.state_path())
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for key in ("tasks", "failed", "rounds"):
        state.setdefault(key, {})
    return state


def validate_task_id(task_id: str) -> None:
    if not task_id or re.search(r"\s", task_id):
        raise Fail("任务 ID 不能为空或含有空白字符", 1)


def task(args: list[str]) -> None:
    raw = options(args, "--allow").get("allow")
    if len(args) != 1:
        raise Fail("用法：task <ID> [--allow 成员1,成员2|default]", 1)
    task_id = args[0]
    validate_task_id(task_id)
    with state_lock():
        state = read_state()
        entry = state["tasks"].setdefault(task_id, {"allow": [], "rounds": {}})
        if raw is not None:
            members = load()["members"]
            allow = [] if raw == "default" else [name.strip() for name in raw.split(",")]
            for name in allow:
                if name not in members:
                    raise Fail(f"没有 {name!r} 这个成员，现有：{'、'.join(members)}", 1)
            entry["allow"] = allow
            cast.save_state(state)
    print(f"任务 {task_id} 白名单：{'、'.join(entry['allow']) or '不限'}")
    print("已用有效轮次：" + ("，".join(f"{k}：{v}" for k, v in sorted(entry["rounds"].items())) or "暂无"))


def reserve_task_round(task_id: str, scene_id: str, remaining: int, reservation: contextlib.ExitStack) -> None:
    """在 state_lock 内为本次调用临时占一轮，失败时随调用退出自动释放。"""
    folder = os.path.dirname(config_path()) or "."
    key = hashlib.sha256(f"{task_id}\0{scene_id}".encode()).hexdigest()
    prefix = f".cast-round-{key}-"
    for path in glob.glob(os.path.join(glob.escape(folder), prefix + "*.tmp")):
        # Windows 关闭句柄时自动删除临时文件。POSIX 进程被强杀后可能留下文件，但锁已释放。
        if fcntl is not None:
            try:
                with open(path, "rb") as f:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                continue
            except FileNotFoundError:
                continue
            except BlockingIOError:
                pass
        remaining -= 1
        if remaining <= 0:
            raise Fail(f"任务 {task_id} 的场景 {scene_id} 剩余轮次正在执行，请等回答后再试。", 1)
    slot = reservation.enter_context(tempfile.NamedTemporaryFile(dir=folder, prefix=prefix, suffix=".tmp"))
    if fcntl is not None:
        fcntl.flock(slot, fcntl.LOCK_EX)


@contextlib.contextmanager
def scene_config(config, selected=None, expand=False, last_round=False):
    """将场景渲染成上游原生格式。每次调用独立，避免并行任务覆盖彼此的配置。"""
    sources = scene_sources()
    original = config_path()
    with tempfile.TemporaryDirectory(prefix="j-agent-") as tmp:
        folder = Path(tmp) / "scenes"
        folder.mkdir()
        if last_round and selected not in sources:
            sources[selected] = ROOT / "agent-cast" / "scenes" / f"{selected}.md"
        for name, source in sources.items():
            if selected is None or name == selected:
                text, _ = scene_text(source, expand)
                if expand and name == "panel":
                    text += panel.codex_history()
                if last_round:
                    # 跨成员开新会话时，最后一轮的提示也要遵守任务剩余次数。
                    text = re.sub(r"^max_rounds:.*$", "max_rounds: 1", text, count=1, flags=re.M)
                (folder / source.name).write_text(text, encoding="utf-8")
        os.environ["AGENT_CAST_CONFIG"] = str(Path(tmp) / "config.json")
        try:
            cast.save(config)
            yield
        finally:
            os.environ["AGENT_CAST_CONFIG"] = original


def prepare_task(args, config, scene, opts, state, reservation):
    task_id = opts["task"]
    validate_task_id(task_id)
    entry = state["tasks"].get(task_id, {})
    allow = entry.get("allow")
    if allow:
        name = opts.get("to")
        resume = opts.get("resume", "")
        prefix, colon, _ = resume.partition(":")
        if colon and (prefix in config["members"] or not name):
            if name and name != prefix:
                raise Fail("--to 与 --resume 里的成员不一致", 1)
            name = prefix
        if not name:
            order = [n for n in cast.order_of(config, scene) if n in allow]
            me = cast.detect_me(config, opts.get("me"))
            name = next((n for n in order if n != me), None) or next(iter(order), None)
            if name:
                args.extend(["--to", name])
        if name not in allow:
            raise Fail(f"任务 {task_id} 的白名单不允许派给 {name or '当前可用成员'}", 1)
    limit = scene["max_rounds"]
    if limit and "--force" not in args:
        remaining = limit - entry.get("rounds", {}).get(scene["id"], 0)
        if remaining <= 0:
            raise Fail(f"任务 {task_id} 的场景 {scene['id']} 已达轮次上限（最多 {limit} 轮）", 1)
        reserve_task_round(task_id, scene["id"], remaining, reservation)
        return remaining == 1 and not opts.get("resume")
    return False


def merge_result(config, updated, before, after, task_id, scene, reservation):
    """上游只写会话轮次、冷却和试跑结果。锁内只合并本次变化，保留其他任务的写入。"""
    with state_lock():
        state = read_state()
        for key in ("rounds", "failed"):
            for name, value in after[key].items():
                if before[key].get(name) != value:
                    state[key][name] = value
            for name in before[key].keys() - after[key].keys():
                if state[key].get(name) == before[key][name]:
                    state[key].pop(name)
        if task_id:
            entry = state["tasks"].setdefault(task_id, {"allow": [], "rounds": {}})
            rounds = entry["rounds"]
            key = scene["id"]
            rounds[key] = rounds.get(key, 0) + 1
            if scene["max_rounds"] and rounds[key] >= scene["max_rounds"]:
                cast.say(f"任务 {task_id} 的场景 {key} 已达轮次上限（共 {scene['max_rounds']} 轮）")
        if task_id or any(before[k] != after[k] for k in ("rounds", "failed")):
            cast.save_state(state)
        reservation.close()
        if config["tested"] != updated["tested"]:
            latest = load()
            for name, result in updated["tested"].items():
                if name in latest["members"] and result != config["tested"].get(name):
                    latest["tested"][name] = result
            cast.save(latest)


def dispatch(command, args):
    opts = {}
    selected = None
    if command == "run":
        sandbox = cast.flags(args, "--sandbox")
        task_opt = options(args, "--task")
        positional = args.copy()
        cast.flags(positional, "--force", "--allow-dirty")
        opts = options(positional, "--to", "--resume", "--me", "--model", "--effort", "--diff")
        if len(positional) != 3:
            raise Fail("用法：run <场景> <目录> <任务> [--task ID] [--sandbox]", 1)
        selected = positional[0]
        if task_opt or os.getenv("AGENT_CAST_TASK"):
            opts["task"] = task_opt.get("task", os.getenv("AGENT_CAST_TASK"))
    else:
        sandbox = False
    if not sandbox:
        # 只有外层命令注册非沙箱启动器，原版入口和 --sandbox 均沿用上游调度表。
        cast.CALL.update(codex=permissions.codex, claude=permissions.claude)
    with contextlib.ExitStack() as reservation:
        config = load()
        if selected == "panel":
            panel.configure(config, opts)
        with state_lock():
            before = read_state()
            scene = None
            last_round = False
            if "task" in opts:
                source = scene_sources().get(selected)
                scene = cast.parse_scene_text(selected, scene_text(source)[0]) if source else cast.scene_of(selected)
                last_round = prepare_task(args, config, scene, opts, before, reservation)
        expand = bool(selected and not opts.get("resume"))
        result = None
        answered = False
        try:
            with scene_config(config, selected, expand, last_round):
                cast.save_state({k: before[k] for k in ("rounds", "failed")})
                try:
                    cast.COMMANDS[command](args)
                    answered = True
                except SystemExit as exc:
                    answered = exc.code == 3  # 上游已交付回答，但检测到权限或目录异常
                    raise
                finally:
                    result = load(), cast.load_state()
        finally:
            if result:
                updated, after = result
                task_id = opts.get("task") if answered else None
                merge_result(config, updated, before, after, task_id, scene, reservation)


def main():
    args = sys.argv[1:]
    if not args or args[0] not in (*cast.COMMANDS, "task"):
        print("j_agent.py show [场景] | task <ID> [--allow a,b] | run <场景> <目录> <任务> [--task ID] [--sandbox]")
        cast.main()
    if os.getenv(cast.MARK):
        raise Fail("被派出的成员不能再派发任务", 5)
    command = args.pop(0)
    if command in ("run", "test"):
        dispatch(command, args)
    elif command == "task":
        task(args)
    elif command == "show":
        positional = args.copy()
        options(positional, "--me")
        if positional:
            show_one(args)
        else:
            config = load()
            panel.configure(config)
            with scene_config(config):
                cast.show(args)
    elif command == "set":
        with state_lock():
            with scene_config(load()):
                cast.set_scene(args)
                updated = load()
            cast.save(updated)
    else:
        cast.main()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    os.environ.setdefault("AGENT_CAST_CONFIG", str(Path.home() / ".config/j-agent/config.json"))
    try:
        main()
    except Fail as error:
        cast.say(str(error))
        sys.exit(error.code)
    except (OSError, ValueError) as error:
        cast.say(str(error))
        sys.exit(1)
