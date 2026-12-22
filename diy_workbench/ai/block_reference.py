"""从实际目录生成全局不变的参数参考；枚举表共用，避免重复占用上下文。"""

import json
from pathlib import Path

from blocks import CUSTOM_BLOCKS
from blocks.catalog import BLOCKS, effect_codes
from blocks.script.calls import BY_BLOCK, arguments

SAMPLES = (100009702, 100009704, 100009708, 100009711, 100009716, 100009742, 100009770, 100009773)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def full_catalog():
    enums, lines = {}, []
    for block in sorted(BLOCKS.values(), key=lambda item: item.key):
        if block.key in CUSTOM_BLOCKS:
            continue
        if block.key in BY_BLOCK:
            api = BY_BLOCK[block.key]
            lines.append("%s | %s | %s | %s" % (block.key, api, block.label, encoded(arguments(api))))
            continue
        fields, defaults = {}, block.defaults()
        for name, label, kind, option in block.fields:
            value = [label, kind, defaults[name]]
            if kind in ("choice", "multi", "code"):
                options = option if kind != "code" else [(row["name"], row["zh"]) for row in effect_codes()]
                key = encoded(options)
                if key not in enums:
                    enums[key] = "E%d" % (len(enums) + 1)
                value.append(enums[key])
            fields[name] = value
        slots = {name: [label, accepts, count, only] for name, label, accepts, count, only in block.slots}
        row = {"name": block.label, "kind": block.kind, "category": block.category, "fields": fields, "slots": slots}
        if block.hint:
            row["hint"] = block.hint
        lines.append(block.key + " | " + encoded(row))
    header = ["YGODIY_BLOCK_REFERENCE_V2 · 积木完整目录", "字段=[中文说明,类型,省略时默认值,可选值表编号(若有)]；枚举表项=[实际值,中文名]。",
              "每个块必填block；标量参数可省略用默认值。槽一律数组，槽项=[说明,接收类型,最多块数(0不限),限定块ID或null]。",
              "目录没有声明每个槽的最少数量；空槽在结构上可保留，编译可能要求补齐，见格式规范。不要把最多1块误解为必须1块。",
              "ls_api_ 行=[ID | Lua接口 | 中文用途 | 参数标签按序]，kind=ls_expr。以冒号开头的接口有receiver槽，参数依次对应arg0、arg1等槽。"
              "这两种槽都是最多1块ls_expr，最后的more槽可放额外参数。无标量字段。用get_block_catalog(ids)可展开槽名及默认值。",
              "可选值表：" + encoded({value: json.loads(key) for key, value in enums.items()})]
    return "\n".join(header + lines)


def examples():
    rows = json.loads(Path(__file__).with_name("block_examples.json").read_text(encoding="utf-8"))
    lines = ["完整效果树样例（来自blocks/samples；只提交schema和effects，card元数据不可提交；未删子树）。"]
    for row in rows:
        lines += [row["name"] + "：" + row["text"], encoded(row["model"])]
    return "\n".join(lines)


def reference():
    """仅常驻普通效果的名称索引。低层接口、参数和整树范例按需查。"""
    rows = [f"{item.key} {item.label}" for item in BLOCKS.values()
            if item.key not in CUSTOM_BLOCKS and not item.key.startswith("ls_")]
    return "常用积木 ID 和名称，未列出的接口也可检索：\n" + "\n".join(rows)
