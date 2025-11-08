# Web Scraper: Quotes to Scrape

A Python web scraper that extracts quotes, authors, and tags from [quotes.toscrape.com](https://quotes.toscrape.com).  
The scraper handles pagination and saves the data to **CSV** and **JSON** formats.

## Features
- Scrapes all quotes across multiple pages.
- Extracts:
  - Quote text
  - Author
  - Tags
- Automatically retries failed requests (using `tenacity` with exponential backoff).
- Saves results to `outputs/quotes.csv` and `outputs/quotes.json`.
- Professional, portfolio-ready structure with dependencies and outputs.

## Installation
1. Clone the repository:
```bash
git clone https://github.com/yourusername/web-scraper.git
cd web-scraper