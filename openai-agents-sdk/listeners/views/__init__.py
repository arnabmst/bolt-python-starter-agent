# listeners/views/__init__.py
#
# Unlike actions/ and events/, the files in this "views" folder
# (app_home_builder.py, feedback_builder.py) aren't Slack event handlers —
# they're just plain functions that BUILD Block Kit view/message structures,
# imported directly by the handlers that need them (app_home_opened.py,
# app_mentioned.py, message.py).
#
# register() exists here only so listeners/__init__.py can call
# `views.register(app)` uniformly alongside actions.register(app) and
# events.register(app), even though there's currently nothing for views to
# register with the app itself.

from slack_bolt import App

print("I'm in listeners/views/__init__.py")


def register(app: App):
    pass  # intentionally empty — see module docstring above
