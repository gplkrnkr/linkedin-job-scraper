import logging
import requests
import csv
from linkedin_jobs_scraper import LinkedinScraper
from linkedin_jobs_scraper.events import Events, EventData, EventMetrics
from linkedin_jobs_scraper.query import Query, QueryOptions, QueryFilters
from linkedin_jobs_scraper.filters import RelevanceFilters, TimeFilters, TypeFilters, ExperienceLevelFilters, OnSiteOrRemoteFilters
from datetime import datetime
import textwrap
import ollama
    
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
    return url  # Return original URL if shortening fails

# Format the job details using ollama

def format_job_listing(data):
    content = data
    gen_prompt = f'Generate a job posting for a [Job Title] role at [Company Name], located in [Location]. Include key responsibilities, required skills, and qualifications. Specify the job type (full-time, part-time, remote) and preferred experience level. Use a tone that reflects the company culture and is appealing to potential candidates. Use emojis as appropriate.'
    return ollama.generate(model='gemma3:1b', prompt = gen_prompt)['response']

# Format job details into WhatsApp-friendly post
def format_for_whatsapp(data):
    formatted_date = datetime.strptime(data.date, "%Y-%m-%d").strftime("%m/%d/%Y") if data.date else "Recently"
    formatted_description = "\n".join(textwrap.wrap(data.description, width=80)) if data.description else "Not specified"

    return f"""
*Role:* {data.title}
*Company:* {data.company}
*Location:* {data.place or 'Not specified'}
*Posted:* {formatted_date}
*Job Description:* {formatted_description}
*Apply Here:* {shorten_url(data.link)}
    """.strip()

# Event handlers
def on_data(data):
    whatsapp_post = format_for_whatsapp(data)
    #whatsapp_post = format_job_listing(data)                       
    
    with open("jobs_output.md", "a", encoding="utf-8") as file:
        file.write(whatsapp_post + "\n\n---\n\n")
    print("Job saved to file: jobs_output.md")

def on_metrics(metrics):
    print('[ON_METRICS]', str(metrics))

def on_error(error):
    print('[ON_ERROR]', error)

def on_end():
    print('[ON_END]')

# Function to read parameters from CSV
def get_parameters_from_csv(filename="job_parameters.csv"):
    parameters = []
    try:
        with open(filename, mode='r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                try:
                    keyword = row['keywords'].strip()
                    location = row['location'].strip()
                    number = int(row['number'])
                    if number > 0:
                        parameters.append((keyword, location, number))
                    else:
                        print(f"⚠️ Skipping invalid number in row: {row}")
                except Exception as e:
                    print(f"⚠️ Error reading row {row}: {e}")
    except FileNotFoundError:
        print(f"❌ File '{filename}' not found.")
    return parameters

# Initialize scraper
scraper = LinkedinScraper(headless=True, max_workers=1, slow_mo=0.5, page_load_timeout=40)

# Add event listeners
scraper.on(Events.DATA, on_data)
scraper.on(Events.ERROR, on_error)
scraper.on(Events.END, on_end)

# Read parameters
search_parameters = get_parameters_from_csv()

if not search_parameters:
    print("❌ No valid search parameters found. Exiting.")
    exit()

# Build query list
queries = []
for job_title, job_location, job_limit in search_parameters:
    queries.append(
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
                    type=[
                        TypeFilters.CONTRACT,
                        TypeFilters.FULL_TIME,
                        TypeFilters.INTERNSHIP,
                        TypeFilters.PART_TIME,
                        TypeFilters.OTHER,
                    ],
                    on_site_or_remote=[
                        OnSiteOrRemoteFilters.REMOTE,
                        OnSiteOrRemoteFilters.ON_SITE,
                        OnSiteOrRemoteFilters.HYBRID,
                    ],
                    experience=[
                        ExperienceLevelFilters.ENTRY_LEVEL,
                        ExperienceLevelFilters.MID_SENIOR,
                        ExperienceLevelFilters.INTERNSHIP,
                        ExperienceLevelFilters.DIRECTOR,
                    ],
                ),
            ),
        )
    )

# Run scraper
try:
    scraper.run(queries)
except Exception as e:
    print(f"❌ Error running scraper: {e}")
