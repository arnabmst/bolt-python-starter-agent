# listeners/views/app_home_builder.py
#
# A pure "builder" function: given a couple of simple inputs, it returns a
# Python dict describing the App Home tab's layout using Slack's "Block Kit"
# format. It has no side effects (doesn't call Slack itself) — the caller
# (app_home_opened.py) is responsible for actually publishing this view.

print("I'm in listeners/views/app_home_builder.py")


def build_app_home_view(
    install_url: str | None = None, is_connected: bool = False
) -> dict:
    """Build the App Home Block Kit view.

    Args:
        install_url: OAuth install URL. When provided, the user has not
            connected and will see a link to install.
        is_connected: When ``True``, the user is connected and the MCP
            status section shows as connected.
    """
    # `blocks` is a Python list of dicts. Each dict is one Block Kit "block"
    # (a UI section). Slack renders this list top-to-bottom as the tab's
    # content. This is standard Slack Block Kit JSON, just written as Python
    # dict/list literals instead of a JSON string.
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "Hey there :wave: I'm your Slack assistant.",
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",  # "mrkdwn" enables Slack's markdown-like formatting (bold, italics, links)
                "text": (
                    "I'm here to help! You can ask me questions, have a conversation, "
                    "or ask me to do things in Slack.\n\n"
                    "Send me a *direct message* or *mention me in a channel* to get started."
                ),
            },
        },
        {"type": "divider"},  # a plain horizontal line separator
    ]

    # Depending on the MCP connection state, append one more "status"
    # section (and a small explanatory "context" line below it) to the
    # blocks list. list.append(...) adds a single item to the end of a list.
    if is_connected:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    # "\U0001f7e2" is a green-circle emoji written as a raw
                    # Unicode escape sequence (an alternative to typing/
                    # pasting the emoji character directly into the file).
                    "text": "\U0001f7e2 *Slack MCP Server is connected.*",
                },
            }
        )
        blocks.append(
            {
                "type": "context",  # small, greyed-out helper text
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "The agent can search messages, read channels, and more.",
                    }
                ],
            }
        )
    elif install_url:
        # Not connected yet, but we have a URL for the user to click to
        # start the OAuth flow — show a red-circle status with a link.
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    # f"...{install_url}..." is an f-string: the
                    # {install_url} part gets replaced with the actual value
                    # of that variable when the string is built.
                    # "<url|text>" is Slack's mrkdwn syntax for a clickable link.
                    "text": f"\U0001f534 *Slack MCP Server is disconnected.* <{install_url}|Connect the Slack MCP Server.>",
                },
            }
        )
        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "The Slack MCP Server enables the agent to search messages, read channels, and more.",
                    }
                ],
            }
        )
    else:
        # Neither connected nor able to show an install link (e.g. running
        # via Socket Mode without OAuth configured) — just link to the docs
        # explaining how to enable it.
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "\U0001f534 *Slack MCP Server is disconnected.* <https://github.com/slack-samples/bolt-python-starter-agent/blob/main/openai-agents-sdk/README.md#slack-mcp-server|Learn how to enable the Slack MCP Server.>",
                },
            }
        )
        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "The Slack MCP Server enables the agent to search messages, read channels, and more.",
                    }
                ],
            }
        )

    # The final return value: a dict with "type": "home" (telling Slack this
    # is a Home tab view) plus the list of blocks we built above. This whole
    # dict gets handed to client.views_publish(view=...) by the caller.
    return {
        "type": "home",
        "blocks": blocks,
    }
