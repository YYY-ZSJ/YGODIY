"""用 Node 运行安卓的工程读写模块，复核桌面往返。文件选择器和系统绘制需另测。"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from diy_workbench import store, transfer
from ygopack.cardinfo import card_image_bytes


def android_roundtrip(folder, source, library, project):
    # CardFiles.java 读图后传给 WebView 的是图像引用，写回 ZIP 时再转换为条目名。
    with ZipFile(project) as archive:
        doc = json.loads(archive.read("manifest.json"))
        entry = doc["cards"][0]
        art = archive.read(entry["image"])
        entry["image"] = hashlib.sha256(art).hexdigest()
    (folder / "project.mjs").write_bytes(source)
    (folder / "library.json").write_bytes(library)
    js = """
        import { readFileSync } from "node:fs";
        import { fromManifest, manifest } from "./project.mjs";
        const { blocks } = JSON.parse(readFileSync("library.json"));
        const { pack, skipped } = fromManifest(JSON.parse(readFileSync(0)), blocks);
        pack.cards[0].style.zoom = 1.5;
        console.log(JSON.stringify([skipped, manifest(pack, pack.cards)]));
    """
    raw = subprocess.check_output(["node", "--input-type=module", "-e", js], cwd=folder,
                                  input=json.dumps(doc).encode(), timeout=30)
    skipped, mobile = json.loads(raw)
    assert mobile["cards"][0]["image"] == entry["image"]
    mobile["cards"][0]["image"] = "images/0.img"
    output = folder / "手机另存.ydiy"
    with ZipFile(output, "w") as archive:
        archive.writestr("manifest.json", json.dumps(mobile, ensure_ascii=False))
        archive.writestr("images/0.img", art)
    loaded = transfer.read_file(str(output), str(folder), {})["tabs"][0]
    assert card_image_bytes(loaded["data"], folder) == art
    for key in ("name", "cardpass", "ATK", "DEF", "effect_text"):
        assert loaded["data"][key] == entry["data"][key], key
    assert loaded["data"]["android_style"]["zoom"] == 1.5
    return skipped, loaded


def verify(source, library, *, published):
    keys = set(json.loads(library)["blocks"])
    if published:
        expected = json.loads((ROOT / "diy_workbench/android_1_0_blocks.json").read_bytes())
        assert keys == set(expected)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        card = transfer.read_file(str(ROOT / "docs/examples/star-dragon.ydiy"), temp, {})["tabs"][0]
        card["diy"]["script"] = store.generate(card).lua
        original = folder / "桌面原件.ydiy"
        for condition in (True, False):
            if not condition:
                card["diy"]["blocks"]["effects"][0]["condition"] = []
            transfer.export_file(original, "pack", "互导", [card], {}, temp)
            before = original.read_bytes()
            skipped, loaded = android_roundtrip(folder, source, library, original)
            assert original.read_bytes() == before
            assert "script" not in loaded["diy"] and "tests" not in loaded["diy"]
            assert "手写 Lua" in " ".join(transfer.android_warnings([card]))
            assert skipped == int(condition and "this_attacker" not in keys)
            actual = loaded["diy"]["blocks"]["effects"][0]
            assert bool(actual["condition"]) == (condition and not skipped)
            assert actual["operation"][0]["block"] == "draw"
            print(f"积木目录 {len(keys)} 种，含本卡攻击条件 {condition}，跳过 {skipped} 块，"
                  "卡号、文字、攻守、原图引用与手机裁切参数往返通过。手写 Lua 和测试仅在桌面原件保留。")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("请勿用 -O 跳过断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, help="可选，用本项目已核对的 1.0.0 发行包另测一遍")
    args = parser.parse_args()
    if args.apk:
        if hashlib.sha256(args.apk.read_bytes()).hexdigest() != "1a9de1e532b3cb30dd6e367ab99d29f1a73493921a1c5f95c45f0268a98050d4":
            parser.error("此测试只执行已经核验的 Android 1.0.0 发行包中的读写模块。")
        with ZipFile(args.apk) as apk:
            verify(apk.read("assets/project.js"), apk.read("assets/library.json"), published=True)
    verify((ROOT / "android/web/project.js").read_bytes(),
           (ROOT / "android/build/assets/library.json").read_bytes(), published=False)
