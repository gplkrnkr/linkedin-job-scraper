import streamlit as st
import logging
from  linkedin_jobs_scraper import LinkedinScraper
from linkedin_jobs_scraper.query import Query, QueryOptions, QueryFilters
from linkedin_jobs_scraper.events import Events
from linkedin_jobs_scraper.filters import RelevanceFilters, TimeFilters, TypeFilters, ExperienceLevelFilters, OnSiteOrRemoteFilters

# Logging
logging.basicConfig(level=logging.INFO)

# Function to format job data in Markdown
def format_for_markdown(data):
    return f"""
## 📢 New Job Opportunity!
**🚀 Role:** {data.title}  
**🏢 Company:** {data.company}  
**📍 Location:** {data.location or 'Not specified'}  
**📅 Posted:** {data.date_text or 'Recently'}  
**🔗 [Apply Here]({data.link})**  
---
    """

# Function to handle job data
def on_data(data):
    job_post = format_for_markdown(data)
    st.markdown(job_post)

def on_error(error):
    st.error(f"Error: {error}")

def on_end():
    st.success("✅ Job search completed!")

# Streamlit UI
st.title("LinkedIn Job Scraper")
job_title = st.text_input("Enter job title/keywords:")
job_location = st.text_input("Enter job location:")
job_limit = st.number_input("Number of jobs to scrape", min_value=1, max_value=50, value=10)
start_scraping = st.button("Start Scraping")

if start_scraping and job_title:
    # Setup scraper
    scraper = LinkedinScraper(headless=True)
    scraper.on(Events.DATA, on_data)
    scraper.on(Events.ERROR, on_error)
    scraper.on(Events.END, on_end)

    # Query
    query = Query(
        query=job_title,
        options=QueryOptions(
            locations=[job_location] if job_location else None,
            limit=job_limit,
            filters=QueryFilters(relevance=RelevanceFilters.RELEVANT, time=TimeFilters.WEEK)
        )
    )

    # Run scraper
    scraper.run([query])