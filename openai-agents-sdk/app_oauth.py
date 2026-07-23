# app_oauth.py
#
# This is the "real deployment" entry point. Unlike app.py (Socket Mode, one
# workspace, no public URL needed), this file runs a small HTTP server and
# supports Slack's OAuth "Add to Slack" install flow, so the bot can be
# installed into MANY different Slack workspaces, each with its own token.
#
# It also has a fallback that lets a single hardcoded SLACK_BOT_TOKEN keep
# working even before anyone has completed the OAuth install flow, which is
# handy for local testing via the Slack CLI.

# --- Standard library imports ---
import json  # for reading manifest.json (which is a JSON file)
import logging  # for printing debug/info/error messages
import os  # for reading environment variables
from pathlib import Path  # a modern, convenient way to work with file paths
from urllib.parse import (
    urljoin,
)  # safely combines a base URL with a path, e.g. "https://x.com" + "/install"

# --- Third-party imports ---
from dotenv import load_dotenv  # loads variables from a .env file into os.environ
from slack_bolt import App  # the core Bolt framework "app" object
from slack_bolt.authorization.authorize_result import (
    AuthorizeResult,
)  # represents "who is allowed to act, with which token"
from slack_bolt.oauth.oauth_settings import (
    OAuthSettings,
)  # configuration for Slack's OAuth install flow
from slack_sdk import WebClient  # low-level Slack API client
from slack_sdk.oauth.installation_store import (
    FileInstallationStore,
)  # saves/reads OAuth installations to local files
from slack_sdk.oauth.state_store import (
    FileOAuthStateStore,
)  # tracks short-lived OAuth "state" values (CSRF protection) in local files

# --- Local import ---
# register_listeners is defined in listeners/__init__.py and wires up all our
# event/action/view handlers onto the app.
from listeners import register_listeners

print(
    "I'm in app_oauth.py, which is the 'real deployment' entry point for multi-workspace OAuth installs."
)

# Load key=value pairs from a local ".env" file into the environment.
# override=False means real environment variables always win over the .env file.
load_dotenv(dotenv_path=".env", override=False)

# Turn on verbose (DEBUG-level) logging so you can see what Bolt is doing.
logging.basicConfig(level=logging.DEBUG)
# A logger named after this module ("app_oauth"), used below for our own log messages.
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# OAuth settings
# ---------------------------------------------------------------------------

# Read manifest.json (the Slack app manifest file in this same folder) and
# parse it from JSON text into a Python dict. Path("manifest.json").read_text()
# opens the file and returns its full contents as one big string; json.loads()
# converts that JSON string into nested Python dicts/lists.
_manifest = json.loads(Path("manifest.json").read_text())
# Pull out the list of "bot" OAuth scopes (permissions) the app manifest declares,
# e.g. ["chat:write", "reactions:write", ...]. Repeated [key] lookups walk into
# nested dicts: oauth_config -> scopes -> bot.
BOT_SCOPES = _manifest["oauth_config"]["scopes"]["bot"]
# Same idea, but for "user" scopes (permissions granted on behalf of the
# installing human user, used for things like the Slack MCP Server).
USER_SCOPES = _manifest["oauth_config"]["scopes"]["user"]

# Where completed OAuth installations (workspace + tokens) get saved on disk,
# one file per installation, under ./data/installations.
installation_store = FileInstallationStore(
    base_dir="./data/installations",
)

# Where short-lived OAuth "state" values are stored while a user is in the
# middle of the "Add to Slack" flow. expiration_seconds=600 means a state
# value (and thus the in-progress install attempt) is valid for 10 minutes.
state_store = FileOAuthStateStore(
    expiration_seconds=600,
    base_dir="./data/states",
)

# Bundle everything Bolt needs to run the OAuth install flow into one object.
oauth_settings = OAuthSettings(
    # These identify YOUR Slack app to Slack's OAuth server (like a
    # username/password pair, but for an app instead of a person).
    client_id=os.environ.get("SLACK_CLIENT_ID"),
    client_secret=os.environ.get("SLACK_CLIENT_SECRET"),
    scopes=BOT_SCOPES,
    user_scopes=USER_SCOPES,
    installation_store=installation_store,
    state_store=state_store,
)

# ---------------------------------------------------------------------------
# Bot-token fallback for pre-OAuth first-run experience
# ---------------------------------------------------------------------------
# When installed via Slack CLI, SLACK_BOT_TOKEN is available but Bolt clears
# it when oauth_settings is present. This wrapper lets the bot token serve as
# a fallback so App Home (with the OAuth install URL) and basic bot operations
# work before anyone has completed the OAuth flow.

