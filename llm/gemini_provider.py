import time

from google import genai
from google.genai import types
from google.genai import errors

from .base import BaseLLMProvider


class GeminiProvider(BaseLLMProvider):

    def __init__(self, api_key: str, model: str):

        self.model = model

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                api_version="v1beta"
            )
        )

    def generate(self, prompt: str) -> str:

        max_attempts = 4

        for attempt in range(max_attempts):

            try:

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt
                )

                if not response.text:

                    raise RuntimeError(
                        "Gemini returned an empty response."
                    )

                return response.text

            except errors.APIError as error:

                retryable_codes = [
                    429, 500, 502, 503, 504
                ]

                if (
                    error.code not in retryable_codes
                    or attempt == max_attempts - 1
                ):

                    raise

                wait_time = 5 * (2 ** attempt)

                print(
                    f"API error {error.code}. "
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)