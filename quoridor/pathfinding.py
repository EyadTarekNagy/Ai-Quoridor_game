"""Breadth-first search over the board's blocked-edge bitmask (used for the path rule)."""
from functools import lru_cache

# Direction bits: a set bit means the edge in that direction cannot be crossed.
UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8


@lru_cache(maxsize=None)
def _neighbors(size):
    """For every cell, the (direction bit, neighbor index) pairs. Built once per board size."""
    table = []
    for i in range(size * size):
        r, c = divmod(i, size)
        steps = ((UP, r > 0, i - size), (DOWN, r < size - 1, i + size),
                 (LEFT, c > 0, i - 1), (RIGHT, c < size - 1, i + 1))
        table.append(tuple((bit, j) for bit, inside, j in steps if inside))
    return tuple(table)


def shortest_path(size, blocked, start, goal_row):
    """Shortest list of (row, col) from start to any square of goal_row, or [] if none.

    Pawns are ignored: the path rule concerns walls only.
    """
    neighbors = _neighbors(size)
    source = start[0] * size + start[1]
    parent = [-1] * (size * size)
    parent[source] = source
    queue = [source]
    for i in queue:  # the list grows while we iterate, which makes it a FIFO queue
        if i // size == goal_row:
            path = [i]
            while i != source:
                i = parent[i]
                path.append(i)
            return [divmod(j, size) for j in reversed(path)]
        walls = blocked[i]
        for bit, j in neighbors[i]:
            if parent[j] < 0 and not walls & bit:
                parent[j] = i
                queue.append(j)
    return []


def shortest_path_length(size, blocked, start, goal_row):
    """Number of steps to the goal row, or -1 if unreachable."""
    return len(shortest_path(size, blocked, start, goal_row)) - 1


def has_path(size, blocked, start, goal_row):
    return bool(shortest_path(size, blocked, start, goal_row))
