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
]

# We will try these combinations until one works
AI_CONFIGS = [
    {"ver": "v1beta", "mod": "gemini-1.5-flash"},
    {"ver": "v1", "mod": "gemini-1.5-flash"},
    {"ver": "v1", "mod": "gemini-pro"}
]

WORKING_CONFIG = None

def test_ai_connectivity():
    """Finds which Gemini version/model works for your specific account."""
    global WORKING_CONFIG
    print("🛠️ Testing AI Model Connectivity...")
    
    for config in AI_CONFIGS:
        url = f"https://generativelanguage.googleapis.com/{config['ver']}/models/{config['mod']}:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": "Say '1'"}]}]}
        try:
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code == 200:
                WORKING_CONFIG = config
                print(f"✅ Found Working Model: {config['mod']} on {config['ver']}")
                return True
        except:
            continue
    
    print("❌ ALL AI Models failed. Check if your GEMINI_API_KEY is correct.")
    return False

def get_ai_match_score(job_description, cv_text):
    if not WORKING_CONFIG or not job_description:
        return 0

    url = f"https://generativelanguage.googleapis.com/{WORKING_CONFIG['ver']}/models/{WORKING_CONFIG['mod']}:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"CV: {cv_text[:1000]}\n\nJD: {job_description[:1500]}\n\nScore 1-10 on fit for an SEO role in India. Return ONLY the number."
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        # Rate limit protection
        time.sleep(2)
        response = requests.post(url, json=payload, timeout=30)
        data = response.json()
        ai_response = data['candidates'][0]['content']['parts'][0]['text']
        score_text = "".join(filter(str.isdigit, ai_response))
        return int(score_text) if score_text else 0
    except:
        return 0

async def analyze_job(url, cv_text):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 Chrome/122.0.0.0")
        page = await context.new_page()
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            page_text = await page.inner_text("body")
            
            if "seo" not in page_text.lower():
                return None
                
            score = get_ai_match_score(page_text, cv_text)
            if score >= 7:
                return {"link": url, "score": score}
            return None
        except:
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting Ultimate Resilient Scraper...")
    
    if not test_ai_connectivity():
        return

    try:
        with open("my_cv.txt", "r") as f:
            cv_content = f.read()
    except:
        print("❌ ERROR: my_cv.txt not found.")
        return

    raw_links = []
    for query in SEARCH_QUERIES:
        try:
            res = requests.post("https://google.serper.dev/search", 
                                headers={'X-API-KEY': SERPER_API_KEY}, 
                                json={"q": query})
            for item in res.json().get('organic', []):
                raw_links.append(item['link'])
        except: continue

    unique_links = list(set(raw_links))
    # We only check the top 15 to stay within the free AI limits safely
    print(f"Analyzing Top 15 of {len(unique_links)} unique links...")

    top_jobs = []
    for link in unique_links[:15]:
        if any(x in link for x in ["google", "linkedin", "twitter"]): continue
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        await asyncio.sleep(5)

    if top_jobs:
        message = "🚀 **Mahesh's AI SEO Job Matches**\n" + "\n".join([f"✅ Score {j['score']}/10: {j['link']}" for j in top_jobs])
        requests.post(DISCORD_WEBHOOK, json={"content": message})
        print("✅ Success! Sent to Discord.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
