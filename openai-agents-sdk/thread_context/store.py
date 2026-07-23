# thread_context/store.py
#
# Defines ConversationStore: a simple in-memory "database" (really just a
# Python dict) that remembers what's been said in each Slack thread, so the
# agent can have multi-turn conversations. It's "in-memory" meaning
# everything is lost if the process restarts — there's no real database
# involved, which is fine for a starter template but worth knowing.

import threading  # provides Lock, used to make this safe to use from multiple threads at once
import time  # used to record/check timestamps for expiring old entries

print("I'm in thread_context/store.py")


class ConversationStore:
    """Thread-safe in-memory conversation history store.

    Stores message histories keyed by (channel_id, thread_ts).
    Includes TTL-based cleanup and a maximum conversation limit.
    """

    print("I'm in thread_context/store.py/ConversationStore()")

    # __init__ is Python's constructor: it runs automatically whenever you
    # write `ConversationStore()` (as thread_context/__init__.py does),
    # setting up this object's initial state.
    def __init__(self, ttl_seconds: int = 86400, max_conversations: int = 1000):
        print("I'm in thread_context/store.py/ConversationStore().__init__()")
        # The actual storage: a dict whose keys are (channel_id, thread_ts)
        # TUPLES (a pair of two strings) and whose values are small dicts
        # holding {"messages": [...], "timestamp": ...}. Using a tuple of two
        # values as a dict key is a common Python pattern for "composite
        # keys" (identifying something by more than one piece of info).
        self._store: dict[tuple[str, str], dict] = {}
        # A Lock is like a "one person at a time" gate: whichever thread
        # calls .acquire() (via the `with self._lock:` blocks below) first
        # gets exclusive access until it's done, so two Slack events being
        # handled concurrently can't corrupt _store by writing at the same
        # time.
        self._lock = threading.Lock()
        # How long (in seconds) a conversation is kept before being treated
        # as expired. 86400 seconds = 24 hours.
        self._ttl_seconds = ttl_seconds
        # A safety cap on total remembered conversations, so a busy workspace
        # can't cause this dict to grow forever and eat all the memory.
        self._max_conversations = max_conversations

    def get_history(self, channel_id: str, thread_ts: str) -> list | None:
        """Retrieve conversation history for a thread.

        Returns None if no history exists or if the history has expired.
        """
        print("I'm in thread_context/store.py/ConversationStore().get_history()")
        # Build the same composite key format used when history was saved.
        key = (channel_id, thread_ts)
        # "with self._lock:" acquires the lock for the duration of this
        # indented block, then automatically releases it afterward (even if
        # an error happens) — the safe way to use a Lock.
        with self._lock:
            # dict.get(key) returns None if the key isn't present, instead of
            # raising a KeyError like `self._store[key]` would.
            entry = self._store.get(key)
            if entry is None:
                return None
            # If more time than `ttl_seconds` has passed since this entry was
            # last saved, treat it as stale: delete it and report "no history".
            if time.time() - entry["timestamp"] > self._ttl_seconds:
                del self._store[key]
                return None
            return entry["messages"]

    def set_history(self, channel_id: str, thread_ts: str, messages: list) -> None:
        """Store conversation history for a thread."""
        print("I'm in thread_context/store.py/ConversationStore().set_history()")
        key = (channel_id, thread_ts)
        with self._lock:
            # Overwrite (or create) this thread's entry with the latest
            # message list and the current time, so future TTL checks are
            # measured from this save.
            self._store[key] = {
                "messages": messages,
                "timestamp": time.time(),
            }
            # After every save, take the opportunity to tidy up old/excess
            # entries so the store doesn't grow without bound.
            self._cleanup()

    def _cleanup(self) -> None:
        """Remove expired entries and enforce max conversation limit."""
        print("I'm in thread_context/store.py/ConversationStore().cleanup()")
        now = time.time()

        # A "list comprehension": builds a new list by looping over
        # self._store.items() (each (key, value) pair) and keeping only the
        # keys `k` whose entry has expired. This is a compact way to write
        # what would otherwise be a for-loop with an if-check and .append().
        expired = [
            k
            for k, v in self._store.items()
            if now - v["timestamp"] > self._ttl_seconds
        ]
        for k in expired:
            del self._store[k]

        # If we're still over the allowed maximum after removing expired
        # entries, delete the OLDEST remaining ones until we're back under
        # the limit.
        if len(self._store) > self._max_conversations:
            # sorted(..., key=...) orders the store's keys by their entry's
            # timestamp, oldest first. `key=lambda k: ...` defines a tiny,
            # unnamed function (a "lambda") that, given a key `k`, returns the
            # value sorted() should compare by (here, that entry's timestamp).
            sorted_keys = sorted(
                self._store.keys(), key=lambda k: self._store[k]["timestamp"]
            )
            # Slice notation sorted_keys[:N] takes the first N items from the
            # front of the (oldest-first) list — i.e. exactly the oldest
            # "len(self._store) - self._max_conversations" entries, which is
            # precisely how many need to be removed to get back to the limit.
            for k in sorted_keys[: len(self._store) - self._max_conversations]:
                del self._store[k]
