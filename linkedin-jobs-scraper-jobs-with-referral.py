import logging
import requests
from linkedin_jobs_scraper import LinkedinScraper
from linkedin_jobs_scraper.events import Events, EventData, EventMetrics
from linkedin_jobs_scraper.query import Query, QueryOptions, QueryFilters
from linkedin_jobs_scraper.filters import RelevanceFilters, TimeFilters, TypeFilters, ExperienceLevelFilters, \
    OnSiteOrRemoteFilters
from datetime import datetime
import textwrap
from LinkedInJobPosterExtractor import LinkedInJobPosterExtractor  # Import the new class

# Configure logging
logging.basicConfig(level=logging.INFO)

# Shorten URL using TinyURL API
def shorten_url(url):
    try:
        response = requests.get(f"https://tinyurl.com/api-create.php?url={url}")
        if response.status_code == 200:
            return response.text
    except Exception as e:
        print(f"Error shortening URL: {e}")
    return url

# Format job details into WhatsApp-friendly post
def format_for_whatsapp(data, poster=None):
    formatted_date = datetime.strptime(data.date, "%Y-%m-%d").strftime("%m/%d/%Y") if data.date else "Recently"
    formatted_description = "\n".join(textwrap.wrap(data.description, width=80)) if data.description else "Not specified"
    poster_text = f"*Posted by:* {poster}" if poster else "*Posted by:* Not found"
    
    return f"""
*Role:* {data.title}
*Company:* {data.company}
*Location:* {data.place or 'Not specified'}
*Posted:* {formatted_date}
*Job Description:* {formatted_description}
*Apply Here:* {shorten_url(data.link)}
{poster_text}
    """.strip()

# Event handlers
def on_data(data, poster_extractor):
    # Use LinkedInJobPosterExtractor to find the job poster
    poster = poster_extractor.get_job_poster(data.link)
    whatsapp_post = format_for_whatsapp(data, poster)
    
    with open("jobs_output.md", "a", encoding="utf-8") as file:
        file.write(whatsapp_post + "\n\n---\n\n")
    
    print("Job saved to file: jobs_output.md")

def on_metrics(metrics):
    print('[ON_METRICS]', str(metrics))

def on_error(error):
    print('[ON_ERROR]', error)

def on_end():
    print('[ON_END]')

# Function to get user input
def get_user_inputs():
    job_title = input("Enter job title/keywords: ")
    job_location = input("Enter job location: ")
    while True:
        try:
            job_limit = int(input("Enter number of job postings to display: "))
            if job_limit > 0:
                break
            else:
                print("Please enter a positive number.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")
    return job_title, job_location, job_limit

# Initialize scraper
scraper = LinkedinScraper(headless=True, max_workers=1, slow_mo=0.5, page_load_timeout=40)

# Initialize job poster extractor
poster_extractor = LinkedInJobPosterExtractor(headless=True, slow_mo=0.5, page_load_timeout=40)

# Add event listeners with poster_extractor passed to on_data
scraper.on(Events.DATA, lambda data: on_data(data, poster_extractor))
scraper.on(Events.ERROR, on_error)
scraper.on(Events.END, on_end)

# Get user inputs
job_title, job_location, job_limit = get_user_inputs()

# Define query
queries = [
    Query(
        query=job_title,
        options=QueryOptions(
            locations=[job_location],
            apply_link=True,
            skip_promoted_jobs=False,
            page_offset=0,
            limit=job_limit,
            filters=QueryFilters(
                relevance=RelevanceFilters.RELEVANT,
                time=TimeFilters.WEEK,
                type=[TypeFilters.CONTRACT, TypeFilters.FULL_TIME, TypeFilters.INTERNSHIP, TypeFilters.PART_TIME, TypeFilters.OTHER],
                on_site_or_remote=[OnSiteOrRemoteFilters.REMOTE, OnSiteOrRemoteFilters.ON_SITE, OnSiteOrRemoteFilters.HYBRID],
                experience=[ExperienceLevelFilters.ENTRY_LEVEL, ExperienceLevelFilters.MID_SENIOR, ExperienceLevelFilters.INTERNSHIP, ExperienceLevelFilters.DIRECTOR]
            )
        )
    ),
]

# Run scraper with error handling
try:
    scraper.run(queries)
except Exception as e:
    print(f"❌ Error running scraper: {e}")
finally:
    # Clean up poster extractor
    poster_extractor.close()