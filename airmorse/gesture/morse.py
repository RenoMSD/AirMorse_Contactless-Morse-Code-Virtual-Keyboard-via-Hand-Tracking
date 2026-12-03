"""International Morse lookup, buffer, and auto-commit."""

from dataclasses import dataclass

from airmorse.gesture.hand import DROP_SYMBOL
from airmorse.gesture.pinch import ENTER, INDEX_TIP, MIDDLE_TIP, PINKY_TIP, RING_TIP
from airmorse.gesture.telex import TelexProcessor

TAU_COMMIT_DEFAULT = 0.8
TAU_COMMIT_MIN = 0.5
TAU_COMMIT_MAX = 1.5

# ITU codes for A-Z and 0-9. Punctuation is intentionally absent.
MORSE: dict[str, str] = {
    ".-": "A",
    "-...": "B",
    "-.-.": "C",
    "-..": "D",
    ".": "E",
    "..-.": "F",
    "--.": "G",
    "....": "H",
    "..": "I",
    ".---": "J",
    "-.-": "K",
    ".-..": "L",
    "--": "M",
    "-.": "N",
    "---": "O",
    ".--.": "P",
    "--.-": "Q",
    ".-.": "R",
    "...": "S",
    "-": "T",
    "..-": "U",
    "...-": "V",
    ".--": "W",
    "-..-": "X",
    "-.--": "Y",
    "--..": "Z",
    "-----": "0",
    ".----": "1",
    "..---": "2",
    "...--": "3",
    "....-": "4",
    ".....": "5",
    "-....": "6",
    "--...": "7",
    "---..": "8",
    "----.": "9",
}

CHAR_TO_MORSE = {character: code for code, character in MORSE.items()}
DECODED_CHARS = frozenset(CHAR_TO_MORSE)
# Radio prosign AA. It is not a letter or digit in the table above.
NEWLINE_CODE = ".-.-"


def format_morse_signal(sequence: str) -> str:
    """Format raw '.' and '-' symbols into crisp, well-spaced '•' and '–' for UI display."""
    if not sequence:
        return "—"
    return "  ".join("•" if ch == "." else ("–" if ch == "-" else ch) for ch in sequence)


@dataclass(frozen=True, slots=True)
class MorseEvent:
    """One decoder outcome.

    symbol: a dot or dash was stored.
    char: a letter or digit was committed.
    replace: a Telex transformation replaced trailing character(s) of the current word.
    space: a space was committed.
    newline: a line break was committed; the cursor moves down without submitting.
    enter: the Enter key was committed; chat apps submit the message.
    backspace: a committed character should be deleted.
    pop: an uncommitted dot or dash was removed.
    error: the buffer was not in the dictionary and was discarded.
    """

    kind: str
    value: str = ""
    delete_count: int = 0
    source_key: str = ""


