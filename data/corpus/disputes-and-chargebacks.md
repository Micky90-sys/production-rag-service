# Disputes and Chargebacks

A dispute, also called a chargeback, occurs when a customer asks their bank to reverse a payment. The bank immediately withdraws the disputed amount, plus a dispute fee, from the merchant's balance while the case is investigated.

When a dispute is opened, the merchant receives a webhook event and typically has 7 to 21 days to submit evidence, depending on the card network. Evidence should include proof of delivery, customer communication, and the terms the customer accepted at checkout.

Disputes are grouped by reason code. Fraud reasons mean the cardholder claims they did not authorise the payment. Product not received means the customer says the goods never arrived. Credit not processed means the customer returned the goods but never received the agreed refund.

If the merchant wins the dispute, the disputed amount is returned to the merchant balance, but the dispute fee is not refunded. If the merchant loses, the withdrawal becomes permanent and the customer keeps the refund issued by their bank.

A high dispute rate has consequences beyond individual cases. If disputes exceed roughly 1 percent of total payments over a rolling period, the account can be placed in a monitoring programme by the card networks and may face higher fees or reserves.

Responding to every dispute is recommended even when the amount is small, because unanswered disputes are automatically lost and count fully against the merchant's dispute rate.
