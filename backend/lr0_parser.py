from __future__ import annotations

from typing import Dict, List, Set, Tuple

import utils, parse_tree
from grammar import Grammar


def closure(items: Set[utils.LRItem], grammar: Grammar) -> Set[utils.LRItem]:
    """LR(0) closure."""
    closure_set = set(items)
    changed = True
    while changed:
        changed = False
        new_items: Set[utils.LRItem] = set()
        for item in list(closure_set):
            next_sym = item.next_symbol()
            if next_sym and next_sym in grammar.nonterminals:
                for prod in grammar.productions[next_sym]:
                    candidate = utils.LRItem(next_sym, tuple(prod), 0, ())
                    if candidate not in closure_set:
                        new_items.add(candidate)
        if new_items:
            closure_set.update(new_items)
            changed = True
    return closure_set


def goto(items: Set[utils.LRItem], symbol: str, grammar: Grammar) -> Set[utils.LRItem]:
    moved = {item.move_dot() for item in items if item.next_symbol() == symbol}
    if not moved:
        return set()
    return closure(moved, grammar)


def canonical_collection(grammar: Grammar) -> Tuple[List[Set[utils.LRItem]], Dict[int, Dict[str, int]]]:
    states: List[Set[utils.LRItem]] = []
    transitions: Dict[int, Dict[str, int]] = {}

    start_item = utils.LRItem(grammar.start_symbol, tuple(grammar.productions[grammar.start_symbol][0]), 0, ())
    start_state = closure({start_item}, grammar)
    states.append(start_state)

    queue = [0]
    while queue:
        idx = queue.pop(0)
        state = states[idx]
        symbols = {item.next_symbol() for item in state if item.next_symbol()}
        for sym in symbols:
            tgt = goto(state, sym, grammar)
            if not tgt:
                continue
            if tgt not in states:
                states.append(tgt)
                queue.append(len(states) - 1)
            target_index = states.index(tgt)
            transitions.setdefault(idx, {})[sym] = target_index
    return states, transitions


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


def build_tables(grammar: Grammar) -> Tuple[Dict[int, Dict[str, Dict]], Dict[int, Dict[str, int]], List[Dict], List[Dict]]:
    """
    Return (action_table, goto_table, canonical_states, conflicts)
    action_table format: state -> terminal -> {"type": "shift"/"reduce"/"accept", ...}
    """
    augmented, new_start = grammar.augmented()
    states, transitions = canonical_collection(augmented)
    action_table: Dict[int, Dict[str, Dict]] = {}
    goto_table: Dict[int, Dict[str, int]] = {}
    conflicts: List[Dict] = []

    prod_lookup = { (lhs, tuple(rhs)): (lhs, list(rhs)) for lhs, rhs in augmented.production_list() }

    for idx, state in enumerate(states):
        action_table.setdefault(idx, {})
        goto_table.setdefault(idx, {})

        # GOTO entries for non-terminals
        for sym, target in transitions.get(idx, {}).items():
            if sym in augmented.nonterminals:
                goto_table[idx][sym] = target

        for item in state:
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

                for term in augmented.terminals + [utils.ENDMARKER]:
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
                "items": [str(it) for it in sorted(st, key=lambda x: (x.lhs, x.rhs, x.dot))],
                "transitions": {sym: tgt for sym, tgt in transitions.get(i, {}).items()},
            }
        )

    return action_table, goto_table, canonical_states, conflicts


def parse(augmented: Grammar, action_table: Dict[int, Dict[str, Dict]], goto_table: Dict[int, Dict[str, int]], tokens: List[str]):
    """
    LR parsing using generated tables.
    Returns (accepted, message, root_node or None).
    """
    input_stream = list(tokens) + [utils.ENDMARKER]
    state_stack: List[int] = [0]
    index = 0
    accepted = False
    message = ""

    while True:
        state = state_stack[-1]
        current_token = input_stream[index] if index < len(input_stream) else utils.ENDMARKER
        action = action_table.get(state, {}).get(current_token)
        if not action:
            return False, f"No action for state {state} on '{current_token}'", None

        if action["type"] == "shift":
            state_stack.append(action["to"])
            index += 1
        elif action["type"] == "reduce":
            lhs = action["lhs"]
            rhs = action["rhs"]
            if rhs != [utils.EPSILON]:
                for _ in rhs:
                    state_stack.pop()
            goto_state = goto_table[state_stack[-1]].get(lhs)
            if goto_state is None:
                return False, f"GOTO undefined for state {state_stack[-1]} on {lhs}", None
            state_stack.append(goto_state)
        elif action["type"] == "accept":
            accepted = True
            message = "String accepted."
            break
        else:
            return False, f"Unknown action {action}", None

    parse_root = parse_tree.build_lr_parse_tree(augmented, action_table, goto_table, tokens) if accepted else None
    return accepted, message, parse_root

