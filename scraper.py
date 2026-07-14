import os
import requests
import asyncio
import time
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Expanded Queries to find USA/AU companies hiring for India/Anywhere
SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "India"',
    'site:workable.com "SEO" "Remote" "India"',
    'site:lever.co "SEO" "Remote" "Anywhere"',
    'site:greenhouse.io "SEO" "Remote" "Worldwide"',
    'site:ashbyhq.com "SEO" "Remote" "India"'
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
    """Direct REST API call to Gemini 1.5 Flash."""
    if not GEMINI_API_KEY or not job_description or not cv_text:
        return 0

    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"""
    Compare this Resume and Job Description. 
    Conditions: 
    1. Role must be SEO.
    2. Company is likely USA/AU based.
    3. They allow remote work from India or 'Anywhere'.
    
    On a scale of 1-10, how good is this fit for the candidate?
    Return ONLY the number.

    RESUME:
    {cv_text[:1500]}

    JOB DESCRIPTION:
    {job_description[:2500]}
    """
    
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        time.sleep(1.5) # Prevent rate limits
        response = requests.post(url, json=payload, timeout=30)
        data = response.json()
        ai_response = data['candidates'][0]['content']['parts'][0]['text']
        score_text = "".join(filter(str.isdigit, ai_response))
        return int(score_text) if score_text else 0
    except Exception as e:
        print(f"❌ AI Match Error: {e}")
        return 0

def send_to_discord(matches):
    if not DISCORD_WEBHOOK or not matches:
        return
    # Highest score first
    matches.sort(key=lambda x: x['score'], reverse=True)
    
    message = "🚀 **Mahesh's AI Job Match Report**\n"
    message += f"Found {len(matches)} highly relevant SEO roles.\n\n"
    
    for job in matches:
        line = f"✅ **Score: {job['score']}/10** | {job['link']}\n"
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = "*(continued...)*\n"
        message += line
    requests.post(DISCORD_WEBHOOK, json={"content": message})

async def analyze_job(url, cv_text):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        # Use real browser headers to avoid being blocked
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        page = await context.new_page()
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            page_text = await page.inner_text("body")
            
            # Fast filter
            if "seo" not in page_text.lower():
                return None
                
            score = get_ai_match_score_direct(page_text, cv_text)
            if score >= 7: # High quality bar
                return {"link": url, "score": score}
            return None
        except:
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting Ultimate Scraper...")
    cv_content = load_cv()
    if not cv_content:
        print("❌ ERROR: my_cv.txt is missing.")
        return

    raw_links = []
    for query in SEARCH_QUERIES:
        print(f"Searching: {query}")
        # Search 2 pages per query to get more results
        for page in range(1, 3):
            try:
                res = requests.post("https://google.serper.dev/search", 
                                    headers={'X-API-KEY': SERPER_API_KEY}, 
                                    json={"q": query, "page": page})
                for item in res.json().get('organic', []):
                    raw_links.append(item['link'])
            except: continue
        time.sleep(1)

    unique_links = list(set(raw_links))
    print(f"Analyzing {len(unique_links)} unique links with AI...")

    top_jobs = []
    for link in unique_links:
        if any(x in link for x in ["google", "linkedin", "twitter"]): continue
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Match ({result['score']}/10): {result['link']}")
            top_jobs.append(result)
        await asyncio.sleep(4) # Polite delay

    if top_jobs:
        send_to_discord(top_jobs)
        print(f"✅ Success! {len(top_jobs)} jobs sent.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
