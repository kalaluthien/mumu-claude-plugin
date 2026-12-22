// The pointer on the records of any paperwork page: a record the pointer rests on is hovered once it has stayed a moment, and what is
// unrelated to the record the reader follows is dimmed; a click keeps a record in the address, a second click on it lets it go, a click
// on no record lets the kept one go, and a double-click on a record that opens a level opens it. A page calls
// `paperworkPointer(options)` once its `#stage`, `#diagram` and `#card` exist:
//   view, go        the view and its move, as paperworkView returns them
//   hit(element)    the record an element draws, or null
//   opens(id)       the level a record opens, or null
//   mark()          draw the marks and the card again, since the hovered record changed
//   card            the record card, whose hide() it calls
// It returns hovered(), drop(), which forgets the hovered record, hide(), which hides the card, park(event), which holds back the card
// of the record under a pointer that has not moved since EVENT, or since its last move with none, and
// tint(lit, kept, spared, dimming), which marks LIT records on, KEPT pinned and, while DIMMING, every other record SPARED does not keep
// dimmed.
window.paperworkPointer = options => {
  "use strict";
  const $ = id => document.getElementById(id);
  const RECORDS = "[data-id], [data-edge], [data-for]:not(.claims)"; // what draws a record; a claim's badges follow their record
  const REST = 140, NEXT = 60, LEAVE = 220, NEARING = 420; // a first card waits for the pointer to rest; one more follows sooner; a pointer on its way to the card holds it
  let rest = null, leave = null, hovered = null, apart = Infinity, nearing = false, parked = null, pointer = null;
  function approach(event) { // a pointer that closes on the open card is on its way there, so what it crosses waits
    const box = $("card");
    if (!box.classList.contains("show")) { apart = Infinity; nearing = false; return; }
    const spot = box.getBoundingClientRect();
    const far = Math.hypot(Math.max(spot.left - event.clientX, 0, event.clientX - spot.right), Math.max(spot.top - event.clientY, 0, event.clientY - spot.bottom));
    if (far !== apart) nearing = far < apart; // one move reaches here more than once
    apart = far;
  }
  const halt = () => { clearTimeout(rest); clearTimeout(leave); };
  function enter(id) {
    halt();
    if (hovered === id) return;
    const rested = () => { // no card rises over a level still on its way
      if (document.body.dataset.busy) rest = setTimeout(rested, 80);
      else { hovered = id; options.mark(); }
    };
    rest = setTimeout(rested, hovered ? (nearing ? NEARING : NEXT) : REST);
  }
  function exit() {
    halt();
    leave = setTimeout(() => { hovered = null; options.mark(); }, nearing ? NEARING : LEAVE);
  }
  function hide() {
    halt();
    const box = $("card"), spot = box.getBoundingClientRect();
    if (pointer && box.classList.contains("show") && pointer[0] >= spot.left && pointer[0] <= spot.right && pointer[1] >= spot.top && pointer[1] <= spot.bottom) parked = pointer; // what the card uncovers is not what the pointer came to
    options.card.hide();
  }
  function tint(lit, kept, spared = () => false, dimming = lit.size > 0) {
    for (const element of $("stage").querySelectorAll(RECORDS)) {
      const id = element.dataset.id || element.dataset.edge || element.dataset.for;
      element.classList.toggle("on", lit.has(id));
      element.classList.toggle("pinned", !!kept && id === kept);
      element.classList.toggle("dim", dimming && !lit.has(id) && !spared(id));
    }
  }
  const stage = $("stage"), { view, go } = options;
  addEventListener("pointermove", event => { pointer = [event.clientX, event.clientY]; if (parked && Math.hypot(event.clientX - parked[0], event.clientY - parked[1]) > 2) parked = null; approach(event); });
  stage.addEventListener("pointerover", event => { if (parked) return; const id = options.hit(event.target); approach(event); if (id) enter(id); }); // the card a chip opened moved off a pointer that has not moved
  stage.addEventListener("pointerout", event => { approach(event); if (options.hit(event.target)) exit(); });
  stage.addEventListener("click", event => { const id = options.hit(event.target); if (id && event.detail < 2) go({ at: view.at === id ? null : id }); }); // a double click's second click would undo its first
  stage.addEventListener("dblclick", event => { const id = options.hit(event.target), opens = id && options.opens(id); if (opens) go({ level: opens, at: null }, true); }); // in place of the view its first click added
  $("diagram").addEventListener("click", event => { if (!event.target.closest("[data-id], [data-edge], [data-for], button")) go({ at: null }); });
  $("card").addEventListener("pointerenter", halt);
  $("card").addEventListener("pointerleave", () => { if (hovered) exit(); });
  return { hovered: () => hovered, drop: () => { halt(); hovered = null; }, hide, park: event => { parked = event ? [event.clientX, event.clientY] : pointer; }, tint };
};
