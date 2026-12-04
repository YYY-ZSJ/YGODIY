"""写入游戏前，重新核查实际要安装的文件和目标扩展目录。"""
from contextlib import contextmanager
import filecmp
import hashlib
import os
import re
import shutil
import tempfile
import zipfile

from .expansion import project_id
from .expansion_index import file_numbers, installed_numbers


def in_expansions(path, expansions):
    if not expansions or not path:
        return False
    root = os.path.normcase(os.path.realpath(expansions))
    path = os.path.normcase(os.path.realpath(path))
    try:
        return os.path.commonpath((path, root)) == root
    except ValueError:
        return False


def own_filename(directory, filename, owner):
    if directory and owner:
        path = os.path.join(directory, filename)
        if os.path.isfile(path):
            try:
                with zipfile.ZipFile(path) as archive:
                    if project_id(archive) == owner:
                        return filename
            except (OSError, zipfile.BadZipFile):
                pass
    return None


def _legacy_contents(archive):
    entries = {i.filename: (i.file_size, i.CRC) for i in archive.infolist() if i.filename != "corres_srv.ini"}
    metadata = archive.read("corres_srv.ini") if "corres_srv.ini" in archive.namelist() else b""
    return entries, re.sub(rb"(?m)^YGODIYProjectId[ \t]*=.*\n?", b"", metadata)


def _same_pack(candidate, installed):
    if installed.lower().endswith(".cdb"):
        return filecmp.cmp(candidate, installed, shallow=False)
    with zipfile.ZipFile(candidate) as new, zipfile.ZipFile(installed) as old:
        a, b = project_id(new), project_id(old)
        if a and b:
            return a == b
        return _legacy_contents(new) == _legacy_contents(old)


def collision_messages(index, cards, fields, counters, limits=()):
    claimed = {}
    for key, owner in sorted(limits):
        for other, source in index.limits.get(key, ()):
            if other != owner:
                yield f"卡号 {owner} 的效果次数编号 {key} 与{source}的卡号 {other} 冲突，两张卡会共用次数"
        other = claimed.setdefault(key, owner)
        if other != owner:
            yield f"本包卡号 {other} 和 {owner} 会共用效果次数编号 {key}"
    for code in sorted(cards & index.cards.keys()):
        yield f"卡片或衍生物卡号 {code} 已被{index.cards[code]}占用"
    for label, entries, is_counter in (("字段", fields, False), ("指示物", counters, True)):
        definitions = {}
        for code, name in sorted(entries):
            if name:
                if code in definitions and definitions[code] != name:
                    yield f"本包的{label} {code} 同时定义为「{definitions[code]}」和「{name}」"
                definitions[code] = name
        for code, reason in index.name_conflicts(definitions, counters=is_counter).items():
            yield f"{label} {code}：{reason}"


def installed_problems(md_dir, expansions):
    """已安装页也能核查用户后来手动放入的扩展；只使用字段或指示物的卡包无需声明所有权。"""
    from .expansion_index import number_sources
    from .number_index import NumberIndex
    index = NumberIndex()
    issues = []
    for source, values, error in number_sources(md_dir, expansions):
        if error:
            issues.append(error)
            continue
        cards, fields, counters, limits = values
        definitions = {(code, name) for code, name in fields if name}
        labels = {(code, name) for code, name in counters if name}
        if source != "官方卡":
            # 散装 cdb 配套的 script/c卡号.lua 是同一张卡的资料与脚本。
            owned = cards
            if source.lower().endswith(".lua"):
                owned = {n for n in cards if not index.cards.get(n, "").lower().endswith(".cdb")}
            issues.extend(source + " · " + problem for problem in
                          collision_messages(index, owned, definitions, labels, limits))
        index.add(cards, definitions, labels, source, limits)
    return issues


def check_file(source, expansions, md_dir, destination, allow_update):
    skip = None
    if os.path.exists(destination):
        if not allow_update or not _same_pack(source, destination):
            raise ValueError(f"目标已有同名文件 {os.path.basename(destination)}，无法确认为同一卡包的更新。请改包名，或先在「已安装」中核对并卸载旧包。")
        skip = os.path.relpath(destination, expansions)
    existing = installed_numbers(md_dir, expansions, skip, strict=True)
    problems = list(collision_messages(existing, *file_numbers(source)))
    if problems:
        raise ValueError("编号冲突：\n" + "\n".join(problems))


@contextmanager
def _target_lock(expansions):
    key = os.path.normcase(os.path.realpath(expansions)).encode("utf-8")
    name = "ygodiy-install-" + hashlib.sha256(key).hexdigest() + ".lock"
    with open(os.path.join(tempfile.gettempdir(), name), "a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("另一个 YGODIY 正在安装卡包，请稍后重试。") from error
        yield


def install_file(source, expansions, md_dir, *, destination=None, allow_update=True):
    destination = os.path.abspath(destination or os.path.join(expansions, os.path.basename(source)))
    if not in_expansions(destination, expansions):
        raise ValueError("目标文件不在选定的扩展目录。")
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    with _target_lock(expansions), tempfile.TemporaryDirectory(prefix=".ygodiy-", dir=os.path.dirname(destination)) as folder:
        staged = os.path.join(folder, os.path.basename(destination))
        shutil.copyfile(source, staged)
        try:
            check_file(staged, expansions, md_dir, destination, allow_update)
        except zipfile.BadZipFile as error:
            raise ValueError(f"无法读取待安装或同名的扩展包：{error}") from error
        os.replace(staged, destination)
    return destination
