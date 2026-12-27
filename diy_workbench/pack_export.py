"""工作台导出的后台任务。写入游戏的文件统一通过目标目录的编号核查。"""
from contextlib import ExitStack
import os
import shutil
import tempfile

from atomic_file import atomic_output
from ygopack import build, mdpro3
from ygopack.install import collision_messages, in_expansions, install_file
from ygopack.expansion_index import installed_numbers


def write(manifest, out_dir, assets, save_to, marks, verify, verify_lines):
    target, note = mdpro3.expansions_dir()
    game = mdpro3.target_game(target)
    database = bool(save_to and save_to.lower().endswith(".cdb"))
    into_game = bool(target and (not save_to or in_expansions(save_to, target)))
    with ExitStack() as stack:
        folder = out_dir
        if in_expansions(folder, target) or (database and into_game) or (save_to and not database):
            folder = stack.enter_context(tempfile.TemporaryDirectory())
        db_path = (os.path.join(folder, os.path.basename(save_to)) if into_game else save_to) if database else None
        stem = "ygodiy-" + build.slug(manifest["name"]) + ".ypk"
        skip = os.path.relpath(save_to, target) if into_game and save_to else stem
        index = installed_numbers(game, target, skip) if not database or into_game else None
        known = index.cards if index else {}
        out, report = build.build_manifest(manifest, out_dir, folder, assets, known, database_path=db_path)
        lines = [("×" if level == "错误" else "!", (card + "：" if card else "") + message)
                 for level, card, message in report.items]
        if into_game:
            issues = list(collision_messages(index, set(), manifest["setnames"].items(), manifest["counters"].items()))
            lines.extend(("×", issue) for issue in issues)
            if issues:
                return False, lines, "编号冲突，未安装。", False
        if not out:
            return False, lines, "导出失败，请先解决列出的错误。", False
        if not database:
            ok, details = verify(out)
            lines.extend(verify_lines(details))
            if not ok and not marks:
                return False, lines, "测试沙盒验证没有通过，没有安装。", True
            if marks:
                build.mark_unverified(out, marks)
                lines.append(("!", "卡包已标记「未通过验证」"))
        if into_game:
            try:
                dest = install_file(out, target, game, destination=save_to)
            except (ValueError, OSError) as error:
                lines.extend(("×", text) for text in str(error).splitlines())
                return False, lines, "安装失败，目标卡包保持原样。", False
            return True, lines, "已装进 %s · 重启 MDPro3 后生效" % dest, False
        if save_to:
            if not database and os.path.abspath(out) != os.path.abspath(save_to):
                with atomic_output(save_to) as temp:
                    shutil.copyfile(out, temp)
            return True, lines, "已导出到 " + save_to, False
        return False, lines, "导出了，但不能安装：%s（卡包在 %s）" % (note, out), False


def _verify_lines(vlines):
    """把测试沙盒的验证输出换成卡包页上的说法：字段名的几种读法合成一行，加载结果逐张列出。"""
    out, setname_bad, setname_seen = [], [], False
    for line in vlines:
        if line.startswith("      "):              # 上一行的细节（脚本报错、情景失败原因）
            out.append(("×", "    " + line.strip().lstrip("×").strip()))
            continue
        head, _, rest = line.partition("  ")
        rest = rest.strip()
        if head.startswith("字段"):
            setname_seen = True
            if head == "字段失败":
                setname_bad.append(rest)
        elif head == "加载通过":
            out.append(("√", "%s：脚本能被引擎加载，效果注册正常" % rest))
        elif head == "加载失败":
            out.append(("×", "%s：脚本加载出错" % rest))
        elif head == "情景通过":
            out.append(("√", "情景：%s" % rest))
        elif head == "情景失败":
            out.append(("×", "情景：%s" % rest))
        else:                                       # 「—     某卡（没有脚本）」
            name = line.lstrip("— ").strip().replace("（没有脚本）", "")
            out.append(("·", "%s：没有脚本（没有效果的卡不需要）" % name))
    head = [("×", "字段名：%s" % bad) for bad in setname_bad]
    if setname_seen and not setname_bad:
        head = [("√", "字段名在 MDPro3 里能显示（现在的版本和修好以后的版本都检查过）")]
    return head + out
