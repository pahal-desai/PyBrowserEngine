"""
Paint Module — Converts the layout tree into a flat list of paint commands.

Paint commands are simple drawing instructions (draw rect, draw text, etc.)
that can be executed by any rendering backend.
"""

from engine.dom import Element, Text
from engine.layout import LayoutBox, TextFragment
from engine.css_parser import parse_color, parse_length


# ═══════════════════════════════════════════════════════════════════════
# Paint Commands
# ═══════════════════════════════════════════════════════════════════════

class PaintCommand:
    """Base class for paint commands."""
    pass


class DrawRect(PaintCommand):
    """Draw a filled rectangle."""

    def __init__(self, x, y, width, height, color):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.color = color  # hex string

    def __repr__(self):
        return f'DrawRect({self.x:.0f},{self.y:.0f} {self.width:.0f}x{self.height:.0f} {self.color})'


class DrawBorder(PaintCommand):
    """Draw a border (one side at a time)."""

    def __init__(self, x, y, width, height, side, border_width, color, style='solid'):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.side = side  # 'top', 'right', 'bottom', 'left'
        self.border_width = border_width
        self.color = color
        self.style = style

    def __repr__(self):
        return f'DrawBorder({self.side} {self.border_width}px {self.color})'


class DrawText(PaintCommand):
    """Draw a text string."""

    def __init__(self, x, y, text, color, font_size, font_family='sans-serif',
                 bold=False, italic=False, underline=False, strikethrough=False):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.font_size = font_size
        self.font_family = font_family
        self.bold = bold
        self.italic = italic
        self.underline = underline
        self.strikethrough = strikethrough

    def __repr__(self):
        return f'DrawText({self.x:.0f},{self.y:.0f} "{self.text[:20]}" {self.color})'


class DrawLine(PaintCommand):
    """Draw a line."""

    def __init__(self, x1, y1, x2, y2, color, width=1.0):
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2
        self.color = color
        self.width = width


class DrawImage(PaintCommand):
    """Draw an image."""

    def __init__(self, x, y, width, height, src):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.src = src  # URL or path


class ClickableRegion:
    """Represents a clickable area (for links)."""

    def __init__(self, x, y, width, height, href, cursor='pointer'):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.href = href
        self.cursor = cursor

    def contains(self, px, py):
        """Check if a point is inside this region."""
        return (self.x <= px <= self.x + self.width and
                self.y <= py <= self.y + self.height)


# ═══════════════════════════════════════════════════════════════════════
# Paint Tree Builder
# ═══════════════════════════════════════════════════════════════════════

