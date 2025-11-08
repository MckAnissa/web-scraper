#!/usr/bin/env python3
"""
A polite, robust scraper for quotes.toscrape.com.
Saves results to CSV and SQLite.
"""

import time
import random
import csv
import sqlite3
import logging
from urllib.parse import urljoin, urlparse
import urllib.robotparser as robotparser

import requests
from bs4 import BeautifulSoup
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

# Configuration
BASE_URL = "https://quotes.toscrape.com/"
START_PATH = ""
USER_AGENT = "AnissaBot/1.0 (+https://example.invalid) - Learning scraper (polite)."
OUTPUT_CSV = "quotes.csv"
OUTPUT_SQLITE = "quotes.db"
MIN_DELAY = 1.0    # seconds
MAX_DELAY = 3.0
MAX_RETRIES = 3

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)


def can_fetch(url, user_agent=USER_AGENT):
    """Check robots.txt for permission to fetch the URL."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = robotparser.RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        allowed = rp.can_fetch(user_agent, url)
        if not allowed:
            logger.warning("robots.txt disallows fetching %s", url)
        return allowed
    except Exception as e:
        logger.warning("Could not fetch/parse robots.txt (%s). Proceeding cautiously. Error: %s", robots_url, e)
        # If robots.txt cannot be fetched, we choose to proceed but stay polite.
        return True


def random_delay():
    """Polite, randomized delay between requests."""
    delay = random.uniform(MIN_DELAY, MAX_DELAY)
    jitter = random.uniform(0, 0.5)
    time.sleep(delay + jitter)


def get_session():
    """Create a requests.Session with headers and reasonable timeouts."""
    s = requests.Session()
    s.headers.update({
        "User-Agent": USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
    })
    return s


@retry(wait=wait_exponential(multiplier=1, min=1, max=10),
       stop=stop_after_attempt(MAX_RETRIES),
       retry=retry_if_exception_type((requests.exceptions.RequestException,)))
def fetch_url(session, url):
    """Fetch a URL with retries and timeout."""
    resp = session.get(url, timeout=10)
    resp.raise_for_status()
    return resp.text


def parse_quotes_from_page(html, base_url=BASE_URL):
    """Return list of dicts: [{'text':..., 'author':..., 'tags':[...]}] and next_page_path or None."""
    soup = BeautifulSoup(html, "lxml")
    quotes = []
    for q in soup.select("div.quote"):
        text_el = q.select_one("span.text")
        author_el = q.select_one("small.author")
        tags_el = q.select("div.tags a.tag")
        text = text_el.get_text(strip=True) if text_el else ""
        author = author_el.get_text(strip=True) if author_el else ""
        tags = [t.get_text(strip=True) for t in tags_el] if tags_el else []
        quotes.append({"text": text, "author": author, "tags": tags})

    # pagination
    next_link = soup.select_one("li.next a")
    next_path = next_link["href"] if next_link else None
    if next_path:
        next_url = urljoin(base_url, next_path)
    else:
        next_url = None

    return quotes, next_url


def save_to_csv(rows, csv_path=OUTPUT_CSV):
    """Append rows to CSV (creates header if missing)."""
    header = ["text", "author", "tags"]
    try:
        with open(csv_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            # write header if file is empty
            f.seek(0)
            if f.tell() == 0:
                writer.writerow(header)
            for r in rows:
                writer.writerow([r["text"], r["author"], ";".join(r["tags"])])
    except Exception as e:
        logger.exception("Failed to write CSV: %s", e)


def init_sqlite(db_path=OUTPUT_SQLITE):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS quotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        text TEXT NOT NULL,
        author TEXT,
        tags TEXT
    )
    """)
    conn.commit()
    return conn


def save_to_sqlite(conn, rows):
    cur = conn.cursor()
    for r in rows:
        try:
            cur.execute("INSERT INTO quotes (text, author, tags) VALUES (?, ?, ?)",
                        (r["text"], r["author"], ",".join(r["tags"])))
        except sqlite3.IntegrityError:
            logger.debug("Skipping duplicate")
    conn.commit()


def main():
    start_url = urljoin(BASE_URL, START_PATH)
    if not can_fetch(start_url):
        logger.error("Robots.txt disallows scraping the target. Exiting.")
        return

    session = get_session()
    conn = init_sqlite()

    next_url = start_url
    pages = 0
    all_rows = 0

    while next_url:
        pages += 1
        logger.info("Fetching page %d: %s", pages, next_url)
        try:
            html = fetch_url(session, next_url)
        except requests.exceptions.RequestException as e:
            logger.error("Failed to fetch %s: %s", next_url, e)
            break

        quotes, next_url = parse_quotes_from_page(html, base_url=BASE_URL)
        if not quotes:
            logger.info("No quotes parsed on page, stopping.")
            break

        save_to_csv(quotes)
        save_to_sqlite(conn, quotes)
        all_rows += len(quotes)
        logger.info("Saved %d quotes (total %d).", len(quotes), all_rows)

        # be polite
        random_delay()

    conn.close()
    logger.info("Finished. Scraped %d pages and %d quotes.", pages, all_rows)


if __name__ == "__main__":
    main()
