"""The seller agreement people accept when applying to sell.

DRAFT: written as a starting point, NOT legal advice. Have a Nigerian
lawyer review it (and your privacy notice, for the NDPA 2023) before the
site goes live.

When you change the wording, bump TERMS_VERSION. Each application records
the version its seller agreed to, so you can always tell who agreed to what.
"""

TERMS_VERSION = "2026-11-28-draft-3"  # draft-3: delivery codes, disputes, self-dealing

# (heading, paragraph) pairs, shown in order on the application form.
TERMS = [
    (
        "1. Who can sell",
        "You must be at least 18 years old and able to enter a binding agreement. "
        "The details and documents you give us must be true and your own. One store per person.",
    ),
    (
        "2. Checking who you are",
        "To keep buyers safe, we check your identity before your store opens. You give us your legal "
        "name, phone number, a government ID and a live photo of yourself. We use these only to "
        "verify you and to prevent fraud. Only our review staff can see them; buyers never do. We may "
        "use a trusted identity-checking service to confirm them.",
    ),
    (
        "3. What you can sell",
        "Only items you have the right to sell, that are legal in Nigeria, and that are described "
        "honestly. Not allowed: stolen or counterfeit goods, weapons, drugs and medicines that need a "
        "prescription, alcohol or tobacco to anyone under 18, wildlife products, adult content, or "
        "anything else that breaks Nigerian law.",
    ),
    (
        "4. Honest listings",
        "Use real photos of the actual item, give the true price, size, quantity and condition, and keep "
        "stock up to date. Don't mislead buyers.",
    ),
    (
        "5. Orders and delivery",
        "When a buyer pays, send the order promptly and as described. You are responsible for delivery "
        "or for arranging it with the buyer. Mark orders as sent only when they really are. At handover, "
        "ask the buyer for their delivery code and enter it: it's your proof of delivery and gets you paid "
        "straight away. Never ask for the code before the buyer has the item. If you can't fulfil an "
        "order, cancel it quickly so the buyer can be refunded. If a buyer reports a problem, we may ask "
        "both of you for evidence (photos, messages, delivery records) and decide fairly.",
    ),
    (
        "6. Payments, fees and refunds",
        "Buyers pay through the marketplace (Paystack). We hold your share of each order until the buyer "
        "confirms they've received it, or 7 days after you mark it as sent if the buyer doesn't respond. "
        "If the buyer reports a problem, we hold it until we've looked into it. We then send it to your "
        "bank account, minus any fees we tell you about in advance. We'll give at least 14 days' notice "
        "before introducing or changing fees. Buyers are refunded for orders you cancel or don't deliver, "
        "and you aren't paid for those.",
    ),
    (
        "7. Buyers' information",
        "You'll see buyers' names, phone numbers and addresses so you can deliver. Use them only for "
        "that order. Don't share them, sell them, or use them to advertise.",
    ),
    (
        "8. Reviews",
        "Buyers can rate your service and products after receiving an order. Don't offer anything in "
        "exchange for ratings, and don't buy from your own store (with another account or someone "
        "else's) to raise your ratings or sales: those orders are detected and don't count.",
    ),
    (
        "9. Suspension",
        "We may pause or close a store that breaks this agreement, gets serious complaints, or that we "
        "reasonably believe is fraudulent. Where we can, we'll tell you why and let you respond.",
    ),
    (
        "10. Changes",
        "We may update this agreement. We'll tell you about important changes before they apply. "
        "Continuing to sell after that means you accept the new version.",
    ),
]
