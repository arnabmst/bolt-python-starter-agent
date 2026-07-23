# listeners/views/feedback_builder.py
#
# A small builder function that returns the "thumbs up / thumbs down"
# feedback UI attached under the bot's replies (in app_mentioned.py and
# message.py). Uses slack_sdk's typed Block Kit helper classes instead of
# writing raw dicts, which gives you autocomplete and catches typos in
# field names at import time rather than only when Slack rejects the request.

from slack_sdk.models.blocks import (
    Block,  # base type for "a Block Kit block", used only in the return type hint
    ContextActionsBlock,  # a block specifically for grouping small interactive "actions" near a message
    FeedbackButtonObject,  # describes one feedback button (its label + value)
    FeedbackButtonsElement,  # the actual positive/negative button pair element
)

print("I'm in listeners/views/feedback_builder.py")


def build_feedback_blocks() -> list[Block]:
    """Build feedback blocks with thumbs up/down buttons."""
    # Returns a list containing exactly one block: a ContextActionsBlock
    # holding one FeedbackButtonsElement (the pair of thumbs up/down buttons).
    return [
        ContextActionsBlock(
            elements=[
                FeedbackButtonsElement(
                    # action_id is the identifier Slack sends back when
                    # EITHER button is clicked. listeners/actions/__init__.py
                    # registers a handler for this exact string
                    # (app.action("feedback")), which is how a click here
                    # ends up routed to feedback_buttons.py.
                    action_id="feedback",
                    positive_button=FeedbackButtonObject(
                        text="Good Response",  # visible button label
                        accessibility_label="Submit positive feedback on this response",  # for screen readers
                        # "value" is an arbitrary string WE choose that comes
                        # back in the click event so our handler can tell
                        # which button (good vs bad) was pressed.
                        value="good-feedback",
                    ),
                    negative_button=FeedbackButtonObject(
                        text="Bad Response",
                        accessibility_label="Submit negative feedback on this response",
                        value="bad-feedback",
                    ),
                )
            ]
        )
    ]
