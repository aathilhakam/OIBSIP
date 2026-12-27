"""Flask WSGI entrypoint for the BMI Health Calculator on Vercel."""

import json
import sys
from pathlib import Path

from flask import Flask, jsonify, make_response, request, send_from_directory


PROJECT_DIRECTORY = Path(__file__).resolve().parent.parent
if str(PROJECT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIRECTORY))

from web_app import MAX_REQUEST_BYTES, WEB_DIRECTORY, calculate_result


app = Flask(__name__)


@app.get("/")
@app.get("/index.html")
def homepage():
    """Serve the BMI homepage."""
    return _serve_asset("index.html", "text/html")


@app.get("/styles.css")
def stylesheet():
    """Serve the homepage styles."""
    return _serve_asset("styles.css", "text/css")


@app.get("/app.js")
def javascript():
    """Serve the homepage behavior."""
    return _serve_asset("app.js", "text/javascript")


def _serve_asset(filename, mimetype):
    """Serve one of the explicitly allowed static assets."""
    response = make_response(
        send_from_directory(WEB_DIRECTORY, filename, mimetype=mimetype)
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; "
        "style-src 'self'; script-src 'self'; connect-src 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    )
    return response


@app.post("/api/calculate")
def calculate():
    """Validate and calculate BMI, preserving the existing JSON responses."""
    try:
        content_length = int(request.headers.get("Content-Length", "0"))
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            raise ValueError("The calculator request is empty or too large.")
        payload = json.loads(request.get_data(cache=False))
        result = calculate_result(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return jsonify(
            {"error": "The calculator request is not valid JSON."}
        ), 400
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    return jsonify(result), 200


@app.route("/<path:unmatched_path>", methods=["GET", "POST"])
def unmatched_route(unmatched_path):
    """Preserve the existing 404 behavior for unrecognized routes."""
    del unmatched_path
    if request.method == "POST":
        return jsonify({"error": "Endpoint not found."}), 404
    return "Page not found", 404


@app.post("/")
def unmatched_root_post():
    """Preserve the JSON 404 response for POST requests to the root."""
    return jsonify({"error": "Endpoint not found."}), 404
