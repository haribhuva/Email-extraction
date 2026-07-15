import os
import sys
import io
from PIL import Image
from google import genai
from google.oauth2 import service_account

from backend.constants import GEMINI_API
from backend.logger import logging
from backend.exception import MyException


class GeminiOCRClient:
    """Handles image-to-text extraction using the Google Gemini API.

    Supports two authentication modes:
        1. API Key (if GEMINI_API starts with 'AIza')
        2. Vertex AI via Service Account credentials (fallback)
    """

    def __init__(self):
        self.client = self._build_client()

    def _build_client(self) -> genai.Client:
        """Build and return a google-genai Client."""
        if GEMINI_API and str(GEMINI_API).startswith("AIza"):
            logging.info("GeminiOCRClient: Using API Key authentication.")
            return genai.Client(api_key=GEMINI_API)

        # Fallback: Vertex AI with Service Account
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        service_account_file = os.path.join(
            base_dir, "credentitals", "service_accont_key.json"
        )

        if not os.path.exists(service_account_file):
            raise MyException(
                f"Service account key not found at {service_account_file}", sys
            )

        creds = service_account.Credentials.from_service_account_file(
            service_account_file
        )
        logging.info(
            "GeminiOCRClient: Using Vertex AI authentication "
            f"(project={creds.project_id})."
        )
        return genai.Client(
            vertexai=True,
            project=creds.project_id,
            location="us-central1",
            credentials=creds,
        )

    def extract_text_from_image(self, image_bytes: bytes) -> str:
        """Extract text from raw image bytes using Gemini.

        Args:
            image_bytes: Raw bytes of a JPEG/PNG image.

        Returns:
            Extracted text string, or empty string on failure.
        """
        try:
            img = Image.open(io.BytesIO(image_bytes))
            response = self.client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[
                    img,
                    """
                    TASK: PHONE NUMBERS & EMAIL EXTRACTION FROM IMAGE
                    - Analyze the uploaded image and extract ONLY valid phone numbers and email addresses visible in the image.
                    
                    STRICT EXTRACTION RULES:
                    
                    1. Extract ONLY:
                       - Phone numbers (mobile, landline, office, fax)
                       - Email addresses
                    
                    2. DO NOT include:
                       - Names
                       - Job titles
                       - Company names
                       - Physical addresses
                       - Websites
                       - Social media handles
                       - Logos, icons, or decorative text
                    
                    3. Phone numbers:
                       - Must be clearly readable
                       - Preserve country codes and spacing as shown (e.g., +91, +44)
                       - Do NOT guess or infer missing digits
                    
                    4. Email addresses:
                       - Must be complete and valid (local@domain)
                       - Do NOT normalize or correct spelling
                    
                    5. If a phone number or email is unclear or partially visible, EXCLUDE it.
                    
                    OUTPUT FORMAT (MANDATORY):
                    - Output everything on a SINGLE LINE
                    - Separate entries using: comma + space
                    - List ALL phone numbers first, followed by email addresses
                    - NO labels
                    - NO explanations
                    - NO new lines
                    - NO trailing comma
                    
                    EMPTY RESULT RULE:
                    - If no valid phone numbers or email addresses are found, output NOTHING.
                    
                    OUTPUT EXAMPLE (STRUCTURE ONLY):
                    +<country_code> <number>, +<country_code> <number>, email@domain.com
                    
                    FAILURE CONDITIONS:
                    - Do NOT wrap output in JSON
                    - Do NOT add markdown
                    - Do NOT repeat instructions
                    - Do NOT add commentary or confidence notes
                    """,
                ],
            )
            return response.text if response.text else ""
        except Exception as e:
            logging.warning(f"GeminiOCRClient: Failed to extract text from image: {e}")
            return ""
