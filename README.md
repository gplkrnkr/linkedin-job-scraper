# LinkedIn Referral Post Finder

Finds LinkedIn posts where a person, not a company page, is hiring or offering a referral at their own company or through someone they know.

A post is kept only if it:

- was posted by an individual's profile
- is about hiring or a referral, and not from someone looking for a job
- includes an email address, a phone number, or an invitation to message them on LinkedIn
- does not ask for a date of birth along with a resume, which can be a sign of a scam

Posts that mention a referral, the author's own team or company, or a friend or relative are marked and listed first.

## Setup

You need Python 3.10 or later and Google Chrome.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then sign in to LinkedIn once. This opens a separate Chrome profile, saved in `~/.linkedin-jobs-scraper`, that later searches reuse. Tick **Keep me logged in** if LinkedIn offers it.

```bash
python linkedin-jobs-scraper-posts.py --login
```

That folder gives access to your LinkedIn account, so never share it.

## Find posts

**1. Choose what to search for** in `job_parameters.csv`. Each row is one search: `developer,kerala,60` searches for "hiring developer kerala" and reads up to 60 posts.

```csv
keywords,location,number
developer,kerala,60
data science,karnataka,60
```

**2. Run the searches.** The file has 102 rows, so start with one keyword or location rather than all of them:

```bash
python linkedin-jobs-scraper-posts.py --only kerala    # rows with this exact keyword or location
python linkedin-jobs-scraper-posts.py                  # every row
```

To try a search that isn't in the file, put it in quotes:

```bash
python linkedin-jobs-scraper-posts.py "referral devops kochi"
```

Results are added to `linkedin_job_posts.json` and shown in `linkedin_job_posts.html`, which has a **Copy** button for pasting each post into WhatsApp. LinkedIn's results don't include a link to each post, so each one links to the author's recent posts instead. Posts already saved are not added twice, and results are saved after every search.

| Option | What it does |
| --- | --- |
| `--period 24h`, `week` or `month` | How recent posts must be. Default: `week`. |
| `--scrolls 5` | The most times to scroll each search. Raise it if searches stop before reaching their `number`. |
| `--headless` | Hides the browser window. |
| `--from-html FILE` | Reads a saved results page instead of opening LinkedIn. |

**If no posts can be read,** LinkedIn's page layout probably differs from what the script expects. The page is saved to `linkedin_search_page.html`; use it to update `POST` and `POST_TEXT` at the top of the script. LinkedIn's layout was last checked on 22 December 2026.

### Changing what counts as a match

The rules are in `post_filter.py`. After changing them, run:

```bash
python -m unittest test_post_filter
```

Phone matching covers Indian mobile numbers and international numbers that start with `+`. It does not find Indian landlines.

## Before you run it

- LinkedIn's terms restrict automated scraping, and heavy use can get an account limited. Keep searches small.
- Results contain people's names and contact details, so take care where you share them.
