"""Zobrist hashing and a bounded transposition table."""
import random
from functools import lru_cache

EXACT, LOWER, UPPER = 0, 1, 2


@lru_cache(maxsize=None)
def _key(*feature):
    """A fixed pseudo-random 64-bit number for each board feature."""
    return random.Random(repr(feature)).getrandbits(64)


def zobrist_hash(board):
    value = _key("turn", board.current_player)
    for player in (0, 1):
        value ^= _key("pawn", player, board.pawns[player])
        value ^= _key("left", player, board.walls_left[player])
    for orientation, r, c, _ in board.placed_walls:
        value ^= _key("wall", orientation, r, c)
    return value


class TranspositionTable:
    def __init__(self, max_entries=200_000):
        self.max_entries = max_entries
        self.entries = {}

    def get(self, key):
        return self.entries.get(key)

    def store(self, key, depth, score, flag, move):
        if len(self.entries) >= self.max_entries:
            self.entries.clear()  # simple replacement policy
        self.entries[key] = (depth, score, flag, move)
