"""从导入、真实数据库、扩展目录及回收站入口验证编号冲突。"""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from blocks.catalog import new
from blocks.test_pack_effects import MAIN, TOKEN, TOKEN_CODE, MON, action, tab
from ygopack import cdb
from ygopack.expansion_index import installed_numbers
from ygopack.install import install_file, installed_problems
from ygopack.number_index import NumberIndex
from . import pack_import, project_numbers, store, token_catalog, transfer


def archive(path, cards, names="", owner="", scripts=()):
    with TemporaryDirectory() as d, ZipFile(path, "w") as z:
        db = Path(d) / "cards.cdb"
        cdb.write(str(db), cards)
        z.write(db, path.stem + ".cdb")
        z.writestr(path.stem + ".conf", names)
        z.writestr("corres_srv.ini", "PackName = 测试\n" + (f"YGODIYProjectId = {owner}\n" if owner else ""))
        for code, script in scripts:
            z.writestr(f"script/c{code}.lua", script)
    return path


def card(code, template=MON, **fields):
    return dict(dict(template, code=code, name="测试卡", cdb_desc=""), **fields)


class InstalledNumbers(unittest.TestCase):
    def test_late_pack_blocks_all_namespaces_and_preserves_previous_version(self):
        with TemporaryDirectory() as d:
            root, target = Path(d), Path(d) / "Expansions"
            source = root / "ygodiy-甲.ypk"
            owner = "a" * 32
            archive(source, [card(MAIN)], owner=owner)
            path = Path(install_file(source, target, None))
            original = path.read_bytes()
            archive(source, [card(MAIN), card(TOKEN_CODE, TOKEN)], "!setname 0x1a01 星羊\n!counter 0x1765 星光", owner)
            archive(target / "后来加入.zip", [card(MAIN), card(TOKEN_CODE)], "!setname 0xa01 新星\n!counter 0x1765 影")
            with self.assertRaises(ValueError) as issue:
                install_file(source, target, None)
            for word in (str(MAIN), str(TOKEN_CODE), "0xa01", "0x1a01", "0x1765", "后来加入.zip"):
                self.assertIn(word, str(issue.exception))
            self.assertEqual(path.read_bytes(), original)
            audit = installed_problems(None, target)
            self.assertTrue(any(str(MAIN) in line and "后来加入.zip" in line and "ygodiy-甲.ypk" in line for line in audit))
            (target / "后来加入.zip").unlink()
            self.assertFalse(installed_problems(None, target))
            install_file(source, target, None)
            self.assertEqual(path.read_bytes(), source.read_bytes())

    def test_field_membership_official_and_all_sources(self):
        with TemporaryDirectory() as d:
            game = Path(d)
            locale = game / "Data/locales/zh-CN"
            locale.mkdir(parents=True)
            cdb.write(str(locale / "cards.cdb"), [card(41, setcodes=[0x123, 0x8234, 0x345, 0xfa01])])
            (locale / "strings.conf").write_text("!setname 0x8 英雄\n!counter 0x1 魔力", encoding="utf8")
            additional = game / "Data/locales/en-US"
            additional.mkdir(parents=True)
            cdb.write(str(additional / "cards.cdb"), [card(51, setcodes=[0xcdef])])
            (additional / "strings.conf").write_text("!setname 0x8 HERO", encoding="utf8")
            target = game / "Expansions"
            target.mkdir()
            (target / "甲.conf").write_text("!counter 0x1 魔力\n!setname 0x8 英雄", encoding="utf8")
            (target / "乙.conf").write_text("\ufeff!counter\t0x1\t别的名字", encoding="utf8")
            sub = target / "script"
            sub.mkdir()
            (sub / "c465.lua").write_text("c:AddCounter(0x1055,1)\nreturn c:IsSetCard(0x1a02)", encoding="utf8")
            claimed = installed_numbers(str(game), str(target), strict=True)
            self.assertIn(465, claimed.cards)
            self.assertIn(51, claimed.cards)
            self.assertIn("0x1055", claimed.counters)
            self.assertEqual(store.next_setcode({}, [int(k, 16) for k in claimed.setnames]), "0xa03")
            self.assertIn("0x1008", claimed.name_conflicts({"0x1008": "独立字段"}))
            self.assertFalse(claimed.name_conflicts({"0x8": "英雄"}))
            self.assertIn("乙.conf", claimed.name_conflicts({"0x1":"魔力"}, counters=True)["0x1"])
            archive(game / "引用.ypk", [card(MAIN, setcodes=[0x8])])
            install_file(game / "引用.ypk", target, str(game))

    def test_same_filename_is_not_ownership_and_restore_is_checked(self):
        with TemporaryDirectory() as d:
            root, target = Path(d), Path(d) / "Expansions"
            source = archive(root / "ygodiy-星.ypk", [card(MAIN)], owner="a"*32)
            path = Path(install_file(source, target, None))
            archive(source, [card(MAIN+1)], owner="b"*32)
            with self.assertRaisesRegex(ValueError, "同名"):
                install_file(source, target, None)
            saved = root / "回收站"
            saved.mkdir()
            recycled = path.rename(saved / path.name)
            archive(target / "其他.ypk", [card(MAIN)])
            with self.assertRaisesRegex(ValueError, str(MAIN)):
                transfer.restore(str(recycled), str(target))
            self.assertTrue(recycled.exists())
            self.assertFalse(path.exists())
            (target / "其他.ypk").unlink()
            self.assertEqual(Path(transfer.restore(str(recycled), str(target))), path)

    def test_loose_database_and_its_script_are_one_card(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cdb.write(str(root / "散装.cdb"), [card(MAIN)])
            scripts = root / "script"
            scripts.mkdir()
            (scripts / f"c{MAIN}.lua").write_text("local s,id=GetID()", encoding="utf8")
            self.assertFalse(installed_problems(None, root))
            archive(root / "额外.ypk", [card(MAIN)])
            self.assertTrue(any(str(MAIN) in text for text in installed_problems(None, root)))

    def test_runtime_count_id_and_unreadable_archive(self):
        with TemporaryDirectory() as d:
            root, target = Path(d), Path(d) / "Expansions"
            target.mkdir()
            template = "local s,id,o=GetID()\nfunction s.initial_effect(c)\ne:SetCountLimit(1,%s)\nend"
            archive(target / "甲.ypk", [card(MAIN)], scripts=[(MAIN, template % "id+o")])
            source = archive(root / "乙.ypk", [card(MAIN+100)], scripts=[(MAIN+100, template % "id")])
            with self.assertRaisesRegex(ValueError, "效果次数编号"):
                install_file(source, target, None)
            (target / "甲.ypk").unlink()
            (target / "破损.zip").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "破损.zip"):
                install_file(source, target, None)
            self.assertFalse((target / source.name).exists())


