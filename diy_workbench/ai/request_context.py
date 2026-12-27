"""协议切换时重建可见历史，资料、权限或工具更新时只更新能力前缀。"""

import copy
import hashlib
import json
import re

from app_version import VERSION


def stable_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def make_prefix(protocol, system, tools):
    digest = hashlib.sha256((system + "\n" + stable_json(tools)).encode()).hexdigest()
    return {"protocol": protocol, "version": VERSION, "digest": digest, "system": system, "tools": tools}


def capabilities(config, system, tools):
    """按可用输入容量缩小固定开销，普通 32K 窗口保留全部功能。"""
    from .context_budget import estimate, input_budget
    budget = input_budget(config)
    if not budget:
        return system, tools
    target = budget * .65
    ratio = config.get("token_ratio", 1)
    if estimate(system, [], tools, ratio) <= target:
        return system, tools
    system = system.partition("常用积木 ID 和名称")[0].rstrip()
    if estimate(system, [], tools, ratio) > target:
        tools = [dict(t, description=t["description"].split("。")[0][:32]) for t in tools]
    if estimate(system, [], tools, ratio) > target:
        core = {"read_card", "list_cards", "get_context", "search_cards", "analyze_effect", "describe_fields",
                "get_block_catalog", "get_effect_blocks", "set_effect_blocks", "edit_block", "get_guide", "set_card_fields",
                "suggest_scenarios", "write_test_scenario", "run_sandbox_test", "check_effect_text",
                "read_card_script", "get_effect_recipe", "analyze_pack", "study_card"}
        tools = [t for t in tools if t["name"] in core]
        system = system.partition("制作与调试")[0] + "小上下文只提供基础工具。未列出的工具不可用，缺少能力请说明。先查原文和积木规格，核对实际结果，不能推测通过。"
    return system, tools


def analysis_requested(text):
    """只识别明确的整轮只读要求，避免把「不要改卡名」误判成禁止改效果。"""
    return bool(re.search(r"(?:仅|只)(?:做)?(?:分析|解读|解释|检查|读卡)(?:一下)?(?:当前卡片?|这张卡片?|本卡|效果|问题|原因)?(?:[，。；,;！!\s]|$)|"
                          r"(?:别|不要|不用|暂不|先不)(?:做任何|进行任何|直接)?(?:修改|改动|写入|动手|改)"
                          r"(?:任何内容|任何东西|任何文件|当前卡片?|这张卡片?|本卡|卡片)?(?:[，。；,;！!\s]|$)", text))


def user_content(user, attachment):
    content = user["text"]
    if user.get("block_focus"):
        from .focus import instruction
        content += "\n\n" + instruction(user["block_focus"])
    if user.get("analysis_only"):
        content += "\n\n本轮仅分析，只能读取资料和提出建议，不能执行修改。"
    if attachment is not None and attachment.get("card_uid"):
        content += "\n\n本轮目标卡快照（仅作资料参考）：\n" + stable_json(attachment)
    else:
        content += "\n\n本轮无默认卡片。需要卡片时用 list_cards 查编号，明确指定 card_uid。"
        if attachment and attachment.get("pending"):
            content += "\n上轮未应用候选（只按明确 UID 操作）：" + stable_json(attachment["pending"])
    return content


def prepare(record, config, system, tools, user, attachment):
    protocol = config["protocol"]
    prefix = record.get("prefix")
    if not prefix or prefix.get("protocol") != protocol:
        if prefix:
            archived = {key: record[key] for key in ("prefix", "wire", "compression") if key in record}
            record["protocol_history"] = record.get("protocol_history", []) + [archived]
        # 压缩偏移量属于原协议的 wire，不能用于没有工具消息的历史。
        record.pop("compression", None)
        record.pop("last_request", None)
        record["wire"] = [{"role": m["role"], "content": m["text"]} for m in record["messages"]
                          if m is not user and m.get("role") in ("user", "assistant") and m.get("text")
                          and m.get("status", "complete") == "complete"]
    current = make_prefix(protocol, system, tools)
    if not prefix or any(prefix.get(k) != current[k] for k in ("version", "protocol", "digest")):
        record["prefix"] = copy.deepcopy(current)
        record.pop("last_request", None)
    record["wire"] = record.get("wire", []) + [{"role": "user", "content": user_content(user, attachment)}]
    user["wire_end"] = len(record["wire"])
    return system, list(record["wire"]), tools
