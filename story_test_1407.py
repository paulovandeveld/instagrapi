import os
import json
from dotenv import load_dotenv
from instagrapi import Client
from instagrapi.types import Story
import datetime

load_dotenv()

USERNAME = os.getenv("INSTAGRAM_USERNAME")
PASSWORD = os.getenv("INSTAGRAM_PASSWORD")
SESSION_FILE = "session.json"

cl = Client()

if os.path.exists(SESSION_FILE):
    cl.load_settings(SESSION_FILE)

cl.login(USERNAME, PASSWORD)
cl.dump_settings(SESSION_FILE)

print("Logged in successfully!")

user_id = cl.user_id
following = cl.user_following(user_id)

stories_data = []
all_stories_json = []

def dt_serializer(o):
    if isinstance(o, datetime.datetime):
        return o.isoformat()
    if hasattr(o, '__str__'):
        return str(o)
    raise TypeError(f'Object of type {o.__class__.__name__} is not JSON serializable')

for user in following.values():
    if len(stories_data) >= 20:
        break
    try:
        stories = cl.user_stories_v1(user.pk)
        if stories:
            for story in stories:
                if len(stories_data) >= 20:
                    break
                story_info = {
                    "publisher": user.username,
                    "media_type": story.media_type,
                    "taken_at": story.taken_at,
                }
                story_dict = story.model_dump()
                if story.medias:
                    for media_sticker in story.medias:
                        try:
                            media_info = cl.media_info_v1(media_sticker.media_pk)
                            media_sticker_dict = media_sticker.model_dump()
                            media_sticker_dict['media_info'] = media_info.model_dump()
                            comments = cl.media_comments(media_info.pk, 5)
                            media_sticker_dict['media_info']['comments'] = [c.model_dump() for c in comments if c.user.pk != user.pk]
                            # Replace the original media sticker with the enriched one
                            story_dict['medias'] = [media_sticker_dict if m.media_pk == media_sticker.media_pk else m.model_dump() for m in story.medias]
                        except Exception as e:
                            print(f"Could not enrich media for story {story.pk} from user {user.username}: {e}")

                stories_data.append(story_info)
                all_stories_json.append(story_dict)
    except Exception as e:
        print(f"Could not fetch stories for user {user.username}: {e}")

# Save all story data to a file
with open("stories.json", "w") as f:
    json.dump(all_stories_json, f, indent=4, default=dt_serializer)

# Print the table
print("| Publisher | Media Type | Taken At |")
print("|---|---|---|")
for story in stories_data:
    print(f"| {story['publisher']} | {story['media_type']} | {story['taken_at']} |")

