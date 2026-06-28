"""
Layout Engine — Computes the position and size of every element.

Implements the CSS box model with block and inline layout:
- Block layout: elements stack vertically
- Inline layout: text and inline elements flow horizontally with word wrapping
- Box model: content + padding + border + margin
- Width/height resolution
- Margin collapsing
- Anonymous block boxes for mixed content
"""

from engine.dom import Element, Text
from engine.style import StyledNode
from engine.css_parser import parse_length, parse_color


# ═══════════════════════════════════════════════════════════════════════
# Geometry
# ═══════════════════════════════════════════════════════════════════════

class Rect:
    """A simple rectangle with position and size."""

    def __init__(self, x=0.0, y=0.0, width=0.0, height=0.0):
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height

    def __repr__(self):
        return f'Rect({self.x:.1f}, {self.y:.1f}, {self.width:.1f}x{self.height:.1f})'


class EdgeSizes:
    """Sizes of the four edges (top, right, bottom, left)."""

    def __init__(self, top=0.0, right=0.0, bottom=0.0, left=0.0):
        self.top = top
        self.right = right
        self.bottom = bottom
        self.left = left

    @property
    def horizontal(self):
        return self.left + self.right

    @property
    def vertical(self):
        return self.top + self.bottom


class Dimensions:
    """The full box model dimensions for a layout box."""

    def __init__(self):
        self.content = Rect()
        self.padding = EdgeSizes()
        self.border = EdgeSizes()
        self.margin = EdgeSizes()

    @property
    def padding_box(self):
        """Content area + padding."""
        r = self.content
        return Rect(
            r.x - self.padding.left,
            r.y - self.padding.top,
            r.width + self.padding.horizontal,
            r.height + self.padding.vertical
        )

    @property
    def border_box(self):
        """Content area + padding + border."""
        r = self.padding_box
        return Rect(
            r.x - self.border.left,
            r.y - self.border.top,
            r.width + self.border.horizontal,
            r.height + self.border.vertical
        )

    @property
    def margin_box(self):
        """Content area + padding + border + margin."""
        r = self.border_box
        return Rect(
            r.x - self.margin.left,
            r.y - self.margin.top,
            r.width + self.margin.horizontal,
            r.height + self.margin.vertical
        )


# ═══════════════════════════════════════════════════════════════════════
# Layout Box Types
# ═══════════════════════════════════════════════════════════════════════

class LayoutBox:
    """
    A box in the layout tree.
    
    Each box has dimensions (position + size + padding/border/margin),
    a reference to the styled node, and children.
    """

    def __init__(self, box_type='block', styled_node=None):
        self.box_type = box_type  # 'block', 'inline', 'anonymous', 'text', 'list-item'
        self.styled_node = styled_node
        self.dimensions = Dimensions()
        self.children = []
        self.parent = None

        # For text/inline boxes
        self.text_lines = []  # list of TextLine objects

        # For list items
        self.list_marker = None  # e.g., '•', '1.', '2.'
        self.list_index = 0

    @property
    def content_area(self):
        return self.dimensions.content

    def walk(self):
        """Iterate over this box and all descendants."""
        yield self
        for child in self.children:
            yield from child.walk()

    def __repr__(self):
        node_info = ''
        if self.styled_node and isinstance(self.styled_node.node, Element):
            node_info = f' <{self.styled_node.node.tag_name}>'
        elif self.styled_node and isinstance(self.styled_node.node, Text):
            preview = self.styled_node.node.data[:20].strip()
            node_info = f' "{preview}"'
        return f'LayoutBox({self.box_type}{node_info})'


class TextLine:
    """A single line of text within an inline formatting context."""

    def __init__(self):
        self.fragments = []  # list of TextFragment
        self.x = 0.0
        self.y = 0.0
        self.width = 0.0
        self.height = 0.0
        self.baseline = 0.0


class TextFragment:
    """A run of text with uniform styling."""

    def __init__(self, text, styled_node, x=0.0, y=0.0, width=0.0, height=0.0, is_replaced=False, box=None):
        self.text = text
        self.styled_node = styled_node
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.is_replaced = is_replaced
        self.box = box
        self.is_link = False
        self.href = None

        # Check if this is inside an <a> tag
        if styled_node:
            node = styled_node.node
            while node:
                if isinstance(node, Element) and node.tag_name == 'a':
                    self.is_link = True
                    self.href = node.attributes.get('href', '')
                    break
                node = node.parent


