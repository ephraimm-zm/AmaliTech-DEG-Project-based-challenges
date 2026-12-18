import time

from flask import Flask, jsonify, request

app = Flask(__name__)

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

    time.sleep(2)

    return jsonify({
        "message": f"Charged {amount:g} {currency.strip().upper()}"
    }), 200

if __name__ == "__main__":
    app.run(debug=True, threaded=True)