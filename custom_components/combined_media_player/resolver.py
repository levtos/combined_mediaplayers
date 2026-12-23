"""Pure slot resolution shared by the player and its cover entity."""

from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple, Protocol


class SourceState(Protocol):
    """Read state and media attributes without a Home Assistant dependency."""

    @property
    def state(self) -> str: ...

    @property
    def attributes(self) -> Mapping[str, Any] | None: ...


ACTIVE_STATES = frozenset({"playing", "buffering", "paused"})

# The clean source alone describes the media, even where it reports nothing.
CLEAN_KEYS = frozenset(
    {
        "app_id",
        "app_name",
        "media_artist",
        "media_channel",
        "media_content_id",
        "media_duration",
        "media_episode",
        "media_season",
        "media_series_title",
        "media_title",
    }
)


CLEAN_APP_KEYS = ("app_id", "app_name")


class CleanView(NamedTuple):
    """One slot as its clean source describes it, under the original's ID.

    entity_picture belongs to the original or is the last one that matched this
    content. With a rejection it may only be used to look up a cached cover.
    Without either it is clean_picture, which always belongs to this content and
    may be fetched from clean_source whenever the original has no cover.
    """

    entity_id: str
    state: str
    attributes: Mapping[str, Any]
    cover_rejected: str | None = None
    clean_source: str | None = None
    clean_picture: str | None = None


def _same(value: Any) -> str | None:
    return " ".join(str(value).split()).casefold() or None if value else None


def cover_rejection(original: SourceState | None, clean: SourceState) -> str | None:
    """Explain why the original's picture does not belong to the clean media."""
    wanted = clean.attributes or {}
    if wanted.get("held"):
        return "held"
    if original is None or original.state in {"unavailable", "unknown", "off"}:
        return "original_inactive"
    actual = original.attributes or {}
    key = next(
        (key for key in CLEAN_APP_KEYS if wanted.get(key) and actual.get(key)),
        None,
    )
    if key is None:
        # No app on both sides is no contradiction; an app on one side is.
        if any(side.get(key) for side in (wanted, actual) for key in CLEAN_APP_KEYS):
            return "app_unknown"
    elif _same(wanted[key]) != _same(actual[key]):
        return "app_mismatch"
    # An ID found elsewhere, such as in a viewing history, is not comparable.
    if wanted.get("title_source") in {None, "app"}:
        ids = [_same(side.get("media_content_id")) for side in (wanted, actual)]
        if all(ids) and ids[0] != ids[1]:
            return "content_mismatch"
    return None


def clean_view(
    source: str, original: Any, clean: Any, picture: str | None = None
) -> Any:
    """Combine both players; without a usable clean source the original counts."""
    if clean is None or clean.state == "unavailable":
        return original
    rejected = cover_rejection(original, clean)
    attributes = {
        key: value
        for key, value in ((original.attributes or {}) if original else {}).items()
        if key not in CLEAN_KEYS
        and (rejected is None or not key.startswith(("media_", "entity_picture")))
    }
    reported = clean.attributes or {}
    attributes.update(
        (key, reported[key])
        for key in (*CLEAN_KEYS, "media_content_type")
        if reported.get(key) is not None
    )
    if rejected and picture:
        attributes["entity_picture"] = picture
    clean_picture = reported.get("entity_picture") or None
    if clean_picture and not attributes.get("entity_picture"):
        attributes["entity_picture"] = clean_picture
    return CleanView(
        source, clean.state, attributes, rejected, clean.entity_id, clean_picture
    )


class Resolution(NamedTuple):
    display_source: str | None
    control_target: str | None
    cmp_state: str
    other_active_sources: tuple[str, ...]
    secondary_source: str | None = None


def _secondary_source(
    display: str | None, others: Sequence[str], states: Mapping[str, SourceState]
) -> str | None:
    def title(source):
        state = states.get(source)
        value = (state.attributes or {}).get("media_title") if state else None
        return (value.strip().casefold() or None) if isinstance(value, str) else None

    main_title = title(display)
    for source in others:
        candidate_title = title(source)
        if not main_title or not candidate_title or candidate_title != main_title:
            return source
    return None


