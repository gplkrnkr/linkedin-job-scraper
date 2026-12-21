"""Turn saved posts into short job messages ready to paste into a WhatsApp channel."""
import html
import re
from datetime import datetime
from pathlib import Path

from post_filter import clean

GROUP_SIZE = 8
SAFETY_NOTE = ('_Shared from LinkedIn posts. Check the details before applying. Never pay for a job or share your '
               'date of birth, ID or bank details to apply._')

OFFERS_REFERRAL = re.compile(
    r"\breferral\s+(?:opportunit|form|link|drive)|\bget\s+referred\b|\b(?:for|a)\s+referral\b"
    r"|\b(?:can|will|could|happy\s+to|glad\s+to)\s+(?:\w+\s+)?refer\b|\brefer\s+you\b", re.I)
# The first category whose words appear in the job title wins
CATEGORIES = [
    ('Hospitality', '🏨', r'hotel|resort|chef|cook|waiter|barista|catering|housekeep|front office|guest|f&b|restaurant|reservation'),
    ('Marketing & Content', '🎨', r'marketing|seo|content|video|graphic|design|social media|copywriter|photograph'),
    ('Sales, Finance & Customer Roles', '📈', r'sales|zonal|business development|relationship|tele-?caller|crm|customer|account|branch|financ|insurance|service advisor'),
    ('IT & Data', '💻', r'develop|deployment|software|program|devops|cloud|data|full.?stack|front.?end|back.?end|python|java|\.net|sql|linux|cyber|grc|network|angular|react|flutter|scrum|test|\b(?:it|ai|ml|qa|sap|ui|ux|tech)\b'),
]
OTHER = ('HR, Education, Engineering & Other', '🛠️')
REFERRALS = ('Referrals', '🤝')

ACRONYMS = {'HR', 'IT', 'AI', 'ML', 'QA', 'QC', 'CRM', 'SEO', 'UI', 'UX', 'SQL', 'MS', 'AWS', 'GRC', 'HSE', 'GM', 'BDA', 'BDE',
            'MBA', 'SAP', 'ERP', 'FDE', 'B2B', 'NBFC', 'MEP', 'ITI', 'PHP', 'API', 'F&B', '.NET', 'LPO', 'NDT', 'CNC', 'BPO'}
SMALL_WORDS = {'and', 'of', 'for', 'in', 'cum', 'to', 'the', 'at', 'with'}

TITLE_LABEL = re.compile(r'^(?:job\s+)?(?:position|title|role|designation)s?\s*[:|–-]\s*(.+)', re.I)
HIRING_LINE = re.compile(
    r"^(?:(?:we'?re|we\s+are|now|urgent(?:ly)?|immediate|currently)\s+)*(?:hiring|(?:job\s+)?vacancy|career\s+opportunit(?:y|ies))\b"
    r"(?:\s+(?:in|at)\s+[\w ]{2,20}(?=:))?(?:\s+(?:for|an?|alert|now)\b)*[^\w.]*(.*)$", re.I)
OPENINGS_LABEL = re.compile(r'^(?:current|open|available|job)\s+(?:job\s+)?(?:positions?|openings?|roles?|vacanc(?:y|ies))\W*$', re.I)
WANTED = re.compile(
    r"\b(?i:hiring|looking\s+for|seeking)\s+(?:an?\s+)?(?:(?:experienced|skilled|talented|dynamic|passionate|creative|motivated|"
    r"enthusiastic|proactive|[\w]+-(?:driven|oriented)|highly|and)[\s,]+)*([A-Z.][\w./&+ -]{3,60}?)"
    r"(?=\s+(?:to|who|with|for|at|in|on|roles?|positions?|based|on)\b|[,!(:\n]|\.\s|\.?$)", re.M)
NOT_A_TITLE = re.compile(
    r"^(?:are|we|we're|join|multiple|exciting|exceptional|looking|do|dear|hi|hello|here|our|know|alert|if|is|be|apply|location|"
    r"individual contributor|based on|as per|career|opportunit|to|you|your)\b|\bopportunit|\bopenings?\W*$", re.I)
COMPANY = re.compile(
    r"^[^\w\n]*([A-Z][\w&.,'® -]{2,50}?)\s+is\s+(?:currently\s+|now\s+)?(?:looking|hiring|expanding|seeking|inviting|growing)\b", re.M)
NOT_A_COMPANY = re.compile(r'^(?:our|my|the|this|it|he|she|who|what|there|one|an?)\b', re.I)
YEARS = re.compile(r'\b\d{1,2}\s*(?:\+|(?:[–-]|to)\s*\d{1,2}\s*\+?)?\s*(?:years?|yrs?)\b(?=[^\n]{0,40}\bexperience)', re.I)
PICTURE = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]')


