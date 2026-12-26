

import ipaddress
import socket
import time
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup




def is_safe_url(url):
    """Block SSRF: only public http/https addresses may be audited."""
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        return False
    if not parsed.hostname or parsed.username or parsed.password:
        return False

    try:
        port = parsed.port
    except ValueError:
        return False
    if port not in (None, 80, 443):
        return False

    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror:
        return False
    if not infos:
        return False

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])

        if isinstance(ip, ipaddress.IPv6Address):
            if ip.ipv4_mapped is not None:
                ip = ip.ipv4_mapped
            elif ip in ipaddress.IPv6Network("64:ff9b::/96"):
                # NAT64 embeds an IPv4 address; check the embedded one.
                ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)

        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False

    return True


def safe_fetch(
    method,
    url,
    timeout,
    headers=None,
    max_redirects=5,
    max_response_bytes=2_000_000,
):
    """Fetch a public URL, validating redirects and limiting response size."""
    current_url = url

    for redirect_count in range(max_redirects + 1):
        if not is_safe_url(current_url):
            raise ValueError(f"Blocked unsafe URL: {current_url}")

        with httpx.stream(
            method,
            current_url,
            timeout=timeout,
            follow_redirects=False,
            headers=headers,
        ) as response:
            cleaned_headers = {
                key: value
                for key, value in response.headers.items()
                if key.lower()
                not in ("content-encoding", "content-length", "transfer-encoding")
            }
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")

                if not location:
                    return httpx.Response(
                        response.status_code,
                        headers=cleaned_headers,
                        content=b"",
                        request=response.request,
                    )

                if redirect_count == max_redirects:
                    raise ValueError("Too many redirects")

                current_url = urljoin(current_url, location)
                continue

            content_length = response.headers.get("content-length")
            if content_length:
                try:
                    declared_size = int(content_length)
                except ValueError:
                    declared_size = None

                if declared_size is not None and declared_size > max_response_bytes:
                    raise ValueError(
                        f"Response too large: {declared_size} bytes "
                        f"(limit {max_response_bytes})"
                    )

            chunks = []
            total_bytes = 0

            for chunk in response.iter_bytes():
                total_bytes += len(chunk)

                if total_bytes > max_response_bytes:
                    raise ValueError(
                        f"Response too large: more than "
                        f"{max_response_bytes} bytes"
                    )

                chunks.append(chunk)

            return httpx.Response(
                response.status_code,
                headers=cleaned_headers,
                content=b"".join(chunks),
                request=response.request,
            )

    raise ValueError("Too many redirects")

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
        response = safe_fetch(
        "GET",
        url,
        timeout=10,
        headers={"User-Agent": "FreelancerAgentAudit/0.1"},
    )
    except (httpx.HTTPError, ValueError) as error:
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

    final_url = str(response.url)
    base = f"{urlparse(final_url).scheme}://{urlparse(final_url).netloc}"
    try:
        sitemap = safe_fetch("HEAD", base + "/sitemap.xml", timeout=5)
        has_sitemap = sitemap.status_code == 200
    except (httpx.HTTPError, ValueError):

        has_sitemap = False
    check("sitemap", has_sitemap,
          "Sitemap found." if has_sitemap
          else "No sitemap.xml. Google may miss pages.", 10)

    return {"score": max(score, 0), "findings": findings}

