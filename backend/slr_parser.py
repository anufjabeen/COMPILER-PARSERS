from __future__ import annotations

from typing import Dict, List

import first_follow, lr0_parser, utils
from grammar import Grammar


def _conflict_entry(state_idx: int, symbol: str, existing: Dict, incoming: Dict) -> Dict:
    kind = "shift-reduce"
    if existing.get("type") == "reduce" and incoming.get("type") == "reduce":
        kind = "reduce-reduce"
    elif existing.get("type") == "reduce" or incoming.get("type") == "reduce":
        kind = "shift-reduce"
    else:
        kind = "shift-shift"
    msg = f"{'Shift/Reduce' if kind=='shift-reduce' else 'Reduce/Reduce' if kind=='reduce-reduce' else 'Conflict'} conflict detected\nState: I{state_idx}\nSymbol: {symbol}"
    return {"state": state_idx, "symbol": symbol, "kind": kind, "message": msg}


def build_tables(grammar: Grammar) -> tuple[Dict[int, Dict[str, Dict]], Dict[int, Dict[str, int]], List[Dict], List[Dict]]:
    """
    Build SLR(1) ACTION/GOTO tables.
    """
    augmented, new_start = grammar.augmented()
    first_sets = first_follow.compute_first_sets(grammar)
    follow_sets = first_follow.compute_follow_sets(grammar, first_sets)
    follow_sets[new_start] = {utils.ENDMARKER}

    states, transitions = lr0_parser.canonical_collection(augmented)
    action_table: Dict[int, Dict[str, Dict]] = {}
    goto_table: Dict[int, Dict[str, int]] = {}
    conflicts: List[Dict] = []

    for idx, st in enumerate(states):
        goto_table[idx] = {}
        action_table[idx] = {}
        for sym, target in transitions.get(idx, {}).items():
            if sym in augmented.nonterminals:
                goto_table[idx][sym] = target

        for item in st:
            next_sym = item.next_symbol()
            if next_sym:
                if next_sym in augmented.terminals:
                    target = transitions[idx][next_sym]
                    entry = {"type": "shift", "to": target}
                    existing = action_table[idx].get(next_sym)
                    if existing and existing != entry:
                        conflicts.append(_conflict_entry(idx, next_sym, existing, entry))
                        continue
                    action_table[idx][next_sym] = entry
            else:
                if item.lhs == new_start:
                    action_table[idx][utils.ENDMARKER] = {"type": "accept"}
                    continue
                lookaheads = follow_sets.get(item.lhs, set())
                for term in lookaheads:
                    entry = {"type": "reduce", "lhs": item.lhs, "rhs": list(item.rhs)}
                    existing = action_table[idx].get(term)
                    if existing and existing != entry:
                        conflicts.append(_conflict_entry(idx, term, existing, entry))
                        continue
                    action_table[idx][term] = entry

    # Safety: ensure accept on endmarker for completed augmented start items
    for idx, state in enumerate(states):
        for item in state:
            if item.lhs == new_start and item.dot == len(item.rhs):
                if utils.ENDMARKER not in action_table[idx]:
                    action_table[idx][utils.ENDMARKER] = {"type": "accept"}

    canonical_states = []
    for i, st in enumerate(states):
        canonical_states.append(
            {
                "id": i,
                "items": [str(it) for it in sorted(st, key=lambda x: (x.lhs, x.rhs, x.dot, x.lookaheads))],
                "transitions": {sym: tgt for sym, tgt in transitions.get(i, {}).items()},
            }
        )

    return action_table, goto_table, canonical_states, conflicts


parse = lr0_parser.parse

