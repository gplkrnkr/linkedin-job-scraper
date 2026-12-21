"""Find LinkedIn posts by individuals who are hiring or offering a referral and say how to reach them.

    python linkedin-jobs-scraper-posts.py --login
    python linkedin-jobs-scraper-posts.py                     # every search in job_parameters.csv
    python linkedin-jobs-scraper-posts.py --only kerala       # only the rows for Kerala
    python linkedin-jobs-scraper-posts.py "referral devops kochi"
"""
import argparse
import csv
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.driver_finder import DriverFinder

from post_filter import check_post, check_remote
from whatsapp_page import describe, write_page

PROFILE = Path.home() / '.linkedin-jobs-scraper'
SEARCH_FILE = Path('job_parameters.csv')
JSON_FILE = Path('linkedin_job_posts.json')
HTML_FILE = Path('linkedin_job_posts.html')
PAGE_FILE = Path('linkedin_search_page.html')

POST = '[role="listitem"]'
POST_TEXT = '[data-testid="expandable-text-box"]'
AUTHOR_LINK = re.compile(r'/(?:in|company|school|showcase)/')
NO_RESULTS = 'No results found'
AGE = re.compile(r'^(\d+)(mo|yr|[mhdw])\b')
HOURS = {'m': 1 / 60, 'h': 1, 'd': 24, 'w': 168, 'mo': 720, 'yr': 8760}
PERIOD_HOURS = {'24h': 24, 'week': 168, 'month': 744}
LOGIN_URL = 'https://www.linkedin.com/login'
SIGNED_OUT = ('/login', '/authwall', '/uas/', '/signup', '/checkpoint')

# Results scroll inside the page's main panel, not the window. LinkedIn either loads
# more posts by itself or shows a "Load more" button. Returns whether it was clicked.
SCROLL_DOWN = """
const panel = document.querySelector('main#workspace');
const target = panel && panel.scrollHeight > panel.clientHeight ? panel : document.scrollingElement;
target.scrollTo(0, target.scrollHeight);
const more = [...document.querySelectorAll('main button')].find(b => b.innerText.trim() === 'Load more' && !b.disabled);
if (more) more.click();
return Boolean(more);
"""


def read_searches(only=None, path=SEARCH_FILE):
    """Turn each row of the CSV into a (search, number of posts, location) group."""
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
                searches.append((f'hiring {keywords} {location}'.strip(), int(number), location))
    return searches


def search_url(query, period):
    return 'https://www.linkedin.com/search/results/content/?' + urlencode(
        {'keywords': query, 'datePosted': f'"past-{period}"', 'sortBy': '"date_posted"', 'origin': 'FACETED_SEARCH'})


def extract_posts(page_html):
    """Read every post on a search results page: author, text, age and link."""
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
        ages = [m for s in box.stripped_strings if (m := AGE.match(s)) and s not in body.stripped_strings]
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
            # LinkedIn shows ages like "5h" or "1d"
            'age_hours': int(ages[0].group(1)) * HOURS[ages[0].group(2)] if ages else 0,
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


