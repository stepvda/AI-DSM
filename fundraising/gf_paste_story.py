"""Paste the story into the Quill editor through the real macOS clipboard.

Quill parses genuine paste events correctly, so the formatting (bold section
headings, bullet lists) survives. The user's clipboard is saved and restored.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from gf_session import edge_page, save, settle, shot

HERE = Path(__file__).parent
HTML = HERE / "story.html"
BACKUP = Path("/var/folders/dj/pq8btnnx2sv0bckzvrzzn54m0000gn/T/kilo/clipboard-backup.txt")


def restore_clipboard() -> None:
    if BACKUP.exists():
        subprocess.run(["pbcopy"], stdin=BACKUP.open("rb"), check=False)
        print("clipboard restored from backup")
    else:
        print("no clipboard backup to restore")


def main() -> None:
    # preserve whatever the user had
    got = subprocess.run(["pbpaste"], capture_output=True)
    if got.returncode == 0 and got.stdout:
        BACKUP.write_bytes(got.stdout)
        print(f"saved {len(got.stdout)} bytes of existing clipboard text")

    print(subprocess.run(
        ["osascript", "-e",
         f'set the clipboard to (read (POSIX file "{HTML}") as «class HTML»)'],
        capture_output=True, text=True).stderr or "clipboard set to HTML")

    try:
        with edge_page() as (ctx, page):
            print("URL:", page.url)
            title = page.input_value("#fund_name")
            print("title field currently:", repr(title))
            if not title:
                page.fill("#fund_name", "AI-DSM: a behavioural safety instrument for AI systems")
                page.wait_for_timeout(700)
                print("title re-filled:", repr(page.input_value("#fund_name")))

            page.click(".ql-editor")
            page.wait_for_timeout(500)
            page.keyboard.press("Meta+a")
            page.wait_for_timeout(300)
            page.keyboard.press("Meta+v")
            settle(page, 4000)

            html = page.evaluate("() => document.querySelector('.ql-editor').innerHTML")
            text = page.evaluate("() => document.querySelector('.ql-editor').innerText")
            print(f"stored html  : {len(html)} chars")
            print(f"stored text  : {len(text)} chars")
            print("keeps <strong>:", "<strong>" in html)
            print("keeps <li>    :", "<li>" in html)
            print("first 200    :", html[:200].replace("\n", " "))
            print("shot:", shot(page, "story-pasted"))
            save(page, "story-pasted")
    finally:
        restore_clipboard()


if __name__ == "__main__":
    main()
