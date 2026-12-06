"""Retrieve official IMD heatwave criteria with page-level citations."""
from functools import lru_cache
from io import BytesIO
from time import time
from urllib.request import Request, urlopen

from pypdf import PdfReader

PDF = "https://mausam.imd.gov.in/pdfs/heatcolduser/FAQ_heat_wave.pdf"
SAVED = [
    "IMD considers station maxima starting at 40°C in plains and 30°C in hills. "
    "A departure of 4.5–6.4°C above normal meets the heatwave departure band, and above 6.4°C is severe. "
    "The absolute-maximum thresholds are 45°C and 47°C for heatwave and severe heatwave.",
    "Declaration requires qualifying readings at two stations in one meteorological subdivision on two "
    "consecutive days. Coastal criteria require a maximum of at least 37°C and a departure of at least 4.5°C.",
]


@lru_cache(maxsize=1)
def _pdf_pages(day):
    request = Request(PDF, headers={"User-Agent": "WeatherAgent/1.0"})
    with urlopen(request, timeout=10) as response:
        content = response.read(8_000_001)
    if len(content) > 8_000_000:
        raise ValueError("Unexpected document size")
    reader = PdfReader(BytesIO(content))
    pages = [reader.pages[i].extract_text() or "" for i in range(2)]
    if not all("heat" in page.lower() for page in pages):
        raise ValueError("The expected criteria pages could not be read")
    return pages


def heatwave_guidance():
    try:
        pages = _pdf_pages(int(time() // 86400))
        edition = "Official PDF"
    except Exception:
        # A blocked or revised PDF must not erase the provenance of the saved criteria.
        pages = SAVED
        edition = "Saved summary of the official PDF"
    return [{"page": i + 1, "source": f"{PDF}#page={i + 1}", "text": page[:5000], "edition": edition}
            for i, page in enumerate(pages)]
