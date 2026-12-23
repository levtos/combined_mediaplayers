"""Clean source per slot and the single cover recheck, with synthetic players."""

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from test_app_icons import (
    Entity,
    icons,
    load,
    png,
    resolver,
    rotation,
    slugify,
    state,
    validation,
)
from test_secondary_and_order import _SLOTS

TV, CLEAN = "media_player.tv", "media_player.clean"
MUSIC, SPEAKER = "media_player.music", "media_player.speaker"
RED, GREEN, BLUE = png("red"), png("green"), png("blue")
ICONS = {"app_b": png("white"), "app_a": png("black")}
DOMAIN = "combined_media_player"
CONST = load(
    "const", Platform=SimpleNamespace(MEDIA_PLAYER="", IMAGE="", SELECT="", SENSOR="")
)


def app(name, title=None, status="playing", **attributes):
    values = {"app_id": f"test.{name}", "app_name": f"App {name}", **attributes}
    if title:
        values["media_title"] = title
    return status, values


def settings(entry):
    return list(_SLOTS.settings_by_source(entry.options["slots"]).values())


class House:
    """Production runtime, cover and player on top of a minimal event loop."""

    def __init__(self, tmp_path, slots, **options):
        self.states, self.images, self.fetches = {}, {}, []
        self.now, self.timers = 100.0, []
        self.hass = hass = SimpleNamespace(
            states=SimpleNamespace(get=self.states.get),
            data={},
            config=SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts))),
            async_create_task=self.task,
            async_create_background_task=self.task,
        )
        hass.async_add_executor_job = asyncio.to_thread
        hass.data["media_player"] = SimpleNamespace(
            get_entity=lambda source: SimpleNamespace(
                async_get_media_image=lambda: self.fetch(source)
            )
        )
        self.tasks = []
        common = {
            **CONST,
            "slot_settings_from_entry": settings,
            "slots_from_entry": lambda entry: [
                (slot["source"], slot["control"]) for slot in settings(entry)
            ],
            "callback": lambda function: function,
            "dt_util": SimpleNamespace(utcnow=lambda: datetime.now(timezone.utc)),
            "HomeAssistant": object,
            "ConfigEntry": object,
            "State": object,
            "DeviceInfo": dict,
            "async_get_entity_registry": lambda hass: SimpleNamespace(
                async_get=lambda source: None,
                async_get_entity_id=lambda *args: "image.cover",
            ),
        }
        image = load(
            "image",
            **common,
            aiohttp=SimpleNamespace(ClientTimeout=SimpleNamespace),
            ImageEntity=Entity,
            slugify=slugify,
            ATTR_ENTITY_PICTURE="entity_picture",
            async_get_clientsession=lambda hass: pytest.fail("no HTTP expected"),
            ha_get_url=lambda *args, **kwargs: "http://ha.example.test",
            **validation,
        )
        self.cache = image["_CoverCache"](hass)

        async def cache(hass):
            return self.cache

        fetch = image["async_fetch_source_image"]
        fetch.__globals__["async_get_cover_cache"] = cache
        runtime = load(
            "runtime",
            **(common | resolver | rotation),
            async_call_later=self.call_later,
            time=SimpleNamespace(monotonic=lambda: self.now),
            async_recheck_source_image=image["async_recheck_source_image"],
            cover_content_key=validation["cover_content_key"],
            **{
                key: getattr(icons, key)
                for key in ("AppIconCache", "app_icon_slug", "placeholder_state")
            },
        )["EntryRuntime"]
        self.entry = SimpleNamespace(
            entry_id="entry",
            unique_id="unique",
            title="Media",
            data={},
            options={"slots": slots, "hold_seconds": 0, **options},
        )
        self.runtime = runtime(hass, self.entry)
        directory = tmp_path / "www" / DOMAIN / "app_icons"
        directory.mkdir(parents=True)
        for slug, data in ICONS.items():
            (directory / f"{slug}.png").write_bytes(data)
        hass.data[DOMAIN] = {"entry": self.runtime}
        self.cover = image["CombinedCoverImage"](hass, self.entry)
        self.runtime.subscribe(self.cover._refresh_image_url)
        hass.data["image"] = SimpleNamespace(get_entity=lambda key: self.cover)
        player = load(
            "media_player",
            **common,
            MediaPlayerEntity=Entity,
            MediaPlayerState=lambda value: value,
            presentation_title=icons.presentation_title,
            other_sources_line=rotation["other_sources_line"],
            cover_content_key=validation["cover_content_key"],
            is_radio=resolver["is_radio"],
            async_fetch_source_image=fetch,
        )["CombinedMediaPlayer"]
        self.player = player(self.entry)
        self.player.hass = hass

    def task(self, coroutine, *args, **kwargs):
        self.tasks.append(asyncio.ensure_future(coroutine))
        return self.tasks[-1]

    def call_later(self, hass, delay, action):
        timer = (self.now + delay, action)
        self.timers.append(timer)
        return lambda: timer in self.timers and self.timers.remove(timer)

    async def fetch(self, source):
        self.fetches.append(source)
        image = self.images.get(source)
        if callable(image):
            image = image()
        return (image, "image/png") if image else (None, None)

    async def settle(self):
        while pending := [task for task in self.tasks if not task.done()]:
            await asyncio.gather(*pending, return_exceptions=True)

    async def report(self, *changes):
        """Every changed player triggers its own refresh, as in Home Assistant."""
        for source, change in changes:
            if change is None:
                self.states.pop(source, None)
            else:
                self.states[source] = state(source, change[0], **change[1])
            self.runtime.refresh()
        await self.settle()

    async def wait(self, seconds):
        self.now += seconds
        for timer in [timer for timer in self.timers if timer[0] <= self.now]:
            if timer in self.timers:
                self.timers.remove(timer)
                timer[1](None)
        await self.settle()

    async def shown(self):
        """Both outputs always have to agree on the main cover."""
        image, _ = await self.player.async_get_media_image()
        assert await self.cover.async_image() == image
        return image

    async def play(self, name, title, image, **attributes):
        """The original reports first, the clean source follows."""
        self.images[TV] = image
        change = app(name, title, **attributes)
        picture = {"entity_picture": f"/api/media_player_proxy/{TV}?cache={title}"}
        await self.report(
            (TV, (change[0], {**change[1], **picture, "volume_level": 0.4})),
            (CLEAN, change),
        )

    async def ghost(self, name, title, image):
        self.images[TV] = image
        change = app(name, title, "paused", entity_picture=f"/ghost/{title}")
        await self.report((TV, change))


