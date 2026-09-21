"""Verify the story as stored, then advance to the review screen."""

from __future__ import annotations

from pathlib import Path

from gf_session import edge_page, save, settle, shot

HERE = Path(__file__).parent
OUT = HERE / "dump"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with edge_page() as (ctx, page):
        ed = page.locator(".ql-editor")
        html = page.evaluate("() => document.querySelector('.ql-editor').innerHTML")
        text = page.evaluate("() => document.querySelector('.ql-editor').innerText")
        (OUT / "editor-story.html").write_text(html, encoding="utf8")
        (OUT / "editor-story.txt").write_text(text, encoding="utf8")

        print("editor html chars:", len(html))
        print("editor text chars:", len(text))
        for tag in ("<strong>", "<em>", "<li>", "<a ", "<ul", "<ol"):
            print(f"  {tag:10s}: {html.count(tag)}")
        print("title:", repr(page.input_value("#fund_name")))

        # scroll the editor to capture the top of the story
        page.evaluate("() => document.querySelector('.ql-editor').scrollIntoView(true)")
        page.evaluate("() => { const e=document.querySelector('.ql-editor'); if(e.parentElement) e.parentElement.scrollTop=0; }")
        page.wait_for_timeout(800)
        print("shot top:", shot(page, "story-top"))

        print("\n--- first 400 chars of stored story ---")
        print(text[:400])
        print("\n--- last 300 chars ---")
        print(text[-300:])

        print("\n=== advancing to review ===")
        page.click("button:has-text('Review')")
        settle(page, 7000)
        print("URL  :", page.url)
        print("SHOT :", shot(page, "review"))
        save(page, "review")
        print("\n--- review page text ---")
        print(page.inner_text("body")[:3000])


if __name__ == "__main__":
    main()
