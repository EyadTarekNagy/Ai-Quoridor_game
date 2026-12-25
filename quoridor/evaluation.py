"""Hand-designed evaluation function. Positive scores favour `player`."""

WIN_SCORE = 10_000

WEIGHTS = {
    "path": 10.0,      # opponent's shortest path minus ours: the race itself
    "walls": 3.0,      # walls in hand minus opponent's: future ability to delay
    "mobility": 0.5,   # legal pawn moves (includes jumps) minus opponent's
    "tempo": 5.0,      # half a step for being the side to move
    "endgame": 20.0,   # extra urgency the closer either pawn is to its goal
}


def features(board, player):
    opponent = 1 - player
    mine = board.shortest_distance(player)
    theirs = board.shortest_distance(opponent)
    return {
        "path": theirs - mine,
        "walls": board.walls_left[player] - board.walls_left[opponent],
        "mobility": board.count_legal_pawn_moves(player) - board.count_legal_pawn_moves(opponent),
        "tempo": 1 if board.current_player == player else -1,
        "endgame": 1 / max(mine, 1) - 1 / max(theirs, 1),
    }


def evaluate(board, player, weights=WEIGHTS):
    if board.winner is not None:
        return WIN_SCORE if board.winner == player else -WIN_SCORE
    return sum(weights[name] * value for name, value in features(board, player).items())