# Read an optional plain bot token from the environment (may be None if unset).
_fallback_bot_token = os.environ.get("SLACK_BOT_TOKEN")

# Only set up the fallback logic if a bot token was actually provided.
if _fallback_bot_token:
    # Save a reference to Bolt's original "figure out who's allowed to act"
    # function, BEFORE we replace it, so our wrapper can still call it.
    _original_authorize = oauth_settings.authorize

    # This function will REPLACE oauth_settings.authorize below. Bolt calls
    # a function like this on every incoming request to decide which
    # workspace/token should handle it. The "*" forces all these arguments to
    # be passed by name (e.g. team_id=...), not by position.
    def _authorize_with_fallback_bot_token(
        *,
        context,
        enterprise_id,
        team_id,
        user_id,
        actor_enterprise_id=None,
        actor_team_id=None,
        actor_user_id=None,
    ):
        # First, try the normal path: look up a real OAuth installation for
        # this workspace from the installation_store.
        result = _original_authorize(
            context=context,
            enterprise_id=enterprise_id,
            team_id=team_id,
            user_id=user_id,
            actor_enterprise_id=actor_enterprise_id,
            actor_team_id=actor_team_id,
            actor_user_id=actor_user_id,
        )
        # If a real installation was found, use it as-is — no fallback needed.
        if result is not None:
            return result

        # Otherwise, log that we're falling back, and try authenticating with
        # the plain SLACK_BOT_TOKEN from the environment instead.
        logger.info(
            "No OAuth installation found (team=%s); falling back to SLACK_BOT_TOKEN",
            team_id,
        )
        try:
            # Build a temporary Slack API client using the fallback token.
            fallback_client = WebClient(
                base_url=os.environ.get("SLACK_API_URL", "https://slack.com/api"),
                token=_fallback_bot_token,
            )
            # Ask Slack "who am I?" using this token, to fetch details like
            # the bot's user ID and team ID needed to build an AuthorizeResult.
            auth_test = fallback_client.auth_test()
            # Package that identity info + the token into the same kind of
            # result object a normal OAuth lookup would have returned.
            return AuthorizeResult.from_auth_test_response(
                auth_test_response=auth_test,
                bot_token=_fallback_bot_token,
            )
        except Exception:
            # If even the fallback token doesn't work, log the full error
            # (with stack trace, via logger.exception) and give up (return None
            # tells Bolt "nobody is authorized for this request").
            logger.exception("Fallback bot token auth.test failed")
            return None

    # Actually swap in our wrapper function so Bolt calls it instead of the
    # original authorize function from now on.
    oauth_settings.authorize = _authorize_with_fallback_bot_token

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

# Create the Bolt App object, this time configured for OAuth (multi-workspace)
# use. Passing both a plain token/client (for the fallback case above) AND
# oauth_settings (for real installs) lets both paths work.
app = App(
    signing_secret=os.environ.get("SLACK_SIGNING_SECRET"),
    token=os.environ.get("SLACK_BOT_TOKEN"),
    client=WebClient(
        base_url=os.environ.get("SLACK_API_URL", "https://slack.com/api"),
        token=os.environ.get("SLACK_BOT_TOKEN"),
    ),
    oauth_settings=oauth_settings,
)

# Attach all event/action/view handlers (defined under listeners/) to this app.
register_listeners(app)

# Only runs when this file is executed directly (e.g. `python3 app_oauth.py`),
# not when it's imported elsewhere.
if __name__ == "__main__":
    # Which local port to listen on for incoming HTTP requests (Slack events,
    # OAuth redirects, etc.). Defaults to 3000 if PORT isn't set.
    port = int(os.environ.get("PORT", 3000))
    # The public URL Slack should redirect back to after OAuth install
    # (e.g. https://your-app.example.com). May be empty during local dev.
    redirect_uri = os.environ.get("SLACK_REDIRECT_URI", "")
    if redirect_uri:
        # Build the full "click here to install" URL and log it so you can
        # copy/paste it into a browser to test the Slack MCP Server install flow.
        install_url = urljoin(redirect_uri, "/slack/install")
        logger.info("Connect the Slack MCP Server: %s", install_url)
    # Start the built-in HTTP server and block here, handling requests
    # forever until the process is stopped (e.g. Ctrl+C).
    app.start(port=port)
