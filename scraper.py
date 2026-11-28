import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json
import re
import io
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

QUAL_MAP = {
    "10th Pass": ["10th", "matric", "मैट्रिक"],
    "12th Pass": ["12th", "intermediate", "inter level", "इंटर"],
    "Graduate": ["graduate", "bachelor", "b.a", "b.sc", "b.com", "स्नातक", "cgl", "officer"],
    "Diploma / ITI": ["diploma", "iti", "polytechnic", "dresser"],
    "B.Tech / Engg": ["b.tech", "b.e.", "engineering", "programmer"],
    "Medical / Nursing": ["mbbs", "anm", "gnm", "bds", "dentist", "doctor", "cho", "nurse", "pharmacist"],
    "Steno / Computer": ["stenographer", "steno", "deo", "data entry", "typist"]
}

def detect_qualification(text):
    text_lower = text.lower()
    found = []
    for label, words in QUAL_MAP.items():
        if any(w in text_lower for w in words):
            found.append(label)
    return ", ".join(found[:2]) if found else "Check Notice"

def extract_pdf_details(url, title):
    start_date = "Check Notice"
    last_date = "Check Notice"
    combined_text = title

    if url.lower().endswith(".pdf"):
        try:
            r = requests.get(url, headers=HEADERS, timeout=8, verify=False, stream=True)
            # 3MB se bade PDF skip karein taaki script fast rahe
            if int(r.headers.get("Content-Length", 0)) < 3 * 1024 * 1024:
                reader = PdfReader(io.BytesIO(r.content))
                pdf_text = ""
                for page in reader.pages[:2]:
                    pdf_text += " " + (page.extract_text() or "")
                combined_text += " " + pdf_text

                # PDF me dates dhoondhna (dd.mm.yyyy ya dd/mm/yyyy ya dd-mm-yyyy)
                dates = re.findall(r"\b(\d{1,2}[./-]\d{1,2}[./-]202\d)\b", pdf_text)
                unique_dates = list(dict.fromkeys(dates))
                if len(unique_dates) >= 2:
                    start_date = unique_dates[0]
                    last_date = unique_dates[-1]
                elif len(unique_dates) == 1:
                    last_date = unique_dates[0]
        except Exception:
            pass

    qualification = detect_qualification(combined_text)
    return start_date, last_date, qualification

def scrape_site(site):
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

        # Duplicate links hatakar har site se top 10 notices ke PDF scan karna
        seen = set()
        for title, full_url in raw_links:
            if full_url in seen:
                continue
            seen.add(full_url)

            start_date, last_date, qual = extract_pdf_details(full_url, title)
            jobs.append({
                "title": title,
                "source": site["name"],
                "category": site["category"],
                "start_date": start_date,
                "last_date": last_date,
                "qualification": qual,
                "link": full_url,
                "updated_at": datetime.now().strftime("%d %b %Y, %I:%M %p")
            })
            if len(jobs) >= 10:
                break

        print(f"[OK] {site['name']}: {len(jobs)} notices mile")
        return jobs

    except Exception as e:
        print(f"[SKIP] {site['name']} load nahi hua: {e}")
        return []

if __name__ == "__main__":
    print("Fetching Bihar Govt Jobs + Extracting Dates & Qualification from PDFs...\n")
    all_jobs = []
    for site in SITES:
        all_jobs.extend(scrape_site(site))

    if all_jobs:
        with open("jobs.json", "w", encoding="utf-8") as f:
            json.dump(all_jobs, f, indent=2, ensure_ascii=False)
        print(f"\nDone! Total {len(all_jobs)} notices jobs.json me save ho gaye.")