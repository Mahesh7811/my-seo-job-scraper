import os
import requests
import asyncio
import time
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
# Use the new GEMINI_API_KEY you just created
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Expanded queries to find Global Agencies hiring in India/Anywhere
SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "India"',
    'site:workable.com "SEO" "Remote" "India"',
    'site:ashbyhq.com "SEO" "Remote" "India"',
    '"SEO Agency" "careers" "remote" "India"',
    '"Digital Marketing Agency" "work with us" SEO "remote" "India"',
    'inurl:careers "SEO" "Remote" "India" (USA OR UK OR Australia OR Canada OR NZ)',
    'inurl:hiring "SEO" "Remote" "Anywhere"',
    'site:boards.greenhouse.io "SEO" "Remote" "India"'
]

def get_ai_score(job_text, cv_text):
    """Direct REST API call to Gemini 1.5 Flash (v1beta is most stable)."""
    if not GEMINI_API_KEY: return 0
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"""
    You are an expert SEO Recruiter. Compare this Resume and Job Description.
    
    GOAL:
    Score 1-10 on fit for Mahesh Somagoni (based in India).
    
    CRITERIA:
    1. Role must be SEO (Specialist, Strategist, Manager, Content, or Link Building).
    2. Company should be an Agency or Business in USA, UK, AUS, CAN, NZ, or Global.
    3. Role MUST allow Remote work from India or be 'Anywhere'.
    
    SCORE RULES:
    - If it's an SEO role hiring in India/Remote, score it ABOVE 3.
    - If it's a perfect match, score it 9 or 10.
    - If not SEO or doesn't allow India/Anywhere, score it 0.
    
    RESUME: {cv_text[:1200]}
    JOB DESCRIPTION: {job_text[:2000]}
    
    Return ONLY the number (e.g. '7').
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        # Pacing: Avoid 503 Service Unavailable errors
        time.sleep(2.5) 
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
        context = await browser.new_context(user_agent="Mozilla/5.0 Chrome/122.0.0.0")
        page = await context.new_page()
        try:
            print(f"Checking: {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(2) # Wait for text to settle
            text = (await page.inner_text("body")).lower()
            
            # Simple keyword filter before asking AI
            if any(k in text for k in ["seo", "search engine", "organic", "link build"]):
                score = get_ai_score(text, cv_text)
                if score >= 3: # Your requirement: match above 3
                    return {"link": url, "score": score}
            return None
        except: return None
        finally: await browser.close()

async def main():
    print("🌍 Starting Global SEO Agency Scraper...")
    
    try:
        with open("my_cv.txt", "r") as f: cv_content = f.read()
    except: 
        print("❌ ERROR: my_cv.txt not found."); return

    all_links = []
    # 1. Broad Discovery Phase
    for q in SEARCH_QUERIES:
        print(f"Searching: {q}")
        # Checks Pages 1, 2, and 3 of Google for every query
        for page_num in range(1, 4):
            try:
                res = requests.post("https://google.serper.dev/search", 
                                    headers={'X-API-KEY': SERPER_API_KEY}, 
                                    json={"q": q, "page": page_num})
                for item in res.json().get('organic', []):
                    all_links.append(item['link'])
            except: continue
        time.sleep(1)
    
    unique_links = list(set(all_links))
    print(f"Found {len(unique_links)} potential links. Analyzing TOP 50...")

    matches = []
    # Analyze Top 50 links (takes ~15 mins)
    for link in unique_links[:50]:
        # Filter out junk
        if any(x in link for x in ["google", "linkedin", "twitter", "facebook", "youtube"]): continue
        
        res = await analyze_job(link, cv_content)
        if res:
            print(f"🔥 Match Found ({res['score']}/10): {link}")
            matches.append(res)
        
        # POLITE DELAY: This prevents both the websites and AI from blocking you
        await asyncio.sleep(5)

    # 2. Batched Notification Phase
    if matches:
        matches.sort(key=lambda x: x['score'], reverse=True)
        header = f"🌍 **Global SEO Agency Report** ({len(matches)} matches found)\n"
        msg = header
        
        for m in matches:
            line = f"✅ Score {m['score']}/10: {m['link']}\n"
            # Split message if it gets near Discord's 2000 char limit
            if len(msg) + len(line) > 1900:
                requests.post(DISCORD_WEBHOOK, json={"content": msg})
                msg = "*(continued...)*\n"
            msg += line
        
        if msg:
            requests.post(DISCORD_WEBHOOK, json={"content": msg})
        print(f"✅ Success! Sent results to Discord.")
    else:
        print("No matches found in this batch today.")

if __name__ == "__main__":
    asyncio.run(main())
