"""导出卡包。

    python -m ygopack 清单.json                      # 导出到清单旁边，并用测试沙盒验证
    python -m ygopack 清单.json --install            # 验证通过后放进 MDPro3 的扩展目录（自动查找或自定义的）
    python -m ygopack 清单.json --out 目录 --no-verify
"""

import argparse
import os
import json
import uuid
import tempfile
from contextlib import ExitStack
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from ygopack import build, mdpro3  # noqa: E402


def main():
    ap = argparse.ArgumentParser(prog="python -m ygopack", description="把 DIY 卡导出成 MDPro3 / ygopro 的扩展包")
    ap.add_argument("manifest", help="卡包清单（JSON）")
    ap.add_argument("--out", help="输出目录（默认：清单所在目录）")
    ap.add_argument("--assets", help="卡片数据用 _image_ref 引用卡图时的资源目录（默认：YGODIY 的「制卡器标签页资源」）")
    ap.add_argument("--no-verify", action="store_true", help="不用测试沙盒验证")
    ap.add_argument("--install", action="store_true", help="放进 MDPro3 的扩展目录")
    args = ap.parse_args()

    assets = args.assets or os.path.join(mdpro3.app_dir(), "制卡器标签页资源")
    from ygopack.install import in_expansions, install_file
    target, note = mdpro3.expansions_dir()
    md_dir = mdpro3.target_game(target)
    with open(args.manifest, encoding="utf-8") as f:
        manifest = json.load(f)
    if not manifest.get("project_id"):
        identity = manifest.get("id") or os.path.normcase(os.path.realpath(args.manifest))
        manifest["project_id"] = uuid.uuid5(uuid.NAMESPACE_URL, "urn:ygodiy:manifest:" + identity).hex
    root = os.path.dirname(os.path.abspath(args.manifest))
    output = os.path.abspath(args.out or root)
    stem = "ygodiy-" + build.slug(manifest.get("name") or "DIY") + ".ypk"
    destination = os.path.join(output, stem)
    direct = in_expansions(destination, target)
    if args.install and not target:
        print("不能安装：%s" % note)
        return 1
    known = build.known_codes(md_dir, skip_file=stem, expansions=target)
    print("已对照本地可读取的 %d 个卡号" % len(known))
    with ExitStack() as stack:
        folder = stack.enter_context(tempfile.TemporaryDirectory()) if direct else output
        out, report = build.build_manifest(manifest, root, folder, assets, known)
        for line in report.lines():
            print(line)
        if not out:
            return 1
        if not args.no_verify:
            from ygopack.verify import verify
            scenarios = [os.path.join(root, p) for p in manifest.get("scenarios", [])]
            ok, lines = verify(out, scenarios)
            for line in lines:
                print(line)
            if not ok:
                print("验证没有通过，没有安装")
                return 1
        if args.install or direct:
            try:
                dest = install_file(out, target, md_dir, destination=destination if direct else None)
            except (ValueError, OSError) as error:
                print("安装失败：%s" % error)
                return 1
            print("已放进 %s（%s）。MDPro3 要重启后才会读到新卡。" % (dest, note))
        else:
            print("已导出：%s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
