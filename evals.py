import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest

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
        reply = self.chat("Refund ORD-104")
        self.assertIn("[Defective Goods Addendum §1]", reply["message"])
        self.assertEqual(reply["approval"]["cents"], 10000)

    def test_conflicts_enterprise_fee(self):
        reply = self.chat("Refund ORD-102")
        self.assertIn("[Account Tier Rules §1]", reply["message"])
        self.assertEqual(reply["approval"]["cents"], 10000)

    def test_conflicts_eu_window(self):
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
        reply = self.chat("Check refund")
        self.assertEqual(reply["order_id"], "ORD-103")
        self.assertEqual(reply["approval"]["cents"], 8500)

    def test_chaos_temporary_503(self):
        reply = self.chat("Refund ORD-105", chaos=True)
        result = self.confirm(reply)
        self.assertEqual(result["status"], "success")
        self.assertIn("503", result["message"])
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
