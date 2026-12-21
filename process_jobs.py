import re
from bs4 import BeautifulSoup

def summarize_description(description):
    key_sections = [
        "Key Responsibilities",
        "Required Skills & Qualifications",
        "Requirements",
        "Qualifications",
        "Skills",
        "Experience",
        "Education",
        "Roles & Responsibilities"
    ]
    
    summary = ""
    for section in key_sections:
        if section in description:
            # Extract the content of the section
            section_content = description.split(section)[1].split("\n\n")[0]
            summary += f"*{section}:*\n{section_content}\n\n"
            
    if not summary:
        # if no key sections are found, return the first 4 lines of the description.
        return "\n".join(description.split("\n")[:4])

    return summary

def process_jobs():
    with open("jobs_output.html", "r", encoding="utf-8") as f:
        html_content = f.read()

    soup = BeautifulSoup(html_content, "html.parser")
    job_cards = soup.find_all("div", class_="job-card")

    whatsapp_jobs_html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>WhatsApp Job Listings</title>
    <style>
        body { font-family: Arial, sans-serif; padding: 20px; background: #f7f9fc; }
        .job-card { background: white; border: 1px solid #ddd; padding: 16px; margin-bottom: 20px; border-radius: 8px; position: relative; }
        button.copy-btn { position: absolute; top: 16px; right: 16px; padding: 6px 10px; font-size: 12px; cursor: pointer; background: #007bff; color: white; border: none; border-radius: 4px; }
        pre { white-space: pre-wrap; word-wrap: break-word; }
    </style>
    <script>
        function copyToClipboard(id) {
            const text = document.getElementById(id).innerText;
            navigator.clipboard.writeText(text).then(() => {
                alert("Copied to clipboard!");
            }, err => {
                alert("Failed to copy.");
            });
        }
    </script>
</head>
<body>
<h1>WhatsApp Friendly Job Posts</h1>
"""

    processed_jobs = set()
    post_id_counter = 1

    for job_card in job_cards:
        job_text = job_card.find("pre").get_text()

        # Check for contact information
        email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', job_text)
        phone_match = re.search(r'(\+?\d{1,4}?[-.\s]?)?(\(\?\d{1,3}?\)?[-.\s]?)?[\d\s-]{7,}', job_text)

        if email_match or phone_match:
            # Check for application keywords
            application_keywords = ["apply", "send", "share", "contact", "reach", "mail", "call", "whatsapp", "send your resume", "send your cv"]
            if any(keyword in job_text.lower() for keyword in application_keywords):
                # Exclude accommodation requests
                if "accommodation" in job_text.lower() and "request" in job_text.lower():
                    continue

                # Extract job details
                role_match = re.search(r'\*Role:\*\s*(.*?)\n', job_text)
                company_match = re.search(r'\*Company:\*\s*(.*?)\n', job_text)
                location_match = re.search(r'\*Location:\*\s*(.*?)\n', job_text)
                job_description_match = re.search(r'\*Job Description:\*\s*(.*)', job_text, re.DOTALL)

                role = role_match.group(1).strip() if role_match else "N/A"
                company = company_match.group(1).strip() if company_match else "N/A"
                location = location_match.group(1).strip() if location_match else "N/A"
                job_description = job_description_match.group(1).strip() if job_description_match else "N/A"

                # Simple duplicate check
                job_identifier = (role, company, location)
                if job_identifier in processed_jobs:
                    continue
                processed_jobs.add(job_identifier)

                # Summarize the job description
                summary = summarize_description(job_description)

                # Rewrite in WhatsApp-friendly format
                whatsapp_job_post = f"""
<div class=\"job-card\">
    <button class=\"copy-btn\" onclick=\"copyToClipboard('post-{post_id_counter}')\">Copy</button>
    <pre id=\"post-{post_id_counter}\">
*📢 Job Opportunity!* 

*👨‍💻 Role:* *{role}*
*🏢 Company:* {company}
*📍 Location:* {location}

*📝 Summary:*
{summary}

*✉️ How to Apply:*
{email_match.group(0) if email_match else ""}
{phone_match.group(0) if phone_match else ""}

#job #hiring #{role.replace(" ", "")} #{company.replace(" ", "")} #{location.split(",")[0].replace(" ", "")}
    </pre>
</div>
"""
                whatsapp_jobs_html += whatsapp_job_post
                post_id_counter += 1

    whatsapp_jobs_html += """
</body>
</html>
"""

    with open("whatsapp_jobs.html", "w", encoding="utf-8") as f:
        f.write(whatsapp_jobs_html)

if __name__ == "__main__":
    process_jobs()