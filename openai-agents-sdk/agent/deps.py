# agent/deps.py
#
# "deps" is short for "dependencies". This file defines one small container
# object that carries everything the AI agent and its tools need to know
# about the current Slack conversation (who sent the message, which channel,
# which thread, etc.). It gets built fresh for every incoming message and
# passed through to the agent and its tools.

from dataclasses import (
    dataclass,
)  # a decorator that auto-generates boilerplate for simple data-holding classes

from slack_sdk import WebClient  # type of the Slack API client we store a reference to

print("I'm in agent/deps.py")


# @dataclass automatically writes an __init__ method (constructor) for this
# class based on the fields listed below, so we don't have to write
# "def __init__(self, client, user_id, ...): self.client = client ..." by hand.
@dataclass
class AgentDeps:
    # The Slack WebClient this request should use to call Slack's API
    # (e.g. to add emoji reactions or post messages).
    client: WebClient
    # The Slack user ID of the person the agent is talking to (e.g. "U123ABC").
    user_id: str
    # The Slack channel ID where the conversation is happening (DM or channel).
    channel_id: str
    # The timestamp ("ts") that identifies the thread this message belongs to.
    # Slack uses message timestamps as unique IDs; a thread is identified by
    # the ts of its very first message.
    thread_ts: str
    # The timestamp of the specific message currently being handled (used,
    # for example, to react to that exact message with an emoji).
    message_ts: str
    # An optional per-user OAuth token (only present if the user has
    # connected/authorized the Slack MCP Server). "str | None" means this
    # field can be either a string or Python's None; "= None" makes it
    # optional so callers don't have to pass it if they don't have one.
    user_token: str | None = None