def tidy(value, limit=80):
    """Remove emoji and WhatsApp formatting characters, and shorten long values."""
    value = PICTURE.split(re.sub(r'[*_~`]', '', value).strip(' \t|:–-'), maxsplit=1)[0]
    value = re.sub(r'\s+', ' ', value).strip(' |:;,–-')
    return value if len(value) <= limit else value[:limit].rsplit(' ', 1)[0] + '…'


def field(text, labels):
    """Read a "Label: value" line."""
    m = re.search(rf'\b(?:{labels})[ \t*]*[:|–-][ \t*]*([^\n]+)', text, re.I)
    value = tidy(m.group(1)).rstrip('.') if m else ''
    return '' if re.match(r'(?:as per|based on|not specified)', value, re.I) else value


def title_case(title):
    letters = [c for c in title if c.isalpha()]
    if len(letters) < 6 or sum(c.isupper() for c in letters) < 0.8 * len(letters):
        return title

    def word(m):
        w = m.group()
        if w in ACRONYMS:
            return w
        return w.lower() if w.lower() in SMALL_WORDS and m.start() else w.capitalize()
    return re.sub(r"[A-Z0-9.&']+", word, title)


def find_title(text):
    lines = [re.sub(r'^[^\w.(]+', '', line).strip() for line in text.replace('*', '').split('\n')]
    lines = [line for line in lines if re.search(r'[^\W\d_]', line)]

    def usable(value):
        value = tidy(re.sub(r'\s+for\s+(?:an?|our|the)\s.*', '', value.split('|')[0]))
        return value if 2 < len(value) <= 80 and not value.endswith('…') and not NOT_A_TITLE.search(value) else ''

    for line in lines:
        m = TITLE_LABEL.match(line)
        if m and usable(m.group(1)):
            return title_case(usable(m.group(1)))
    for line in lines[:8]:
        m = HIRING_LINE.match(line)
        if m and usable(m.group(1)):
            return title_case(usable(m.group(1)))
    m = WANTED.search(text)
    if m and usable(m.group(1)):
        return title_case(usable(m.group(1)))
    for i, line in enumerate(lines[:8]):
        if not re.search(r'\bhiring\W*$', line, re.I):
            continue
        for following in lines[i + 1:i + 4]:
            if usable(following) and not re.search(r'[.?:]\s*$|:\s', following):
                return title_case(usable(following))
    for i, line in enumerate(lines[:-1]):
        if OPENINGS_LABEL.match(line) and usable(lines[i + 1]):
            return title_case(usable(lines[i + 1]))
    for line in lines:
        m = re.match(r'\d+[.)]\s+([A-Z].{3,60})$', line)
        if m and usable(m.group(1)):
            return title_case(usable(m.group(1)))
    first = title_case(tidy(lines[0].split('|')[0])) if lines else ''
    return first if first and not HIRING_LINE.match(first) else 'Job opening'


def describe(post):
    """Pick out the details of a job from the text of a post."""
    text = clean(post['text'])
    company = field(text, r'company(?:\s+name)?|organi[sz]ation')
    if not company:
        company = next((tidy(m.group(1)) for m in COMPANY.finditer(text) if not NOT_A_COMPANY.match(m.group(1))), '')
    location = field(text, r'(?:job\s+|work\s+)?locations?')
    if not location:
        m = re.search(r'📍\s*([^\n]+)', text)
        location = tidy(m.group(1)) if m else ''
    experience = field(text, r'experience(?:\s+(?:required|needed))?|exp')
    if not re.search(r'\d|fresher', experience, re.I):
        m = YEARS.search(text)
        experience = tidy(m.group()) if m else ''
    salary = field(text, r'(?:salary|ctc|stipend|remuneration)(?:\s+(?:package|range))?')
    return {
        'title': find_title(text),
        'company': company,
        'location': location,
        'experience': experience.split('|')[0].strip(),
        'salary': salary if re.search(r'\d', salary) else '',
    }


def category(post, title):
    if OFFERS_REFERRAL.search(clean(post['text'])):
        return REFERRALS
    return next(((name, icon) for name, icon, words in CATEGORIES if re.search(words, title, re.I)), OTHER)


