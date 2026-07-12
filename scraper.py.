import os
import requests
import json
import asyncio
from playwright.async_api import async_playwright

# --- CONFIGURATION ---
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL")

SEARCH_QUERIES = [
    'site:lever.co "SEO" "Remote" "India"',
    'site:greenhouse.io "SEO" "Remote" "Anywhere"',
    'site:workable.com "SEO" "Remote" "India"'
]

def send_discord_msg(text):
    if DISCORD_WEBHOOK:
        requests.post(DISCORD_WEBHOOK, json={"content": text})

async def check_job(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        try:
            await page.goto(url, timeout=30000)
            text = (await page.content()).lower()
            # Logic: Must have SEO and mention India/Anywhere/Remote
            if "seo" in text and ("india" in text or "anywhere" in text or "worldwide" in text):
                return True
        except:
            return False
        finally:
            await browser.close()

async def main():
    print("Starting Search...")
    all_links = []
    
    # 1. Get Links from Serper
    for query in SEARCH_QUERIES:
        res = requests.post("https://google.serper.dev/search", 
                            headers={'X-API-KEY': SERPER_API_KEY}, 
                            json={"q": query})
        for item in res.json().get('organic', []):
            all_links.append(item['link'])

    # 2. Check each link
    unique_links = list(set(all_links))
    for link in unique_links:
        is_match = await check_job(link)
        if is_match:
            print(f"Match found: {link}")
            send_discord_msg(f"🚀 **New SEO Job Found!**\n{link}")

if __name__ == "__main__":
    asyncio.run(main())
