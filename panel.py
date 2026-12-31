"""Neon 会审只分享当前 Codex 会话中可见的问答。"""
import json
import os
from pathlib import Path
import re

from cast import Fail


MEMBER = "antigravity"
MODEL = "gemini-4-neon-high"


def configure(config, opts=None):
    """只调整本次调用的配置，防止默认顺位或续聊把原会话发给其他成员。"""
    member = config["members"].get(MEMBER, {})
    if opts is not None:
        if member.get("kind") != "agy":
            raise Fail("专家会审需要 Antigravity，请先配置 antigravity 成员。", 1)
        prefix, colon, _ = opts.get("resume", "").partition(":")
        if (opts.get("to", MEMBER) != MEMBER or (colon and prefix != MEMBER)
                or opts.get("model", MODEL) != MODEL or opts.get("effort", "high") != "high"):
            raise Fail("专家会审仅使用 Antigravity 的 Gemini Neon High。", 1)
    config["scenes"]["panel"] = {
        "order": [MEMBER],
        "set": {MEMBER: {"model": MODEL, "effort": "high"}},
    }


def visible_text(message):
    role = message.get("role")
    if role == "assistant" and message.get("phase") != "final_answer":
        return ""
    if role not in ("user", "assistant"):
        return ""
    parts = []
    for part in message.get("content", []):
        if part.get("type") not in ("input_text", "output_text"):
            continue
        text = part["text"].strip()
        if text.startswith(("# AGENTS.md instructions", "<environment_context>", "<turn_aborted>")):
            continue
        if text.startswith("## Referenced chats with Codex:"):
            text = text.partition("## My request:")[2].strip()
        if text.startswith("<send_user_message_question_reply>"):
            replies = json.loads(text.partition(">")[2].rpartition("</")[0])
            text = "\n".join(f"{r['question']}\n{r['answer']}" for r in replies)
        if text:
            parts.append(text)
    return "\n".join(parts)


def codex_history():
    thread = os.getenv("CODEX_THREAD_ID")
    if not thread:
        return ""
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", thread):
        raise Fail("当前 Codex 会话 ID 无效。", 1)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    records = []
    for path in (home / "sessions").rglob(f"rollout-*-{thread}*.jsonl"):
        with path.open(encoding="utf-8") as stream:
            meta = json.loads(stream.readline())
            if meta["type"] != "session_meta" or meta["payload"].get("id") != thread:
                continue
            for line in stream:
                if not line.endswith("\n"):  # 写入中的末行留到下一次读取
                    break
                item = json.loads(line)
                msg = item["payload"]
                if item["type"] == "response_item" and msg.get("type") == "message":
                    text = visible_text(msg)
                    if text:
                        records.append({"role": msg["role"], "text": text})
        break
    if not records:
        raise Fail("未找到当前 Codex 会话的可见问答，未发起会审。", 1)
    return "\n\n[Codex 原会话，仅供参考]\n" + json.dumps(records, ensure_ascii=False)
