from dotenv import load_dotenv
from imagekitio import ImageKit
import os

load_dotenv()

IMAGEKIT_PRIVATE_KEY = os.getenv("IMAGEKIT_PRIVATE_KEY")
URL_ENDPOINT = os.getenv("IMAGEKIT_URL")

# Fail fast at startup instead of failing on the first upload request, so
# misconfiguration is obvious immediately rather than surfacing as a
# confusing 500 error later.
missing = [
    name
    for name, value in [
        ("IMAGEKIT_PRIVATE_KEY", IMAGEKIT_PRIVATE_KEY),
        ("IMAGEKIT_URL", URL_ENDPOINT),
    ]
    if not value
]
if missing:
    raise RuntimeError(
        f"Missing required environment variable(s): {', '.join(missing)}. "
        "Add them to your .env file."
    )

imagekit = ImageKit(
    private_key=IMAGEKIT_PRIVATE_KEY,
    base_url=os.getenv("IMAGEKIT_API_BASE_URL") or None,
)