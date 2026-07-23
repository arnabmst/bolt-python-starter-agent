# app.py
#
# This is the SIMPLE entry point for running the bot locally via "Socket Mode".
# Socket Mode means your laptop opens an outgoing WebSocket connection to Slack,
# so Slack can push events to you without needing a public URL/webhook.
# This is the file the Slack CLI runs when you type `slack run`.
#
# (There's a second entry point, app_oauth.py, used for the "real" HTTP/OAuth
# deployment where the bot can be installed into many workspaces. This file
# is the quick-start version for local development with a single workspace.)

# --- Standard library imports (built into Python, no install needed) ---
import logging  # lets us print debug/info/error messages to the terminal
import os  # lets us read environment variables (secrets/config from the .env file)

# --- Third-party imports (installed via requirements.txt / pip) ---
from dotenv import (
    load_dotenv,
)  # reads a ".env" file and loads its values into os.environ
from slack_bolt import (
    App,
)  # the core "Bolt" framework class that represents your Slack app
from slack_bolt.adapter.socket_mode import (
    SocketModeHandler,
)  # runs the app using Socket Mode
from slack_sdk import (
    WebClient,
)  # low-level Slack API client used to make direct API calls

# --- Local import from this project ---
# "listeners" refers to the listeners/ folder next to this file.
# register_listeners is a function defined in listeners/__init__.py.
from listeners import register_listeners

# Read the ".env" file in this same directory and copy its key=value pairs
# into os.environ (e.g. SLACK_BOT_TOKEN=xoxb-...). override=False means:
# if a variable is already set in the real environment, don't overwrite it.
load_dotenv(dotenv_path=".env", override=False)

# Configure Python's built-in logging system so DEBUG-level (very verbose)
# messages get printed. Useful while developing so you can see what's happening.
logging.basicConfig(level=logging.DEBUG)

# Create the Bolt "App" object. This one object represents your whole Slack app:
# it holds credentials, handles incoming events, and lets you call Slack's API.
app = App(
    # The bot token that authenticates as your bot user (starts with "xoxb-").
    # os.environ.get(...) reads it from the environment (populated above by load_dotenv).
    token=os.environ.get("SLACK_BOT_TOKEN"),
    # A WebClient is the object actually used to call Slack Web API methods
    # (like posting messages). We build our own here so we can point it at a
    # custom SLACK_API_URL if one is set (useful for testing against a mock API).
    client=WebClient(
        base_url=os.environ.get("SLACK_API_URL", "https://slack.com/api"),
        token=os.environ.get("SLACK_BOT_TOKEN"),
    ),
)

# Wire up all the event/action/view handlers defined elsewhere in this project
# (in the listeners/ package) onto this app instance. Without this call, the
# app would connect to Slack but never respond to anything.
register_listeners(app)

# This "if" block only runs when you execute this file directly
# (e.g. `python3 app.py`), NOT when this file is imported by another module.
# It's the standard Python pattern for "only run this as the main program".
if __name__ == "__main__":
    # SocketModeHandler opens a persistent WebSocket connection to Slack using
    # the app-level token (starts with "xapp-"), then calls .start() to begin
    # listening for events forever (this line blocks/keeps running until you
    # stop the process with Ctrl+C).
    SocketModeHandler(app, os.environ.get("SLACK_APP_TOKEN")).start()
