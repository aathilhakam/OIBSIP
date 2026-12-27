"""Vercel serverless BMI Health Calculator using Python's standard library."""

import argparse
import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from bmi_calculator import calculate_bmi, classify_bmi

WEB_DIRECTORY = Path(__file__).resolve().parent / "web"
MAX_REQUEST_BYTES = 4096

ADULT_STAGE_GUIDANCE = {
    "Underweight": (
        "A gentle note for the lower screening range",
        "This result is in the lower adult screening range. Body composition "
        "and health history matter; if this result or your wellbeing concerns "
        "you, a qualified healthcare professional can help explore it in context.",
    ),
    "Normal": (
        "A note for the commonly used reference range",
        "This result is within the commonly used adult reference range. It does "
        "not guarantee health; keep routines that support how you feel and "
        "check in with a healthcare professional when you have concerns.",
    ),
    "Overweight": (
        "A gentle note for this screening range",
        "This result is in a higher adult screening range. BMI alone cannot "
        "determine your health; a healthcare professional can consider your "
        "history and other factors with you, without reducing wellbeing to a number.",
    ),
    "Obese": (
        "A supportive next step",
        "This result is in the highest adult screening range. It is a screening "
        "signal, not a diagnosis; a qualified healthcare professional can "
        "discuss your overall health and supportive options with you.",
    ),
}


def calculate_result(payload):
    """Validate a JSON-ready request and return its BMI interpretation."""
    if not isinstance(payload, dict):
        raise ValueError("Submit the calculator form to continue.")

    age = payload.get("age")
    if isinstance(age, bool) or not isinstance(age, (int, float)):
        raise ValueError("Enter your age in whole years.")
    if not 1 <= age <= 120:
        raise ValueError("Age must be between 1 and 120 years.")
    if isinstance(age, float) and (
        not math.isfinite(age) or not age.is_integer()
    ):
        raise ValueError("Enter your age in whole years.")

    weight = _positive_finite_number(payload.get("weight_kg"), "weight")
    height = _positive_finite_number(payload.get("height_m"), "height")
    bmi = calculate_bmi(weight, height)
    is_adult = age >= 20

    if is_adult:
        category = classify_bmi(bmi)
        guidance_title, stage_guidance = ADULT_STAGE_GUIDANCE[category]
        interpretation = (
            f"Using general adult screening ranges, this falls in the "
            f"{category.lower()} range. BMI is not a diagnosis and does not "
            f"measure health on its own."
        )
    else:
        category = None
        guidance_title = None
        stage_guidance = None
        interpretation = (
            "For people under 20, adult BMI categories do not apply. A BMI "
            "must be interpreted using age- and sex-specific growth charts "
            "by a qualified healthcare professional."
        )

    return {
        "age": age,
        "bmi": round(bmi, 2),
        "category": category,
        "is_adult": is_adult,
        "interpretation": interpretation,
        "guidance_title": guidance_title,
        "stage_guidance": stage_guidance,
    }


def _positive_finite_number(value, label):
    """Return a positive finite JSON number, or raise a helpful validation error."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Enter a valid {label}.")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label.capitalize()} must be a positive finite number.")
    return float(value)


class handler(BaseHTTPRequestHandler):
    """Vercel Serverless Function entry point (required name: handler)."""

    def do_GET(self):
        """Serve only the known static application assets."""
        path = urlparse(self.path).path
        asset_paths = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        }
        asset = asset_paths.get(path)
        if asset is None:
            self.send_error(404, "Page not found")
            return

        filename, content_type = asset
        try:
            content = (WEB_DIRECTORY / filename).read_bytes()
        except OSError:
            self.send_error(500, "The application asset could not be read")
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self'; script-src 'self'; connect-src 'self'; "
            "base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        """Validate the calculator payload and return a JSON result."""
        path = urlparse(self.path).path
        if path != "/api/calculate":
            self._send_json(404, {"error": "Endpoint not found."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
                raise ValueError("The calculator request is empty or too large.")
            payload = json.loads(self.rfile.read(content_length))
            result = calculate_result(payload)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "The calculator request is not valid JSON."})
            return
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return

        self._send_json(200, result)

    def _send_json(self, status, payload):
        """Write a JSON API response."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)


# Keep the original name available for local development and existing callers.
BMIRequestHandler = handler


def main():
    """Run the local development server; Vercel imports the handler instead."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    arguments = parser.parse_args()

    server = ThreadingHTTPServer(
        (arguments.host, arguments.port),
        BMIRequestHandler,
    )
    print(
        f"BMI Health Calculator is running at "
        f"http://{arguments.host}:{server.server_port} (Ctrl+C to stop)"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down BMI Health Calculator.")
    finally:
        server.server_close()


# Vercel looks for this exact name at top level. Nothing starts on import.
app = handler


if __name__ == "__main__":
    main()