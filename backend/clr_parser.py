from __future__ import annotations

from typing import Dict, List, Set, Tuple

import first_follow, utils, lr0_parser
from grammar import Grammar


def lr1_closure(items: Set[utils.LRItem], grammar: Grammar, first_sets: Dict[str, Set[str]]) -> Set[utils.LRItem]:
    """
    Standard LR(1) closure. Items' lookaheads are represented as tuples.
    """
    core_map: Dict[Tuple[str, Tuple[str, ...], int], Set[str]] = {}
    for item in items:
        core_map.setdefault(item.key_without_lookahead(), set()).update(item.lookaheads or {utils.ENDMARKER})

    changed = True
    while changed:
        changed = False
        new_entries: Dict[Tuple[str, Tuple[str, ...], int], Set[str]] = {}
        for (lhs, rhs, dot), lookaheads in list(core_map.items()):
            if dot >= len(rhs):
                continue
            next_sym = rhs[dot]
            if next_sym not in grammar.nonterminals:
                continue
            beta = list(rhs[dot + 1 :])
            first_beta: Set[str] = set()
            beta_first = first_follow.first_of_sequence(beta, first_sets, grammar)
            first_beta.update(beta_first - {utils.EPSILON})
            if utils.EPSILON in beta_first or not beta:
                first_beta.update(lookaheads)

            for prod in grammar.productions[next_sym]:
                key = (next_sym, tuple(prod), 0)
                entry = new_entries.setdefault(key, set())
                entry.update(first_beta)

        for key, las in new_entries.items():
            existing = core_map.setdefault(key, set())
            before = len(existing)
            existing.update(las)
            if len(existing) != before:
                changed = True

    result: Set[utils.LRItem] = set()
    for (lhs, rhs, dot), las in core_map.items():
        result.add(utils.LRItem(lhs, rhs, dot, tuple(sorted(las))))
    return result


def lr1_goto(items: Set[utils.LRItem], symbol: str, grammar: Grammar, first_sets: Dict[str, Set[str]]) -> Set[utils.LRItem]:
    moved = {item.move_dot() for item in items if item.next_symbol() == symbol}
    if not moved:
        return set()
    return lr1_closure(moved, grammar, first_sets)


def canonical_collection(grammar: Grammar, first_sets: Dict[str, Set[str]]) -> Tuple[List[Set[utils.LRItem]], Dict[int, Dict[str, int]]]:
    states: List[Set[utils.LRItem]] = []
    transitions: Dict[int, Dict[str, int]] = {}

    start_item = utils.LRItem(grammar.start_symbol, tuple(grammar.productions[grammar.start_symbol][0]), 0, (utils.ENDMARKER,))
    start_state = lr1_closure({start_item}, grammar, first_sets)
    states.append(start_state)
    queue = [0]
    while queue:
        idx = queue.pop(0)
        state = states[idx]
        symbols = {item.next_symbol() for item in state if item.next_symbol()}
        for sym in symbols:
            tgt = lr1_goto(state, sym, grammar, first_sets)
            if not tgt:
                continue
            if tgt not in states:
                states.append(tgt)
                queue.append(len(states) - 1)
            transitions.setdefault(idx, {})[sym] = states.index(tgt)
    return states, transitions


def build_tables(grammar: Grammar) -> tuple[Dict[int, Dict[str, Dict]], Dict[int, Dict[str, int]], List[Dict], List[str]]:
    """
    Build CLR(1) tables with conflict detection.
    """
    augmented, new_start = grammar.augmented()
    first_sets = first_follow.compute_first_sets(augmented)
    follow_sets = first_follow.compute_follow_sets(augmented, first_sets)
    states, transitions = canonical_collection(augmented, first_sets)
    action_table: Dict[int, Dict[str, Dict]] = {}
    goto_table: Dict[int, Dict[str, int]] = {}
    conflicts: List[Dict] = []

    def conflict_entry(state_idx: int, symbol: str, existing: Dict, incoming: Dict) -> Dict:
        kind = "shift-reduce"
        if existing.get("type") == "reduce" and incoming.get("type") == "reduce":
            kind = "reduce-reduce"
        elif existing.get("type") == "reduce" or incoming.get("type") == "reduce":
            kind = "shift-reduce"
        else:
            kind = "shift-shift"
        msg = f"{'Shift/Reduce' if kind=='shift-reduce' else 'Reduce/Reduce' if kind=='reduce-reduce' else 'Conflict'} conflict detected\nState: I{state_idx}\nSymbol: {symbol}"
        return {"state": state_idx, "symbol": symbol, "kind": kind, "message": msg}

    for idx, st in enumerate(states):
        action_table[idx] = {}
        goto_table[idx] = {}
        for sym, tgt in transitions.get(idx, {}).items():
            if sym in augmented.nonterminals:
                goto_table[idx][sym] = tgt

        for item in st:
            next_sym = item.next_symbol()
            if next_sym:
                if next_sym in augmented.terminals:
                    tgt = transitions[idx][next_sym]
                    entry = {"type": "shift", "to": tgt}
                    existing = action_table[idx].get(next_sym)
                    if existing and existing != entry:
                        conflicts.append(conflict_entry(idx, next_sym, existing, entry))
                        continue
                    action_table[idx][next_sym] = entry
            else:
                if item.lhs == new_start:
                    # Always accept on end marker, even if lookaheads were trimmed
                    action_table[idx][utils.ENDMARKER] = {"type": "accept"}
                    for la in item.lookaheads:
                        action_table[idx][la] = {"type": "accept"}
                    continue
                for la in item.lookaheads:
                    entry = {"type": "reduce", "lhs": item.lhs, "rhs": list(item.rhs)}
                    existing = action_table[idx].get(la)
                    if existing and existing != entry:
                        conflicts.append(conflict_entry(idx, la, existing, entry))
                        continue
                    action_table[idx][la] = entry
                # Fallback: if no lookaheads provided, use FOLLOW to avoid missing actions
                if not item.lookaheads:
                    for la in follow_sets.get(item.lhs, set()):
                        entry = {"type": "reduce", "lhs": item.lhs, "rhs": list(item.rhs)}
                        existing = action_table[idx].get(la)
                        if existing and existing != entry:
                            conflicts.append(conflict_entry(idx, la, existing, entry))
                            continue
                        action_table[idx][la] = entry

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
                "transitions": transitions.get(i, {}),
            }
        )

    return action_table, goto_table, canonical_states, conflicts


parse = lr0_parser.parse

