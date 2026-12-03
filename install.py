#!/usr/bin/env python3
"""Install or refresh DevTools in a standalone HTML prototype."""
import argparse
import os
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parent
START = "<!-- prototype-devtools:start -->"
END = "<!-- prototype-devtools:end -->"
CONFIG = '<script type="application/json" id="prototype-devtools-config">'
BODY_END = re.compile(r"</body\s*>", re.IGNORECASE)


def build_panel():
    demo = (ROOT / "devtools.html").read_text(encoding="utf-8")
    css = demo.split("/* ---------- кнопка настроек ---------- */", 1)[1].split("</style>", 1)[0]
    css = re.sub(r"@media\(min-width:640px\)\{[^\n]*\}\n", "", css)
    css = css.replace("body.ppopen .ppfab", ":host(.ppopen) .ppfab")
    css = ":host{--accent:#3758C9;--pp-ease:cubic-bezier(.32,.72,0,1)}\n" + css
    css = css.replace("[data-pp-theme=dark]", ":host([data-pp-theme=dark])")
    shell = '<button class="ppfab"' + demo.split('<button class="ppfab"', 1)[1].split("</aside>", 1)[0] + "</aside>"
    js = demo.split("<script>", 1)[1].split("</script>", 1)[0]
    start = js.index("const CONFIG=")
    end = js.index("const load=", start)
    js = js[:start] + """const B=document.getElementById('prototype-devtools');
const root=B.attachShadow({mode:'open'});
root.append(document.getElementById('prototype-devtools-ui').content.cloneNode(true));
const $=id=>root.getElementById(id);
const body=$('ppBody'), P=$('ppPanel'), FAB=$('ppFab');
const custom=JSON.parse(document.getElementById('prototype-devtools-config').textContent);
const CONFIG={
  storageKey:'prototype-devtools:'+location.pathname,
  basic:[],advanced:[],controls:[],checks:[],reviewVariants:[],
  ...custom,
  availability:{site:true,mweb:true,wide:true,app:false,...custom.availability},
  defaults:{view:'site',theme:'system',appFull:false,...custom.defaults}
};
""" + js[end:]
    start = js.index("function drawStage()")
    end = js.index("/* ---------- элементы панели", start)
    js = js[:start] + """function drawStage(){
  const resolvedTheme=applyTheme();
  document.documentElement.dataset.prototypeTheme=resolvedTheme;
  document.documentElement.style.colorScheme=resolvedTheme;
  document.documentElement.dataset.prototypeView=state.view;
  document.documentElement.dataset.prototypeViewport=mobileViewport.matches?'mobile':'desktop';
  B.dispatchEvent(new CustomEvent('prototype-devtools:change',{
    bubbles:true,composed:true,detail:{...state,resolvedTheme,deviceViewport:mobileViewport.matches?'mobile':'desktop'}
  }));
}
""" + js[end:]
    js = js.replace("if(opts&&opts.stage) drawStage(); else { const v=$('view'); if(v) renderView(v,state,state.view); }", "drawStage();")
    js = js.replace("return state.view==='app' ? stageEl.querySelector('.screen,.device-view') : $('frame');",
                    "return document.querySelector(custom.captureSelector ?? '[data-prototype-capture]') ?? document.body;")
    js = js.replace("addEventListener('resize',fit);\n", "")
    js = js.replace("if(window.ResizeObserver) new ResizeObserver(fit).observe(stageEl);\n", "")
    js = js.replace("e.target.isContentEditable", "e.composedPath()[0].isContentEditable")
    js = js.replace("(e.target.tagName||'')", "(e.composedPath()[0].tagName||'')")
    return css, shell, js


def install(path):
    original = path.read_bytes().decode("utf-8")
    config = '{"checks":[["Сайт","unchecked","Нужен прогон"],["Адаптив","unchecked","Нужен прогон"],["МП","unchecked","Нужно проверить наличие отдельной версии"],["Тема","unchecked","Проверить цвета прототипа"]]}'
    start, end = original.find(START), original.find(END)
    if start >= 0 or end >= 0:
        if start < 0 or end < start or original.count(START) != 1 or original.count(END) != 1:
            raise ValueError("Invalid DevTools markers")
        block = original[start:end]
        config = block.split(CONFIG, 1)[1].split("</script>", 1)[0]
        before, after = original[:start], original[end + len(END):]
    else:
        if 'id="kkPanel"' in original or 'id="ppPanel"' in original:
            raise ValueError("Existing panel detected. Migrate its controls using integration.md.")
        endings = list(BODY_END.finditer(original))
        if not endings:
            raise ValueError("Expected an explicit closing body tag")
        offset = endings[-1].start()
        before, after = original[:offset] + "\n", "\n" + original[offset:]
    css, shell, js = build_panel()
    block = f"""{START}
<div id="prototype-devtools"></div>
{CONFIG}{config}</script>
<template id="prototype-devtools-ui"><style>{css}</style>{shell}</template>
<script>{js}</script>
{END}"""
    updated = before + block + after
    if updated == original:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(updated.encode("utf-8"))
            handle.close()
            temp.chmod(path.stat().st_mode & 0o777)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Standalone UTF-8 HTML file")
    args = parser.parse_args()
    try:
        install(args.html.resolve())
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f"DevTools: {error}\n")
