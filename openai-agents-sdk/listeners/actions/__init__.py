# listeners/actions/__init__.py
#
# "Actions" are interactive things users click, like the thumbs up/down
# feedback buttons attached to the bot's replies. This file registers the
# one action handler this project has.

from slack_bolt import App

from .feedback_buttons import handle_feedback_button

print("I'm in listeners/actions/__init__.py")


def register(app: App):
    # app.action("action_id") registers a function to run whenever a user
    # clicks a Block Kit element whose action_id matches "feedback". The
    # feedback buttons are built with action_id="feedback" in
    # listeners/views/feedback_builder.py, which is what links them together.
    print("I'm in listeners/actions/__init__.py/register()")
    app.action("feedback")(handle_feedback_button)
