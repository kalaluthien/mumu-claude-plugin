// The keys every paperwork page answers alike: `[` and `]` go back and forward through the views, Enter on a focused record keeps it
// in the address or, on the kept record that opens a level, opens that level, and Escape lets the kept record go from the address. A
// page calls `paperworkKeys(options)` once:
//   view, go       the view and its move, as paperworkView returns them
//   hit(element)   the record an element draws, or null
//   opens(id)      the level a record opens, or null
//   escape()       what Escape does when no record is kept
//   steps()        the shown level's step ids in order; with one kept, ArrowLeft and ArrowUp keep the step before it, ArrowRight and
//                  ArrowDown the step after it; optional
//   reveal(id)     bring a step the arrows kept into view; given with steps
window.paperworkKeys = options => {
  "use strict";
  const { view, go } = options;
  addEventListener("keydown", event => {
    if (event.metaKey || event.ctrlKey || event.altKey || event.defaultPrevented) return;
    const id = event.key === "Enter" && !event.target.closest("button, input") ? options.hit(event.target) : null; // a button takes its own Enter
    if (id) go(options.opens(id) && view.at === id ? { level: options.opens(id), at: null } : { at: id });
    else if (event.key === "Escape") { if (view.at) go({ at: null }); else if (options.escape) options.escape(); }
    else if (/^Arrow(Left|Up|Right|Down)$/.test(event.key) && view.at && options.steps) {
      const order = options.steps(), here = order.indexOf(view.at), next = order[here + (/Left|Up/.test(event.key) ? -1 : 1)];
      if (here < 0) return; // a kept record that is no step leaves the arrows to the browser
      event.preventDefault(); // the page does not scroll by the arrow as well
      if (next) { go({ at: next }); options.reveal(next); }
    }
    else if (event.key === "[") history.back();
    else if (event.key === "]") history.forward();
  });
};
