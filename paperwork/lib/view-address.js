// The view a paperwork page shows, held in its address as `#level=…&at=…` and the page's own keys after them, one history entry per
// move, so back, forward and a link each lead to a view. A page calls `paperworkView(options)` once:
//   keys                 the address's keys in order, `level` and `at` first
//   fix(state)           STATE made whole: each key's value as the page reads it, or its default
//   written(key, state)  whether the address writes KEY; by default when it holds a value
//   show(view, before)   draw the view; BEFORE is the view drawn until now, or null the first time
// It returns `view`, the state shown, and go(change, replace), which moves to the view CHANGE makes, and start(), which shows the
// address's view.
window.paperworkView = options => {
  "use strict";
  const view = {};
  let before = null;
  const written = options.written || ((key, state) => state[key] !== null && state[key] !== undefined && state[key] !== "");
  const address = state => "#" + options.keys.filter(key => written(key, state)).map(key => `${key}=${encodeURIComponent(state[key])}`).join("&");
  function parse() {
    const state = {};
    for (const part of location.hash.slice(1).split("&")) {
      const [key, value] = part.split("=");
      if (options.keys.includes(key) && value) state[key] = decodeURIComponent(value);
    }
    return options.fix(state);
  }
  function show(state) {
    for (const key of options.keys) view[key] = state[key];
    const drawn = before;
    before = { ...view };
    options.show(view, drawn);
  }
  function go(change, replace) {
    const next = options.fix({ ...view, ...change });
    if (address(next) === address(view)) return;
    history[replace ? "replaceState" : "pushState"](next, "", address(next));
    show(next);
  }
  function start() { // a page drawn again from new data starts over from its address
    const state = parse();
    before = null;
    history.replaceState(state, "", address(state));
    show(state);
  }
  addEventListener("popstate", () => show(parse()));
  return { view, go, start };
};
