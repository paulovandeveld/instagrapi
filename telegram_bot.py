import os
import re
import glob
import json
import asyncio
import uuid
from dotenv import load_dotenv
from instagrapi import Client
from instagrapi.exceptions import ClientNotFoundError
from instagrapi.utils import json_value
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# --- Configuration ---
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME")
INSTAGRAM_PASSWORD = os.getenv("INSTAGRAM_PASSWORD")
SESSION_FILE = "session.json"
SUGGESTIONS_FILE_PATH = "interaction_suggestions.txt"
MEDIA_DIR = "media"

def load_stories_metadata():
    with open('stories.json', 'r', encoding='utf-8') as f:
        stories = json.load(f)
    return {story['pk']: story for story in stories}

stories_metadata = load_stories_metadata()

# --- Synchronous Helper Functions (to be run in a thread) ---

def setup_instagram_client():
    """Initializes and logs in the Instagram client."""
    cl = Client()
    if os.path.exists(SESSION_FILE):
        cl.load_settings(SESSION_FILE)
    cl.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
    cl.dump_settings(SESSION_FILE)
    return cl

def parse_suggestions_file():
    """Parses the interaction suggestions file."""
    if not os.path.exists(SUGGESTIONS_FILE_PATH):
        return []
    with open(SUGGESTIONS_FILE_PATH, 'r', encoding='utf-8') as f:
        content = f.read()
    
    stories_raw = content.strip().split("--------------------------------------------------")
    parsed_stories = []
    for story_block in stories_raw:
        if not story_block.strip():
            continue
        pk_match = re.search(r"PK: (\S+)", story_block)
        user_match = re.search(r"User: (\S+)", story_block)
        if not pk_match or not user_match:
            continue
        
        pk = pk_match.group(1)
        user = user_match.group(1)
        
        suggestions = []
        suggestion_blocks = re.findall(r"Suggestion \d+:\n  Type: (REPLY|LIKE|IGNORE)\n  Content: (.*?)\n  Reasoning: (.*?)\n", story_block, re.DOTALL)
        for s_type, s_content, s_reasoning in suggestion_blocks:
            suggestions.append({
                "type": s_type,
                "content": s_content if s_content != 'None' else None,
                "reasoning": s_reasoning.strip()
            })
        parsed_stories.append({"pk": pk, "user": user, "suggestions": suggestions})
    return parsed_stories

def find_media_file(pk):
    """Finds the original media file for a given PK."""
    # Prioritize non-frame files
    media_files = glob.glob(os.path.join(MEDIA_DIR, f"{pk}.*"))
    if media_files:
        for media_file in media_files:
            if not media_file.endswith(('.json', '.txt')):
                return media_file
    # Fallback for cases where PK might have user info
    base_pk = pk.split('_')[0]
    media_files = glob.glob(os.path.join(MEDIA_DIR, f"{base_pk}.*"))
    if media_files:
        for media_file in media_files:
            if not media_file.endswith(('.json', '.txt')):
                return media_file
    return None

def perform_instagram_action(cl, callback_data, content):
    """Handles the actual (blocking) Instagram API calls."""
    parts = callback_data.split('_')
    action_type = parts[0]
    story_pk = "_".join(parts[1:-1])
    
    story = stories_metadata.get(story_pk)
    if not story:
        return f"❌ Error: Story with PK {story_pk} not found in metadata."
        
    username = story['user']['username']
    user_id_to_reply = story['user']['pk']
    story_id_to_reply = story['id']

    try:
        if action_type == 'reply':
            thread = None
            thread_id = None
            try:
                thread = cl.direct_thread_by_participants([user_id_to_reply])
                thread_id = json_value(thread, 'thread', 'thread_id')
                cl.logger.info(f"direct_thread_by_participants result: {thread}")
            except Exception as e:
                cl.logger.info(f"Error getting thread by participants: {e}")
                import traceback
                traceback.print_exc()
                pass

            if not thread_id:
                cl.logger.info(f"No DM thread found with user {user_id_to_reply}. Attempting to create a new one.")
                create_payload = {
                    'recipient_users': f'["{user_id_to_reply}"]'
                }
                try:
                    create_result = cl.private_request(
                        'direct_v2/create_group_thread/',
                        data=cl.with_default_data(create_payload)
                    )
                    cl.logger.info(f"create_group_thread API response: {create_result}")
                    thread_id = create_result.get('thread', {}).get('thread_id')
                except Exception as e_create:
                    cl.logger.error(f"Error creating DM thread: {e_create}")
                    import traceback
                    traceback.print_exc()
                    return f"❌ Error creating DM thread: {e_create}"

            if not thread_id:
                return f"❌ Error: Could not find or create a DM thread for {username}."

            media_id = f"{story_pk}_{user_id_to_reply}"
            client_context = str(uuid.uuid4())
            data = {
                'action': 'send_item',
                'client_context': client_context,
                'media_id': media_id,
                'reel_id': user_id_to_reply,
                'text': content,
                'thread_id': thread_id
            }
            try:
                result = cl.private_request(
                    'direct_v2/threads/broadcast/reel_share/',
                    data=cl.with_default_data(data)
                )
                cl.logger.info(f"reel_share API response: {result}")
            except Exception as e_reel_share:
                cl.logger.error(f"Error sharing reel: {e_reel_share}")
                import traceback
                traceback.print_exc()
                return f"❌ Error sharing reel: {e_reel_share}"

            if result.get('status') == 'ok':
                return f"✅ Replied to {username}'s story."
            else:
                return f"❌ Failed to reply. API response: {result}"
        elif action_type == 'like':
            cl.story_like(story_pk)
            return f"❤️ Liked {username}'s story."
        elif action_type == 'ignore':
            return f"⏭️ Ignored {username}'s story."
    except Exception as e:
        cl.logger.error(f"An unexpected error occurred in perform_instagram_action: {e}")
        import traceback
        traceback.print_exc()
        if "replies to this story are disabled" in str(e).lower():
            return f"⚠️ Could not reply. {username} has disabled replies."
        return f"❌ An error occurred: {e}"

