#!/usr/bin/env python3
"""
Scratch Browser — A browser engine built entirely from scratch.

No WebView. No Chromium. Every stage of the rendering pipeline
(HTML parsing, CSS parsing, style resolution, layout, painting)
is implemented from scratch in Python.

Usage:
    python main.py                    # Open the home page
    python main.py http://example.com # Open a specific URL
    python main.py file:///path.html  # Open a local file
"""

import sys
import tkinter as tk
from gui.browser_window import BrowserWindow


def main():
    """Launch the Scratch Browser."""
    # Parse command-line URL
    initial_url = None
    if len(sys.argv) > 1:
        initial_url = sys.argv[1]

    # Create the tkinter root window
    root = tk.Tk()

    # Set window icon title
    root.title('Scratch Browser')

    # macOS-specific tweaks
    try:
        # Set the app name in the menu bar
        root.createcommand('tk::mac::ShowPreferences', lambda: None)
    except Exception:
        pass

    # Create the browser window
    browser = BrowserWindow(root, initial_url)

    # Handle window close
    def on_close():
        root.destroy()
        sys.exit(0)

    root.protocol('WM_DELETE_WINDOW', on_close)

    # Start the event loop
    root.mainloop()


if __name__ == '__main__':
    main()
