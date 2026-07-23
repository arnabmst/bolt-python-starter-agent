# listeners/events/__init__.py
#
# Makes "listeners/events" a Python package, imports each individual event
# handler function from its own file, and defines `register`, which wires
# every handler up to a Bolt `app` by telling Bolt which Slack event name
# each function should run for.

from slack_bolt import App  # type used only for the type hint on register()

from .app_home_opened import (
    handle_app_home_opened,
)  # handler for the App Home tab being opened
from .app_mentioned import handle_app_mentioned  # handler for @mentions in channels
from .message import handle_message  # handler for DMs / thread replies

print("I'm in listeners/events/__init__.py")


def register(app: App):
    # app.event("event_name") returns a decorator; calling it immediately
    # with (handler_function) registers that function to run whenever Slack
    # sends this app an event of that type. This is the same as writing
    # @app.event("app_home_opened") directly above each function, just done
    # here instead so all registrations live in one place.
    print("I'm in listeners/events/__init__.py/register()")
    app.event("app_home_opened")(handle_app_home_opened)
    app.event("app_mention")(handle_app_mentioned)
    app.event("message")(handle_message)
