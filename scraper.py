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
    'site:workable.com "SEO" "Remote" "India"'
]

def get_ai_score(job_text, cv_text):
    """Direct call to Gemini v1beta - the most stable for Free Tier."""
    if not GEMINI_API_KEY: return 0
    
    # Using v1beta for better compatibility with new keys
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"Score this fit (1-10) for an SEO role in India.\nCV: {cv_text[:1000]}\nJD: {job_text[:1500]}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        time.sleep(3) # Anti-503 delay
        res = requests.post(url, json=payload, timeout=30)
        data = res.json()
        
        if "candidates" in data:
            ans = data['candidates'][0]['content']['parts'][0]['text']
            score = "".join(filter(str.isdigit, ans))
            return int(score) if score else 0
        return 0
    except:
        return 0

async def analyze_job(url, cv_text):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000)
            text = (await page.inner_text("body")).lower()
            
            if "seo" in text:
                score = get_ai_score(text, cv_text)
                if score >= 7:
                    return {"link": url, "score": score}
            return None
        except: return None
        finally: await browser.close()

async def main():
    print("🔍 Starting Fresh Scraper...")
    
    # Check CV
    try:
        with open("my_cv.txt", "r") as f: cv_content = f.read()
    except: 
        print("❌ my_cv.txt not found"); return

    # Get Links
    links = []
    for q in SEARCH_QUERIES:
        res = requests.post("https://google.serper.dev/search", 
                            headers={'X-API-KEY': SERPER_API_KEY}, json={"q": q})
        for item in res.json().get('organic', []):
            links.append(item['link'])
    
    unique_links = list(set(links))[:15] # Limit to 15 to stay safe
    print(f"Analyzing {len(unique_links)} jobs...")

    matches = []
    for link in unique_links:
        if "google" in link or "linkedin" in link: continue
        res = await analyze_job(link, cv_content)
        if res:
            print(f"🔥 Found Match: {link}")
            matches.append(res)
        await asyncio.sleep(5)

    # Discord Notify
    if matches:
        msg = "🚀 **Mahesh's New SEO Matches**\n" + "\n".join([f"✅ Score {m['score']}/10: {m['link']}" for m in matches])
        requests.post(DISCORD_WEBHOOK, json={"content": msg})
        print("✅ Success!")
    else:
        print("No matches today.")

if __name__ == "__main__":
    asyncio.run(main())
