"""Standard Vietnamese Telex input processor for AirMorse."""

from __future__ import annotations

from dataclasses import dataclass

# Base vowel -> shape -> 6 tone forms: (none, sac/s, huyen/f, hoi/r, nga/x, nang/j)
_VOWEL_FORMS: dict[tuple[str, str], str] = {
    ("a", ""): "aáàảãạ",
    ("a", "breve"): "ăắằẳẵặ",
    ("a", "circ"): "âấầẩẫậ",
    ("e", ""): "eéèẻẽẹ",
    ("e", "circ"): "êếềểễệ",
    ("i", ""): "iíìỉĩị",
    ("o", ""): "oóòỏõọ",
    ("o", "circ"): "ôốồổỗộ",
    ("o", "horn"): "ơớờởỡợ",
    ("u", ""): "uúùủũụ",
    ("u", "horn"): "ưứừửữự",
    ("y", ""): "yýỳỷỹỵ",
}

TONE_KEYS: dict[str, int] = {
    "s": 1,  # sắc
    "f": 2,  # huyền
    "r": 3,  # hỏi
    "x": 4,  # ngã
    "j": 5,  # nặng
}

# Build reverse lookup: any Vietnamese vowel char -> (base_lower, shape, tone_index, is_upper)
_VOWEL_INFO: dict[str, tuple[str, str, int, bool]] = {}
for (_base, _shape), _forms in _VOWEL_FORMS.items():
    for _tone, _ch in enumerate(_forms):
        _VOWEL_INFO[_ch] = (_base, _shape, _tone, False)
        _VOWEL_INFO[_ch.upper()] = (_base, _shape, _tone, True)

# Complete set of typeable Vietnamese + ASCII alphanumeric characters (for KeyInjector validation)
VIETNAMESE_LETTERS: frozenset[str] = frozenset(
    set(_VOWEL_INFO.keys())
    | set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
    | {"đ", "Đ"}
)
TELEX_TYPEABLE_CHARS: frozenset[str] = VIETNAMESE_LETTERS | frozenset("0123456789")

_VALID_ONSETS: frozenset[str] = frozenset(
    {
        "",
        "b", "c", "ch", "d", "đ", "g", "gh", "gi", "h",
        "k", "kh", "l", "m", "n", "ng", "ngh", "nh",
        "p", "ph", "q", "qu", "r", "s", "t", "th", "tr", "v", "x",
    }
)

_VALID_CODAS: frozenset[str] = frozenset(
    {"", "c", "ch", "m", "n", "ng", "nh", "p", "t"}
)

_MAX_SYLLABLE_LEN = 8


def _make_vowel(base: str, shape: str, tone: int, upper: bool) -> str:
    ch = _VOWEL_FORMS[(base, shape)][tone]
    return ch.upper() if upper else ch


def _is_vowel(ch: str) -> bool:
    return ch in _VOWEL_INFO


def _base_char(ch: str) -> str:
    if ch in _VOWEL_INFO:
        return _VOWEL_INFO[ch][0]
    low = ch.lower()
    return "d" if low == "đ" else low


def _set_char(word: str, index: int, replacement: str) -> str:
    return word[:index] + replacement + word[index + 1 :]


def _split_syllable(word: str) -> tuple[str, list[int], str] | None:
    """Split a candidate Vietnamese syllable into (onset_lower, vowel_indices, coda_lower).

    Returns None if the word cannot be a valid Vietnamese syllable structure
    (e.g. non-alphabetic, too long, non-contiguous vowels, or invalid onset/coda).
    """
    if not word or len(word) > _MAX_SYLLABLE_LEN or not word.isalpha():
        return None

    # Find first and last vowel positions
    vowel_positions = [i for i, ch in enumerate(word) if _is_vowel(ch)]
    if not vowel_positions:
        return None

    first_v = vowel_positions[0]
    last_v = vowel_positions[-1]
    # Vowel cluster must be contiguous
    if last_v - first_v + 1 != len(vowel_positions):
        return None

    onset = word[:first_v].lower()
    coda = word[last_v + 1 :].lower()

    # Handle 'qu' onset when followed by at least one more vowel (e.g., qua, quy, quốc)
    if onset == "q" and len(vowel_positions) >= 2 and _base_char(word[vowel_positions[0]]) == "u":
        _, u_shape, u_tone, _ = _VOWEL_INFO[word[vowel_positions[0]]]
        if u_shape == "" and u_tone == 0:
            onset = "qu"
            vowel_positions = vowel_positions[1:]
    # Handle 'gi' onset when followed by at least one more vowel (e.g., gia, giờ, giải, giữ)
    elif onset == "g" and len(vowel_positions) >= 2 and _base_char(word[vowel_positions[0]]) == "i":
        _, i_shape, i_tone, _ = _VOWEL_INFO[word[vowel_positions[0]]]
        if i_shape == "" and i_tone == 0:
            onset = "gi"
            vowel_positions = vowel_positions[1:]

    if onset not in _VALID_ONSETS or coda not in _VALID_CODAS:
        return None
    if len(vowel_positions) > 3:
        return None

    return onset, vowel_positions, coda


