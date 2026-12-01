// The Buyer Protection policy, shown at /buyer-protection.
//
// DRAFT: written as a starting point, NOT legal advice. Have a Nigerian
// lawyer review it (with the seller agreement in backend/sellers/terms.py)
// before the site goes live. Every promise here matches how the site works:
// if you change one (e.g. PAYOUT_AUTO_CONFIRM_DAYS in the backend), change
// the other, and update UPDATED.
//
// Set VITE_SUPPORT_EMAIL in frontend/.env.local to your real support address.

export const UPDATED = "28 November 2026";
// Empty until a real address is set: pages hide the email rather than show a fake one.
const email = (import.meta.env.VITE_SUPPORT_EMAIL || "").trim();
export const SUPPORT_EMAIL = email.endsWith("your-domain.ng") ? "" : email;
export const AUTO_RELEASE_DAYS = 7; // backend: PAYOUT_AUTO_CONFIRM_DAYS
export const HIDDEN_FAULT_HOURS = 48;
export const REPLY_WORKING_DAYS = 2;
export const DECIDE_WORKING_DAYS = 7;

// The short version, shown in a box at the top.
export const SUMMARY = [
  "Your money is held safely. The seller is only paid after you confirm you've received your order.",
  "If your order never arrives, or isn't what was described, report it before you confirm delivery and we'll help, up to a full refund.",
  "If the seller cancels, you get all your money back.",
  "Only pay through Marketplace. Payments made to a seller directly aren't protected.",
];

// Each section: { heading, paragraphs: [...], list?: [...] }
export const SECTIONS = [
  {
    heading: "1. How your payment is protected",
    paragraphs: [
      "When you pay at checkout, your money goes to Marketplace through Paystack, our payment provider, not straight to the seller. We hold the seller's share until you've received your order.",
      "The seller is paid only when one of these happens:",
    ],
    list: [
      "You give the seller (or their rider) your delivery code when your order arrives.",
      "You tap \"I've received it\" on your orders page.",
      `${AUTO_RELEASE_DAYS} days pass after the seller marked your order as sent, and you haven't reported a problem. We email you when your order is sent, and again before this deadline.`,
    ],
  },
  {
    heading: "2. When your order arrives",
    paragraphs: [
      "Every paid order has a 6-digit delivery code. You'll find it on your orders page and in the email we send when your order is on its way.",
      "When your order arrives, check it first: is it the right item, quantity, size and colour, and is it in good condition? Only then give the seller or rider your code.",
      "Giving your code confirms delivery. The seller is paid straight away, and the order can no longer be reported as missing. So never give your code before you have the item in your hands, and never read it out over the phone.",
    ],
  },
  {
    heading: "3. If something is wrong",
    paragraphs: [
      "Before you confirm delivery, tap \"Report a problem\" on the order in your orders page and tell us what happened. You can report an order that:",
    ],
    list: [
      "hasn't arrived;",
      "is the wrong item, or a different size, colour or quantity from what you ordered;",
      "is damaged, broken, expired or doesn't work;",
      "is clearly different from the seller's description or photos, or is fake.",
    ],
    after: [
      `Report it as soon as you can, and at the latest within ${AUTO_RELEASE_DAYS} days of the seller marking it as sent. When you report a problem, the seller's payment is paused until we've looked into it.`,
    ],
  },
  {
    heading: "4. What happens after you report a problem",
    paragraphs: [
      `We'll reply within ${REPLY_WORKING_DAYS} working days. We'll talk to you and the seller and may ask you both for evidence, such as photos or videos of the item and its packaging, messages, and delivery details. Please keep the item and its packaging until the case is closed.`,
      `We aim to decide within ${DECIDE_WORKING_DAYS} working days of receiving the evidence we need. We decide fairly, based on the evidence from both sides. The result can be:`,
    ],
    list: [
      "A full refund: for example, the order never arrived, or the seller couldn't deliver it.",
      "A refund once you return the item: for example, it was wrong, damaged or not as described. When the problem is the seller's fault, the seller pays for the return.",
      "A partial refund, if you and the seller agree to one.",
      "Payment to the seller: for example, if the evidence shows the order was delivered as described.",
    ],
  },
  {
    heading: "5. Cancelled orders",
    paragraphs: [
      "If a seller cancels your paid order, for example because the item has sold out, you get a full refund. You can't cancel an order yourself once it's paid; if you need to, contact the seller or us before it's sent.",
    ],
  },
  {
    heading: "6. How refunds are paid",
    paragraphs: [
      "Refunds go back to the card or account you paid with, through Paystack. We start the refund as soon as we've decided. How long it takes to reach you depends on your bank and payment method, and can be several working days.",
    ],
  },
  {
    heading: "7. When Buyer Protection doesn't apply",
    list: [
      "After you've confirmed delivery (by giving your code or tapping \"I've received it\"). Check your order before you confirm.",
      `After the ${AUTO_RELEASE_DAYS}-day deadline, if you didn't report a problem.`,
      "If you've changed your mind, or simply don't like an item that is as described. Some sellers may accept returns anyway: ask them.",
      "If you paid the seller outside Marketplace, by bank transfer, cash or any other way. We can't see or protect those payments.",
      "If you broke these rules (see section 9).",
    ],
    after: [
      `Hidden faults: if a fault couldn't reasonably be seen when you received the item (for example, a device that stops working on first use), contact us within ${HIDDEN_FAULT_HOURS} hours of delivery, with photos or a video. We'll look into it and ask the seller to put it right, but because the seller has already been paid, we can't promise a refund in these cases.`,
    ],
  },
  {
    heading: "8. Keeping yourself safe",
    list: [
      "Always pay through Marketplace checkout. If a seller asks you to pay them directly, don't, and tell us.",
      "Never give your delivery code before your order is in your hands.",
      "We will never call or message you to ask for your card details, PIN, one-time password (OTP) or delivery code.",
    ],
  },
  {
    heading: "9. Using Buyer Protection fairly",
    paragraphs: [
      "Buyer Protection is there for real problems. Please don't report problems that didn't happen, or ask your bank to reverse a card payment (a \"chargeback\") for an order you received as described.",
      "If we find that a buyer has made false claims, we may refuse refunds, limit or close their account, and share the evidence (including delivery-code records) with Paystack and the buyer's bank when a payment is disputed.",
      "If you do have a problem with an order, please report it to us first. It's usually much faster than disputing the payment with your bank.",
    ],
  },
  {
    heading: "10. Changes to this policy",
    paragraphs: [
      "We may update this policy. The version in force when you placed an order applies to that order. The date it was last changed is at the top of this page.",
    ],
  },
];
