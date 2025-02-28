import logging
import requests
from linkedin_jobs_scraper import LinkedinScraper
from linkedin_jobs_scraper.events import Events, EventData, EventMetrics
from linkedin_jobs_scraper.query import Query, QueryOptions, QueryFilters
from linkedin_jobs_scraper.filters import RelevanceFilters, TimeFilters, TypeFilters, ExperienceLevelFilters, \
    OnSiteOrRemoteFilters
from datetime import datetime
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.text_rank import TextRankSummarizer
from transformers import T5ForConditionalGeneration, T5Tokenizer

#nltk.download("punkt")
#nltk.download("punkt_tab")

# Load T5 model and tokenizer
model_name = "t5-base"  # You can use "t5-base" for better quality
tokenizer = T5Tokenizer.from_pretrained(model_name)
model = T5ForConditionalGeneration.from_pretrained(model_name)

def reduce_text(text, max_length=100):
    input_text = "summarize: " + text
    inputs = tokenizer.encode(input_text, return_tensors="pt", max_length=512, truncation=True)
    
    summary_ids = model.generate(inputs, max_length=max_length, min_length=30, length_penalty=2.0, num_beams=4, early_stopping=True)
    
    summary = tokenizer.decode(summary_ids[0], skip_special_tokens=True)
    return summary

def summarize_text(text, sentences_count=5):
    # Summarizes job description using TextRank
    parser = PlaintextParser.from_string(text, Tokenizer("english"))
    summarizer = TextRankSummarizer()
    summary = summarizer(parser.document, sentences_count)
    return " ".join(str(sentence) for sentence in summary)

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

# Convert job data into a Markdown-friendly post format
def format_for_markdown(data):
    """
    Convert job data into a Markdown-friendly post format.
    
    :param data: EventData object containing job details.
    :return: Formatted Markdown string.
    """
    return f"""
## 📢 New Job Opportunity!  

### 🚀 Role: **{data.title}**  
🏢 **Company:** {data.company}  
📍 **Location:** {data.location or 'Not specified'}  
📅 **Posted:** {data.date_text or 'Recently'}  
💼 **Experience Level:** {', '.join(data.insights) if data.insights else 'Not specified'}  

🔗 **[Apply Here]({shorten_url(data.link)})**  

📩 *Share with your network!* 🔄  
    """.strip()

# Format job details into WhatsApp-friendly post
def format_for_whatsapp(data):
    # Convert date to MM/DD/YYYY format
    formatted_date = datetime.strptime(data.date, "%Y-%m-%d").strftime("%m/%d/%Y") if data.date else "Recently"

    # Format job description into readable paragraphs
    #formatted_description = "\n".join(textwrap.wrap(data.description, width=80)) if data.description else "Not specified"
    formatted_description = reduce_text(data.description)

    return f"""
📢 *New Job Opportunity!*

🚀 *Role:* {data.title}

🏢 *Company:* {data.company}

📍 *Location:* {data.place or 'Not specified'}

📅 *Posted:* {summarize_text(formatted_date)}

🧐 *Insights:* {data.insights or 'Not specified'}

💪🏼 *Skills:* {data.skills or 'Not specified'}

💼 *Job Description:* 
{formatted_description}

🔗 *Apply Here:* {shorten_url(data.link)}

📩 *Share with your network!* 🔄
    """.strip()

# Event handlers
def on_data(data):
    whatsapp_post = format_for_whatsapp(data)
    #print(whatsapp_post)  # Print or send via WhatsApp API

    #job_post = format_for_markdown(data)
    # Append to a local file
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

# Add event listeners
scraper.on(Events.DATA, on_data)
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
                time=TimeFilters.DAY,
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