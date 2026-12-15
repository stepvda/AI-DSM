/* AI-DSM website — mobile navigation, and links into old home-page sections
   forwarded to the pages that hold them now. No dependencies; the site works
   without JavaScript. */
(function () {
  "use strict";

  /* ---------- sections that left the home page in December 2026 --------- */
  /* Links sent out before the redesign (grant letters, outreach mail) point
     at anchors on the old long home page; send each to its new page. */
  const moved = {
    "#manual": "website/manual.html",
    "#introduction": "website/manual.html",
    "#safer-revolution": "website/library.html#general",
    "#documents": "website/library.html",
    "#watch": "website/library.html#films",
    "#essays": "website/library.html#essays",
    "#promoted": "website/future-we-can-avoid.html",
    "#study": "website/results.html#study",
    "#layer-rule": "website/results.html#layers",
    "#fund": "website/support.html",
    "#contact": "website/support.html#contact",
  };
  if (document.body.getAttribute("data-page") === "home" && moved[window.location.hash]) {
    window.location.replace(moved[window.location.hash]);
    return;
  }

  /* ---------- mobile navigation ---------------------------------------- */
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      const open = nav.getAttribute("data-open") === "true";
      nav.setAttribute("data-open", String(!open));
      toggle.setAttribute("aria-expanded", String(!open));
    });
    nav.addEventListener("click", function (event) {
      /* the toggle is visible exactly when the menu is collapsed (site.css) */
      if (event.target.tagName === "A" && getComputedStyle(toggle).display !== "none") {
        nav.setAttribute("data-open", "false");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }
})();
