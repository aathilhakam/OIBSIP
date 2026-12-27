"""Tests for the responsive BMI web application's Python API."""

import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

from src.main import app as vercel_app
from web_app import BMIRequestHandler, calculate_result, handler


class WebCalculationTests(unittest.TestCase):
    """Check age-aware interpretation and validation at the Python boundary."""

    def test_adult_result_uses_existing_bmi_categories(self):
        result = calculate_result(
            {"age": 30, "weight_kg": 70, "height_m": 1.75}
        )
        self.assertEqual(result["bmi"], 22.86)
        self.assertEqual(result["category"], "Normal")
        self.assertTrue(result["is_adult"])

    def test_under_20_result_has_no_adult_category(self):
        result = calculate_result(
            {"age": 19, "weight_kg": 70, "height_m": 1.75}
        )
        self.assertIsNone(result["category"])
        self.assertFalse(result["is_adult"])
        self.assertIn("age- and sex-specific growth charts", result["interpretation"])
        self.assertIsNone(result["stage_guidance"])

    def test_each_adult_category_has_distinct_supportive_guidance(self):
        measurements = (
            (45, 1.7, "Underweight"),
            (70, 1.75, "Normal"),
            (80, 1.7, "Overweight"),
            (100, 1.7, "Obese"),
        )
        guidance = []
        for weight, height, expected_category in measurements:
            with self.subTest(category=expected_category):
                result = calculate_result(
                    {"age": 30, "weight_kg": weight, "height_m": height}
                )
                self.assertEqual(result["category"], expected_category)
                self.assertTrue(result["guidance_title"])
                self.assertTrue(result["stage_guidance"])
                guidance.append(result["stage_guidance"])
        self.assertEqual(len(set(guidance)), 4)

    def test_rejects_invalid_age_weight_and_height(self):
        invalid_payloads = (
            {"age": 19.5, "weight_kg": 70, "height_m": 1.75},
            {"age": 0, "weight_kg": 70, "height_m": 1.75},
            {"age": 30, "weight_kg": float("nan"), "height_m": 1.75},
            {"age": 30, "weight_kg": 70, "height_m": float("inf")},
            {"age": 30, "weight_kg": 0, "height_m": 1.75},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    calculate_result(payload)

    def test_vercel_exports_the_handler_class(self):
        self.assertIs(vercel_app, handler)
        self.assertIs(BMIRequestHandler, handler)


class WebServerTests(unittest.TestCase):
    """Exercise the local HTTP routes without launching a browser."""

    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), BMIRequestHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_server)

    def _stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=2)
        self.server.server_close()

    def _request(self, method, path, body=None):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=3
        )
        encoded_body = None if body is None else json.dumps(body)
        connection.request(
            method,
            path,
            body=encoded_body,
            headers={"Content-Type": "application/json"} if body is not None else {},
        )
        response = connection.getresponse()
        payload = response.read()
        connection.close()
        return response.status, response.getheader("Content-Type"), payload

    def test_serves_homepage_assets(self):
        for path, expected_type in (
            ("/", "text/html"),
            ("/styles.css", "text/css"),
            ("/app.js", "text/javascript"),
        ):
            with self.subTest(path=path):
                status, content_type, body = self._request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(expected_type, content_type)
                self.assertTrue(body)

    def test_routes_ignore_query_strings(self):
        status, content_type, body = self._request(
            "GET", "/styles.css?cache=1"
        )
        self.assertEqual(status, 200)
        self.assertIn("text/css", content_type)
        self.assertTrue(body)

        status, _, body = self._request(
            "POST",
            "/api/calculate?source=homepage",
            {"age": 30, "weight_kg": 70, "height_m": 1.75},
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["category"], "Normal")

    def test_api_returns_adult_and_under_20_results(self):
        status, _, body = self._request(
            "POST",
            "/api/calculate",
            {"age": 30, "weight_kg": 70, "height_m": 1.75},
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["category"], "Normal")

        status, _, body = self._request(
            "POST",
            "/api/calculate",
            {"age": 17, "weight_kg": 70, "height_m": 1.75},
        )
        self.assertEqual(status, 200)
        self.assertIsNone(json.loads(body)["category"])

    def test_api_rejects_invalid_payload_and_unknown_route(self):
        status, _, body = self._request(
            "POST",
            "/api/calculate",
            {"age": 19.5, "weight_kg": 70, "height_m": 1.75},
        )
        self.assertEqual(status, 400)
        self.assertIn("age", json.loads(body)["error"].lower())

        status, _, _ = self._request("GET", "/not-an-asset")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
