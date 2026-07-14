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
    'site:lever.co "SEO" "Remote" "Anywhere"',
    'site:greenhouse.io "SEO" "Remote" "Anywhere"'
]

def load_cv():
    try:
        if os.path.exists("my_cv.txt"):
            with open("my_cv.txt", "r") as f:
                return f.read()
        return ""
    except:
        return ""

def get_ai_match_score_direct(job_description, cv_text):
    """Bypasses the broken library and talks to Gemini directly via REST API."""
    if not GEMINI_API_KEY or not job_description or not cv_text:
        return 0

    # FORCING THE STABLE V1 ENDPOINT MANUALLY
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"Compare this Resume and Job Description. Score 1-10 on fit for a Remote/India role. Return ONLY the number.\n\nRESUME:\n{cv_text[:1500]}\n\nJD:\n{job_description[:2000]}"
    
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }

    try:
        # Pacing to avoid rate limits
        time.sleep(2)
        response = requests.post(url, json=payload, timeout=30)
        data = response.json()
        
        # Extracting the text from the raw JSON response
        ai_response = data['candidates'][0]['content']['parts'][0]['text']
        score_text = "".join(filter(str.isdigit, ai_response))
        return int(score_text) if score_text else 0
    except Exception as e:
        print(f"❌ AI Error: {e}")
        return 0

def send_to_discord(matches):
    if not DISCORD_WEBHOOK or not matches:
        return
    matches.sort(key=lambda x: x['score'], reverse=True)
    message = "🔥 **Mahesh's AI Job Match Report**\n"
    for job in matches:
        line = f"✅ **Score: {job['score']}/10** | {job['link']}\n"
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = ""
        message += line
    requests.post(DISCORD_WEBHOOK, json={"content": message})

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
    print("🔍 Starting Direct-API Scraper (No Library)...")
    cv_content = load_cv()
    if not cv_content:
        print("❌ ERROR: my_cv.txt is missing.")
        return

    raw_links = []
    for query in SEARCH_QUERIES:
        print(f"Searching: {query}")
        try:
            res = requests.post("https://google.serper.dev/search", 
                                headers={'X-API-KEY': SERPER_API_KEY}, 
                                json={"q": query})
            for item in res.json().get('organic', []):
                raw_links.append(item['link'])
            time.sleep(1)
        except: continue

    unique_links = list(set(raw_links))
    print(f"Analyzing {len(unique_links)} links...")

    top_jobs = []
    for link in unique_links:
        if any(x in link for x in ["google", "linkedin"]): continue
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        await asyncio.sleep(4)

    if top_jobs:
        send_to_discord(top_jobs)
        print("✅ Success!")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
