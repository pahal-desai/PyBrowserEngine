import sys
from engine.html_parser import parse_html
from engine.dom import Element

with open('google.html', 'r', encoding='utf-8', errors='replace') as f:
    html = f.read()

doc = parse_html(html)

def print_tree(node, depth=0):
    indent = "  " * depth
    if isinstance(node, Element):
        print(f"{indent}<{node.tag_name}> id={node.id} class={node.class_list}")
        for child in node.children:
            print_tree(child, depth + 1)
    elif isinstance(node, Text):
        text = node.data.strip()
        if text:
            print(f"{indent}\"{text[:30]}...\"")
    else:
        # Document node
        for child in node.children:
            print_tree(child, depth + 1)

print_tree(doc)
