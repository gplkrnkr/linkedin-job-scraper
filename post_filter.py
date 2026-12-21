"""Decide whether a LinkedIn post is an individual's hiring or referral post with a way to contact them."""
import re
import unicodedata

EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}')
# "name [at] company [dot] com"
HIDDEN_EMAIL = re.compile(
    r'([\w.+-]+)\s*[\[({]\s*at\s*[\])}]\s*([\w-]+(?:\.[\w-]+)*)((?:\s*[\[({]\s*dot\s*[\])}]\s*\w+)+|\.\w{2,})', re.I)
HIDDEN_DOT = re.compile(r'\s*[\[({]\s*dot\s*[\])}]\s*', re.I)
URL = re.compile(r'(?:https?://|www\.|lnkd\.in/)\S+', re.I)
WHATSAPP_LINK = re.compile(r'(?:wa\.me/|whatsapp\.com/send/?\?phone=)\+?(\d{10,15})', re.I)
# Indian mobile numbers, with or without +91 / 0, in the usual groupings
INDIAN_MOBILE = re.compile(
    r'(?<![\d.,])(?:\(?\+?91\)?[\s-]*|0)?[6-9](?:\d{9}|\d{4}[\s-]\d{5}|\d{2}[\s-]\d{3}[\s-]\d{4}|\d{3}[\s-]\d{3}[\s-]\d{3})(?!\d)')
INTERNATIONAL = re.compile(r'(?<!\d)\+\d{1,3}(?:[\s().-]{0,2}\d){8,12}(?!\d)')
ID_LABEL = re.compile(r'\b(?:id|ref|req|requisition|reference|code)\b[\s.:#no-]*$', re.I)

DM = re.compile(r"""
    \b(?:dm|pm|inbox|ping|message|msg)\s+(?:me|us)\b
  | \b(?:dm|pm|inbox)\s+(?:for|your|their|his|her|if|to|with|https?://)
  | \bdms?\s+(?:are\s+|is\s+)?(?:always\s+)?open\b
  | \b(?:via|through|by|in|on|over|to|a|or)\s+(?:my\s+|the\s+)?(?:dms?|inbox|direct\s+message|linkedin\s+message)\b
  | \b(?:send|drop|shoot)\s+(?:me|us)\s+an?\s+(?:quick\s+)?(?:dm|message|msg|note|text)\b
  | \b(?:reach\s+out|write|connect|get\s+in\s+touch)\s+(?:directly\s+)?(?:to|with)\s+me\b
  | \bfeel\s+free\s+to\s+(?:dm|message|reach\s+out|connect|ping|inbox)\b
  | \b(?:message|contact|reach)\s+me\s+(?:on|over|via|through|here|directly)\b
""", re.I | re.X)
NEGATION = re.compile(r"\b(?:do\s+not|don'?t|no|not|avoid|never|without)\s+(?:\w+\s+){0,2}$", re.I)

HIRING = re.compile(r"""
    \bhiring\b | \brecruiting\b | \bvacanc(?:y|ies)\b | \bwalk-?in\b
  | \b(?:job|role|position)s?\s+(?:opening|opportunit|available|open)
  | \bopen(?:ing)?s?\s+(?:for|at|in|position|role)
  | \blooking\s+for\s+(?!(?:a\s+|an\s+|new\s+|my\s+)*(?:job|opportunit|role|position|change))
  | \bjoin\s+(?:our|my|the|us)\b
  | \b(?:can|will|could|happy\s+to|glad\s+to)\s+(?:\w+\s+)?refer\b
  | \breferrals?\b | \brefer\s+(?:you|candidates)\b
""", re.I | re.X)

# The author wants a job rather than offering one
SEEKER = re.compile(r"""
    \b(?:i\s+am|i'?m|i\s+have\s+been|i'?ve\s+been)\s+(?:\w+\s+){0,2}
        (?:looking\s+for|seeking|searching\s+for|open\s+to|exploring)\s+
        (?:(?:a|an|any|new|my|next|better|full-?time|remote|job|career|exciting)\s+){0,4}
        (?:job|role|position|opportunit|internship|work|change)
  | \b(?:please|kindly|someone|anyone)\s+(?:\w+\s+)?refer\s+me\b
  | \bhire\s+me\b
  | ^\W*open\s+to\b
  | ^\W*i'?m\s+an?\b[^\n]{0,80}\b(?:developer|engineer|analyst|recruiter|designer|graduate|fresher)\b[^\n]{0,30}\byears?\b
  | \bi(?:'m|\s+am)\s+(?:(?:now|currently|actively|also|still)\s+)*looking\s+for\s+
        (?!candidates|someone|people|professionals|freshers|(?:an?\s+)?(?:experienced|skilled|talented|passionate|motivated|creative)\b)
        [^.\n]{0,60}\b(?:roles?|jobs?|positions?|opportunit(?:y|ies))\b
  | \bmy\s+first\s+(?:job|role|opportunity)\b
  | \blooking\s+for\s+my\s+next\b
  | \bi(?:\s+have|'ve)\s+been\s+looking\s+for\b
  | \b(?:vouch\s+for|recommend)\s+my\s+friend\b
  | \bif\s+your\s+(?:team|company|organi[sz]ation)\s+is\s+hiring\b
  | \b(?:attached|here\s+is|sharing)\s+my\s+(?:resume|cv)\b
""", re.I | re.X)
# The author sells hiring or outsourcing services to companies
SELLER = re.compile(r"""
    \bwe\s+(?:can\s+)?help\s+(?:you|companies|organi[sz]ations|businesses|founders|startups)\s+(?:to\s+)?(?:find|build|hire)\b
  | \bour\s+talent\s+expertise\b | \bwhy\s+partner\s+with\s+us\b | \bexpansion\s+partner\b
  | \blooking\s+for\s+(?:our\s+)?(?:\w+\s+)?clients\s+to\s+partner\b
  | \bif\s+you\s+(?:are\s+planning|need)\b[^.\n]{0,60}\bneed\s+an?\b[^.\n]{0,30},\s*(?:send|message|dm)\b
""", re.I | re.X)
TELEGRAM = re.compile(r'\bt\.me/|\b(?:message|contact|apply|dm)\s+(?:us|me)?\s*(?:directly\s+)?(?:on|via|through)\s+telegram\b', re.I)
MOST_EMAILS = 5
OPEN_TO_WORK = re.compile(r'#?\bopen\s?to\s?work\b', re.I)
# Hiring stated in the text, not only in a hashtag or as "hiring manager"
OFFERS_JOB = re.compile(r'(?<!#)\bhiring\b(?!\s+(?:manager|team|process))', re.I)

