# Reconciliation Guide

Reconciliation is the process of matching the payments recorded in your internal ledger against the settlements reported by your payment processor. It should run daily, after the processor publishes the settlement file for the previous day.

Each settlement record contains the payment identifier, the gross amount, the processing fee, and the net amount that was added to your balance. A payment is matched when the identifier exists in both systems and the gross amounts agree exactly.

Three categories of discrepancy are common. Missing settlements are payments present in your ledger but absent from the settlement file, usually because settlement is delayed by one business day for some payment methods. Amount mismatches happen when a payment was partially refunded or disputed between capture and settlement. Duplicate records appear when a settlement file is imported twice without idempotency checks.

Import of settlement files must be idempotent. Use the combination of settlement identifier and payment identifier as a unique key, so importing the same file twice never double-counts revenue.

Unmatched records older than five business days should be escalated to the finance team with a daily exception report. The exception report lists each unmatched payment, its age, its amount, and the most likely cause based on the discrepancy category.

Currency conversion is a frequent source of apparent mismatches. Always reconcile in the settlement currency first, and only convert to your reporting currency using the exchange rate recorded on the settlement record itself.
