from bs4 import BeautifulSoup
import requests

# URL of the job listings page
url = "https://www.naukri.com/principal-architect-jobs?experience=8"

# Send a GET request to the URL
response = requests.get(url)
soup = BeautifulSoup(response.text, "html.parser")

# Find all job cards
job_cards = soup.find_all("article", class_="jobTuple bgWhite br4 mb-8")

# Iterate through each job card and extract details
for job in job_cards:
    # Extract job title
    title_tag = job.find("a", class_="title fw500 ellipsis")
    title = title_tag.text.strip() if title_tag else "N/A"

    # Extract company name
    company_tag = job.find("a", class_="subTitle ellipsis fleft")
    company = company_tag.text.strip() if company_tag else "N/A"

    # Extract location
    location_tag = job.find("li", class_="fleft grey-text br2 placeHolderLi location")
    location = location_tag.text.strip() if location_tag else "N/A"

    print(f"Job Title: {title}")
    print(f"Company: {company}")
    print(f"Location: {location}")
    print("-" * 40)
