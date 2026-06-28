"""
Renderer — Executes paint commands on a tkinter Canvas.

Translates abstract paint commands (DrawRect, DrawText, etc.) into
actual tkinter Canvas drawing calls. Handles scrolling, viewport
clipping, and font management.
"""

import tkinter as tk
import tkinter.font as tkfont
from engine.paint import DrawRect, DrawText, DrawLine, DrawBorder, DrawImage


class Renderer:
    """
    Renders paint commands to a tkinter Canvas.
    
    Usage:
        renderer = Renderer(canvas)
        renderer.render(commands, scroll_y=0)
    """

    def __init__(self, canvas):
        self.canvas = canvas
        self._font_cache = {}
        self._image_cache = {}

    def render(self, commands, scroll_y=0, viewport_height=600):
        """
        Render a list of paint commands to the canvas.
        
        Args:
            commands: List of PaintCommand objects
            scroll_y: Current vertical scroll offset
            viewport_height: Height of the visible viewport
        """
        self.canvas.delete('all')

        for cmd in commands:
            if isinstance(cmd, DrawRect):
                self._draw_rect(cmd, scroll_y, viewport_height)
            elif isinstance(cmd, DrawText):
                self._draw_text(cmd, scroll_y, viewport_height)
            elif isinstance(cmd, DrawLine):
                self._draw_line(cmd, scroll_y, viewport_height)
            elif isinstance(cmd, DrawBorder):
                self._draw_border(cmd, scroll_y, viewport_height)
            elif isinstance(cmd, DrawImage):
                self._draw_image(cmd, scroll_y, viewport_height)

    def _is_visible(self, y, height, scroll_y, viewport_height):
        """Check if an element is within the visible viewport."""
        screen_y = y - scroll_y
        return screen_y + height > -50 and screen_y < viewport_height + 50

    def _draw_rect(self, cmd, scroll_y, viewport_height):
        """Draw a filled rectangle."""
        if not self._is_visible(cmd.y, cmd.height, scroll_y, viewport_height):
            return

        if cmd.width <= 0 or cmd.height <= 0:
            return

        color = cmd.color
        if not color or color == 'transparent':
            return

        x1 = cmd.x
        y1 = cmd.y - scroll_y
        x2 = cmd.x + cmd.width
        y2 = cmd.y + cmd.height - scroll_y

        try:
            self.canvas.create_rectangle(
                x1, y1, x2, y2,
                fill=color, outline='', width=0
            )
        except tk.TclError:
            pass  # Invalid color

    def _draw_text(self, cmd, scroll_y, viewport_height):
        """Draw text."""
        if not cmd.text or cmd.text.isspace():
            return

        if not self._is_visible(cmd.y, cmd.font_size, scroll_y, viewport_height):
            return

        x = cmd.x
        y = cmd.y - scroll_y
        color = cmd.color or '#000000'

        font = self._get_font(cmd.font_size, cmd.font_family, cmd.bold, cmd.italic)

        try:
            text_id = self.canvas.create_text(
                x, y,
                text=cmd.text,
                fill=color,
                font=font,
                anchor='nw'
            )

            # Draw underline
            if cmd.underline:
                bbox = self.canvas.bbox(text_id)
                if bbox:
                    self.canvas.create_line(
                        bbox[0], bbox[3] - 1, bbox[2], bbox[3] - 1,
                        fill=color, width=1
                    )

            # Draw strikethrough
            if cmd.strikethrough:
                bbox = self.canvas.bbox(text_id)
                if bbox:
                    mid_y = (bbox[1] + bbox[3]) / 2
                    self.canvas.create_line(
                        bbox[0], mid_y, bbox[2], mid_y,
                        fill=color, width=1
                    )

        except tk.TclError:
            pass

    def _draw_line(self, cmd, scroll_y, viewport_height):
        """Draw a line."""
        y1 = cmd.y1 - scroll_y
        y2 = cmd.y2 - scroll_y

        try:
            self.canvas.create_line(
                cmd.x1, y1, cmd.x2, y2,
                fill=cmd.color or '#000000',
                width=cmd.width
            )
        except tk.TclError:
            pass

    def _draw_border(self, cmd, scroll_y, viewport_height):
        """Draw a border rectangle."""
        if not self._is_visible(cmd.y, cmd.height, scroll_y, viewport_height):
            return

        self._draw_rect(DrawRect(cmd.x, cmd.y, cmd.width, cmd.height, cmd.color),
                        scroll_y, viewport_height)

    def _draw_image(self, cmd, scroll_y, viewport_height):
        """Draw an image with a fallback for unsupported formats."""
        if not self._is_visible(cmd.y, cmd.height, scroll_y, viewport_height):
            return

        x = cmd.x
        y = cmd.y - scroll_y
        w = cmd.width
        h = cmd.height

        from engine.networking import fetch

        def draw_fallback():
            # Draw placeholder [IMG] box
            try:
                self.canvas.create_rectangle(x, y, x + w, y + h, outline='#cccccc', fill='#f8f9fa')
                self.canvas.create_text(x + w/2, y + h/2, text='[IMG]', fill='#999999', justify='center')
            except tk.TclError:
                pass

        try:
            # Check cache
            if cmd.src in self._image_cache:
                photo = self._image_cache[cmd.src]
                if photo is not None:
                    self.canvas.create_image(x, y, image=photo, anchor='nw')
                else:
                    draw_fallback()
                return

            # Fetch image synchronously
            resp = fetch(cmd.src, timeout=3)
            if resp.ok and resp.body:
                try:
                    photo = tk.PhotoImage(data=resp.body)
                    self._image_cache[cmd.src] = photo
                    self.canvas.create_image(x, y, image=photo, anchor='nw')
                except tk.TclError:
                    # Unsupported format (e.g., JPEG, SVG, WebP)
                    self._image_cache[cmd.src] = None
                    draw_fallback()
            else:
                self._image_cache[cmd.src] = None
                draw_fallback()
        except Exception:
            self._image_cache[cmd.src] = None
            draw_fallback()

    def _get_font(self, size, family='sans-serif', bold=False, italic=False):
        """Get or create a tkinter font. Caches results."""
        key = (int(size), family, bold, italic)
        if key in self._font_cache:
            return self._font_cache[key]

        # Map CSS font families to system fonts
        tk_family = self._map_font_family(family)
        weight = 'bold' if bold else 'normal'
        slant = 'italic' if italic else 'roman'

        font = tkfont.Font(
            family=tk_family,
            size=-int(max(1, size)),  # negative = pixel size in tkinter
            weight=weight,
            slant=slant
        )
        self._font_cache[key] = font
        return font

    def _map_font_family(self, css_family):
        """Map CSS font-family to a system font name."""
        if not css_family:
            return 'Helvetica'

        family = css_family.lower().strip().strip('"\'')

        # Check each family in the list
        families = [f.strip().strip('"\'').lower() for f in family.split(',')]

        for f in families:
            if f in ('monospace', 'courier new', 'courier', 'consolas',
                     'lucida console', 'monaco'):
                return 'Courier'
            elif f in ('serif', 'times new roman', 'times', 'georgia',
                       'palatino', 'book antiqua'):
                return 'Times'
            elif f in ('sans-serif', 'arial', 'helvetica', 'verdana',
                       'tahoma', 'trebuchet ms', 'segoe ui', 'roboto',
                       'inter', 'system-ui', '-apple-system'):
                return 'Helvetica'
            elif f == 'fantasy':
                return 'Helvetica'
            elif f == 'cursive':
                return 'Helvetica'

        return 'Helvetica'

    def measure_text(self, text, font_size, font_family='sans-serif',
                     bold=False, italic=False):
        """Measure the width of text using the actual tkinter font."""
        font = self._get_font(font_size, font_family, bold, italic)
        return font.measure(text)

    def clear_font_cache(self):
        """Clear the font cache."""
        self._font_cache.clear()
