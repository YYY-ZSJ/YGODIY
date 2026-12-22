import json

from ..card_memory import rules, save_rules
from ..change_view import full_text
from ..drafts import comparison
from .support import AgentCase, draw


class Drafts(AgentCase):
    def setUp(self):
        super().setUp()
        self.record = {"messages": [self.answer]}

    def follow(self, tab=None, **kw):
        self.book.finish()
        self.answer = {}
        self.record["messages"].append(self.answer)
        self.plan = self.book.begin(tab or self.a, self.answer, "diy", True, record=self.record, **kw)

    def test_revision_and_diff(self):
        self.call("set_effect_blocks", model=draw(1))
        parent = self.plan
        self.follow()
        self.assertEqual(self.call("get_effect_blocks"), draw(1))
        self.assertFalse(self.plan.auto)
        self.call("set_effect_blocks", model=draw(2))
        self.assertEqual(parent.state, "superseded")
        self.assertFalse(self.book.apply(parent.id))
        report = self.answer["changes"]
        self.assertEqual(report["version"], 2)
        self.assertIn('"count": 2', comparison(report))
        self.assertEqual(self.a["diy"]["blocks"]["effects"], [])

    def test_recover_diff_without_reactivating_superseded_candidate(self):
        self.call("set_effect_blocks", model=draw(1))
        self.follow()
        self.call("set_effect_blocks", model=draw(2))
        self.book.finish()
        self.book.release()
        first, current = json.loads(json.dumps(self.record["messages"]))
        report = first["changes"]
        recovered = self.book.recover(current, {report["id"]: report})
        self.assertEqual(recovered.report()["difference"], current["changes"]["difference"])
        self.assertNotIn(report["id"], self.book.plans)

    def test_repeated_conflict_keeps_reference_card_fingerprint(self):
        self.call("read_card", card_uid="B")
        self.call("set_effect_blocks", model=draw(1))
        self.book.finish()
        self.b["data"]["level"] = 5
        for _ in range(2):
            self.assertFalse(self.book.apply(self.plan.id))
            self.assertIn("B", self.answer["draft"]["sources"])

    def test_inspection_keeps_original(self):
        self.call("set_effect_blocks", model=draw(2))
        parent = self.plan
        self.follow(readonly=True)
        self.assertEqual(self.call("get_effect_blocks"), draw(2))
        self.book.finish()
        self.assertNotIn("changes", self.answer)
        self.assertEqual(parent.state, "pending")

    def test_conflict_stops_inheritance(self):
        self.call("set_effect_blocks", model=draw(1))
        self.a["diy"]["blocks"] = draw(3)
        self.follow()
        self.assertIsNone(self.plan.previous_id)
        self.assertFalse(self.plan.auto)
        self.assertEqual(self.call("get_effect_blocks"), draw(3))

    def test_different_origin(self):
        self.call("set_effect_blocks", model=draw(1))
        self.follow(self.b)
        self.assertIsNone(self.plan.previous_id)
        self.assertEqual(self.call("get_effect_blocks", card_uid="A")["effects"], [])

    def test_new_card_review_and_resume(self):
        new = self.call("new_card", name="新卡")
        uid = new["card_uid"]
        self.call("set_effect_text", text="①：特有的设计稿。", card_uid=uid)
        self.book.stage("script", code="--手写示例代码", card_uid=uid)
        self.book.stage("tests", tests={"scenarios": [], "results": []}, card_uid=uid)
        self.book.finish()
        preview = full_text(self.answer["changes"])
        for field in ("特有的设计稿", "手写示例代码", "测试情景和结果"):
            self.assertIn(field, preview)
        item = json.loads(json.dumps(self.answer))
        self.book.release()
        recovered = self.book.recover(item)
        self.assertFalse(recovered.auto)
        self.assertEqual(recovered.working_document(uid)["diy"]["script"], "--手写示例代码")
        self.assertEqual(len(self.m.tabs), 2)

    def test_interrupted_resume_checks_source(self):
        self.call("set_effect_blocks", model=draw(1))
        self.answer["card_uid"] = "A"
        self.answer["continuation"] = {"plan_id": self.plan.id}
        self.book.finish(suspended=True)
        saved = json.loads(json.dumps(self.answer))
        self.book.release()
        p = self.book.recover(saved)
        self.assertFalse(p.finished)
        self.assertEqual(p.working_document("A")["diy"]["blocks"], draw(1))
        self.book.release()
        self.a["diy"]["blocks"] = draw(2)
        with self.assertRaises(ValueError):
            self.book.recover(saved)

    def test_followup_attachment_uses_candidate_metadata(self):
        from ..drafts import describe
        self.book.stage("script", code="-- 代码")
        self.call("set_effect_text", text="自己抽一张。")
        self.call("set_card_fields", mode="ocg", fields={"name": "新名字"})
        self.follow()
        snapshot = describe(self.plan, {"card_uid": "A", "card_label": "旧名字", "script_source": "积木生成"})
        self.assertEqual(snapshot["card_label"], "新名字")
        self.assertEqual(snapshot["script_source"], "手写整卡")
        self.assertTrue(snapshot["has_design"])

    def test_unattached_created_pack_continues_by_explicit_id(self):
        from ..drafts import describe
        from ..request_context import user_content
        self.book.finish()
        record = {"messages": []}
        first = {}
        self.book.begin(None, first, "diy", False, record=record)
        record["messages"].append(first)
        new = self.call("new_pack", title="新卡包")
        uid = new["cards"][0]["card_uid"]
        self.call("set_card_fields", card_uid=uid, mode="ocg", fields={"name": "候选甲"})
        self.book.finish()
        next_plan = self.book.begin(None, {}, "diy", True, record=record)
        self.assertFalse(next_plan.auto)
        self.assertIn(uid, user_content({"text": "继续上个方案"}, describe(next_plan, None)))
        pack = self.call("list_packs")[-1]
        self.assertTrue(pack["pending"])
        card = self.call("list_cards", pack_index=pack["index"])[0]
        self.assertEqual((card["card_uid"], card["title"]), (uid, "候选甲"))
        self.assertFalse(self.invoke("read_card")["ok"])
        self.call("set_effect_blocks", card_uid=uid, model=draw(2))
        self.assertEqual(self.call("get_effect_blocks", card_uid=uid), draw(2))
        self.assertEqual(len(self.m.packs), 1)

    def test_confirmed_rules_only_for_owner(self):
        self.m._request_write_state = lambda: None
        save_rules(self.m, self.a, "只看本卡")
        self.book.finish()
        self.book.begin(self.a, {}, "diy", False)
        self.assertEqual(self.call("read_card")["memory"], "只看本卡")
        self.assertEqual(self.call("read_card", card_uid="B")["memory"], "")
        with self.assertRaises(ValueError):
            save_rules(self.m, self.b, "误写")
        save_rules(self.m, self.a, "")
        self.assertFalse(rules(self.a))
