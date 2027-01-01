---
name: check-site
description: Run the site with a throwaway database and look at the changed pages. Use it after any change of templates, styles, scripts or texts.
---
# Check the site

1. Use a temporary data folder, never the real `~/.aktivup/`: set `AKTIVUP_DATA` to a new temporary folder and `AKTIVUP_PORT` to a free port.
2. Admin password for the check: `uv run flask --app aktivup set-password` with the same `AKTIVUP_DATA`.
3. Start `uv run aktivup`.
4. Open the changed pages in a browser tool, if there is one. Otherwise request them and read the HTML.
5. Look at each page in `hy`, `ru` and `en`, at 360 px and at 1280 px: nothing overflows, nothing is cut, no raw keys like `adm.title`. Headless Chrome makes `--window-size` at least about 500 px wide: for 360 px set the size through DevTools (`Emulation.setDeviceMetricsOverride`).
6. Booking path: choose a trip, book, open the request page, confirm it in `/admin`, check the free seats.
7. Repeat the changed part without JavaScript.
8. Stop the server and delete the temporary folder and screenshots.
