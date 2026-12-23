# Combined Media Player

![Combined Media Player](custom_components/combined_media_player/brand/logo.png)

A Home Assistant custom integration that merges multiple media players into a single combined player with configurable priority logic.

## Features

- **Multiple sources** – reorderable `media_player` sources without a fixed form limit
- **Priority order** – position 1 = highest priority, position N = lowest
- **Activity detection** – playing/buffering sources beat paused; on/idle can show an optional app placeholder
- **Matching cover and text** – title and artist follow the shown cover; the main winner retains app name, series/season/episode and position
- **Full-cover rotation** – alternate simultaneous sources with matching title/artist; optional plain-text details about other sources in the album field
- **Cover art image entity** – dedicated `image` entity for use in dashboards and automations
- **Cached cover art** – HA's media proxy uses the existing validated image fetching and shared cache
- **Per-slot controls** – forward commands and control attributes to the slot's optional control device, or its source
- **Clean source per slot** – take status and titles from a corrected entity of the same device, so stale sessions and covers do not appear
- **State model** – `playing`, `paused`, `idle`, `off`; always available
- **Device grouping** – media player and image entity are grouped under a single device in HA
- **UI-only setup** – no YAML required, fully configured via the UI

## Priority Logic

| Tier | States | Description |
|------|--------|-------------|
| 1 | `playing`, `buffering` | Actively playing |
| 2 | `paused` | Paused media |
| No display | `on`, `idle` | Ready for controls; optional app-name/icon placeholder |
| — | `off`, `unavailable`, `unknown` | Ignored |

Within the same tier, the source with the lower position (higher priority) wins.

**State mapping of the combined player:**

| Active source | Combined player |
|---------------|-----------------|
| `playing` / `buffering` | `playing` |
| `paused` | `paused` |
| No display winner, at least one source `on` / `idle` | `idle` |
| All sources off, missing, unavailable or unknown | `off` |

The same pure resolver selects the display winner and control target. All entities share its result, including the optional hold time and priority override below. The first configured slot has the highest priority within a tier. A lower-priority playing source always beats a higher-priority paused source. An idle app placeholder is added only in presentation; the resolver still returns no display source.

## Global options

These controls appear above the source list in the first setup/options step. Existing entries inherit defaults. Config-entry minor version 2.2 silently removes the obsolete `show_secondary` option from data and options; entity identities and existing slot settings are retained.

| Option | German label | Default |
| --- | --- | --- |
| `rotation_seconds` | Wechselintervall (Sekunden) | 30 seconds; range 5–600 |
| `show_app_icon_fallback` | App-Symbol als Ersatz-Cover verwenden | On |
| `show_other_sources` | Weitere Quellen in zweiter Zeile anzeigen | On |
| `hide_radio_station` | Sendername bei Radio ausblenden | On |
| `hold_seconds` | Haltezeit (Sekunden) | 5 seconds; range 0–30, 0 disables |

**Hold time:** when the display source leaves playing/buffering/paused, keep that source's last active media attributes, display state, control routing and cover until the deadline. A source higher in the effective slot order that starts playing/buffering interrupts immediately; a lower playing source waits until the hold expires. If the held source recovers, the failure timer resets. An expiry callback reevaluates even without another source event. Hold state is transient and is not restored after restarting HA.

**Radio albums:** with radio filtering enabled, an album name is hidden only when the winning `media_content_id` contains `://radio/`, covering Music Assistant's `radiobrowser://radio/…` and `library://radio/…` IDs. Other albums are unchanged.

**Priority source:** the new select offers Automatic (German: Automatisch) and readable names with entity IDs. A chosen source moves to the front of the effective slot order; playback tiers still apply, and the stored slot order stays intact. An idle preferred source does not displace a playing source. The selected entity ID survives restarts even if its friendly name changes. Removing that source from the configuration returns to automatic selection.

## Control via / Steuerung über

Each slot pairs a **Source** with an optional **Control via** device (German: **Steuerung über (optional)**). Empty means the source controls itself. When that slot wins, playback commands, volume, mute, supported features, shuffle, repeat and source/source-list attributes use its control target. A missing, unknown or unavailable target falls back to the source. A target that is off is still available for commands.

Without a display winner, controls use the first on/idle source's slot. If all sources are inactive, there is no control target. Devices reporting `supported_features: 0` gain no invented capabilities; select a suitable control device if needed.

Media browsing keeps its existing delegation order: display winner, selected control target, then any configured source or control with `BROWSE_MEDIA`. That capability remains exposed even when no display source is playing.

## Clean source / Bereinigte Quelle

