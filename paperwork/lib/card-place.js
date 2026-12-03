// Where a record's card rests on any paperwork page: the spot nearest the record that covers no part of the drawing in sight (a node,
// an edge's label, a task's bar, a milestone's name, a fragment's kind, an area's header) and no bar of the frame, tried on each side of
// the record first, then, with none clear there, anywhere in the window, then flush with each part; with no such spot, the one that covers least. A page calls
// `paperworkPlace(options)`:
//   face(id)    the element that draws a record in the window, or null for one drawn nowhere
//   avoid(id)   rects in the window the card keeps off where it can, such as the lines of what ties to the record; optional
// It returns place(id, w, h): { left, top, cost, tied }, `tied` the area it still covers of the parts, which the card's own paging
// reads to shed rows until it covers none.
window.paperworkPlace = options => {
  "use strict";
  const PARTS = "#stage :is(.node, .label, .edge-label, .edge-codes, .work-pill, .step-number, .task, .milestone-label, .fragment-kind, .area > header), .bar";
  const GAP = 12, MARGIN = 8, CLEAR = 2, OWN = 20; // the card's gap from its record, from the window's edge and from each part; how much more covering its own record weighs
  const shown = element => element.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const inside = rect => rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.bottom > 0 && rect.left < innerWidth && rect.top < innerHeight;
  const grown = (rect, by) => ({ left: rect.left - by, top: rect.top - by, right: rect.right + by, bottom: rect.bottom + by });
  return (id, w, h) => {
    const element = id ? options.face(id) : null, anchor = element ? element.getBoundingClientRect() : { left: innerWidth / 2, right: innerWidth / 2, top: 68, bottom: 68, width: 0, height: 0 };
    const parts = [...document.querySelectorAll(PARTS)].filter(shown).map(one => one.getBoundingClientRect()).filter(inside).map(rect => grown(rect, CLEAR));
    if (element && inside(anchor)) parts.push({ ...grown(anchor, CLEAR), weight: OWN }); // a card with no clear spot still leaves its own record, and the pointer on it, in sight
    const soft = options.avoid ? options.avoid(id) : [];
    const covers = (list, x, y) => list.reduce((sum, rect) => sum + (rect.weight || 1) * Math.max(0, Math.min(x + w, rect.right) - Math.max(x, rect.left)) * Math.max(0, Math.min(y + h, rect.bottom) - Math.max(y, rect.top)), 0);
    let best = null;
    const weigh = (x, y) => {
      const left = Math.min(Math.max(MARGIN, x), innerWidth - w - MARGIN), top = Math.min(Math.max(MARGIN, y), innerHeight - h - MARGIN);
      const far = Math.hypot(Math.max(anchor.left - left - w, left - anchor.right, 0), Math.max(anchor.top - top - h, top - anchor.bottom, 0));
      const tied = covers(parts, left, top), cost = covers(soft, left, top) + 20 * far + far * far / 4; // a spot twice as far costs four times as much
      if (!best || tied < best.tied || tied === best.tied && cost < best.cost) best = { left, top, cost, tied };
    };
    for (let k = 0; k <= 8; k++) {
      for (const x of [anchor.right + GAP, anchor.left - GAP - w]) weigh(x, anchor.top - h + (h + anchor.height) * k / 8);
      for (const y of [anchor.bottom + GAP, anchor.top - GAP - h]) weigh(anchor.left - w + (w + anchor.width) * k / 8, y);
    }
    if (best.tied) for (let x = MARGIN; x <= innerWidth - w - MARGIN; x += 24) for (let y = MARGIN; y <= innerHeight - h - MARGIN; y += 24) weigh(x, y); // a clear spot beside the record is nearer than any the window's grid holds
    if (best.tied) { // a gap the grid steps over may still hold the card clear, so the spots flush with each part are tried
      const xs = [MARGIN, innerWidth - w - MARGIN, ...parts.flatMap(rect => [rect.right, rect.left - w])], ys = [MARGIN, innerHeight - h - MARGIN, ...parts.flatMap(rect => [rect.bottom, rect.top - h])];
      for (const x of xs) for (const y of ys) weigh(x, y);
    }
    const rough = best;
    for (let x = -24; x <= 24; x += 6) for (let y = -24; y <= 24; y += 6) weigh(rough.left + x, rough.top + y); // the spots between those tried
    return best;
  };
};
