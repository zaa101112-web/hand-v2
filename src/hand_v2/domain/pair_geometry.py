"""Pose evidence for two-hand commands; independent of the single-hand classifier."""
from dataclasses import dataclass

from .features import angle, distance


@dataclass(frozen=True, slots=True)
class PairHand:
    hand_id: str
    center: tuple[float, float]
    size: float
    pinch_ratio: float
    zoom_shape: bool
    fist: bool
    fist_borderline: bool
    image_size: float


def describe_pair_hand(hand, width, height):
    p = tuple((v.x * width, v.y * height, v.z * width) for v in hand.landmarks)
    # Width alone collapses when a palm turns. Both spans use the same 3D units
    # as the fingertip distance; the separate image gate still rejects tiny hands.
    spans = ((p[5], p[17]), (p[0], p[9]))
    image_size = max(distance(a[:2], b[:2]) for a, b in spans)
    if image_size < 20:
        return None
    size = max(distance(a, b) for a, b in spans)
    joints = [(angle(p[b], p[b+1], p[b+2]), angle(p[b+1], p[b+2], p[b+3]))
              for b in (5, 9, 13, 17)]
    curled = [pip is not None and dip is not None and
              (pip <= 120 or (pip <= 145 and pip + dip <= 285)) for pip, dip in joints]
    # OK/pinch uses at least two clearly raised supporting fingers. A closed
    # fist with adjacent thumb/index tips must never become a zoom candidate.
    supporting = sum(pip is not None and dip is not None and pip >= 150 and dip >= 145
                     for pip, dip in joints[1:])
    # Only a fourth, still-bent finger may briefly wobble after a proven fist.
    # This cannot start or confirm an action.
    borderline = sum(curled) >= 3 and all(folded or
        (pip is not None and dip is not None and pip <= 155 and pip + dip <= 305)
        for folded, (pip, dip) in zip(curled, joints))
    center = tuple(sum(p[i][axis] for i in (0, 5, 9, 13, 17)) / 5 for axis in (0, 1))
    return PairHand(hand.hand_id, center, size, distance(p[4], p[8]) / size,
                    supporting >= 2, all(curled), borderline, image_size)
