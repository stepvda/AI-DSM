"""Search the server-rendered HTML for the fundraiser's amount fields."""
import json, re
from pathlib import Path
from gf_session import edge_page, settle

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"
OUT = Path(__file__).parent / "dump"; OUT.mkdir(exist_ok=True)

with edge_page() as (ctx, page):
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    html = page.content()
    (OUT / "public-page.html").write_text(html, encoding="utf8")
    print("html chars:", len(html))

for key in ("currentAmount", "goalAmount", "amountRaised", "donationCount",
            "__NEXT_DATA__", "__APOLLO_STATE__", "apolloState", "108243673"):
    idxs = [m.start() for m in re.finditer(re.escape(key), html)]
    print(f"{key:18s}: {len(idxs)} occurrence(s)")
    for i in idxs[:2]:
        print("    ...", html[max(0, i - 120):i + 200].replace("\n", " ")[:320])

print("\n== any money-looking strings ==")
for m in list(re.finditer(r'\{"amount":[^}]{0,60}\}', html))[:6]:
    print("   ", m.group(0))
for m in list(re.finditer(r'"(?:amount|value)":\s*0(?:\.0)?', html))[:6]:
    print("   zero:", m.group(0))