SLOTS = [
    {"source": TV, "control": None, "clean_source": CLEAN},
    {"source": MUSIC, "control": None},
]


@pytest.fixture
def house(tmp_path):
    return lambda slots=SLOTS, **options: House(tmp_path, slots, **options)


def held(name, title, status="paused"):
    return app(name, title, status, held=True)


def test_ghost_of_another_app_keeps_title_and_cover_of_the_held_app(house):
    async def scenario():
        h = house()
        await h.play("A", "Eins", RED)
        assert await h.shown() == RED
        await h.play("B", "Zwei", GREEN)
        assert await h.shown() == GREEN
        await h.ghost("A", "Eins", RED)
        # Even before the clean source follows, the foreign picture is refused.
        assert (h.player.media_title, await h.shown()) == ("Zwei", GREEN)
        await h.report((CLEAN, held("B", "Zwei")))
        fetched = len(h.fetches)
        assert (h.player.state, h.player.app_name) == ("paused", "App B")
        assert (h.player.media_title, await h.shown()) == ("Zwei", GREEN)
        # The cover does not depend on the entity remembering its last image.
        h.cover._last_image = None
        assert await h.shown() == GREEN
        await h.wait(60)
        assert len(h.fetches) == fetched
        assert h.runtime.cover_rejections[TV]["reason"] == "held"
        # The hold ends without a return: nothing plays anymore.
        await h.report((CLEAN, ("idle", {"held": False})))
        assert h.player.state == "idle"
        assert h.player.media_title is None and await h.shown() is None

    asyncio.run(scenario())


