from gf_session import edge_page, save, shot
with edge_page() as (ctx, page):
    print("URL:", page.url)
    print("modals:", page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('[role=dialog], [class*=modal], [class*=Modal], [class*=overlay]').forEach(e=>{
            const r=e.getBoundingClientRect();
            if (r.width>200 && r.height>200) out.push({cls:(e.className||'').toString().slice(0,80),
                aria:e.getAttribute('aria-label'), text:e.innerText.slice(0,80).replace(/\\n/g,' ')});
        });
        return out;
    }"""))
    print("editor visible:", page.locator(".ql-editor").is_visible())
    print("activeElement:", page.evaluate("() => document.activeElement ? document.activeElement.className : 'none'"))
    print("story chars now:", page.evaluate("() => document.querySelector('.ql-editor').innerText.length"))
    print("shot:", shot(page, "state"))
