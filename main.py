from quoridor.gui import run_gui


def main() -> None:
    try:
        run_gui()
    except KeyboardInterrupt:
        print("\nGame Closed.")


if __name__ == "__main__":
    main()
