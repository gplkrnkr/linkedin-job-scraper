import asyncio
from playwright.async_api import async_playwright
import re
import json
from playwright_stealth import stealth

# 🔹 Function to extract job-related posts
async def extract_posts(page, search_term, num_posts):
    job_related_keywords = ["hiring", "looking for", "open position", "job opening", "recruiting", "career opportunity"]
    extracted_posts = []

    # Wait for posts to load
    await page.wait_for_timeout(5000)

    posts = await page.locator('div.update-components-text').all()

    for post in posts:
        try:
            post_text = await post.text_content()
            if any(keyword in post_text.lower() for keyword in job_related_keywords):
                post_url = await post.locator("a.app-aware-link").get_attribute("href")
                author = await post.locator("span.feed-shared-actor__name").text_content()

                extracted_posts.append({
                    "author": author.strip(),
                    "text": post_text.strip(),
                    "link": post_url.strip()
                })

                if len(extracted_posts) >= num_posts:
                    break
        except Exception as e:
            print(f"Error extracting post: {e}")

    return extracted_posts

# 🔹 Main function
async def main():
    search_query = input("Enter job-related search term: ")
    num_posts = int(input("Enter number of posts to extract: "))

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)  # Set headless=True to run in background
        context = await browser.new_context()

        # Use session cookies for authentication
        # Use session cookies for authentication
        await context.add_cookies([
        {
            "name": "li_at",
            "value": "YOUR_LINKEDIN_SESSION_COOKIE",
            "domain": ".linkedin.com",
            "path": "/",
            "secure": True,  # Ensure it's set to True for secure connections
            "httpOnly": True
        }
        ])


        page = await context.new_page()
        await stealth(page)
        await page.goto(f"https://www.linkedin.com/search/results/content/?keywords={search_query}")

        job_posts = await extract_posts(page, search_query, num_posts)

        await browser.close()

    # 🔹 Save extracted job posts
    with open("linkedin_job_posts.json", "w", encoding="utf-8") as file:
        json.dump(job_posts, file, indent=4)

    print("\n✅ Job-related posts saved to 'linkedin_job_posts.json'")

# Run the script
asyncio.run(main())