def _choose_tone_index(word: str, vowel_positions: list[int], has_coda: bool) -> int:
    """Return the index in `word` where the Vietnamese tone mark should be placed."""
    if len(vowel_positions) == 1:
        return vowel_positions[0]

    # Check for modified vowels (â, ă, ê, ô, ơ, ư)
    modified = [idx for idx in vowel_positions if _VOWEL_INFO[word[idx]][1] != ""]
    if len(modified) == 1:
        return modified[0]
    if len(modified) >= 2:
        # e.g. 'ươ' (nước, người, rượu) -> tone always on 'ơ' (the 2nd modified vowel)
        for idx in modified:
            base, shape, _, _ = _VOWEL_INFO[word[idx]]
            if base == "o" and shape == "horn":
                return idx
        return modified[-1]

    # 3 plain vowels (oai, oay, uai, uay, uya, uyu) -> middle vowel
    if len(vowel_positions) == 3:
        return vowel_positions[1]

    # 2 plain vowels: closed syllable -> 2nd vowel; open syllable -> 1st vowel
    if has_coda:
        return vowel_positions[1]
    return vowel_positions[0]


def _extract_tone(word: str, vowel_positions: list[int]) -> tuple[str, int]:
    """Strip any tone from the vowel cluster and return (toneless_word, tone_index)."""
    found_tone = 0
    chars = list(word)
    for idx in vowel_positions:
        base, shape, tone, upper = _VOWEL_INFO[chars[idx]]
        if tone != 0:
            found_tone = tone
            chars[idx] = _make_vowel(base, shape, 0, upper)
    return "".join(chars), found_tone


def _apply_tone_to_word(word: str, vowel_positions: list[int], has_coda: bool, tone: int) -> str:
    """Place `tone` (0..5) on the appropriate vowel in `word`."""
    clean, _ = _extract_tone(word, vowel_positions)
    if tone == 0:
        return clean
    target = _choose_tone_index(clean, vowel_positions, has_coda)
    base, shape, _, upper = _VOWEL_INFO[clean[target]]
    return _set_char(clean, target, _make_vowel(base, shape, tone, upper))


def _rebalance_tone(word: str) -> str:
    """Re-position an existing tone mark if adding a coda or modifier shifted the target vowel."""
    # If tone was placed on 'i' in 'gi' or 'u' in 'qu' before a following vowel was typed,
    # strip it off the onset vowel so 'gi'/'qu' can be parsed as an onset and tone moves to the main vowel.
    if len(word) >= 3 and word[0].lower() in ("g", "q") and _is_vowel(word[1]) and _is_vowel(word[2]):
        base, shape, tone, upper = _VOWEL_INFO[word[1]]
        is_gi = word[0].lower() == "g" and base == "i" and shape == ""
        is_qu = word[0].lower() == "q" and base == "u" and shape == ""
        if (is_gi or is_qu) and tone != 0:
            stripped = _set_char(word, 1, _make_vowel(base, "", 0, upper))
            parsed = _split_syllable(stripped)
            if parsed is not None:
                _, vowel_positions, coda = parsed
                return _apply_tone_to_word(stripped, vowel_positions, bool(coda), tone)

    parsed = _split_syllable(word)
    if parsed is None:
        return word
    _, vowel_positions, coda = parsed
    clean, tone = _extract_tone(word, vowel_positions)
    if tone == 0:
        return word
    return _apply_tone_to_word(clean, vowel_positions, bool(coda), tone)


def _auto_horn_uo(word: str) -> str:
    """Convert 'ưo' to 'ươ' once the syllable continues with a coda, vowel, or tone."""
    parsed = _split_syllable(word)
    if parsed is None:
        return word
    _, vowel_positions, _ = parsed
    for pos_i in range(len(vowel_positions) - 1):
        i1 = vowel_positions[pos_i]
        i2 = vowel_positions[pos_i + 1]
        b1, s1, _, _ = _VOWEL_INFO[word[i1]]
        b2, s2, t2, u2 = _VOWEL_INFO[word[i2]]
        if b1 == "u" and s1 == "horn" and b2 == "o" and s2 == "":
            word = _set_char(word, i2, _make_vowel("o", "horn", t2, u2))
            return _rebalance_tone(word)
    return word


