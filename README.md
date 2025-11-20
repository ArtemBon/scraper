# Web Scraper Generator

Automatic system for generating website scrapers using LLM.

## How It Works

### Step 1: Generate Rules (analyze_website.py)

Analyzes the website and creates scraper rules:

```bash
# Edit BASE_URL in .env file
python analyze_website.py
```

**Result:** Rules file saved to `scrapers/rules/<site_name>.json`

Rules contain:
- Single articles
- Article lists with pagination
- Article lists without pagination
- CSS selectors for content extraction

### Step 2: Generate Scraper (generate_scraper.py)

Uses LLM to create Python scraper based on rules:

```bash
python generate_scraper.py scrapers/rules/www.example.com.json
```

**Result:** Ready scraper saved to `scrapers/scraper_<site_name>.py`

### Step 3: Run Scraper

Run the generated scraper:

```bash
python scrapers/scraper_wwww.example.com.py
```

**Result:** JSON with all collected articles output to stdout

## Project Structure

```
.
├── analyze_website.py            # Step 1: Generate rules
├── generate_scraper.py           # Step 2: Generate scraper
├── scrapers/
│   ├── rules/
│   │   └── www.example.com.json     # Site rules
│   └── scraper_www.example.com.py   # Generated scraper
└── README_SCRAPER.md            # This documentation
```

## Complete Process Example

```bash
# 1. Generate rules
python analyze_website.py

# 2. Create scraper
python generate_scraper.py scrapers/rules/www.example.com.json

# 3. Run scraper
python scrapers/scraper_www.example.com.py > articles.json
```

## Requirements

```bash
pip install -r requirements.txt
```

Required packages:
- requests
- beautifulsoup4
- python-dotenv

## Configuration

All settings are in the `.env` file:

- **MAX_DEPTH** - site crawl depth (default: 2)
- **BASE_URL** - site URL to analyze
- **GEMINI_API_KEY** - Gemini API key (required)