def test_ghost_without_a_loaded_cover_shows_the_icon_of_the_held_app(house):
    async def scenario():
        h = house()
        await h.play("A", "Eins", RED)
        await h.play("B", "Zwei", None)
        await h.ghost("A", "Eins", RED)
        await h.report((CLEAN, held("B", "Zwei")))
        assert await h.shown() == ICONS["app_b"]
        assert h.runtime.cover_attributes["app_icon_slug"] == "app_b"
        await h.wait(10)
        assert await h.shown() == ICONS["app_b"]
        assert h.cache._mem == {}
        # Without an icon there is no cover, but never the one of app A.
        h.runtime.show_app_icon_fallback = False
        assert await h.shown() is None

    asyncio.run(scenario())


@pytest.mark.parametrize("clean", ["idle", "off", "unknown"])
def test_old_paused_app_after_power_on_leaves_the_slot_inactive(house, clean):
    async def scenario():
        h = house()
        await h.report((CLEAN, (clean, {"held": False})))
        await h.ghost("A", "Eins", RED)
        assert h.player.state == ("idle" if clean == "idle" else "off")
        assert h.player.media_title is None and h.player.app_name is None
        assert await h.shown() is None
        h.images[MUSIC] = BLUE
        await h.report((MUSIC, ("paused", {"media_title": "Lied"})))
        assert (h.player.media_title, await h.shown()) == ("Lied", BLUE)
        assert h.runtime.selection.control_target == MUSIC
        assert TV not in h.fetches

    asyncio.run(scenario())


def test_app_without_a_picture_shows_its_icon(house):
    async def scenario():
        h = house()
        await h.report((TV, app("B")), (CLEAN, app("B")))
        assert await h.shown() == ICONS["app_b"]
        assert h.player.media_title == "App B"

    asyncio.run(scenario())


@pytest.mark.parametrize("clean", [None, ("unavailable", {})])
def test_missing_clean_source_behaves_like_no_clean_source(house, clean):
    async def scenario():
        h = house()
        await h.play("B", "Zwei", GREEN)
        await h.report((CLEAN, clean))
        await h.ghost("A", "Eins", RED)
        assert h.runtime.state_for(TV) is h.states[TV]
        assert (h.player.state, h.player.media_title) == ("paused", "Eins")
        assert await h.shown() == RED

    asyncio.run(scenario())


def test_clean_media_with_volume_position_and_controls_of_the_original(house):
    async def scenario():
        h = house()
        raw = app(
            "B",
            "Roher Titel",
            media_artist="Roh",
            media_duration=1,
            media_position=30,
            media_content_type="video",
            volume_level=0.4,
            supported_features=5,
        )
        clean = app(
            "B",
            "Folge",
            "paused",
            media_series_title="Serie",
            media_season=1,
            media_episode=2,
            media_duration=1500,
            volume_level=1.0,
            supported_features=0,
        )
        await h.report((TV, raw), (CLEAN, clean))
        player = h.player
        assert player.state == "paused"
        assert player.media_title == "Folge – Serie"
        assert (player.media_season, player.media_episode) == (1, 2)
        assert (player.media_duration, player.media_position) == (1500, 30)
        assert player.media_artist is None
        assert player.media_content_type == "video"
        assert player.volume_level == 0.4
        assert h.runtime.selection.control_target == TV
        assert h.runtime.selection.display_source == TV

    asyncio.run(scenario())


def test_clean_state_never_disables_a_real_control_target(house):
    async def scenario():
        h = house([{"source": MUSIC, "control": TV}, SLOTS[0]])
        await h.report(
            (TV, ("on", {"volume_level": 0.2})),
            (CLEAN, ("unknown", {})),
            (MUSIC, ("playing", {"media_title": "Lied"})),
        )
        assert h.runtime.selection.control_target == TV
        assert h.player.volume_level == 0.2

    asyncio.run(scenario())


