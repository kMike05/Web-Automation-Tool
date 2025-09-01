import time
import logging
import tempfile
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import trafilatura


def scrape_website_advanced(url, settings):
    """
    Advanced web scraping with visual browser and enhanced content extraction.
    Returns a list of scraped data items.
    """
    driver = None
    scraped_data = []

    try:
        # Setup Chrome options for visual scraping
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        )

        # ✅ Use a fresh Chrome profile so it doesn’t touch your normal browser
        chrome_options.add_argument(f"--user-data-dir={tempfile.mkdtemp()}")

        # ✅ Path to your ChromeDriver
        service = Service("C:/tools/Chromedriver/chromedriver.exe")

        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        driver.implicitly_wait(10)

        logging.info(f"Starting advanced scrape: {url}")
        driver.get(url)

        # Wait for the page to load
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(2)

        # ✅ Live auto-scrolling
        if settings.get('auto_scroll', True):
            perform_auto_scroll(driver, settings)

        # Extraction
        html_content = driver.page_source
        soup = BeautifulSoup(html_content, 'html.parser')

        # Use trafilatura for cleaner text extraction
        downloaded = trafilatura.extract(html_content)
        if downloaded:
            scraped_data.append({'data_type': 'article_text', 'content': downloaded})

        if settings.get('extract_text', True):
            scraped_data.extend(extract_text_content(soup))
        if settings.get('extract_links', True):
            scraped_data.extend(extract_links(soup, url))
        if settings.get('extract_images', True):
            scraped_data.extend(extract_images(soup, url))
        if settings.get('extract_headings', True):
            scraped_data.extend(extract_headings(soup))

        logging.info(f"Advanced scraping completed. Extracted {len(scraped_data)} items.")

    except TimeoutException:
        logging.error("Timeout waiting for page to load")
        raise Exception("Timeout waiting for page to load")
    except WebDriverException as e:
        logging.error(f"WebDriver error: {str(e)}")
        raise Exception(f"Browser error: {str(e)}")
    except Exception as e:
        logging.error(f"Error during advanced scraping: {str(e)}")
        raise
    finally:
        if driver:
            input("Press Enter to close the browser...")  # <-- wait for you
            driver.quit()

    return scraped_data


def perform_auto_scroll(driver, settings):
    """Scroll down visibly step by step with pauses"""
    scroll_distance = settings.get('scroll_distance', 1000)
    pause_interval = settings.get('pause_interval', 2.0)
    max_scrolls = settings.get('max_scrolls', 10)

    for i in range(max_scrolls):
        logging.info(f"Scrolling step {i+1}/{max_scrolls}")
        driver.execute_script(f"window.scrollBy(0, {scroll_distance});")
        time.sleep(pause_interval)


def extract_text_content(soup):
    """Extract text content (paragraphs only for simplicity)"""
    text_data = []
    for p in soup.find_all('p'):
        text = p.get_text(strip=True)
        if text and len(text) > 20:
            text_data.append({'data_type': 'text', 'content': text})
    return text_data


def extract_links(soup, base_url):
    """Extract links from the page"""
    link_data = []
    for link in soup.find_all('a', href=True):
        href = urljoin(base_url, link['href'])
        text = link.get_text(strip=True)
        link_data.append({'data_type': 'link', 'content': text or href, 'url': href})
    return link_data


def extract_images(soup, base_url):
    """Extract images from the page"""
    image_data = []
    for img in soup.find_all('img', src=True):
        src = urljoin(base_url, img['src'])
        alt = img.get('alt', '')
        image_data.append({'data_type': 'image', 'content': alt, 'url': src})
    return image_data


def extract_headings(soup):
    """Extract headings h1–h6"""
    heading_data = []
    for level in range(1, 7):
        for h in soup.find_all(f'h{level}'):
            text = h.get_text(strip=True)
            if text:
                heading_data.append({'data_type': f'heading_h{level}', 'content': text})
    return heading_data
