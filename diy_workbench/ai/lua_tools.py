"""自定义 Lua 兜底：写入、官方脚本参考和积木缺口日志；安全检查在 blocks.lua_guard。"""

import json
import os
import time

from blocks.catalog import new
from blocks.lua_guard import problems, reminders


class LuaTools:
    def __init__(self, operations):
        self.operations = operations

    def write(self, kind, description, code, reason, helpers=None, effect_index=None, card_uid=None, path=None):
        found = problems(code) + (problems(helpers, True) if helpers else [])
        if found:
            raise ValueError("Lua 没有通过安全检查：" + "；".join(found))
        from .block_patch import add_custom
        tree = self.operations._blocks(card_uid)
        effects = tree["effects"]
        if kind == "effect":
            if path:
                raise ValueError("完整效果只使用 effect_index。")
            node = new("custom_effect", zh=description, lua=code, helpers=helpers or "")
            if effect_index is None:
                effects.append(node)
            elif 0 <= effect_index < len(effects):
                effects[effect_index] = node
            else:
                raise ValueError(f"effect_index 超出范围，这张卡有 {len(effects)} 个效果。")
        else:
            if helpers:
                raise ValueError("局部判断和语句不能带辅助函数。")
            if path is None:
                if kind == "filter" or effect_index is None:
                    raise ValueError("请指定槽路径 path，筛选示例为 0.operation.0.cards.0.filter。")
                path = f"{effect_index}." + ("condition" if kind == "condition" else "operation")
            key = {"condition": "lua_condition", "filter": "f_lua", "statement": "raw"}[kind]
            node = new(key, zh=description, lua=code)
            index = add_custom(tree, path, node)
            if effect_index is not None and effect_index != index:
                raise ValueError("effect_index 与路径指向不同效果。")
            if kind != "statement":
                from blocks.lua_predicate import CompileError, parse_predicate
                try:
                    parse_predicate(node, event=effects[index]["block"] == "effect")
                except CompileError as error:
                    raise ValueError(str(error)) from error
        result = self.operations.changes.stage("blocks", model=tree, card_uid=card_uid, custom=[node])
        self.record_gap(description, reason, card_uid, "lua")
        return dict(result, custom_lua=True, tested=False, reminders=reminders(code + "\n" + (helpers or "")),
                    note=result.get("note", "") + " 只通过了安全检查，还没有证明能运行；请写情景并用run_sandbox_test测试。")

    def write_script(self, code, reason, card_uid=None):
        found = problems(code)
        if found:
            raise ValueError("Lua 没有通过安全检查：" + "；".join(found))
        result = self.operations.changes.stage("script", code=code, card_uid=card_uid)
        self.record_gap("整张卡改用手写脚本", reason, card_uid, "script")
        return dict(result, custom_lua=True, tested=False, reminders=reminders(code),
                    note=result.get("note", "") + " 只通过了安全检查，请写情景并用run_sandbox_test测试。")

    def gap(self, text, reason, card_uid=None):
        self.record_gap(text, reason, card_uid, "gap")
        return {"recorded": True}

    def record_gap(self, text, reason, card_uid, kind):
        from .gaps import log_path
        if getattr(self.operations, "evaluating", False):
            return
        plan = self.operations.changes.current
        uid = card_uid or (plan.target if plan else None)
        path = log_path()
        os.makedirs(path.parent, exist_ok=True)
        row = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "card_uid": uid, "text": text, "reason": reason}
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    @staticmethod
    def reference(**kwargs):
        from .lua_sources import reference
        return reference(**kwargs)
