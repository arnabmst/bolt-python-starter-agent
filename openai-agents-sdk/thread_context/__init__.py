# thread_context/__init__.py
#
# Creates ONE shared ConversationStore instance for the whole running app,
# and exposes it as `conversation_store`. Every file that needs to read or
# write conversation history imports this same object with
# `from thread_context import conversation_store`, so they're all reading
# from and writing to the same in-memory data.

from .store import ConversationStore  # the class defined in store.py

print("I'm in thread_context/__init__.py")

# Instantiating it here (at import time, not inside a function) means this
# object is created exactly once when the app starts, and stays alive/shared
# for as long as the process runs.
conversation_store = ConversationStore()

__all__ = ["conversation_store"]
