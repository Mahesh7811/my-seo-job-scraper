import os
import requests
import asyncio
import time
from google import genai # Switched to the new library
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 1. Initialize the NEW Gemini Client
client = None
if GEMINI_API_KEY:
    client = genai.Client(api_key=GEMINI_API_KEY)
    print("✅ Gemini AI Client initialized.")
else:
    print("❌ ERROR: Missing GEMINI_API_KEY.")

SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "India"',
    'site:workable.com "SEO" "Remote" "India"',
    'site:lever.co "SEO" "Remote" "Anywhere"',
    'site:greenhouse.io "SEO" "Remote" "Anywhere"'
]

def load_cv():
    try:
        with open("my_cv.txt", "r") as f:
            return f.read()
    except Exception as e:
        print(f"⚠️ Warning: Could not read my_cv.txt: {e}")
        return ""

async def get_ai_match_score(job_description, cv_text):
    """Uses the NEW Google GenAI library to score the job."""
    if not client or not cv_text or not job_description:
        return 0

    prompt = f"""
    You are an expert SEO recruiter. Compare the following Resume and Job Description.
    RESUME: {cv_text[:2000]}
    JOB DESCRIPTION: {job_description[:3000]}
    
    Score 1 to 10 based on skills, location (India/Remote), and experience.
    Return ONLY the number (e.g., '8'). If bad fit, return '0'.
    """
    
    try:
        # The new way to call Gemini
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        # Extract number from response
        score_text = ''.join(filter(str.isdigit, response.text))
        return int(score_text) if score_text else 0
    except Exception as e:
        print(f"AI Scoring Error: {e}")
        return 0

def send_to_discord_batched(matches):
    if not DISCORD_WEBHOOK or not matches:
        return
    matches.sort(key=lambda x: x['score'], reverse=True)
    message = "🔥 **AI-Verified SEO Job Matches for Mahesh**\n"
    message += "------------------------------------------\n"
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
        context = await browser.new_context(user_agent="Mozilla/5.0 Chrome/120.0.0.0")
        page = await context.new_page()
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            page_text = await page.inner_text("body")
            if "seo" not in page_text.lower():
                return None
            score = await get_ai_match_score(page_text, cv_text)
            if score >= 7:
                return {"link": url, "score": score}
            return None
        except Exception as e:
            print(f"Error analyzing {url}: {e}")
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting AI-Powered Scraper...")
    cv_content = load_cv()
    if not cv_content:
        print("❌ Cannot proceed without my_cv.txt content.")
        return

    raw_links = []
    for query in SEARCH_QUERIES:
        print(f"Searching: {query}")
        try:
            res = requests.post(
                "https://google.serper.dev/search", 
                headers={'X-API-KEY': SERPER_API_KEY, 'Content-Type': 'application/json'}, 
                json={"q": query}
            )
            for item in res.json().get('organic', []):
                raw_links.append(item['link'])
            time.sleep(1)
        except:
            continue

    unique_links = list(set(raw_links))
    print(f"Analyzing {len(unique_links)} potential matches with AI...")

    top_jobs = []
    for link in unique_links:
        if any(x in link for x in ["google", "linkedin", "twitter", "facebook"]): continue
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Found High-Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        await asyncio.sleep(5)

    if top_jobs:
        send_to_discord_batched(top_jobs)
        print(f"✅ Sent {len(top_jobs)} matches to Discord.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
