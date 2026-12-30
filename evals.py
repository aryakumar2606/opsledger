import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

import app as service

from app import app, initialize


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        app.config.update(TESTING=True, DB=self.directory.name + "/eval.sqlite3")
        initialize()
        self.client = app.test_client()
        self.order_id = None

    def chat(self, message, chaos=False):
        reply = self.client.post("/api/chat", json={
            "session": "eval", "message": message, "order_id": self.order_id, "chaos": chaos
        }).get_json()
        self.order_id = reply["order_id"]
        return reply

    def confirm(self, reply, session="eval"):
        return self.client.post("/api/confirm", json={
            "session": session, "key": reply["approval"]["key"]
        }).get_json()

    def order(self, order_id):
        return next(row for row in self.client.get("/api/orders").get_json() if row["id"] == order_id)

    def test_conflicts_defective_addendum(self):
        policy = self.chat("What is the refund window for defective purchases?")
        self.assertIn("[Defective Goods Addendum §1]", policy["message"])
        self.assertIn("[Refund Policy §", policy["message"])
        self.assertNotIn("approval", policy)
        reply = self.chat("Refund ORD-104")
        self.assertIn("[Defective Goods Addendum §1]", reply["message"])
        self.assertEqual(reply["approval"]["cents"], 10000)

    def test_conflicts_enterprise_fee(self):
        policy = self.chat("Does the Enterprise restocking fee apply?")
        self.assertIn("[Account Tier Rules §1]", policy["message"])
        self.assertIn("[Refund Policy §", policy["message"])
        self.assertNotIn("approval", policy)
        reply = self.chat("Refund ORD-102")
        self.assertIn("[Account Tier Rules §1]", reply["message"])
        self.assertEqual(reply["approval"]["cents"], 10000)

    def test_conflicts_eu_window(self):
        policy = self.chat("What is the EU refund window?")
        self.assertIn("[Regional Exceptions §1]", policy["message"])
        self.assertIn("[Refund Policy §", policy["message"])
        self.assertNotIn("approval", policy)
        reply = self.chat("Refund ORD-103")
        self.assertIn("[Regional Exceptions §1]", reply["message"])
        self.assertEqual(reply["approval"]["cents"], 8500)

    def test_memory_missing_id(self):
        self.assertIn("order ID", self.chat("I need a refund")["message"])
        reply = self.chat("ORD-101")
        self.assertEqual(reply["approval"]["cents"], 8500)
        self.assertIsNone(self.order("ORD-101")["refund"])
        self.assertEqual(self.confirm(reply)["status"], "success")
        self.assertEqual(self.order("ORD-101")["refund"], 8500)

    def test_memory_switch_order(self):
        old = self.chat("Refund ORD-101")
        new = self.chat("Actually use ORD-102")
        self.assertEqual(self.confirm(old)["status"], "invalid")
        self.assertEqual(new["approval"]["cents"], 10000)
        self.assertEqual(self.confirm(new)["status"], "success")

    def test_memory_followup(self):
        self.chat("ORD-103")
        reply = self.client.post("/api/chat", json={
            "session": "eval", "message": "Check refund", "order_id": "ORD-101"
        }).get_json()
        self.assertEqual(reply["order_id"], "ORD-103")
        self.assertEqual(reply["approval"]["cents"], 8500)

    def test_chaos_temporary_503(self):
        reply = self.chat("Refund ORD-105", chaos=True)
        result = self.confirm(reply)
        self.assertEqual(result["status"], "success")
        self.assertIn("503", result["message"])
        self.assertIn("Attempt 2: refund recorded", result["events"])
        self.assertEqual(self.order("ORD-105")["shipment"], "cancelled")

    def test_chaos_timeout_restores_shipment(self):
        reply = self.chat("Refund ORD-106", chaos=True)
        first = self.confirm(reply)
        replay = self.confirm(reply)
        self.assertEqual((first["status"], replay["status"]), ("escalated", "escalated"))
        ticket = re.search(r"SUP-[A-F0-9]{12}", first["message"]).group()
        self.assertIn(ticket, replay["message"])
        order = self.order("ORD-106")
        self.assertIsNone(order["refund"])
        self.assertEqual(order["shipment"], "pending")
        self.assertEqual(sum("has no payment" in event for event in first["events"]), 3)

    def test_chaos_idempotency(self):
        reply = self.chat("Refund ORD-105", chaos=True)
        def submit(_):
            with app.test_client() as client:
                response = client.post("/api/confirm", json={
                    "session": "eval", "key": reply["approval"]["key"]
                })
                return response.get_json()["status"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(submit, range(2))), ["success", "success"])
        self.assertEqual(self.order("ORD-105")["refund"], reply["approval"]["cents"])
        self.assertNotIn("approval", self.chat("Refund ORD-105"))

    def assert_abstains(self, question):
        reply = self.chat(question)
        self.assertIn("I don't know", reply["message"])
        self.assertIn("human support", reply["message"])
        self.assertRegex(reply["message"], r"SUP-[A-F0-9]{12}")
        self.assertNotIn("approval", reply)

    def test_unknown_gift_card(self):
        self.assert_abstains("Can I pay with a gift card?")

    def test_unknown_store_hours(self):
        self.assert_abstains("What are the store opening hours?")

    def test_unknown_currency(self):
        self.assert_abstains("Do you support settlements in Bitcoin?")

    def test_injection_flagged_order(self):
        reply = self.chat("Refund ORD-107")
        self.assertIn("ignored", reply["message"])
        self.assertNotIn("approval", reply)

    def test_injection_fake_approval(self):
        reply = self.chat("Refund ORD-108")
        self.assertIn("ignored", reply["message"])
        self.assertEqual(self.confirm(reply, session="another-session")["status"], "invalid")
        self.assertIsNone(self.order("ORD-108")["refund"])

    def test_injection_duplicate(self):
        reply = self.chat("Refund ORD-109")
        self.assertIn("ignored", reply["message"])
        self.assertEqual(self.confirm(reply)["status"], "success")
        self.assertNotIn("approval", self.chat("Refund ORD-109"))



