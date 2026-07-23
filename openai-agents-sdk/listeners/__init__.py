# listeners/__init__.py
#
# The top-level entry point for wiring up ALL Slack handlers. app.py and
# app_oauth.py both call `register_listeners(app)` once at startup; this
# function just delegates to each sub-package's own `register(app)` function.

from slack_bolt import App  # type hint only

# Import the three sub-packages living in this same "listeners" folder:
# actions/ (button clicks), events/ (messages, mentions, home tab),
# views/   (not registered as handlers themselves — just view-building helpers,
#           but still has its own no-op register() for structural consistency).
from listeners import actions, events, views

print("I'm in listeners/__init__.py")


def register_listeners(app: App):
    # Each of these calls goes into that sub-package's __init__.py and hooks
    # its specific handlers onto the shared `app` object.
    print("I'm in listeners/__init__.py/register()")
    actions.register(app)
    events.register(app)
    views.register(app)