# ═══════════════════════════════════════════════════════════════════════
# Font Metrics (simplified)
# ═══════════════════════════════════════════════════════════════════════

class FontMetrics:
    """Simplified font metrics for text measurement."""

    # Average character width ratios for common fonts
    # These are approximations — tkinter will do the real measurement
    MONO_RATIO = 0.6    # monospace font
    SANS_RATIO = 0.52   # sans-serif font
    SERIF_RATIO = 0.50  # serif font

    @staticmethod
    def get_char_width(font_size, font_family='sans-serif'):
        """Estimate average character width for a font."""
        if 'mono' in font_family.lower() or 'courier' in font_family.lower():
            return font_size * FontMetrics.MONO_RATIO
        elif 'serif' in font_family.lower() and 'sans' not in font_family.lower():
            return font_size * FontMetrics.SERIF_RATIO
        else:
            return font_size * FontMetrics.SANS_RATIO

    @staticmethod
    def measure_text(text, font_size, font_family='sans-serif'):
        """Estimate the width of a text string."""
        char_width = FontMetrics.get_char_width(font_size, font_family)
        return len(text) * char_width

    @staticmethod
    def get_line_height(font_size, line_height_value='1.2'):
        """Calculate line height from CSS value."""
        if isinstance(line_height_value, str):
            lh = parse_length(line_height_value)
            if lh:
                return lh.to_px(font_size)
            try:
                return float(line_height_value) * font_size
            except ValueError:
                return font_size * 1.2
        return font_size * 1.2


# ═══════════════════════════════════════════════════════════════════════
# Layout Engine
# ═══════════════════════════════════════════════════════════════════════

