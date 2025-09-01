import os
import uuid
from dotenv import load_dotenv
from instagrapi import Client
from instagrapi.utils import json_value

# --- Configuration ---
load_dotenv()
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME")
INSTAGRAM_PASSWORD = os.getenv("INSTAGRAM_PASSWORD")
SESSION_FILE = "session.json"

def reply_to_story(cl: Client, story_pk: str, story_owner_id: str, text: str):
    """
    Replies to a story by sending a 'reel_share' broadcast.
    This replicates the behavior of the Instagram web client.
    """
    try:
        # The instagrapi library can find the thread_id automatically
        # if we provide the user_id. Let's find the thread first.
        thread = cl.direct_thread_by_participants([story_owner_id])
        thread_id = json_value(thread, 'thread', 'thread_id')
        
        if not thread_id:
            raise Exception("Failed to find thread_id for the given user. A DM thread may not exist yet.")

        print(f"Found thread_id: {thread_id}")

        # Construct the payload for the reel_share endpoint
        media_id = f"{story_pk}_{story_owner_id}"
        client_context = str(uuid.uuid4())
        
        data = {
            'action': 'send_item',
            'client_context': client_context,
            'media_id': media_id,
            'reel_id': story_owner_id,
            'text': text,
            'thread_id': thread_id
        }

        print(f"Sending reply with payload: {data}")

        # Use the internal private_request to replicate the captured call
        # The library will handle signing the request.
        result = cl.private_request(
            'direct_v2/threads/broadcast/reel_share/',
            data=cl.with_default_data(data)
        )
        
        print("API Call Result:", result)
        return result.get('status') == 'ok'

    except Exception as e:
        print(f"An error occurred while replying: {e}")
        return False


def main():
    """Main function to test the story reply."""
    # --- IMPORTANT: REPLACE WITH A REAL STORY TO TEST ---
    # You need the story's PK and the owner's user ID (PK).
    # You can get these from your stories.json file or by other means.
    TEST_STORY_PK = "3686246401215370900"  # e.g., "3686246401215370900"
    TEST_STORY_OWNER_ID = "48145199797" # e.g., "48145199797"
    TEST_MESSAGE = "Amém!"
    # ----------------------------------------------------

    if TEST_STORY_PK == "STORY_PK_HERE" or TEST_STORY_OWNER_ID == "OWNER_ID_HERE":
        print("Please edit the reply_story.py script and replace the placeholder values for TEST_STORY_PK and TEST_STORY_OWNER_ID.")
        return

    cl = Client()
    try:
        if os.path.exists(SESSION_FILE):
            print("Loading session from file...")
            cl.load_settings(SESSION_FILE)
        
        print("Logging into Instagram...")
        cl.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
        cl.dump_settings(SESSION_FILE)
        print("Login successful.")

        print("\nAttempting to reply to story...")
        success = reply_to_story(cl, TEST_STORY_PK, TEST_STORY_OWNER_ID, TEST_MESSAGE)

        if success:
            print("\n✅ Successfully sent a reply to the story.")
        else:
            print("\n❌ Failed to send a reply to the story.")

    except Exception as e:
        print(f"An overall error occurred: {e}")

if __name__ == "__main__":
    main()
