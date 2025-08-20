import os
import datetime
import time
import re
import json
import requests
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from dotenv import load_dotenv
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

# User ID to Name Mapping (add more as needed)
USER_ID_MAP = {
    "U07NRJDUCBT": "Ahsan Ahmed",
    "U02GT3V7PS4": "Frederick Klindt",
    "U076WBDL4C9": "Sharath Aradhya",
    "UM78CF65C": "Igor Schmertzler",
    "UM53NLLLQ": "Robert schmertzler",
    "U06GAPPMC58": "Rod Lourenco",
    # Add other known user IDs and names here if desired
}

def fetch_user_info(client, user_id):
    """Fetches user information using user ID (fallback)."""
    try:
        result = client.users_info(user=user_id)
        # Add fetched user to map for potential future replacements
        user_name = result['user']['real_name']
        USER_ID_MAP[user_id] = user_name # Cache fetched user
        return user_name
    except SlackApiError as e:
        # Don't print error if it's just a missing scope we know about
        if e.response.get("error") != 'missing_scope':
             print(f"Error fetching user info for {user_id}: {e}")
        return f"Unknown User ({user_id})" # Return ID if fetch fails

def replace_user_ids_in_text(text):
    """Replaces <@USERID> mentions with names from USER_ID_MAP."""
    def replace_match(match):
        user_id = match.group(1)
        return f"@{USER_ID_MAP.get(user_id, user_id)}" # Use name if found, else keep ID

    # Regex to find <@USERID> patterns
    return re.sub(r"<@([A-Z0-9]+)>", replace_match, text)