def test_picture_fetched_during_the_jump_is_not_stored_for_the_held_app(house):
    async def scenario():
        h = house()
        await h.play("B", "Zwei", None)

        def jump():
            h.states[TV] = state(TV, "paused", app_id="test.A", app_name="App A")
            h.runtime.refresh()
            return RED

        h.images[TV] = jump
        assert await h.cover.async_image() is None
        assert h.cache._mem == {}
        assert await h.shown() == ICONS["app_b"]

    asyncio.run(scenario())


def test_cmp_hold_never_fetches_for_the_slot_that_became_inactive(house):
    async def scenario():
        h = house(hold_seconds=5)
        await h.play("B", "Zwei", None)
        await h.report((CLEAN, ("idle", {})))
        await h.ghost("A", "Eins", RED)
        assert h.runtime.hold_active and h.player.media_title == "Zwei"
        assert await h.shown() == ICONS["app_b"]
        await h.wait(5)
        assert h.player.state == "idle" and await h.shown() is None

    asyncio.run(scenario())


def test_rotating_slot_with_refused_picture_does_not_show_the_main_cover(house):
    async def scenario():
        h = house([SLOTS[1], SLOTS[0]], show_app_icon_fallback=False)
        h.images[MUSIC] = BLUE
        await h.report((MUSIC, ("playing", {"media_title": "Lied"})))
        await h.play("B", "Zwei", GREEN)
        h.runtime.start_rotation()
        await h.ghost("A", "Eins", RED)
        await h.report((CLEAN, held("B", "Zwei", "playing")))
        await h.wait(30)
        assert h.runtime.rotation.shown_source == TV
        assert h.player.media_title == "Zwei"
        assert await h.player.async_get_media_image() == (None, None)
        assert await h.cover.async_image() == BLUE

    asyncio.run(scenario())


@pytest.mark.parametrize("slots", [SLOTS, [{"source": TV, "control": None}]])
def test_recheck_replaces_the_late_picture_once_in_output_and_cache(house, slots):
    async def scenario():
        h = house(slots)
        await h.play("A", "Eins", RED)
        assert await h.shown() == RED
        await h.play("A", "Zwei", RED)  # The device still serves the old picture.
        assert await h.shown() == RED
        before, updated = h.player.media_image_hash, h.cover._attr_image_last_updated
        h.images[TV] = GREEN
        await h.wait(2)
        assert await h.shown() == RED
        await h.wait(1)
        assert h.player.media_image_hash != before
        assert h.cover._attr_image_last_updated != updated
        fetched = len(h.fetches)
        assert await h.shown() == GREEN
        assert len(h.fetches) == fetched  # served from the corrected cache
        # Neither time nor unrelated updates start another check.
        h.images[TV] = BLUE
        h.states[TV].attributes["media_position"] = 5
        await h.report()
        h.runtime.refresh()
        await h.wait(60)
        assert len(h.fetches) == fetched and not h.runtime._recheck_cancels
        assert await h.shown() == GREEN

    asyncio.run(scenario())


def test_recheck_with_the_same_or_no_picture_changes_nothing(house):
    async def scenario():
        h = house()
        await h.play("A", "Eins", RED)
        for title, late in (("Zwei", GREEN), ("Drei", None)):
            await h.play("A", title, GREEN)
            assert await h.shown() == GREEN
            before = h.player.media_image_hash
            h.images[TV] = late
            await h.wait(3)
            assert h.player.media_image_hash == before
            assert await h.shown() == GREEN

    asyncio.run(scenario())


def test_title_change_during_the_recheck_discards_its_result(house):
    async def scenario():
        h = house()
        await h.play("A", "Eins", RED)
        await h.play("A", "Zwei", RED)
        assert await h.shown() == RED

        def change():
            _, attributes = app("A", "Drei")
            h.states[TV] = state(TV, **attributes, entity_picture="/three")
            h.states[CLEAN] = state(CLEAN, **attributes)
            h.runtime.refresh()
            return GREEN

        h.images[TV] = change
        await h.wait(3)
        assert all(entry.data != GREEN for entry in h.cache._mem.values())
        assert len(h.runtime._recheck_cancels) == 1
        h.images[TV] = BLUE
        assert h.player.media_title == "Drei" and await h.shown() == BLUE

    asyncio.run(scenario())


