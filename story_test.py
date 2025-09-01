import os
import json
from dotenv import load_dotenv
from instagrapi import Client
from instagrapi.types import Story
import datetime
from moviepy.editor import VideoFileClip
from tqdm import tqdm

load_dotenv()

USERNAME = os.getenv("INSTAGRAM_USERNAME")
PASSWORD = os.getenv("INSTAGRAM_PASSWORD")
SESSION_FILE = "session.json"

# Users to exclude from processing
BLACKLISTED_USERS = ['jeovago_', 'cesar.mariusso', 'markkzin_', 'dontcallmemendes', '_gpompeu_', 'unknowbeh', 'kaique_afonso', 'dy_aladdin', 
                     '_aconimi', 'sergiosilveiraribeiro', 'ux.leticia', 'roberto_jacare', 'vini.evans', 'mohindi', 'freedfogaca', 'waacastro',
                     'djfilipeikis', 'jeova.teixeiraguimaraes']

# Create media directory if it doesn't exist
MEDIA_FOLDER = "media"
if not os.path.exists(MEDIA_FOLDER):
    os.makedirs(MEDIA_FOLDER)

cl = Client()

if os.path.exists(SESSION_FILE):
    cl.load_settings(SESSION_FILE)

cl.login(USERNAME, PASSWORD)
cl.dump_settings(SESSION_FILE)

print("Logged in successfully!")

user_id = cl.user_id

# Fetch recent DMs to identify interacted users
interacted_users = set()
five_days_ago = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=5)
try:
    threads = cl.direct_threads(amount=200)  # Fetch a good number of recent threads
    for thread in threads:
        if thread.last_activity_at.replace(tzinfo=datetime.timezone.utc) > five_days_ago:
            for user in thread.users:
                if user.pk != user_id:
                    interacted_users.add(user.pk)
except Exception as e:
    print(f"Could not fetch direct messages: {e}")

print(f"Found {len(interacted_users)} recently interacted users.")

following = cl.user_following(user_id)
all_stories_json = []

def dt_serializer(o):
    if isinstance(o, datetime.datetime):
        return o.isoformat()
    if hasattr(o, '__str__'):
        return str(o)
    raise TypeError(f'Object of type {o.__class__.__name__} is not JSON serializable')

for user in tqdm(following.values(), desc="Processing users"):
    if user.username in BLACKLISTED_USERS:
        continue
    if user.pk in interacted_users:
        continue

    try:
        stories = cl.user_stories_v1(user.pk)
        if stories:
            latest_story = max(stories, key=lambda s: s.taken_at)

            # Rule: Video duration <= 15.0
            if latest_story.media_type == 2 and latest_story.video_duration > 15.0:
                continue

            # Rule: Shared post comment count > 10
            if latest_story.medias:
                enriched = False
                for media_sticker in latest_story.medias:
                    try:
                        media_info = cl.media_info_v1(media_sticker.media_pk)
                        if media_info.comment_count > 10:
                            enriched = True
                            break
                    except Exception:
                        continue # Skip if media info fails
                if not enriched:
                    continue

            # Save metadata
            all_stories_json.append(latest_story.model_dump())

            # Download media
            try:
                if latest_story.media_type == 1:  # Photo
                    cl.photo_download_by_url(latest_story.thumbnail_url, filename=f"{latest_story.pk}", folder=MEDIA_FOLDER)
                elif latest_story.media_type == 2:  # Video
                    video_path = cl.video_download_by_url(latest_story.video_url, filename=f"{latest_story.pk}", folder=MEDIA_FOLDER)
                    if video_path:
                        try:
                            # Extract frames
                            clip = VideoFileClip(str(video_path))
                            duration = clip.duration
                            timestamps = [0, duration / 2, duration - 0.1] if duration > 0.1 else [0]
                            output_folder = video_path.parent
                            base_filename = latest_story.pk
                            for i, t in enumerate(timestamps):
                                frame_filename = f"{base_filename}_{i+1:03d}.jpg"
                                frame_path = os.path.join(output_folder, frame_filename)
                                clip.save_frame(frame_path, t=t)
                            clip.close()
                        except Exception as e:
                            print(f"Could not extract frames for {latest_story.pk}: {e}")
            except Exception as e:
                print(f"Could not download story {latest_story.pk} from user {user.username}: {e}")

    except Exception as e:
        print(f"Could not fetch stories for user {user.username}: {e}")

# Save all story data to a file
with open("stories.json", "w") as f:
    json.dump(all_stories_json, f, indent=4, default=dt_serializer)

print("Processing complete.")