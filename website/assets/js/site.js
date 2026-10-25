/* AI-DSM website — navigation, PDF modal viewer and the inline film player.
   No dependencies; progressively enhances a site that works without JS. */
(function () {
  "use strict";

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

  /* ---------- PDF modal ------------------------------------------------- */
  const modal = document.getElementById("pdf-modal");
  if (!modal) return;

  const frame = modal.querySelector("iframe");
  const titleEl = modal.querySelector("[data-modal-title]");
  const downloadPdf = modal.querySelector("[data-modal-pdf]");
  const downloadDocx = modal.querySelector("[data-modal-docx]");
  const openLink = modal.querySelector("[data-modal-open]");
  const closeBtn = modal.querySelector(".modal-close");
  const backdrop = modal.querySelector(".modal-backdrop");
  let lastFocus = null;

  function openModal(data) {
    lastFocus = document.activeElement;
    if (titleEl) titleEl.textContent = data.title || "Document";
    if (downloadPdf) {
      if (data.pdf) { downloadPdf.href = data.pdf; downloadPdf.hidden = false; }
      else { downloadPdf.hidden = true; }
    }
    if (downloadDocx) {
      if (data.docx) {
        downloadDocx.href = data.docx;
        downloadDocx.textContent = data.docxLabel || "Download DOCX";
        downloadDocx.hidden = false;
      } else { downloadDocx.hidden = true; }
    }
    /* data-page opens the document at a section, e.g. a results chapter */
    const page = data.page ? "page=" + data.page : "";
    if (openLink) {
      if (data.pdf) { openLink.href = data.pdf + (page ? "#" + page : ""); openLink.hidden = false; }
      else { openLink.hidden = true; }
    }
    frame.src = data.pdf ? data.pdf + "#" + (page ? page + "&" : "") + "view=FitH" : "";
    modal.setAttribute("data-open", "true");
    document.body.setAttribute("data-modal", "true");
    if (closeBtn) closeBtn.focus();
  }

  function closeModal() {
    modal.setAttribute("data-open", "false");
    document.body.removeAttribute("data-modal");
    frame.src = "about:blank";
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  document.addEventListener("click", function (event) {
    const trigger = event.target.closest("[data-pdf]");
    if (!trigger) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button > 0) return;
    if (trigger.dataset.pdf === "") return;
    event.preventDefault();
    openModal({
      pdf: trigger.dataset.pdf,
      page: trigger.dataset.page,
      docx: trigger.dataset.docx,
      docxLabel: trigger.dataset.docxLabel,
      title: trigger.dataset.title || trigger.getAttribute("aria-label"),
    });
  });

  modal.addEventListener("click", function (event) {
    if (event.target === backdrop) closeModal();
  });
  if (closeBtn) closeBtn.addEventListener("click", closeModal);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && modal.getAttribute("data-open") === "true") closeModal();
  });

  /* ---------- inline film player --------------------------------------- */
  const player = document.querySelector("[data-player]");
  if (!player) return;

  const video = player.querySelector("video");
  const playerTitle = player.querySelector("[data-player-title]");
  const playerMeta = player.querySelector("[data-player-meta]");
  const playerDownload = player.querySelector("[data-player-download]");
  const filmButtons = Array.prototype.slice.call(document.querySelectorAll("[data-film]"));

  function loadFilm(button) {
    const src = button.dataset.src;
    const poster = button.dataset.poster;
    if (video.dataset.src === src) {
      video.play().catch(function () {});
      return;
    }
    video.dataset.src = src;
    video.setAttribute("poster", poster || "");
    video.src = src;
    video.load();
    if (playerTitle) playerTitle.textContent = button.dataset.title || "";
    if (playerMeta) playerMeta.textContent = button.dataset.meta || "";
    if (playerDownload) playerDownload.href = src;
    filmButtons.forEach(function (other) {
      other.setAttribute("aria-current", String(other === button));
    });
    video.play().catch(function () {});
    if (window.matchMedia("(max-width: 940px)").matches) {
      player.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  filmButtons.forEach(function (button) {
    button.addEventListener("click", function () { loadFilm(button); });
  });

  /* heavy masters load only when asked for */
  const playFirst = player.querySelector("[data-play-featured]");
  if (playFirst) {
    playFirst.addEventListener("click", function () {
      const featured = filmButtons.find(function (b) { return b.dataset.featured === "true"; });
      if (featured) loadFilm(featured);
    });
  }
})();
