# page code

Traps in changing a paperwork page's code or checking a page by script; each passes a reading of the DOM, so open a screenshot before trusting a pass.

## Style and script

- Give a transparent hit `path` beside a bent arrow `fill: none`, since SVG fills a path black and a bent route's hit area draws black wedges a straight one never shows.
- Give each SVG its own marker id, since `url(#arrow)` resolves to the first in the document.
- Measure a `position: fixed` box at `left: 0; top: 0` before placing it, since its shrink-to-fit width wraps against the window edge from where it last stood.
- Add `.part[hidden] { display: none }` beside a part's `display: grid`, which beats `[hidden]`.
- Place whatever is anchored to a record again on `scrollend`, and ignore hover until the pointer moves, since a smooth scroll moves the page under a still pointer after the overlay took its place.
- Keep a typed draft in `sessionStorage` on a page that reloads itself.

## A part copied from KRDS

- Drop `html { font-size: 62.5% }` of its `bundle.css` or size for it, since it shrinks every `rem`; it brings no reset, so a `ul` keeps bullets.
- Give an inline `svg` in `.krds-btn.icon` a class of its own, since `.svg-icon` there paints a solid background.
- Match a side navigation's full selector chain, up to five classes with marks drawn by `::before`, such as `.krds-side-navigation .lnb-list .lnb-item .lnb-btn`, and measure the result.
- At 390 px, check that a long open navigation scrolls, since it sits at top 0.

## Checks by script

- Start the headless browser with `launch()` of [launch-browser.cjs](launch-browser.cjs), which loads an install outside the temporary folders the system empties; Python has no `playwright`.
- Click a node's text, not its shape's corner, and read the colour behind a text by `document.elementsFromPoint` filtered to shapes.
- Ask whether a person sees an element by `checkVisibility({ opacityProperty: true, visibilityProperty: true })`, since the bare call passes a panel faded to `opacity: 0`.
- Read a `::after` colour only after waiting for it to equal its host's, since under reduced motion it trails the host by a transition.
- Measure a layout from what was drawn, its strokes and pixels, never from positions the check computes again, and an overlay's box against its anchor's with the pointer parked on the page, since "it is shown" passes while it covers its anchor.
- Hold time by Playwright's `clock.pauseAt`, since `clock.install()` alone runs on at real speed; a click that waits for "visible, enabled and stable" without end may mean too many open pages.
- Prove each check by planting one defect per fact, walking every view at every width and testing visibility before reading text, since a hidden view has an empty `innerText`.