def main():
    load_dotenv()
    slack_token = os.environ.get("SLACK_BOT_TOKEN")
    channel_id = os.environ.get("SLACK_CHANNEL_ID")
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")

    if not slack_token or not channel_id:
        print("Error: SLACK_BOT_TOKEN or SLACK_CHANNEL_ID not found in .env file.")
        print("Please ensure .env file exists and contains the necessary variables.")
        return
        
    if not webhook_url:
        print("Warning: SLACK_WEBHOOK_URL not found in .env file.")
        print("The summary will be saved locally but not posted to Slack.")

    client = WebClient(token=slack_token)

    # Calculate the timestamp for the most recent Wednesday at 1 PM
    now = datetime.datetime.now()
    # weekday(): Monday=0, ..., Wednesday=2
    days_since_wed = (now.weekday() - 2) % 7
    last_wed = now - datetime.timedelta(days=days_since_wed)
    last_wed_1300 = last_wed.replace(hour=13, minute=0, second=0, microsecond=0)
    # If target is in the future (today is Wednesday before 1 PM), go back one week
    if last_wed_1300 > now:
        last_wed_1300 -= datetime.timedelta(days=7)
    oldest_timestamp = last_wed_1300.timestamp()
    # Human-readable start datetime
    start_dt = datetime.datetime.fromtimestamp(oldest_timestamp)

    # Store messages as (timestamp, formatted_string) for sorting
    messages_by_user = {}
    user_cache = {} # Cache names to reduce lookups
    next_cursor = None

    print(f"Fetching messages from channel {channel_id} since {start_dt.strftime('%Y-%m-%d %H:%M:%S')}...")

    try:
        while True:
            result = client.conversations_history(
                channel=channel_id,
                oldest=oldest_timestamp,
                limit=200, # Adjust limit as needed, max 1000
                cursor=next_cursor
            )

            messages = result['messages']

            for message in messages:
                # Skip bot messages or messages without a user ID
                if 'user' not in message or 'bot_id' in message:
                    continue

                user_id = message['user']
                message_ts = float(message['ts']) # Keep as float for sorting
                message_dt = datetime.datetime.fromtimestamp(message_ts)
                message_text = message.get('text', '[No text content]')

                # Get user name: prioritize hardcoded map, then cache, then API fallback
                if user_id in USER_ID_MAP:
                    user_name = USER_ID_MAP[user_id]
                elif user_id in user_cache:
                     user_name = user_cache[user_id]
                else:
                    user_name = fetch_user_info(client, user_id)
                    user_cache[user_id] = user_name # Cache the fetched/fallback name

                # Replace user IDs within the message text *before* formatting
                processed_text = replace_user_ids_in_text(message_text)
                # Strip Slack link syntax: keep anchor text, remove URLs
                processed_text = re.sub(r'<[^|>]+\|([^>]+)>', r'\1', processed_text)
                # Remove any remaining raw URLs
                processed_text = re.sub(r'<https?://[^>]+>', '', processed_text)
                processed_text = processed_text.strip()
                # Ensure there's content before capitalizing
                if not processed_text:
                    processed_text = "[No text content]"
                # Capitalize the first character safely
                processed_text = processed_text[0].upper() + processed_text[1:]
                formatted_message = processed_text

                # Group messages by user name, storing timestamp for sorting
                if user_name not in messages_by_user:
                    messages_by_user[user_name] = []

                messages_by_user[user_name].append((message_ts, formatted_message))

            # Add a delay to respect rate limits (approx. 50 requests/min)
            time.sleep(1.2)

            # Handle pagination
            if result.get('has_more') and result.get('response_metadata', {}).get('next_cursor'):
                 next_cursor = result['response_metadata']['next_cursor']
            else:
                break # No more pages

    except SlackApiError as e:
        print(f"Error fetching conversations history: {e}")
        return
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return

    if not messages_by_user:
        print("No user messages found in the specified channel for the last 7 days.")
        return

    # Sort messages chronologically (oldest to newest) within each user's messages
    for user_name in messages_by_user:
        messages_by_user[user_name].sort(key=lambda item: item[0])  # Sort by timestamp, ascending

    # Create a new Word document
    doc = Document()
    
    # Set document properties to make it pageless
    section = doc.sections[0]
    section.left_margin = Inches(0.5)
    section.right_margin = Inches(0.5)
    section.top_margin = Inches(0.5)
    section.bottom_margin = Inches(0.5)
    
    # Add title
    today_date = datetime.date.today().strftime('%Y-%m-%d')
    title = doc.add_heading(f"Slack Message Summary", level=1)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    
    # Add subtitle with channel and date information
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    subtitle_run = subtitle.add_run(f"Channel {channel_id} (Since {start_dt.strftime('%Y-%m-%d %H:%M:%S')}) - {today_date}")
    subtitle_run.italic = True
    
    # Add a horizontal line
    doc.add_paragraph("_" * 80)
    
    # Sort users alphabetically for consistent output order
    sorted_user_names = sorted(messages_by_user.keys())

    # Add content for each user
    for user_name in sorted_user_names:
        user_messages = messages_by_user[user_name]
        
        # Add user heading
        user_heading = doc.add_heading(level=2)
        user_heading_run = user_heading.add_run(user_name)
        user_heading_run.bold = True
        
        # Add user messages
        for _, message_text in user_messages:
            paragraph = doc.add_paragraph()
            paragraph.add_run(message_text)
        
        # Add spacing after each user's messages
        doc.add_paragraph()

    # Prepare plain text version for webhook
    output_lines = []
    output_lines.append(f"Slack Message Summary for Channel {channel_id} (Since {start_dt.strftime('%Y-%m-%d %H:%M:%S')}) - {today_date}\n")

    for user_name in sorted_user_names:
        user_messages = messages_by_user[user_name]
        output_lines.append(f"\n{user_name}")
        output_lines.extend([msg[1] for msg in user_messages])

    # Save the Word document
    file_timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    output_filename = f"slack_summary_{file_timestamp}.docx"
    output_filepath = os.path.join(os.path.dirname(__file__), output_filename)
    
    try:
        # Save the document
        doc.save(output_filepath)
        print(f"Successfully saved message summary to: {output_filepath}")
        
        # Post to Slack webhook
        slack_webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
        if slack_webhook_url:
            try:
                # Prepare payload for Slack webhook
                output_content = '\n'.join(output_lines)
                payload = {
                    "text": output_content
                }
                
                # Send POST request to webhook
                response = requests.post(
                    slack_webhook_url,
                    data=json.dumps(payload),
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code == 200:
                    print(f"Successfully posted summary to Slack webhook")
                else:
                    print(f"Error posting to Slack webhook: Status code {response.status_code}, Response: {response.text}")
            except Exception as e:
                print(f"Error posting to Slack webhook: {e}")
        else:
            print("SLACK_WEBHOOK_URL not found in .env file. Skipping webhook post.")
    except IOError as e:
        print(f"Error writing document file: {e}")

if __name__ == "__main__":
    main()