def test_new_title_before_the_recheck_moves_it_and_stop_cancels_it(house):
    async def scenario():
        h = house()
        await h.play("A", "Eins", RED)
        assert not h.timers  # The first look after a start is no change.
        await h.play("A", "Zwei", RED)
        await h.wait(2)
        await h.play("A", "Drei", RED)
        assert len(h.timers) == 1
        await h.wait(2)
        assert h.fetches == []
        h.runtime._icon_task = None
        for name in ("stop_rotation", "_repair_cancel"):
            setattr(h.runtime, name, lambda: None)
        h.runtime.stop.__func__.__globals__["ir"] = SimpleNamespace(
            async_delete_issue=lambda *args: None
        )
        h.runtime._issue_id = "issue"
        h.runtime.stop()
        assert not h.timers

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "original, clean, reason",
    [
        (app("B"), app("B"), None),
        (app("B", app_name="App\u00a0B"), app("B", app_id=None), None),
        (app("A"), app("B"), "app_mismatch"),
        (("playing", {}), app("B"), "app_unknown"),
        (("playing", {}), ("playing", {}), None),
        (app("B"), app("B", held=True), "held"),
        (("unavailable", {}), app("B"), "original_inactive"),
        (None, app("B"), "original_inactive"),
        (app("B", media_content_id="1"), app("B", media_content_id="1"), None),
        (app("B", media_content_id="1"), app("B"), None),
        (
            app("B", media_content_id="1"),
            app("B", media_content_id="2", title_source="app"),
            "content_mismatch",
        ),
        # The ID from a viewing history is not the one the app reports.
        (
            app("B", media_content_id="1"),
            app("B", media_content_id="2", title_source="netflix"),
            None,
        ),
    ],
)
def test_picture_only_belongs_to_the_same_app_and_content(original, clean, reason):
    original, clean = (
        change and state(source, change[0], **change[1])
        for source, change in ((TV, original), (CLEAN, clean))
    )
    assert resolver["cover_rejection"](original, clean) == reason


def test_clean_source_follows_its_slot_and_is_optional():
    slots = _SLOTS.make_slots(
        ["b", "a", "c"], {}, {"a": 45}, {"a": "clean", "c": "c", "b": None}
    )
    assert slots == [
        {"source": "b", "control": None},
        {"source": "a", "control": None, "display_seconds": 45, "clean_source": "clean"},
        {"source": "c", "control": None},
    ]
    assert _SLOTS.settings_by_source(slots)["a"]["clean_source"] == "clean"


def test_diagnostics_explain_the_clean_source_without_private_data(house):
    async def scenario():
        h = house()
        await h.play("B", "Geheimer Titel", GREEN)
        await h.ghost("A", "Geheimer Geist", RED)
        await h.report((CLEAN, held("B", "Geheimer Titel")))
        await h.shown()
        diagnostics = load("diagnostics", **CONST)["async_get_config_entry_diagnostics"]
        result = await diagnostics(h.hass, h.entry)
        tv, music = result["slots"]
        assert tv["clean_source"] == CLEAN and tv["clean_source_used"]
        assert tv["cover_rejected"] == "held"
        assert tv["last_cover_rejection"].keys() == {"reason", "at"}
        assert music["clean_source"] is None and not music["clean_source_used"]
        assert result["options"]["slots"][0]["clean_source"] == CLEAN
        for private in ("Geheim", "proxy", "ghost", "cache="):
            assert private not in repr(result)
        await h.report((CLEAN, ("unavailable", {})))
        result = await diagnostics(h.hass, h.entry)
        assert not result["slots"][0]["clean_source_used"]

    asyncio.run(scenario())