def resolve(
    slots: Sequence[tuple[str, str | None]],
    states: Mapping[str, SourceState],
    control_states: Mapping[str, SourceState] | None = None,
) -> Resolution:
    """Resolve a snapshot; slot order breaks ties within an activity tier.

    Control targets are real devices, so control_states never holds clean views.
    """
    values = {entity_id: state.state for entity_id, state in states.items()}
    controls = states if control_states is None else control_states
    active = tuple(
        dict.fromkeys(
            source
            for source, _ in slots
            if values.get(source) in {"playing", "buffering"}
        )
    )
    display = next(
        (
            slot
            for tier in ({"playing", "buffering"}, {"paused"})
            for slot in slots
            if values.get(slot[0]) in tier
        ),
        None,
    )
    control_slot = display or next(
        (slot for slot in slots if values.get(slot[0]) in {"on", "idle"}),
        None,
    )
    target = None
    if control_slot:
        source, control = control_slot
        target = (
            control
            if control
            and control in controls
            and controls[control].state not in {"unavailable", "unknown"}
            else source
        )
    cmp_state = (
        ("paused" if values[display[0]] == "paused" else "playing")
        if display
        else ("idle" if control_slot else "off")
    )
    others = tuple(source for source in active if not display or source != display[0])
    display_source = display[0] if display else None
    return Resolution(
        display_source,
        target,
        cmp_state,
        others,
        _secondary_source(display_source, others, states),
    )


def priority_slots(
    slots: Sequence[tuple[str, str | None]],
    override: str | None,
) -> list[tuple[str, str | None]]:
    """Move the chosen source first without changing tiers or stored slots."""
    return [slot for slot in slots if slot[0] == override] + [
        slot for slot in slots if slot[0] != override
    ]


def is_radio(content_id: str | None) -> bool:
    """Recognize MA radio IDs without relying on a title or duration."""
    return isinstance(content_id, str) and "://radio/" in content_id


class HeldResolution(NamedTuple):
    resolution: Resolution
    failed_at: float | None
    hold_active: bool


class _HeldState(NamedTuple):
    state: str
    attributes: Mapping[str, Any] | None = None


def resolve_with_hold(
    slots: Sequence[tuple[str, str | None]],
    states: Mapping[str, SourceState],
    previous: Resolution | None,
    failed_at: float | None,
    now: float,
    hold_seconds: float,
    previous_attributes: Mapping[str, Any] | None = None,
    control_states: Mapping[str, SourceState] | None = None,
) -> HeldResolution:
    """Hold a lost display winner, unless a higher-priority source plays.

    All times use the same monotonic clock. The caller keeps the last active
    media attributes and schedules a reevaluation at failed_at + hold_seconds.
    """
    current = resolve(slots, states, control_states)
    source = previous.display_source if previous else None
    order = [slot[0] for slot in slots]
    state = states.get(source) if source else None
    if (
        not source
        or source not in order
        or hold_seconds <= 0
        or (state and state.state in {"playing", "buffering", "paused"})
    ):
        return HeldResolution(current, None, False)
    winner = current.display_source
    if (
        winner
        and order.index(winner) < order.index(source)
        and states[winner].state in {"playing", "buffering"}
    ):
        return HeldResolution(current, None, False)
    failed_at = now if failed_at is None else failed_at
    if now - failed_at >= hold_seconds:
        return HeldResolution(current, None, False)
    held_states = dict(states)
    held_states[source] = _HeldState(
        previous.cmp_state,
        previous_attributes
        if previous_attributes is not None
        else (state.attributes if state else None),
    )
    held_slot = next(slot for slot in slots if slot[0] == source)
    held = resolve([held_slot], held_states, control_states)
    others = tuple(
        dict.fromkeys(
            sid
            for sid, _ in slots
            if sid != source
            and sid in states
            and states[sid].state in {"playing", "buffering"}
        )
    )
    return HeldResolution(
        held._replace(
            other_active_sources=others,
            secondary_source=_secondary_source(source, others, held_states),
        ),
        failed_at,
        True,
    )
