import os
import requests
import asyncio
import time
import google.generativeai as genai
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 1. Initialize Gemini with a "Smart" Config
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    # We use 1.5-flash as it is the most reliable for scoring
    model = genai.GenerativeModel('gemini-1.5-flash')
    print("✅ Gemini AI initialized.")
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
        if os.path.exists("my_cv.txt"):
            with open("my_cv.txt", "r") as f:
                return f.read()
        return ""
    except Exception as e:
        print(f"⚠️ Warning: Could not read my_cv.txt: {e}")
        return ""

async def get_ai_match_score(job_description, cv_text):
    """Uses Gemini to score the job. Handles the 404 error automatically."""
    if not job_description or not cv_text:
        return 0

    prompt = f"""
    You are an expert SEO recruiter. Compare the following Resume and Job Description.
    RESUME: {cv_text[:2000]}
    JOB DESCRIPTION: {job_description[:3000]}
    
    Score 1 to 10 based on skills, location (India/Remote), and experience.
    Return ONLY the number (e.g., '8'). If it's a bad fit, return '0'.
    """
    
    try:
        # Pacing: Free tier needs a little time between requests
        await asyncio.sleep(2)
        response = model.generate_content(prompt)
        # Extract only numbers from the AI response
        score_text = "".join(filter(str.isdigit, response.text))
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
        # Safety: Check length before adding to message
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = "*(continued...)*\n"
        message += line
    
    # Final send with a check to make sure the message isn't empty
    if message.strip():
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
            
            # Basic keyword filter to save AI processing time
            if "seo" not in page_text.lower():
                return None
                
            score = await get_ai_match_score(page_text, cv_text)
            if score >= 7:
                return {"link": url, "score": score}
            return None
        except Exception as e:
            print(f"Error visiting {url}: {e}")
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting Ultimate AI Scraper...")
    cv_content = load_cv()
    if not cv_content:
        print("❌ ERROR: my_cv.txt is missing. Please add your resume text.")
        return

    raw_links = []
    # Discovery Phase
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
    print(f"Analyzing {len(unique_links)} unique links...")

    top_jobs = []
    for link in unique_links:
        # Ignore non-job links
        if any(x in link for x in ["google", "linkedin", "facebook", "twitter"]):
            continue
            
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Found High-Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        
        # POLITE DELAY: This prevents both the websites and AI from blocking you
        await asyncio.sleep(5)

    # Final Notification
    if top_jobs:
        send_to_discord_batched(top_jobs)
        print(f"✅ Success! Sent {len(top_jobs)} matches to Discord.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
