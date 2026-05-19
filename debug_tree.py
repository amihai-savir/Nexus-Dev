"""Debug: test the index.html tree parser."""
import io
import re
import zipfile
from typing import Dict, List, Tuple

def _parse_nested_ul_tree(html: str) -> List[Dict]:
    """Parse nested <ul><li><a href="...">title</a><ul>children</ul></li></ul> from index.html."""
    marker = "Available Pages:"
    idx = html.find(marker)
    if idx == -1:
        idx = html.find("<ul")
    if idx == -1:
        return []

    html_slice = html[idx:]

    result: List[Dict] = []
    stack: List[List[Dict]] = [result]

    # Two-pass: first find all tags, then process
    tag_pattern = re.compile(r'<(/?)(ul|li|a)(\s[^>]*)?\s*/?>', re.IGNORECASE)
    link_pattern = re.compile(r'<a\s+href=["\']([^"\']+)["\'][^>]*>([^<]*)</a>', re.IGNORECASE)
    
    # Find all link nodes first
    link_map: Dict[int, tuple] = {}  # position → (href, title)
    for m in link_pattern.finditer(html_slice):
        link_map[m.start()] = (m.group(1).strip(), m.group(2).strip())
    
    for m in tag_pattern.finditer(html_slice):
        is_close = m.group(1) == '/'
        tag_name = m.group(2).lower()
        pos = m.start()
        
        if tag_name == 'ul' and not is_close:
            stack.append([])
        elif tag_name == 'ul' and is_close:
            if len(stack) > 1:
                children = stack.pop()
                parent_list = stack[-1]
                if parent_list and children:
                    # Append as children of the last node in the parent list
                    parent_list[-1]["children"].extend(children)
                elif not parent_list and children:
                    # No parent node yet — promote children to this level
                    parent_list.extend(children)
        elif tag_name == 'a' and not is_close and pos in link_map:
            href, title = link_map[pos]
            if href and title and not href.startswith("#") and not href.startswith("http"):
                node = {"title": title, "href": href, "children": []}
                if stack:
                    stack[-1].append(node)

    return result


# Read the zip and extract index.html
zip_path = r'C:\Users\savira\Downloads\Confluence-space-export-061155-338.html.zip'
with zipfile.ZipFile(zip_path) as zf:
    names = [n.replace("\\", "/") for n in zf.namelist()]
    index_files = [n for n in names if n.endswith("/index.html") or n == "index.html"]
    print(f"Index files: {index_files}")
    
    if index_files:
        index_html = zf.read(index_files[0]).decode("utf-8", errors="replace")
        
        # Find the "Available Pages" section
        marker_idx = index_html.find("Available Pages:")
        print(f"'Available Pages:' found at index: {marker_idx}")
        
        if marker_idx > -1:
            snippet = index_html[marker_idx:marker_idx+500]
            print(f"\nSnippet around 'Available Pages:':\n{snippet}")
        
        # Debug: test patterns on snippet
        test_snippet = index_html[marker_idx:marker_idx+2000]
        tag_pat = re.compile(r'<(/?)(ul|li|a)(\s[^>]*)?\s*/?>', re.IGNORECASE)
        link_pat = re.compile(r'<a\s+href=["\']([^"\']+)["\'][^>]*>([^<]*)</a>', re.IGNORECASE)
        
        print("\n--- Tags found ---")
        for m in tag_pat.finditer(test_snippet):
            print(f"  pos={m.start():4d} close={m.group(1)!r} tag={m.group(2)!r}  full={m.group(0)[:60]}")
        
        print("\n--- Links found ---")
        for m in link_pat.finditer(test_snippet):
            print(f"  pos={m.start():4d} href={m.group(1)!r} title={m.group(2)!r}")
        
        tree = _parse_nested_ul_tree(index_html)
        print(f"\nTree has {len(tree)} top-level nodes")
        
        def print_tree(nodes, indent=0):
            for n in nodes:
                print(f"{'  ' * indent}- {n['title']} -> {n['href']}")
                if n.get('children'):
                    print_tree(n['children'], indent + 1)
        
        print_tree(tree)
