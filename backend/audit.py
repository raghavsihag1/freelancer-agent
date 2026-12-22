

import ipaddress
import socket
import time
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup




def is_safe_url(url):
    """Block SSRF: only public http/https addresses may be audited."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    if not parsed.hostname:
        return False
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror:
        return False
    for info in infos:
     ip = ipaddress.ip_address(info[4][0])
    # NAT64 (64:ff9b::/96) embeds an IPv4 address; check the embedded one
    if isinstance(ip, ipaddress.IPv6Address) and ip in ipaddress.IPv6Network("64:ff9b::/96"):
        ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
        return False
    return True


def audit_website(url):
    findings = []
    score = 100

    def check(name, passed, detail, penalty):
        nonlocal score
        findings.append({"check": name, "passed": passed, "detail": detail})
        if not passed:
            score -= penalty

    if not url:
        return {"score": 0, "findings": [
            {"check": "website_exists", "passed": False,
             "detail": "No website found. Customers searching on Google cannot find this business."}
        ]}

    if not url.startswith("http"):
        url = "https://" + url

    if not is_safe_url(url):
        return {"score": None, "findings": [
            {"check": "safe_url", "passed": False,
             "detail": "URL rejected: not a public web address."}
        ]}

    check("https", url.startswith("https://"),
          "Site uses HTTPS." if url.startswith("https://")
          else "Site does not use HTTPS. Browsers mark it Not Secure.", 15)

    start = time.time()
    try:
        response = httpx.get(url, timeout=10, follow_redirects=True,
                             headers={"User-Agent": "FreelancerAgentAudit/0.1"})
    except httpx.HTTPError as error:
        return {"score": 10, "findings": findings + [
            {"check": "reachable", "passed": False,
             "detail": f"Website could not be reached: {error.__class__.__name__}"}
        ]}
    elapsed = time.time() - start

    check("reachable", response.status_code == 200,
          f"Homepage returned status {response.status_code}.", 30)
    check("speed", elapsed < 3,
          f"Homepage responded in {elapsed:.2f} seconds.", 10)

    soup = BeautifulSoup(response.text, "html.parser")

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    check("title", len(title) >= 10,
          f"Page title: '{title}'" if title else "Missing or very short page title.", 10)

    meta = soup.find("meta", attrs={"name": "description"})
    meta_text = meta.get("content", "").strip() if meta else ""
    check("meta_description", len(meta_text) >= 50,
          "Meta description present." if len(meta_text) >= 50
          else "Missing or weak meta description. Google guesses what to show.", 15)

    h1 = soup.find("h1")
    check("h1", h1 is not None,
          "Main heading (H1) present." if h1 else "No H1 heading on homepage.", 10)

    viewport = soup.find("meta", attrs={"name": "viewport"})
    check("mobile_viewport", viewport is not None,
          "Mobile viewport set." if viewport
          else "No mobile viewport. Site likely looks broken on phones.", 10)

    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    try:
        sitemap = httpx.head(base + "/sitemap.xml", timeout=5, follow_redirects=True)
        has_sitemap = sitemap.status_code == 200
    except httpx.HTTPError:
        has_sitemap = False
    check("sitemap", has_sitemap,
          "Sitemap found." if has_sitemap
          else "No sitemap.xml. Google may miss pages.", 10)

    return {"score": max(score, 0), "findings": findings}

