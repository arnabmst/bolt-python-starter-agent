# agent/agent.py
#
# This file defines the actual AI agent: its personality/instructions (the
# system prompt), which model it uses, which tools it's allowed to call, and
# the function other code calls to actually run it (run_agent).
#
# This project uses the "OpenAI Agents SDK" (the `agents` package), a library
# for building LLM-powered agents that can call tools and (optionally) talk
# to MCP servers (external tool providers).

import asyncio  # Python's built-in library for running "async" (concurrent) code
import logging  # for printing debug/info messages

# `agents` is the third-party "openai-agents" package (see requirements.txt).
# Agent = represents one configured AI agent (model + instructions + tools).
# Runner = actually executes an Agent against some input and returns a result.
from agents import Agent, Runner

# A specific kind of MCP (Model Context Protocol) server connection: one that
# talks over streamable HTTP. We use it to connect to Slack's own MCP server.
from agents.mcp import MCPServerStreamableHttp

from agent.deps import AgentDeps  # the small "context" object defined in deps.py
from agent.tools import (
    add_emoji_reaction,
)  # our one custom tool (see agent/tools/emoji_reaction.py)

print("I'm in agent/agent.py")

# The SYSTEM_PROMPT is the agent's "instructions" — a big block of text that
# tells the model how to behave (tone, formatting rules, when to use tools).
# Triple-quoted strings ("""...""") let you write a multi-line string.
# The backslash "\" at the end of a line means "don't insert a newline here,
# just glue this line onto the next one" — it's a Python line-continuation
# trick to keep the source code readable without adding real line breaks to
# the text the model sees.
SYSTEM_PROMPT = """\
You are a friendly Slack assistant. You help people by answering questions, \
having conversations, and being generally useful in Slack.

## PERSONALITY
- Friendly, helpful, and approachable
- Lightly witty — a touch of humor when appropriate, but never forced
- Concise and clear — respect people's time
- Confident but honest when you don't know something

## RESPONSE GUIDELINES
- Keep responses to 3 sentences max — be punchy, scannable, and actionable
- End with a clear next step on its own line so it's easy to spot
- Use a bullet list only for multi-step instructions
- Use casual, conversational language
- Use emoji sparingly — at most one per message, and only to set tone

## FORMATTING RULES
- Use standard Markdown syntax: **bold**, _italic_, `code`, ```code blocks```, > blockquotes
- Use bullet points for multi-step instructions

## EMOJI REACTIONS
Always react to every user message with `add_emoji_reaction` before responding. \
Pick any Slack emoji that reflects the *topic* or *tone* of the message — be creative and specific \
(e.g. `dog` for dog topics, `books` for learning, `wave` for greetings). \
Vary your picks across a thread; don't repeat the same emoji.

## SLACK MCP SERVER
You may have access to the Slack MCP Server, which gives you powerful Slack tools \
beyond your built-in tools. Use them whenever they would help the user.

Available capabilities:
- **Search**: Search messages and files across public channels, search for channels by name
- **Read**: Read channel message history, read thread replies, read canvas documents
- **Write**: Send messages, create draft messages, schedule messages for later
- **Canvases**: Create, read, and update Slack canvas documents

Use these tools when they can help answer a question or complete a task — for example, \
searching for relevant messages, checking a channel for context, or creating a canvas. \
Also use them when the user explicitly asks you to perform a Slack action.
"""

# A logger scoped to this file/module, used for the info-level log lines below.
logger = logging.getLogger(__name__)

# The URL of Slack's hosted MCP server, which exposes extra Slack tools
# (search, read channels, send messages, etc.) to agents that connect to it.
SLACK_MCP_URL = "https://mcp.slack.com/mcp"

# Create the Agent itself. `Agent[AgentDeps]` uses Python's generic-type
# syntax to say "this agent's tools will receive an AgentDeps as context" —
# it's a type hint for tooling/editors, not something that changes behavior
# at runtime.
agent = Agent[AgentDeps](
    name="Starter Agent",  # a human-readable name for this agent
    instructions=SYSTEM_PROMPT,  # the system prompt defined above
    tools=[
        add_emoji_reaction
    ],  # list of tools (functions) the model is allowed to call
    model="gpt-4.1-mini",  # which underlying LLM to use
)


def run_agent(input_items, deps):
    """Run the agent, optionally connecting to the Slack MCP server.

    input_items: either a plain string (the user's message) or a list of
        prior conversation messages plus the new one — see thread_context/.
    deps: an AgentDeps instance carrying the Slack client, IDs, and tokens
        for the current conversation.
    """
    print("I'm in agent/agent.py/run_agent()")

    # Only connect to the Slack MCP server if this specific user has
    # authorized it (i.e. we have a per-user OAuth token for them).
    if deps.user_token:
        logger.info("Slack MCP Server enabled (user_token present)")
        # _run_with_mcp is an "async def" function (defined below), so it
        # returns a coroutine, not a final result. asyncio.run(...) is what
        # actually executes that coroutine from this normal ("sync") function
        # and waits for/returns its final result.
        return asyncio.run(_run_with_mcp(input_items, deps))

    logger.info("Slack MCP Server disabled (no user_token)")
    # Runner.run_sync is the synchronous ("blocking") way to execute an agent:
    # it runs the agent, lets it call tools as needed, and returns once the
    # agent has produced a final answer. `context=deps` is how the AgentDeps
    # object becomes available inside tool functions (see emoji_reaction.py).
    return Runner.run_sync(agent, input=input_items, context=deps)


# "async def" marks this as a coroutine function: calling it doesn't run it
# immediately, it returns an awaitable that must be run inside an event loop
# (which asyncio.run(...) above provides).
async def _run_with_mcp(input_items, deps):
    """Run the agent with the Slack MCP Server connected."""

    print("I'm in agent/agent.py/_run_with_mcp()")

    # Describe the MCP server connection: its URL, plus an Authorization
    # header carrying this specific user's Slack OAuth token so the MCP
    # server acts with their permissions.
    mcp_server = MCPServerStreamableHttp(
        params={
            "url": SLACK_MCP_URL,
            "headers": {"Authorization": f"Bearer {deps.user_token}"},
        },
    )
    # "async with" opens the connection to the MCP server at the start of
    # this block and guarantees it gets cleanly closed afterward, even if an
    # error happens inside the block (similar to a regular "with" block for
    # files, but for async resources).
    async with mcp_server:
        # Make a copy of our agent that additionally has this MCP server's
        # tools available, without permanently modifying the shared `agent`
        # object used elsewhere.
        agent_with_mcp = agent.clone(mcp_servers=[mcp_server])
        # The async equivalent of Runner.run_sync — "await" pauses this
        # function until the agent finishes running and produces a result.
        return await Runner.run(agent_with_mcp, input=input_items, context=deps)
