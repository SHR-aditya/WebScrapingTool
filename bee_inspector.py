
import requests
from bs4 import BeautifulSoup
from pathlib import Path

URL = (
    "https://beeindia.gov.in/show_content.php?"
    "lang=1&level=0&ls_id=120&lid=298"
)

TARGETS = [
    "Notice for extension",
    "Public Notice for Electric Cooking",
    "Letter for Submission of Applications"
]

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

try:
    response = requests.get(URL, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    print("Status Code:", response.status_code)
    print("Website Title:", soup.title.get_text(strip=True)
          if soup.title else "Not found")

    # Save the complete HTML for further analysis
    html_file = DATA_DIR / "bee_announcements.html"

    html_file.write_bytes(response.content)

    print("\nHTML saved:", html_file)

    # Inspect the parent elements of actual announcements
    for target in TARGETS:

        print("\n" + "=" * 60)
        print("Searching for:", target)
        print("=" * 60)

        matches = [
            link
            for link in soup.find_all("a", href=True)
            if target.lower() in
            link.get_text(" ", strip=True).lower()
        ]

        if not matches:
            print("Announcement not found.")
            continue

        for link in matches:

            print("\nTitle:", link.get_text(" ", strip=True))
            print("Href:", link["href"])

            print("\nHTML Parent Structure:")

            for level, parent in enumerate(link.parents):

                if level >= 10:
                    break

                print(
                    f"Level {level + 1}: "
                    f"Tag={parent.name}, "
                    f"ID={parent.get('id', 'None')}, "
                    f"Class={parent.get('class', [])}"
                )

    print("\nInspection completed.")

except requests.RequestException as error:
    print("Error:", error)
