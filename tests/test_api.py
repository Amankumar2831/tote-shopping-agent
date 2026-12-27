import unittest

from fastapi.testclient import TestClient

from app.main import app


class ShoppingAssistantTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.session_id = "test-suite"
        self.client.post("/api/reset", json={"session_id": self.session_id})

    def test_health_and_static_assets(self) -> None:
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/styles.css").status_code, 200)
        self.assertEqual(self.client.get("/static/app.js").status_code, 200)

        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        body = health.json()
        self.assertEqual(body["status"], "ok")
        self.assertGreaterEqual(body["catalog_count"], 20)

    def test_four_demo_scenarios_in_sequence(self) -> None:
        # 1. Multi-intent search under price cap
        r1 = self.client.post(
            "/api/chat",
            json={"message": "Find black gym t-shirts or earbuds under ₹2,000", "session_id": self.session_id},
        )
        self.assertEqual(r1.status_code, 200)
        products = r1.json()["products"]
        ids = {p["id"] for p in products}
        self.assertIn("P007", ids)
        self.assertIn("P001", ids)
        self.assertTrue(all(p["price_inr"] <= 2000 for p in products))

        # 2. Add the first result using session context
        first_id = products[0]["id"]
        r2 = self.client.post(
            "/api/chat",
            json={"message": "Add the first result to my cart", "session_id": self.session_id},
        )
        self.assertEqual(r2.status_code, 200)
        cart2 = r2.json()["cart"]
        self.assertEqual(cart2["item_count"], 1)
        self.assertEqual(cart2["items"][0]["product_id"], first_id)

        # 3. Enforce budget guardrail
        r3 = self.client.post(
            "/api/chat",
            json={"message": "Check my cart total against a ₹2,500 budget", "session_id": self.session_id},
        )
        self.assertEqual(r3.status_code, 200)
        cart3 = r3.json()["cart"]
        self.assertEqual(cart3["budget_inr"], 2500)
        self.assertEqual(cart3["budget_status"], "ok")

        # 4. Track sample order
        r4 = self.client.post(
            "/api/chat",
            json={"message": "Where is my order ORD-1001?", "session_id": self.session_id},
        )
        self.assertEqual(r4.status_code, 200)
        self.assertEqual(r4.json()["order"]["order_id"], "ORD-1001")
        self.assertEqual(r4.json()["order"]["status"], "In Transit")

    def test_compare_running_shoes(self) -> None:
        resp = self.client.post(
            "/api/chat",
            json={"message": "Compare running shoes", "session_id": self.session_id},
        )
        self.assertEqual(resp.status_code, 200)
        comparison = resp.json()["comparison"]
        self.assertIsNotNone(comparison)
        self.assertEqual({row["id"] for row in comparison["rows"]}, {"P009", "P010", "P011"})

    def test_validation_and_edge_cases(self) -> None:
        # Empty chat input rejected
        empty = self.client.post("/api/chat", json={"message": "   ", "session_id": self.session_id})
        self.assertEqual(empty.status_code, 422)

        # Missing product / order return 404
        self.assertEqual(self.client.get("/api/products/P999").status_code, 404)
        self.assertEqual(self.client.get("/api/orders/ORD-9999").status_code, 404)

        # Out-of-stock item blocked gracefully
        oos_api = self.client.post(
            "/api/cart",
            json={"action": "add", "product_id": "P006", "session_id": self.session_id},
        )
        self.assertEqual(oos_api.status_code, 400)

        oos_chat = self.client.post(
            "/api/chat",
            json={"message": "Add P006 to my cart", "session_id": self.session_id},
        )
        self.assertEqual(oos_chat.status_code, 200)
        self.assertIn("out of stock", oos_chat.json()["reply"].lower())

        # Invalid order ID suggests sample IDs
        bad_order = self.client.post(
            "/api/chat",
            json={"message": "Where is my order ORD-9999?", "session_id": self.session_id},
        )
        self.assertEqual(bad_order.status_code, 200)
        self.assertIn("ORD-1001", bad_order.json()["reply"])

    def test_over_budget_alert(self) -> None:
        self.client.post(
            "/api/chat",
            json={"message": "Check my cart total against a ₹2,500 budget", "session_id": self.session_id},
        )
        resp = self.client.post(
            "/api/chat",
            json={"message": "Add 3 P001 to my cart", "session_id": self.session_id},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["cart"]["budget_status"], "over")
        self.assertIn("over your", resp.json()["reply"].lower())


if __name__ == "__main__":
    unittest.main()
