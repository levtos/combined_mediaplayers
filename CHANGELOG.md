# Changelog

## 1.14.0 (2026-12-23)

- Hat das Original kein Cover, zeigt CMP jetzt das Bild der bereinigten Quelle. Zusammen mit Title Resolver ab 0.7.0 erscheint so bei Netflix auf dem Apple TV ein Poster.
- Ein passendes Bild des Originals hat weiter Vorrang. Danach kommen das Bild der bereinigten Quelle, das App-Symbol und zuletzt kein Cover.
- Lässt sich das Bild des Originals nicht laden, springt ebenfalls die bereinigte Quelle ein.
- Es gibt keine neue Einstellung. Ohne bereinigte Quelle ändert sich nichts.

## 1.13.0 (2026-12-22)

- Neu je Quelle: **Bereinigte Quelle (optional)**. Trägst du beim Apple TV die Apple-TV-Entität aus Title Resolver ab 0.6.2 ein, zeigt CMP im Menü oder nach dem Verlassen einer App keinen alten Titel und kein altes Cover mehr.
- Status, Titel, Serie, Staffel, Folge, App und Dauer kommen dann aus der bereinigten Quelle. Steuerung, Lautstärke und Bild kommen weiter vom Original.
- Gehört das Bild des Originals nicht zur laufenden App, zeigt CMP das letzte passende Cover, sonst das App-Symbol, sonst kein Cover.
- Für alle Quellen prüft CMP das Cover drei Sekunden nach einem Titelwechsel einmal nach. Liefert das Gerät dann ein anderes Bild, ersetzt es das alte, auch im Cache.
- Die Diagnose zeigt je Quelle, ob die bereinigte Quelle genutzt wird und warum ein Bild abgelehnt wurde.
- Bestehende Einrichtungen laufen ohne Änderung weiter.

## 1.12.1 (2026-12-05)

- Apple-TV-Cover mit fehlendem oder generischem MIME-Typ erscheinen in beiden CMP-Ausgaben, wenn die Quellbytes ein vollständig lesbares JPEG, PNG oder WebP enthalten.
- Bei einem Folgenwechsel mit gleicher Bild-URL kann CMP das alte Cover weder aus dem Cache übernehmen noch nachträglich ausliefern.
- Die Diagnose zeigt den nativen Abruf und den HTTP-Fallback getrennt an, einschließlich MIME-Typ und HTTP-Status.

## 1.12.0 (2026-11-11)

- Fall back from validated source cover art to a local app icon, then the existing cover behavior. Keep the dedicated main-cover entity's last good source cover ahead of icons; never persist icons in the real-cover cache.
- Use the shown source's app name for missing/blank titles. Show app-name/icon placeholders for the selected on/idle source only with a nonblank app name, retaining idle state and all resolver/control/rotation results.
- Load slug-named PNGs from www overrides before bundled app_icons, validate through the existing Pillow verify/decode path in the executor, and cache in memory by path/mtime. Missing or invalid icons are harmless; no icon artwork is included.
- Add the default-on show_app_icon_fallback option in the first setup/options step, German/English text, cover_origin/app_icon_slug diagnostics, proxy invalidation and focused regressions. No new dependencies, slot migration or entity identity changes.

## 1.11.2 (2026-11-05)

- Stop awaiting the shared cover cache during image entity setup. Warm it as a background task and load only index metadata on the request path.
- Audit existing image files in the background instead of verifying/decoding the entire disk cache before platform setup and current cover requests can proceed. Keep validation before every cache use and preserve invalid/expired-entry eviction.
- Guard background eviction against replaced metadata and in-progress disk writes; cancel the audit on HA shutdown. Keep source-image authentication, fetch order, last-known-good fallback, resolver/rotation and entity identities unchanged.
- Add focused background-audit/concurrent-fetch regression tests and document the startup behavior. External image-server HTTP failures remain provider failures; no log suppression or new dependencies.

## 1.11.1 (2026-11-05)

- Show episodic titles as Title – Series using the source's explicit series metadata, reordering a known series prefix and avoiding duplicate suffixes. Keep the real series name in media_series_title for the shown source; do not repurpose artist/album or guess unknown title structure.
- Focus an active source two seconds after its media_title changes, then restart its full global/per-source display interval. Unchanged titles and unrelated attribute updates retain deadlines; initial snapshots do not trigger focus. Cancel focus when the source leaves the active rotation.
- Accept decodable pictures with corrupt optional EXIF metadata without repeating Pillow's specific EXIF warning. Scope the warning filter to validation, preserve other warnings, and verify pixel decoding as well as file structure so truncated/corrupt pixels remain rejected.
- Add focused synthetic regressions and update README. Preserve source/control priority, hold behavior, image-fetch fallback, options and entity identities; no dependencies or migration added.