# --- Asynchronous Telegram Bot Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Starts the bot, logs into Instagram, and begins the workflow."""
    await update.message.reply_text("Bot started! Logging into Instagram...")
    try:
        cl = await asyncio.to_thread(setup_instagram_client)
        context.application.bot_data['instagrapi_client'] = cl
        await update.message.reply_text("Login successful! Parsing suggestions...")
        
        stories = await asyncio.to_thread(parse_suggestions_file)
        context.user_data['stories'] = stories
        context.user_data['current_story_index'] = 0
        
        await update.message.reply_text(f"Found {len(stories)} stories to process. Starting now...")
        await send_next_story(update.message.chat_id, context)
    except Exception as e:
        await update.message.reply_text(f"Failed to start bot: {e}")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Schedules a job to stop the bot gracefully."""
    await update.message.reply_text("Shutdown command received. The bot will stop shortly.")
    # Schedule a job to run immediately, which will then shut down the application
    context.job_queue.run_once(lambda _: context.application.shutdown(), 0)


async def send_next_story(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends the next story from the parsed list, skipping if media is missing."""
    index = context.user_data.get('current_story_index', 0)
    stories = context.user_data.get('stories', [])

    if index >= len(stories):
        await context.bot.send_message(chat_id, "All stories processed. Goodbye!")
        return

    story = stories[index]
    pk = story['pk']
    
    # Set the index for the *next* story before we do anything that might fail
    context.user_data['current_story_index'] = index + 1

    media_path = await asyncio.to_thread(find_media_file, pk)

    if not media_path:
        await context.bot.send_message(chat_id, f"Could not find media for PK {pk}. Skipping.")
        await send_next_story(chat_id, context)  # Recursively call to process the next story
        return

    try:
        with open(media_path, 'rb') as f:
            media_data = f.read()

        if media_path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.heic')):
            await context.bot.send_photo(chat_id, photo=media_data)
        elif media_path.lower().endswith('.mp4'):
            await context.bot.send_video(chat_id, video=media_data)

        keyboard = []
        text = "----------------------------------\n\n"
        for i, suggestion in enumerate(story['suggestions']):
            button_text = f"{i+1}️⃣ [{suggestion['type']}]"
            text += f"{button_text}: {suggestion['content'] or ''}\n(Reasoning: {suggestion['reasoning']})\n\n"
            callback_data = f"{suggestion['type'].lower()}_{story['pk']}_{i}"
            keyboard.append(InlineKeyboardButton(button_text, callback_data=callback_data))
        
        reply_markup = InlineKeyboardMarkup([keyboard])
        await context.bot.send_message(chat_id, text, reply_markup=reply_markup)
    except Exception as e:
        await context.bot.send_message(chat_id, f"Error sending media for PK {pk}: {e}. Skipping.")
        await send_next_story(chat_id, context)  # Also skip to the next story on error
        return


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles button clicks for story interactions."""
    query = update.callback_query
    await query.answer()

    callback_data = query.data
    parts = callback_data.split('_')
    action_type = parts[0]
    suggestion_index = int(parts[-1])
    story_pk = "_".join(parts[1:-1])

    stories = context.user_data.get('stories', [])
    story = None
    for s in stories:
        if s['pk'] == story_pk:
            story = s
            break
    
    if not story:
        await query.edit_message_text(text=f"Error: Story with PK {story_pk} not found in context.")
        return

    suggestion = story['suggestions'][suggestion_index]
    content = suggestion.get('content')
    
    cl = context.application.bot_data['instagrapi_client']

    result_message = await asyncio.to_thread(perform_instagram_action, cl, callback_data, content)
    await query.edit_message_text(text=result_message)

    await send_next_story(query.message.chat_id, context)

def main() -> None:
    """Sets up and runs the Telegram bot."""
    if not TELEGRAM_TOKEN:
        print("Error: TELEGRAM_TOKEN environment variable not set.")
        return

    application = Application.builder().token(TELEGRAM_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CallbackQueryHandler(button_callback))

    print("Telegram bot is running... Send /start to begin.")
    application.run_polling()
    print("Bot has stopped.")

if __name__ == "__main__":
    main()
