"""Shared flags between the async server and the capture thread."""

import threading

# True while an agent is speaking through the speakers — the capture loop mutes
# its input during this window so the assistant doesn't hear itself.
speaking = threading.Event()
