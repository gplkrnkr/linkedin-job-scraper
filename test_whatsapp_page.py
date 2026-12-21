import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from whatsapp_page import describe, group_jobs, job_message, write_page


def post(text, author='Asha', **extra):
    return {'text': text, 'author': author, 'author_url': f'https://www.linkedin.com/in/{author.lower()}', 'link': 'https://x',
            'emails': ['hr@acme.com'], 'phones': [], 'message_on_linkedin': False, 'search_location': 'kerala', **extra}


class WhatsAppPageTest(unittest.TestCase):
    def test_finds_titles(self):
        for text, title in {
            "🚀 We're Hiring | Tech Associate | Kochi": 'Tech Associate',
            "We're Hiring | .NET Developer": '.NET Developer',
            'WE ARE HIRING – AREA SALES MANAGER': 'Area Sales Manager',
            'WE ARE HIRING!\nZONAL MANAGER\nAcme': 'Zonal Manager',
            'JOB VACANCY – MBA HR | THRISSUR': 'MBA HR',
            'WE ARE HIRING!\nWe want talented people!\nPosition: Data Analyst': 'Data Analyst',
            'Hiring: Python Developer\nRole: Individual Contributor': 'Python Developer',
            "Join our crew! We're Hiring an Events Coordinator! 🚢": 'Events Coordinator',
            'Know a fresher?\nAcme is hiring!\nSEO Executive': 'SEO Executive',
            '🚨 HIRING ALERT 🚨\nCALLING EVERYONE!\nHIRING: Quality Head, Acme': 'Quality Head, Acme',
            'WE ARE HIRING | BANKING OPPORTUNITIES!\nOpen Positions:\n* Loan Officer': 'Loan Officer',
            'We are hiring!': 'Job opening',
            'Career Opportunity | Reservations Executive': 'Reservations Executive',
            'Hiring F&B Manager for a leading hotel': 'F&B Manager',
            'My team at Acme is looking for a skilled Java Developer to join us': 'Java Developer',
        }.items():
            with self.subTest(text):
                self.assertEqual(describe({'text': text})['title'], title)

    def test_finds_details(self):
        job = describe({'text': 'Hiring: Tester\n**Company:** Acme Ltd\n📍 Location: Kochi, Kerala\n'
                                '💼 Experience: 2–4 Years | Openings: 5\n💰 Salary: ₹15,000 – ₹20,000 per month'})
        self.assertEqual(job, {'title': 'Tester', 'company': 'Acme Ltd', 'location': 'Kochi, Kerala',
                               'experience': '2–4 Years', 'salary': '₹15,000 – ₹20,000 per month'})
        job = describe({'text': 'Hiring: Tester\nLocation: As per requirement\nSalary: Attractive\nTrusted for 25 years'})
        self.assertEqual((job['location'], job['experience'], job['salary']), ('', '', ''))

    def test_message(self):
        _, _, jobs = group_jobs([post('Hiring: Tester', message_on_linkedin=True, phones=['9876543210'])])[0]
        self.assertEqual(job_message(jobs[0]), '*Tester*\n📩 hr@acme.com\n📞 9876543210\n'
                                               '💬 Message on LinkedIn: linkedin.com/in/asha\n👤 Posted by Asha')

    def test_groups_and_repeats(self):
        groups = group_jobs([post('Hiring: Hotel Manager'), post('Hiring: Tester'), post('Now hiring | TESTER', 'Ravi'),
                             post('Hiring: Clerk. DM me for a referral')])
        self.assertEqual([name for _, (name, _), _ in groups], ['Referrals', 'Hospitality', 'IT & Data'])
        self.assertEqual(groups[2][2][0]['authors'], ['Asha', 'Ravi'])

    def test_remote_jobs_come_first(self):
        groups = group_jobs([post('Hiring: Tester'), post('Hiring: Tester', search_location='remote india', emails=['a@b.co'])])
        self.assertEqual([place for place, _, _ in groups], ['remote india', 'kerala'])

    def test_page_escapes_posts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'page.html'
            self.assertEqual(write_page([post('Hiring: Tester\n<script>bad()</script>')], path, datetime(2026, 12, 22)), 1)
            page = path.read_text(encoding='utf-8')
        self.assertNotIn('<script>bad', page)
        self.assertIn('*KERALA JOBS | IT &amp; DATA*\n_22 December 2026_', page)


if __name__ == '__main__':
    unittest.main()
