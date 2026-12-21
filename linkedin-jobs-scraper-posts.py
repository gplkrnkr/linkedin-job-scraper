"""Find LinkedIn posts by individuals who are hiring or offering a referral and say how to reach them.

    python linkedin-jobs-scraper-posts.py --login
    python linkedin-jobs-scraper-posts.py "hiring python developer kochi" "referral devops kerala"
"""
import argparse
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

from post_filter import check_post

PROFILE = Path.home() / '.linkedin-jobs-scraper'
JSON_FILE = Path('linkedin_job_posts.json')
HTML_FILE = Path('linkedin_job_posts.html')
PAGE_FILE = Path('linkedin_search_page.html')

POST = '[data-urn*="urn:li:activity:"], [data-id*="urn:li:activity:"], [role="listitem"]'
POST_TEXT = '[data-testid*="expandable-text"], [class*="update-components-text"], [class*="commentary"]'
AUTHOR_LINK = re.compile(r'/(?:in|company|school|showcase)/')
SIGNED_OUT = ('/login', '/authwall', '/uas/', '/signup', '/checkpoint')

EXPAND_POSTS = """
document.querySelectorAll('button').forEach(b => {
  if (/^(…|\\.\\.\\.)?\\s*(see )?more$/i.test(b.innerText.trim())) b.click();
});
"""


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
        # "Jane reposted this" comes before the real author, so use the last profile link above the text
        links = [a for a in body.find_all_previous('a', href=AUTHOR_LINK) if any(parent is box for parent in a.parents)]
        author_url = urljoin('https://www.linkedin.com', links[0]['href']).split('?')[0] if links else ''
        names = [s for a in reversed(links) for s in a.stripped_strings
                 if urljoin('https://www.linkedin.com', a['href']).split('?')[0] == author_url]
        text = body.get_text('\n' if body.find('p') else '').strip()
        urn = re.search(r'urn:li:activity:\d+', str(box))
        posts.append({
            'id': urn.group() if urn else hashlib.sha1((author_url + text).encode()).hexdigest(),
            'author': names[0] if names else '',
            'author_url': author_url,
            'link': f'https://www.linkedin.com/feed/update/{urn.group()}/' if urn else author_url,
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
    finally:
        driver.quit()


def is_signed_out(driver):
    return any(part in driver.current_url for part in SIGNED_OUT)


def load_results(driver, url, scrolls):
    """Open a results page, scroll to load more posts, and return its HTML."""
    driver.get(url)
    time.sleep(5)
    if is_signed_out(driver):
        sys.exit('LinkedIn wants you to sign in or pass a check. Run this script with --login first.')
    for _ in range(scrolls):
        driver.execute_script('window.scrollTo(0, document.body.scrollHeight);')
        time.sleep(random.uniform(2, 4))  # stay gentle on LinkedIn
    driver.execute_script(EXPAND_POSTS)
    time.sleep(1)
    return driver.page_source


def contact_line(post):
    parts = post['emails'] + post['phones']
    if post['message_on_linkedin']:
        parts.append(f"Message on LinkedIn: {post['author_url']}")
    return ' | '.join(parts)


def write_html(posts, path=HTML_FILE):
    cards = []
    for i, p in enumerate(posts):
        message = f"{p['text']}\n\n*Posted by:* {p['author']}\n*Contact:* {contact_line(p)}\n*Post:* {p['link']}"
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('queries', nargs='*', help='one or more searches, each in quotes')
    parser.add_argument('--login', action='store_true', help='sign in to LinkedIn, needed once before searching')
    parser.add_argument('--period', choices=['24h', 'week', 'month'], default='week')
    parser.add_argument('--scrolls', type=int, default=5, help='how far to scroll each search (default 5)')
    parser.add_argument('--profile', default=PROFILE, help='Chrome profile that is signed in to LinkedIn')
    parser.add_argument('--headless', action='store_true', help='hide the browser window')
    parser.add_argument('--from-html', type=Path, help='read a saved results page instead of opening LinkedIn')
    args = parser.parse_args()

    if args.login:
        return sign_in(args.profile)

    pages = []
    if args.from_html:
        pages.append(args.from_html.read_text(encoding='utf-8'))
    else:
        queries = args.queries or [input('What to search for (e.g. hiring python developer kochi): ').strip()]
        driver = open_browser(args.profile, args.headless)
        try:
            for query in queries:
                print(f'Searching: {query}')
                pages.append(load_results(driver, search_url(query, args.period), args.scrolls))
        finally:
            driver.quit()

    saved = {p['id']: p for p in json.loads(JSON_FILE.read_text(encoding='utf-8'))} if JSON_FILE.exists() else {}
    before, reasons, seen = len(saved), Counter(), set()
    for page in pages:
        found = extract_posts(page)
        if not found:
            PAGE_FILE.write_text(page, encoding='utf-8')
            print(f'No posts could be read. The page was saved to {PAGE_FILE} so the selectors can be checked.')
        for post in found:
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
    print(f'Read {len(seen)} posts, added {len(saved) - before} new. {len(posts)} saved in {HTML_FILE}')
    for reason, count in reasons.most_common():
        print(f'  skipped {count}: {reason}')


if __name__ == '__main__':
    main()