## 1.11.0 (2026-10-26)

- Rotate the combined player's title and artist with its shown cover; read both original source attributes without swapping them. Keep the existing main-source selection, control target and other media metadata routing.
- Make the optional second line plain text for every media type. Format music as Artist – Title (or Title without an artist), and games/videos as Title; retain source order and the middle-dot separator.
- List other sources relative to the currently shown cover. When no other-source line is shown, use that cover source's original album and radio-station filtering.
- Preserve rotation durations, hold behavior, priority selection, validated image fetching, the pure main-cover image entity and entity identities. No new options or migration.
- Update focused source/text-cycle tests, German/English option descriptions and README.

## 1.10.1 (2026-10-26)

- Remove the fixed music-note prefix from music entries in the second line: show Title – Artist, or only Title when the artist is empty. Game/video markers and cover rotation remain unchanged.
- Update the existing formatting tests and README; no option, migration or entity identity changes.

## 1.10.0 (2026-10-26)

- Replace picture-in-picture with full-cover rotation on the combined media player; the dedicated cover image remains the display winner's pure cover.
- Rotate playing/buffering sources in slot order, retaining the existing main-source hold behavior. Skip duplicate titles after trimming and casefolding; missing titles remain eligible.
- Add a global switch interval (5–600 seconds, default 30) and optional source-bound display durations. Keep the shown source's remaining time when membership changes; cancel the timer below two sources and on removal.
- Keep title, artist, media metadata and controls fixed to the existing display/control selection. Optionally list other rotation sources in the album field with music/game/video markers (enabled by default).
- Add rotation_sources, shown_source and next_switch_at to the player, active-source sensor and redacted diagnostics. Retain secondary_source and other_active_sources.
- Remove the compositor, composed-image LRU and show_secondary option. Config-entry 2.2 silently removes the obsolete option; missing per-source durations inherit the global value. Entity IDs and unique IDs are unchanged.
- Keep validated source-image fetching and its main-cover fallback; update German/English setup text, documentation and focused unit tests.


## 1.9.0 (2026-10-25)
- Replace fixed priority-slot fields with a two-step setup/options flow: a reorderable multi-entity source selector, followed by optional per-source control devices. Remove the eight-source form limit and keep controls attached to source IDs when reordering; duplicate sources keep their first occurrence.
- Preserve the existing slots storage format, config-entry version and entity identities; no migration is required. Update German/English instructions and README.
- Add pure resolver secondary_source selection: skip titles matching the main source after strip/casefold; a missing/blank title is not a duplicate. Preserve the full other_active_sources list.
- Use secondary_source exclusively for the media-player inset and image hash, and expose it in player/sensor attributes and diagnostics. During hold time compare against the retained main title without changing hold or main-selection rules.
- Retain 1.8.1 image validation and diagnostics unchanged; add focused source-order/control-mapping and duplicate-title tests.

