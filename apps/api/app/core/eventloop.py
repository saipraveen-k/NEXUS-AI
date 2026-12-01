"""Event loop selection.

psycopg's async driver cannot run on Windows' default ``ProactorEventLoop``.
Uvicorn picks Proactor on Windows unless reloading, so we always request a
selector loop:

    uvicorn app.main:app --loop app.core.eventloop:new_selector_loop

(uvicorn calls a custom ``--loop`` import string directly to create the loop.)
On Linux/macOS this is the default loop anyway.
"""

import asyncio


def new_selector_loop() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()
