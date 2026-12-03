from airmorse.gesture.hand import DROP_SYMBOL, HandGestures
from airmorse.gesture.morse import MorseEngine, MorseEvent
from airmorse.gesture.pinch import ENTER, INDEX_TIP, RING_TIP, classify_pinch
from tests.support import synthetic_hand

PINCH_INDEX = classify_pinch(synthetic_hand(INDEX_TIP, 0.10, 0.55))
PINCH_RING = classify_pinch(synthetic_hand(RING_TIP, 0.10, 0.55))
OPEN = classify_pinch(synthetic_hand(None, 0.55, 0.55))


def _close_into_fist(gestures: HandGestures, start: float) -> list[int]:
    tokens = []
    clock = start
    while clock <= start + 0.5:
        tokens += gestures.update(OPEN, ENTER, clock)
        clock += 1 / 30
    return tokens


def test_index_brushed_while_closing_the_fist_is_dropped():
    gestures = HandGestures()
    assert gestures.update(PINCH_INDEX, None, 0.00) == [INDEX_TIP]
    assert _close_into_fist(gestures, 0.10) == [DROP_SYMBOL, ENTER]


def test_a_deliberate_dot_well_before_the_fist_is_kept():
    gestures = HandGestures()
    assert gestures.update(PINCH_INDEX, None, 0.00) == [INDEX_TIP]
    assert gestures.update(OPEN, None, 0.20) == []
    assert _close_into_fist(gestures, 0.60) == [ENTER]


def test_space_or_delete_before_the_fist_is_never_dropped():
    gestures = HandGestures()
    assert gestures.update(PINCH_RING, None, 0.00) == [RING_TIP]
    assert _close_into_fist(gestures, 0.10) == [ENTER]


def test_engine_drops_only_the_pending_symbol():
    engine = MorseEngine()
    engine.on_finger(INDEX_TIP, 0.0)
    engine.on_finger(INDEX_TIP, 0.2)
    assert engine.on_finger(DROP_SYMBOL, 0.4) == [MorseEvent("pop", ".")]
    assert engine.buffer == "."
    engine.cancel_pending()
    engine.preview = "AB"
    assert engine.on_finger(DROP_SYMBOL, 1.0) == []
    assert engine.preview == "AB"
