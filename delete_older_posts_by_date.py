import re
from datetime import datetime

# --- Step 1: User Input ---
cutoff_str = input("Enter cutoff date (YYYY-MM-DD): ").strip()
cutoff_date = datetime.strptime(cutoff_str, "%Y-%m-%d")

# --- Step 2: Load file ---
file_path = "jobs_output.md"
with open(file_path, "r", encoding="utf-8") as file:
    content = file.read()

# --- Step 3: Split into posts ---
posts = content.split('---')

# --- Step 4: Filter posts ---
def get_post_date(post):
    match = re.search(r'\*Posted:\*\s*(\d{2}/\d{2}/\d{4})', post)
    if not match:
        return None
    return datetime.strptime(match.group(1), "%m/%d/%Y")

filtered_posts = []
for post in posts:
    post = post.strip()
    post_date = get_post_date(post)
    if post_date and post_date >= cutoff_date:
        filtered_posts.append(post)

# --- Step 5: Write back the cleaned file ---
with open(file_path, "w", encoding="utf-8") as file:
    file.write('\n\n---\n\n'.join(filtered_posts))

print(f"✅ {len(filtered_posts)} posts retained. Older posts deleted.")