"""对照决斗内核的三组编号。普通卡和衍生物共用卡号，字段的低 12 位决定家族。"""
from .string_names import SET_BASE_MASK


class NumberIndex:
    def __init__(self):
        self.cards = {}
        self.setnames = {}
        self.counters = {}
        self.limits = {}

    def add(self, cards, fields, counters, source, limits=()):
        for key, owner in limits:
            self.limits.setdefault(key, set()).add((owner, source))
        for code in cards:
            self.cards.setdefault(code, source)
        for table, entries in ((self.setnames, fields), (self.counters, counters)):
            for code, name in entries:
                table.setdefault(code, set()).add((name, source))

    @staticmethod
    def labels(table):
        """目录显示一个名称，冲突核查仍对照全部来源。"""
        return {code: min(entries, key=lambda entry: (not entry[0], entry[1] != "官方卡", entry))
                for code, entries in table.items()}

    def name_conflicts(self, definitions, *, counters=False):
        table = self.counters if counters else self.setnames
        family = {}
        if not counters:
            for key in table:
                family.setdefault(int(key, 16) & SET_BASE_MASK, []).append(key)
        conflicts = {}
        for code, name in definitions.items():
            entries = table.get(code, ())
            different = sorted((other, source) for other, source in entries if other and other != name)
            if different:
                other, source = different[0]
                conflicts[code] = f"「{name}」与{source}的「{other}」同号"
            elif any(other == name and other for other, _ in entries):
                continue
            elif entries:
                _, source = min(entries)
                conflicts[code] = f"「{name}」的编号已在{source}使用，无名称可确认是否相同"
            elif not counters:
                base = int(code, 16) & SET_BASE_MASK
                relatives = family.get(base)
                if relatives:
                    key = min(relatives, key=lambda k: int(k, 16))
                    other, source = min(table[key], key=lambda entry: (not entry[0], entry))
                    conflicts[code] = f"「{name}」与{source}的字段 {key}「{other or '未命名'}」共用基础编号 {hex(base)}"
        return conflicts
