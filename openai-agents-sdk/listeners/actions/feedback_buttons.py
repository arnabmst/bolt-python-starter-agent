# listeners/actions/feedback_buttons.py
#
# Runs when a user clicks the "Good Response" / "Bad Response" feedback
# buttons attached under one of the bot's replies. It just sends a short
# private ("ephemeral") acknowledgment back to that user.

from logging import Logger

from slack_bolt import (
    Ack,
    BoltContext,
)  # Ack: function to acknowledge the button click; BoltContext: request info
from slack_sdk import WebClient

print("I'm in listeners/actions/feedback_buttons.py")


def handle_feedback_button(
    ack: Ack, body: dict, client: WebClient, context: BoltContext, logger: Logger
):
    print("I'm in listeners/actions/feedback_buttons.py/handle_feedback_button()")
    """Handle thumbs up/down feedback on agent responses."""
    # Slack requires every interactive action to be "acknowledged" within a
    # few seconds, or Slack shows the user an error/retries the request.
    # Calling ack() immediately tells Slack "got it, no need to retry" — you
    # should do this before any slower work (like the try block below).
    ack()

    try:
        channel_id = context.channel_id
        user_id = context.user_id
        # `body` is the raw payload Slack sent describing the button click.
        # ["message"]["ts"] is the timestamp of the message the button is
        # attached to (i.e. the bot's reply the user is giving feedback on).
        message_ts = body["message"]["ts"]
        # ["actions"][0] is the specific button that was clicked (Slack sends
        # a list in case a block has multiple actions, but here there's just
        # one); ["value"] is whatever fixed string we assigned it when we
        # built the button (see feedback_builder.py: "good-feedback" or
        # "bad-feedback").
        feedback_value = body["actions"][0]["value"]

        if feedback_value == "good-feedback":
            # chat_postEphemeral sends a message ONLY visible to `user`,
            # nobody else in the channel/thread sees it — perfect for a
            # private "thanks!" acknowledgment.
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                thread_ts=message_ts,
                text="Glad that was helpful! :tada:",
            )
        else:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                thread_ts=message_ts,
                text="Sorry that wasn't helpful. :slightly_frowning_face: Try rephrasing your question and I'll give it another shot.",
            )

        # A simple debug-level log line so this event shows up while
        # developing (this project doesn't otherwise store feedback anywhere
        # — a real app might write it to a database/analytics system here).
        logger.debug(
            f"Feedback received: value={feedback_value}, message_ts={message_ts}"
        )
    except Exception as e:
        logger.exception(f"Failed to handle feedback: {e}")
