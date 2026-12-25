# Quoridor with Classical AI (CSE472s, Fall 2026)

Quoridor on a square grid: be the first to get your pawn to the opposite side. Each turn you either
move your pawn or place a wall. Walls slow your opponent but may never cut off a player's last path.

![Game window](assets/gui_screenshot.png)

**Demo video:** [Watch the demo](https://drive.google.com/file/d/1GpvW0Y5oA3uTYqPYPBT7dGlyfbANEjhP/view?usp=sharing)

## Features
- Full two-player rules: jumps, diagonal jumps, wall overlap/crossing checks, BFS path rule.
- Human vs Human, or Human vs Computer as either colour.
- AI levels: Easy (random or greedy), Medium (depth-3 minimax), Hard (alpha-beta, iterative
  deepening, move ordering, transposition table).
- Bonus: save/load, undo/redo, 5x5 / 7x7 / 9x9 boards with configurable wall counts.

## Install and run
Python 3.10+ with Tkinter (bundled with the Windows and macOS installers from python.org;
on Ubuntu: `sudo apt install python3-tk`).

```bash
python main.py
```

## Controls
| Action | How |
| --- | --- |
| Move pawn | Click a marked square |
| Place wall | Click a gap between squares (green preview = legal, red = illegal) |
| Rotate wall where gaps cross | Right-click or `R` |
| Undo / redo | `Ctrl+Z` / `Ctrl+Y` or the buttons |
| New game | `Ctrl+N` or the button |

Changes to the settings apply when you press **New game**.

## Project layout
| File | Contents |
| --- | --- |
| `quoridor/board.py` | Rules and game state |
| `quoridor/pathfinding.py` | BFS |
| `quoridor/evaluation.py` | Evaluation features and weights |
| `quoridor/transposition.py` | Zobrist hashing and table |
| `quoridor/ai.py` | The AI players |
| `quoridor/storage.py` | Save and load |
| `quoridor/gui.py` | Tkinter interface |
| `experiments/`, `tests/` | Benchmarks and tests (`python -m pytest`) |

## Results (50 games each, sides alternating, Hard limited to 0.3 s per move)
| Matchup | Stronger wins | Losses | Draws |
| --- | ---: | ---: | ---: |
| Medium vs Greedy | 50 | 0 | 0 |
| Hard vs Greedy | 50 | 0 | 0 |
| Hard vs Medium | 28 | 18 | 4 |
| Medium vs Random | 50 | 0 | 0 |
| Hard vs Random | 50 | 0 | 0 |

Re-run with `python experiments/run_experiments.py` (needs `matplotlib`). Finished games are
reused; delete `experiments/results/` to start over, or pass `--time 1.8` for the full budget.
