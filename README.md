# Slack Message Retriever & Document Generator

A Python application that fetches messages from a Slack channel and generates formatted Word document summaries. The app retrieves messages since the last Wednesday at 1 PM and organizes them by user.

## Features

- Fetches messages from a specified Slack channel
- Automatically determines time range (last Wednesday 1 PM to present)
- Replaces user IDs with real names
- Generates Word document summaries organized by user
- Optional webhook integration to post summaries back to Slack
- Handles pagination for large message histories
- Includes rate limiting to respect Slack API limits

## Prerequisites

- Python 3.7 or higher
- Slack Bot with appropriate permissions
- Slack workspace admin access (to create bot and get tokens)

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/slack-message-retriever.git
cd slack-message-retriever
```

2. Install required dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
```

4. Edit `.env` file with your Slack credentials:
   - `SLACK_BOT_TOKEN`: Your Slack bot token (starts with `xoxb-`)
   - `SLACK_CHANNEL_ID`: The channel ID to fetch messages from
   - `SLACK_WEBHOOK_URL`: (Optional) Webhook URL for posting summaries

## Slack Bot Setup

1. Go to [https://api.slack.com/apps](https://api.slack.com/apps) and create a new app
2. Add the following OAuth scopes to your bot:
   - `channels:history` - Read public channel messages
   - `groups:history` - Read private channel messages
   - `users:read` - Read user information
3. Install the app to your workspace
4. Copy the Bot User OAuth Token (starts with `xoxb-`)

## Finding Your Channel ID

1. Open Slack in your browser or desktop app
2. Right-click on the channel name
3. Select "View channel details"
4. The Channel ID is at the bottom of the popup

## Usage

Run the script:
```bash
python slack_retriever_docx.py
```

The script will:
1. Fetch messages from the specified channel since last Wednesday 1 PM
2. Process and format the messages
3. Generate a Word document named `slack_summary_YYYY-MM-DD_HH-MM-SS.docx`
4. Optionally post the summary to a Slack webhook (if configured)

## Output

The generated Word document includes:
- Document title and date range
- Messages organized by user (alphabetically)
- Chronological ordering of messages within each user section
- Formatted text with user mentions replaced by actual names

## Customization

### User ID Mapping

To add known users for faster processing, edit the `USER_ID_MAP` dictionary in `slack_retriever_docx.py`:

```python
USER_ID_MAP = {
    "U07NRJDUCBT": "User Name",
    # Add more user mappings here
}
```

### Time Range

By default, the script fetches messages from the last Wednesday at 1 PM. To modify this, edit the date calculation logic in the `main()` function.

## Troubleshooting

- **Missing permissions**: Ensure your bot has the required OAuth scopes
- **Channel not found**: Verify the channel ID is correct and the bot is added to the channel
- **Rate limiting**: The script includes automatic delays, but you may need to adjust if hitting limits
- **User names not showing**: Check that the bot has `users:read` permission

## License

MIT License

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.