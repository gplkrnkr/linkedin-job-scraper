# LinkedIn Referral Post Finder

Finds LinkedIn posts where a person, not a company page, is hiring or offering a referral at their own company or through someone they know.

A post is kept only if it:

- was posted by an individual's profile
- is about hiring or a referral, and not from someone looking for a job
- includes an email address, a phone number, or an invitation to message them on LinkedIn

Posts that mention a referral, the author's own team or company, or a friend or relative are marked and listed first.

## Setup

You need Python 3.10 or later and Google Chrome.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then sign in to LinkedIn once. This opens a separate Chrome profile that the post search reuses. Tick **Keep me logged in**.

```bash
python -m linkedin_jobs_scraper.login --user-data-dir ~/.linkedin-jobs-scraper
```

The profile folder, and the cookie values the command prints, give access to your LinkedIn account. Never share or commit them.

## Find posts

```bash
python linkedin-jobs-scraper-posts.py "hiring python developer kochi" "referral devops kerala"
```

Results are added to `linkedin_job_posts.json` and shown in `linkedin_job_posts.html`, which has a **Copy** button for pasting each post into WhatsApp. Posts already saved are not added twice.

| Option | What it does |
| --- | --- |
| `--period 24h`, `week` or `month` | How recent posts must be. Default: `week`. |
| `--scrolls 5` | How far to scroll each search. More scrolls load more posts. |
| `--headless` | Hides the browser window. |
| `--from-html FILE` | Reads a saved results page instead of opening LinkedIn. |

**If no posts can be read,** LinkedIn's page layout probably differs from what the script expects. The page is saved to `linkedin_search_page.html`; use it to update `POST` and `POST_TEXT` at the top of the script. The post search has been tested on a mock page, not yet on the live site.

### Changing what counts as a match

The rules are in `post_filter.py`. After changing them, run:

```bash
python -m unittest test_post_filter
```

Phone matching covers Indian mobile numbers and international numbers that start with `+`. It does not find Indian landlines.

## Job listings (older workflow)

These scripts search LinkedIn's Jobs section, which is mostly company listings, so they rarely find referral posts. They read the login from environment variables, using the values printed by the sign-in command above:

```bash
export LI_RM_COOKIE='<li_rm value>'
export LI_BCOOKIE='<bcookie value>'    # keep any double quotes inside the value
```

**1. Choose your searches** in `job_parameters.csv`. `number` is the maximum number of jobs for that search.

```csv
keywords,location,number
developer,kerala,60
data science,karnataka,60
```

The current file has 102 searches of up to 60 jobs each, so try a few rows first.

**2. Scrape.** This fetches jobs from the past week and adds them to the end of `jobs_output.md`.

```bash
python linkedin-jobs-scraper-jobs.py
```

**3. Remove old posts (optional).** This asks for a cutoff date, then rewrites `jobs_output.md`. Posts without a date are removed too.

```bash
python delete_older_posts_by_date.py
```

**4. Build the WhatsApp page.**

```bash
python contact_details_finder.py    # writes jobs_output.html
python process_jobs.py              # writes whatsapp_jobs.html
```

Open `whatsapp_jobs.html` in a browser and use the **Copy** button on each job. Both HTML files are overwritten on every run.

## Other scripts

| Script | What it does |
| --- | --- |
| `linkedin-jobs-scraper.py` | Original job listing search. Prompts for one search and prints the results. |
| `linkedin-jobs-scraper-jobs-with-referral.py` | Prompts for one job listing search and tries to add who posted each job. Uses `LinkedInJobPosterExtractor.py`. |
| `jobs-summarizer.py` | Prints the jobs in `jobs_output.md` grouped by location, industry or experience. Needs `python -m spacy download en_core_web_sm`. It has only one industry defined, so every job is labelled "Technology". |
| `LinkedInPostSearcher.py` | Helper for finding who shared a job. Not used by any script. |
| `linkedin-jobs-scraper-posts.old.py` | The earlier post search, kept for reference. It does not work, and its packages are not in `requirements.txt`. |

## Before you run it

- LinkedIn's terms restrict automated scraping, and heavy use can get an account limited. Keep searches small.
- Results contain people's names and contact details, so take care where you share them.
- The older job listing scripts send job links to TinyURL to be shortened.
