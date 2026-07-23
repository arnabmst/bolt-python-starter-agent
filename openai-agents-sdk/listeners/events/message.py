# listeners/events/message.py
#
# Handles the generic "message" event, which fires for EVERY message Slack
# sends this app visibility into — direct messages to the bot, messages in
# channels the bot is in, edits, deletes, bot messages, etc. This handler's
# first job is filtering out all the messages it should ignore, then (for the
# ones it should handle) it does the same "run the agent, reply, save
# history" work as app_mentioned.py.

from logging import Logger

from slack_bolt import BoltContext, Say, SayStream, SetStatus
from slack_sdk import WebClient

from agent import AgentDeps, run_agent
from thread_context import conversation_store
from listeners.views.feedback_builder import build_feedback_blocks

print("I'm in listeners/events/message.py")


def handle_message(
    client: WebClient,
    context: BoltContext,
    event: dict,
    logger: Logger,
    say: Say,
    say_stream: SayStream,
    set_status: SetStatus,
):
    """Handle messages sent to the agent via DM or in threads the bot is part of."""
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
        channel_id = context.channel_id
        text = event.get("text", "")
        # Same logic as app_mentioned.py: use the thread's root timestamp if
        # this is a reply, otherwise this message starts its own thread.
        thread_ts = event.get("thread_ts") or event["ts"]

        user_id = context.user_id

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
            client=client,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            message_ts=event["ts"],
            user_token=context.user_token,
        )
        # Run the AI agent and wait for its final answer.
        result = run_agent(input_items, deps)

        # Post the agent's answer back into the thread, with feedback
        # buttons attached underneath.
        streamer = say_stream()
        streamer.append(markdown_text=result.final_output)
        feedback_blocks = build_feedback_blocks()
        streamer.stop(blocks=feedback_blocks)

        # Persist the updated conversation so the next message in this
        # thread has the full context available.
        conversation_store.set_history(channel_id, thread_ts, result.to_input_list())

    except Exception as e:
        logger.exception(f"Failed to handle message: {e}")
        say(
            text=f":warning: Something went wrong! ({e})",
            thread_ts=event.get("thread_ts") or event.get("ts"),
        )
