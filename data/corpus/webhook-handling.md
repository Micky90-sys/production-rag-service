# Webhook Handling Guide

Webhooks notify your server about events that happen outside a normal request, such as a payment succeeding, a payout being paid, or a dispute being opened. Your endpoint must return a 2xx HTTP status code quickly to acknowledge receipt.

Every webhook request carries a signature in the request header. You must verify the signature using your endpoint's signing secret before trusting the payload. Requests with an invalid signature must be rejected with a 400 status code and never processed.

Webhook delivery is at-least-once, which means the same event can be delivered more than once. Your handler must be idempotent: store the event identifier when you first process it, and skip processing if the same event identifier arrives again.

If your endpoint returns a non-2xx response or times out, delivery is retried with exponential backoff. Retries continue for up to three days in sandbox mode and up to two weeks in live mode, depending on the processor configuration. After the retry window, the event is marked as failed and must be recovered manually from the dashboard.

Process webhook payloads asynchronously. Acknowledge the request first, then do the heavy work, such as updating orders or sending emails, in a background job. Slow synchronous processing is the most common cause of timeout-related duplicate deliveries.

Always handle events in a way that tolerates out-of-order delivery. A payment can, for example, be reported as succeeded in one event while an earlier created event arrives afterwards. Use the current status stored in your database, not the arrival order, to decide the state of an object.
