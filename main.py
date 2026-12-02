"""Entry point for Shadow Dodge - Turn-Based Boss Battle (Pygame)."""

from src.game import ShadowDodgeGame


def main() -> None:
    game = ShadowDodgeGame()
    game.run()


if __name__ == "__main__":
    main()
