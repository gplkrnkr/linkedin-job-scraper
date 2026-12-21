"""Turn saved posts into short job messages ready to paste into a WhatsApp channel."""
import html
import re
from datetime import datetime
from pathlib import Path

from post_filter import clean

GROUP_SIZE = 5
SAFETY_NOTE = ('_Shared from LinkedIn posts. Check the details before applying. Never pay for a job or share your '
               'date of birth, ID or bank details to apply._')

OFFERS_REFERRAL = re.compile(
    r"\breferral\s+(?:opportunit|form|link|drive)|\bget\s+referred\b|\b(?:for|a)\s+referral\b"
    r"|\b(?:can|will|could|happy\s+to|glad\s+to)\s+(?:\w+\s+)?refer\b|\brefer\s+you\b", re.I)
# The first category whose words appear in the job title wins
CATEGORIES = [
    ('Hospitality', '🏨', r'hotel|resort|chef|cook|waiter|barista|catering|housekeep|front office|guest|f&b|restaurant|reservation'),
    ('Marketing & Content', '🎨', r'marketing|seo|content|video|graphic|design|social media|copywriter|photograph'),
    ('Sales, Finance & Customer Roles', '📈', r'\bsales\b|telesales|zonal|business development|\bbd[em]\b|lead generation|growth|e-?commerce|relationship|tele-?caller|crm|customer|account|branch|financ|insurance|service advisor'),
    ('HR & Recruitment', '👥', r'\bhr\b|recruit|talent|human resource'),
    ('IT & Data', '💻', r'(?<!business )develop(?!ment (?:manager|executive|intern))|salesforce|oracle|servicenow|d365|boomi|informatica|architect|integration|api\b|datadog|systems analyst|blue yonder|apigee|security|deployment|software|program|devops|cloud|data|full.?stack|front.?end|back.?end|python|java|\.net|sql|linux|cyber|grc|network|angular|react|flutter|scrum|test|\b(?:it|ai|ml|qa|sap|ui|ux|tech)\b'),
]
OTHER = ('Education, Engineering & Other', '🛠️')
REFERRALS = ('Referrals', '🤝')

ACRONYMS = {'HR', 'IT', 'AI', 'ML', 'QA', 'QC', 'CRM', 'SEO', 'UI', 'UX', 'SQL', 'MS', 'AWS', 'GRC', 'HSE', 'GM', 'BDA', 'BDE',
            'MBA', 'SAP', 'ERP', 'FDE', 'B2B', 'NBFC', 'MEP', 'ITI', 'PHP', 'API', 'F&B', '.NET', 'LPO', 'NDT', 'CNC', 'BPO', 'US', 'UK', 'MDG', 'PCB', 'PLM', 'HCM'}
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
    r"individual contributor|based on|as per|career|opportunit|to|you|your|at|in|india|remote|latest)\b|\bopportunit|\bopenings?\W*$", re.I)
COMPANY = re.compile(
    r"^[^\w\n]*([A-Z][\w&.,'® -]{2,50}?)\s+is\s+(?:currently\s+|now\s+)?(?:looking|hiring|expanding|seeking|inviting|growing)\b", re.M)
NOT_A_COMPANY = re.compile(r"^(?:let's|our|my|the|this|it|he|she|who|what|there|one|an?)\b", re.I)
YEARS = re.compile(r'\b\d{1,2}\s*(?:\+|(?:[–-]|to)\s*\d{1,2}\s*\+?)?\s*(?:years?|yrs?)\b(?=[^\n]{0,40}\bexperience)', re.I)
DUTIES = re.compile(
    r"^(?:(?:key|main|core|primary|your|job|the)\s+)*(?:(?:roles?\s*(?:&|and)\s*)?responsibilit(?:y|ies)|duties|job\s+description|"
    r"what\s+(?:you'?ll|you\s+will)\s+(?:do|be\s+doing|work\s+on|own)|about\s+the\s+(?:role|work))\b", re.I)
NEEDS = re.compile(
    r"^(?:(?:key|main|mandatory|required|primary|core|must[- ]have|technical|basic|minimum|candidate|the)\s+)*"
    r"(?:skills?|requirements?|expertise|qualifications?\s*(?:&|and)\s*\w+)(?:\s+(?:required|needed|set|&\s*\w+|and\s+\w+))?\s*(?:[:|–-]|$)"
    r"|^(?:must[- ]haves?|what\s+(?:we'?re|we\s+are)\s+looking\s+for|what\s+you(?:'ll)?\s+(?:need|bring)|who\s+(?:can\s+apply|we'?re\s+looking\s+for)|"
    r"(?:the\s+)?ideal\s+candidate|you\s+(?:have|bring)|eligibility(?:\s+criteria)?)\b", re.I)
