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

def test_gemini():
    """Tests the AI key before starting the long scrape process."""
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": "Say 'Key is working'"}]}]}
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print("✅ Gemini API Connection: SUCCESS")
            return True
        else:
            print(f"❌ Gemini API Connection: FAILED (Status: {response.status_code})")
            print(f"Details: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Gemini API Connection: ERROR ({e})")
        return False

def get_ai_match_score_direct(job_description, cv_text):
    if not GEMINI_API_KEY or not job_description:
        return 0

    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    # Clean and shorten text to avoid 400 errors
    clean_jd = job_description[:2000].replace('"', "'")
    clean_cv = cv_text[:1500].replace('"', "'")
    
    prompt = f"CV: {clean_cv}\n\nJD: {clean_jd}\n\nDoes this person fit this SEO role in India? Return ONLY a number 1-10."
    
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        # Pacing for Free Tier
        time.sleep(3) 
        response = requests.post(url, json=payload, timeout=30)
        data = response.json()
        
        if 'candidates' in data:
            ai_response = data['candidates'][0]['content']['parts'][0]['text']
            score_text = "".join(filter(str.isdigit, ai_response))
            return int(score_text) if score_text else 0
        else:
            # THIS WILL PRINT THE ACTUAL ERROR FROM GOOGLE
            print(f"⚠️ AI Skip: Google rejected request. Reason: {data.get('error', {}).get('message', 'Safety/Unknown')}")
            return 0
    except Exception as e:
        print(f"❌ Script Error in AI: {e}")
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
                
            score = get_ai_match_score_direct(page_text, cv_text)
            if score >= 7:
                return {"link": url, "score": score}
            return None
        except:
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting AI Scraper...")
    
    if not test_gemini():
        return # Stop early if API is broken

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
    # LIMIT to 20 jobs per run to avoid hitting Google's rate limits
    print(f"Analyzing TOP 20 of {len(unique_links)} unique links...")

    top_jobs = []
    for link in unique_links[:20]:
        if any(x in link for x in ["google", "linkedin"]): continue
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        await asyncio.sleep(5)

    if top_jobs:
        # Send one single batch to Discord
        message = "🔥 **AI Job Match Report**\n" + "\n".join([f"✅ Score {j['score']}/10: {j['link']}" for j in top_jobs])
        requests.post(DISCORD_WEBHOOK, json={"content": message})
        print("✅ Success!")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
