import pytest

from airmorse.config import AppConfig, load_config, save_config
from airmorse.gesture.morse import CHAR_TO_MORSE, MorseEngine, MorseEvent, format_morse_signal
from airmorse.gesture.pinch import INDEX_TIP, MIDDLE_TIP, PINKY_TIP, RING_TIP
from airmorse.gesture.telex import TelexProcessor
from airmorse.output.audio import sound_key
from airmorse.output.injector import KeyInjector


def _type_telex(raw: str) -> str:
    """Feed a full ASCII string (possibly multi-word) through TelexProcessor."""
    proc = TelexProcessor()
    out = ""
    for ch in raw:
        if ch.isspace():
            proc.reset()
            out += ch
            continue
        diff = proc.feed(ch)
        if diff.delete_count:
            out = out[: -diff.delete_count]
        out += diff.insert_text
    return out


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        # Basic character modifiers
        ("aa", "â"),
        ("aw", "ă"),
        ("ee", "ê"),
        ("oo", "ô"),
        ("ow", "ơ"),
        ("uw", "ư"),
        ("dd", "đ"),
        ("uow", "ươ"),
        ("w", "ư"),
        ("tw", "tư"),
        ("ngw", "ngư"),
        # Tones and tone removal
        ("as", "á"),
        ("af", "à"),
        ("ar", "ả"),
        ("ax", "ã"),
        ("aj", "ạ"),
        ("tasf", "tà"),
        ("tieengsz", "tiêng"),
        ("tiengz", "tiengz"),
        # Double-key undo
        ("aaa", "aa"),
        ("eee", "ee"),
        ("ooo", "oo"),
        ("ddd", "dd"),
        ("aww", "aw"),
        ("oww", "ow"),
        ("uww", "uw"),
        ("uoww", "uow"),
        ("ww", "w"),
        ("tww", "tw"),
        ("tass", "tas"),
        ("heff", "hef"),
        # Real Vietnamese words & free-style typing orders
        ("xin chaof", "xin chào"),
        ("tieengs vieetj", "tiếng việt"),
        ("tiengse", "tiếng"),
        ("tienges", "tiếng"),
        ("vietej", "việt"),
        ("nguowif", "người"),
        ("nguoiwf", "người"),
        ("nguwowif", "người"),
        ("ngwoif", "người"),
        ("dduwowcj", "được"),
        ("duocwjd", "được"),
        ("khoong", "không"),
        ("khongo", "không"),
        ("quoocs", "quốc"),
        ("quocos", "quốc"),
        ("giuwx", "giữ"),
        ("giair", "giải"),
        ("gif", "gì"),
        ("gifa", "già"),
        ("qusa", "quá"),
        ("toasn", "toán"),
        ("hoacwj", "hoặc"),
        ("xoanw", "xoăn"),
        ("cuawr", "cửa"),
        ("muaw", "mưa"),
        ("ruouwj", "rượu"),
        ("ruowuj", "rượu"),
        ("chuyeenj", "chuyện"),
        ("khuyur", "khuỷu"),
        ("banf phims", "bàn phím"),
        ("giuowngf", "giường"),
        ("nghieengs", "nghiếng"),
        # Uppercase and Title Case
        ("Xin Chaof", "Xin Chào"),
        ("TIEENGS VIEETJ", "TIẾNG VIỆT"),
        ("Dd", "Đ"),
        ("DD", "Đ"),
        ("Aa", "Â"),
        ("W", "Ư"),
        # Non-Vietnamese / English / digits stay safe
        ("hello", "hello"),
        ("computer", "computer"),
        ("add", "add"),
        ("zoo", "zoo"),
        ("a1s", "a1s"),
    ],
)
def test_telex_processor_words(typed: str, expected: str):
    assert _type_telex(typed) == expected


def _drive_morse(engine: MorseEngine, text: str) -> list[MorseEvent]:
    all_events: list[MorseEvent] = []
    clock = 0.0
    for ch in text:
        if ch == " ":
            all_events.extend(engine.on_finger(RING_TIP, clock))
            clock += 0.2
            continue
        code = CHAR_TO_MORSE[ch.upper()]
        for sym in code:
            finger = INDEX_TIP if sym == "." else MIDDLE_TIP
            all_events.extend(engine.on_finger(finger, clock))
            clock += 0.05
        clock += engine.tau_commit + 0.05
        all_events.extend(engine.poll(clock))
    return all_events


def test_morse_engine_telex_end_to_end_and_injector():
    class FakeBackend:
        def __init__(self) -> None:
            self.text = ""

        def type_text(self, text: str) -> None:
            self.text += text

        def tap_space(self) -> None:
            self.text += " "

        def tap_backspace(self) -> None:
            self.text = self.text[:-1]

        def tap_enter(self) -> None:
            self.text += "\n"

        def tap_newline(self) -> None:
            self.text += "\n"

    engine = MorseEngine(tau_commit=0.5, uppercase=False, telex=True)
    backend = FakeBackend()
    injector = KeyInjector(backend=backend)
    injector.enabled = True

    events = _drive_morse(engine, "xin chaof tieengs vieetj")
    for ev in events:
        injector.apply(ev)

    assert engine.preview == "xin chào tiếng việt"
    assert backend.text == "xin chào tiếng việt"

    # Backspace deletes last char and keeps editing seamlessly
    bs = engine.on_finger(PINKY_TIP, 100.0)
    for ev in bs:
        injector.apply(ev)
    assert engine.preview == "xin chào tiếng việ"
    assert backend.text == "xin chào tiếng việ"


def test_injector_replace_validation_and_audio():
    class FakeKeys:
        def __init__(self) -> None:
            self.events = []

        def type_text(self, text: str) -> None:
            self.events.append(("type", text))

        def tap_backspace(self) -> None:
            self.events.append(("backspace",))

    fake = FakeKeys()
    injector = KeyInjector(backend=fake)
    injector.enabled = True

    ev = MorseEvent("replace", "ếng", delete_count=3, source_key="S")
    assert sound_key(ev) == "click"
    assert injector.apply(ev) is True
    assert fake.events == [
        ("backspace",),
        ("backspace",),
        ("backspace",),
        ("type", "ếng"),
    ]

    # Rejects control characters or oversized delete_count
    assert injector.apply(MorseEvent("replace", "á\n", delete_count=1)) is False
    assert injector.apply(MorseEvent("replace", "á", delete_count=-1)) is False
    assert injector.apply(MorseEvent("replace", "á", delete_count=99)) is False
    assert injector.apply(MorseEvent("replace", "", delete_count=0)) is False


def test_config_persists_telex_flag(tmp_path):
    path = tmp_path / "config.json"
    save_config(path, AppConfig(telex=True))
    loaded = load_config(path)
    assert loaded.telex is True


def test_format_morse_signal_is_spaced_and_distinct():
    formatted = format_morse_signal(".-.")
    assert formatted == "•  –  •"
    assert format_morse_signal("-----") == "–  –  –  –  –"
    assert format_morse_signal("") == "—"
