import time
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class InternetSearch:
    """
    A simple wrapper that performs an internet search via a local web service
    and then retrieves the corresponding chat response from another local API.

    The original implementation had a recursive `check` method that could
    recurse indefinitely if the chat title never matched the query.  This
    version replaces that with a bounded retry loop, adds basic error handling,
    and includes type hints for clarity.
    """

    ENDPOINT = 3000
    API_ENDPOINT = 3001

    def __init__(self, query: str):
        self.query = query

    # --------------------------------------------------------------------- #
    # Helper methods
    # --------------------------------------------------------------------- #
    def format_query(self, query: str) -> str:
        """Convert a human‑readable query into a URL‑friendly format."""
        return query.replace(" ", "+")

    # --------------------------------------------------------------------- #
    # Public workflow methods
    # --------------------------------------------------------------------- #
    def search(self) -> None:
        """
        Launch a headless Chrome instance, navigate to the local search endpoint,
        and wait for the response element to appear.
        """
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        driver = webdriver.Chrome(options=options)

        try:
            url = (
                f"http://localhost:{self.ENDPOINT}"
                f"/?q={self.format_query(self.query)}&format=json"
            )
            print(f"Navigating to: {url}")
            driver.get(url)

            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".response-content"))
            )
            print("Search completed successfully")
        except Exception as e:  # pragma: no cover – defensive logging
            print(f"An error occurred during the search: {e}")
        finally:
            driver.quit()

    def fetch_id(self) -> tuple[int, str]:
        """
        Retrieve the most recent chat ID and its title from the API.

        Returns:
            A tuple ``(chat_id, chat_title)``.
        """
        api = f"http://localhost:{self.API_ENDPOINT}/api/chats/"
        try:
            response = requests.get(api, timeout=5)
            response.raise_for_status()
        except Exception as e:  # pragma: no cover – network failures
            raise RuntimeError(f"Failed to fetch chat list: {e}") from e

        data = response.json()
        if not data.get("chats"):
            raise RuntimeError("Chat list is empty or malformed")

        recent_chat = data["chats"][0]
        return recent_chat["id"], recent_chat["title"]

    def check(self, max_attempts: int = 5, delay: int = 10) -> int:
        """
        Poll the chat list until a chat with a title matching ``self.query`` is found.

        Args:
            max_attempts: Maximum number of polling attempts before giving up.
            delay: Seconds to wait between attempts.

        Returns:
            The matching ``chat_id``.

        Raises:
            RuntimeError: If the matching chat is not found within the allowed attempts.
        """
        attempts = 0
        while attempts < max_attempts:
            chat_id, chat_title = self.fetch_id()
            if chat_title == self.query:
                return chat_id
            attempts += 1
            print(
                f"Attempt {attempts}/{max_attempts}: chat title '{chat_title}' does not match query. "
                f"Retrying in {delay}s..."
            )
            time.sleep(delay)

        raise RuntimeError(
            f"Unable to find a chat matching query '{self.query}' after {max_attempts} attempts"
        )

    def process(self) -> str:
        """
        After a successful ``check`` call, fetch the chat messages and return the
        assistant's response (the second message in the list).

        Returns:
            The assistant's response text.

        Raises:
            RuntimeError: If the expected message structure is missing.
        """
        chat_id = self.check()
        url = f"http://localhost:{self.API_ENDPOINT}/api/chats/{chat_id}"
        try:
            raw_response = requests.get(url, timeout=5)
            raw_response.raise_for_status()
        except Exception as e:  # pragma: no cover – network failures
            raise RuntimeError(f"Failed to retrieve chat {chat_id}: {e}") from e

        data = raw_response.json()
        messages = data.get("messages", [])
        if len(messages) < 2:
            raise RuntimeError(
                f"Chat {chat_id} does not contain the expected assistant message"
            )
        return messages[1]["content"]

# ------------------------------------------------------------------------- #
# Convenience function
# ------------------------------------------------------------------------- #
def SEARCH(query: str) -> str:
    """
    High‑level helper that runs a search and returns the assistant's response.
    """
    search = InternetSearch(query)
    search.search()
    try:
        result = search.process()
    except Exception as e:  # pragma: no cover – defensive fallback
        print(f"Search processing failed: {e}")
        return "Mission failed to search"
    return result
