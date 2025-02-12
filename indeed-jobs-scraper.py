import asyncio
from playwright.async_api import async_playwright

async def process_job_listing(page, data):
    try:
        job_title = await page.locator(".jobTitle").text_content()
        company = await page.locator(".css-1cxc9zk").text_content()
        location = await page.locator(".companyLocation").text_content()
        link = page.url  # Job page URL

        job_data = {
            "title": job_title.strip(),
            "company": company.strip(),
            "location": location.strip(),
            "link": link.strip()
        }
        data.append(job_data)
        print(f"✅ Found job: {job_title} at {company} in {location}")

    except Exception as e:
        print(f"❌ Error processing job listing: {e}")

async def process_search_results(page, search_term, num_jobs, data):
    job_count = 0

    while job_count < num_jobs:
        job_cards = await page.locator('.tapItem').all()  # Corrected job card selector

        for job_card in job_cards:
            if job_count >= num_jobs:
                break

            try:
                job_link = await job_card.get_attribute("href")
                if job_link:
                    job_url = f"https://in.indeed.com{job_link}"
                    await page.goto(job_url)
                    await page.wait_for_timeout(2000)
                    await process_job_listing(page, data)
                    job_count += 1
            except Exception as e:
                print(f"⚠️ Error processing job card: {e}")

        if job_count >= num_jobs:
            break

        # Pagination
        try:
            next_button = await page.locator("a[aria-label='Next']").first
            if next_button:
                await next_button.click()
                await page.wait_for_timeout(2000)
            else:
                print("⛔ No more pages to navigate.")
                break
        except Exception as e:
            print(f"⚠️ Error clicking next page: {e}")
            break

async def main():
    job_search_string = input("Enter job search string: ")
    num_jobs = int(input("Enter number of jobs to scrape: "))
    location = input("Enter location: ")

    data = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/home/user/.cache/ms-playwright/chromium-1148/chrome-linux/chrome"
        )
        context = await browser.new_context()
        page = await browser.new_page()
        await page.goto(f"https://in.indeed.com/jobs?q={job_search_string}&l={location}")

        await process_search_results(page, job_search_string, num_jobs, data)

        await browser.close()

    # Output results
    print("\n--- Job Details ---")
    with open("jobs_output.md", "w", encoding="utf-8") as file:
        for job in data:
            job_entry = f"""
📢 **New Job Opportunity!**

🚀 **Role:** {job['title']}
🏢 **Company:** {job['company']}
📍 **Location:** {job['location']}
🔗 **Apply Here:** {job['link']}

---
"""
            print(job_entry)
            file.write(job_entry)

    print("\n✅ Jobs saved to jobs_output.md")

if __name__ == "__main__":
    asyncio.run(main())