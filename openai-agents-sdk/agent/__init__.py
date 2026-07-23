# agent/__init__.py
#
# This file makes the "agent" folder into a Python "package" and controls
# what other files can import from it with `from agent import ...`.
# It re-exports a few names from the sibling files agent.py and deps.py so
# other code can write `from agent import AgentDeps, run_agent` instead of
# the longer `from agent.agent import run_agent` / `from agent.deps import AgentDeps`.

from .agent import (
    agent,
    run_agent,
)  # bring in `agent` (the Agent object) and `run_agent` (the function) from agent/agent.py
from .deps import AgentDeps  # bring in the AgentDeps dataclass from agent/deps.py

print("I'm in agent/__init__.py")

# __all__ is a convention that documents (and, for `from agent import *`,
# enforces) which names are considered this package's public API.
__all__ = ["agent", "AgentDeps", "run_agent"]
