from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Set, Tuple

EPSILON = "ε"
ENDMARKER = "$"


def normalize_arrow(line: str) -> str:
    """Convert any arrow variant to '->'."""
    return line.replace("→", "->").replace("=>", "->")


def split_production_line(line: str) -> Tuple[str, List[str]]:
    """
    Split a production line like 'A -> B c | d' into lhs and list of rhs strings.
    Returns (lhs, [rhs1, rhs2, ...]).
    """
    clean = normalize_arrow(line.strip())
    if "->" not in clean:
        raise ValueError(f"Production missing '->': {line}")
    lhs, rhs = clean.split("->", 1)
    lhs = lhs.strip()
    alternatives = [alt.strip() for alt in rhs.split("|")]
    if not lhs:
        raise ValueError(f"Missing left-hand side in: {line}")
    return lhs, alternatives


def tokenize_rhs(rhs: str) -> List[str]:
    """
    Tokenize the right-hand side of a production.
    Space separated tokens are kept; if no spaces, split by characters.
    """
    if not rhs or rhs == EPSILON:
        return [EPSILON]
    if " " in rhs.strip():
        return [tok for tok in rhs.strip().split() if tok]
    return list(rhs.strip())


def flatten(list_of_lists: Iterable[Iterable[str]]) -> List[str]:
    return [item for sub in list_of_lists for item in sub]


def tokenize_input(input_str: str, terminals: Set[str]) -> List[str]:
    """
    Tokenize the input string.
    - If whitespace is present, split on whitespace.
    - Otherwise, greedily match known terminals (longest first), falling back to single characters.
    """
    raw = input_str.strip()
    if not raw:
        return []
    if any(ch.isspace() for ch in raw):
        return [tok for tok in raw.split() if tok]

    # Greedy match using known terminals (sorted by length desc)
    ordered_terms = sorted([t for t in terminals if t != EPSILON], key=len, reverse=True)
    tokens: List[str] = []
    idx = 0
    while idx < len(raw):
        match = None
        for term in ordered_terms:
            if raw.startswith(term, idx):
                match = term
                break
        if match:
            tokens.append(match)
            idx += len(match)
        else:
            tokens.append(raw[idx])
            idx += 1
    return tokens


def production_to_text(lhs: str, rhs: Sequence[str]) -> str:
    if list(rhs) == [EPSILON] or rhs == (EPSILON,):
        return f"{lhs} -> {EPSILON}"
    return f"{lhs} -> {' '.join(rhs)}"


def format_set_map(mapping: Dict[str, Set[str]]) -> Dict[str, List[str]]:
    """Return a deterministic mapping for UI display."""
    return {k: sorted(v) for k, v in sorted(mapping.items(), key=lambda kv: kv[0])}


def augment_start_symbol(original_start: str, nonterminals: Set[str]) -> str:
    candidate = f"{original_start}'"
    while candidate in nonterminals:
        candidate += "'"
    return candidate


@dataclass(frozen=True)
class LRItem:
    lhs: str
    rhs: Tuple[str, ...]
    dot: int
    lookaheads: Tuple[str, ...] = ()

    def effective_length(self) -> int:
        """Treat epsilon productions as length zero."""
        if self.rhs == (EPSILON,) or list(self.rhs) == [EPSILON]:
            return 0
        return len(self.rhs)

    def next_symbol(self) -> str | None:
        length = self.effective_length()
        if self.dot < length:
            return self.rhs[self.dot]
        return None

    def move_dot(self) -> "LRItem":
        length = self.effective_length()
        if self.dot >= length:
            return self
        return LRItem(self.lhs, self.rhs, self.dot + 1, self.lookaheads)

    def key_without_lookahead(self) -> Tuple[str, Tuple[str, ...], int]:
        return self.lhs, self.rhs, self.dot

    def with_lookaheads(self, lookaheads: Iterable[str]) -> "LRItem":
        la = tuple(sorted(set(lookaheads)))
        return LRItem(self.lhs, self.rhs, self.dot, la)

    def __str__(self) -> str:
        body = list(self.rhs)
        body.insert(self.dot, "·")
        core = " ".join(body) if body else "·"
        if self.lookaheads:
            las = "/".join(self.lookaheads)
            return f"{self.lhs} -> {core}, {las}"
        return f"{self.lhs} -> {core}"


def action_entry_to_str(entry: Dict) -> str:
    if not entry:
        return ""
    if entry["type"] == "shift":
        return f"s{entry['to']}"
    if entry["type"] == "reduce":
        rhs = entry["rhs"]
        rhs_text = " ".join(rhs) if rhs and rhs != [EPSILON] else EPSILON
        return f"r {entry['lhs']} -> {rhs_text}"
    if entry["type"] == "accept":
        return "acc"
    return str(entry)


def stringify_action_table(table: Dict[int, Dict[str, Dict]]) -> Dict[str, Dict[str, str]]:
    return {str(state): {terminal: action_entry_to_str(act) for terminal, act in actions.items()} for state, actions in table.items()}


def stringify_goto_table(table: Dict[int, Dict[str, int]]) -> Dict[str, Dict[str, int]]:
    return {str(state): targets for state, targets in table.items()}

