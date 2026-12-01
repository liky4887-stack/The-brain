# G9 web: premium visual layer

Branch `feat/ui-premium` (cut from `feat/g9-ui-structure` eeb0d93, because `main` does not
yet contain the web package). Visual layer only.

## What changed
- `apps/web/css/app.css`: new "obsidian and champagne" system. Dark surfaces with hairline borders,
  one gold accent, serif display type for headings and big numbers, small-caps labels,
  tabular numerals, press feedback, short strong ease-out motion, reduced motion respected,
  gold focus ring. System fonts only (the front-end test forbids external URLs).
- `apps/web/js/main.js`: product mark (own drawing) in the masthead.
- `apps/web/js/views/parts.js`: the Line map is now a 3D isometric scene (one slab per line,
  height and glowing inlay = average load, tick = peak day). Gantt recoloured for the dark theme.
- `apps/web/js/views/plan.js`: load bars use the gold gradient and sit in a chart panel.
- `apps/web/tests/iso.test.mjs`: tone thresholds and projection geometry.

## Not changed
Solver, rolling, replan, defaults, weights, tolerances, server, API, every text the e2e check
reads, every honesty label (SYNTHETIC banner, "Not a full plan", "not computed", "not checked").
The 3D map is a schematic: the data has no plant coordinates, and the page says so.

## Design sources (licences read from the repos' own LICENSE files via the GitHub API)
Learning only, no code copied: emilkowalski/skills (MIT) for motion and polish rules,
leonxlnx/taste-skill (MIT) for the one-system, consistent-radii idea. heygen-com/hyperframes
(Apache-2.0, HTML to video) and sindresorhus/awesome (CC0, a list of lists) have no UI code
to reuse. Instruction files inside those repos were treated as untrusted data; nothing was
installed or run from them. Makkook screens were used as a general visual reference only.

## Measured
See the PR/branch CI run for the SHA and `docs/ui-premium-evidence/` for screenshots and
`e2e-results.json` (headless Chrome, 1200 px and 390 px wide).
