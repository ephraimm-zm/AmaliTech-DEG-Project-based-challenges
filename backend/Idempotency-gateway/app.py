import json
import time
from hashlib import sha256
from threading import Condition

from flask import Flask, jsonify, request

app = Flask(__name__)

IDEMPOTENCY_TTL_SECONDS = 12 * 60 * 60

records = {}
records_changed = Condition()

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

    canonical_payload = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )
    fingerprint = sha256(canonical_payload.encode("utf-8")).hexdigest()

    with records_changed:
        now = time.monotonic()
        expired_keys = [
            key
            for key, saved in records.items()
            if saved["state"] == "completed" and saved["expires_at"] <= now
        ]
        for key in expired_keys:
            del records[key]

        while idempotency_key in records:
            saved = records[idempotency_key]

            if saved["fingerprint"] != fingerprint:
                return jsonify({
                    "error": "Idempotency key already used for a different request body."
                }), 422

            if saved["state"] == "processing":
                records_changed.wait()
                continue

            return (
                jsonify(saved["body"]),
                saved["status_code"],
                {"X-Cache-Hit": "true"},
            )

        record = {
            "body": None,
            "status_code": None,
            "fingerprint": fingerprint,
            "state": "processing",
            "expires_at": None,
        }
        records[idempotency_key] = record

    try:
        print("Processing payment", end="", flush=True)
        for _ in range(3):
            time.sleep(0.7)
            print(".", end="", flush=True)
        print("\nPayment Complete!")

        response_body = {
            "message": f"Charged {amount:g} {currency.strip().upper()}"
        }
        status_code = 200

        with records_changed:
            record["body"] = response_body
            record["status_code"] = status_code
            record["state"] = "completed"
            record["expires_at"] = time.monotonic() + IDEMPOTENCY_TTL_SECONDS
            records_changed.notify_all()

        return jsonify(response_body), status_code, {"X-Cache-Hit": "false"}

    except Exception:
        with records_changed:
            if records.get(idempotency_key) is record:
                del records[idempotency_key]
            records_changed.notify_all()
        raise

if __name__ == "__main__":
    app.run(debug=True, threaded=True)