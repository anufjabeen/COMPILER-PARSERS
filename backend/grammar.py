from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import utils


@dataclass
class Grammar:
    start_symbol: str
    productions: Dict[str, List[List[str]]]
    terminals: List[str]
    nonterminals: List[str]

    @classmethod
    def from_text(cls, text: str, start_symbol: str | None = None) -> "Grammar":
        """
        Parse raw grammar text into a Grammar instance.
        """
        if not text.strip():
            raise ValueError("Grammar definition is empty.")

        lines = [ln for ln in text.splitlines() if ln.strip()]
        lhs_list: List[str] = []
        rhs_map: Dict[str, List[List[str]]] = {}

        # First pass: collect non-terminals (lhs)
        parsed_lines: List[Tuple[str, List[str]]] = []
        for line in lines:
            lhs, rhs_alts = utils.split_production_line(line)
            lhs_list.append(lhs)
            parsed_lines.append((lhs, rhs_alts))
        nonterminals = sorted(set(lhs_list))

        # Determine start symbol
        start = start_symbol.strip() if start_symbol else lhs_list[0]
        if start not in nonterminals:
            raise ValueError(f"Start symbol '{start}' not found among non-terminals.")

        epsilon_aliases = {"ε", "eps", "epsilon", "E", "e", "µ", "mu", "MU", "Mu", "Ε"}

        # Second pass: tokenize rhs and build production map
        terminals: set[str] = set()
        for lhs, alts in parsed_lines:
            rhs_list: List[List[str]] = []
            for alt in alts:
                alt_clean = alt.strip()
                # Normalize epsilon-like glyphs
                if (
                    alt_clean in epsilon_aliases
                    or all(ch in {"ε", "µ", "�"} for ch in alt_clean)
                    or alt_clean.replace("ε", "").replace("µ", "").replace("�", "").strip() == ""
                    or (len(alt_clean) <= 3 and all(not ch.isalnum() for ch in alt_clean))
                ):
                    tokens = [utils.EPSILON]
                else:
                    tokens = utils.tokenize_rhs(alt_clean)
                joined = "".join(tokens)
                if (
                    joined in epsilon_aliases
                    or all(tok in {"�", "µ", "ε"} for tok in tokens)
                    or joined.strip("�") == ""
                    or joined.strip("µ") == ""
                    or tokens == ["Î", "µ"]
                    or all(len(tok) == 1 and ord(tok) in (206, 181) for tok in tokens)
                    or (len(tokens) <= 2 and all(len(tok) == 1 and not tok.isalnum() for tok in tokens))
                ):
                    tokens = [utils.EPSILON]
                rhs_list.append(tokens)
                for tok in tokens:
                    if tok != utils.EPSILON and tok not in nonterminals:
                        terminals.add(tok)
            rhs_map.setdefault(lhs, []).extend(rhs_list)

        if utils.EPSILON in terminals:
            terminals.remove(utils.EPSILON)

        if not rhs_map:
            raise ValueError("No productions parsed from grammar.")

        return cls(
            start_symbol=start,
            productions=rhs_map,
            terminals=sorted(terminals),
            nonterminals=nonterminals,
        )

    def augmented(self) -> Tuple["Grammar", str]:
        """
        Return an augmented grammar and the new start symbol.
        """
        new_start = utils.augment_start_symbol(self.start_symbol, set(self.nonterminals))
        augmented_productions = {nt: [list(rhs) for rhs in rhss] for nt, rhss in self.productions.items()}
        augmented_productions[new_start] = [[self.start_symbol]]
        new_nonterminals = sorted(set(self.nonterminals + [new_start]))
        return (
            Grammar(
                start_symbol=new_start,
                productions=augmented_productions,
                terminals=list(self.terminals),
                nonterminals=new_nonterminals,
            ),
            new_start,
        )

    def production_list(self) -> List[Tuple[str, List[str]]]:
        result: List[Tuple[str, List[str]]] = []
        for lhs, rhss in self.productions.items():
            for rhs in rhss:
                result.append((lhs, list(rhs)))
        return result

    def __repr__(self) -> str:
        parts = []
        for lhs, rhss in self.productions.items():
            alts = " | ".join(" ".join(rhs) if rhs != [utils.EPSILON] else utils.EPSILON for rhs in rhss)
            parts.append(f"{lhs} -> {alts}")
        return "\n".join(parts)

