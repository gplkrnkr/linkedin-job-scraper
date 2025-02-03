import logging
from linkedin_jobs_scraper import LinkedinScraper
from linkedin_jobs_scraper.events import Events, EventData, EventMetrics
from linkedin_jobs_scraper.query import Query, QueryOptions, QueryFilters
from linkedin_jobs_scraper.filters import RelevanceFilters, TimeFilters, TypeFilters, ExperienceLevelFilters, \
    OnSiteOrRemoteFilters, SalaryBaseFilters

# Change root logger level (default is WARN)
logging.basicConfig(level=logging.INFO)

def format_for_whatsapp(data):
    """
    Convert job data into a WhatsApp-friendly post format.
    
    :param data: EventData object containing job details.
    :return: Formatted WhatsApp message string.
    """
    return f"""
📢 *New Job Opportunity!*

🚀 *Role:* {data.title}

🏢 *Company:* {data.company}

📍 *Location:* {data.location or 'Not specified'}

📅 *Posted:* {data.date_text or 'Recently'}

💼 *Experience Level:* {', '.join(data.insights) if data.insights else 'Not specified'}

🔗 *Apply Here:* {data.link}

📩 *Share with your network!* 🔄
    """.strip()


# Example usage with the event data
def on_data(data):
    whatsapp_post = format_for_whatsapp(data)
    print(whatsapp_post)  # Print or send via WhatsApp API

# Fired once for each successfully processed job
#def on_data(data: EventData):
#    print('[ON_DATA]', data.title, data.company, data.company_link, data.date, data.date_text, data.link, data.insights,
#          len(data.description))


# Fired once for each page (25 jobs)
def on_metrics(metrics: EventMetrics):
    print('[ON_METRICS]', str(metrics))


def on_error(error):
    print('[ON_ERROR]', error)


def on_end():
    print('[ON_END]')


scraper = LinkedinScraper(
    chrome_executable_path=None,  # Custom Chrome executable path (e.g. /foo/bar/bin/chromedriver)
    chrome_binary_location=None,  # Custom path to Chrome/Chromium binary (e.g. /foo/bar/chrome-mac/Chromium.app/Contents/MacOS/Chromium)
    chrome_options=None,  # Custom Chrome options here
    headless=True,  # Overrides headless mode only if chrome_options is None
    max_workers=1,  # How many threads will be spawned to run queries concurrently (one Chrome driver for each thread)
    slow_mo=0.5,  # Slow down the scraper to avoid 'Too many requests 429' errors (in seconds)
    page_load_timeout=40  # Page load timeout (in seconds)    
)

# Add event listeners
scraper.on(Events.DATA, on_data)
scraper.on(Events.ERROR, on_error)
scraper.on(Events.END, on_end)

queries = [
    #Query(
    #    options=QueryOptions(
    #        limit=int(input("Enter number of job postings to display: "))  # Limit the number of jobs to scrape.            
    #    )
    #),
    Query(
        query=input("Enter job title/keywords: "),
        options=QueryOptions(
            locations=input("Enter job location: "),
            apply_link=True,  # Try to extract apply link (easy applies are skipped). If set to True, scraping is slower because an additional page must be navigated. Default to False.
            skip_promoted_jobs=False,  # Skip promoted jobs. Default to False.
            page_offset=0,  # How many pages to skip
            limit=int(input("Enter number of job postings to display: ")),  # Limit the number of jobs to scrape.
            filters=QueryFilters(
                #company_jobs_url='https://www.linkedin.com/jobs/search/?f_C=1441%2C17876832%2C791962%2C2374003%2C18950635%2C16140%2C10440912&geoId=92000000',  # Filter by companies.                
                relevance=RelevanceFilters.RELEVANT,
                time=TimeFilters.WEEK,
                type=[TypeFilters.CONTRACT, TypeFilters.FULL_TIME, TypeFilters.INTERNSHIP, TypeFilters.OTHER, TypeFilters.PART_TIME],
                on_site_or_remote=[OnSiteOrRemoteFilters.REMOTE, OnSiteOrRemoteFilters.ON_SITE, OnSiteOrRemoteFilters.HYBRID],
                experience=[ExperienceLevelFilters.ENTRY_LEVEL, ExperienceLevelFilters.MID_SENIOR, ExperienceLevelFilters.INTERNSHIP, ExperienceLevelFilters.DIRECTOR]
            )
        )
    ),
]

print(queries)
scraper.run(queries)
