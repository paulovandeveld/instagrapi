
import os
import sys
import json
import logging
from instagrapi import Client
from instagrapi.types import UserShort, DirectThread
from dotenv import load_dotenv

# --- Configuration ---
# The user whose DM thread you want to fetch
TARGET_USERNAME = "disgustingmoon"
# The file to save the thread data to
OUTPUT_JSON_FILE = f"dm_thread_{TARGET_USERNAME}.json"
# Session file to reuse login
SESSION_FILE = "session.json"
# Number of recent messages to fetch from the thread
MESSAGE_COUNT = 200

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def get_credentials():
    """Loads .env file and fetches Instagram credentials."""
    load_dotenv()
    username = os.getenv("INSTAGRAM_USERNAME")
    password = os.getenv("INSTAGRAM_PASSWORD")
    if not username or not password:
        logging.error("FATAL: Create a .env file and set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD.")
        sys.exit(1)
    return username, password

def main():
    """Main function to fetch and save a DM thread."""
    ig_username, ig_password = get_credentials()
    cl = Client()

    # Login using session file for persistence
    if os.path.exists(SESSION_FILE):
        try:
            cl.load_settings(SESSION_FILE)
            cl.login(ig_username, ig_password)
            cl.get_timeline_feed() # Check if session is valid
            logging.info(f"Logged in as '{ig_username}' using saved session.")
        except Exception as e:
            logging.warning(f"Could not reuse session: {e}. Logging in normally.")
            cl.login(ig_username, ig_password)
            cl.dump_settings(SESSION_FILE)
    else:
        cl.login(ig_username, ig_password)
        cl.dump_settings(SESSION_FILE)
        logging.info(f"Created new session file: {SESSION_FILE}")

    try:
        # 1. Get the target user's ID
        logging.info(f"Fetching user ID for '{TARGET_USERNAME}'...")
        user_info = cl.user_info_by_username(TARGET_USERNAME)
        user_id = user_info.pk
        logging.info(f"-> Found User ID: {user_id}")

        # 2. Find the thread with the target user
        logging.info("Searching for DM thread in your inbox...")
        thread_data = cl.direct_thread_by_participants(user_ids=[user_id])

        if not thread_data:
            logging.error(f"No DM thread found with user '{TARGET_USERNAME}'.")
            sys.exit(1)

        # The function returns a dict, not a DirectThread object.
        # We can use it directly for JSON serialization.
        thread_id = thread_data.get('id') or thread_data.get('thread_id', 'N/A')
        logging.info(f"Found thread with ID: {thread_id}. Saving messages...")

        # 3. Save the raw thread data to a JSON file
        logging.info(f"Saving thread data to {OUTPUT_JSON_FILE}...")

        with open(OUTPUT_JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(thread_data, f, indent=4, ensure_ascii=False)

        logging.info(f"Successfully saved DM thread data to {OUTPUT_JSON_FILE}")

    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()
