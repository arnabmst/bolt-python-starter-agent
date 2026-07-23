# listeners/events/app_home_opened.py
#
# Handles Slack's "app_home_opened" event, which fires when a user opens
# either your bot's App Home tab, or the Messages/DM tab with your bot
# ("agent_view" apps use one event for both). This file builds and publishes
# what the user sees in each case.

import os  # to read environment variables like SLACK_CLIENT_ID
from logging import Logger  # type hint for the logger Bolt injects into this handler
from urllib.parse import urljoin  # safely joins a base URL with a path

from slack_bolt import (
    BoltContext,
)  # holds per-request info Bolt figured out (user_id, tokens, etc.)
from slack_sdk import WebClient  # the Slack API client used to call views_publish etc.

# build_app_home_view is defined in listeners/views/app_home_builder.py — it
# returns the Block Kit JSON structure describing what the Home tab looks like.
from listeners.views.app_home_builder import build_app_home_view

print("I'm in listeners/events/app_home_opened.py")

# A list of "suggested prompt" buttons shown at the top of a fresh DM with the
# bot, to help users get started. Each is a dict with a button title and the
# message text that gets sent if the user clicks it.
SUGGESTED_PROMPTS = [
    {"title": "Write a Message", "message": "Help me draft a message to my team"},
    {"title": "Summarize", "message": "Can you help me summarize something?"},
    {"title": "Brainstorm", "message": "I need help brainstorming ideas"},
]


# Bolt inspects this function's parameter NAMES and automatically supplies
# matching objects when the event fires — you don't call this function
# yourself, Bolt does, and it hands you whichever of these built-in
# arguments you asked for by naming them as parameters.
def handle_app_home_opened(
    client: WebClient, event: dict, context: BoltContext, logger: Logger
):
    """Handle app_home_opened events.

    Under agent_view, this event fires for both the Home tab and the Messages
    tab (the agent DM). Branch on ``event["tab"]``:
        * ``"messages"`` -- pin suggested prompts to the top of the DM.
        * ``"home"``     -- publish the App Home Block Kit view.
    """

    print("I'm in listeners/events/app_home_opened.py/handle_app_home_opened()")
    # Wrap the whole handler in try/except so that if anything unexpected
    # goes wrong, we log it instead of crashing the whole app process.
    try:
        # `event` is a dict Slack sent describing what happened; ["tab"]
        # tells us which of the two tabs the user opened. .get(...) returns
        # None instead of raising an error if the key is missing.
        if event.get("tab") == "messages":
            # This Slack API call pins a fixed set of "suggested prompt"
            # buttons to the top of the DM/Messages tab with this bot.
            client.assistant_threads_setSuggestedPrompts(
                channel_id=event["channel"],
                title="How can I help you today?",
                prompts=SUGGESTED_PROMPTS,
            )
            # TODO(agent-dm-messages-tab): handle app_context_changed once Bolt supports it
            return  # nothing more to do for the "messages" tab

        # From here on, we're handling the "home" tab instead.
        user_id = context.user_id  # who opened their Home tab
        install_url = None
        is_connected = False

        # Only bother checking OAuth/MCP status if this app is even
        # configured for OAuth (i.e. app_oauth.py's setup, not the simple
        # Socket Mode app.py).
        if os.environ.get("SLACK_CLIENT_ID"):
            if context.user_token:
                # Bolt already found a per-user OAuth token for this user,
                # meaning they previously connected the Slack MCP Server.
                is_connected = True
            else:
                # No token yet — build a URL pointing at our OAuth install
                # endpoint so the Home tab can show a "connect" link.
                redirect_uri = os.environ.get("SLACK_REDIRECT_URI", "")
                install_url = urljoin(redirect_uri, "/slack/install")

        # Build the Block Kit view (a Python dict Slack knows how to render)
        # reflecting whichever state we just determined.
        view = build_app_home_view(install_url=install_url, is_connected=is_connected)
        # Push that view to Slack so it actually shows up in the user's Home tab.
        client.views_publish(user_id=user_id, view=view)
    except Exception as e:
        # Catching the broad `Exception` here is intentional: this is a
        # top-level event handler, and letting an unexpected error escape
        # would be logged as an unhandled crash by Bolt with less context.
        # logger.exception also records the full stack trace, not just `e`.
        logger.exception(f"Failed to handle app_home_opened: {e}")