def sign_in(profile):
    """Let the user sign in with an ordinary Chrome window, then check that it worked."""
    # Google refuses sign-in in a browser controlled by a script, so Selenium is not used for this window
    chrome = DriverFinder(webdriver.ChromeService(), webdriver.ChromeOptions()).get_browser_path()
    print('Sign in to LinkedIn in the Chrome window. When you see your feed, close the window (on a Mac, quit Chrome).')
    subprocess.run([
        chrome, f'--user-data-dir={Path(profile).expanduser()}',
        '--password-store=basic', '--use-mock-keychain',  # Selenium's settings, so that it can read the sign-in later
        '--no-first-run', '--no-default-browser-check', '--disable-background-mode', LOGIN_URL,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        driver = open_browser(profile, headless=True)
    except WebDriverException:
        sys.exit('The sign-in could not be checked. Close every Chrome window opened by this script, then run --login again.')
    try:
        # Reads the saved cookies without opening LinkedIn
        cookies = driver.execute_cdp_cmd('Storage.getCookies', {})['cookies']
    finally:
        driver.quit()
    if not any(c['name'] == 'li_at' and c['domain'].endswith('linkedin.com') for c in cookies):
        sys.exit('You are not signed in yet. Run --login again, and close the window only after you see your feed.')
    print('Signed in. You can now run a search.')


def is_signed_out(driver):
    return any(part in driver.current_url for part in SIGNED_OUT)


def load_results(driver, url, scrolls, number=None):
    """Open a results page, scroll until it holds enough posts, and return its HTML."""
    driver.get(url)
    deadline = time.monotonic() + 20
    while True:
        time.sleep(1)
        if is_signed_out(driver):
            sys.exit('LinkedIn wants you to sign in or pass a check. Run this script with --login first.')
        if driver.find_elements('css selector', POST_TEXT):
            break
        if NO_RESULTS in driver.page_source or time.monotonic() > deadline:
            return driver.page_source
    count = unchanged = 0
    for _ in range(scrolls):
        previous, count = count, len(driver.find_elements('css selector', POST_TEXT))
        unchanged = unchanged + 1 if count == previous else 0
        if (number and count >= number) or unchanged == 3:  # enough posts, or no more to load
            break
        driver.execute_script(SCROLL_DOWN)
        time.sleep(random.uniform(2, 4))  # stay gentle on LinkedIn
    return driver.page_source


def save_matches(page, number, saved, seen, reasons, now, hours, location=''):
    """Add the wanted posts on one results page to the saved ones and write both files."""
    found = extract_posts(page)
    if not found and NO_RESULTS in page:
        print('  LinkedIn has no posts for this search')
    elif not found:
        PAGE_FILE.write_text(page, encoding='utf-8')
        print(f'  No posts could be read. The page was saved to {PAGE_FILE} so it can be checked.')
    before = len(saved)
    for post in found[:number]:
        if post['id'] in seen:
            continue
        seen.add(post['id'])
        age = post.pop('age_hours')
        if age > hours:
            reasons['older than the chosen period'] += 1
            continue
        details, reason = check_post(post['text'], post['author_url'])
        if details and location.lower().startswith('remote'):
            reason = check_remote(post['text'], describe(post)['location'])
            details = None if reason else details
        if details:
            place = saved.get(post['id'], {}).get('search_location', location)
            saved[post['id']] = {**post, **details, 'search_location': place,
                                 'posted_at': (now - timedelta(hours=age)).isoformat(timespec='seconds')}
        else:
            reasons[reason] += 1
    posts = sorted(saved.values(), key=lambda p: not p['mentions_referral'])
    JSON_FILE.write_text(json.dumps(posts, indent=2, ensure_ascii=False), encoding='utf-8')
    write_page(posts, HTML_FILE, now)
    print(f'  {len(found[:number])} posts read, {len(saved) - before} new matches')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('queries', nargs='*', help=f'searches in quotes, instead of the ones in {SEARCH_FILE}')
    parser.add_argument('--login', action='store_true', help='sign in to LinkedIn, needed once before searching')
    parser.add_argument('--only', help=f'use only the rows of {SEARCH_FILE} with this keyword or location')
    parser.add_argument('--period', choices=['24h', 'week', 'month'], default='24h',
                        help='how recent posts must be (default 24h)')
    parser.add_argument('--scrolls', type=int, default=25, help='most times to scroll each search (default 25)')
    parser.add_argument('--profile', default=PROFILE, help='Chrome profile that is signed in to LinkedIn')
    parser.add_argument('--headless', action='store_true', help='hide the browser window')
    parser.add_argument('--from-html', type=Path, help='read a saved results page instead of opening LinkedIn')
    args = parser.parse_args()

    if args.login:
        return sign_in(args.profile)

    now, hours = datetime.now(), PERIOD_HOURS[args.period]
    saved = json.loads(JSON_FILE.read_text(encoding='utf-8')) if JSON_FILE.exists() else []
    oldest = (now - timedelta(hours=hours)).isoformat(timespec='seconds')
    # Drop posts that are now too old, or that the current rules no longer accept
    saved = {p['id']: p for p in saved if p.get('posted_at', '') >= oldest and check_post(p['text'], p['author_url'])[0]}
    seen, reasons = set(), Counter()
    if args.from_html:
        save_matches(args.from_html.read_text(encoding='utf-8'), None, saved, seen, reasons, now, hours)
    else:
        searches = [(query, None, '') for query in args.queries] or read_searches(args.only)
        if not searches:
            sys.exit(f'No searches to run. Check {SEARCH_FILE} and --only.')
        driver = open_browser(args.profile, args.headless)
        try:
            for i, (query, number, location) in enumerate(searches, 1):
                if i > 1:
                    time.sleep(random.uniform(4, 8))
                print(f'[{i}/{len(searches)}] {query}')
                try:
                    page = load_results(driver, search_url(query, args.period), args.scrolls, number)
                except WebDriverException as e:
                    print(f'  Skipped, the page did not load: {e.msg}')
                    continue
                save_matches(page, number, saved, seen, reasons, now, hours, location)
        finally:
            driver.quit()

    print(f'Done. {len(saved)} posts saved in {HTML_FILE}')
    for reason, count in reasons.most_common():
        print(f'  skipped {count}: {reason}')


if __name__ == '__main__':
    main()
