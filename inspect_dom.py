from bs4 import BeautifulSoup

with open("debug_live_source.html", encoding="utf-8") as f:
    soup = BeautifulSoup(f, "html.parser")

# Print all divs that have 'qa' anywhere in their class
print("=== DIVS WITH 'qa' IN CLASS ===")
for el in soup.find_all("div", class_=lambda c: c and any("qa" in cls.lower() for cls in c)):
    classes = " ".join(el.get("class", []))
    text_preview = el.get_text(strip=True)[:60].replace("\n", " ")
    print(f"  <div class='{classes}'> → {repr(text_preview)}")
print()

# Print children of body > div to find the real structure
print("=== BODY TOP-LEVEL DIV STRUCTURE ===")
body = soup.find("body")
if body:
    for child in body.children:
        if hasattr(child, "name") and child.name == "div":
            classes = " ".join(child.get("class", []))
            print(f"  <div class='{classes}'>")
            for grandchild in child.children:
                if hasattr(grandchild, "name") and grandchild.name == "div":
                    gc_classes = " ".join(grandchild.get("class", []))
                    text = grandchild.get_text(strip=True)[:50].replace("\n"," ")
                    print(f"      <div class='{gc_classes}'> → {repr(text)}")
print()

# Find the div that CONTAINS the span with text='D'
print("=== PARENT CHAIN OF answer span with text 'D' ===")
for sp in soup.find_all("span", class_="qa_answer"):
    if sp.get_text(strip=True):
        el = sp
        chain = []
        while el and el.name:
            chain.append(f"<{el.name} class='{' '.join(el.get('class',[]))}' id='{el.get('id','')}'>")
            el = el.parent
        for c in reversed(chain[:8]):
            print(" ", c)
        print()

# Show the qa_options div content (search whole page, not in container)
print("=== ALL qa_options DIVS ===")
for opts in soup.find_all("div", class_="qa_options"):
    parent_classes = " ".join(opts.parent.get("class", []))
    text = opts.get_text(separator="|", strip=True)[:200]
    print(f"  parent_class='{parent_classes}'")
    print(f"  innerHTML: {opts}")
    print()
