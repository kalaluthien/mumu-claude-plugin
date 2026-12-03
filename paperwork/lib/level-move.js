// The staged move from one level to another on any paperwork page: the level left zooms toward the record that opens the level
// entered, or back into the record that opens it, and fades; the level entered then grows out of that record, or settles back from
// it, the record's place framed while the move runs; under reduced motion both levels only fade. A page calls `paperworkMove(options)`
// once its `#stage` exists:
//   face(id)    the element that draws a record on the stage, or null
//   label(id)   a record's name
//   settled()   what the page does once a move has ended, such as raising the card it held back
// It returns move(from, to, doors, paint): PAINT() draws TO, the level entered, on the stage; FROM is the level drawn until now, or
// null at first; DOORS is { down, up }, the record of the level left that opens the level entered and the record of the level entered that
// opens the level left, either null. It returns how long the level entered waits before it arrives, in ms. While a move runs, the
// body's `data-busy` is set.
window.paperworkMove = options => {
  "use strict";
  const $ = id => document.getElementById(id);
  const LEAVE = "cubic-bezier(.4, 0, .6, 1)", ARRIVE = "cubic-bezier(.3, .6, .2, 1)", MOVE = { leave: 280, wait: 220, arrive: 680 }; // the level left is gone before the level entered shows
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let leftLevel = null; // the level a move is leaving
  const origin = element => { // where the element's untransformed corner sits in the window, which its transform moves from
    const parent = element.offsetParent, rect = parent ? parent.getBoundingClientRect() : { left: 0, top: 0 };
    return parent ? { x: rect.left + parent.clientLeft - parent.scrollLeft + element.offsetLeft, y: rect.top + parent.clientTop - parent.scrollTop + element.offsetTop } : { x: 0, y: 0 };
  };
  const placed = element => { const rect = element.getBoundingClientRect(); return { x: rect.left, y: rect.top, scale: rect.width / element.offsetWidth || 1, w: element.offsetWidth, h: element.offsetHeight }; };
  const lies = id => { const element = id && options.face(id); return element ? element.getBoundingClientRect() : null; };
  const whole = spot => ({ left: spot.x, top: spot.y, width: spot.w * spot.scale, height: spot.h * spot.scale });
  const at = (spot, base) => `translate(${spot.x - base.x}px, ${spot.y - base.y}px) scale(${spot.scale})`;
  const within = (spot, rect, base) => { // a level drawn inside the record that opens it
    const scale = Math.min(rect.width / spot.w, rect.height / spot.h);
    return at({ x: rect.left + rect.width / 2 - spot.w * scale / 2, y: rect.top + rect.height / 2 - spot.h * scale / 2, scale }, base);
  };
  const about = (spot, rect, by, base) => { // a level zoomed about that record
    const x = rect.left + rect.width / 2, y = rect.top + rect.height / 2;
    return at({ x: x + (spot.x - x) * by, y: y + (spot.y - y) * by, scale: spot.scale * by }, base);
  };
  const drawn = element => { const style = getComputedStyle(element); return { transform: style.transform === "none" ? "" : style.transform, opacity: +style.opacity }; };
  function outline(source, ends, named, timing, quiet) { // the record the level entered grows from, or shrinks back into, framed while the move runs, its name shown where the frame ends on it
    const frame = rect => ({ left: rect.left + "px", top: rect.top + "px", width: rect.width + "px", height: rect.height + "px" });
    const mark = document.createElement("div");
    mark.id = "origin";
    mark.dataset.for = source;
    if (named) { const name = document.createElement("span"); name.textContent = options.label(source); mark.append(name); }
    document.body.append(mark);
    mark.animate(quiet ? [frame(ends[1]), frame(ends[1])] : ends.map(frame), quiet ? { duration: 1, fill: "both" } : { ...timing, fill: "both" });
    mark.animate([{ opacity: 1 }, { opacity: 1, offset: .8 }, { opacity: 0 }], { duration: quiet ? 600 : MOVE.wait + MOVE.arrive + 200, fill: "both" }).finished.then(() => mark.remove(), () => mark.remove());
  }
  return function move(from, to, doors, paint) {
    const stage = $("stage"), idle = () => { document.body.dataset.busy = ""; options.settled(); };
    const { down, up } = doors, quiet = still();
    const fading = document.querySelector(".leaving"), seen = fading && drawn(fading).opacity > drawn(stage).opacity ? fading : stage, held = drawn(seen); // a move turned back mid-way goes on from the level still seen
    const back = seen === fading && leftLevel === to, base = seen === stage ? origin(stage) : { x: 0, y: 0 };
    const leaving = from === null || back ? null : { spot: placed(seen), transform: `translate(${base.x}px, ${base.y}px) ${held.transform}`, copy: seen === stage ? stage.cloneNode(true) : seen.firstChild.cloneNode(true) };
    const entered = lies(down), was = back && placed(stage);
    if (seen === stage) leftLevel = from;
    for (const left of document.querySelectorAll(".leaving, #origin")) left.remove();
    for (const one of stage.getAnimations()) one.cancel();
    paint();
    document.body.dataset.busy = "";
    if (from === null) return 0;
    const after = placed(stage), home = origin(stage), left = lies(up), middle = { left: innerWidth / 2, top: innerHeight / 2, width: 0, height: 0 }, source = down || up;
    if (leaving) {
      const shell = document.createElement("div"), copy = leaving.copy, before = leaving.spot, corner = { x: 0, y: 0 };
      copy.removeAttribute("id");
      copy.querySelectorAll("[id]").forEach(part => part.removeAttribute("id"));
      copy.style.position = "absolute"; copy.style.left = copy.style.top = "0px"; copy.style.margin = "0"; copy.style.transform = "none";
      shell.className = "leaving";
      shell.style.width = before.w + "px"; shell.style.height = before.h + "px";
      shell.append(copy);
      stage.after(shell);
      shell.animate(quiet ? [{ opacity: held.opacity }, { opacity: 0 }] : [{ transform: leaving.transform, opacity: held.opacity }, { transform: entered ? about(before, entered, 2.4, corner) : left ? within(before, left, corner) : about(before, middle, 1.04, corner), opacity: 0 }],
        { duration: quiet ? 180 : MOVE.leave, easing: quiet ? "ease-out" : LEAVE, fill: "forwards" }).finished.then(() => shell.remove(), () => shell.remove());
      stage.animate(quiet ? [{ opacity: 0 }, { opacity: 1 }] : [{ transform: entered ? within(after, entered, home) : left ? about(after, left, 2.4, home) : about(after, middle, .96, home), opacity: 0 }, { transform: at(after, home), opacity: 1 }],
        { duration: quiet ? 240 : MOVE.arrive, delay: quiet ? 0 : MOVE.wait, easing: quiet ? "ease-out" : ARRIVE, fill: "backwards" }).finished.then(idle, () => {});
      if (source) outline(source, entered ? [entered, whole(after)] : [whole(before), left], !!entered, entered ? { duration: MOVE.arrive, delay: MOVE.wait, easing: ARRIVE } : { duration: MOVE.leave, easing: LEAVE }, quiet);
    } else if (back) {
      if (source && lies(source)) outline(source, [whole(was), lies(source)], false, { duration: MOVE.arrive, easing: ARRIVE }, quiet);
      stage.animate(quiet ? [{ opacity: held.opacity }, { opacity: 1 }] : [{ transform: `translate(${-home.x}px, ${-home.y}px) ${held.transform}`, opacity: held.opacity }, { transform: at(after, home), opacity: 1 }], { duration: quiet ? 240 : MOVE.arrive, easing: quiet ? "ease-out" : ARRIVE })
        .finished.then(idle, () => {});
    }
    document.body.dataset.busy = leaving || back ? "1" : "";
    return leaving && !quiet ? MOVE.wait + 40 : 0;
  };
};
