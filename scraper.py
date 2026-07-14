import os
import requests
import asyncio
import time
from google import genai # New official library
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 1. Initialize Gemini with STABLE API Version
client = None
if GEMINI_API_KEY:
    # We explicitly force 'v1' (Stable) to avoid the 404 v1beta error
    client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options={'api_version': 'v1'} 
    )
    print("✅ Gemini AI Stable Client (v1) initialized.")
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
    """Uses Gemini 1.5 Flash on the STABLE v1 endpoint."""
    if not client or not cv_text or not job_description:
        return 0

    prompt = f"""
    You are an expert SEO recruiter. Compare the following Resume and Job Description.
    RESUME: {cv_text[:2000]}
    JOB DESCRIPTION: {job_description[:3000]}
    
    Score 1 to 10 based on skills, location (India/Remote), and experience.
    Return ONLY the number (e.g., '8'). If it is not a good fit for someone in India or not an SEO role, return '0'.
    """
    
    try:
        # Use a 3-second delay to avoid "503 Unavailable" errors
        await asyncio.sleep(2) 
        
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        
        # Clean the response to get just the number
        score_text = "".join(filter(str.isdigit, response.text))
        score = int(score_text) if score_text else 0
        return score
    except Exception as e:
        print(f"AI Scoring Error: {e}")
        return 0

def send_to_discord_batched(matches):
    if not DISCORD_WEBHOOK or not matches:
        return
    
    # Only send high matches (Score 7+)
    matches.sort(key=lambda x: x['score'], reverse=True)
    
    message = "🔥 **AI-Verified SEO Job Matches for Mahesh**\n"
    message += "------------------------------------------\n"
    
    for job in matches:
        line = f"✅ **Score: {job['score']}/10** | {job['link']}\n"
        if len(message) + len(line) > 1900:
            requests.post(DISCORD_WEBHOOK, json={"content": message})
            message = "*(continued...)*\n"
        message += line
    
    requests.post(DISCORD_WEBHOOK, json={"content": me