# Lines that end a list of duties or requirements
LIST_END = re.compile(
    r"^(?:interested|apply|how\s+to|send|share|email|e-mail|contact|call|whatsapp|dm\b|location|experience|salary|ctc|stipend|benefits|"
    r"what\s+we\s+offer|why\s+|perks|preferred|good\s+to\s+have|nice\s+to\s+have|bonus|note|important|about\s+(?:us|the\s+company)|"
    r"work(?:ing)?\s+(?:mode|hours|details)|employment|job\s+type|shift|duration|openings?|join|if\s+you|tag|know\s+someone|deadline|"
    r"looking\s+forward|notice\s+period|joining|subject)\b|https?:|lnkd\.in|@\w|\S@\S|#\w|\+?\d[\d -]{8,}", re.I)
INTRODUCTION = re.compile(r"\b(?:(?:is|are|we're)\s+(?:currently\s+)?(?:looking|seeking|hiring)|are\s+you|this\s+role\s+is|join\s+our|opportunity\s+to\s+join|rounds?|screening)\b", re.I)
BULLET = re.compile(r'^\s*(?:[•▪●◦‣→➤➡▶✅✔☑🔹🔸👉*–-]|\d+[.)])\uFE0F?\s*(?=\S)')
PICTURE = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]')


def tidy(value, limit=80):
    """Remove emoji and WhatsApp formatting characters, and shorten long values."""
    value = PICTURE.split(re.sub(r'[*_~`#]', '', value).strip(' \t|:–-'), maxsplit=1)[0]
    value = re.sub(r'\s+', ' ', value).strip(' |:;,–-')
    return value if len(value) <= limit else value[:limit].rsplit(' ', 1)[0] + '…'


def field(text, labels):
    """Read a "Label: value" line."""
    m = re.search(rf'\b(?:{labels})[ \t*]*[:|–-][ \t*]*([^\n]+)', text, re.I)
    value = tidy(m.group(1)).rstrip('.') if m else ''
    return '' if re.match(r'(?:as per|based on|not specified|hiring|requirements?\b|location$|experience\b)', value, re.I) else value


def shorten(point, limit=130):
    """Shorten a point at a comma where possible, so that it still reads well."""
    point = tidy(point, 1000).rstrip('.')
    if len(point) <= limit:
        return point
    head = point[:limit]
    cut = max(head.rfind(mark) for mark in (', ', '; ', '. ', ' ('))
    return head[:cut] if cut > 50 else head.rsplit(' ', 1)[0] + '…'


def read_summary(text, title):
    """For posts without headings: the first few points, or the sentence that describes the job."""
    points = []
    for line in text.split('\n'):
        point = BULLET.sub('', line)
        if point == line or LIST_END.search(point.strip()) or INTRODUCTION.search(point) or re.match(r'[^:]{2,25}:', point):
            continue
        point = shorten(point)
        if len(point) > 12 and title.lower() not in point.lower():
            points.append(point)
    if len(points) > 1:
        return points[:4]
    for sentence in re.split(r'(?<=[.!?])\s+|\n', text):
        if INTRODUCTION.search(sentence) and 50 < len(sentence) < 260 and not re.search(r'\S@\S|https?:|\?$', sentence):
            return [shorten(sentence, 200)]
    return []


def read_list(text, heading, most):
    """Read the first few points under a heading such as "Key Responsibilities"."""
    lines = [re.sub(r'^[^\w.+₹(]+', '', line.replace('*', '')).strip() for line in text.split('\n')]
    for i, line in enumerate(lines):
        m = heading.match(line)
        if not m or len(line.split(':')[0]) > 60:
            continue
        points = []
        inline = line[m.end():].partition(':')[2] if ':' in line[m.end():] else line[m.end():] if line[m.end() - 1] in ':|–-' else ''
        for point in [inline] + lines[i + 1:]:
            if not re.search(r'\w', point):
                continue
            if LIST_END.search(point) or DUTIES.match(point) or NEEDS.match(point) or point.endswith(':'):
                break
            point = shorten(point)
            if len(point) > 2 and not INTRODUCTION.search(point):
                points.append(point)
        if points and sum(map(len, points)) / len(points) < 28:  # short items, such as skill names
            joined = tidy(', '.join(points[:8]), 160)
            return [joined] if len(joined) > 5 else []
        if points:
            return points[:most]
    return []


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
    lines = [line for line in text.replace('*', '').split('\n') if line.count('#') < 2]  # skip lines of hashtags
    lines = [re.sub(r'^[^\w.(]+', '', line).strip() for line in lines]
    lines = [line for line in lines if re.search(r'[^\W\d_]', line)]

    def usable(value):
        value = re.sub(r'\s+for\s+(?:an?|our|the)\s.*', '', value.split('|')[0])
        value = tidy(re.sub(r"^\d+[.)]\s+|[?!.,]*\s*(?:we'?re|we are) hiring.*", '', value, flags=re.I)).rstrip('!.')
        return value if 2 < len(value) <= 80 and not value.endswith('…') and not NOT_A_TITLE.search(value) \
            and not OPENINGS_LABEL.match(value) else ''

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
    first = title_case(usable(lines[0]) or tidy(lines[0].split('|')[0])) if lines else ''
    return first if first and not HIRING_LINE.match(first) else 'Job opening'


