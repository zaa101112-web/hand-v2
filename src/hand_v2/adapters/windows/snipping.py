"""Open the installed Windows snipping overlay; never synthesize input.

The desktop URI entry point needs neither package identity nor a callback
registration. A successful request is not proof that a screenshot was saved.
"""
import os


class WindowsSnippingTool:
    def __init__(self, startfile=None):
        self._startfile=startfile if startfile is not None else os.startfile

    def open_overlay(self):
        self._startfile('ms-screenclip:')
