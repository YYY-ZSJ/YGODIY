"""衍生物目录、旧积木迁移及真实卡号引用的回归用例。"""
import copy
import tempfile
import unittest
from pathlib import Path

from blocks.catalog import BLOCKS, new
from blocks.check_proto import MON, TOKEN
from blocks.test_pack_effects import MAIN, TOKEN_CODE, action, activate, scene, tab
from ygopack import build, cardinfo, mdpro3, sqlite

from . import pack_cards, store, token_catalog as catalog


class TokenCatalogTests(unittest.TestCase):
    def test_legacy_inline_and_numbered_blocks(self):
        first = new("create_token", name="水滴", count=2, position="attack",
                    count_n=[new("num", value=2)])
        second = new("create_token", name="水滴")
        for n in (first, second):
            for field in ("source", "code"):
                n.pop(field, None)
        alias = {"block": "summon_pack_token", "code": MAIN + 2, "count": 1, "position": "defense", "count_n": []}
        actor = tab(MAIN, "生成者", MON, action("ignition", first, second, alias))
        pack = {"tabs": [actor]}
        self.assertNotIn("summon_pack_token", BLOCKS)
        self.assertIn("Duel.CreateToken(tp,id+1)", store.generate(actor).lua)
        self.assertIn("Duel.CreateToken(tp,id+2)", store.generate(actor).lua)
        lookup = catalog.entries(pack, {})
        self.assertEqual(catalog.selected_key(lookup, actor, second), ("pack", id(actor), 2))
        self.assertEqual(catalog.selected_key(lookup, actor, alias), ("pack", id(actor), 2))
        generated = catalog.promote(pack, [actor], set())
        self.assertEqual(pack['tabs'], [actor])
        self.assertEqual(len(store.pack_tokens(pack)), 2)
        self.assertEqual(set(pack_cards.index(pack)), {MAIN, MAIN + 1, MAIN + 2})
        self.assertEqual(len(generated), 2)
        self.assertEqual(first["count_n"], [new("num", value=2)])
        self.assertEqual(first["position"], "attack")
        self.assertIn("Duel.CreateToken(tp,%d)" % (MAIN + 1), store.generate(actor).lua)
        self.assertIn("Duel.CreateToken(tp,%d)" % (MAIN + 2), store.generate(actor).lua)
        self.assertEqual(cardinfo.token_records(store.card_diy(actor)["blocks"], MAIN), [])

    def test_shared_references_and_single_card_transfer(self):
        token = tab(TOKEN_CODE, "卡包衍生物", TOKEN)
        token["data"]["_image_ref"] = "测试卡图"
        token["diy"]["media"] = {"voice": "测试台词.ogg"}
        summon = new("create_token", source="pack", code=TOKEN_CODE, name="卡包衍生物")
        other = new("create_token", source="official", code=73915052, name="羊衍生物")
        a = tab(MAIN, "第一张", MON, action("ignition", summon, other))
        b = tab(MAIN + 10, "第二张", MON, action("ignition", copy.deepcopy(summon)))
        a["diy"]["tests"] = {"scenarios": [{"virtual_cards": {"羊": {"pack_code": TOKEN_CODE}}}]}
        pack = {"tabs": [a, b, token]}
        self.assertEqual(catalog.selection_tabs(pack, a), [a, token])
        rec = dict(catalog.record(catalog.entries(pack, {})[("pack", id(token), 0)]), code=TOKEN_CODE + 1, name="新名字", atk=-2)
        catalog.edit_card(token, rec)
        catalog.rewrite(pack, {TOKEN_CODE: (rec["code"], rec["name"])})
        for card in (a, b):
            self.assertIn("Duel.CreateToken(tp,%d)" % rec["code"], store.generate(card).lua)
            self.assertIn("新名字", store.generate(card).desc)
        self.assertEqual(a["diy"]["tests"]["scenarios"][0]["virtual_cards"]["羊"]["pack_code"], rec["code"])
        self.assertEqual(token["data"]["ATK"], "?")
        self.assertEqual(token["data"]["_image_ref"], "测试卡图")
        self.assertEqual(token["diy"]["media"], {"voice": "测试台词.ogg"})
        pack["tabs"].remove(token)
        catalog.rewrite(pack, {rec["code"]: (0, "")})
        self.assertIn("选择", store.generate(a).error)
        self.assertEqual(other["code"], 73915052)
        self.assertEqual(catalog.selection_tabs(pack, a), [a])

    def test_unassigned_legacy_tokens_and_external_dependencies(self):
        first = new("create_token", name="甲")
        second = new("create_token", name="乙")
        owner = tab(0, "未编号", MON, action("ignition", first, second))
        pack = {"tabs": [owner]}
        start = store.pack_diy(pack)["code_start"]
        rows = catalog.entries(pack, {})
        self.assertEqual([catalog.record(r)["code"] for r in rows.values()], [0, 0])
        catalog.promote(pack, [owner], {start})
        self.assertNotEqual(first["code"], start)
        self.assertNotEqual(first["code"], second["code"])

        legacy = tab(MAIN, "原卡", MON, action("ignition", new("create_token", name="旧衍生物")))
        actor = tab(MAIN + 6, "引用者", MON, action("ignition", new("summon_pack_token", code=MAIN + 1)))
        selected = catalog.selection_tabs({"tabs": [actor, legacy]}, actor)
        self.assertEqual([store.card_code(t["data"]) for t in selected], [MAIN + 6, MAIN + 1])
        self.assertEqual(selected[-1]["data"]["name"], "旧衍生物")

    def test_reimport_shared_dependency(self):
        from .transfer import export_file, read_ydiy
        token = tab(TOKEN_CODE, "星羊", TOKEN)
        actor = tab(MAIN, "召唤者", MON, action("ignition", new("summon_pack_token", code=TOKEN_CODE, name="星羊")))
        with tempfile.TemporaryDirectory() as dest:
            file = Path(dest) / "card.ydiy"
            export_file(file, "card", "召唤者", [actor, token], {}, dest)
            payload = read_ydiy(file, dest, {})
        tabs, incoming = payload["tabs"], store.pack_tokens(payload)
        self.assertEqual(len(tabs), 1)
        self.assertEqual(len(incoming), 1)
        fresh, notes = catalog.import_dependencies({"tabs": []}, tabs, incoming)
        self.assertEqual(fresh, list(incoming))
        self.assertFalse(notes)
        existing = tab(TOKEN_CODE, "星羊", TOKEN)
        for target in ({"tabs": [existing]}, {"tabs": [], "diy": {"tokens": [existing]}}):
            added, notes = catalog.import_dependencies(target, tabs, incoming)
            self.assertFalse(added)
            self.assertIn("星羊", notes[0])
            self.assertIn("星羊", store.generate(tabs[0]).desc)
        with self.assertRaisesRegex(ValueError, "已被占用"):
            catalog.import_dependencies({"tabs": [tab(TOKEN_CODE, "同号怪兽", MON)]}, tabs, incoming)

    def test_attached_without_art_is_summoned(self):
        from blocks.check_proto import regression_core
        from sandbox.worker import evaluate
        from unittest.mock import patch
        actor = tab(MAIN, "召唤者", MON)
        pack = {"tabs": [actor]}
        code = catalog.next_code(pack, {MAIN})
        catalog.create_resource(pack, dict(TOKEN, name="星羊", code=code, atk=1700, level=3))
        actor["diy"]["blocks"]["effects"] = [action("ignition", new("create_token", source="pack", code=code, count=2))]
        self.assertEqual(pack["tabs"], [actor])
        self.assertTrue(pack_cards.index(pack)[code]["attached"])
        case = scene({"0": {"mzone": ["self"]}}, [activate("self")], [
            {"check": "count", "card": "sheep", "in": "mzone", "eq": 2},
            {"check": "atk", "card": "sheep", "eq": 1700}, {"check": "level", "card": "sheep", "eq": 3}],
            sheep={"pack_code": code})
        doc = pack_cards.with_inputs(pack_cards.thin_card(actor), pack, [case])
        core = regression_core()
        core.overrides.clear()
        with patch("sandbox.core.Core", return_value=core):
            result = evaluate(dict(document=doc, scenario=case, runtime="local"))
        self.assertEqual(result["status"], "通过", result)

    def test_attached_assets_and_scoped_exports(self):
        import io
        from zipfile import ZipFile
        from PIL import Image
        from . import transfer
        actor = tab(MAIN, "召唤者", MON, action("ignition", new("summon_pack_token", code=TOKEN_CODE)))
        second = tab(MAIN + 100, "另一张卡", MON)
        pack = {"title": "整包", "tabs": [actor, second]}
        with tempfile.TemporaryDirectory() as folder:
            image = io.BytesIO()
            Image.new("RGB", (20, 25), "blue").save(image, "PNG")
            ref = transfer.save_artwork(image.getvalue(), folder)
            token = catalog.create_resource(pack, dict(TOKEN, code=TOKEN_CODE, name="有卡图", atk=-2,
                                                       artwork={"_image_ref": ref}))
            (Path(folder) / "cutin.png").write_bytes(image.getvalue())
            token["diy"] = {"media": {"closeup": "cutin.png"}}
            catalog.create_resource(pack, dict(TOKEN, code=TOKEN_CODE + 1, name="无卡图"))
            scope = catalog.single_pack(pack, actor, "单卡")
            self.assertEqual(scope["tabs"], [actor])
            self.assertEqual(store.pack_tokens(scope), [token])
            for selection, num_cards, num_tokens in ((scope, 1, 1), (pack, 2, 2)):
                kind = "card" if num_cards == 1 else "pack"
                manifest = store.manifest(selection, selection["tabs"])
                ydiy = str(Path(folder) / (kind + ".ydiy"))
                transfer.export_file(ydiy, kind, selection["title"], selection["tabs"], selection["diy"], folder)
                ypk, report = build.build_manifest(manifest, folder, folder, assets_dir=folder)
                self.assertTrue(report.ok, report.lines())
                with ZipFile(ypk) as archive:
                    self.assertIn("art/%d.jpg" % TOKEN_CODE, archive.namelist())
                    self.assertNotIn("art/%d.jpg" % (TOKEN_CODE + 1), archive.namelist())
                cdb, report = build.build_manifest(manifest, folder, folder, database_path=str(Path(folder)/(kind+".cdb")))
                self.assertTrue(report.ok, report.lines())
                for path in (ydiy, ypk, cdb):
                    restored = transfer.read_file(path, folder, {})
                    self.assertEqual(len(restored["tabs"]), num_cards)
                    docs = store.pack_tokens(restored)
                    self.assertEqual(len(docs), num_tokens)
                    if path == ypk:
                        raw = restored["tabs"][0]
                        self.assertEqual([store.card_code(d["data"]) for d in store.pack_tokens(
                            catalog.single_pack(restored, raw, "重新分享"))], [TOKEN_CODE])
                    rec = next(doc for doc in docs if store.card_code(doc["data"]) == TOKEN_CODE)
                    self.assertEqual(rec["data"]["ATK"], "?")
                    if path != cdb:
                        self.assertTrue(cardinfo.card_image_bytes(rec["data"], folder))
                        self.assertTrue((Path(folder)/rec["diy"]["media"]["closeup"]).is_file())
            assigned = store.assign_codes(pack["tabs"], TOKEN_CODE, 1, {TOKEN_CODE, TOKEN_CODE + 1})
            self.assertEqual([c for _, c in assigned], [TOKEN_CODE + 2, TOKEN_CODE + 3])

    def test_script_token_dependencies_after_game_import(self):
        from blocks.script import parse
        actor = tab(MAIN, "脚本卡", MON)
        pack = {"tabs": [actor]}
        first = catalog.create_resource(pack, dict(TOKEN, code=TOKEN_CODE, name="用到的"))
        second = catalog.create_resource(pack, dict(TOKEN, code=TOKEN_CODE + 1, name="备用"))
        for call, expected in (("Duel.CreateToken(tp,0x%x)" % TOKEN_CODE, [first]),
                               ("Duel.CreateToken(1-tp,%d)" % (TOKEN_CODE + 1), [second]),
                               ("Duel.CreateToken(tp,codes[i])", [first, second]),
                               ("-- Duel.CreateToken(tp,%d)" % TOKEN_CODE, [])):
            source = "local s,id=GetID()\nfunction s.initial_effect(c)\n%s\nend" % call
            for diy in ({"script": source}, {"blocks": {"effects": [parse(source)]}}):
                actor["diy"] = diy
                with self.subTest(call=call, fields=list(diy)):
                    scope = catalog.single_pack(pack, actor, "一张")
                    self.assertEqual(list(store.pack_tokens(scope)), expected)
                    payload = pack_cards.with_inputs(pack_cards.thin_card(actor), pack, [{}])
                    self.assertEqual(set(payload.get("_pack_inputs", {})), {doc["data"]["cardpass"] for doc in expected})

    def test_official_token_lookup_export_and_duel(self):
        from blocks.check_proto import regression_core
        from sandbox.worker import evaluate
        from unittest.mock import patch
        core = regression_core()
        official = mdpro3.official_tokens()
        sheep = 73915052
        self.assertTrue(all(n in official and official[n]["name"] == official[sheep]["name"] for n in range(sheep, sheep + 4)))
        actor = tab(MAIN, "召唤羊", MON, action("ignition", new("create_token", source="official", code=sheep, name=official[sheep]["name"])))
        model = store.card_diy(actor)["blocks"]
        self.assertEqual(cardinfo.referenced_tokens(model), set())
        self.assertEqual(cardinfo.referenced_tokens(model, "official"), {sheep})
        with tempfile.TemporaryDirectory() as d:
            path, report = build.build_manifest(store.manifest({"tabs": [actor]}, [actor]), d, d, database_path=str(Path(d)/"cards.cdb"))
            self.assertTrue(report.ok, report.lines())
            db = sqlite.connect(path, readonly=True)
            try:
                self.assertEqual(db.query("SELECT id FROM datas"), [(MAIN,)])
            finally:
                db.close()
        core.overrides.clear()
        case = scene({"0": {"mzone": ["self"]}}, [activate("self")],
                     [{"check": "count", "card": "sheep", "in": "mzone", "eq": 1}], sheep={"official_code": sheep})
        with patch("sandbox.core.Core", return_value=core):
            result = evaluate(dict(document=actor, scenario=case, runtime="local"))
        self.assertEqual(result["status"], "通过", result)
