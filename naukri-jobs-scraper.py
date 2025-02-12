import requests
from bs4 import BeautifulSoup
import time
import urllib.parse

def shorten_url(url):
    """Shortens a given URL using TinyURL API."""
    try:
        response = requests.get(f"https://tinyurl.com/api-create.php?url={url}")
        if response.status_code == 200:
            return response.text
    except Exception as e:
        print(f"Error shortening URL: {e}")
    return url  # Return original if shortening fails

def format_for_whatsapp(job):
    """Formats job data into a WhatsApp-friendly post."""
    return f"""
📢 *New Job Opportunity!*

🚀 *Role:* {job['title']}

🏢 *Company:* {job['company']}

📍 *Location:* {job['location'] or 'Not specified'}

📅 *Posted:* {job['date'] or 'Recently'}

💼 *Description:* {job['description'][:200]}...

🔗 *Apply Here:* {shorten_url(job['link'])}

📩 *Share with your network!* 🔄
    """.strip()

def scrape_naukri_jobs(search_query, num_posts, location):
    """Scrapes job listings from Naukri.com based on user input."""
    encoded_query = urllib.parse.quote(search_query)
    encoded_location = urllib.parse.quote(location)
    base_url = f"https://www.naukri.com/{encoded_query}-jobs-in-{encoded_location}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    response = requests.get(base_url, headers=headers)
    if response.status_code != 200:
        print("Failed to fetch data from Naukri.com")
        return []
    
    soup = BeautifulSoup(response.text, "html.parser")
    print(soup.prettify())  # Check full page source
    job_list = []
    job_cards = soup.find_all("article", class_="jobTuple")[:num_posts]
    
    for job in job_cards:
        title = job.find("a", class_="title").text.strip()
        company = job.find("a", class_="subTitle").text.strip()
        location = job.find("li", class_="location").text.strip()
        date = job.find(".job-post-date").text.strip() if job.find(".job-post-date") else "Not specified"
        link = job.find("a", class_="title")["href"]
        description = job.find("div", class_="job-description").text.strip() if job.find("div", class_="job-description") else "No description available"
        
        job_list.append({
            "title": title,
            "company": company,
            "location": location,
            "date": date,
            "link": link,
            "description": description
        })
    
    return job_list

def save_jobs_to_file(jobs):
    """Saves formatted WhatsApp job posts to a markdown file."""
    with open("jobs_output.md", "wb") as file:
        for job in jobs:
            whatsapp_post = format_for_whatsapp(job).encode("utf-8")
            file.write(whatsapp_post + b"\n\n---\n\n")
    print("Job listings saved to jobs_output.md")

if __name__ == "__main__":
    search_query = input("Enter job title/keywords: ")
    num_posts = int(input("Enter number of job postings to extract: "))
    location = input("Enter job location: ")
    
    jobs = scrape_naukri_jobs(search_query, num_posts, location)
    save_jobs_to_file(jobs)