POSTER = {"entity_picture": f"/api/media_player_proxy/{CLEAN}?cache=poster"}


def test_poster_of_the_clean_source_fills_a_missing_cover(house):
    async def scenario():
        h = house()
        h.images[CLEAN] = GREEN
        await h.report((TV, app("B")), (CLEAN, app("B", "Zwei")))
        # The title is there first, the poster follows a little later.
        assert await h.shown() == ICONS["app_b"]
        before = h.player.media_image_hash, h.cover._request_fingerprint()
        h.fetches.clear()
        await h.report((CLEAN, app("B", "Zwei", **POSTER)))
        assert h.player.media_image_hash != before[0]
        assert h.cover._request_fingerprint() != before[1]
        assert await h.shown() == GREEN
        assert h.runtime.cover_attributes["cover_origin"] == "source"
        # The original has no picture, so nothing is asked of it.
        assert h.fetches == [CLEAN]
        await h.wait(10)
        assert await h.shown() == GREEN
        assert h.fetches == [CLEAN]
        # A new title without a poster never keeps the old one.
        await h.report((CLEAN, app("B", "Drei")))
        assert await h.shown() == ICONS["app_b"]

    asyncio.run(scenario())


def test_picture_of_the_original_wins_and_a_failed_one_is_replaced_for_now(house):
    async def scenario():
        h = house()
        h.images[CLEAN] = GREEN
        await h.play("B", "Zwei", RED, **POSTER)
        assert await h.shown() == RED
        assert CLEAN not in h.fetches
        # The original offers a picture that cannot be loaded.
        h.images[TV] = None
        await h.report(
            (TV, app("B", "Drei", entity_picture="broken:")), (CLEAN, app("B", "Drei"))
        )
        assert await h.shown() == ICONS["app_b"]
        before = h.player.media_image_hash, h.cover._request_fingerprint()
        await h.report((CLEAN, app("B", "Drei", **POSTER)))
        assert h.player.media_image_hash != before[0]
        assert h.cover._request_fingerprint() != before[1]
        assert await h.shown() == GREEN
        # The poster is cached on its own and gives way to the original's cover.
        h.images[TV] = BLUE
        assert await h.shown() == BLUE

    asyncio.run(scenario())


def test_ghost_keeps_the_last_cover_before_it_uses_the_poster(house):
    async def scenario():
        h = house()
        h.images[CLEAN] = GREEN
        await h.play("B", "Zwei", BLUE, **POSTER)
        assert await h.shown() == BLUE
        await h.ghost("A", "Eins", RED)
        await h.report((CLEAN, app("B", "Zwei", "paused", held=True, **POSTER)))
        assert await h.shown() == BLUE
        # Without a cover from before, the poster belongs to the held title.
        h.runtime._matched_pictures.clear()
        h.cache._mem.clear()
        h.cover._last_image = None
        h.fetches.clear()
        h.runtime.refresh()
        assert await h.shown() == GREEN
        assert h.fetches == [CLEAN]

    asyncio.run(scenario())


def test_ghost_after_a_poster_keeps_the_poster(house):
    async def scenario():
        h = house()
        h.images[CLEAN] = GREEN
        await h.report((TV, app("B")), (CLEAN, app("B", "Zwei", **POSTER)))
        assert await h.shown() == GREEN
        await h.ghost("A", "Eins", RED)
        assert await h.shown() == GREEN
        await h.report((CLEAN, app("B", "Zwei", "paused", held=True, **POSTER)))
        assert await h.shown() == GREEN
        assert TV not in h.fetches
        assert not h.runtime._matched_pictures

    asyncio.run(scenario())


def test_broken_poster_falls_back_to_the_icon(house):
    async def scenario():
        h = house()
        h.images[CLEAN] = b"kaputt"
        await h.report((TV, app("B")), (CLEAN, app("B", "Zwei", **POSTER)))
        assert await h.shown() == ICONS["app_b"]
        assert h.cache._mem == {}

    asyncio.run(scenario())
