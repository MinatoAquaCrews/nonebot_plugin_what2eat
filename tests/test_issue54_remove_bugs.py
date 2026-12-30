"""Regression tests for issue #54: safe food removal and greeting index checks."""

from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "nonebot_plugin_what2eat"


def _install_stubs() -> None:
    nonebot = types.ModuleType("nonebot")
    nonebot.Bot = object
    nonebot.get_bot = MagicMock()
    nonebot.get_driver = MagicMock(
        return_value=MagicMock(config=MagicMock(**{"dict": lambda: {}}))
    )
    # get_driver().config.dict() style
    driver = MagicMock()
    driver.config.dict.return_value = {}
    nonebot.get_driver = MagicMock(return_value=driver)
    nonebot.logger = MagicMock()
    nonebot.on_command = MagicMock(return_value=MagicMock())
    nonebot.on_regex = MagicMock(return_value=MagicMock())
    nonebot.require = MagicMock()
    sys.modules["nonebot"] = nonebot

    adapters = types.ModuleType("nonebot.adapters")
    onebot = types.ModuleType("nonebot.adapters.onebot")
    v11 = types.ModuleType("nonebot.adapters.onebot.v11")

    class _MsgSeg:
        def __init__(self, text: str = ""):
            self.text = text

        @classmethod
        def text(cls, value: str):
            return cls(value)

        def __str__(self):
            return self.text

        def __eq__(self, other):
            return isinstance(other, _MsgSeg) and self.text == other.text

    v11.ActionFailed = type("ActionFailed", (Exception,), {})
    v11.Bot = object
    v11.GroupMessageEvent = object
    v11.PrivateMessageEvent = object
    v11.Message = list
    v11.MessageSegment = _MsgSeg
    v11.MessageEvent = object
    v11.GROUP = object()
    v11.GROUP_ADMIN = object()
    v11.GROUP_OWNER = object()
    sys.modules["nonebot.adapters"] = adapters
    sys.modules["nonebot.adapters.onebot"] = onebot
    sys.modules["nonebot.adapters.onebot.v11"] = v11

    for name in [
        "nonebot.params",
        "nonebot.typing",
        "nonebot.matcher",
        "nonebot.permission",
        "nonebot.plugin",
        "nonebot_plugin_apscheduler",
    ]:
        sys.modules[name] = types.ModuleType(name)

    sys.modules["nonebot.params"].Arg = MagicMock()
    sys.modules["nonebot.params"].ArgStr = MagicMock()
    sys.modules["nonebot.params"].Depends = MagicMock()
    sys.modules["nonebot.params"].CommandArg = MagicMock()
    sys.modules["nonebot.params"].RegexMatched = MagicMock()
    sys.modules["nonebot.typing"].T_State = dict
    sys.modules["nonebot.matcher"].Matcher = object
    sys.modules["nonebot.permission"].SUPERUSER = object()
    sys.modules["nonebot.plugin"].PluginMetadata = type(
        "PluginMetadata", (), {"__init__": lambda self, **kwargs: None}
    )
    sys.modules["nonebot_plugin_apscheduler"].scheduler = MagicMock()


_install_stubs()

# Avoid executing package __init__ (pulls optional runtime plugins).
init_py = PKG / "__init__.py"
_init_backup = init_py.read_text(encoding="utf-8")
init_py.write_text(
    '"""Test-time stub to avoid importing optional NoneBot plugins."""\n',
    encoding="utf-8",
)

sys.path.insert(0, str(ROOT))

try:
    from nonebot_plugin_what2eat.data_source import EatingManager
    from nonebot_plugin_what2eat.utils import Meals
    import nonebot_plugin_what2eat.data_source as data_source
finally:
    init_py.write_text(_init_backup, encoding="utf-8")
    # Reload package marker so later imports see real __init__ if needed
    sys.modules.pop("nonebot_plugin_what2eat", None)


def test_remove_food_matched_removes_adjacent_same_image_items():
    mgr = object.__new__(EatingManager)
    img = "abc.image"
    mgr._eating = {
        "basic_food": [
            f"菜品A[CQ:image,file://{img}]",
            f"菜品B[CQ:image,file://{img}]",
            f"菜品C[CQ:image,file://{img}]",
            "无图菜",
        ],
        "group_food": {
            "100": [
                f"群菜A[CQ:image,file://{img}]",
                f"群菜B[CQ:image,file://{img}]",
            ]
        },
    }

    flag = EatingManager._remove_food_matched(mgr, img)

    assert flag is True
    assert mgr._eating["basic_food"] == ["无图菜"]
    assert mgr._eating["group_food"]["100"] == []


def test_remove_greeting_rejects_non_positive_index(monkeypatch):
    greetings = {
        "breakfast": ["早安", "午安", "晚安", "晚安喵"],
        "groups_id": {},
    }

    mgr = object.__new__(EatingManager)
    mgr._greetings_json = Path("greetings.json")

    monkeypatch.setattr(data_source, "load_json", lambda _path: greetings)
    saved = {}
    monkeypatch.setattr(
        data_source, "save_json", lambda _path, data: saved.update(data=data)
    )

    msg = EatingManager.remove_greeting(mgr, Meals.BREAKFAST, -1)
    assert "不合法" in str(msg)
    assert "data" not in saved
    assert greetings["breakfast"] == ["早安", "午安", "晚安", "晚安喵"]

    msg0 = EatingManager.remove_greeting(mgr, Meals.BREAKFAST, 0)
    assert "不合法" in str(msg0)
    assert greetings["breakfast"] == ["早安", "午安", "晚安", "晚安喵"]
