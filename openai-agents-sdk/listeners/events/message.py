# listeners/events/message.py
#
# Handles the generic "message" event, which fires for EVERY message Slack
# sends this app visibility into — direct messages to the bot, messages in
# channels the bot is in, edits, deletes, bot messages, etc. This handler's
# first job is filtering out all the messages it should ignore, then (for the
# ones it should handle) it does the same "run the agent, reply, save
# history" work as app_mentioned.py.

from logging import Logger  # stdlib: type hint for the injected Bolt logger

# installed package (PyPI: slack-bolt) — Bolt's request/response helper types
from slack_bolt import BoltContext, Say, SayStream, SetStatus

# installed package (PyPI: slack-sdk) — the Slack Web API client
from slack_sdk import WebClient

# repo: agent/__init__.py — the agent dataclass + run entrypoint
from agent import AgentDeps, run_agent

# repo: thread_context/__init__.py — in-memory conversation history store
from thread_context import conversation_store

# repo: Block Kit builder for the feedback (thumbs up/down) buttons
from listeners.views.feedback_builder import build_feedback_blocks

# Debug print left in from a recent refactor; confirms this module loaded at import time.
print("I'm in listeners/events/message.py")


def handle_message(
    client: WebClient,  # Slack Web API client, injected by Bolt (repo-wide, used to call e.g. reactions.add)
    context: BoltContext,  # per-request Bolt context; carries channel_id, user_id, user_token here
    event: dict,  # the raw Slack "message" event payload
    logger: Logger,  # Bolt's request-scoped logger, used in the except block below
    say: Say,  # Bolt helper to post a plain message into the channel/thread
    say_stream: SayStream,  # Bolt helper that returns a streaming responder (used for the agent's reply)
    set_status: SetStatus,  # Bolt helper to show the animated "is typing/thinking" status
):
    """Handle messages sent to the agent via DM or in threads the bot is part of."""
    # Debug print left in from a recent refactor; confirms this handler actually got invoked.
    print("I'm in listeners/events/message.py/handle_message()")
    # --- Early filtering: figure out if we should even respond ---

    # "subtype" is set for special, non-plain-text messages (message edits,
    # deletions, channel-join announcements, etc.). We only want to react to
    # genuine new messages, so bail out early for anything with a subtype.
    if event.get("subtype"):
        return
    # If the message came from a bot (including possibly this very bot),
    # ignore it — otherwise the bot could end up replying to itself/other
    # bots in an infinite loop.
    if event.get("bot_id"):
        return

    # channel_type == "im" means this is a 1:1 direct message channel.
    is_dm = event.get("channel_type") == "im"
    # If the event has a "thread_ts", it's a reply inside some thread rather
    # than a new top-level channel message.
    is_thread_reply = event.get("thread_ts") is not None

    if is_dm:
        # Always respond to DMs — nothing more to check.
        pass
    elif is_thread_reply:
        # For a reply inside a channel thread (not a DM), only continue if
        # we already have stored history for that thread — meaning the bot
        # was previously @mentioned in it and is actively part of the
        # conversation. If there's no history, this is a thread the bot
        # isn't involved in, so ignore it.
        history = conversation_store.get_history(context.channel_id, event["thread_ts"])
        if history is None:
            return
    else:
        # A brand new, top-level message in a channel (not a DM, not a
        # thread reply) is NOT something this handler should respond to —
        # that's what app_mentioned.py is for (only replying when @mentioned
        # in public channels avoids the bot responding to every message in
        # every channel it's in).
        return

    # --- From here on, we've decided this message deserves a reply ---
    try:
        channel_id = context.channel_id  # channel (or DM) this message was posted in
        text = event.get("text", "")  # message body; empty string if Slack omitted it
        # Same logic as app_mentioned.py: use the thread's root timestamp if
        # this is a reply, otherwise this message starts its own thread.
        thread_ts = event.get("thread_ts") or event["ts"]

        user_id = context.user_id  # Slack user ID of whoever sent the message

        # Fetch any previously stored history for this (channel, thread).
        history = conversation_store.get_history(channel_id, thread_ts)

        # Show the animated "Thinking..." status while the agent works.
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

        # Combine prior history (if any) with this new message, in the
        # format the agent SDK expects.
        if history:
            input_items = history + [{"role": "user", "content": text}]
        else:
            input_items = text

        # Package up everything the agent/tools need about this request.
        deps = AgentDeps(
            client=client,  # so tools can call the Slack Web API (e.g. add a reaction)
            user_id=user_id,  # who to attribute/reply to
            channel_id=channel_id,  # where tools should act (e.g. post/react)
            thread_ts=thread_ts,  # thread root, so tool replies land in the right thread
            message_ts=event["ts"],  # this message's timestamp, for targeted tools
            user_token=context.user_token,  # per-user OAuth token, for "as the user" tools
        )
        # Run the AI agent and wait for its final answer.
        result = run_agent(input_items, deps)

        # Post the agent's answer back into the thread, with feedback
        # buttons attached underneath.
        streamer = say_stream()  # open a streaming response in the thread
        streamer.append(markdown_text=result.final_output)  # write in the answer
        feedback_blocks = build_feedback_blocks()  # thumbs up/down buttons
        streamer.stop(blocks=feedback_blocks)  # finalize, attaching those buttons

        # Persist the updated conversation so the next message in this
        # thread has the full context available.
        conversation_store.set_history(channel_id, thread_ts, result.to_input_list())

    except Exception as e:
        logger.exception(f"Failed to handle message: {e}")
        say(
            text=f":warning: Something went wrong! ({e})",
            thread_ts=event.get("thread_ts") or event.get("ts"),
        )
