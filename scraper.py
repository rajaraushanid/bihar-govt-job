import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json
from datetime import datetime
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

SITES = [
    # Permanent Recruitment Boards
    {
        "name": "BPSC",
        "category": "Permanent",
        "url": "https://bpsc.bihar.gov.in/",
        "keywords": [".pdf", "notice", "advt", "result", "exam"]
    },
    {
        "name": "BSSC",
        "category": "Permanent",
        "url": "https://bssc.bihar.gov.in/NoticeBoard.htm",
        "keywords": [".pdf", "notice", "advt", "result", "cgl", "inter"]
    },
    {
        "name": "BTSC",
        "category": "Permanent",
        "url": "https://btsc.bihar.gov.in/",
        "keywords": [".pdf", "notice", "advt", "recruit", "result"]
    },
    {
        "name": "CSBC",
        "category": "Permanent",
        "url": "https://csbc.bihar.gov.in/",
        "keywords": [".pdf", "advt", "notice", "constable", "result"]
    },
    # Contractual (Samvida) Portals
    {
        "name": "BRLPS (JEEViKA)",
        "category": "Contractual",
        "url": "https://brlps.in/Career",
        "keywords": [".pdf", "recruit", "career", "notice", "result", "advt", "apply"]
    },
    {
        "name": "SHSB (Health)",
        "category": "Contractual",
        "url": "https://shs.bihar.gov.in/NoticeBoard",
        "keywords": [".pdf", "notice", "advt", "recruit", "cho", "anm", "result"]
    },
    {
        "name": "BELTRON",
        "category": "Contractual",
        "url": "https://bsedc.bihar.gov.in/en/news-and-events",
        "keywords": [".pdf", "notice", "deo", "exam", "recruit", "result", "news"]
    }
]

def scrape_site(site):
    jobs = []
    try:
        response = requests.get(site["url"], headers=HEADERS, timeout=15, verify=False)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        for link in soup.find_all("a", href=True):
            title = " ".join(link.get_text(strip=True).split())
            href = link["href"].strip()

            if not href or href.startswith("#") or href.lower().startswith("javascript"):
                continue

            full_url = urljoin(site["url"], href)
            combined = (title + " " + full_url).lower()

            if len(title) >= 15 and any(k in combined for k in site["keywords"]):
                jobs.append({
                    "title": title,
                    "source": site["name"],
                    "category": site["category"],
                    "link": full_url,
                    "updated_at": datetime.now().strftime("%d %b %Y, %I:%M %p")
                })

        # Duplicate links hatana aur har site se top 15 notices rakhna
        unique_jobs = list({job["link"]: job for job in jobs}.values())[:15]
        print(f"[OK] {site['name']}: {len(unique_jobs)} notices mile")
        return unique_jobs

    except Exception as e:
        print(f"[SKIP] {site['name']} load nahi hua: {e}")
        return []

if __name__ == "__main__":
    print("Fetching latest Bihar Govt Jobs (Permanent + Contractual)...\n")
    all_jobs = []

    for site in SITES:
        all_jobs.extend(scrape_site(site))

    if all_jobs:
        with open("jobs.json", "w", encoding="utf-8") as f:
            json.dump(all_jobs, f, indent=2, ensure_ascii=False)
        print(f"\nDone! Total {len(all_jobs)} notices jobs.json me save ho gaye.")
    else:
        print("\nKoi naya data fetch nahi hua, purana jobs.json safe rakha gaya hai.")