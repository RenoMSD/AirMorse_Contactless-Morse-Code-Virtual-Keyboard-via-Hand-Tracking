"""Turn per-frame pinch and pose readings into the tokens the app consumes."""

from airmorse.gesture.fsm import GestureFSM
from airmorse.gesture.pinch import ENTER, INDEX_TIP, MIDDLE_TIP, PinchResult
from airmorse.gesture.thumb import ThumbGesture

# Not a landmark. Drop the dot or dash that was just typed by accident.
DROP_SYMBOL = -4
# Closing the hand into a fist often brushes the thumb past the index or
# middle tip a moment before the fist is recognised. A pinch that close to
# the start of the fist is treated as part of the fist, not as a symbol.
STRAY_WINDOW_S = 0.4


class HandGestures:
    def __init__(self, fsm: GestureFSM | None = None, thumb: ThumbGesture | None = None) -> None:
        self.fsm = fsm if fsm is not None else GestureFSM()
        self.thumb = thumb if thumb is not None else ThumbGesture()
        self._last_pinch: tuple[int, float] | None = None

    def update(self, pinch: PinchResult | None, pose: int | None, now: float) -> list[int]:
        tokens: list[int] = []
        # A folded hand (fist or like) can put the thumb near a fingertip;
        # never read that as a pinch.
        token = self.fsm.update(pinch if pose is None else None, now)
        if token is not None:
            self._last_pinch = (token, now)
            tokens.append(token)
        held = self.thumb.update(pose, now)
        if held is not None:
            if held == ENTER and self._stray_pinch_before_fist():
                tokens.append(DROP_SYMBOL)
            self._last_pinch = None
            tokens.append(held)
        return tokens

    def _stray_pinch_before_fist(self) -> bool:
        if self._last_pinch is None or self.thumb.since is None:
            return False
        finger, stamp = self._last_pinch
        return finger in (INDEX_TIP, MIDDLE_TIP) and stamp >= self.thumb.since - STRAY_WINDOW_S
