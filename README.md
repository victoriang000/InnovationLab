# NCSL AI Legislation — Health Use

Responsive website that displays AI legislation data scraped from the [NCSL Artificial Intelligence Legislation Database](https://www.ncsl.org/financial-services/artificial-intelligence-legislation-database). Topic is fixed to **Health Use**; you select which of the **50 US states** to include. Results show **case number**, **title**, and **year**.

## Setup

1. **Python 3.10+** and **Chrome** (for Selenium) installed.

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the Flask app:
   ```bash
   python app.py
   ```

4. Open **http://127.0.0.1:5000** in your browser.

## Usage

- Use the **50 state checkboxes** to choose states (default: all selected).
- **Select all** / **Clear** to quickly change selection.
- Click **Search NCSL** to run the scraper with Topic = Health Use and the selected states. Results (case number, title, year) appear in the table below.

Scraping uses Selenium to submit the filters on the NCSL site and **BeautifulSoup** to parse the resulting table.
