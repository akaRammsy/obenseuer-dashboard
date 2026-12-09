Obenseuer dashboard - rebuild after a game update (game folder is only read)
venv_unity: a Python venv with UnityPy + TypeTreeGeneratorAPI
GAME = <your Steam library>\steamapps\common\Obenseuer\Obenseuer_Data
1. copy GAME\StreamingAssets\{Items,Recipes,CharactersRent,Characters,StorageSpawnCategory,Wearables}.json and LevelNames\LevelNames.bytes to ..\gamedata
2. venv_unity\Scripts\python -I traders.py GAME extracted\traders.json full
3. venv_unity\Scripts\python -I dump.py GAME resources.assets,sharedassets0.assets TenementUpgrade,GrowItem,Furniture,TaskItemBlueprint extracted\res.json
4. venv_unity\Scripts\python -I dump.py GAME level10 ItemDatabase,RecipeDatabase,CharacterRentDatabase,InvoiceController,FakeInvoiceReceiver,Crime,ShopController,VendingMachine extracted\level10.json
   venv_unity\Scripts\python -I dump.py GAME level13,level14,level107,level118 MarketShop,VendingMachine extracted\markets.json
5. venv_unity\Scripts\python -I icons.py GAME ..\gamedata\Items.json ..\icons
5b. venv_unity\Scripts\python -I grow_data.py GAME extracted\grow.json   (harvest per plant)  ;  venv_unity\Scripts\python -I market_stock.py GAME extracted\market_stock.json   (O-Market stock)
6. python -I build_data2.py ..\gamedata <dir containing gd\ = a copy of extracted\> data2.json ; python -I assemble.py   (game files only; no wiki data)
6b. Where each recipe is learned: venv_unity\Scripts\python -I recipe_sources.py GAME extracted\recipe_sources.json ; then python -I build_learn.py (adds "learn" to data2.json; run it again after every build_data2.py)
6c. Fail chance, machines and where to get them: venv_unity\Scripts\python -I machines.py GAME extracted\machines.json ; venv_unity\Scripts\python -I machine_sources.py GAME extracted\machine_sources.json (scans every scene, ~5 min) ; then python -I build_skill.py (run it again after every build_data2.py)
6d. Feature tabs (Skills, Survival; money/home/quests/maplayers/version later): the extraction scripts feat_*.py write extracted\feat_*.json (venv_unity\Scripts\python -I feat_skills.py etc., see each script); then python -I build_features.py adds the compact "feat" object to data2.json (run it again after every build_data2.py), then python -I assemble.py.

6e. Quests, map layers, version: feat_quests.py, feat_maplayers.py and feat_version.py write extractedeat_{quests,maplayers,version,diff}.json; build_features.py compacts them into data2.json "feat" (quests incl. achievements and NPCs, maplayers, version). The Quests, Map (general map with layers) and About (version, data changes, changelog) tabs read them. The game version shown on every page comes from feat.version (build scripts replace the literal 0.5.19 in the page text with it). To compare versions: feat_version.py --snapshot after each update, then feat_version.py --diff OLD NEW.
6e2. Small features (radiation sources, storage types, animal breeding constant): venv_unity\Scripts\python -I feat_small.py writes extractedeat_small.json (reads StoragePrefabs.json and a few level files); build_features.py adds it as feat.small; the doctor list for all clinics is feat.survival.smv.docs.
6f. CHANGELOG: add an entry to changelog.json on every rebuild: {"version", "date", "game", "en": [...]} newest first (uk/fi arrays are optional; the page shows the current language's array, else en). build_features.py copies the file into data2.json (D.changelog).

6g. Economy (feat_ask_econ.py, ~5 min, scans scenes) writes extractedeat_ask_econ.json; build_features.py compacts it into feat.ask_econ (item sources, traders restock, planters, containers, distilling, dishwasher). The Resources, Traders and Money tabs read it.

7. Ukrainian page: python -I build_uk.py   (re-extracts text positions itself; names from names_uk.json, UI text from uk_strings.json + uk_extra*.py)
8a. One single-file page with ALL languages, icons and maps as WebP (~6.5 MB, fits a Discord upload): venv_unity\Scripts\python -I make_standalone.py -> ..\standalone\obenseuer-dashboard-standalone.html
8. Zip with everything (also written unpacked to ..\Obenseuer-dovidnyk\) (both languages, icons, maps, map library, tools): python -I make_zip.py
After a game update: redo steps 1-8; new items/recipes appear in English on the Ukrainian page until names_uk.json / uk_strings.json get their translations.

9. Finnish page (game's own Finnish only; untranslated text stays English):
   venv_unity python -I export_lang.py <...\Obenseuer_Data\StreamingAssets\aa\StandaloneWindows64> extracted\strings_fi.json "localization-string-tables-finnish(fi)_assets_all.bundle"
   (same for english(en) -> extracted\strings_en.json), then: python -I build_fi.py   -- run before step 8.
10. Maps: venv_unity\Scripts\python -I game_maps.py GAME <tmp dir>, then save town.png and mines_drawings.png as JPG
    (quality 88) to ..\maps\town.jpg and ..\maps\mines.jpg. Same extents as before; marker positions are unchanged.

11. Fonts: venv_unity\Scripts\python -I game_fonts.py GAME writes Noto Sans Bold (SIL OFL, licence in the font metadata) to ..\fonts. Headings use system typewriter fonts.
6h. World features (feat_ask_world.py writes extracted\feat_ask_world.json: mood, npcs, recipe_rules, timed, sauna, safe_codes, prison, tenement_gates, golden_ore); build_features.py compacts it into feat.ask_world (build_world). Page: Survival (mood, sauna), Map layers People / Ore deposits / Safe and door codes (spoilers, off by default, codes hidden until revealed; list under the map), Quests and Tenement person -> map links, Hours (timed places), Crime (Jail), Tenement (contractor gates), recipe panel box "Why can't I make this?" and the Skills explainer. Text marked "derived" in the json is shown as est.

12. Install-as-app files (manifest, offline cache, app icons): venv_unity\Scripts\python -I make_pwa.py   (after every build; the cache name changes when a page changes)

TESTS (required before every publish)
  node tests/run.mjs           all tests, then every positive control; needs Node 22+ and an installed Chrome or Edge, nothing else
  node tests/run.mjs --quick   tests only;  --only name1,name2  selected tests
  Prints only red and skipped results and a summary; full log in tests/out/log.txt, screenshots (1920/1366/375 px) in tests/out/shots/.
Rules:
  - Every feature or fix comes with its test in the same commit.
  - Positive control: each test breaks its feature once on purpose (t.brk) and must then turn red; a control that stays green fails the run.
  - Skipped is not passed: a skipped test is reported with its reason and counts as not run.
  - A red test or a green control blocks the publish.
  - UI check per release: first the measured tests (page width, fixed elements covering content, contrast), then a read-only review of the screenshots.
  - Every bug gets a number, a test before the fix, and a line in the review checklist.
  - Changelog lines are checked against the code before publishing: running, set up, or planned.

13. Link preview picture: python make_og.py (headless Chrome screenshot + title band -> obenseuer/pwa/og.png). Rerun when the look changes.
    make_pwa.py also writes the preview tags (og:*), the favicons and the start page (obenseuer/site/index.html -> repo index.html).
