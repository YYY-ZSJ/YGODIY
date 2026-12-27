"""从桌面编辑器、教学内容、测试和实际图库生成发布清单。"""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app_version import VERSION
from blocks.catalog import BLOCKS, CATEGORY_ORDER
from diy_workbench.block_guide import courses
from diy_workbench.guide_practice import exercises
from scripts.update_cards import check_library, load_json_object

# 轻量测试必须能在没有运行素材、图库、模型密钥和本机游戏的干净源码上运行。
QUICK_TESTS = (
    "scripts.test_exports", "scripts.test_draft", "scripts.test_card_lookup", "scripts.test_library", "scripts.test_package",
    "scripts.test_compound.CompoundText", "scripts.test_script_status.ScriptStatus",
    "blocks.test_lua_predicate.PredicateSyntax", "blocks.test_conversion.Conversion.test_old_effects_match_original",
    "blocks.test_conversion.Conversion.test_export_requires_review",
    "diy_workbench.test_number_conflicts", "diy_workbench.test_studio", "diy_workbench.test_quick_card",
    "diy_workbench.ai.tests.test_focus", "diy_workbench.test_guide_learning",
)


def test_modules():
    for directory in ("blocks", "diy_workbench", "sandbox", "ygopack", "scripts", "tests"):
        for path in sorted((ROOT / directory).rglob("test_*.py")):
            yield ".".join(path.relative_to(ROOT).with_suffix("").parts)


def desktop_stats(*, run_tests=False, quick=False):
    if run_tests:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    lessons, rules = courses()
    loader = unittest.TestLoader()
    tests = loader.loadTestsFromNames(QUICK_TESTS if quick else list(test_modules()))
    if loader.errors:
        raise ValueError("\n".join(loader.errors))
    stats = dict(version=VERSION, blocks=len(BLOCKS), categories=len(CATEGORY_ORDER),
                 lessons=len(lessons), rules=len(rules), exercises=len(list(exercises())),
                 test_cases=tests.countTestCases())
    if run_tests:
        with tempfile.TemporaryDirectory(prefix="ygodiy-tests-") as root, patch.dict(
                os.environ, YGODIY_APP_DIR=root, YGODIY_AI_SETTINGS_DIR=root,
                YGODIY_NO_STATE_WRITE="1", YGODIY_SUPPRESS_DIALOG="1"):
            result = unittest.TextTestRunner().run(tests)
        if not result.wasSuccessful():
            raise SystemExit("桌面回归测试失败。")
        stats["skipped"] = len(result.skipped)
        if result.skipped:
            stats["skip_reasons"] = sorted({why for _, why in result.skipped})
        stats["passed"] = result.testsRun - len(result.skipped) - len(result.expectedFailures)
    return stats


def handbook_line(stats):
    return ("离线手册包含 {lessons} 节入门课程、{rules} 节决斗规则、{exercises} 道独立练习，"
            "以及 {categories} 类、{blocks} 种积木的逐块用法。").format(**stats)


def release_stats(library=None, artwork=None, *, run_tests=False):
    stats = desktop_stats(run_tests=run_tests)
    if handbook_line(stats) not in (ROOT / "README.md").read_text(encoding="utf-8"):
        raise ValueError("README 教学数量已过期，请更新为「%s」" % handbook_line(stats))
    if library and artwork:
        cards = load_json_object(library / "cards.json")
        images = check_library(cards, library, artwork)
        stats["library"] = dict(records=len(cards), **images, coverage=images["valid"] / images["expected"])
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, help="校验指定目录中的 cards.json、card_packs.json 和卡图")
    parser.add_argument("--run-tests", action="store_true", help="同时运行统计中的桌面测试")
    parser.add_argument("--quick", action="store_true", help="只运行无需运行素材和游戏的轻量回归")
    args = parser.parse_args()
    if args.quick:
        if args.library or args.run_tests:
            parser.error("--quick 单独使用，完整回归请使用 --run-tests")
        data = desktop_stats(run_tests=True, quick=True)
    else:
        data = release_stats(args.library, args.library / "卡图" if args.library else None, run_tests=args.run_tests)
    print(handbook_line(data))
    print(json.dumps(data, indent=2, ensure_ascii=False))
