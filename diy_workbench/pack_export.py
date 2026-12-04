"""工作台导出的后台任务。写入游戏的文件统一通过目标目录的编号核查。"""
from contextlib import ExitStack
import os
import shutil
import tempfile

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
        if in_expansions(folder, target) or database and into_game:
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
                shutil.copyfile(out, save_to)
            return True, lines, "已导出到 " + save_to, False
        return False, lines, "导出了，但不能安装：%s（卡包在 %s）" % (note, out), False
