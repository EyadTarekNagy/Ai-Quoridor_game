import random, time
from quoridor.ai import AlphaBetaAI, GreedyAI, MinimaxAI, RandomAI
from quoridor.board import Move, QuoridorBoard
from quoridor.storage import load_game, save_game


def targets(board):
    return {(m.row, m.col) for m in board.get_legal_pawn_moves()}


def test_jumps():
    b = QuoridorBoard()
    b.pawns = [(3, 4), (4, 4)]
    assert (5, 4) in targets(b)
    b.make_move_fast(Move("wall", 4, 4, "H"))
    b.current_player = 0
    assert {(4, 3), (4, 5)} <= targets(b) and (5, 4) not in targets(b)


def test_walls_overlap_cross_and_path():
    b = QuoridorBoard()
    assert b.apply_move(Move("wall", 3, 3, "H"))[0]
    for bad in (("H", 3, 3), ("H", 3, 4), ("V", 3, 3)):
        assert not b.is_valid_wall(*bad)
    b = QuoridorBoard(5, 10)
    for c in (0, 2):
        assert b.apply_move(Move("wall", 1, c, "H"))[0]
    assert b.apply_move(Move("wall", 1, 3, "V"))[0]
    ok, reason = b.validate_wall("H", 0, 3)  # would close the last way through
    assert not ok and "path" in reason


def test_random_games_keep_invariants(tmp_path):
    for seed in range(10):
        rng, b = random.Random(seed), QuoridorBoard()
        while not b.is_game_over() and len(b.history) < 150:
            assert b.apply_move(rng.choice(b.get_legal_moves()))[0]
            assert b.shortest_distance(0) >= 0 and b.shortest_distance(1) >= 0
        path = tmp_path / "game.json"
        save_game(path, b)
        assert load_game(path)[0].pawns == b.pawns
        while b.undo():
            pass
        assert b.pawns == QuoridorBoard().pawns and b.blocked == QuoridorBoard().blocked


def test_ais_are_legal_fast_and_do_not_mutate():
    b = QuoridorBoard()
    for ai in (RandomAI(1), GreedyAI(1), MinimaxAI(seed=1), AlphaBetaAI(seed=1)):
        before = (list(b.pawns), list(b.blocked))
        start = time.perf_counter()
        move = ai.choose(b)
        assert time.perf_counter() - start < 2
        assert move in b.get_legal_moves() and before == (b.pawns, b.blocked)