@dataclass(frozen=True, slots=True)
class TelexDiff:
    """Minimal edit to transform the old word into the new word."""

    word: str
    delete_count: int
    insert_text: str
    transformed: bool


def compute_diff(old_word: str, new_word: str) -> TelexDiff:
    """Compute minimal (delete_count, insert_text) from `old_word` to `new_word`."""
    common = 0
    limit = min(len(old_word), len(new_word))
    while common < limit and old_word[common] == new_word[common]:
        common += 1
    delete_count = len(old_word) - common
    insert_text = new_word[common:]
    transformed = delete_count > 0 or (len(insert_text) == 1 and insert_text not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
    return TelexDiff(
        word=new_word,
        delete_count=delete_count,
        insert_text=insert_text,
        transformed=transformed,
    )


class TelexProcessor:
    """Stateful per-word Vietnamese Telex composer."""

    def __init__(self) -> None:
        self._word = ""
        self._standalone_w_idx: int | None = None

    @property
    def word(self) -> str:
        return self._word

    def reset(self) -> None:
        self._word = ""
        self._standalone_w_idx = None

    def sync_from_preview(self, preview: str) -> None:
        """Sync current active word from the trailing non-whitespace token in preview."""
        if not preview or preview[-1].isspace():
            self.reset()
            return
        idx = len(preview)
        while idx > 0 and not preview[idx - 1].isspace():
            idx -= 1
        self._word = preview[idx:]
        if self._standalone_w_idx is not None and self._standalone_w_idx >= len(self._word):
            self._standalone_w_idx = None

    def feed(self, ch: str) -> TelexDiff:
        """Process one newly committed ASCII character and return the minimal diff."""
        old_word = self._word
        if not ch or len(ch) != 1 or not ch.isalpha():
            # Digits or other non-letters break the active Telex word
            new_word = old_word + ch
            self.reset()
            return TelexDiff(word=new_word, delete_count=0, insert_text=ch, transformed=False)

        low = ch.lower()
        new_word = self._transform(old_word, ch, low)
        self._word = new_word
        return compute_diff(old_word, new_word)

    def _transform(self, word: str, ch: str, low: str) -> str:
        # 1. 'dd' -> 'đ' (and undo 'đ' + 'd' -> 'dd') on initial d/đ
        if low == "d" and word:
            first = word[0]
            if first in ("d", "D"):
                # Allow adjacent 'dd' or free-style 'd...d' when word is a valid partial/full syllable
                if len(word) == 1 or _split_syllable(word) is not None:
                    replacement = "Đ" if first.isupper() else "đ"
                    return replacement + word[1:]
            elif first in ("đ", "Đ"):
                if len(word) == 1 or _split_syllable(word) is not None:
                    restored = "D" if first.isupper() else "d"
                    return restored + word[1:] + ch

        # 2. 'w' -> horn/breve ('ă', 'ơ', 'ư', 'ươ') or standalone 'ư'
        if low == "w":
            result = self._apply_w(word, ch)
            if result is not None:
                return result

        # 3. Circumflex double-vowel modifiers: 'aa' -> 'â', 'ee' -> 'ê', 'oo' -> 'ô'
        if low in ("a", "e", "o") and word:
            result = self._apply_circumflex(word, ch, low)
            if result is not None:
                return result

        # 4. Tone marks: s, f, r, x, j
        if low in TONE_KEYS and word:
            result = self._apply_tone(word, ch, TONE_KEYS[low])
            if result is not None:
                return result

        # 5. Remove tone: 'z'
        if low == "z" and word:
            parsed = _split_syllable(word)
            if parsed is not None:
                _, vowel_positions, _ = parsed
                clean, tone = _extract_tone(word, vowel_positions)
                if tone != 0:
                    return clean

        # 6. Plain append + auto-horn 'ưo' on non-'o'/'w' continuation + dynamic tone rebalancing
        appended = word + ch
        if low not in ("w", "o"):
            appended = _auto_horn_uo(appended)
        return _rebalance_tone(appended)

    def _apply_circumflex(self, word: str, ch: str, target_base: str) -> str | None:
        parsed = _split_syllable(word)
        if parsed is None:
            return None
        _, vowel_positions, _ = parsed

        # Find matching vowel (search right-to-left)
        for idx in reversed(vowel_positions):
            base, shape, tone, upper = _VOWEL_INFO[word[idx]]
            if base != target_base:
                continue
            if shape == "circ":
                # Double-key undo: restore plain vowel (keeping tone) and append literal key
                restored = _set_char(word, idx, _make_vowel(base, "", tone, upper))
                return restored + ch
            # Apply circumflex (also switches from breve/horn if any, e.g., ă + a -> â)
            updated = _set_char(word, idx, _make_vowel(base, "circ", tone, upper))
            return _rebalance_tone(updated)
        return None

    def _apply_w(self, word: str, ch: str) -> str | None:
        # Standalone 'w' -> 'ư' when word is empty or consists only of a valid onset
        if not word or (word.isalpha() and word.lower() in _VALID_ONSETS):
            # Avoid turning 'q' alone into 'qư' (invalid Vietnamese); allow standard onsets
            if word.lower() != "q":
                self._standalone_w_idx = len(word)
                return word + ("Ư" if ch.isupper() else "ư")

        parsed = _split_syllable(word)
        if parsed is None:
            return None
        _, vowel_positions, coda = parsed

        # Check undo of standalone 'w' -> 'ư' (e.g. 'w' -> 'ư', 'ww' -> 'w'; 'tw' -> 'tư', 'tww' -> 'tw')
        if (
            self._standalone_w_idx is not None
            and len(vowel_positions) == 1
            and vowel_positions[0] == self._standalone_w_idx
        ):
            idx = vowel_positions[0]
            base, shape, tone, upper = _VOWEL_INFO[word[idx]]
            if base == "u" and shape == "horn" and tone == 0:
                self._standalone_w_idx = None
                w_char = "W" if upper else "w"
                return word[:idx] + w_char + word[idx + 1 :]

        # Build sequence of (idx, base, shape, tone, upper) for the vowel cluster
        v_info = [(idx, *_VOWEL_INFO[word[idx]]) for idx in vowel_positions]

        # Special pair: 'uo' -> 'ươ' (and undo 'ươ' -> 'uo' + 'w')
        for pos_i in range(len(v_info) - 1):
            i1, b1, s1, t1, u1 = v_info[pos_i]
            i2, b2, s2, t2, u2 = v_info[pos_i + 1]
            if b1 == "u" and b2 == "o":
                if s1 == "horn" and s2 == "horn":
                    # Undo both horns and append 'w'
                    w1 = _set_char(word, i1, _make_vowel("u", "", t1, u1))
                    w2 = _set_char(w1, i2, _make_vowel("o", "", t2, u2))
                    return w2 + ch
                w1 = _set_char(word, i1, _make_vowel("u", "horn", t1, u1))
                w2 = _set_char(w1, i2, _make_vowel("o", "horn", t2, u2))
                return _rebalance_tone(w2)

        # Special pair: 'oa' -> 'oă' (e.g. 'hoặc', 'xoăn', 'loăng')
        for pos_i in range(len(v_info) - 1):
            i1, b1, s1, _, _ = v_info[pos_i]
            i2, b2, s2, t2, u2 = v_info[pos_i + 1]
            if b1 == "o" and s1 == "" and b2 == "a":
                if s2 == "breve":
                    restored = _set_char(word, i2, _make_vowel("a", "", t2, u2))
                    return restored + ch
                updated = _set_char(word, i2, _make_vowel("a", "breve", t2, u2))
                return _rebalance_tone(updated)

        # Special pair: 'ua' -> 'ưa' (e.g. 'mưa', 'cửa', 'chưa', 'sữa')
        for pos_i in range(len(v_info) - 1):
            i1, b1, s1, t1, u1 = v_info[pos_i]
            i2, b2, s2, _, _ = v_info[pos_i + 1]
            if b1 == "u" and b2 == "a" and s2 == "":
                if s1 == "horn":
                    restored = _set_char(word, i1, _make_vowel("u", "", t1, u1))
                    return restored + ch
                updated = _set_char(word, i1, _make_vowel("u", "horn", t1, u1))
                return _rebalance_tone(updated)

        # General single-vowel horn/breve: search right-to-left for a/o/u
        for idx, base, shape, tone, upper in reversed(v_info):
            if base == "a":
                if shape == "breve":
                    return _set_char(word, idx, _make_vowel("a", "", tone, upper)) + ch
                return _rebalance_tone(_set_char(word, idx, _make_vowel("a", "breve", tone, upper)))
            if base in ("o", "u"):
                if shape == "horn":
                    return _set_char(word, idx, _make_vowel(base, "", tone, upper)) + ch
                return _rebalance_tone(_set_char(word, idx, _make_vowel(base, "horn", tone, upper)))

        return None

    def _apply_tone(self, word: str, ch: str, new_tone: int) -> str | None:
        word = _auto_horn_uo(word)
        parsed = _split_syllable(word)
        if parsed is None:
            return None
        _, vowel_positions, coda = parsed
        clean, current_tone = _extract_tone(word, vowel_positions)
        if current_tone == new_tone:
            # Double-key undo: remove tone and append literal key
            return clean + ch
        return _apply_tone_to_word(clean, vowel_positions, bool(coda), new_tone)