## 1.8.1 (2026-10-25)
- Require image/* MIME and Pillow open/verify checks in the executor for source, URL and cache results; reject HTML/error pages and continue from source-image fetching to entity_picture fallback. Never cache invalid bytes.
- Validate existing disk-cache entries once on initialization and remove invalid image files; guard both cache reads and writes against malformed data.
- Report composition failures once per main/secondary source and image fingerprint, including only the exception class. Add safe per-route DEBUG reasons without URLs or exception messages.
- Include the latest per-slot fetch result/reason/time and the latest composition status in redacted diagnostics. Resolver, slots, hold time, override, picture geometry and entity IDs are unchanged.

## 1.8.0 (2026-10-25)
- Add optional picture-in-picture to the media player's cover only: one other playing source, center-cropped square, rounded corners, light border and shadow. The dedicated image entity keeps the pure main cover.
- Share source-image fetching and the existing two-layer cache; compose with HA Core's Pillow in the executor, cache four composites in memory, and fall back to the main cover with a one-time warning on composition failure. Image hashes include secondary source, picture and title.
- Optionally hide radio station album names when the winning media_content_id contains ://radio/.
- Hold the previous display source, media attributes, controls and cover across brief playback gaps. A pure hold resolver and an expiry timer enforce the deadline; higher-priority playing sources interrupt immediately.
- Add a restored priority-source select and an active-source sensor with control, secondary-source, override and hold diagnostics. Source display names use active_source_name so the sensor keeps its own name.
- Add delayed, self-clearing Repairs for entities absent from both states and the registry, and allowlisted diagnostics that redact picture URLs, tokens and unknown option values.
- Add setup/options controls with defaults: secondary cover on, hide radio station on, hold time 5 seconds (0–30). Existing entries use defaults; slot storage, v1→v2 migration and existing entity identities stay unchanged.
- Add German/English option, entity and Repair text plus focused pure feature/image tests. The v1.7.1 dropdown correction is retained.

## 1.7.1 (2026-10-25)
- Show source and control choices as Friendly Name (entity_id) in setup and options so identically named media players are distinguishable.
- Keep sorting by friendly name and use entity_id to break ties; preserve the empty choice and saved, currently unloaded entity IDs.
- Verify control-field section labels and descriptions for all eight slots in setup and options (English/German). Translation paths are correct and remain unchanged; a frontend-cache cause for a raw field key is not confirmed by repository inspection.

## 1.7.0 (2026-10-25)
- Use one shared, Home Assistant independent resolver for the media player and cover image: playing/buffering > paused, then slot order. on/idle sources provide controls but no media title or cover; paused remains paused.
- Replace global audio_sources with an optional control target per priority slot in setup and options, with native HA form sections and German/English descriptions. Track changes to every source and control target.
- Migrate config entries to version 2: retain ordered sources as slots, discard legacy audio_sources with a one-time info message, and keep existing entity IDs and unique IDs.
- Read source entity_picture for cover URLs and disk-cache keys. Hash source, picture and title for HA's media proxy; continue fetching through the existing cover entity. Relative paths remain memory-only.
- Limit last-known-good images to the same display source and reject in-flight images after source/title changes. Never show another source's cover as a fallback.
- Expose active_source, control_target, other_active_sources and slots. Keep browsing delegated to capable configured sources or controls, independently of their playback state.
- Add focused pure-resolver tests and minimal verification/release automation; update priority, configuration and cover documentation.

## 1.6.0–1.6.6 (reconstructed from Git history)
- Move priority ordering into the integration dialog and then explicit option slots (PRs #25, #26).
- Add separate audio/control-source routing and HA-proxied cover delivery (PR #27).
- Delegate media browsing, search all configured sources for BROWSE_MEDIA, correct component lookup, and delegate media images to the paired cover entity (PRs #28–#31).
- Historical tags advanced through 1.6.6 while the manifest stayed at 1.6.0; 1.7.0 restores consistent manifest/tag versioning.

## 1.5.0 (reconstructed from Git history)
- Add a device ordering panel for source priority (PRs #23, #24); later replaced by the integration options dialog.

## 1.4.0–1.4.7 (reconstructed from Git history)
- Publish the separate cover image entity, shared-device registration and brand assets (PRs #15–#18).
- Improve image fetching through source entities and HA-relative/absolute URL fallbacks; retain images through transitions (PRs #19–#21).
- Add shared memory and persistent disk cover caches with a 14-day TTL (PR #22).

## 1.3.x (reconstructed from Git history)
- Correct integration visibility, preserve entity identity on renaming, modernize OptionsFlow and add MINOR_VERSION (PRs #7–#11).
- Introduce and repair initialization of the cover image platform (PRs #12–#14), subsequently published as 1.4.0.

## 1.2.0 (2026-02-25)
- `integration_type` changed from `helper` to `integration` – integration now appears under Devices & Services, not Helpers
- Added `device_info` to the entity – the combined player is now registered as a proper HA device with manufacturer/model
- `entity_picture` property already forwarded cover art from the active source (no change needed)

## 1.1.0 (2026-02-25)
- README rewritten in English as primary language
- README: integration icon added
- `strings.json` confirmed as English base; `translations/de.json` as German translation
- Priority table updated to reflect removal of `standby`

## 1.0.0 (2026-02-25)
- Initial release: Combined Media Player integration
- Config flow: create combined player via UI with name + source selection
- Priority logic: position 1 = highest priority, descending
- State tiers: playing/buffering > paused/idle > on; off/unavailable/unknown → ignored
- Removed deprecated `MediaPlayerState.STANDBY` (removed in HA Core 2026.8.0)
- Transparent cover art forwarded from active source (native or media_cover_art)
- All media player controls forwarded to the active source
- Options flow: edit sources and priority order at any time
- State model: only `playing`, `idle`, `on`, `off` – no `unavailable` or `unknown`