Some devices report a stale session of another app, for example an Apple TV in its menu. Each slot has an optional **Clean source** (German: **Bereinigte Quelle (optional)**): a `media_player` that describes the same device without such ghosts, such as the Apple TV entity of [Title Resolver](https://github.com/Levtos/title_resolver) 0.6.2 or later. Keep the original device as the **Source**. The entity IDs shown by CMP stay those of the original.

| From the clean source | From the original |
| --- | --- |
| Status, title, series, season, episode, artist, channel, app, duration, content ID | Picture if it has one, position, volume and all other attributes; commands, unless **Control via** is set |

- **Not active:** if the clean source reports `idle`, `off` or `unknown`, the slot is not active even if the original reports `paused`. The global hold time still applies.
- **Fallback:** if the clean entity is missing or `unavailable`, the original counts, as without this setting.
- **Picture:** the original's picture and position are used only if both report the same app and, when both report a content ID from the app, the same ID. An ID is not compared if the clean source sets `title_source` to something other than `app`. While the clean source reports `held: true`, no new picture is fetched from the original.
- **Picture of the clean source (1.14.0):** if the original has no picture or it cannot be loaded, CMP shows the picture of the clean source. Title Resolver 0.7.0 or later provides posters for Netflix. This cover is cached on its own and gives way as soon as the original delivers one.
- **Refused picture:** CMP shows the last matching cover of the same content from its cache, then the picture of the clean source, then the app icon, then no cover. It never shows another app's picture for this slot.

## App icon fallback

With `show_app_icon_fallback` enabled (default **true**, including existing entries), the shown source uses this chain: **validated real source cover → local app icon → previous fallback behavior**. The dedicated `image.<name>_cover` follows only the main display winner; its last known good real cover for that same source also beats an icon. Icons do not enter the real-cover cache or affect priority, hold, rotation timing or title deduplication.

For titles, a nonblank source `media_title` always wins, preserving series formatting. Otherwise use that source's nonblank `app_name`. When no source is playing/buffering/paused, the selected on/idle **source** may show its app name and icon, including when the slot has a separate control device. The CMP remains `idle`, with no resolver display source. A home screen with an empty/missing app name shows no placeholder. Disabling the option restores the previous title/cover behavior and disables idle placeholders.

Supply square PNG files yourself; this release includes no app artwork:

- Bundled: `custom_components/combined_media_player/app_icons/<slug>.png`.
- Optional override: `<HA-Config>/www/combined_media_player/app_icons/<slug>.png`, preferred over the bundled file. An existing invalid override is treated as no icon.
- Slug: Home Assistant's `homeassistant.util.slugify(app_name)`, e.g. `Netflix` → `netflix`, `Prime Video` → `prime_video`. With no usable app name, use the last segment of `app_id` (`com.netflix.Netflix` → `netflix`). No bundle-ID map is guessed. Only `[a-z0-9_]+` is accepted as a filename stem; escaping paths are rejected.

File stat/read and the existing Pillow verification/pixel decoding run in an executor. Validated results (including invalid-file misses) are cached in memory by path and nanosecond mtime. Icon metadata is refreshed on source/rotation updates and image requests; replacing an icon does not require a new config entry. Proxy hashes include slug/mtime and cover origin so cover/icon switches invalidate HA's proxy.

The player, active-source sensor and redacted diagnostics expose `cover_origin` (`source`, `app_icon`, or `null`) and `app_icon_slug` (only for an icon actually served, otherwise `null`). These describe the shown source's last fetch for its current content, without image URLs, local paths or tokens. Before a fetch, the origin can be `null`.

## Cover behavior

The dedicated cover image always follows the display winner. The media player's cover follows `shown_source`, which rotates when multiple eligible sources run simultaneously. Absolute HTTP(S) pictures and HA-relative proxy paths are supported. The image hash tracks the shown source, its cover and media identity (including content ID and title), plus the main cover for fallback invalidation. A media change invalidates HA's proxy even if the URL remains the same.

HA serves the combined image through its own proxy. Rotating covers use the same validated source-image fetcher and fall back to the paired cover image entity when needed. The shared cache (14-day TTL) keys images by URL and media identity. Absolute artwork URLs without query data can persist across HA restarts. Relative paths, native media proxy URLs and URLs with query data stay in memory.

On a cache miss CMP tries the native source entity, then its picture URL. It resolves relative paths against HA's internal URL first and requests them without following redirects. Absolute HTTP(S) images retain normal redirect handling. Every returned result has an image MIME type and passes Pillow verification and pixel decoding in the executor. For an Apple TV entity's own relative HA proxy picture, CMP can recover a missing or `application/octet-stream` MIME type from JPEG, PNG or WebP bytes before full validation. Corrupt optional EXIF metadata is tolerated when the pixels still decode. Invalid bytes are rejected and the next route is tried.

**Cache startup (1.11.2):** the image platform subscribes immediately and warms the shared cache as a background task. Only index metadata is loaded before serving requests. Existing image files are audited in the background, one file at a time, so a large old cache cannot block platform setup or queue current cover requests behind a full audit. Every requested cache result is still validated before use. The audit evicts invalid/expired entries while preserving newer or in-progress writes; it is cancelled on HA shutdown. Provider HTTP errors remain independent: a cache cannot supply a never-downloaded cover when the external server fails.

The cover image entity can retain the last good image during a brief gap for the **same display source and media**. During the optional hold time it uses the last active source snapshot. A source or media change, or loss of the display winner after the hold expires, clears that fallback. A lower-priority source's image is never substituted for the winner. In-flight responses for earlier media are discarded.

**Recheck after a media change (1.13.0):** a device can still serve the previous picture right after a title change. Three seconds after the last change, CMP fetches the cover of each displayed or rotating source once more, bypassing the cache. A different picture replaces the first one in the output and the cache. The result is discarded if the media or picture URL changes meanwhile. There is one recheck per change and no polling. The first state after a start does not count as a change.

### Cover rotation and second line (1.10.0 decision)

The rotation set contains all playing/buffering sources in the **stored slot order**. During the existing main-source hold time, its last active snapshot also participates. Known titles are compared after trimming and casefolding: only the first occurrence remains, so mirrored game presence does not displace music. Missing/blank titles are not duplicates. Paused/on/idle sources do not join the rotation; a paused display winner still supplies the fixed cover when fewer than two rotation members exist.

With at least two members, cover, title and artist rotate together, starting with the display winner, then continuing in slot order and wrapping to the first member. Each source stays for its optional `display_seconds` value (5–600 seconds), otherwise the global interval (default 30 seconds). If membership changes and the shown source remains, its remaining time is preserved. If it disappears, the display winner is shown immediately with a fresh duration. Fewer than two members stop rotation immediately; no rotation timer remains. Timers are cancelled when the player is removed. Rotation is transient and starts afresh after reload/restart.

**Title changes (1.11.1):** when an already active source reports a changed, nonblank `media_title`, show it after two seconds and start its full configured duration from that switch. This also restarts the duration if that source is already shown. An unchanged title, artist/position update, or the initial snapshot does not restart either deadline. A newer title change replaces the pending focus; simultaneous changes use stored slot order. The short focus delay takes precedence over an expiring regular interval. A source that stops or leaves the deduplicated rotation set loses its pending focus. With fewer than two rotation members there is still no extra timer.

**Rotation is visible only when a client follows the media player's cover, for example `media_player.media`.** A card or client following the dedicated `image` entity continues to see the pure main cover. There is no inset, compositor or composed-image cache. The priority select still determines the fixed display/control winner; it does not rewrite the stored rotation order. If that winner is itself an excluded title duplicate, it is shown on reset before entering the deduplicated rotation.

Since **1.11.0**, `media_title` and `media_artist` follow `shown_source`, using the same state as the rotating cover. A game cover therefore shows the game title; a music cover shows the song title with its artist in the artist field. These source attributes are never swapped. Content type, duration/position, app and controls retain the existing main-winner/control-target routing. With **Show other sources in the second line** enabled, `media_album_name` lists all rotation members except the **currently shown** source in slot order, separated by ` · `:

- Music: `Artist – Title` (only `Title` when the artist is empty).
- Games: `Title`.
- Other media, including video/movies/TV shows: `Title`.

No music, game or video symbols are added. For example, with a game and music running, the game cover/title has `Artist – Song` below it; when the music cover appears, its song title is on top and the artist plus the game title appear below (the exact separator/layout is up to the client). Otherwise the shown source's original album behavior applies, including **Hide station name for radio**. A client such as Kiosk Satellite may render `media_artist · media_album_name` below the title. `secondary_source` remains a compatibility attribute using its existing first-nonduplicate rule; `other_active_sources` remains complete, including duplicate sources. Neither controls the rotating image.

**Series display (1.11.1):** the shown media title uses `Episode title – Series` when the source supplies a separate `media_series_title`. A source title already prefixed with that exact known series name is reordered; an existing title–series suffix is not duplicated. Without separate series metadata, the original title is kept rather than guessed from a dash. `media_series_title` carries the real series name of the shown source; artist and album are not reused to carry series information. Source states remain untouched. Kiosk Satellite reads this `media_title` for its upper title line.

## Entities

Each integration entry creates four entities under a shared device:

| Entity | Description |
|--------|-------------|
| `media_player.<name>` | Combined media player with full controls |
| `image.<name>_cover` | Cover art image of the currently active source |
| `select.<entry_unique_id>_override` | Priority source, restored after restart |
| `sensor.<entry_unique_id>_active_source` | Winning entity ID or `none` |

The two new entity IDs above are suggestions derived from the entry unique ID (HA may resolve naming conflicts). Their unique IDs are exactly `<entry.unique_id>_override` and `<entry.unique_id>_active_source`. Their displayed names are the configured player name followed by “Priority source” / “Active source”, or “Vorrangquelle” / “Aktive Quelle” in German. Existing player and cover IDs and unique IDs are unchanged.

The `image` entity is useful in dashboards (Picture card) and automations where a proper `image` entity is required instead of `entity_picture`.

Both entities expose an `active_source` attribute with the `entity_id` of the currently winning source.

The cover entity also retains `active_source_name`. The player exposes `control_target`, ordered `slots` (`source`, optional `control`, `display_seconds` and `clean_source`), `other_active_sources`, `secondary_source`, `override` and `hold_active`. Player and active-source sensor also expose `rotation_sources` (ordered list), `shown_source` (current cover source) and `next_switch_at` (UTC ISO timestamp or null). Diagnostics include the same rotation fields. The source sensor retains `active_source_name`; HA reserves `friendly_name` for the sensor's own translated name.

## Repairs and diagnostics

Two minutes after HA has fully started, the integration checks configured sources, control targets and clean sources. A Repair notice lists only IDs that have neither a state nor an entity registry entry. Unavailable entities or entities still registered do not trigger it. State/registry updates remove the notice automatically once all configured IDs exist again. Reloading options removes obsolete notices and starts a new delayed check.

The integration's diagnostics download includes effective options, current resolution/rotation, per-source duration, and per-slot state, media type and picture-presence indicators. Each slot reports `last_fetch`, plus `fetches_by_route` with the most recent cache, native entity and URL attempts. Look for status, safe reason, UTC timestamp, MIME type and, for HTTP, status code, redirect count and the type of base URL selected. Attempts on different routes can have different timestamps. Control entities have equivalent fields. `clean_source_used` tells whether the clean source counts right now, `cover_rejected` why the original's picture is currently refused (`held`, `app_mismatch`, `app_unknown`, `content_mismatch`, `original_inactive`), and `last_cover_rejection` holds the last reason with its time. Picture URL values are always `**REDACTED**`; names, unknown options and non-enum values are also redacted. Tokens, media titles and content URLs are not exported.

## Installation

### HACS (recommended)

1. Open HACS → Integrations → ⋮ → Custom Repositories
2. URL: `https://github.com/Levtos/combined_mediaplayers`, Category: Integration
3. Install "Combined Media Player" and restart HA

### Manual

Copy the `custom_components/combined_media_player` folder into your `config/custom_components/` directory and restart HA.

## Configuration

1. **Settings → Devices & Services → Add Integration → Combined Media Player**
2. Enter a name (e.g. "Living Room")
3. Select **Sources** and drag them into priority order; the top source has the highest priority. Set the global options, then continue
4. In **Per-source settings**, optionally set **Control via**, **Clean source** and **Display duration (seconds)** for each source. Every field includes the source's name and entity ID. Empty control = self-control; empty clean source = off; empty duration = global interval
5. Save – `media_player.<name>` and `image.<name>_cover` appear

Sources, their order and the name can be changed at any time under **Options** of the integration.

Setup and options use the same two steps and require at least one source. There is no fixed source-count limit. Duplicate sources keep their first occurrence. Controls, clean sources and durations are prefilled by source entity ID, so dragging a source keeps its settings attached. Clearing a field removes its override. Renaming and other changes are saved only after the second step is submitted.

The stored `options["slots"]` list remains source-bound: `{"source": "media_player.example", "control": null, "display_seconds": 45}`. A missing `display_seconds` inherits the global interval; a missing `clean_source` means none. Neither needs a data migration. Both source and control entities remain monitored. Entry minor migration 2.1→2.2 only removes `show_secondary` silently; names, IDs and unique IDs remain intact.

### Upgrade to 1.7.0

Config-entry version 1 migrates automatically to version 2. Existing ordered `sources` become `options["slots"] = [{"source": "media_player.example", "control": null}, ...]`, preserving their order. Legacy `sources` and `audio_sources` keys are removed from data and options; the old global audio list is deliberately discarded, with one info log during migration. Configure the optional control device for each slot after upgrading if required.

Entry IDs, unique IDs and entity registry identities are unchanged; existing player and cover entity IDs remain intact. Installation/restart and live acceptance are separate from the GitHub release.

## Example: PS5 · Apple TV · HomePods

```
Prio 1: media_player.ps5             → Gaming    → native thumbnails
Prio 2: media_player.appletv         → Streaming → native cover art
Prio 3: media_player.homepods_cover  → Music     → iTunes cover via media_cover_art
```

The combined player automatically shows the image of the currently active source.
