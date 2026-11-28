import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json
import io
import os
import time
from datetime import datetime
import urllib3
from pypdf import PdfReader

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

IGNORE_WORDS = ["tender", "hr policy", "archive", "notice board", "empaneled institutes", "click here for instruction", "help desk", "mock link"]

SITES = [
    {"name": "BPSC", "category": "Permanent", "url": "https://bpsc.bihar.gov.in/", "keywords": [".pdf", "notice", "advt", "result", "exam"]},
    {"name": "BSSC", "category": "Permanent", "url": "https://bssc.bihar.gov.in/NoticeBoard.htm", "keywords": [".pdf", "notice", "advt", "result", "cgl", "inter"]},
    {"name": "BTSC", "category": "Permanent", "url": "https://btsc.bihar.gov.in/", "keywords": [".pdf", "notice", "advt", "recruit", "result"]},
    {"name": "CSBC", "category": "Permanent", "url": "https://csbc.bihar.gov.in/", "keywords": [".pdf", "advt", "notice", "constable", "result"]},
    {"name": "BRLPS (JEEViKA)", "category": "Contractual", "url": "https://brlps.in/Career", "keywords": [".pdf", "recruit", "career", "notice", "result", "advt", "apply"]},
    {"name": "SHSB (Health)", "category": "Contractual", "url": "https://shs.bihar.gov.in/NoticeBoard", "keywords": [".pdf", "notice", "advt", "recruit", "cho", "anm", "result"]},
    {"name": "BELTRON", "category": "Contractual", "url": "https://bsedc.bihar.gov.in/en/news-and-events", "keywords": [".pdf", "notice", "deo", "exam", "recruit", "result", "news"]}
]

def load_cache():
    if os.path.exists("jobs.json"):
        try:
            with open("jobs.json", "r", encoding="utf-8") as f:
                return {j["link"]: j for j in json.load(f)}
        except Exception:
            pass
    return {}

def extract_pdf_text(url):
    if not url.lower().endswith(".pdf"):
        return ""
    try:
        r = requests.get(url, headers=HEADERS, timeout=8, verify=False, stream=True)
        if int(r.headers.get("Content-Length", 0)) < 3 * 1024 * 1024:
            reader = PdfReader(io.BytesIO(r.content))
            text = ""
            for page in reader.pages[:3]:
                text += " " + (page.extract_text() or "")
            return text[:4000].strip()
    except Exception:
        pass
    return ""

def ai_extract_details(title, pdf_text):
    api_key = os.getenv("GEMINI_API_KEY")
    fallback = {
        "start_date": "Check Notice",
        "last_date": "Check Notice",
        "qualification": "Check Notice",
        "total_posts": "Check Notice",
        "age_limit": "Check Notice",
        "fee": "Check Notice",
        "summary": "Official notice PDF khol kar poori jaankari dekhein."
    }
    if not api_key:
        print("   [AI SKIP] GEMINI_API_KEY missing!")
        return fallback

    prompt = f"""
You are a Bihar Government Job portal assistant. Read the notice title and PDF text below and return ONLY a valid JSON object with these exact keys:
"start_date", "last_date", "qualification", "total_posts", "age_limit", "fee", "summary"

Rules:
- If a value is not mentioned in the text, write "Check Notice".
- Keep values short and crisp (like Sarkari Result).
- Write "summary" in 2-3 simple Hinglish/English sentences explaining what this notice is about.

Title: {title}
PDF Text: {pdf_text if pdf_text else "No PDF text available."}
"""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }

    try:
        res = requests.post(url, json=payload, timeout=15)
        if res.status_code == 200:
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(raw)
            for k in fallback:
                if k not in data or not data[k]:
                    data[k] = fallback[k]
            time.sleep(1)
            return data
        else:
            print(f"   [AI STATUS {res.status_code}] {res.text[:150]}")
    except Exception as e:
        print(f"   [AI ERROR] {e}")
    return fallback

def scrape_site(site, cache):
    jobs = []
    try:
        response = requests.get(site["url"], headers=HEADERS, timeout=15, verify=False)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        raw_links = []
        for link in soup.find_all("a", href=True):
            title = " ".join(link.get_text(strip=True).split())
            href = link["href"].strip()
            if not href or href.startswith("#") or href.lower().startswith("javascript"):
                continue
            full_url = urljoin(site["url"], href)
            combined = (title + " " + full_url).lower()
            if any(bad in title.lower() for bad in IGNORE_WORDS):
                continue
            if len(title) >= 18 and any(k in combined for k in site["keywords"]):
                raw_links.append((title, full_url))

        seen = set()
        for title, full_url in raw_links:
            if full_url in seen:
                continue
            seen.add(full_url)

            if full_url in cache and cache[full_url].get("summary") and "Official notice PDF khol kar" not in cache[full_url].get("summary"):
                jobs.append(cache[full_url])
            else:
                pdf_text = extract_pdf_text(full_url)
                details = ai_extract_details(title, pdf_text)
                jobs.append({
                    "title": title,
                    "source": site["name"],
                    "category": site["category"],
                    "start_date": details["start_date"],
                    "last_date": details["last_date"],
                    "qualification": details["qualification"],
                    "total_posts": details["total_posts"],
                    "age_limit": details["age_limit"],
                    "fee": details["fee"],
                    "summary": details["summary"],
                    "link": full_url,
                    "updated_at": datetime.now().strftime("%d %b %Y, %I:%M %p")
                })

            if len(jobs) >= 10:
                break

        print(f"[OK] {site['name']}: {len(jobs)} notices ready")
        return jobs
    except Exception as e:
        print(f"[SKIP] {site['name']}: {e}")
        return []

if __name__ == "__main__":
    print("Fetching Bihar Govt Jobs with AI Auto-Summary...\n")
    cache = load_cache()
    all_jobs = []
    for site in SITES:
        all_jobs.extend(scrape_site(site, cache))

    if all_jobs:
        with open("jobs.json", "w", encoding="utf-8") as f:
            json.dump(all_jobs, f, indent=2, ensure_ascii=False)
        print(f"\nDone! Total {len(all_jobs)} notices saved.")