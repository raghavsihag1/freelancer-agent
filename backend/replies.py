INTENT_PATTERNS = [
    ("opt_out", ["unsubscribe", "stop emailing", "remove me", "do not contact", "opt out"]),
    ("not_interested", ["not interested", "no thanks", "no thank you", "already have", "we are fine", "not required"]),
    ("price", ["price", "cost", "charges", "how much", "quotation", "quote", "budget", "fees"]),
    ("not_now", ["later", "next month", "busy", "after some time", "not now", "call me in"]),
    ("interested", ["interested", "tell me more", "send details", "yes", "okay", "call me", "lets talk", "let's talk", "sounds good"]),
]


def classify_reply(body: str) -> str:
    text = body.lower()
    for intent, phrases in INTENT_PATTERNS:
        if any(phrase in text for phrase in phrases):
            return intent
    return "unclear"


def draft_reply_response(lead, intent):
    name = lead["business_name"]
    if intent == "price":
        subject = f"Re: {name} — website and SEO packages"
        body = f"""Hello,

Thank you for asking. My packages for {name}:

- Starter: 5-page website + basic SEO + Google Business Profile — Rs 9,999 to 14,999
- Growth: full website + SEO on all pages + location pages — Rs 24,999 to 39,999
- Monthly: blogs + SEO maintenance + ranking report — Rs 7,999 to 14,999/month

Exact price depends on pages and current website condition. I can confirm
after the free audit. 50% advance to start, rest on delivery.

Shall I send the free audit first so you see exactly what needs fixing?

Best regards,
Raghav
"""
    elif intent == "interested":
        subject = f"Re: {name} — next steps"
        body = f"""Hello,

Great to hear. Next step is simple: I will prepare a free detailed audit
of {name}'s online presence and share it with you. No charge, no obligation.

After you see it, we can do a short call to discuss what makes sense.

What time suits you for a 15-minute call this week?

Best regards,
Raghav
"""
    elif intent == "not_now":
        subject = f"Re: {name} — noted"
        body = f"""Hello,

No problem at all. I will check in again later. If anything changes
before that, just reply to this email and I will send the free audit.

Best regards,
Raghav
"""
    else:
        subject = f"Re: {name}"
        body = f"""Hello,

Thank you for replying. Could you tell me a little more about what
you need for {name}? I will respond with exact next steps.

Best regards,
Raghav
"""
    return subject, body