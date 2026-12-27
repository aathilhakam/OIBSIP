"""Flask entrypoint for Vercel and local API use."""

import os

from flask import Flask, jsonify, render_template, request

if __package__:
    from .password_generator import generate_password
else:
    from password_generator import generate_password


BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)


@app.get("/")
def homepage():
    return render_template("index.html")


@app.post("/api/generate")
def generate_password_api():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "The request body must be a JSON object."}), 400
    try:
        password = generate_password(
            length=payload.get("length", 16),
            use_uppercase=payload.get("use_uppercase", True),
            use_lowercase=payload.get("use_lowercase", True),
            use_numbers=payload.get("use_numbers", True),
            use_symbols=payload.get("use_symbols", True),
            exclude_ambiguous=payload.get("exclude_ambiguous", False),
        )
    except (TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"password": password})


if __name__ == "__main__":
    if __package__:
        from .desktop_app import run
    else:
        from desktop_app import run
    raise SystemExit(run())
