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
    'site:app.dover.com "SEO" "India"',
    '"SEO Agency" "careers" "remote" "India"',
    '"Digital Marketing Agency" "hiring" SEO "remote" "India"'
]

def get_ai_score(job_text, cv_text):
    if not GEMINI_API_KEY or len(job_text) < 200: 
        return 0
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    # We tell the AI to be very specific about WHY it's scoring
    prompt = f"""
    You are an expert SEO Recruiter. 
    RESUME SUMMARY: {cv_text[:1000]}
    JOB DESCRIPTION: {job_text[:3000]}
    
    TASK:
    1. Is this an SEO-related role? (SEO, Content, Link Building, Growth)
    2. Does it allow Remote work for someone living in India?
    
    SCORING:
    - If it matches both, score 4-10 based on how well the skills match.
    - If it's a perfect Agency role, score 9-10.
    - If it explicitly forbids India remote, score 0.
    
    RETURN ONLY THE NUMBER.
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        time.sleep(2)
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
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        page = await context.new_page()
        try:
            print(f"Opening: {url}")
            # Wait for the page to at least load the basic structure
            await page.goto(url, timeout=60000, wait_until="networkidle")
            
            # CRITICAL: Wait specifically for job-related words to appear (fixes Dover/Workable/Lever)
            try:
                await page.wait_for_selector("text=SEO", timeout=10000)
            except:
                pass # If it doesn't find the word SEO in 10s, it's probably not a match
            
            # Scroll down to trigger any lazy-loading content
            await page.mouse.wheel(0, 1000)
            await asyncio.sleep(3) 

            # Grab the body text
            page_text = await page.inner_text("body")
            
            # Log the text length to see if we caught anything
            print(f"DEBUG: Scraped {len(page_text)} chars from {url[:40]}...")

            if any(k in page_text.lower() for k in ["seo", "search engine", "organic", "link build"]):
                score = get_ai_score(page_text, cv_text)
                print(f"📊 AI SCORE: {score}/10")
                if score >= 3:
                    return {"link": url, "score": score}
            else:
                print("⏭️ Skipped: No SEO keywords found in extracted text.")
            return None
        except Exception as e:
            print(f"❌ Error on {url}: {str(e)[:50]}")
            return None
        finally: 
            await browser.close()

async def main():
    print("🌍 Starting Final Power Scraper (JS-Support Edition)...")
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

    unique_links = list(set(raw_links))
    # Filter out obvious non-job links immediately
    filtered_links = [l for l in unique_links if not any(x in l for x in ["google", "linkedin", "instagram", "facebook", "youtube"])]
    
    print(f"Found {len(filtered_links)} unique links. Analyzing TOP 40...")

    matches = []
    for link in filtered_links[:40]:
        res = await analyze_job(link, cv_content)
        if res:
            print(f"🔥 MATCH: {link}")
            matches.append(res)
        await asyncio.sleep(4)

    if matches:
        matches.sort(key=lambda x: x['score'], reverse=True)
        msg = f"🌍 **High-Match SEO Jobs for Mahesh**\n"
        for m in matches:
            line = f"✅ Score {m['score']}/10: {m['link']}\n"
            if len(msg) + len(line) > 1900:
                requests.post(DISCORD_WEBHOOK, json={"content": msg}); msg = ""
            msg += line
        requests.post(DISCORD_WEBHOOK, json={"content": msg})
        print(f"✅ Success! Sent {len(matches)} jobs to Discord.")
    else:
        print("No high-match jobs found today.")

if __name__ == "__main__":
    asyncio.run(main())
