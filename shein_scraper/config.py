import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Scraper API configurations
SCRAPERAPI_KEY = os.getenv("SCRAPERAPI_KEY", "")
SCRAPERAPI_URL = os.getenv("SCRAPERAPI_URL", "http://api.scraperapi.com")

# Ensure defaults are correct
if not SCRAPERAPI_KEY:
    # Check if a fallback key is defined in the script context (as a fallback)
    SCRAPERAPI_KEY = "7738292ff535097d9640f44d0152dbae"