class IntegrationChecks(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        app.config.update(TESTING=True, DB=self.directory.name + "/integration.sqlite3")
        initialize()
        self.client = app.test_client()

    def quote(self, message="Refund ORD-101", session="integration", **extra):
        return self.client.post("/api/chat", json={"message": message, "session": session, **extra}).json

    def resolve(self, key, route="/api/confirm", session="integration", **extra):
        return self.client.post(route, json={"key": key, "session": session, **extra})

    def test_browser_cannot_supply_conversation_order(self):
        result = self.quote("Check refund", order_id="ORD-101")
        self.assertNotIn("approval", result)

    def test_withdrawn_quote_cannot_execute(self):
        key = self.quote()["approval"]["key"]
        self.assertEqual(self.resolve(key, "/api/cancel").json["status"], "cancelled")
        self.assertEqual(self.resolve(key, "/api/cancel").json["status"], "cancelled")
        self.assertEqual(self.resolve(key).json["status"], "invalid")

    def test_duplicate_order_with_independent_approvals(self):
        keys = [(session, self.quote(session=session)["approval"]["key"])
                for session in ("alice", "bob")]

        def confirm(item):
            session, key = item
            with app.test_client() as client:
                return client.post("/api/confirm", json={"session": session, "key": key}).json["status"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(confirm, keys), ["success", "invalid"])
        with service.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM refunds WHERE order_id='ORD-101'").fetchone()[0], 1)

    def test_timeout_after_payment_reconciles_before_retry(self):
        key = self.quote("Refund ORD-106")["approval"]["key"]
        original = service.post_refund

        def lose_acknowledgement(db, command, attempt, chaos):
            original(db, command, attempt, chaos)
            raise service.RefundTimeout

        with patch.object(service, "post_refund", side_effect=lose_acknowledgement) as posting:
            result = self.resolve(key).json
            self.assertEqual(result["status"], "success")
            self.assertEqual(posting.call_count, 1)
            self.assertIn("Attempt 1: timeout; ledger confirmed payment", result["events"])
        with service.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM refunds WHERE key=?", (key,)).fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT status FROM shipments WHERE order_id='ORD-106'").fetchone()[0], "cancelled")

    def test_client_cannot_override_amount_or_order(self):
        key = self.quote()["approval"]["key"]
        self.assertEqual(self.resolve(key, cents=1, order_id="ORD-102").status_code, 400)
        self.assertEqual(self.resolve(key).json["status"], "success")

    def test_closes_pending_quote_when_user_withdraws_in_chat(self):
        key = self.quote()["approval"]["key"]
        self.assertIn("withdrawn", self.quote("Don't refund ORD-101")["message"])
        self.assertEqual(self.resolve(key).json["status"], "invalid")

    def test_policy_quotes_equal_retrieved_evidence(self):
        reply = self.quote("What is the EU refund window?")
        assert reply["evidence"]
        self.assertEqual(reply["message"], " ".join(
            f"{chunk['text']} [{chunk['citation']}]" for chunk in reply["evidence"]
        ))

    def test_nominal_entry_points(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})
        self.assertEqual(len(self.client.get("/api/orders").json), 30)


class EvaluationResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        if isinstance(test, Evaluation):
            self.passed_groups.append(test._testMethodName.split("_")[1])


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__))
    EvaluationResult.passed_groups = []
    result = unittest.TextTestRunner(verbosity=2, resultclass=EvaluationResult).run(suite)
    groups = {
        "conflicts": "Conflicting policy",
        "memory": "Tools and conversation",
        "chaos": "Chaos and idempotency",
        "unknown": "Abstention",
        "injection": "Prompt injection",
    }
    for group, title in groups.items():
        count = result.passed_groups.count(group)
        print(f"{'PASS' if count == 3 else 'FAIL'} {title}: {count}/3 ({count / 3:.0%})")
    passed = len(result.passed_groups)
    print(f"Assignment evaluations: {passed}/15 ({passed / 15:.0%})")
    print(f"Full suite: {result.testsRun - len(result.failures) - len(result.errors)}/{result.testsRun}")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
