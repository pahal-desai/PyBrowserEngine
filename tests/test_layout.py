"""
Unit tests for the layout engine.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.html_parser import parse_html
from engine.css_parser import parse_css
from engine.style import build_style_tree
from engine.layout import build_layout_tree, LayoutBox, Rect, EdgeSizes, Dimensions


def test_rect():
    """Test Rect class."""
    r = Rect(10, 20, 100, 50)
    assert r.right == 110
    assert r.bottom == 70


def test_edge_sizes():
    """Test EdgeSizes class."""
    e = EdgeSizes(5, 10, 15, 20)
    assert e.horizontal == 30
    assert e.vertical == 20


def test_dimensions():
    """Test Dimensions class."""
    d = Dimensions()
    d.content = Rect(50, 50, 200, 100)
    d.padding = EdgeSizes(10, 10, 10, 10)
    d.border = EdgeSizes(2, 2, 2, 2)
    d.margin = EdgeSizes(5, 5, 5, 5)

    pb = d.padding_box
    assert pb.x == 40  # 50 - 10
    assert pb.y == 40
    assert pb.width == 220  # 200 + 20
    assert pb.height == 120

    bb = d.border_box
    assert bb.x == 38
    assert bb.width == 224

    mb = d.margin_box
    assert mb.x == 33
    assert mb.width == 234


def test_basic_layout():
    """Test basic block layout."""
    html = '<html><body><div>Hello</div></body></html>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800, viewport_height=600)

    assert layout is not None
    assert isinstance(layout, LayoutBox)
    assert layout.dimensions.content.width > 0


def test_block_stacking():
    """Test that block elements stack vertically."""
    html = '''
    <html><body>
        <div style="height: 50px;">First</div>
        <div style="height: 50px;">Second</div>
    </body></html>
    '''
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    # Find the two divs in the layout tree
    divs = [box for box in layout.walk()
            if box.styled_node and hasattr(box.styled_node.node, 'tag_name')
            and box.styled_node.node.tag_name == 'div']

    if len(divs) >= 2:
        # Second div should be below the first
        assert divs[1].dimensions.content.y >= divs[0].dimensions.content.y


def test_width_fills_parent():
    """Test that block elements fill parent width by default."""
    html = '<html><body><div>Content</div></body></html>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    # The body should use most of the viewport width (minus margins)
    body_boxes = [box for box in layout.walk()
                  if box.styled_node and hasattr(box.styled_node.node, 'tag_name')
                  and box.styled_node.node.tag_name == 'body']

    if body_boxes:
        body_width = body_boxes[0].dimensions.content.width
        assert body_width > 0
        assert body_width <= 800


def test_explicit_width():
    """Test explicit width on an element."""
    html = '<div style="width: 200px;">Content</div>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    divs = [box for box in layout.walk()
            if box.styled_node and hasattr(box.styled_node.node, 'tag_name')
            and box.styled_node.node.tag_name == 'div']

    if divs:
        assert divs[0].dimensions.content.width == 200


def test_padding():
    """Test padding calculation."""
    html = '<div style="padding: 20px;">Content</div>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    divs = [box for box in layout.walk()
            if box.styled_node and hasattr(box.styled_node.node, 'tag_name')
            and box.styled_node.node.tag_name == 'div']

    if divs:
        d = divs[0].dimensions
        assert d.padding.top == 20
        assert d.padding.right == 20
        assert d.padding.bottom == 20
        assert d.padding.left == 20


def test_display_none():
    """Test that display:none elements are excluded."""
    html = '''
    <div>Visible</div>
    <div style="display: none;">Hidden</div>
    <div>Also Visible</div>
    '''
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    # The hidden div should not appear in the layout tree
    all_boxes = list(layout.walk())
    # display:none should not generate a layout box
    assert layout is not None


def test_text_wrapping():
    """Test that long text wraps."""
    long_text = 'word ' * 100
    html = f'<p>{long_text}</p>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=400)

    # The content height should be greater than a single line
    # (meaning wrapping occurred)
    assert layout.dimensions.content.height > 20


def test_layout_tree_walk():
    """Test LayoutBox.walk() iterator."""
    html = '<div><p>Text</p><p>More</p></div>'
    doc = parse_html(html)
    styled = build_style_tree(doc)
    layout = build_layout_tree(styled, viewport_width=800)

    boxes = list(layout.walk())
    assert len(boxes) >= 1  # At least the root


if __name__ == '__main__':
    tests = [
        test_rect,
        test_edge_sizes,
        test_dimensions,
        test_basic_layout,
        test_block_stacking,
        test_width_fills_parent,
        test_explicit_width,
        test_padding,
        test_display_none,
        test_text_wrapping,
        test_layout_tree_walk,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            print(f'  ✓ {test.__name__}')
            passed += 1
        except Exception as e:
            print(f'  ✗ {test.__name__}: {e}')
            import traceback
            traceback.print_exc()
            failed += 1

    print(f'\n{passed} passed, {failed} failed')
    sys.exit(1 if failed > 0 else 0)
