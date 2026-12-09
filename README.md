# Lifeforge V3.4

A free life counter for Commander, built as an installable Progressive Web App (PWA). No ads, accounts, subscriptions or paid content. Everything a player saves stays on their own device.

V3 builds on V2 and keeps its look, transaction engine, undo/redo, multi-touch handling, counters and game recovery. It adds:

- **Commander search** through the Scryfall API. Searches filter to cards that can be your commander, and the second slot searches partners, Friends forever, Doctor's companions or Backgrounds to match the first commander.
- **Choice of printing and artwork.** Each printing shows its set and artist. Double-faced cards let you choose which face's art to show.
- **Battlefield art** using Scryfall's `art_crop` image. A separate dark layer sits over the art so totals stay readable; the artwork itself is never filtered, recolored or distorted. Players can adjust position and zoom (both are display settings only), and partner commanders get split art.
- **Artist credit and © WotC** on every panel that shows art, plus a full card view (Scryfall's `normal` image) with a link to the card on Scryfall.
- **Accent color suggested** from the commander's color identity.
- **Saved decks.** Each deck stores its commanders, printing IDs, art framing, player name, deck name, color and partner, plus its own action shortcuts. Decks can be created, renamed, duplicated, deleted and loaded into any seat.
- **Uploading your own image** still works as a fallback.
- **Works as a PWA:** manifest, service worker, icons, and offline play.

## V3.5: backgrounds fit the panel instead of zooming in

Scryfall's art crop is wide (about 1.37:1), but most seats are tall when the phone is upright, so filling the panel zoomed in until only a strip of the art showed.

- **Background: Auto / Whole card / Art only** for each seat, saved with decks.
  - Auto shows the **whole card**, uncropped and centred, on tall panels, and the **art crop** on wide ones (side seats, landscape, short panels).
  - Auto re-checks when the phone rotates.
- **Partner commanders get the best arrangement automatically:** side by side or stacked, as whole cards or art, whichever best matches the panel's shape. For example, stacked cards on tall 4-player seats and stacked art on wide 2-player seats.
- **Whole cards are never zoomed or filtered,** so the artist and copyright line on the card always stays visible. Framing and zoom apply only to the art crop.

## V3.4.1: recap fixes from QA

- **No winner is picked for you while several players are alive.** End game & recap only preselects when exactly one player is left. Otherwise the table picks the winner, or chooses **No winner** for a draw or an unfinished game. That's saved as a game with no winner and doesn't count toward anyone's wins. Share, Save and Finish stay disabled until a result is chosen.
- **The last-one-standing Recap button stays on the table** for as long as exactly one player is alive. It disappears if an undo revives someone, and when the game is saved or reset.
- **Every line on the recap chart can be told apart:** each seat has its own line style, the legend shows those styles, and each line is named at its end, so seats with the same accent are still easy to tell apart.
- **Award text wraps instead of being cut off,** and an award that wouldn't fit is left out rather than truncated. "Biggest hit" is now **Biggest swing**.
- **The recap art uses the seat's zoom and framing,** so special-frame printings don't put card text on the card.

## V3.4: end of game, tax, table tokens, dice

- **End game & recap** (top of the Game tab). When only one player is left standing, Lifeforge offers it automatically.
  - Pick the winner and Lifeforge draws a 1080×1350 recap card. It shows the winner's commander art with artist credit and © WotC, the date, duration, player count, final life, a life chart of every player on one timeline, and awards worked out only from recorded actions: biggest hit, most life taken, top commander, against all odds and the vampire.
  - **Share image** uses the phone's share sheet where supported, **Save image** downloads a PNG, and long-pressing the image also saves it.
  - **Save to history & start a new game** records the game in **Past games**, which shows a win count for each player.
- **Commander tax:** in Cmdr mode, your own commander tiles count casts and show the tax (+2, +4, …), separately for partners. It resets each game.
- **Monarch and Initiative:** assign them in Game → Table, and a crown or torch badge shows on that seat. Both reset each game.
- **Flip a coin, roll a d6 or roll a d20** from the Game tab.

## V3.3: pinned favorites

- **Pin any shortcut to a seat** with the ★ next to it in Action → Shortcuts. The seat then shows a ★ beside its name, or in its button column on compact side seats.
- **Tap the ★ for a one-screen action:** the action's name, an amount you can adjust, a target picker (when the shortcut targets chosen players), the preview, and one big Apply button. That's 2 taps instead of about 5, and undo is still one tap.
- **Pins are saved with the seat and its saved deck.**

## V3.2: second QA round

- **Every seat keeps its setup when you change the player count.** All six seat profiles (name, deck, commanders, art, framing) are kept in a seat bank. The player count only decides how many seats are active, so going from 6 to 2 and back restores seats 3–6 exactly. The bank also survives a reload.
- **Second commanders are checked against the pairing rules:** Partner, "Partner with [name]", Partner variants, Friends forever, Choose a Background, and Doctor's companion with a Time Lord Doctor.
  - The picker says why a pair is legal, or why it isn't.
  - "Partner with" searches only the named partner.
  - An illegal pair needs an explicit "Use anyway (casual pair)", and the seat is then labelled as a casual pair.
- **Seats can choose their own image or commander art.** Uploading an image switches the panel to it. Seats with both get a "Panel shows: Commander art / My own image" switch, and the choice is saved with the deck.

## V3.1: fixes from hands-on QA

- **Commander damage sources are always identifiable.** Each source tile shows the commander, the player and a seat-number badge, and history and threat warnings name both commander and player. Damage is tracked by seat and commander slot, so two seats running the same partner deck never get mixed up, including through undo and redo.
- **The damage picker fits every seat.** Tiles start at the top and scroll inside the panel instead of being cut off. On wide screens, 5–6 player tables switch to two facing rows, and rotating the phone re-arranges them automatically.
- **Loading a saved deck keeps the player's name**, plus their accent if they picked one by hand. Using the deck's saved name is a separate, explicit button. Picking a commander no longer overrides an accent the player chose.
- **Special-frame printings** (full-art or showcase frames whose art crop includes card text) are flagged in the printing picker. When chosen, they zoom in and use a darker backdrop. Any seat can turn on **Darker backdrop**.
- **Easier to read and navigate.** The + and − marks are brighter, a first-run hint points to the centre orb, Game puts table setup at the top, and shortcuts sit near the top of Action.

## Files

```
index.html             the whole app (HTML, CSS, JS — no build step)
sw.js                  service worker (offline shell + art cache)
manifest.webmanifest   install metadata
icons/                 192, 512, maskable 512, apple-touch 180
tests/                 Playwright suite + Scryfall stand-in (not needed in production)
```

## Deploy (free)

Any static host works. There's no backend and no API proxy, because Scryfall's API can be called directly from browser JavaScript.

- **Cloudflare Pages:** create a project, choose "Direct upload" and upload this folder (without `tests/`).
- **GitHub Pages:** push the folder to a repo and enable Pages for the branch. The app uses relative paths, so it also works from a sub-path like `/lifeforge/`.
- **Netlify:** drag the folder onto app.netlify.com/drop.

The site has to be served over HTTPS for the service worker and install prompt to work. All three hosts above provide HTTPS automatically.

**On each release,** bump `SHELL_CACHE` in `sw.js` (currently `lifeforge-shell-v3.5.0`) so installed copies pick up the new version.

## How the Scryfall integration follows the rules

Based on https://scryfall.com/docs/api (reviewed December 2026):

| Requirement | What Lifeforge does |
|---|---|
| 50–100 ms between requests (~10/s) | All API calls go through one queue with at least 120 ms between them |
| Avoid 429 errors | On a 429, it backs off for 1 s, then 2 s, then stops and shows a "Scryfall is busy" message |
| Accept and User-Agent headers | Sends `Accept: application/json`; leaves the browser's own User-Agent alone, as the docs ask for browser JavaScript |
| Cache data for at least 24 h | Search and printing results are cached for 24 h in IndexedDB; chosen card details are stored with the seat or deck |
| No bulk scraping | Only searches the player types, plus the printings of a card they open. Nothing is downloaded in bulk |
| No paywall | The app is entirely free |
| No implied endorsement | Scryfall is credited as the data source, with a note that it doesn't endorse Lifeforge. No Scryfall logo is used |
| Images: don't crop out artist or copyright, distort, blur, recolor or watermark | Full card images are shown unaltered. `art_crop` is scaled uniformly (zoom) and framed; nothing is filtered or stretched |
| `art_crop` needs the artist and copyright shown in the same interface | Each panel shows "Illus. [artist] · © WotC" for the face shown, and the card view shows the full card |
| Image hosts (*.scryfall.io) aren't rate-limited | Art is fetched once, saved as a blob in IndexedDB and in the service worker's art cache (capped at 150 images) |

Searches debounce for 400 ms. A new search cancels the previous one with `AbortController`. Leaving the picker cancels anything still in flight.

**Judgment call:** the dark layer over the art is a separate element on top of the image, not a filter applied to it. That's the usual way to keep text readable over card art, but it does darken how the art appears. If you'd rather avoid it, you can lower the opacity in `.scrim`.

## Legal

- The Game tab includes the Wizards of the Coast Fan Content Policy notice word for word, plus a statement that the app is free.
- Card names, images and artwork are ™ and © Wizards of the Coast. Each artist is credited wherever their art appears.
- Cached art stays on the player's own device and is never re-hosted or served to anyone else.
- Before a public launch, read the Fan Content Policy (https://company.wizards.com/en/legal/fancontentpolicy) and Scryfall's guidelines again, because both can change. This isn't legal advice.

## Offline behavior

- The app shell, fonts and the art you've chosen are cached. Once loaded, the game works with no connection.
- When offline, commander search shows a "you're offline" message, still returns searches made earlier from cache, and never interrupts a game.
- If an image fails (missing, blocked or offline and not cached), the panel falls back to the plain glowing style.

## Tests

`tests/run_tests.py` uses Playwright and a local stand-in for Scryfall that returns the documented response format (`tests/mock_scryfall.py`). Install Playwright with `pip install playwright` and `playwright install chromium`, then run:

```
cd tests && python3 run_tests.py
```

The last run passed 106 of 106 checks, including V3.5 (whole card on tall panels, Art only override, automatic partner arrangement), the V3.4.1 regressions (no forced winner, No winner saves as a draw, the persistent Recap bar through undo and redo, wrapped awards staying above the footer), V3.4 (tax counting, Monarch and Initiative badges, dice, last-one-standing prompt, 1080×1350 recap card, image download, winner change, saving to history and win counts), the V3.3 pinned favorites (2-tap apply, 1-tap undo, the ★ not covering + or − on compact seats), the V3.2 regressions (seat bank across player counts and reload, illegal pair warning and casual override, legal-pair reasons, Partner-with search, own-image vs commander-art switch carried by decks), and regressions for every QA finding: the same partner deck on two seats, the side-seat damage picker at 1363×936, 390×844 and 844×390, deck loading keeping name and accent, special-frame flags, and the landscape layouts. See `tests/results.json` for the list, and `tests/shots/` for screenshots of every layout.

**Not yet tested against the live Scryfall API.** The build environment had no route to scryfall.com, so every test used the stand-in. Before release, deploy to a test URL and try this on a real phone:

1. Search "atraxa" and switch between printings.
2. Pick Kraum and Tymna as partners.
3. Pick Wilson and a Background.
4. Pick Esika and flip to its other face.
5. Turn on airplane mode, reload, and play a few turns.
