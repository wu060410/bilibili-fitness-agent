"""Agent 密码门 AppTest：无密码 / 未解锁 / 错密码 / 对密码 / 次数上限。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

PRESET = "哪个训练部位最热？"
TEST_PASSWORD = "test-only-password"


def _run(password: str | None = None, session: dict | None = None) -> AppTest:
    os.environ.pop("DEEPSEEK_API_KEY", None)
    if password is None:
        os.environ.pop("AGENT_ACCESS_PASSWORD", None)
    else:
        os.environ["AGENT_ACCESS_PASSWORD"] = password
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    for key, value in (session or {}).items():
        at.session_state[key] = value
    at.run()
    assert not at.exception, at.exception
    return at


def _button_labels(at: AppTest) -> list[str]:
    return [b.label for b in at.button]


def _all_text(at: AppTest) -> str:
    parts = []
    for kind in ("info", "warning", "error", "caption", "markdown"):
        for el in getattr(at, kind, []):
            parts.append(str(getattr(el, "value", "")))
    return "\n".join(parts)


def test_no_password_no_key():
    at = _run(password=None)
    assert PRESET in _button_labels(at)
    assert len(at.chat_input) == 1
    assert "尚未配置 DeepSeek API Key" in _all_text(at)
    assert "本地模式" in _all_text(at)


def test_password_locked_hides_agent():
    at = _run(password=TEST_PASSWORD)
    assert PRESET not in _button_labels(at)
    assert len(at.chat_input) == 0
    assert any(t.label == "访问密码" for t in at.text_input)
    assert "解锁 Agent" in _button_labels(at)


def test_wrong_password_stays_locked():
    at = _run(password=TEST_PASSWORD)
    at.text_input(key="agent_password_input").set_value("wrong").run()
    at.button(key="agent_unlock_button").click().run()
    assert not at.exception, at.exception
    assert not at.session_state.get("agent_unlocked")
    assert PRESET not in _button_labels(at)
    assert "密码不正确" in _all_text(at)


def test_correct_password_unlocks_and_counts():
    at = _run(password=TEST_PASSWORD)
    at.text_input(key="agent_password_input").set_value(TEST_PASSWORD).run()
    at.button(key="agent_unlock_button").click().run()
    assert not at.exception, at.exception
    assert at.session_state.get("agent_unlocked") is True
    assert PRESET in _button_labels(at)
    assert len(at.chat_input) == 1
    # 无 Key 时提问返回配置提示，且计数 +1
    for b in at.button:
        if b.label == PRESET:
            b.click().run()
            break
    assert not at.exception, at.exception
    assert at.session_state.get("agent_question_count") == 1


def test_question_limit_reached():
    at = _run(
        password=TEST_PASSWORD,
        session={"agent_unlocked": True, "agent_question_count": 10},
    )
    assert "已达本会话提问上限" in _all_text(at)
    assert "本地演示不限次数" in _all_text(at)
    preset_buttons = [b for b in at.button if b.label == PRESET]
    assert preset_buttons and preset_buttons[0].disabled
    assert len(at.chat_input) == 1 and at.chat_input[0].disabled


if __name__ == "__main__":
    test_no_password_no_key()
    test_password_locked_hides_agent()
    test_wrong_password_stays_locked()
    test_correct_password_unlocks_and_counts()
    test_question_limit_reached()
    print("密码门测试全部通过 ✅")