class MorseEngine:
    def __init__(
        self,
        tau_commit: float = TAU_COMMIT_DEFAULT,
        uppercase: bool = True,
        telex: bool = False,
    ) -> None:
        self.buffer = ""
        self.preview = ""
        self.uppercase = uppercase
        self._telex_enabled = bool(telex)
        self._telex = TelexProcessor()
        self._last_symbol_t: float | None = None
        self._tau_commit = TAU_COMMIT_DEFAULT
        self.tau_commit = tau_commit

    @property
    def telex(self) -> bool:
        return self._telex_enabled

    @telex.setter
    def telex(self, enabled: bool) -> None:
        self._telex_enabled = bool(enabled)
        if self._telex_enabled:
            self._telex.sync_from_preview(self.preview)
        else:
            self._telex.reset()

    @property
    def tau_commit(self) -> float:
        return self._tau_commit

    @tau_commit.setter
    def tau_commit(self, value: float) -> None:
        self._tau_commit = min(TAU_COMMIT_MAX, max(TAU_COMMIT_MIN, float(value)))

    def pending_char(self) -> str:
        """Return the character that the current buffer would commit to, or '' if empty."""
        if not self.buffer:
            return ""
        if self.buffer == NEWLINE_CODE:
            return "↵"
        ch = MORSE.get(self.buffer)
        if ch is None:
            return "?"
        if ch.isalpha() and not self.uppercase:
            return ch.lower()
        return ch

    def commit_progress(self, now: float) -> tuple[float, float]:
        """Return (remaining_seconds, progress_ratio_0_to_1) for the pending buffer."""
        if not self.buffer or self._last_symbol_t is None or self._tau_commit <= 0:
            return 0.0, 0.0
        elapsed = max(0.0, now - self._last_symbol_t)
        remaining = max(0.0, self._tau_commit - elapsed)
        ratio = min(1.0, elapsed / self._tau_commit)
        return remaining, ratio

    def on_finger(self, finger: int, now: float) -> list[MorseEvent]:
        if finger == INDEX_TIP:
            return self._push(".", now)
        if finger == MIDDLE_TIP:
            return self._push("-", now)
        if finger == RING_TIP:
            return self._space()
        if finger == PINKY_TIP:
            return self._backspace(now)
        if finger == ENTER:
            return self._enter()
        if finger == DROP_SYMBOL:
            # Only an uncommitted dot or dash; never delete typed text.
            return self._backspace(now) if self.buffer else []
        return []

    def poll(self, now: float) -> list[MorseEvent]:
        if not self.buffer or self._last_symbol_t is None:
            return []
        if now - self._last_symbol_t < self.tau_commit:
            return []
        return self._commit()

    def cancel_pending(self) -> None:
        """Drop an unfinished dot or dash sequence without committing it."""
        self.buffer = ""
        self._last_symbol_t = None

    def _push(self, symbol: str, now: float) -> list[MorseEvent]:
        self.buffer += symbol
        self._last_symbol_t = now
        return [MorseEvent("symbol", symbol)]

    def _commit(self) -> list[MorseEvent]:
        sequence = self.buffer
        self.buffer = ""
        self._last_symbol_t = None
        if not sequence:
            return []
        if sequence == NEWLINE_CODE:
            self.preview += "\n"
            self._telex.reset()
            return [MorseEvent("newline", "\n")]
        character = MORSE.get(sequence)
        if character is None:
            return [MorseEvent("error", sequence)]
        if character.isalpha() and not self.uppercase:
            character = character.lower()
        if self._telex_enabled:
            if not self.preview.endswith(self._telex.word):
                self._telex.sync_from_preview(self.preview)
            diff = self._telex.feed(character)
            if diff.delete_count:
                self.preview = self.preview[: -diff.delete_count]
            self.preview += diff.insert_text
            if diff.transformed:
                return [
                    MorseEvent(
                        "replace",
                        diff.insert_text,
                        delete_count=diff.delete_count,
                        source_key=character.upper(),
                    )
                ]
            return [MorseEvent("char", diff.insert_text)]
        self.preview += character
        return [MorseEvent("char", character)]

    def _space(self) -> list[MorseEvent]:
        events: list[MorseEvent] = []
        if self.buffer:
            events.extend(self._commit())
            if events and events[-1].kind in {"error", "newline"}:
                return events
        self.preview += " "
        self._telex.reset()
        events.append(MorseEvent("space", " "))
        return events

    def _enter(self) -> list[MorseEvent]:
        events: list[MorseEvent] = []
        if self.buffer:
            events.extend(self._commit())
            if events and events[-1].kind == "error":
                return events
        self.preview += "\n"
        self._telex.reset()
        events.append(MorseEvent("enter", "\n"))
        return events

    def _backspace(self, now: float) -> list[MorseEvent]:
        if self.buffer:
            removed = self.buffer[-1]
            self.buffer = self.buffer[:-1]
            self._last_symbol_t = now if self.buffer else None
            return [MorseEvent("pop", removed)]
        removed = self.preview[-1] if self.preview else ""
        if self.preview:
            self.preview = self.preview[:-1]
        if self._telex_enabled:
            self._telex.sync_from_preview(self.preview)
        return [MorseEvent("backspace", removed)]
