from __future__ import annotations

from typing import Dict, List, Set, Tuple

import clr_parser, first_follow, lr0_parser, utils
from grammar import Grammar


def build_tables(grammar: Grammar) -> tuple[Dict[int, Dict[str, Dict]], Dict[int, Dict[str, int]], List[Dict], List[Dict]]:
    """
    Build LALR(1) tables by merging LR(1) states with identical LR(0) cores.
    """
    augmented, new_start = grammar.augmented()
    first_sets = first_follow.compute_first_sets(augmented)
    follow_sets = first_follow.compute_follow_sets(augmented, first_sets)
    lr1_states, lr1_transitions = clr_parser.canonical_collection(
        augmented, first_sets
    )

    core_to_state: Dict[frozenset, int] = {}
    merged_items: List[Dict[Tuple[str, Tuple[str, ...], int], Set[str]]] = []
    old_to_new: List[int] = []

    for idx, state in enumerate(lr1_states):
        core = frozenset({(it.lhs, it.rhs, it.dot) for it in state if it.dot > 0 or it.lhs == new_start})
        if core not in core_to_state:
            core_to_state[core] = len(merged_items)
            merged_items.append({})
        new_id = core_to_state[core]
        old_to_new.append(new_id)
        bucket = merged_items[new_id]
        for item in state:
            key = (item.lhs, item.rhs, item.dot)
            bucket.setdefault(key, set()).update(item.lookaheads)

    merged_states: List[Set[utils.LRItem]] = []
    for bucket in merged_items:
        state_set: Set[utils.LRItem] = set()
        for (lhs, rhs, dot), las in bucket.items():
            state_set.add(utils.LRItem(lhs, rhs, dot, tuple(sorted(las))))
        merged_states.append(state_set)

    merged_transitions: Dict[int, Dict[str, int]] = {}
    for src, mapping in lr1_transitions.items():
        new_src = old_to_new[src]
        for sym, tgt in mapping.items():
            new_tgt = old_to_new[tgt]
            merged_transitions.setdefault(new_src, {})[sym] = new_tgt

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

    for idx, st in enumerate(merged_states):
        action_table[idx] = {}
        goto_table[idx] = {}
        for sym, tgt in merged_transitions.get(idx, {}).items():
            if sym in augmented.nonterminals:
                goto_table[idx][sym] = tgt

        for item in st:
            next_sym = item.next_symbol()
            if next_sym:
                if next_sym in augmented.terminals:
                    tgt = merged_transitions[idx][next_sym]
                    entry = {"type": "shift", "to": tgt}
                    existing = action_table[idx].get(next_sym)
                    if existing and existing != entry:
                        conflicts.append(conflict_entry(idx, next_sym, existing, entry))
                        continue
                    action_table[idx][next_sym] = entry
            else:
                if item.lhs == new_start:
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
                # Fallback: if lookaheads are missing due to merging, use FOLLOW to avoid missing actions
                if not item.lookaheads:
                    for la in follow_sets.get(item.lhs, set()):
                        entry = {"type": "reduce", "lhs": item.lhs, "rhs": list(item.rhs)}
                        existing = action_table[idx].get(la)
                        if existing and existing != entry:
                            conflicts.append(conflict_entry(idx, la, existing, entry))
                            continue
                        action_table[idx][la] = entry

    # Safety: ensure accept on endmarker for completed augmented start items
    for idx, state in enumerate(merged_states):
        for item in state:
            if item.lhs == new_start and item.dot == len(item.rhs):
                if utils.ENDMARKER not in action_table[idx]:
                    action_table[idx][utils.ENDMARKER] = {"type": "accept"}

    canonical_states = []
    for i, st in enumerate(merged_states):
        canonical_states.append(
            {
                "id": i,
                "items": [str(it) for it in sorted(st, key=lambda x: (x.lhs, x.rhs, x.dot, x.lookaheads))],
                "transitions": merged_transitions.get(i, {}),
            }
        )

    return action_table, goto_table, canonical_states, conflicts


parse = lr0_parser.parse

