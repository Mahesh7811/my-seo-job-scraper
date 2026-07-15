import os
import requests
import asyncio
import time
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "India"',
    'site:workable.com "SEO" "Remote" "India"',
    'site:ashbyhq.com "SEO" "Remote" "India"',
    'inurl:careers "SEO" "Remote" "India"',
    '"SEO Agency" "careers" "remote" "India"',
    '"Digital Marketing Agency" "hiring" SEO "remote" "India"'
]

def get_ai_score(job_text, cv_text):
    if not GEMINI_API_KEY: return 0
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"""
    Score this job fit (1-10) for Mahesh Somagoni (SEO expert in India).
    Criteria: Role is SEO. Allows Remote from India. Company is global agency/business.
    CV: {cv_text[:1000]}
    JD: {job_text[:1800]}
    Return ONLY the number.
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        time.sleep(2) # Anti-throttle
        res = requests.post(url, json=payload, timeout=30)
        data = res.json()
        if "candidates" in data:
            ans = data['candidates'][0]['content']['parts'][0]['text']
            score = "".join(filter(str.isdigit, ans))
            return int(score) if score else 0
        return 0
    except: return 0

async def analyze_job(url, cv_text):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 Chrome/122.0.0.0")
        page = await context.new_page()
        try:
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            text = (await page.inner_text("body")).lower()
            
            if any(k in text for k in ["seo", "search engine", "organic", "link build"]):
                score = get_ai_score(text, cv_text)
                print(f"📊 Score {score}/10 for: {url}") # THIS HELPS US DEBUG
                if score >= 3:
                    return {"link": url, "score": score}
            return None
        except: return None
        finally: await browser.close()

async def main():
    print("🌍 Starting Final Power Scraper...")
    try:
        with open("my_cv.txt", "r") as f: cv_content = f.read()
    except: print("❌ CV not found"); return

    raw_links = []
    for q in SEARCH_QUERIES:
        print(f"Searching: {q}")
        for page_num in range(1, 3):
            try:
                res = requests.post("https://google.serper.dev/search", 
                                    headers={'X-API-KEY': SERPER_API_KEY}, 
                                    json={"q": q, "page": page_num})
                for item in res.json().get('organic', []):
                    raw_links.append(item['link'])
            except: continue

    # PRIORITY SORTING: Put direct ATS links first
    unique_links = list(set(raw_links))
    ats_links = [l for l in unique_links if any(x in l for x in ["lever.co", "greenhouse.io", "workable.com", "ashbyhq.com"])]
    other_links = [l for l in unique_links if l not in ats_links]
    sorted_links = ats_links + other_links

    print(f"Found {len(sorted_links)} potential links. Analyzing TOP 100...")

    matches = []
    # Check Top 100 (Takes ~20 mins)
    for link in sorted_links[:100]:
        if any(x in link for x in ["google", "linkedin", "twitter", "facebook", "youtube"]): continue
        
        res = await analyze_job(link, cv_content)
        if res:
            print(f"🔥 MATCH: {link}")
            matches.append(res)
        await asyncio.sleep(4)

    if matches:
        matches.sort(key=lambda x: x['score'], reverse=True)
        msg = f"🌍 **SEO Agency Matches for Mahesh**\n"
        for m in matches:
            line = f"✅ Score {m['score']}/10: {m['link']}\n"
            if len(msg) + len(line) > 1900:
                requests.post(DISCORD_WEBHOOK, json={"content": msg}); msg = ""
            msg += line
        requests.post(DISCORD_WEBHOOK, json={"content": msg})
        print("✅ Results sent to Discord!")
    else:
        print("No high-match jobs today.")

if __name__ == "__main__":
    asyncio.run(main())
