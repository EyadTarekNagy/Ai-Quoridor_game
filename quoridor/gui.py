"""Tkinter interface. Only presentation and input live here; rules and AI are imported.

Point inside a square to move; point at a gap between squares to place a wall.
"""
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from quoridor.ai import LEVELS
from quoridor.board import Move, QuoridorBoard
from quoridor.storage import load_game, save_game

BOARD_PX = 612          # drawing area of the board, excluding margin
MARGIN = 20
GAP_RATIO = 0.2         # width of a wall groove relative to a square

BG, PANEL, INK, MUTED = "#22302b", "#2c3d36", "#f2efe6", "#a9bab2"
TABLE, SQUARE, SQUARE_GOAL = "#4a2f22", "#c89a6b", "#d9b48a"
WOOD_WALL, ILLEGAL, HINT = "#f4e3b5", "#d64541", "#2f7d55"
PLAYER_COLORS = ("#c0392b", "#2463a6")
PLAYER_NAMES = ("Red", "Blue")
HVH, HVC = "Human vs Human", "Human vs Computer"


class QuoridorApp:
    def __init__(self, root):
        self.root = root
        root.title("Quoridor")
        root.configure(bg=BG)
        root.resizable(False, False)

        self.mode = tk.StringVar(value=HVC)
        self.level = tk.StringVar(value="Medium")
        self.human = tk.StringVar(value=PLAYER_NAMES[0])
        self.size = tk.IntVar(value=9)
        self.walls = tk.IntVar(value=10)
        self.message = tk.StringVar()

        self.board = QuoridorBoard()
        self.ai = LEVELS[self.level.get()]()
        self.hover = None          # Move under the mouse, or None
        self.orientation = "H"     # used where the gaps cross
        self.thinking = False
        self.game_id = 0           # changes whenever a running AI search becomes stale

        self._build()
        self.new_game()

    # ---------- layout ----------
    def _build(self):
        side_px = BOARD_PX + 2 * MARGIN
        self.canvas = tk.Canvas(self.root, width=side_px, height=side_px, bg=TABLE,
                                highlightthickness=0)
        self.canvas.grid(row=0, column=0, padx=14, pady=14)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Button-3>", self.rotate)

        panel = tk.Frame(self.root, bg=BG, width=280)
        panel.grid(row=0, column=1, sticky="ns", padx=(0, 14), pady=14)

        self.cards = []
        for _ in PLAYER_NAMES:  # Red (top of the board) first
            card = tk.Canvas(panel, width=280, height=82, bg=PANEL, highlightthickness=2)
            self.cards.append(card)
        self.cards[0].pack(pady=(0, 8))
        self.cards[1].pack()

        tk.Label(panel, textvariable=self.message, bg=BG, fg=INK, wraplength=270, height=3,
                 justify="left", anchor="w", font=("Helvetica", 12, "bold")).pack(fill="x", pady=8)

        setup = tk.LabelFrame(panel, text=" New game settings ", bg=BG, fg=MUTED, padx=8, pady=6)
        setup.pack(fill="x")
        rows = (("Mode", self.mode, (HVC, HVH)),
                ("Computer level", self.level, tuple(LEVELS)),
                ("You play", self.human, PLAYER_NAMES),
                ("Board size", self.size, (5, 7, 9)),
                ("Walls each", self.walls, tuple(range(0, 16))))
        for row, (text, variable, values) in enumerate(rows):
            tk.Label(setup, text=text, bg=BG, fg=INK).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Combobox(setup, textvariable=variable, values=values, state="readonly",
                         width=17).grid(row=row, column=1, sticky="e", padx=(8, 0))
        setup.columnconfigure(1, weight=1)

        buttons = tk.Frame(panel, bg=BG)
        buttons.pack(fill="x", pady=8)
        actions = (("New game", self.new_game), ("Rotate wall (R)", self.rotate),
                   ("Undo (Ctrl+Z)", self.undo), ("Redo (Ctrl+Y)", self.redo),
                   ("Save game", self.save), ("Load game", self.load))
        for i, (text, command) in enumerate(actions):
            ttk.Button(buttons, text=text, command=command).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        buttons.columnconfigure((0, 1), weight=1)

        tk.Label(panel, bg=BG, fg=MUTED, justify="left", wraplength=270,
                 text="Click a marked square to move. Click a gap between squares to "
                      "place a wall. Right-click or R rotates.").pack(fill="x")

        for key, action in (("r", self.rotate), ("<Control-z>", self.undo),
                            ("<Control-y>", self.redo), ("<Control-n>", self.new_game)):
            self.root.bind(key, action)

    # ---------- game control ----------
    def new_game(self, event=None):
        self.board = QuoridorBoard(self.size.get(), self.walls.get())
        self._restart("")

    def _restart(self, note):
        """Cancel any running search, build the chosen AI and continue from self.board."""
        self.game_id += 1
        self.thinking = False
        self.hover = None
        self.vs_computer = self.mode.get() == HVC
        self.human_player = PLAYER_NAMES.index(self.human.get())
        self.ai = LEVELS[self.level.get()]()
        self._after_turn(note)

    def is_ai_turn(self):
        return (self.vs_computer and not self.board.is_game_over()
                and self.board.current_player != self.human_player)

    def _after_turn(self, note=""):
        self.hover = None
        board = self.board
        if board.is_game_over():
            status = f"{PLAYER_NAMES[board.winner]} wins!"
        elif self.is_ai_turn():
            status = "Computer is thinking..."
        else:
            status = f"{PLAYER_NAMES[board.current_player]}'s turn."
        self.message.set(f"{note}\n{status}".strip())
        self.draw()
        if self.is_ai_turn() and not self.thinking:
            self.thinking = True
            self.root.after(250, self._start_ai, self.game_id)

    def _start_ai(self, game_id):
        if game_id != self.game_id:
            return
        result = []
        position = self.board.clone()
        worker = threading.Thread(target=lambda: result.append(self.ai.choose(position)),
                                  daemon=True)
        worker.start()
        self._poll_ai(worker, result, game_id)

    def _poll_ai(self, worker, result, game_id):
        """Tkinter is not thread-safe, so the main loop polls instead of being called."""
        if game_id != self.game_id:
            return
        if worker.is_alive():
            self.root.after(50, self._poll_ai, worker, result, game_id)
            return
        self.thinking = False
        if not result:
            self.message.set("The computer failed to move. Start a new game.")
            return
        self.board.apply_move(result[0])
        kind = "moved its pawn" if result[0].kind == "move" else "placed a wall"
        self._after_turn(f"Computer {kind}.")

    def _step_history(self, step):
        """Undo or redo; against the computer, continue until it is the human's turn."""
        if not step():
            return
        while self.vs_computer and self.board.current_player != self.human_player:
            if not step():
                break
        self.game_id += 1
        self.thinking = False
        self._after_turn()

    def undo(self, event=None):
        self._step_history(self.board.undo)

    def redo(self, event=None):
        self._step_history(self.board.redo)

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".json",
                                            filetypes=[("Saved game", "*.json")])
        if not path:
            return
        settings = {"mode": self.mode.get(), "level": self.level.get(), "human": self.human.get()}
        try:
            save_game(path, self.board, settings)
            self.message.set("Game saved.")
        except OSError as error:
            self.message.set(f"Could not save: {error}")

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("Saved game", "*.json")])
        if not path:
            return
        try:
            self.board, settings = load_game(path)
        except ValueError as error:
            self.message.set(str(error))
            return
        for name in ("mode", "level", "human"):
            if name in settings:
                getattr(self, name).set(settings[name])
        self.size.set(self.board.size)
        self.walls.set(self.board.walls_per_player)
        self._restart("Game loaded.")

    # ---------- input ----------
    def _metrics(self):
        n = self.board.size
        cell = BOARD_PX / (n + GAP_RATIO * (n - 1))
        return cell, cell * GAP_RATIO, cell * (1 + GAP_RATIO)

    def move_at(self, x, y):
        """Translate a mouse position into a pawn move or a wall placement."""
        cell, gap, pitch = self._metrics()
        n = self.board.size
        x, y = x - MARGIN, y - MARGIN
        if not (0 <= x < BOARD_PX and 0 <= y < BOARD_PX):
            return None
        col, row = min(int(x // pitch), n - 1), min(int(y // pitch), n - 1)
        reach = gap * 0.85  # distance from a groove's centre that still counts as the groove

        def near_groove(value):
            k = min(max(round((value - cell - gap / 2) / pitch), 0), n - 2)
            return abs(value - (k * pitch + cell + gap / 2)) <= reach

        near_v, near_h = near_groove(x), near_groove(y)
        if not (near_v or near_h):
            return Move("move", row, col)
        # Wall anchor: the groove intersection closest to the pointer.
        wall_row = min(max(round((y - cell - gap / 2) / pitch), 0), n - 2)
        wall_col = min(max(round((x - cell - gap / 2) / pitch), 0), n - 2)
        orientation = self.orientation if near_v and near_h else "V" if near_v else "H"
        return Move("wall", wall_row, wall_col, orientation)

    def _set_hover(self, move):
        if move != self.hover:
            self.hover = move
            self.draw()

    def _accepting_input(self):
        return not (self.board.is_game_over() or self.is_ai_turn())

    def on_motion(self, event):
        if self._accepting_input():
            self._set_hover(self.move_at(event.x, event.y))

    def on_click(self, event):
        if not self._accepting_input():
            return
        move = self.move_at(event.x, event.y)
        if move is None:
            return
        ok, reason = self.board.apply_move(move)
        if ok:
            self._after_turn()
        else:
            self.message.set(f"{reason}\n{PLAYER_NAMES[self.board.current_player]}'s turn.")

    def rotate(self, event=None):
        self.orientation = "V" if self.orientation == "H" else "H"
        if self.hover and self.hover.kind == "wall":
            self.hover = Move("wall", self.hover.row, self.hover.col, self.orientation)
            self.draw()

    # ---------- drawing ----------
    def _cell_box(self, row, col):
        cell, _, pitch = self._metrics()
        x, y = MARGIN + col * pitch, MARGIN + row * pitch
        return x, y, x + cell, y + cell

    def _wall_box(self, orientation, row, col):
        cell, gap, pitch = self._metrics()
        x, y = MARGIN + col * pitch, MARGIN + row * pitch
        if orientation == "H":
            return x, y + cell, x + 2 * cell + gap, y + cell + gap
        return x + cell, y, x + cell + gap, y + 2 * cell + gap

    def draw(self):
        canvas, board = self.canvas, self.board
        canvas.delete("all")
        n = board.size
        targets = board.get_legal_pawn_moves() if self._accepting_input() else []
        for row in range(n):
            for col in range(n):
                fill = SQUARE_GOAL if row in (0, n - 1) else SQUARE
                canvas.create_rectangle(*self._cell_box(row, col), fill=fill, width=0)
        for player, row in enumerate(board.goal_rows):  # coloured line marks each goal
            x1, y1, _, y2 = self._cell_box(row, 0)
            y = y2 + 6 if row else y1 - 6
            canvas.create_line(x1, y, x1 + BOARD_PX, y, fill=PLAYER_COLORS[player], width=5)

        for move in targets:
            x1, y1, x2, y2 = self._cell_box(move.row, move.col)
            hovered = move == self.hover
            r = (x2 - x1) * (0.3 if hovered else 0.13)
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=HINT, outline=INK, width=2)

        for player, (row, col) in enumerate(board.pawns):
            x1, y1, x2, y2 = self._cell_box(row, col)
            pad = (x2 - x1) * 0.14
            active = player == board.current_player and not board.is_game_over()
            canvas.create_oval(x1 + pad, y1 + pad, x2 - pad, y2 - pad, width=4 if active else 1,
                               fill=PLAYER_COLORS[player], outline=INK)

        for orientation, row, col, player in board.placed_walls:
            canvas.create_rectangle(*self._wall_box(orientation, row, col), fill=WOOD_WALL,
                                    outline=PLAYER_COLORS[player], width=2)

        hover = self.hover
        if hover and hover.kind == "wall":
            ok, reason = board.validate_wall(hover.orientation, hover.row, hover.col)
            canvas.create_rectangle(*self._wall_box(hover.orientation, hover.row, hover.col),
                                    fill=HINT if ok else ILLEGAL, outline=INK)
            turn = f"{PLAYER_NAMES[board.current_player]}'s turn."
            self.message.set(turn if ok else f"{reason}\n{turn}")

        if board.is_game_over():
            mid = MARGIN + BOARD_PX / 2
            canvas.create_rectangle(MARGIN + 80, mid - 50, MARGIN + BOARD_PX - 80, mid + 50,
                                    fill=PANEL, outline=PLAYER_COLORS[board.winner], width=5)
            canvas.create_text(mid, mid, text=f"{PLAYER_NAMES[board.winner]} wins!", fill=INK,
                               font=("Helvetica", 30, "bold"))
        self._draw_cards()

    def _draw_cards(self):
        board = self.board
        for player, card in enumerate(self.cards):
            card.delete("all")
            active = player == board.current_player and not board.is_game_over()
            card.configure(highlightbackground=INK if active else PANEL)
            role = ""
            if self.vs_computer:
                role = "you" if player == self.human_player else "computer"
            card.create_oval(12, 12, 36, 36, fill=PLAYER_COLORS[player], outline=INK)
            title = f"{PLAYER_NAMES[player]} ({role})" if role else PLAYER_NAMES[player]
            card.create_text(46, 24, text=title, anchor="w", fill=INK,
                             font=("Helvetica", 13, "bold"))
            card.create_text(270, 24, text=f"{board.walls_left[player]} walls", anchor="e",
                             fill=INK, font=("Helvetica", 11))
            step = min(17, 260 / max(board.walls_per_player, 1))
            for i in range(board.walls_per_player):
                x = 14 + i * step
                card.create_rectangle(x, 48, x + step * 0.5, 72, width=0,
                                      fill=WOOD_WALL if i < board.walls_left[player] else BG)


def run_gui():
    root = tk.Tk()
    ttk.Style(root).theme_use("clam")
    QuoridorApp(root)
    root.mainloop()
