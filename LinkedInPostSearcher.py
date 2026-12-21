import logging
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from urllib.parse import urlencode
import time
from typing import Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LinkedInPostSearcher:
    """
    A class to search LinkedIn posts for references to a specific job URL and extract the sharer's profile URL.

    Args:
        chrome_executable_path (str): Path to the ChromeDriver executable.
        chrome_binary_location (str): Path to the Chrome binary.
        headless (bool): Whether to run the browser in headless mode.
        slow_mo (float): Delay to slow down execution and avoid detection.
        page_load_timeout (int): Timeout for page loading.
    """

    def __init__(
            self,
            chrome_executable_path: str = None,
            chrome_binary_location: str = None,
            headless: bool = True,
            slow_mo: float = 0.5,
            page_load_timeout: int = 20
    ):
        self.chrome_executable_path = chrome_executable_path
        self.chrome_binary_location = chrome_binary_location
        self.headless = headless
        self.slow_mo = slow_mo
        self.page_load_timeout = page_load_timeout
        self.driver = None

    def _initialize_driver(self) -> webdriver.Chrome:
        """Initialize a Selenium WebDriver instance."""
        options = Options()
        if self.headless:
            options.add_argument("--headless")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        if self.chrome_binary_location:
            options.binary_location = self.chrome_binary_location

        service = Service(executable_path=self.chrome_executable_path) if self.chrome_executable_path else Service()
        driver = webdriver.Chrome(service=service, options=options)
        driver.set_page_load_timeout(self.page_load_timeout)
        return driver

    def search_job_sharer(self, job_url: str) -> Optional[str]:
        """
        Search LinkedIn posts for the job URL with #hiring and return the sharer's profile URL.

        Args:
            job_url (str): The LinkedIn job URL to search for.

        Returns:
            Optional[str]: The profile URL of the sharer, or None if not found.
        """
        if not self.driver:
            self.driver = self._initialize_driver()

        try:
            # Construct the search URL for posts
            search_query = f'"{job_url}" #hiring'
            encoded_query = urlencode({'keywords': search_query})
            post_search_url = f"https://www.linkedin.com/search/results/content/?{encoded_query}"
            
            logger.debug(f"Searching posts for job: {job_url}")
            self.driver.get(post_search_url)
            time.sleep(self.slow_mo + 2)  # Wait for page load with buffer

            # Scroll to load more content
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # Find posts (adjust selector based on LinkedIn's structure)
            posts = self.driver.find_elements(By.CLASS_NAME, "search-result__content")
            for post in posts:
                post_text = post.text.lower()
                if "#hiring" in post_text and job_url in post_text:
                    try:
                        profile_link = post.find_element(By.XPATH, ".//a[contains(@href, '/in/')]").get_attribute("href")
                        if "linkedin.com/in/" in profile_link:
                            logger.debug(f"Found sharer profile: {profile_link}")
                            return profile_link
                    except Exception as e:
                        logger.debug(f"No profile link found in post: {e}")
                        continue
            
            logger.debug(f"No user posts found for {job_url} with #hiring")
            return None
        except Exception as e:
            logger.error(f"Error searching posts for {job_url}: {e}")
            return None
        finally:
            # Keep driver alive for reuse; close it manually or on script exit if needed
            pass

    def close(self):
        """Close the WebDriver instance."""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None