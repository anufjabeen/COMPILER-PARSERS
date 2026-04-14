from __future__ import annotations

from typing import Dict, List, Tuple

import first_follow, parse_tree, utils
from grammar import Grammar


class LL1Result:
    def __init__(self, accepted: bool, message: str, root: parse_tree.ParseNode | None, steps: List[Dict]):
        self.accepted = accepted
        self.message = message
        self.root = root
        self.steps = steps


def build_table(grammar: Grammar, first_sets: Dict[str, set], follow_sets: Dict[str, set]):
    """
    Build LL(1) table.
    Returns (table, conflict_info)
    conflict_info: {"hasConflict": bool, "entries": [...], "summary": str}
    """
    table: Dict[str, Dict[str, List[str]]] = {nt: {} for nt in grammar.nonterminals}
    conflict_entries: List[Dict] = []

    for lhs, rhss in grammar.productions.items():
        for rhs in rhss:
            first_alpha = first_follow.first_of_sequence(rhs, first_sets, grammar)
            targets = first_alpha - {utils.EPSILON}
            if utils.EPSILON in first_alpha:
                targets |= follow_sets.get(lhs, set())

            for terminal in targets:
                existing = table[lhs].get(terminal)
                if existing and existing != rhs:
                    conflict_entries.append(
                        {
                            "type": "LL1",
                            "nonterminal": lhs,
                            "symbol": terminal,
                            "message": f"Multiple productions for M[{lhs}, {terminal}]",
                        }
                    )
                    # Do not overwrite existing entry
                    continue
                table[lhs][terminal] = rhs

    has_conflict = bool(conflict_entries)
    summary = ""
    if has_conflict:
        first = conflict_entries[0]
        summary = "LL(1) Conflict detected:\n" + first["message"] + "\nGrammar is not LL(1)"
    conflict_info = {"hasConflict": has_conflict, "type": "LL1" if has_conflict else None, "entries": conflict_entries, "summary": summary}
    return table, conflict_info


def parse(grammar: Grammar, table: Dict[str, Dict[str, List[str]]], tokens: List[str]) -> LL1Result:
    input_stream = list(tokens) + [utils.ENDMARKER]
    stack: List[str] = []
    stack.append(utils.ENDMARKER)
    stack.append(grammar.start_symbol)

    index = 0
    steps: List[Dict] = []
    accepted = False
    message = ""

    while stack:
        top_symbol = stack.pop()
        current_token = input_stream[index] if index < len(input_stream) else None

        steps.append(
            {
                "stack": list(stack) + [top_symbol],
                "input": input_stream[index:],
            }
        )

        if top_symbol == utils.ENDMARKER and current_token == utils.ENDMARKER:
            accepted = True
            message = "String accepted."
            break

        if top_symbol in grammar.terminals or top_symbol == utils.ENDMARKER:
            if top_symbol == current_token:
                index += 1
            else:
                message = f"Unexpected token '{current_token}', expected '{top_symbol}'."
                return LL1Result(False, message, None, steps)
        elif top_symbol in grammar.nonterminals:
            prod = table.get(top_symbol, {}).get(current_token)
            if not prod:
                message = f"No rule for [{top_symbol}, {current_token}]"
                return LL1Result(False, message, None, steps)
            if prod != [utils.EPSILON]:
                for sym in reversed(prod):
                    stack.append(sym)
        else:
            message = f"Unknown symbol '{top_symbol}'"
            return LL1Result(False, message, None, steps)

    if not accepted:
        message = message or "Parsing halted before acceptance."
        return LL1Result(False, message, None, steps)

    parse_root = parse_tree.build_ll1_parse_tree(grammar, table, tokens)
    return LL1Result(True, message or "String accepted.", parse_root, steps)

