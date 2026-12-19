# Idempotency Gateway

A small Flask API that simulates payment processing and prevents duplicate processing when a client retries a request. It also rejects reuse of an unexpired idempotency key with a different request body.

## Architecture Diagram

The diagram below shows request validation, idempotency-key lookup, replay behavior, and payment processing.

<img src="payment_request_flow_chart.png" alt="Payment request flow chart" width="600">

## Setup Instructions

Requires Python 3. Clone the repository, then open a terminal in the `Idempotency-gateway` directory. Install the dependencies and start the server in this first terminal:

```bash
python -m pip install -r requirements.txt
python app.py
```

Leave the server running. The API will be available at `http://127.0.0.1:5000`. This uses Flask's development server and is intended for local evaluation, not production deployment.

Open a second terminal to send requests. 

```bash
curl -X POST http://127.0.0.1:5000/process-payment -H "Content-Type: application/json" -H "Idempotency-Key: order-123" -d '{"amount":100,"currency":"RWF"}'
```

## API Documentation

### Process a payment

`POST /process-payment`

Required header:

| Header | Description |
| --- | --- |
| `Idempotency-Key` | A unique key identifying this payment attempt. |

Request body must be a JSON object with a positive numeric `amount` and a non-empty string `currency`. Use the platform-specific command above as an example. Send it again with the same key and body to verify that the saved response is replayed.

Successful response (`200 OK`):

```json
{"message":"Charged 100 RWF"}
```

The first successful request returns `X-Cache-Hit: false`. Repeating it with the same key and same JSON body returns the saved response and status code with `X-Cache-Hit: true`, without the simulated two-second processing delay.

If the same unexpired key is reused with a different request body, the API returns `422 Unprocessable Entity`:

```json
{"error":"Idempotency key already used for a different request body."}
```

A missing `Idempotency-Key`, invalid JSON, or invalid `amount`/`currency` returns `400 Bad Request`. Identical requests received while the first is processing wait for that request to finish and then receive its saved response.

## Design Decisions

- **Request fingerprint:** The JSON body is serialized with sorted keys and compact separators, then hashed with SHA-256. This lets the service compare request content consistently, regardless of JSON key order or whitespace.
- **In-flight coordination:** A `threading.Condition` protects access to the in-memory records and lets concurrent identical requests wait for the first request rather than processing twice.
- **Simulated processing:** The endpoint sleeps for two seconds to model a payment operation; it does not connect to a real payment provider.
- **Storage limitations:** Records are held in a Python dictionary. They are lost when the process restarts and are not shared across multiple server processes, so this implementation is a demonstration rather than production-grade payment infrastructure.

## The Developer's Choice: 12-Hour Idempotency-Key Expiration

Completed idempotency records expire 12 hours after a successful payment simulation. During that window, retries with the same key and body replay the stored result, while attempts to use that key with a different body are rejected. Once the record has expired, a later request using that key is treated as new and may be processed again.

The expiration timestamp is based on a monotonic clock, so wall-clock changes do not affect the TTL. Expired entries are cleaned up lazily when another valid payment request arrives. In-flight records are not expired, preventing a concurrent retry from starting another process while the first is still running.

This provides a bounded retry-protection window and prevents expired records from accumulating indefinitely in memory. In a real payment system, the TTL should be aligned with the payment provider's retry guarantees, and a shared store with native expiration should replace the in-memory dictionary. Clients should not retry a payment after the 12-hour window if they require the original idempotency protection.
