# agent/tools/emoji_reaction.py
#
# This defines the one custom "tool" the agent can call: adding an emoji
# reaction to the user's Slack message. A "tool" in agent frameworks is just
# a regular function that the LLM is allowed to invoke when it decides it's
# useful — the framework handles turning the model's tool-call request into
# an actual Python function call, and feeding the return value back to the
# model.

import random  # used to randomly skip some reactions so behavior feels less robotic

from agents import (
    function_tool,
)  # decorator that turns a plain function into an agent-callable tool
from agents.run_context import (
    RunContextWrapper,
)  # wraps the AgentDeps context so tools can access it
from slack_sdk.errors import (
    SlackApiError,
)  # exception type raised when a Slack API call fails

from agent.deps import (
    AgentDeps,
)  # the dataclass holding Slack client/IDs for the current request

print("I'm in agent/tools/emoji_reaction.py")


# The @function_tool decorator inspects this function's signature, name, and
# docstring, and uses them to describe the tool to the LLM (so the model
# knows the tool exists, what it does, and what arguments to pass).
@function_tool
async def add_emoji_reaction(
    # RunContextWrapper[AgentDeps] is how the framework hands us back the
    # AgentDeps object we originally passed in as `context=deps` when the
    # agent was run (see agent/agent.py). The model itself never sees or
    # supplies this argument — it's injected automatically.
    wrapper: RunContextWrapper[AgentDeps],
    # This is the ONE argument the model actually chooses and supplies: the
    # name of the emoji to react with (e.g. "tada", without colons).
    emoji_name: str,
) -> str:
    """Add an emoji reaction to the user's current message to acknowledge the topic.

    Use any standard Slack emoji that matches the topic or tone of the message.
    Be creative and specific — if someone mentions a dog, use `dog`; if they sound
    frustrated, use `sweat_smile`. The examples below are common picks, not the full set:
    - Gratitude/praise: pray, bow, blush, sparkles, star-struck, heart
    - Frustration/confusion: thinking_face, face_with_monocle, sweat_smile, upside_down_face
    - Something broken: wrench, hammer_and_wrench, mag
    - Performance/slow: hourglass_flowing_sand, snail
    - Urgency: rotating_light, zap, fire
    - Success/celebration: tada, raised_hands, partying_face, rocket, muscle
    - Setup/config: gear, package
    - Network/connectivity: satellite, signal_strength
    - Agreement/acknowledgment: thumbsup, ok_hand, saluting_face, +1

    Args:
        emoji_name: The Slack emoji name without colons (e.g. 'tada', 'wrench', 'pray').
    """
    print("I'm in agent/tools/emoji_reaction.py/add_emoji_reaction()")

    # NOTE: everything above this line, including the triple-quoted string,
    # is a "docstring" — the framework reads this text and sends it to the
    # model as the tool's description, so wording it clearly actually affects
    # how well the model uses this tool.

    # Unwrap the AgentDeps object we need (client, channel_id, message_ts).
    deps = wrapper.context

    # random.random() returns a random float between 0.0 and 1.0.
    # About 15% of the time, skip reacting at all — a real person doesn't
    # react to literally every single message, so this makes the bot feel
    # slightly more natural instead of robotic.
    if random.random() < 0.15:
        return (
            f"Skipped :{emoji_name}: reaction (randomly omitted to avoid over-reacting)"
        )

    # try/except: attempt the Slack API call, and handle the specific error
    # type Slack's SDK raises if something goes wrong (e.g. invalid emoji
    # name, missing permission) instead of letting the whole program crash.
    try:
        # Call Slack's reactions.add API method via our stored WebClient to
        # actually attach the emoji to the target message.
        deps.client.reactions_add(
            channel=deps.channel_id,
            timestamp=deps.message_ts,
            name=emoji_name,
        )
        # Whatever this tool "returns" is fed back to the LLM as the result
        # of the tool call (not shown directly to the Slack user) so the
        # model knows the reaction succeeded.
        return f"Reacted with :{emoji_name}:"
    except SlackApiError as e:
        # e.response is a dict-like object with details about the failed API
        # call; ["error"] is Slack's short machine-readable error code.
        return f"Could not add reaction: {e.response['error']}"
