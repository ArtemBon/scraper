#!/usr/bin/env python3
import os
import sys
import json
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def load_rules(rules_file):
  """Loads rules from JSON file"""
  with open(rules_file, "r", encoding="utf-8") as f:
    return json.load(f)

def generate_scraper_code(rules):
  """Asks LLM to generate scraper code based on rules"""

  prompt = f"""You are an expert Python developer. Generate a complete, working web scraper based on the following configuration.

REQUIREMENTS:
1. Use requests and BeautifulSoup4 libraries
2. The scraper should NOT use any LLM/AI APIs
3. Implement all task types from the configuration
4. Handle errors gracefully
5. Output final results as JSON to stdout
6. Use 2-space indentation
7. Include minimal comments only where necessary

TASK TYPES TO IMPLEMENT:
- scrape_single_article: Fetch single article page and extract content using selectors
- scrape_list_no_pagination: Fetch page with article list, extract all article links, follow them
- scrape_list_with_pagination: Iterate through pages using pagination pattern, extract article links from each page, follow them

IMPORTANT NOTES:
1. The pagination url_pattern contains "{{page}}" placeholder (with double curly braces)
2. When replacing, use: url_pattern.replace("{{{{page}}}}", str(page_num))
3. Make sure final URLs are properly formatted without extra spaces or %20 encoding
4. Strip any whitespace from URLs before making requests

CONFIGURATION:
{json.dumps(rules, indent=2, ensure_ascii=False)}

Generate a complete Python script that:
1. Defines a main() function
2. Processes all tasks from the configuration
3. Collects all articles into a list
4. Prints final JSON with all collected articles at the end

Return ONLY the Python code, no explanations or markdown code blocks."""

  try:
    response = requests.post(
      "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent",
      headers={"Content-Type": "application/json"},
      params={"key": os.getenv("GEMINI_API_KEY")},
      json={
        "contents": [
          {
            "role": "user",
            "parts": [
              {
                "text": prompt
              }
            ]
          }
        ]
      },
      timeout=200
    )

    data = response.json()
    code = data["candidates"][0]["content"]["parts"][0]["text"]

    # Remove markdown code blocks if present
    if code.startswith("```python"):
      code = code.split("```python", 1)[1]
      code = code.rsplit("```", 1)[0]
    elif code.startswith("```"):
      code = code.split("```", 1)[1]
      code = code.rsplit("```", 1)[0]

    return code.strip()

  except Exception as e:
    print(f"Error generating scraper: {e}")
    return None

def save_scraper(code, site_name):
  """Saves scraper code to file"""
  os.makedirs("scrapers", exist_ok=True)
  scraper_path = f"scrapers/scraper_{site_name}.py"

  with open(scraper_path, "w", encoding="utf-8") as f:
    f.write(code)

  # Make file executable
  os.chmod(scraper_path, 0o755)

  return scraper_path

if __name__ == "__main__":
  if len(sys.argv) < 2:
    print("Usage: python generate_scraper.py <rules_file>")
    print("Example: python generate_scraper.py scrapers/rules/www.example.com.json")
    sys.exit(1)

  rules_file = sys.argv[1]

  if not os.path.exists(rules_file):
    print(f"Error: Rules file not found: {rules_file}")
    sys.exit(1)

  print("Loading rules...")
  rules = load_rules(rules_file)

  print(f"Generating scraper for: {rules['site']['base_url']}")
  print(f"Tasks to implement: {len(rules['tasks'])}")

  print("\nGenerating scraper code with LLM...")
  code = generate_scraper_code(rules)

  if not code:
    print("Failed to generate scraper code")
    sys.exit(1)

  # Extract site name from rules file path
  site_name = os.path.basename(rules_file).replace(".json", "")

  print("\nSaving scraper...")
  scraper_path = save_scraper(code, site_name)

  print("\n" + "="*50)
  print("SCRAPER GENERATED SUCCESSFULLY")
  print("="*50)
  print(f"Scraper saved to: {scraper_path}")
  print(f"\nTo run the scraper:")
  print(f"  python {scraper_path}")
