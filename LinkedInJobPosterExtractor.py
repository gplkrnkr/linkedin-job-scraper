from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from concurrent.futures import ThreadPoolExecutor
from linkedin_jobs_scraper.utils.logger import debug, info, warn, error
import traceback

class LinkedInJobPosterExtractor:
    def __init__(
            self,
            chrome_executable_path: str = None,
            chrome_binary_location: str = None,
            chrome_options: Options = None,
            headless: bool = True,
            max_workers: int = 2,
            slow_mo: float = 0.5,
            page_load_timeout=20):

        # Validate inputs
        if chrome_executable_path and not isinstance(chrome_executable_path, str):
            raise ValueError('chrome_executable_path must be a string')

        if chrome_binary_location and not isinstance(chrome_binary_location, str):
            raise ValueError('chrome_binary_location must be a string')

        if chrome_options and not isinstance(chrome_options, Options):
            raise ValueError('chrome_options must be an instance of selenium.webdriver.chrome.options.Options')

        if not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError('max_workers must be a positive integer')

        if (not isinstance(slow_mo, (int, float))) or slow_mo < 0:
            raise ValueError('slow_mo must be a positive number')

        # Store parameters
        self.chrome_executable_path = chrome_executable_path
        self.chrome_binary_location = chrome_binary_location
        self.chrome_options = chrome_options or Options()
        self.headless = headless
        self.slow_mo = slow_mo
        self.page_load_timeout = page_load_timeout

        # Apply headless mode if specified
        if self.headless:
            self.chrome_options.add_argument("--headless")

        # Thread pool for multi-threaded execution
        self._pool = ThreadPoolExecutor(max_workers=max_workers)

    def build_driver(self):
        """Initialize and return a Selenium WebDriver instance."""
        try:
            driver = webdriver.Chrome(options=self.chrome_options)
            driver.set_page_load_timeout(self.page_load_timeout)
            return driver
        except Exception as e:
            error(f"Error initializing WebDriver: {e}")
            raise e

    def get_job_poster(self, job_url):
        """
        Extract job poster details from a LinkedIn job or user post.
        :param job_url: LinkedIn job post URL
        :return: Dict with job poster's name, title, and profile URL, or None if not found
        """
        driver = None
        try:
            driver = self.build_driver()
            driver.get(job_url)

            # Check if this is a "User Post" (not a job listing)
            try:
                poster_element = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "a.feed-shared-actor__name"))
                )
                job_poster = {
                    "name": poster_element.text.strip(),
                    "profile_url": poster_element.get_attribute("href")
                }
                return job_poster
            except:
                warn(f"No user poster found for {job_url}. It may be a job listing without recruiter details.")
                return None

        except Exception as e:
            warn(f"Error extracting job poster details: {e}")
            return None

        finally:
            if driver:
                driver.quit()

    def close(self):
        """Shuts down the thread pool and releases resources."""
        self._pool.shutdown(wait=True)
        info("LinkedInJobPosterExtractor closed.")
