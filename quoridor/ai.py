"""Computer players: Random, Greedy (both Easy), Minimax (Medium), Alpha-Beta (Hard).

Every AI exposes choose(board) -> Move and never modifies the board it is given.
For speed, search only considers pawn moves plus the most useful walls
(those that lengthen the opponent's shortest path).
"""
import random
import time

from quoridor.board import Move
from quoridor.evaluation import WIN_SCORE, WEIGHTS, evaluate
from quoridor.pathfinding import shortest_path_length
from quoridor.transposition import EXACT, LOWER, UPPER, TranspositionTable, zobrist_hash

MAX_WALLS = 8          # wall candidates per node
INFINITY = float("inf")


def _distance_from(board, player, move):
    return shortest_path_length(board.size, board.blocked, (move.row, move.col),
                                board.goal_rows[player])


def candidate_moves(board, order=True):
    """Pawn moves (closest to goal first) followed by walls (biggest gain first)."""
    player = board.current_player
    pawns = board.get_legal_pawn_moves(player)
    if order:
        pawns.sort(key=lambda m: _distance_from(board, player, m))
    moves = pawns + board.get_relevant_wall_moves(player, max_walls=MAX_WALLS)
    if not moves:  # pawn fully boxed in by the opponent: any legal wall will do
        moves = board.get_all_legal_walls(player)
    return moves


class RandomAI:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose(self, board):
        return self.rng.choice(board.get_legal_moves())


class GreedyAI:
    """Always steps along the shortest path to the goal; never places walls."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose(self, board):
        player = board.current_player
        moves = board.get_legal_pawn_moves(player) or board.get_all_legal_walls(player)
        if moves[0].kind == "wall":
            return self.rng.choice(moves)
        best = min(_distance_from(board, player, m) for m in moves)
        return self.rng.choice([m for m in moves if _distance_from(board, player, m) == best])


class MinimaxAI:
    """Fixed-depth minimax. `prune=True` turns on alpha-beta (used in experiments)."""

    def __init__(self, depth=3, seed=None, prune=False, weights=WEIGHTS):
        self.depth = depth
        self.prune = prune
        self.weights = weights
        self.rng = random.Random(seed)
        self.nodes = 0

    def choose(self, board):
        board = board.clone()
        self.nodes = 0
        player = board.current_player
        moves = candidate_moves(board)
        self.rng.shuffle(moves)  # break ties randomly so games differ
        best_score, best_move = -INFINITY, None
        for move in moves:
            token = board.make_move_fast(move)
            # Alpha at the root is the best score so far; a move must beat it to be chosen.
            score = self._search(board, self.depth - 1, player, best_score, INFINITY)
            board.unmake_move_fast(move, token)
            if score > best_score:
                best_score, best_move = score, move
        return best_move

    def _search(self, board, depth, player, alpha, beta):
        self.nodes += 1
        if board.winner is not None:
            score = evaluate(board, player)
            return score + depth if score > 0 else score - depth  # prefer faster wins
        if depth == 0:
            return evaluate(board, player, self.weights)
        maximizing = board.current_player == player
        best = -INFINITY if maximizing else INFINITY
        for move in candidate_moves(board, order=self.prune):
            token = board.make_move_fast(move)
            score = self._search(board, depth - 1, player, alpha, beta)
            board.unmake_move_fast(move, token)
            if maximizing:
                best = max(best, score)
                alpha = max(alpha, best)
            else:
                best = min(best, score)
                beta = min(beta, best)
            if self.prune and alpha >= beta:
                break
        return best


class _Timeout(Exception):
    pass


class AlphaBetaAI:
    """Negamax alpha-beta with iterative deepening, move ordering and a transposition table.

    time_limit is the search budget in seconds; 1.8 leaves a margin under the 2 s rule.
    """

    def __init__(self, time_limit=1.8, seed=None, max_depth=30, use_table=True):
        self.time_limit = time_limit
        self.max_depth = max_depth
        self.use_table = use_table
        self.rng = random.Random(seed)
        self.table = TranspositionTable()
        self.nodes = 0
        self.completed_depth = 0

    def choose(self, board):
        self.deadline = time.perf_counter() + self.time_limit
        self.nodes = self.completed_depth = 0
        self.table.entries.clear()

        # Fallback that is always legal, in case not even depth 1 finishes.
        best_move = board.get_legal_pawn_moves() or board.get_all_legal_walls()
        best_move = best_move[0]

        root_moves = candidate_moves(board)
        self.rng.shuffle(root_moves)
        root_moves.sort(key=lambda m: m.kind != "move")  # pawn moves first, ties stay random

        for depth in range(1, self.max_depth + 1):
            try:
                # Search a clone: an interrupted search can simply be thrown away.
                score, move = self._root(board.clone(), depth, root_moves)
            except _Timeout:
                break
            best_move, self.completed_depth = move, depth
            root_moves.remove(move)
            root_moves.insert(0, move)  # search the previous best first next time
            if abs(score) >= WIN_SCORE:  # forced win or loss found
                break
        return best_move

    def _root(self, board, depth, moves):
        alpha, best_move = -INFINITY, moves[0]
        for move in moves:
            token = board.make_move_fast(move)
            score = -self._negamax(board, depth - 1, -INFINITY, -alpha)
            board.unmake_move_fast(move, token)
            if score > alpha:
                alpha, best_move = score, move
        return alpha, best_move

    def _negamax(self, board, depth, alpha, beta):
        """Score from the point of view of the side to move."""
        if time.perf_counter() > self.deadline:
            raise _Timeout
        self.nodes += 1
        if board.winner is not None:  # the previous player has just won
            return -(WIN_SCORE + depth)
        if depth == 0:
            return evaluate(board, board.current_player)

        original_alpha = alpha
        key = zobrist_hash(board) if self.use_table else None
        entry = self.table.get(key) if self.use_table else None
        if entry and entry[0] == depth:
            _, score, flag, _ = entry
            if flag == EXACT:
                return score
            if flag == LOWER:
                alpha = max(alpha, score)
            else:
                beta = min(beta, score)
            if alpha >= beta:
                return score

        moves = candidate_moves(board)
        if entry and entry[3] in moves:  # try the remembered best move first
            moves.remove(entry[3])
            moves.insert(0, entry[3])

        best, best_move = -INFINITY, None
        for move in moves:
            token = board.make_move_fast(move)
            score = -self._negamax(board, depth - 1, -beta, -alpha)
            board.unmake_move_fast(move, token)
            if score > best:
                best, best_move = score, move
            alpha = max(alpha, score)
            if alpha >= beta:
                break

        if self.use_table:
            flag = UPPER if best <= original_alpha else LOWER if best >= beta else EXACT
            self.table.store(key, depth, best, flag, best_move)
        return best


LEVELS = {
    "Easy (random)": RandomAI,
    "Easy (greedy)": GreedyAI,
    "Medium": MinimaxAI,
    "Hard": AlphaBetaAI,
}