class LayoutEngine:
    """
    Computes layout for a styled tree.
    
    Usage:
        engine = LayoutEngine(viewport_width=800)
        root_box = engine.layout(styled_tree)
    """

    def __init__(self, viewport_width=800, viewport_height=600):
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.list_counters = {}  # For ordered list numbering

    def layout(self, styled_root):
        """Perform layout on the styled tree. Returns the root LayoutBox."""
        # Create the containing block (viewport)
        containing = Dimensions()
        containing.content = Rect(0, 0, self.viewport_width, 0)

        # Build the layout tree
        root_box = self._build_layout_box(styled_root)
        if root_box is None:
            root_box = LayoutBox('block')

        # Perform layout
        self._layout_box(root_box, containing)

        return root_box

    def _build_layout_box(self, styled_node):
        """Recursively build a layout tree from a styled tree."""
        if styled_node.is_none:
            return None

        # Hardcode hide hidden inputs since CSS parser lacks attribute selectors
        if hasattr(styled_node.node, 'tag_name') and styled_node.node.tag_name == 'input':
            if styled_node.node.attributes.get('type') == 'hidden':
                return None

        display = styled_node.display

        if display in ('block', 'list-item', 'table', 'table-row',
                        'table-cell', 'table-header-group',
                        'table-row-group', 'table-footer-group'):
            box = LayoutBox('block', styled_node)

            if display == 'list-item':
                box.box_type = 'list-item'

            # Process children
            # If we have a mix of block and inline children, wrap inline
            # children in anonymous block boxes
            inline_children = []

            for child_styled in styled_node.children:
                child_box = self._build_layout_box(child_styled)
                if child_box is None:
                    continue

                if child_box.box_type in ('block', 'list-item'):
                    # Flush any pending inline children
                    if inline_children:
                        anon = self._create_anonymous_block(inline_children)
                        anon.parent = box
                        box.children.append(anon)
                        inline_children = []
                    child_box.parent = box
                    box.children.append(child_box)
                else:
                    inline_children.append(child_box)

            # Flush remaining inline children
            if inline_children:
                # If there are also block children, wrap in anonymous box
                has_block = any(c.box_type in ('block', 'list-item') for c in box.children)
                if has_block:
                    anon = self._create_anonymous_block(inline_children)
                    anon.parent = box
                    box.children.append(anon)
                else:
                    for c in inline_children:
                        c.parent = box
                        box.children.append(c)

            return box

        else:
            # Inline element or text
            if isinstance(styled_node.node, Text):
                box = LayoutBox('text', styled_node)
                return box
            else:
                box = LayoutBox('inline', styled_node)

                for child_styled in styled_node.children:
                    child_box = self._build_layout_box(child_styled)
                    if child_box:
                        child_box.parent = box
                        box.children.append(child_box)

                return box

    def _create_anonymous_block(self, inline_children):
        """Create an anonymous block box to wrap inline content."""
        anon = LayoutBox('anonymous')
        for child in inline_children:
            child.parent = anon
            anon.children.append(child)
        return anon

    def _layout_box(self, box, containing):
        """Layout a box within its containing block."""
        if box.box_type in ('block', 'list-item', 'anonymous'):
            self._layout_block(box, containing)
        elif box.box_type in ('inline', 'text'):
            # Inline elements are laid out as part of their parent's inline formatting context
            pass  # Handled by _layout_inline_children

    def _layout_block(self, box, containing):
        """Layout a block-level box."""
        # Calculate width
        self._calculate_block_width(box, containing)

        # Calculate position
        self._calculate_block_position(box, containing)

        # Layout children
        if self._has_inline_children(box):
            self._layout_inline_children(box)
        else:
            self._layout_block_children(box)

        # Calculate height
        self._calculate_block_height(box)

    def _calculate_block_width(self, box, containing):
        """Calculate the width of a block box."""
        d = box.dimensions
        style = box.styled_node

        if style is None:
            d.content.width = containing.content.width
            return

        container_width = containing.content.width

        # Get explicit width or auto
        width_val = style.get('width', 'auto')

        # Get margins, padding, borders
        d.margin.left = self._resolve_length(style, 'margin-left', container_width)
        d.margin.right = self._resolve_length(style, 'margin-right', container_width)
        d.padding.left = self._resolve_length(style, 'padding-left', container_width)
        d.padding.right = self._resolve_length(style, 'padding-right', container_width)

        blw = style.get('border-left-width', '0px')
        brw = style.get('border-right-width', '0px')
        bls = style.get('border-left-style', 'none')
        brs = style.get('border-right-style', 'none')
        d.border.left = self._resolve_length_raw(blw, container_width) if bls != 'none' else 0
        d.border.right = self._resolve_length_raw(brw, container_width) if brs != 'none' else 0

        total_non_content = (d.margin.left + d.margin.right +
                             d.padding.left + d.padding.right +
                             d.border.left + d.border.right)

        if width_val == 'auto' or width_val == '' or width_val is None:
            d.content.width = max(0, container_width - total_non_content)
        else:
            explicit_width = self._resolve_length_raw(width_val, container_width)
            d.content.width = explicit_width

        # Apply max-width (works for both auto and explicit width)
        max_width = style.get('max-width', 'none')
        if max_width and max_width != 'none':
            mw = self._resolve_length_raw(max_width, container_width)
            d.content.width = min(d.content.width, mw)

        # Auto margins with constrained width: center the box
        ml = style.get('margin-left', '0px')
        mr = style.get('margin-right', '0px')
        if ml == 'auto' or mr == 'auto':
            remaining = container_width - d.content.width - (d.padding.left + d.padding.right + d.border.left + d.border.right)
            if ml == 'auto' and mr == 'auto':
                d.margin.left = max(0, remaining / 2)
                d.margin.right = max(0, remaining / 2)
            elif ml == 'auto':
                d.margin.left = max(0, remaining - d.margin.right)
            elif mr == 'auto':
                d.margin.right = max(0, remaining - d.margin.left)

    def _calculate_block_position(self, box, containing):
        """Calculate the position of a block box."""
        d = box.dimensions
        style = box.styled_node

        if style is None:
            d.content.x = containing.content.x
            d.content.y = containing.content.y + containing.content.height
            return

        container_width = containing.content.width

        d.margin.top = self._resolve_length(style, 'margin-top', container_width)
        d.margin.bottom = self._resolve_length(style, 'margin-bottom', container_width)
        d.padding.top = self._resolve_length(style, 'padding-top', container_width)
        d.padding.bottom = self._resolve_length(style, 'padding-bottom', container_width)

        btw = style.get('border-top-width', '0px')
        bbw = style.get('border-bottom-width', '0px')
        bts = style.get('border-top-style', 'none')
        bbs = style.get('border-bottom-style', 'none')
        d.border.top = self._resolve_length_raw(btw, container_width) if bts != 'none' else 0
        d.border.bottom = self._resolve_length_raw(bbw, container_width) if bbs != 'none' else 0

        d.content.x = (containing.content.x +
                        d.margin.left + d.padding.left + d.border.left)
        d.content.y = (containing.content.y + containing.content.height +
                        d.margin.top + d.padding.top + d.border.top)

    def _layout_block_children(self, box):
        """Layout block-level children (stack vertically)."""
        for child in box.children:
            self._layout_box(child, box.dimensions)
            # Advance the containing block's height
            box.dimensions.content.height += child.dimensions.margin_box.height

    def _has_inline_children(self, box):
        """Check if a box has inline/text children."""
        if not box.children:
            return False
        # An anonymous block always has inline children
        if box.box_type == 'anonymous':
            return True
        # Check children types
        return any(c.box_type in ('inline', 'text') for c in box.children)

    def _layout_inline_children(self, box):
        """
        Layout inline/text children with word wrapping.
        
        Implements inline formatting context:
        - Text flows left to right
        - Wraps at the container's right edge
        - Each line is a TextLine with TextFragments
        """
        d = box.dimensions
        available_width = d.content.width
        font_size = 16.0
        line_height_val = '1.2'
        text_align = 'left'

        if box.styled_node:
            font_size = self._get_font_size(box.styled_node)
            line_height_val = box.styled_node.get('line-height', '1.2')
            text_align = box.styled_node.get('text-align', 'left')

        # Handle list item markers
        marker_offset = 0
        if box.parent and box.parent.box_type == 'list-item' and box.parent.styled_node:
            list_type = box.parent.styled_node.get('list-style-type', 'disc')
            if list_type and list_type != 'none':
                marker_offset = 0  # Marker is drawn outside

        # Collect all text runs (flatten inline tree)
        text_runs = []
        self._collect_text_runs(box, text_runs)

        if not text_runs:
            return

        # Do line breaking and layout
        lines = []
        current_line = TextLine()
        current_line.x = d.content.x
        current_x = d.content.x
        line_height = FontMetrics.get_line_height(font_size, line_height_val)

        for run_item, styled in text_runs:
            is_replaced = not isinstance(run_item, str)
            if is_replaced:
                text = ""
                replaced_box = run_item
            else:
                text = run_item
                replaced_box = None

            fsize = self._get_font_size(styled) if styled else font_size
            ffamily = styled.get('font-family', 'sans-serif') if styled else 'sans-serif'
            white_space = styled.get('white-space', 'normal') if styled else 'normal'

            if is_replaced:
                # Handle replaced element
                node = styled.node
                w_attr = node.attributes.get('width')
                h_attr = node.attributes.get('height')
                
                # Default sizes if missing
                if node.tag_name == 'img':
                    width = float(w_attr) if w_attr and w_attr.isdigit() else 50.0
                    height = float(h_attr) if h_attr and h_attr.isdigit() else 50.0
                else: # input
                    width = float(w_attr) if w_attr and w_attr.isdigit() else 200.0
                    height = float(h_attr) if h_attr and h_attr.isdigit() else 30.0

                # Check if it fits
                if current_x + width > d.content.x + available_width and current_line.fragments:
                    lines.append(current_line)
                    current_line = TextLine()
                    current_line.x = d.content.x
                    current_x = d.content.x

                frag = TextFragment("", styled, current_x, 0, width, height, is_replaced=True, box=replaced_box)
                current_line.fragments.append(frag)
                current_x += width
                continue

            if white_space == 'pre':
                # Preformatted: preserve whitespace and newlines
                for line_text in text.split('\n'):
                    if current_line.fragments and line_text == '':
                        # Empty line in pre
                        lines.append(current_line)
                        current_line = TextLine()
                        current_line.x = d.content.x
                        current_x = d.content.x
                        continue

                    word_width = FontMetrics.measure_text(line_text, fsize, ffamily)
                    frag = TextFragment(line_text, styled, current_x, 0, word_width, fsize)
                    current_line.fragments.append(frag)
                    current_x += word_width

                    # New line after each except the last
                    lines.append(current_line)
                    current_line = TextLine()
                    current_line.x = d.content.x
                    current_x = d.content.x

                # Remove the extra line break after last segment
                if lines and not current_line.fragments:
                    current_line = lines.pop()
                    if current_line.fragments:
                        last_frag = current_line.fragments[-1]
                        current_x = last_frag.x + last_frag.width

                continue

            # Normal: collapse whitespace and do word wrapping
            words = text.split()
            for i, word in enumerate(words):
                word_width = FontMetrics.measure_text(word, fsize, ffamily)
                space_width = FontMetrics.get_char_width(fsize, ffamily)

                # Add space before word (except at line start)
                if current_line.fragments:
                    test_x = current_x + space_width + word_width
                else:
                    test_x = current_x + word_width

                # Check if word fits on current line
                if test_x > d.content.x + available_width and current_line.fragments:
                    # Wrap to new line
                    lines.append(current_line)
                    current_line = TextLine()
                    current_line.x = d.content.x
                    current_x = d.content.x

                # Add space if needed
                if current_line.fragments:
                    space_frag = TextFragment(' ', styled, current_x, 0, space_width, fsize)
                    current_line.fragments.append(space_frag)
                    current_x += space_width

                # Add word
                frag = TextFragment(word, styled, current_x, 0, word_width, fsize)
                current_line.fragments.append(frag)
                current_x += word_width

        # Don't forget the last line
        if current_line.fragments:
            lines.append(current_line)

        # Position lines vertically
        y = d.content.y
        for line in lines:
            max_frag_height = fsize
            for frag in line.fragments:
                fs = self._get_font_size(frag.styled_node) if frag.styled_node else fsize
                if getattr(frag, 'is_replaced', False):
                    max_frag_height = max(max_frag_height, frag.height)
                else:
                    max_frag_height = max(max_frag_height, fs)

            lh = FontMetrics.get_line_height(max_frag_height, line_height_val)
            line.y = y
            line.height = lh
            line.width = 0

            # Calculate line width
            if line.fragments:
                last = line.fragments[-1]
                line.width = (last.x + last.width) - d.content.x

            # Apply text-align
            if text_align == 'center' and line.width < available_width:
                offset = (available_width - line.width) / 2
                for frag in line.fragments:
                    frag.x += offset
                line.x += offset
            elif text_align == 'right' and line.width < available_width:
                offset = available_width - line.width
                for frag in line.fragments:
                    frag.x += offset
                line.x += offset

            # Set fragment y positions
            for frag in line.fragments:
                frag.y = y + (lh - frag.height) / 2  # vertically center

            y += lh

        box.text_lines = lines
        d.content.height = max(0, y - d.content.y)

    def _collect_text_runs(self, box, runs):
        """Recursively collect text runs from inline/text boxes."""
        if box.box_type == 'text' and box.styled_node:
            text = box.styled_node.node.data
            runs.append((text, box.styled_node))
        elif box.styled_node and isinstance(box.styled_node.node, Element) and box.styled_node.node.tag_name in ('img', 'input'):
            # It's a replaced element
            runs.append((box, box.styled_node))
        else:
            # For inline, block, list-item, anonymous — recurse into children.
            # This is safe because _layout_inline_children is only called on
            # boxes whose children are ALL inline/text (block children would
            # have been separated by anonymous box wrapping in _build_layout_box).
            for child in box.children:
                self._collect_text_runs(child, runs)

    def _calculate_block_height(self, box):
        """Calculate the height of a block box."""
        style = box.styled_node
        if style is None:
            return

        height_val = style.get('height', 'auto')
        if height_val and height_val != 'auto':
            explicit_height = self._resolve_length_raw(height_val, self.viewport_height)
            box.dimensions.content.height = explicit_height

    # ═══════════════════════════════════════════════════════════════
    # Helpers
    # ═══════════════════════════════════════════════════════════════

    def _resolve_length(self, styled, prop, container_size):
        """Resolve a CSS length property to pixels."""
        val = styled.get(prop, '0px')
        return self._resolve_length_raw(val, container_size)

    def _resolve_length_raw(self, val, container_size):
        """Resolve a raw CSS value string to pixels."""
        if val is None or val == '' or val == 'auto' or val == 'none':
            return 0.0

        if isinstance(val, (int, float)):
            return float(val)

        length = parse_length(str(val))
        if length:
            if length.unit == '%':
                return length.value / 100.0 * container_size
            return length.to_px(container_size)

        try:
            return float(val)
        except (ValueError, TypeError):
            return 0.0

    def _get_font_size(self, styled):
        """Get font size in pixels from styled node."""
        if styled is None:
            return 16.0
        val = styled.get('font-size', '16px')
        return self._resolve_length_raw(val, 16.0) or 16.0


def build_layout_tree(styled_root, viewport_width=800, viewport_height=600):
    """
    Build a layout tree from a styled tree.
    
    Main entry point for the layout engine.
    
    Args:
        styled_root: The root StyledNode
        viewport_width: Width of the viewport in pixels
        viewport_height: Height of the viewport in pixels
    
    Returns:
        The root LayoutBox with computed positions and sizes
    """
    engine = LayoutEngine(viewport_width, viewport_height)
    return engine.layout(styled_root)
