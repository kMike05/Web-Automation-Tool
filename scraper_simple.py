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


def scrape_website_simple(url, settings):
    """
    Simple web scraping with a visible Chrome browser.
    Opens a fresh Chrome window and scrolls step by step.
    """
    driver = None
    scraped_data = []

    try:
        # Setup Chrome options for visible scraping
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1280,800')

        # ✅ Use a fresh Chrome profile so it doesn’t touch your normal browser
        chrome_options.add_argument(f"--user-data-dir={tempfile.mkdtemp()}")

        # ✅ Path to your ChromeDriver
        service = Service("C:/tools/Chromedriver/chromedriver.exe")

        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.implicitly_wait(10)

        logging.info(f"Starting to scrape: {url}")
        driver.get(url)

        # Wait for the page to load
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )

        logging.info(f"Active window URL: {driver.current_url}")
        time.sleep(2)  # brief pause so you can see the page open

        # ✅ Live auto-scrolling
        if settings.get('auto_scroll', True):
            perform_auto_scroll(driver, settings)

        # Extraction
        html_content = driver.page_source
        soup = BeautifulSoup(html_content, 'html.parser')

        if settings.get('extract_text', True):
            scraped_data.extend(extract_text_content(soup))
        if settings.get('extract_links', True):
            scraped_data.extend(extract_links(soup, url))
        if settings.get('extract_images', True):
            scraped_data.extend(extract_images(soup, url))
        if settings.get('extract_headings', True):
            scraped_data.extend(extract_headings(soup))

        logging.info(f"Scraping completed. Extracted {len(scraped_data)} items.")

    except TimeoutException:
        logging.error("Timeout waiting for page to load")
        raise Exception("Timeout waiting for page to load")
    except WebDriverException as e:
        logging.error(f"WebDriver error: {str(e)}")
        raise Exception(f"Browser error: {str(e)}")
    except Exception as e:
        logging.error(f"Error during scraping: {str(e)}")
        raise
    finally:
        if driver:
            input("Press Enter to close the browser...")  # <-- wait for you
            driver.quit()

    return scraped_data


def perform_auto_scroll(driver, settings):
    """Scroll down visibly step by step with pauses"""
    scroll_distance = settings.get('scroll_distance', 800)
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
