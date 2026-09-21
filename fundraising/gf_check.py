"""Verify the cloned Edge profile carries a signed-in GoFundMe session."""

from __future__ import annotations

from gf_session import dismiss_consent, edge_page, save, settle, shot

IN = ["your fundraisers", "sign out", "log out", "my account", "donations you",
      "start a gofundme", "your name"]
OUT = ["sign in", "log in", "sign up"]


def main() -> None:
    with edge_page() as (ctx, page):
        print("pages open:", len(ctx.pages))
        page.goto("https://www.gofundme.com/", wait_until="domcontentloaded",
                  timeout=90_000)
        settle(page, 4000)
        dismiss_consent(page)
        settle(page, 2000)

        print("URL   :", page.url)
        print("TITLE :", page.title())
        print("SHOT  :", shot(page, "01-home"))

        text = save(page, "01-home")
        low = text.lower()
        print("IN  markers:", [m for m in IN if m in low])
        print("OUT markers:", [m for m in OUT if m in low])
        print("cookies visible to page:", len(ctx.cookies()))
        gfm = [c["name"] for c in ctx.cookies() if "gofundme" in c.get("domain", "")]
        print("gofundme cookies:", sorted(set(gfm))[:20])
        print("---- first 1500 chars ----")
        print(text[:1500])


if __name__ == "__main__":
    main()
