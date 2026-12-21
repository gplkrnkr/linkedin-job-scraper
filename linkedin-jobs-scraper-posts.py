"""Find LinkedIn posts by individuals who are hiring or offering a referral and say how to reach them.

    python linkedin-jobs-scraper-posts.py --login
    python linkedin-jobs-scraper-posts.py                     # every search in job_parameters.csv
    python linkedin-jobs-scraper-posts.py --only kerala       # only the rows for Kerala
    python linkedin-jobs-scraper-posts.py "referral devops kochi"
"""
import argparse
import csv
import hashlib
import html
import json
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import WebDriverException

from post_filter import check_post

PROFILE = Path.home() / '.linkedin-jobs-scraper'
SEARCH_FILE = Path('job_parameters.csv')
JSON_FILE = Path('linkedin_job_posts.json')
HTML_FILE = Path('linkedin_job_posts.html')
PAGE_FILE = Path('linkedin_search_page.html')

POST = '[role="listitem"]'
POST_TEXT = '[data-testid="expandable-text-box"]'
AUTHOR_LINK = re.compile(r'/(?:in|company|school|showcase)/')
SIGNED_OUT = ('/login', '/authwall', '/uas/', '/signup', '/checkpoint')

# Results scroll inside the page's main panel, not the window
SCROLL_DOWN = """
const panel = document.querySelector('main#workspace');
const target = panel && panel.scrollHeight > panel.clientHeight ? panel : document.scrollingElement;
target.scrollTo(0, target.scrollHeight);
"""


def read_searches(only=None, path=SEARCH_FILE):
    """Turn each row of the CSV into a (search, number of posts) pair."""
    if not path.exists():
        sys.exit(f'{path} was not found. Run this from the project folder, or give a search in quotes.')
    searches = []
    with path.open(encoding='utf-8-sig', newline='') as file:
        for line, row in enumerate(csv.DictReader(file), 2):
            keywords, location = (row.get('keywords') or '').strip(), (row.get('location') or '').strip()
            number = (row.get('number') or '').strip()
            if not keywords or not number.isdigit() or int(number) == 0:
                print(f'Skipping line {line} of {path}: it needs keywords and a number above 0')
            elif not only or only.lower() in (keywords.lower(), location.lower()):
                searches.append((f'hiring {keywords} {location}'.strip(), int(number)))
    return searches


def search_url(query, period):
    return 'https://www.linkedin.com/search/results/content/?' + urlencode(
        {'keywords': query, 'datePosted': f'"past-{period}"', 'sortBy': '"date_posted"', 'origin': 'FACETED_SEARCH'})


def extract_posts(page_html):
    """Read every post on a search results page: author, text and link."""
    soup = BeautifulSoup(page_html, 'html.parser')
    for br in soup.find_all('br'):
        br.replace_with('\n')
    boxes = soup.select(POST)
    box_ids = {id(box) for box in boxes}
    posts = []
    for box in boxes:
        if any(id(parent) in box_ids for parent in box.parents):
            continue  # a reshared post inside another post
        body = box.select_one(POST_TEXT)
        if not body:
            continue
        for button in body.find_all('button'):
            button.decompose()  # "... more"; the full text is already in the page
        # "Jane reposted this" comes before the real author, so use the last profile link above the text
        links = [a for a in body.find_all_previous('a', href=AUTHOR_LINK) if any(parent is box for parent in a.parents)]
        author_url = urljoin('https://www.linkedin.com', links[0]['href']).split('?')[0] if links else ''
        names = [s for a in reversed(links) for s in a.stripped_strings
                 if urljoin('https://www.linkedin.com', a['href']).split('?')[0] == author_url]
        text = body.get_text('\n' if body.find('p') else '').strip()
        posts.append({
            'id': hashlib.sha1((author_url + text).encode()).hexdigest(),
            'author': names[0] if names else '',
            'author_url': author_url,
            # Results do not include a link to the post itself, so point to the author's posts
            'link': author_url.rstrip('/') + '/recent-activity/all/' if '/in/' in author_url else author_url,
            'text': text,
        })
    return posts


def open_browser(profile, headless):
    options = webdriver.ChromeOptions()
    options.add_argument(f'--user-data-dir={Path(profile).expanduser()}')
    options.add_argument('--window-size=1300,1000')
    if headless:
        options.add_argument('--headless=new')
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(40)
    return driver


def sign_in(profile, timeout=600):
    """Open LinkedIn's sign-in page and wait for the user to finish signing in."""
    driver = open_browser(profile, headless=False)
    try:
        driver.get('https://www.linkedin.com/login')
        print('Sign in to LinkedIn in the browser window. Waiting up to 10 minutes...')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if driver.get_cookie('li_at') and not is_signed_out(driver):
                print('Signed in. You can now run a search.')
                return
            time.sleep(1)
        sys.exit('Sign-in was not completed in time.')
    except WebDriverException:
        sys.exit('The browser window closed before sign-in finished. Run --login again and leave the window open.')
    finally:
        driver.quit()


def is_signed_out(driver):
    return any(part in driver.current_url for part in SIGNED_OUT)


