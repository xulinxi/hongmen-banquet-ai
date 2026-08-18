"""Deterministic narrative state for the Hongmen Banquet game."""

from dataclasses import dataclass, field


ROLES = ("Liu Bang", "Xiang Yu", "Zhang Liang", "Fan Zeng")
ACTS = {
    1: "Before the Banquet",
    2: "The Banquet",
    3: "Escape",
}


@dataclass
class GameState:
    player_role: str = "Liu Bang"
    current_act: int = 1
    revealed_clues: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.player_role not in ROLES:
            raise ValueError(f"Unsupported role: {self.player_role}")
        if self.current_act not in ACTS:
            raise ValueError("current_act must be 1, 2, or 3")

    def advance(self) -> None:
        self.current_act = min(3, self.current_act + 1)

    def reveal(self, document_ids: list[str]) -> None:
        self.revealed_clues.update(document_ids)
