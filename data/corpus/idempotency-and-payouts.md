# Idempotency and Payouts

An idempotency key is a unique value that a client sends with an API request so the server can safely retry the request without performing the operation twice. If the same key is received again within 24 hours, the server returns the original response instead of creating a second payment.

Idempotency keys are most important for payment creation requests, because a network timeout can leave the client unsure whether the payment was created. Retrying with the same key guarantees at most one payment is created for that operation.

Keys expire after 24 hours. After expiry, reusing the same key is treated as a new request and can create a duplicate payment, so clients should generate a fresh key for each new payment attempt.

A payout is the transfer of the merchant's available balance to their bank account. Standard payouts arrive in the bank account 2 to 5 business days after the payout is initiated, depending on the country and the bank.

The first payout on a new account is delayed for risk checks. For most accounts the first payout takes 7 to 14 days after the first successful payment, and subsequent payouts follow the standard schedule.

A payout can fail if the bank account details are incorrect or the account has been closed. Failed payouts are returned to the merchant balance, and payouts are paused until the bank details are corrected in the dashboard.
