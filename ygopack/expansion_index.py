"""按实际文件重新汇总编号。缓存单个文件的解析，增删、替换扩展都会反映在下次核查中。"""
from contextlib import closing
from functools import lru_cache
import os
import re
import tempfile
import zipfile

from effect_model.counters import counter_code, script_codes
from effect_model.lua_numbers import masked_code, own_count_limits, setcode_positions
from . import cdb, sqlite
from .expansion import copy_database
from .number_index import NumberIndex
from .string_names import name_entries

_CARD_SCRIPT = re.compile(r"(?:^|/)c(\d+)\.lua$", re.I)
_EXTENSIONS = (".conf", ".cdb", ".ypk", ".zip", ".lua")


def _database(path, cards, fields, *, allow_empty=False):
    with closing(sqlite.connect(path, readonly=True)) as db:
        tables = {row[0].lower() for row in db.query("select name from sqlite_master where type='table'")}
        if not tables.intersection(("datas", "texts")) and not allow_empty:
            raise ValueError("数据库中找不到 datas 或 texts 表")
        for table in ("datas", "texts"):
            if table in tables:
                cards.update(row[0] for row in db.query("select id from " + table))
        if "datas" in tables and "setcode" in {col[1].lower() for col in db.query("pragma table_info(datas)")}:
            for (value,) in db.query("select distinct setcode from datas"):
                fields.update((hex(code), "") for code in cdb.unpack_setcode(value))


def _names(text, fields, counters):
    for kind, code, name in name_entries(text):
        (fields if kind == "setnames" else counters).add((code, name))


def _script(text, fields, counters, limits, card_id):
    limits.update(own_count_limits(text, card_id))
    for word in script_codes(text):
        try:
            counters.add((counter_code(word), ""))
        except ValueError:
            continue
    if "SetCard" in text or "listed_series" in text or "AddSetcode" in text:
        masked = masked_code(text)
        for a, b in setcode_positions(masked):
            word = masked[a:b]
            code = int(word, 16 if word.lower().startswith("0x") else 10)
            if 0 < code <= 0xffff:
                fields.add((hex(code), ""))


@lru_cache(maxsize=256)
def _file_index(path, signature, allow_empty):
    cards, fields, counters, limits = set(), set(), set(), set()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".cdb":
        _database(path, cards, fields, allow_empty=allow_empty)
    elif ext in (".conf", ".lua"):
        with open(path, encoding="utf-8-sig", errors="replace") as stream:
            text = stream.read()
        if ext == ".conf":
            _names(text, fields, counters)
        else:
            match = _CARD_SCRIPT.search(os.path.basename(path))
            if match:
                cards.add(int(match[1]))
            _script(text, fields, counters, limits, int(match[1]) if match else None)
    else:
        with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as tmp:
            for member in archive.infolist():
                name = member.filename.replace("\\", "/").lower()
                if name.endswith(".cdb"):
                    database = os.path.join(tmp, "pack.cdb")
                    copy_database(archive, member, database)
                    _database(database, cards, fields)
                elif name.endswith(".conf"):
                    _names(archive.read(member).decode("utf-8-sig", "replace"), fields, counters)
                elif name.endswith(".lua"):
                    match = _CARD_SCRIPT.search(name)
                    if match:
                        cards.add(int(match[1]))
                    _script(archive.read(member).decode("utf-8", "replace"), fields, counters, limits, int(match[1]) if match else None)
    return cards, fields, counters, limits


def file_numbers(path, *, allow_empty=False):
    path = os.path.abspath(path)
    stat = os.stat(path)
    return _file_index(path, (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino), allow_empty)


def _files(md_dir, expansions, skip_file):
    if md_dir:
        data = os.path.join(md_dir, "Data")
        for name in ("cards.cdb", "script.zip"):
            path = os.path.join(data, name)
            if os.path.isfile(path):
                yield path, "官方卡", name == "cards.cdb", False
        locales = os.path.join(data, "locales")
        if os.path.isdir(locales):
            languages = sorted(os.listdir(locales), key=lambda lang: (lang != "zh-CN", lang != "en-US", lang))
            have_names = False
            for lang in languages:
                db = os.path.join(locales, lang, "cards.cdb")
                conf = os.path.join(locales, lang, "strings.conf")
                if os.path.isfile(db):
                    yield db, "官方卡", False, False
                if os.path.isfile(conf):
                    yield conf, "官方卡", False, have_names
                    have_names = True
        expansions = expansions or os.path.join(md_dir, "Expansions")
    if expansions and os.path.isdir(expansions):
        skipped = os.path.normcase(os.path.normpath(skip_file or ""))
        def read_error(error):
            raise error
        for folder, dirs, files in os.walk(expansions, onerror=read_error):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(files):
                path = os.path.join(folder, name)
                rel = os.path.relpath(path, expansions)
                if name.lower().endswith(_EXTENSIONS) and os.path.normcase(rel) != skipped:
                    yield path, "扩展 " + rel, False, False


def number_sources(md_dir, expansions, skip_file=None):
    for path, source, allow_empty, translated in _files(md_dir, expansions, skip_file):
        try:
            values = file_numbers(path, allow_empty=allow_empty)
            if translated:
                cards, fields, counters, limits = values
                values = cards, {(k, "") for k, _ in fields}, {(k, "") for k, _ in counters}, limits
            yield source, values, ""
        except (OSError, sqlite.DatabaseError, zipfile.BadZipFile, ValueError, RuntimeError) as error:
            yield source, None, f"无法核查{source}（{os.path.basename(path)}）：{error}"


def installed_numbers(md_dir, expansions=None, skip_file=None, *, strict=False):
    result = NumberIndex()
    for source, values, error in number_sources(md_dir, expansions, skip_file):
        if error:
            if strict:
                raise ValueError(error)
            continue
        cards, fields, counters, limits = values
        result.add(cards, fields, counters, source, limits)
    return result


def installed_index(md_dir, expansions=None, skip_file=None, *, include_counters=False):
    result = installed_numbers(md_dir, expansions, skip_file)
    values = result.cards, result.labels(result.setnames)
    return (*values, result.labels(result.counters)) if include_counters else values
