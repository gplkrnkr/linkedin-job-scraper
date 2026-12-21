import unittest
from post_filter import asks_for_message, check_post, find_emails, find_phones, check_remote

ME = 'https://www.linkedin.com/in/someone'

KEEP = [
    'We are hiring a Python developer in Kochi! Send your CV to jane.doe@acme.co.in',
    'My company has openings for QA engineers. Call 98765 43210',
    'Hiring DevOps engineers. WhatsApp +91-9876543210',
    "There's an opening in my team at Acme. DM me and I'll refer you.",
    'My wife\'s company is looking for a teacher in Bengaluru. Message me for details.',
    'Happy to refer anyone for the data science role at my office. My inbox is always open, feel free to reach out',
    '𝗪𝗲 𝗮𝗿𝗲 𝗵𝗶𝗿𝗶𝗻𝗴! Drop me a message if interested',
    'Vacancy for HR executive. Write to hr [at] acme [dot] com',
    'If you are looking for a new opportunity, we are hiring. Ping me!',
    "I'm looking for a Java developer for our team, send me a DM",
    'Hiring freshers, https://wa.me/919876543210',
    "Hiring! Please don't DM me, mail jobs@acme.com",
    'Hiring: Senior Python Developer. Interested candidates can DM their profiles.',
    'Exciting openings at Acme! DM https://lnkd.in/abc your updated resume',
    'WE ARE HIRING! Email hr@acme.com #jobs #OpenToWork',
]
DROP = [
    'We are hiring! Apply through the link: https://lnkd.in/abc123',
    'I am actively looking for a new job in Kerala. Contact me at me@x.com',
    'I have been laid off. Please refer me for any opening, 9876543210',
    '#OpenToWork Any openings? DM me',
    'Recruiters: if you have an open role in your team, please DM me. #OpenToWork #Hiring',
    'To every hiring manager: I am still applying. DM me. #OpenToWork',
    'Great time speaking at the conference. DM me for the slides',
    'We are hiring. Salary 600000 - 1200000, Job ID: 9876543210, apply on the website',
    'We are hiring. Apply on the website and please do not DM me',
    'Hiring: see https://www.linkedin.com/jobs/view/9876543210',
]


class PostFilterTest(unittest.TestCase):
    def test_keeps_wanted_posts(self):
        for text in KEEP:
            with self.subTest(text):
                self.assertIsNone(check_post(text, ME)[1])

    def test_drops_unwanted_posts(self):
        for text in DROP:
            with self.subTest(text):
                self.assertIsNotNone(check_post(text, ME)[1])

    def test_drops_company_and_unknown_authors(self):
        for url in ('https://www.linkedin.com/company/acme/posts', 'https://www.linkedin.com/school/x/', '', None):
            self.assertEqual(check_post(KEEP[0], url)[1], 'not posted by an individual')

    def test_drops_posts_asking_for_date_of_birth(self):
        for ask in ('Date of Birth (DOB)', 'DOB', 'D.O.B', 'date of birth', 'birthdate'):
            text = f'Referral opportunity! We are hiring. Send your name, {ask} and updated resume to x@gmail.com'
            self.assertEqual(check_post(text, ME)[1], 'asks for a date of birth and resume', ask)
        self.assertIsNone(check_post('We are hiring. Send your updated resume to x@acme.com', ME)[1])

    def test_contact_details(self):
        self.assertEqual(find_emails('hr [at] acme [dot] co [dot] in or a.b@c.com.'), ['a.b@c.com', 'hr@acme.co.in'])
        self.assertEqual(find_phones('+91 98765 43210 / 9876543210'), ['+91 98765 43210'])
        self.assertEqual(find_phones('Call 080 or +1 (415) 555-0132'), ['+1 (415) 555-0132'])
        for text in ('2020 2021 2022 2023', '10,00,000 - 15,00,000', '          ', '12/15/2026 10:30', '123456789012345'):
            self.assertEqual(find_phones(text), [], text)
        self.assertFalse(asks_for_message('No DMs please, do not message me'))

    def test_skips_job_seekers_and_contact_lists(self):
        author = 'https://www.linkedin.com/in/asha'
        for text in ('Open to leadership opportunities. If you are hiring, DM me',
                     "I'm a full stack developer with 3 years in. If your team is hiring, message me here",
                     'I am actively looking for MERN Stack Developer roles. Hiring managers, please DM me',
                     'Excited to vouch for my friend Ravi. Hiring? DM me'):
            with self.subTest(text):
                self.assertEqual(check_post(text, author), (None, 'author is looking for a job'))
        self.assertIsNotNone(check_post('We are hiring. I am looking for a tax leader who wants more. DM me', author)[0])
        self.assertIsNotNone(check_post("We're hiring! I'm looking for a skilled tester for this role. DM me", author)[0])
        for text, reason in (
            ("Hiring in 2027? We help companies build remote teams. DM me", 'sells hiring services'),
            ('Now hiring sales closers. Apply: https://t.me/acme or DM me', 'asks people to apply on Telegram'),
            ('Is anyone hiring? I have been looking for a Project Manager role for two years. DM me', 'author is looking for a job')):
            with self.subTest(text):
                self.assertEqual(check_post(text, author), (None, reason))
        emails = ' '.join(f'hr@company{n}.com' for n in range(6))
        self.assertEqual(check_post('Hiring roundup ' + emails, author), (None, 'a list of contacts from many companies'))

    def test_remote_jobs_must_suit_india(self):
        for text, location, reason in (
            ('Hiring a developer, 100% remote', 'Remote', None),
            ('Remote role, work from home', 'Remote – India', None),
            ('Remote role for our US client. Salary 12 LPA', '', None),
            ('Hiring a developer in our Pune office', 'Pune', 'does not mention remote work'),
            ('Remote role. #India', 'Remote / Hybrid – USA', 'remote, but not from India'),
            ('Remote role, W2 only', '', 'remote, but not from India'),
            ('Remote. Join us and work with great people', '', None),
        ):
            with self.subTest(text):
                self.assertEqual(check_remote(text, location), reason)


if __name__ == '__main__':
    unittest.main()
