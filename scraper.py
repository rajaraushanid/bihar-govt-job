import requests
from bs4 import BeautifulSoup
import json
from datetime import datetime
import urllib3

# Govt websites ke SSL warnings ko ignore karne ke liye
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def fetch_bpsc_jobs():
    url = "https://bpsc.bihar.gov.in/"
    headers = {"User-Agent": "Mozilla/5.0"}
    jobs = []

    try:
        response = requests.get(url, headers=headers, timeout=15, verify=False)
        soup = BeautifulSoup(response.text, "html.parser")

        # Website ke saare notice links dhoondhna
        for link in soup.find_all("a", href=True):
            title = link.get_text(strip=True)
            href = link["href"]

            # Sirf kaam ke notices/PDFs filter karna
            if len(title) > 20 and (".pdf" in href.lower() or "notice" in href.lower() or "advt" in href.lower()):
                if not href.startswith("http"):
                    href = "https://bpsc.bihar.gov.in/" + href.lstrip("/")

                jobs.append({
                    "title": title,
                    "source": "BPSC",
                    "link": href,
                    "updated_at": datetime.now().strftime("%d %b %Y, %I:%M %p")
                })

        # Duplicate links hatana aur top 30 notices rakhna
        unique_jobs = {job["link"]: job for job in jobs}.values()
        return list(unique_jobs)[:30]

    except Exception as e:
        print("Error fetching BPSC:", e)
        return []

if __name__ == "__main__":
    print("Fetching latest Bihar Govt Jobs...")
    all_jobs = fetch_bpsc_jobs()

    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, indent=2, ensure_ascii=False)

    print(f"Done! {len(all_jobs)} notices jobs.json me save ho gaye.")