def load_results(driver, url, scrolls, number=None):
    """Open a results page, scroll until it holds enough posts, and return its HTML."""
    driver.get(url)
    time.sleep(5)
    if is_signed_out(driver):
        sys.exit('LinkedIn wants you to sign in or pass a check. Run this script with --login first.')
    for _ in range(scrolls):
        if number and len(driver.find_elements('css selector', POST)) >= number:
            break
        driver.execute_script(SCROLL_DOWN)
        time.sleep(random.uniform(2, 4))  # stay gentle on LinkedIn
    return driver.page_source


def contact_line(post):
    parts = post['emails'] + post['phones']
    if post['message_on_linkedin']:
        parts.append(f"Message on LinkedIn: {post['author_url']}")
    return ' | '.join(parts)


def write_html(posts, path=HTML_FILE):
    cards = []
    for i, p in enumerate(posts):
        message = f"{p['text']}\n\n*Posted by:* {p['author']}\n*Contact:* {contact_line(p)}\n*Their posts:* {p['link']}"
        badge = '<span class="badge">Mentions a referral or their own team</span>' if p['mentions_referral'] else ''
        cards.append(f'<div class="card"><button onclick="copyPost({i}, this)">Copy</button>{badge}'
                     f'<pre id="post-{i}">{html.escape(message)}</pre></div>')
    path.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Hiring posts from individuals</title><style>
body {{ font-family: Arial, sans-serif; padding: 20px; background: #f7f9fc; }}
.card {{ background: white; border: 1px solid #ddd; padding: 16px; margin-bottom: 20px; border-radius: 8px; }}
.badge {{ background: #e3f4e6; padding: 4px 8px; border-radius: 4px; font-size: 12px; }}
button {{ float: right; }} pre {{ white-space: pre-wrap; overflow-wrap: anywhere; font-family: inherit; }}
</style><script>
function copyPost(i, button) {{
  navigator.clipboard.writeText(document.getElementById('post-' + i).innerText).then(() => button.innerText = 'Copied');
}}
</script></head><body><h1>Hiring posts from individuals ({len(posts)})</h1>
{''.join(cards)}
</body></html>""", encoding='utf-8')


def save_matches(page, number, saved, seen, reasons):
    """Add the wanted posts on one results page to the saved ones and write both files."""
    found = extract_posts(page)
    if not found:
        PAGE_FILE.write_text(page, encoding='utf-8')
        print(f'  No posts could be read. The page was saved to {PAGE_FILE} so it can be checked.')
    before = len(saved)
    for post in found[:number]:
        if post['id'] in seen:
            continue
        seen.add(post['id'])
        details, reason = check_post(post['text'], post['author_url'])
        if details:
            saved[post['id']] = {**post, **details}
        else:
            reasons[reason] += 1
    posts = sorted(saved.values(), key=lambda p: not p['mentions_referral'])
    JSON_FILE.write_text(json.dumps(posts, indent=2, ensure_ascii=False), encoding='utf-8')
    write_html(posts)
    print(f'  {len(found[:number])} posts read, {len(saved) - before} new matches')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('queries', nargs='*', help=f'searches in quotes, instead of the ones in {SEARCH_FILE}')
    parser.add_argument('--login', action='store_true', help='sign in to LinkedIn, needed once before searching')
    parser.add_argument('--only', help=f'use only the rows of {SEARCH_FILE} with this keyword or location')
    parser.add_argument('--period', choices=['24h', 'week', 'month'], default='week')
    parser.add_argument('--scrolls', type=int, default=5, help='most times to scroll each search (default 5)')
    parser.add_argument('--profile', default=PROFILE, help='Chrome profile that is signed in to LinkedIn')
    parser.add_argument('--headless', action='store_true', help='hide the browser window')
    parser.add_argument('--from-html', type=Path, help='read a saved results page instead of opening LinkedIn')
    args = parser.parse_args()

    if args.login:
        return sign_in(args.profile)

    saved = {p['id']: p for p in json.loads(JSON_FILE.read_text(encoding='utf-8'))} if JSON_FILE.exists() else {}
    seen, reasons = set(), Counter()
    if args.from_html:
        save_matches(args.from_html.read_text(encoding='utf-8'), None, saved, seen, reasons)
    else:
        searches = [(query, None) for query in args.queries] or read_searches(args.only)
        if not searches:
            sys.exit(f'No searches to run. Check {SEARCH_FILE} and --only.')
        driver = open_browser(args.profile, args.headless)
        try:
            for i, (query, number) in enumerate(searches, 1):
                if i > 1:
                    time.sleep(random.uniform(4, 8))
                print(f'[{i}/{len(searches)}] {query}')
                try:
                    page = load_results(driver, search_url(query, args.period), args.scrolls, number)
                except WebDriverException as e:
                    print(f'  Skipped, the page did not load: {e.msg}')
                    continue
                save_matches(page, number, saved, seen, reasons)
        finally:
            driver.quit()

    print(f'Done. {len(saved)} posts saved in {HTML_FILE}')
    for reason, count in reasons.most_common():
        print(f'  skipped {count}: {reason}')


if __name__ == '__main__':
    main()