def describe(post):
    """Pick out the details of a job from the text of a post."""
    text = clean(post['text'])
    company = field(text, r'company(?:\s+name)?|organi[sz]ation')
    if not company:
        company = next((tidy(m.group(1)) for m in COMPANY.finditer(text) if not NOT_A_COMPANY.match(m.group(1))), '')
    location = re.sub(r'^requirement:\s*', '', field(text, r'(?:job\s+|work\s+)?locations?(?:\s+requirement)?'), flags=re.I)
    if not location:
        m = re.search(r'📍\s*([^\n]+)', text)
        location = tidy(m.group(1)) if m else ''
    experience = field(text, r'experience(?:\s+(?:required|needed))?|exp')
    if not re.search(r'\d|fresher', experience, re.I):
        m = YEARS.search(text)
        experience = tidy(m.group()) if m else ''
    salary = field(text, r'(?:salary|ctc|stipend|remuneration)(?:\s+(?:package|range))?')
    work = [field(text, r'(?:employment|job|engagement)\s+type|employment|engagement'), field(text, r'work(?:ing)?\s+mode|work\s+type'),
            field(text, r'(?:contract\s+)?duration')]
    hours = field(text, r'(?:shift|work(?:ing)?|job)\s+(?:timings?|hours?|time)|timings?|shift')
    subject = field(text, r'(?:e-?mail\s+)?subject(?:\s+line)?')
    title, duties, needs = find_title(text), read_list(text, DUTIES, 3), read_list(text, NEEDS, 4)
    return {
        'title': title,
        'company': company,
        'location': location,
        'experience': experience.split('|')[0].strip(),
        'salary': salary if re.search(r'\d', salary) else '',
        'work': ', '.join(dict.fromkeys(w for w in work if w)),
        'hours': hours,
        'qualification': field(text, r'(?:educational?\s+)?qualifications?|education|degree'),
        'joining': field(text, r'(?:joining|notice\s+period|availability)'),
        'duties': duties,
        'needs': needs,
        'summary': [] if duties or needs else read_summary(text, title),
        'subject': subject,
    }


def category(post, title):
    if OFFERS_REFERRAL.search(clean(post['text'])):
        return REFERRALS
    return next(((name, icon) for name, icon, words in CATEGORIES if re.search(words, title, re.I)), OTHER)


def job_message(job):
    lines = [f"*{job['title']}*"]
    lines += [f'{icon} {job[key]}' for icon, key in
              (('🏢', 'company'), ('📍', 'location'), ('💼', 'experience'), ('💰', 'salary'), ('📄', 'work'), ('🕒', 'hours'),
               ('🎓', 'qualification'), ('⏳', 'joining')) if job[key]]
    for heading, key in (("What you'll do", 'duties'), ("What you'll need", 'needs'), ('About the job', 'summary')):
        if job[key]:
            lines += ['', f'_{heading}_'] + [f'• {point}' for point in job[key]]
    if job['duties'] or job['needs'] or job['summary']:
        lines.append('')
    lines += [f'📩 {email}' for email in job['emails']] + [f'📞 {phone}' for phone in job['phones']]
    if job['subject'] and job['emails']:
        lines.append(f"✉️ Email subject: {job['subject']}")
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


def place_name(place):
    # "remote india" is how the search is worded; readers only need "Remote"
    return 'Remote' if place.lower().startswith('remote') else place


def write_page(posts, path, now=None):
    now = now or datetime.now()
    body, total = [], 0
    for place, (name, icon), jobs in group_jobs(posts):
        place = place_name(place)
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
