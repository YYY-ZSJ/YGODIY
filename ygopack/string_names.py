"""扩展包 strings.conf 中由编号引用的字段和指示物名称。"""

SET_BASE_MASK = 0x0fff


def name_entries(text):
    for line in text.splitlines():
        parts = line.lstrip("\ufeff").split(None, 2)
        if len(parts) != 3 or parts[0] not in ("!setname", "!counter"):
            continue
        try:
            number = int(parts[1], 16 if parts[1].lower().startswith("0x") else 10)
        except ValueError:
            continue
        name = parts[2].partition("\t")[0].strip()
        if 0 < number <= 0xffff and name:
            yield "setnames" if parts[0] == "!setname" else "counters", hex(number), name


def read_names(texts):
    result = {"setnames": {}, "counters": {}}
    for text in texts:
        for kind, code, name in name_entries(text):
            previous = result[kind].setdefault(code, name)
            if previous != name:
                raise ValueError(f"编号 {code} 在同一个卡包中同时定义为「{previous}」和「{name}」。")
    return result


def field_number(value):
    text = str(value).strip()
    try:
        number = int(text, 16 if text.lower().startswith("0x") else 10)
    except ValueError:
        number = 0
    if not (0 < number <= 0xffff and number & SET_BASE_MASK):
        raise ValueError("字段编号须为 1～65535，基础编号不能为 0。可填十进制或 0x 开头的十六进制。")
    return number


def normalize_names(names, parse):
    result = {}
    for raw, name in (names or {}).items():
        key = parse(raw)
        if not isinstance(name, str) or not name.strip() or any(c in name for c in "\r\n\t\x00"):
            raise ValueError(f"编号 {key} 的名称无效。")
        if key in result and result[key] != name.strip():
            raise ValueError(f"同一个编号 {key} 有两个名称「{result[key]}」和「{name}」。")
        result[key] = name.strip()
    return result