REFERRAL = re.compile(r"""
    \brefer(?:ral|rals|ring|red)?\b
  | \b(?:my|our)\s+(?:team|company|organi[sz]ation|firm|startup|employer|manager|office)\b
  | \bmy\s+(?:\w+\s+)?(?:friend|colleague|wife|husband|brother|sister|cousin|partner|classmate|batchmate)(?:'s)?\b
  | \bcompany\s+i\s+work\b | \bwhere\s+i\s+work\b
""", re.I | re.X)

# A referral or job post has no need for a date of birth, so treat it as a possible scam
BIRTH_DATE = re.compile(r"\b(?:d\.?\s?o\.?\s?b\b|date\s+of\s+birth|birth\s?date)", re.I)
RESUME = re.compile(r"\b(?:resume|résumé|cv|curriculum\s+vitae|bio-?data)\b", re.I)


def clean(text):
    """Turn the bold and italic Unicode letters people use on LinkedIn into plain text."""
    return unicodedata.normalize('NFKC', text or '').replace('’', "'")


def _unique(values):
    return list(dict.fromkeys(values))


def find_emails(text):
    text = clean(text)
    hidden = [f'{name}@{domain}' + HIDDEN_DOT.sub('.', ending) for name, domain, ending in HIDDEN_EMAIL.findall(text)]
    return _unique(EMAIL.findall(text) + hidden)


def find_phones(text):
    text = clean(text)
    found = ['+' + n for n in WHATSAPP_LINK.findall(text)]
    text = URL.sub(' ', text)
    for pattern in (INTERNATIONAL, INDIAN_MOBILE):
        for m in pattern.finditer(text):
            if not ID_LABEL.search(text[max(0, m.start() - 20):m.start()]):
                found.append(m.group().strip())
    by_number = {}
    for phone in found:
        by_number.setdefault(re.sub(r'\D', '', phone)[-10:], phone)
    return list(by_number.values())


def asks_for_message(text):
    text = clean(text)
    return any(not NEGATION.search(text[max(0, m.start() - 30):m.start()]) for m in DM.finditer(text))


def check_post(text, author_url):
    """Return (details, None) for a post worth keeping, or (None, reason) for one that is not."""
    text = clean(text)
    if '/in/' not in (author_url or ''):
        return None, 'not posted by an individual'
    if SEEKER.search(text) or (OPEN_TO_WORK.search(text) and not OFFERS_JOB.search(text)):
        return None, 'author is looking for a job'
    if SELLER.search(text):
        return None, 'sells hiring services'
    if TELEGRAM.search(text):
        return None, 'asks people to apply on Telegram'
    if not HIRING.search(text):
        return None, 'not a hiring post'
    if BIRTH_DATE.search(text) and RESUME.search(text):
        return None, 'asks for a date of birth and resume'
    details = {
        'emails': find_emails(text),
        'phones': find_phones(text),
        'message_on_linkedin': asks_for_message(text),
        'mentions_referral': bool(REFERRAL.search(text)),
    }
    if len(details['emails']) > MOST_EMAILS:
        return None, 'a list of contacts from many companies'
    if not (details['emails'] or details['phones'] or details['message_on_linkedin']):
        return None, 'no email, phone or invitation to message'
    return details, None


REMOTE = re.compile(r'\b(?:remote(?:ly)?|work(?:ing)?[ -]from[ -](?:home|anywhere)|wfh)\b', re.I)
INDIA = re.compile(r'\bindian?\b|\bbharat\b|₹|\blpa\b|\+91', re.I)
ABROAD = re.compile(
    r'\b(?:USA?|U\.S\.A?|United States|UK|United Kingdom|Canada|Europe|EU|Australia|Singapore|UAE|Dubai|Philippines|Pakistan|'
    r'Nigeria|Kenya|South Africa|LATAM|Mexico|Brazil|W2|C2C|H1B)\b')


def check_remote(text, location=''):
    """Return why a job does not suit someone working remotely from India, or None if it does."""
    text = clean(text)
    if not REMOTE.search(text):
        return 'does not mention remote work'
    # The job's own location decides; without one, use the whole post
    where = location if ABROAD.search(location) else text
    if ABROAD.search(where) and not INDIA.search(where):
        return 'remote, but not from India'
    return None
