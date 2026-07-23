# agent/tools/__init__.py
#
# Makes "agent/tools" a Python package and re-exports the tool function so
# other files can write `from agent.tools import add_emoji_reaction` instead
# of the longer `from agent.tools.emoji_reaction import add_emoji_reaction`.
# If you add more tool files later (e.g. a new "search.py"), import and list
# them here too.

from .emoji_reaction import add_emoji_reaction

print("I'm in agent/tools/__init__.py")

__all__ = ["add_emoji_reaction"]
