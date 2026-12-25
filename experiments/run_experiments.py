"""AI experiments. Results are written to experiments/results/ and matches are resumable.

    python experiments/run_experiments.py                  # 0.3 s per Hard move (as reported)
    python experiments/run_experiments.py --time 1.8       # full game budget (much slower)
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quoridor.ai import AlphaBetaAI, GreedyAI, MinimaxAI, RandomAI  # noqa: E402
from quoridor.board import QuoridorBoard  # noqa: E402
from quoridor.evaluation import WEIGHTS  # noqa: E402

RESULTS = Path(__file__).parent / "results"
MATCHUPS = [("Greedy", "Medium"), ("Greedy", "Hard"), ("Medium", "Hard"),
            ("Random", "Medium"), ("Random", "Hard")]
MAX_PLIES = 200  # longer games count as draws


def make_ai(name, seed, limit):
    if name == "Hard":
        return AlphaBetaAI(time_limit=limit, seed=seed)
    return {"Random": RandomAI, "Greedy": GreedyAI, "Medium": MinimaxAI}[name](seed=seed)


def play(weak, strong, game, limit):
    """Even games: the stronger AI moves first. Odd games: it moves second."""
    seat = game % 2
    players = [None, None]
    players[seat] = make_ai(strong, game, limit)
    players[1 - seat] = make_ai(weak, 1000 + game, limit)
    board, slowest = QuoridorBoard(), 0.0
    while not board.is_game_over() and len(board.history) < MAX_PLIES:
        ai = players[board.current_player]
        start = time.perf_counter()
        move = ai.choose(board)
        if isinstance(ai, AlphaBetaAI):
            slowest = max(slowest, time.perf_counter() - start)
        ok, reason = board.apply_move(move)
        assert ok, reason
    result = "draw" if board.winner is None else "strong" if board.winner == seat else "weak"
    return {"weak": weak, "strong": strong, "game": game, "limit": limit, "result": result,
            "plies": len(board.history), "slowest_hard": round(slowest, 3),
            "moves": str([(m.kind[0], m.row, m.col, m.orientation) for m, _, _ in board.history])}


def matches(limit, games, budget):
    path = RESULTS / f"matches_{limit}.jsonl"
    done = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    seen = {(d["weak"], d["strong"], d["game"]) for d in done}
    start = time.time()
    for weak, strong in MATCHUPS:
        for game in range(games):
            if (weak, strong, game) in seen:
                continue
            if time.time() - start > budget:
                print(f"paused after {len(done)} games; run again to continue")
                return None
            done.append(play(weak, strong, game, limit))
            with path.open("a") as file:
                file.write(json.dumps(done[-1]) + "\n")
    return done


def sample_positions(count):
    """Reproducible mid-game positions from mostly-greedy play with random moves mixed in."""
    rng, positions, seed = random.Random(7), [], 0
    while len(positions) < count:
        board, greedy = QuoridorBoard(), GreedyAI(seed)
        for _ in range(rng.randint(4, 24)):
            if board.is_game_over():
                break
            move = rng.choice(board.get_legal_moves()) if rng.random() < 0.3 \
                else greedy.choose(board)
            board.apply_move(move)
        if not board.is_game_over():
            positions.append(board)
        seed += 1
    return positions


def search_stats():
    positions = sample_positions(24)
    variants = {
        "Plain minimax": lambda: MinimaxAI(3, seed=0),
        "Alpha-beta": lambda: MinimaxAI(3, seed=0, prune=True),
        "AB + iterative deepening": lambda: AlphaBetaAI(999, seed=0, max_depth=3, use_table=False),
        "AB + ID + table": lambda: AlphaBetaAI(999, seed=0, max_depth=3),
    }
    nodes = {}
    for name, factory in variants.items():
        total = 0
        for board in positions:
            ai = factory()
            ai.choose(board)
            total += ai.nodes
        nodes[name] = total / len(positions)
    depths = []
    for board in positions:
        ai = AlphaBetaAI(1.8, seed=0)
        ai.choose(board)
        depths.append(ai.completed_depth)
    return {"nodes": nodes, "depths": depths}


def weight_example():
    """Find a position where changing only the wall weight changes the depth-3 decision."""
    changed = dict(WEIGHTS, walls=15.0)
    for index, board in enumerate(sample_positions(60)):
        first = MinimaxAI(3, seed=0).choose(board)
        second = MinimaxAI(3, seed=0, weights=changed).choose(board)
        if first.kind != second.kind:
            return {"position": index, "pawns": board.pawns, "walls_left": board.walls_left,
                    "to_move": board.current_player,
                    "placed": [w[:3] for w in board.placed_walls],
                    "default": first.label(), "heavy_walls": second.label()}
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--time", type=float, default=0.3)
    parser.add_argument("--games", type=int, default=50)
    parser.add_argument("--budget", type=float, default=1e9)
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)

    games = matches(args.time, args.games, args.budget)
    if games is None:
        return
    table = []
    for weak, strong in MATCHUPS:
        rows = [g for g in games if (g["weak"], g["strong"]) == (weak, strong)]
        table.append({
            "matchup": f"{strong} vs {weak}", "games": len(rows),
            "distinct": len({g["moves"] for g in rows}),
            **{key: sum(g["result"] == key for g in rows) for key in ("strong", "weak", "draw")},
            "plies": sum(g["plies"] for g in rows) / len(rows),
        })
    summary = {"time_limit": args.time, "matches": table,
               "slowest_hard": max(g["slowest_hard"] for g in games),
               **search_stats(), "weight_example": weight_example()}
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def chart(labels, values, ylabel, name):
        figure, axis = plt.subplots(figsize=(8, 4))
        bars = axis.bar(labels, values, color="#2463a6")
        axis.bar_label(bars, fmt="%.0f")
        axis.set_ylabel(ylabel)
        axis.tick_params(axis="x", labelsize=8)
        figure.tight_layout()
        figure.savefig(RESULTS / name, dpi=150)
        plt.close(figure)

    chart([r["matchup"] for r in table], [100 * r["strong"] / r["games"] for r in table],
          "Stronger AI win rate (%)", "win_rates.png")
    chart(list(summary["nodes"]), list(summary["nodes"].values()),
          "Average nodes per move (depth 3)", "nodes.png")


if __name__ == "__main__":
    main()
