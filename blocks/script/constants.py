"""表达式检查和脚本补全共用随程序打包的引擎常量表。"""

from functools import cache
from pathlib import Path
import re


@cache
def constant_table():
    text = Path(__file__).with_name("constant.lua").read_text(encoding="utf-8-sig", errors="replace")
    return text, dict(re.findall(r"^([A-Z][A-Z0-9_]+)\s*=\s*(-?[^\s-]+)", text, re.M))