class MergeNumbers(unittest.TestCase):
    def setUp(self):
        self.target = {"title":"目标", "tabs":[tab(MAIN, "已有普通卡", MON)]}
        self.manager = lambda: type("Manager", (), {"packs":[self.target]})()
        self._external_numbers = lambda _: NumberIndex()
        self._assets = lambda: ""

    def test_structured_import_rewrites_only_incoming_references(self):
        existing = token_catalog.create_resource(self.target, card(TOKEN_CODE, TOKEN, name="旧羊", atk=0))
        self.target["diy"].update(setnames={"0xa01":"外族"}, counters={"0x601":"旧指示物"})
        before = copy.deepcopy(self.target)
        actor = tab(MAIN, "新卡", MON, action("ignition", new("create_token", source="pack", code=TOKEN_CODE, name="新羊"),
                                            new("add_counter", counter="0x601")))
        actor["diy"]["setcodes"] = ["0x1a01"]
        actor["diy"]["tests"] = {"scenarios":[{"virtual_cards":{"sheep":{"pack_code":TOKEN_CODE, "setcodes":["0x2a01"]}}}]}
        incoming = {"kind":"card", "title":"新卡", "tabs":[actor],
                    "diy":{"setnames":{"0xa01":"新族","0x1a01":"分支","0x2a01":"另一支"},"counters":{"0x601":"新指示物"}}}
        token_catalog.create_resource(incoming, card(TOKEN_CODE, TOKEN, name="新羊", atk=2100))
        updated, merge, notes, issues = pack_import.prepare(incoming, self, self.target)
        self.assertTrue(merge)
        self.assertFalse(issues)
        self.assertGreaterEqual(len(notes), 4)
        self.assertEqual(before, self.target)
        actor, = updated["tabs"]
        token, = store.pack_tokens(updated)
        new_code = store.card_code(token["data"])
        self.assertNotEqual(new_code, TOKEN_CODE)
        self.assertNotEqual(store.card_code(actor["data"]), MAIN)
        self.assertEqual(existing["data"]["name"], "旧羊")
        self.assertEqual(token["data"]["ATK"], "2100")
        op = actor["diy"]["blocks"]["effects"][0]["operation"]
        self.assertEqual(op[0]["code"], new_code)
        self.assertIn(op[1]["counter"], updated["diy"]["counters"])
        self.assertLess(int(op[1]["counter"], 16), 0x1000)
        base = int(actor["diy"]["setcodes"][0], 16) & 0xfff
        self.assertNotEqual(base, 0xa01)
        fixture = actor["diy"]["tests"]["scenarios"][0]["virtual_cards"]["sheep"]
        self.assertEqual(fixture, {"pack_code":new_code,"setcodes":[hex(0x2000|base)]})

    def test_unknown_lua_kept_as_separate_draft(self):
        actor = tab(MAIN, "动态", MON)
        actor["diy"]["script"] = "local s,id=GetID()\nfunction s.make(tp,n) return Duel.CreateToken(tp,id+n) end"
        incoming = {"kind":"card", "title":"动态", "tabs":[actor]}
        before = copy.deepcopy(incoming)
        draft, merge, notes, conflicts = pack_import.prepare(incoming, self, self.target)
        self.assertFalse(merge)
        self.assertIn(str(MAIN), "\n".join(conflicts))
        self.assertIn("待改号", notes[0])
        self.assertEqual(draft["tabs"], incoming["tabs"])
        self.assertEqual(before, incoming)
