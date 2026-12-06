# Obenseuer dashboard

A fan-made, offline web dashboard for the game **Obenseuer** (version 0.5.19), in English, Ukrainian and Finnish:

- every crafting recipe, costed down to raw resources, with profit per batch and per game hour;
- tenement renovations with materials and unlock order;
- where to buy, gather or make each resource, traders, animal farming and crime consequences;
- maps of the town and the mines.

All data is read from the game's own files. No server, no tracking: settings are kept only in your browser's local storage.

**Open it:** `index.html` (English), `obenseuer-dashboard-uk.html` (Українська), `obenseuer-dashboard-fi.html` (Suomi).

## Rebuilding after a game update
The scripts in `tools/` read an installed copy of the game (read-only) with UnityPy and rebuild the pages. See `tools/README.txt`. Raw game extracts are not part of this repository.

## Credits and licences
- **Obenseuer**, its game data, item icons, map images and text belong to **Loiste Interactive**. This is an unofficial fan project, not affiliated with or endorsed by Loiste Interactive. If you are the rights holder and want something removed, please open an issue.
- Marker positions: map.fistshake.net and obenseuer.stalburg.net.
- Map library: OpenLayers, BSD 2-Clause (`licenses/OpenLayers-LICENSE.txt`).
- Font: Noto Sans, SIL Open Font License 1.1 (`licenses/OFL-NotoSans.txt`).
- Code and text written for this project: MIT (`LICENSE`).
