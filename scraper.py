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

# 1. Debug Check: This ensures the logs tell us if secrets are missing
print("🔍 Checking Environment Keys...")
if not SERPER_API_KEY: print("❌ Missing SERPER_API_KEY")
if not DISCORD_WEBHOOK: print("❌ Missing DISCORD_WEBHOOK_URL")
if not GEMINI_API_KEY: print("❌ Missing GEMINI_API_KEY")

if all([SERPER_API_KEY, DISCORD_WEBHOOK, GEMINI_API_KEY]):
    print("✅ All API Keys loaded successfully.")
    genai.configure(api_key=GEMINI_API_KEY)
else:
    print("⚠️ Warning: Some keys are missing. Script may fail.")

ai_model = genai.GenerativeModel('gemini-1.5-flash')

# 2. Optimized Search Queries (Removed double quote bugs)
SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "India"',
    'site:workable.com "SEO" "Remote" "India"',
    'site:lever.co "SEO" "Remote" "Anywhere"',
    'site:greenhouse.io "SEO" "Remote" "Anywhere"'
]

def load_cv():
    """Reads your resume from the text file."""
    try:
        with open("my_cv.txt", "r") as f:
            return f.read()
    except Exception as e:
        print(f"⚠️ Warning: Could not read my_cv.txt: {e}")
        return ""

async def get_ai_match_score(job_description, cv_text):
    """Uses Gemini AI to score the job against your CV (0-10)."""
    if not cv_text or not job_description:
        return 0

    prompt = f"""
    You are an expert recruiter for SEO agencies. 
    Compare the following Resume and Job Description.
    
    RESUME:
    {cv_text[:2000]}
    
    JOB DESCRIPTION:
    {job_description[:3000]}
    
    On a scale of 1 to 10, how well does this candidate fit this role?
    Consider:
    1. SEO Skills (On-page, technical, backlinking).
    2. Location (Does the job allow remote in India/Anywhere?).
    3. Experience level.

    Return ONLY the number (e.g., '8'). If it's a bad fit, return '0'.
    """
    try:
        response = ai_model.generate_content(prompt)
        # Extract digits only
        score_text = ''.join(filter(str.isdigit, response.text))
        return int(score_text) if score_text else 0
    except Exception as e:
        print(f"AI Scoring Error: {e}")
        return 0

def send_to_discord_batched(matches):
    """Sends all high-match jobs in one single Discord message."""
    if not DISCORD_WEBHOOK or not matches:
        return

    # Sort matches by score (highest first)
    matches.sort(key=lambda x: x['score'], reverse=True)

    message = "🔥 **AI-Verified SEO Job Matches for Mahesh**\n"
    message += "------------------------------------------\n"
    
    for job in matches:
        line = f"✅ **Score: {job['score']}/10** | {job['link']}\n"
        # Discord limit is 2000 chars
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = ""
        message += line

    requests.post(DISCORD_WEBHOOK, json={"content": message})

async def analyze_job(url, cv_text):
    """Visits the page and gets an AI score."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0")
        page = await context.new_page()
        
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            # Extract text
            page_text = await page.inner_text("body")
            
            if "seo" not in page_text.lower():
                return None

            score = await get_ai_match_score(page_text, cv_text)
            
            # Change this to 6 if you want more results, keep at 7 for higher quality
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

    # 1. Discovery Phase (Search Google via Serper)
    for query in SEARCH_QUERIES:
        print(f"Searching: {query}")
        # Search first 2 pages of Google
        for page_num in range(1, 3):
            try:
                res = requests.post(
                    "https://google.serper.dev/search", 
                    headers={'X-API-KEY': SERPER_API_KEY, 'Content-Type': 'application/json'}, 
                    json={"q": query, "page": page_num}
                )
                for item in res.json().get('organic', []):
                    raw_links.append(item['link'])
                time.sleep(1)
            except:
                continue

    unique_links = list(set(raw_links))
    print(f"Analyzing {len(unique_links)} potential matches with AI...")

    # 2. Verification Phase
    top_jobs = []
    for link in unique_links:
        # Ignore social media and search engines
        if any(x in link for x in ["google", "linkedin", "twitter", "facebook"]): 
            continue
        
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Found High-Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        
        # Be polite to the servers (wait 5s)
        await asyncio.sleep(5)

    # 3. Notification Phase
    if top_jobs:
        send_to_discord_batched(top_jobs)
        print(f"✅ Sent {len(top_jobs)} matches to Discord.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