def job_message(job):
    lines = [f"*{job['title']}*"]
    lines += [f'{icon} {job[key]}' for icon, key in
              (('🏢', 'company'), ('📍', 'location'), ('💼', 'experience'), ('💰', 'salary')) if job[key]]
    lines += [f'📩 {email}' for email in job['emails']] + [f'📞 {phone}' for phone in job['phones']]
    if job['message_on_linkedin']:
        lines.append('💬 Message on LinkedIn: ' + re.sub(r'^https?://(?:www\.)?', '', job['author_url']).rstrip('/'))
    return '\n'.join(lines + ['👤 Posted by ' + ', '.join(job['authors'])])


def group_jobs(posts):
    """Group jobs by location and category, listing a job posted by several people once."""
    jobs = {}
    for post in posts:
        job = {**post, **describe(post)}
        contact = (job['emails'] or job['phones'] or [job['author_url']])[0].lower()
        key = (job['title'].lower(), contact, job['location'].lower())
        if key in jobs:
            if job['author'] not in jobs[key]['authors']:
                jobs[key]['authors'].append(job['author'])
            continue
        jobs[key] = {**job, 'authors': [job['author']], 'category': category(post, job['title'])}
    order = [REFERRALS] + [c[:2] for c in CATEGORIES] + [OTHER]
    groups = {}
    for job in jobs.values():
        groups.setdefault((job.get('search_location', ''), order.index(job['category'])), []).append(job)
    # Remote jobs come first because they suit the most people
    keys = sorted(groups, key=lambda k: (not k[0].lower().startswith('remote'), k))
    return [(place, order[i], groups[place, i]) for place, i in keys]


def write_page(posts, path, now=None):
    now = now or datetime.now()
    body, total = [], 0
    for place, (name, icon), jobs in group_jobs(posts):
        total += len(jobs)
        heading = f'{place} jobs'.strip().capitalize() + f': {name}'
        body.append(f'<h2>{icon} {html.escape(heading)} <small>{len(jobs)}</small></h2>')
        parts = [jobs[i:i + GROUP_SIZE] for i in range(0, len(jobs), GROUP_SIZE)]
        for n, part in enumerate(parts, 1):
            count = f' ({n}/{len(parts)})' if len(parts) > 1 else ''
            message = '\n\n'.join([
                f"{icon} *{f'{place} jobs'.strip().upper()} | {name.upper()}*{count}\n_{now.day} {now:%B %Y}_",
                *map(job_message, part), SAFETY_NOTE])
            label = f'Copy these {len(part)} as one message' if len(part) > 1 else 'Copy with heading and safety note'
            body.append(f'<button class="all" data-text="{html.escape(message)}">{label}</button>')
            for job in part:
                body.append(
                    f'<article><pre>{html.escape(job_message(job))}</pre><button>Copy</button>'
                    f'<details><summary>Read the full post</summary><p>{html.escape(job["text"])}</p>'
                    f'<a href="{html.escape(job["link"])}" target="_blank" rel="noopener">See their posts on LinkedIn</a>'
                    '</details></article>')
    Path(path).write_text(PAGE.replace('{{total}}', str(total)).replace('{{time}}', f'{now.day} {now:%B %Y, %H:%M}')
                          .replace('{{body}}', '\n'.join(body) or '<p>No matching posts yet.</p>'), encoding='utf-8')
    return total


PAGE = '''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Jobs for WhatsApp</title><style>
body { font: 15px/1.5 Arial, "Noto Color Emoji", sans-serif; max-width: 680px; margin: auto; padding: 20px; background: #f3f4f3; color: #1c1c1c }
h2 { margin: 36px 0 10px } small { font-weight: normal; color: #666 }
article { background: #fff; border: 1px solid #d9dcd9; border-radius: 8px; margin: 10px 0; padding: 14px }
pre, details p { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; margin: 0 0 10px }
details { margin-top: 10px; color: #444 } summary { cursor: pointer }
button { background: #12805c; color: #fff; border: 0; border-radius: 6px; padding: 8px 18px; font-size: 14px; cursor: pointer }
button.all { background: #fff; color: #12805c; border: 1px solid #12805c; margin-top: 10px }
</style></head><body><h1>Jobs for WhatsApp</h1>
<p>{{total}} jobs, updated {{time}}. Details are picked out automatically, so read the full post before sharing.</p>
{{body}}
<script>
document.addEventListener('click', async e => {
  const button = e.target.closest('button');
  if (!button || button.textContent === 'Copied') return;
  const text = button.dataset.text || button.parentElement.querySelector('pre').textContent;
  try { await navigator.clipboard.writeText(text) }
  catch (_) {
    const box = document.createElement('textarea');
    box.value = text; document.body.append(box); box.select(); document.execCommand('copy'); box.remove();
  }
  const label = button.textContent;
  button.textContent = 'Copied';
  setTimeout(() => button.textContent = label, 1500);
});
</script></body></html>'''
