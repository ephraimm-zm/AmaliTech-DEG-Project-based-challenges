import json
import time

from flask import Flask, jsonify, request

app = Flask(__name__)

records = {}

@app.post("/process-payment")
def process_payment():
    idempotency_key = request.headers.get("Idempotency-Key", "").strip()
    if not idempotency_key:
        return jsonify({"error": "Idempotency-Key header is required"}), 400

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a valid JSON object"}), 400

    amount = payload.get("amount")
    currency = payload.get("currency")

    if (
        isinstance(amount, bool)
        or not isinstance(amount, (int, float))
        or amount <= 0
        or not isinstance(currency, str)
        or not currency.strip()
    ):
        return jsonify({"error": "A positive amount and currency are required."}), 400

    fingerprint = json.dumps(payload, sort_keys=True, separators=(",", ":"))

    if idempotency_key in records:
        saved = records[idempotency_key]

        if saved["fingerprint"] != fingerprint:
            return jsonify({
                "error": "Idempotency-Key has already been used with a different request body."
            }), 422

        return (
            jsonify(saved["body"]),
            saved["status_code"],
            {"X-Cache-Hit": "true"},
        )

    time.sleep(2)

    response_body = {
        "message": f"Charged {amount:g} {currency.strip().upper()}"
    }
    status_code = 200

    records[idempotency_key] = {
        "body": response_body,
        "status_code": status_code,
        "fingerprint": fingerprint,
    }

    return jsonify(response_body), status_code, {"X-Cache-Hit": "false"}

if __name__ == "__main__":
    app.run(debug=True, threaded=True)