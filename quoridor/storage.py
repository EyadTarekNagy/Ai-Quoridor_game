"""Save and load games as JSON by replaying the recorded moves."""
import json

from quoridor.board import Move, QuoridorBoard


def save_game(path, board, settings=None):
    data = {
        "size": board.size,
        "walls": board.walls_per_player,
        "moves": [entry[0].to_dict() for entry in board.history],
        "redo": [move.to_dict() for move in board.redo_stack],
        "settings": settings or {},
    }
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def load_game(path):
    """Return (board, settings). Raises ValueError for unreadable or illegal saves."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        board = QuoridorBoard(int(data["size"]), int(data["walls"]))
        for item in data["moves"]:
            ok, reason = board.apply_move(Move.from_dict(item))
            if not ok:
                raise ValueError(reason)
        board.redo_stack = [Move.from_dict(item) for item in data.get("redo", [])]
        return board, data.get("settings", {})
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Could not load this save file: {error}") from error
