"""Diagnostics with an explicit allowlist; never export art URLs or titles."""

import re

from .const import (
    CONF_HIDE_RADIO_STATION,
    CONF_HOLD_SECONDS,
    CONF_NAME,
    CONF_ROTATION_SECONDS,
    CONF_SHOW_OTHER_SOURCES,
    CONF_SHOW_APP_ICON_FALLBACK,
    CONF_SLOTS,
    DEFAULT_HIDE_RADIO_STATION,
    DEFAULT_HOLD_SECONDS,
    DEFAULT_ROTATION_SECONDS,
    DEFAULT_SHOW_OTHER_SOURCES,
    DEFAULT_SHOW_APP_ICON_FALLBACK,
    DOMAIN,
    entry_option,
)

REDACTED = "**REDACTED**"


def _entity(value):
    if value is None:
        return None
    return (
        value
        if isinstance(value, str) and re.fullmatch(r"media_player\.[a-z0-9_]+", value)
        else REDACTED
    )


async def async_get_config_entry_diagnostics(hass, entry) -> dict:
    runtime = hass.data[DOMAIN][entry.entry_id]
    selection = runtime.selection
    fetch_status = hass.data[DOMAIN].get("image_fetch_status", {})

    def safe_fetch(status):
        return (
            {
                key: status[key]
                for key in (
                    "status",
                    "reason",
                    "route",
                    "at",
                    "mime",
                    "base",
                    "http_status",
                    "redirects",
                )
                if key in status
            }
            if status
            else None
        )

    def last_fetch(source):
        return safe_fetch(fetch_status.get(source, {}).get("last"))

    def fetches_by_route(source):
        return {
            route: safe_fetch(status)
            for route, status in fetch_status.get(source, {}).get("by_route", {}).items()
        }

    def state_info(entity_id):
        state = hass.states.get(entity_id) if entity_id else None
        if state is None:
            return None
        # These two enums cannot contain a token, title, or URL in this export.
        state_value = (
            state.state
            if state.state
            in {
                "playing",
                "buffering",
                "paused",
                "idle",
                "on",
                "off",
                "unknown",
                "unavailable",
            }
            else REDACTED
        )
        media_type = state.attributes.get("media_content_type")
        media_type = (
            media_type
            if isinstance(media_type, (str, type(None)))
            and media_type
            in {
                None,
                "music",
                "tvshow",
                "video",
                "movie",
                "channel",
                "playlist",
                "podcast",
                "game",
                "app",
            }
            else REDACTED
        )
        picture = bool(state.attributes.get("entity_picture"))
        return {
            "state": state_value,
            "media_content_type": media_type,
            "has_entity_picture": picture,
            "entity_picture": REDACTED if picture else None,
        }

    def clean_info(source):
        clean = runtime.clean_sources.get(source)
        view = runtime.state_for(source)
        return {
            "clean_source": _entity(clean),
            "clean_source_state": state_info(clean),
            "clean_source_used": hasattr(view, "cover_rejected"),
            "cover_rejected": getattr(view, "cover_rejected", None),
            "last_cover_rejection": runtime.cover_rejections.get(source),
        }

    # Unknown options are redacted, not copied through from arbitrary entry data.
    options = {key: REDACTED for key in entry.options}
    options[CONF_NAME] = REDACTED
    options[CONF_SLOTS] = [
        {
            "source": _entity(slot["source"]),
            "control": _entity(slot.get("control")),
            "clean_source": _entity(slot.get("clean_source")),
            "display_seconds": _duration(slot.get("display_seconds")),
        }
        for slot in runtime.slot_settings
    ]
    for key, default in (
        (CONF_SHOW_OTHER_SOURCES, DEFAULT_SHOW_OTHER_SOURCES),
        (CONF_SHOW_APP_ICON_FALLBACK, DEFAULT_SHOW_APP_ICON_FALLBACK),
        (CONF_HIDE_RADIO_STATION, DEFAULT_HIDE_RADIO_STATION),
    ):
        value = entry_option(entry, key, default)
        options[key] = value if isinstance(value, bool) else REDACTED
    hold = entry_option(entry, CONF_HOLD_SECONDS, DEFAULT_HOLD_SECONDS)
    options[CONF_HOLD_SECONDS] = (
        hold if isinstance(hold, (int, float)) and 0 <= hold <= 30 else REDACTED
    )
    options[CONF_ROTATION_SECONDS] = _duration(
        entry_option(entry, CONF_ROTATION_SECONDS, DEFAULT_ROTATION_SECONDS)
    )
    return {
        "options": options,
        "resolution": {
            **runtime.cover_attributes,
            "display_source": _entity(selection.display_source),
            "secondary_source": _entity(selection.secondary_source),
            "rotation_sources": [
                _entity(source) for source in runtime.rotation.sources
            ],
            "shown_source": _entity(runtime.rotation.shown_source),
            "next_switch_at": runtime.next_switch_at,
            "control_target": _entity(selection.control_target),
            "other_active_sources": [
                _entity(source) for source in selection.other_active_sources
            ],
            "cmp_state": selection.cmp_state,
            "override": _entity(runtime.override),
            "hold_active": runtime.hold_active,
        },
        "slots": [
            {
                "source": _entity(source),
                "control": _entity(control),
                "source_state": state_info(source),
                "control_state": state_info(control),
                **clean_info(source),
                "last_fetch": last_fetch(source),
                "fetches_by_route": fetches_by_route(source),
                "control_last_fetch": last_fetch(control),
                "control_fetches_by_route": fetches_by_route(control),
                "display_seconds": _duration(
                    next(
                        slot
                        for slot in runtime.slot_settings
                        if slot["source"] == source
                    ).get("display_seconds")
                ),
            }
            for source, control in runtime.slots
        ],
    }


def _duration(value):
    return (
        value
        if value is None
        or (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 5 <= value <= 600
        )
        else REDACTED
    )
