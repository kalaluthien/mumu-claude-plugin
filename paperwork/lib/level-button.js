// The button on a record that opens the level the record leads to, one markup and one icon on every paperwork page; where it sits on
// the record is the page's. A page calls `paperworkLevelButton(make, name, open)` with the element maker, the name of the level it opens
// and what a press does; the press is the button's alone, so the record under it takes no click.
window.paperworkLevelButton = (make, name, open) => {
  "use strict";
  const said = `Open ${name}`, button = make("button", { class: "open", type: "button", "aria-label": said, title: said });
  button.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>';
  button.addEventListener("click", event => { event.stopPropagation(); open(); });
  return button;
};
