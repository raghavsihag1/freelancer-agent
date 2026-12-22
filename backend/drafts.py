def generate_outreach(lead, findings):
    failures = [f for f in findings if not f["passed"]][:3]

    if lead["website"] is None or any(f["check"] == "website_exists" for f in failures):
        subject = f"{lead['business_name']} is hard to find on Google"
        opening = (
            f"I searched for {lead['segment'] or 'businesses'} in "
            f"{lead['city'] or 'your city'} and could not find a website "
            f"for {lead['business_name']}. Customers who search on Google "
            f"are finding your competitors instead."
        )
        problems = ""
    else:
        subject = f"3 things hurting {lead['business_name']} on Google"
        opening = (
            f"I reviewed the website of {lead['business_name']} and found "
            f"a few issues that are likely costing you customers from Google:"
        )
        problems = "\n".join(f"- {f['detail']}" for f in failures)

    body = f"""Hello,

{opening}
{problems}

I help businesses fix exactly this: a fast website with proper SEO, so
customers searching on Google actually find you. I recently took a clinic
website from weak scores to 90+ SEO across all its pages.

Would you like a free detailed audit of your online presence? No charge,
no obligation. If it makes sense, we can discuss next steps on a short call.

Best regards,
Raghav
"""
    return subject, body

def generate_followup(lead, attempt):
    if attempt == 1:
        subject = f"Re: {lead['business_name']} on Google"
        body = f"""Hello,

Just following up on my previous message about {lead['business_name']}'s
presence on Google.

The offer still stands: a free detailed audit of your online presence,
with specific fixes. No charge, no obligation.

Would a short call this week work?

Best regards,
Raghav
"""
    else:
        subject = f"Should I close your file, {lead['business_name']}?"
        body = f"""Hello,

I have not heard back, so I will assume improving {lead['business_name']}'s
Google presence is not a priority right now. No problem at all.

If that changes, reply to this email and I will send the free audit.

Best regards,
Raghav
"""
    return subject, body