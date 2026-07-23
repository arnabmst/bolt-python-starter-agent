# listeners/events/app_mentioned.py
#
# Handles the "app_mention" event: someone typing "@YourBot ..." in a
# channel. This is one of the two places (along with message.py) that
# actually talks to the AI agent and posts its reply back to Slack.

import re  # Python's regular-expression library, used to strip "@BotName" out of the text
from logging import Logger

# Types Bolt provides/injects into this handler:
# BoltContext -- request-scoped info (user_id, channel_id, tokens, ...)
# Say         -- a function you call to post a plain message back to Slack
# SayStream   -- a function that gives you a "streamer" for posting a message
#                incrementally/progressively (used for the AI's final reply)
# SetStatus   -- a function to show a "Thinking..." style status indicator
from slack_bolt import BoltContext, Say, SayStream, SetStatus
from slack_sdk import WebClient

from agent import (
    AgentDeps,
    run_agent,
)  # our agent's context type + the function that runs it
from thread_context import conversation_store  # shared in-memory chat history store
from listeners.views.feedback_builder import (
    build_feedback_blocks,
)  # thumbs up/down buttons

print("I'm in listeners/events/app_mentioned.py")


# Bolt supplies each of these arguments automatically based on their names,
# when an "app_mention" event comes in (this function was registered for that
# event in listeners/events/__init__.py).
def handle_app_mentioned(
    client: WebClient,
    context: BoltContext,
    event: dict,
    logger: Logger,
    say: Say,
    say_stream: SayStream,
    set_status: SetStatus,
):
    """Handle @mentions in channels."""
    print("I'm in listeners/events/app_mentioned.py/handle_app_mentioned()")
    try:
        channel_id = context.channel_id
        # The raw text of the message, e.g. "<@U123ABC> what's the weather?".
        # .get("text", "") returns "" instead of crashing if "text" is missing.
        text = event.get("text", "")
        # Figure out which thread this message belongs to: if it's already a
        # reply, Slack sets "thread_ts" to the parent message's timestamp;
        # otherwise this message itself starts a new thread, so we use its
        # own timestamp ("ts") as the thread ID.
        thread_ts = event.get("thread_ts") or event["ts"]
        user_id = context.user_id

        # re.sub(pattern, replacement, text) replaces every match of `pattern`
        # in `text` with `replacement`. The pattern r"<@[A-Z0-9]+>" matches
        # Slack's mention syntax, e.g. "<@U123ABC>" (the "r" before the string
        # marks it as a "raw string" so backslashes aren't treated specially).
        # .strip() then removes any leftover leading/trailing whitespace.
        cleaned_text = re.sub(r"<@[A-Z0-9]+>", "", text).strip()

        # If, after removing the mention, there's no actual question/message
        # left (e.g. someone just typed "@YourBot" with nothing else), send a
        # friendly prompt instead of calling the AI agent for nothing.
        if not cleaned_text:
            say(
                text="Hey there! How can I help you? Ask me anything and I'll do my best.",
                thread_ts=thread_ts,
            )
            return

        # Show a "Thinking..." indicator in the thread while the agent runs,
        # cycling through one of these playful messages so the wait feels
        # less static. This is purely cosmetic/UX, not functional logic.
        set_status(
            status="Thinking...",
            loading_messages=[
                "Teaching the hamsters to type faster…",
                "Untangling the internet cables…",
                "Consulting the office goldfish…",
                "Polishing up the response just for you…",
                "Convincing the AI to stop overthinking…",
            ],
        )

        # Look up any prior conversation history we've stored for this exact
        # (channel, thread) pair. Returns None if this is a brand-new thread
        # or the history has expired.
        history = conversation_store.get_history(channel_id, thread_ts)

        # Build whatever we're about to hand to the agent as "input":
        # - If there IS prior history, combine it (a list of past messages)
        #   with one new dict representing this message, so the model sees
        #   the whole conversation so far.
        # - If there's no history yet, just pass the plain text string —
        #   the agent SDK accepts either a string or a list of messages.
        if history:
            input_items = history + [{"role": "user", "content": cleaned_text}]
        else:
            input_items = cleaned_text

        # Bundle everything the agent (and its tools) need to know about
        # this specific request into one AgentDeps object.
        deps = AgentDeps(
            client=client,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            message_ts=event["ts"],
            user_token=context.user_token,
        )
        # Actually run the AI agent: this is a blocking call that returns
        # once the model has produced its final answer (possibly after
        # calling tools like add_emoji_reaction along the way).
        result = run_agent(input_items, deps)

        # say_stream() starts a new "streamed" reply in the thread and gives
        # us back a `streamer` object we push content into piece by piece
        # (useful for showing text as it's generated; here we just push the
        # whole final answer at once).
        streamer = say_stream()
        streamer.append(markdown_text=result.final_output)
        # Build the thumbs up / thumbs down feedback buttons shown under the
        # bot's reply.
        feedback_blocks = build_feedback_blocks()
        # Finalize/send the streamed message, attaching the feedback buttons
        # as Block Kit blocks alongside the text.
        streamer.stop(blocks=feedback_blocks)

        # Save the updated conversation (including this exchange) back into
        # the in-memory store, so the NEXT message in this thread has full
        # context. result.to_input_list() returns the conversation so far in
        # the exact list-of-messages format the agent SDK expects as input
        # next time.
        conversation_store.set_history(channel_id, thread_ts, result.to_input_list())

    except Exception as e:
        # If literally anything above failed (Slack API error, agent error,
        # etc.), log the full details and let the user know something broke,
        # instead of leaving them with no response at all.
        logger.exception(f"Failed to handle app mention: {e}")
        say(
            text=f":warning: Something went wrong! ({e})",
            thread_ts=event.get("thread_ts") or event["ts"],
        )
