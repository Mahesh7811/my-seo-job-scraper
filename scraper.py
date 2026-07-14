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

# Setup AI Model
genai.configure(api_key=GEMINI_API_KEY)
ai_model = genai.GenerativeModel('gemini-1.5-flash')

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
    except:
        print("⚠️ Warning: my_cv.txt not found. AI matching will be skipped.")
        return ""

async def get_ai_match_score(job_description, cv_text):
    """Uses Gemini AI to score the job against your CV (0-10)."""
    if not cv_text or not job_description:
        return 5 # Default middle score if data is missing

    prompt = f"""
    You are an expert recruiter. Compare the following Resume and Job Description.
    RESUME:
    {cv_text[:2000]}
    
    JOB DESCRIPTION:
    {job_description[:3000]}
    
    On a scale of 1 to 10, how well does this person's background fit this specific role?
    Consider skills, experience level, and location (Remote/India/Anywhere).
    Return ONLY the number (e.g., '8').
    """
    try:
        response = ai_model.generate_content(prompt)
        score = int(''.join(filter(str.isdigit, response.text)))
        return score
    except Exception as e:
        print(f"AI Scoring Error: {e}")
        return 0

def send_to_discord_batched(matches):
    if not DISCORD_WEBHOOK or not matches:
        return

    message = "🔥 **High-Match SEO Jobs Found!** (AI Verified)\n"
    message += "------------------------------------------\n"
    
    for job in matches:
        line = f"✅ **Score: {job['score']}/10** | {job['link']}\n"
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = ""
        message += line

    requests.post(DISCORD_WEBHOOK, json={"content": message})

async def analyze_job(url, cv_text):
    """Visits the page, grabs the text, and gets an AI score."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 Chrome/120.0.0.0")
        page = await context.new_page()
        
        try:
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            # Get only the text content of the page
            page_text = await page.inner_text("body")
            
            # Simple keyword check first to save AI credits
            if "seo" not in page_text.lower():
                return None

            # Get AI match score
            score = await get_ai_match_score(page_text, cv_text)
            
            # Only return jobs with a score of 7 or higher
            if score >= 7:
                return {"link": url, "score": score}
            return None
        except:
            return None
        finally:
            await browser.close()

async def main():
    print("🔍 Starting AI-Powered Scraper...")
    cv_content = load_cv()
    raw_links = []

    # 1. Search Google
    for query in SEARCH_QUERIES:
        try:
            res = requests.post("https://google.serper.dev/search", 
                                headers={'X-API-KEY': SERPER_API_KEY}, 
                                json={"q": query})
            for item in res.json().get('organic', []):
                raw_links.append(item['link'])
            time.sleep(1)
        except:
            continue

    unique_links = list(set(raw_links))
    print(f"Analyzing {len(unique_links)} potential matches with AI...")

    # 2. Analyze & Score
    top_jobs = []
    for link in unique_links:
        if any(x in link for x in ["google", "linkedin"]): continue
        
        result = await analyze_job(link, cv_content)
        if result:
            print(f"🔥 Found High-Match ({result['score']}/10): {link}")
            top_jobs.append(result)
        
        await asyncio.sleep(5) # Be polite to servers

    # 3. Batch Notify
    if top_jobs:
        send_to_discord_batched(top_jobs)
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
