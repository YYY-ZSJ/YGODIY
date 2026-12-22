"""任务进度来自实际调用。一次模型请求只记一次用量，混合工具不拆分猜测。"""

from .usage import accumulate

STAGES = {
    "设计": {"analyze_effect", "set_effect_text", "check_effect_text", "compare_effect_text"},
    "检索": {"search_cards", "get_example", "get_lua_reference", "get_block_catalog", "get_guide", "get_pack_resources"},
    "生成": {"new_card", "copy_card", "new_pack", "copy_pack", "set_card_fields", "set_card_data"},
    "生成与编译": {"set_effect_blocks", "edit_block", "write_custom_lua", "write_card_script", "read_card_script"},
    "设计测试": {"suggest_scenarios", "write_test_scenario"},
    "对局测试": {"run_sandbox_test"},
    "调试": {"repair_effect"},
    "项目操作": {"export_pack", "install_pack", "delete_card", "delete_pack"},
}


def stage(name):
    return next((label for label, names in STAGES.items() if name in names), "读取与浏览")


def request_stage(config, completed):
    if config.get("purpose") == "compression":
        return "压缩"
    if completed is None:
        return "中断请求"
    stages = dict.fromkeys(stage(c.get("name")) for c in completed.get("tool_calls", []) if isinstance(c, dict))
    return "、".join(stages) or "回复"


def progress(answer, label, detail=""):
    if answer is None:
        return
    labels = answer.setdefault("stages", [])
    if not labels or labels[-1] != label:
        labels.append(label)
    answer["progress"] = " · ".join(filter(None, [label, detail]))


def tool_outcome(answer, name, result):
    data = result.get("data")
    detail = ""
    if not result["ok"]:
        detail = "未完成"
    elif isinstance(data, dict):
        if "compiled" in data:
            detail = "编译通过" if data["compiled"] else "待修正"
        if data.get("results"):
            reports = data["results"]
            detail = f'断言通过 {sum(r["status"] == "通过" for r in reports)}/{len(reports)}'
        if data.get("debug"):
            detail = data["debug"]
    progress(answer, stage(name), detail)


def grouped(requests):
    totals = {}
    for item in requests:
        model = item.get("actual_model") or item.get("model") or "未知模型"
        label = item.get("stage") or ("压缩" if item.get("purpose") == "compression" else "未分类")
        key = (model, label)
        totals[key] = accumulate(totals.get(key), item.get("usage") or {}, item.get("cost"))
    return totals
