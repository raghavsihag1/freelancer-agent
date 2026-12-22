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