class Painter:
    """
    Traverses the layout tree and produces paint commands.
    """

    def __init__(self):
        self.commands = []
        self.clickable_regions = []
        self._list_counters = {}  # For ordered list numbering

    def paint(self, layout_root):
        """
        Paint the layout tree.
        
        Returns: (commands, clickable_regions)
        """
        self.commands = []
        self.clickable_regions = []
        self._list_counters = {}
        self._paint_box(layout_root)
        return self.commands, self.clickable_regions

    def _paint_box(self, box):
        """Paint a single layout box and its children."""
        # 1. Paint background
        self._paint_background(box)

        # 2. Paint borders
        self._paint_borders(box)

        # 3. Paint list marker
        if box.box_type == 'list-item':
            self._paint_list_marker(box)

        # 4. Paint inline text content
        if box.text_lines:
            self._paint_text_lines(box)

        # 5. Paint children
        for child in box.children:
            self._paint_box(child)

        # 6. Paint HR elements
        if box.styled_node and isinstance(box.styled_node.node, Element):
            if box.styled_node.node.tag_name == 'hr':
                self._paint_hr(box)

    def _paint_background(self, box):
        """Paint the background color of a box."""
        if box.styled_node is None:
            return

        bg = box.styled_node.get('background-color', 'transparent')
        if bg and bg != 'transparent' and bg != 'inherit':
            color = parse_color(bg)
            if color and color.a > 0:
                r = box.dimensions.border_box
                self.commands.append(DrawRect(r.x, r.y, r.width, r.height, color.to_hex()))

    def _paint_borders(self, box):
        """Paint the borders of a box."""
        if box.styled_node is None:
            return

        d = box.dimensions
        bb = d.border_box

        sides = [
            ('top', d.border.top, bb.x, bb.y, bb.width, d.border.top),
            ('right', d.border.right, bb.right - d.border.right, bb.y, d.border.right, bb.height),
            ('bottom', d.border.bottom, bb.x, bb.bottom - d.border.bottom, bb.width, d.border.bottom),
            ('left', d.border.left, bb.x, bb.y, d.border.left, bb.height),
        ]

        for side, width, x, y, w, h in sides:
            if width <= 0:
                continue
            style = box.styled_node.get(f'border-{side}-style', 'none')
            if style == 'none' or style == 'hidden':
                continue
            color_str = box.styled_node.get(f'border-{side}-color', '#000000')
            color = parse_color(color_str)
            if color:
                self.commands.append(DrawRect(x, y, w, h, color.to_hex()))

    def _paint_list_marker(self, box):
        """Paint a list item marker (bullet or number)."""
        if box.styled_node is None:
            return

        list_type = box.styled_node.get('list-style-type', 'disc')
        if list_type == 'none':
            return

        d = box.dimensions
        font_size = self._get_font_size(box.styled_node)
        color = box.styled_node.get_color('color', '#000000')

        # Position marker to the left of the content
        marker_x = d.content.x - 20
        marker_y = d.content.y

        if list_type == 'disc':
            marker = '•'
        elif list_type == 'circle':
            marker = '○'
        elif list_type == 'square':
            marker = '▪'
        elif list_type == 'decimal':
            # Find the parent list and determine the index
            parent = box.parent
            index = 1
            if parent:
                li_count = 0
                for child in parent.children:
                    if child.box_type == 'list-item':
                        li_count += 1
                    if child is box:
                        index = li_count
                        break
            marker = f'{index}.'
        else:
            marker = '•'

        self.commands.append(DrawText(
            marker_x, marker_y, marker, color, font_size,
            box.styled_node.get('font-family', 'sans-serif')
        ))

    def _paint_text_lines(self, box):
        """Paint text lines within a box."""
        for line in box.text_lines:
            for frag in line.fragments:
                if not getattr(frag, 'is_replaced', False) and (not frag.text or frag.text.isspace()):
                    continue

                styled = frag.styled_node
                if styled is None:
                    continue

                font_size = self._get_font_size(styled)
                
                if getattr(frag, 'is_replaced', False):
                    node = styled.node
                    if node.tag_name == 'img':
                        src = node.attributes.get('src', '')
                        if src:
                            self.commands.append(DrawImage(frag.x, frag.y, frag.width, frag.height, src))
                    elif node.tag_name == 'input':
                        # Draw input box background
                        self.commands.append(DrawRect(frag.x, frag.y, frag.width, frag.height, '#ffffff'))
                        # Draw border
                        self.commands.append(DrawBorder(frag.x, frag.y, frag.width, frag.height, 'top', 1.0, '#cccccc'))
                        self.commands.append(DrawBorder(frag.x, frag.y, frag.width, frag.height, 'left', 1.0, '#cccccc'))
                        self.commands.append(DrawBorder(frag.x, frag.y, frag.width, frag.height, 'bottom', 1.0, '#cccccc'))
                        self.commands.append(DrawBorder(frag.x, frag.y, frag.width, frag.height, 'right', 1.0, '#cccccc'))
                        
                        # Draw text/placeholder
                        val = node.attributes.get('value', '')
                        if not val:
                            val = node.attributes.get('placeholder', '')
                            text_color = '#888888'
                        else:
                            text_color = '#000000'
                            
                        if val:
                            font_family = styled.get('font-family', 'sans-serif')
                            self.commands.append(DrawText(
                                frag.x + 5, frag.y + (frag.height - font_size) / 2,
                                val, text_color, font_size, font_family
                            ))
                else:
                    color = styled.get_color('color', '#000000')
                    font_family = styled.get('font-family', 'sans-serif')
                    font_weight = styled.get('font-weight', 'normal')
                    font_style = styled.get('font-style', 'normal')
                    text_decoration = styled.get('text-decoration', 'none')

                    bold = font_weight in ('bold', '700', '800', '900')
                    italic = font_style == 'italic'
                    underline = 'underline' in text_decoration if text_decoration else False
                    strikethrough = 'line-through' in text_decoration if text_decoration else False

                    self.commands.append(DrawText(
                        frag.x, frag.y, frag.text, color, font_size,
                        font_family, bold, italic, underline, strikethrough
                    ))

                # Register clickable region for links (and inputs)
                if frag.is_link and frag.href:
                    self.clickable_regions.append(ClickableRegion(
                        frag.x, frag.y, frag.width, max(font_size, frag.height),
                        frag.href
                    ))
                elif getattr(frag, 'is_replaced', False) and styled.node.tag_name == 'input':
                    # Allow clicking inputs (even though we don't have interactive forms yet)
                    self.clickable_regions.append(ClickableRegion(
                        frag.x, frag.y, frag.width, frag.height,
                        None, cursor='text'
                    ))

    def _paint_hr(self, box):
        """Paint a horizontal rule."""
        d = box.dimensions
        y = d.content.y + d.content.height / 2
        color_str = box.styled_node.get('border-top-color', '#cccccc')
        color = parse_color(color_str)
        hex_color = color.to_hex() if color else '#cccccc'

        self.commands.append(DrawLine(
            d.content.x, y,
            d.content.x + d.content.width, y,
            hex_color, 1.0
        ))

    def _get_font_size(self, styled):
        """Get font size from styled node."""
        val = styled.get('font-size', '16px')
        if isinstance(val, str):
            length = parse_length(val)
            if length:
                return length.to_px(16.0)
            try:
                return float(val)
            except ValueError:
                return 16.0
        return 16.0


def paint(layout_root):
    """
    Paint a layout tree and return paint commands.
    
    Returns: (commands, clickable_regions)
    """
    painter = Painter()
    return painter.paint(layout_root)
