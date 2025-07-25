import re
from pathlib import Path
import subprocess
import json

# Define regex for emails and phone numbers
email_pattern = re.compile(r'[\w\.-]+@[\w\.-]+\.\w+')
phone_pattern = re.compile(r'\+?\d[\d\s\-\(\)]{8,}\d')

# Read the job listing file
with open("jobs_output.md", "r", encoding="utf-8") as file:
    content = file.read()

# Split postings based on "---"
postings = content.split('---')

# Filter postings with contact details
filtered_posts = []
for post in postings:
    if email_pattern.search(post) or phone_pattern.search(post):
        # Remove the '*Apply Here:* ...' line
        if email_pattern.search(post) or phone_pattern.search(post):
        # Remove 'Apply Here' and 'Show more'
            cleaned_post = re.sub(r'\*Apply Here:\*.*', '', post).strip()
            cleaned_post = re.sub(r'Show more', '', cleaned_post, flags=re.IGNORECASE)
            filtered_posts.append(cleaned_post)

# HTML boilerplate
html_content = """  
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Job Listings with Contact Info</title>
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
<h1>Job Posts with Contact Info</h1>
"""

# Add each post as an HTML block
for idx, post in enumerate(filtered_posts, 1):
    html_content += f"""
    <div class="job-card">
        <button class="copy-btn" onclick="copyToClipboard('post-{idx}')">Copy</button>
        <pre id="post-{idx}">{post}</pre>
    </div>
    """

# Close HTML
html_content += """
</body>
</html>
"""

# Write to file
output_path = Path("jobs_output.html")
output_path.write_text(html_content, encoding="utf-8")

print(f"✅ HTML file created: {output_path.resolve()}")