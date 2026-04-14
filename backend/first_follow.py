from __future__ import annotations

from typing import Dict, List, Sequence, Set

import utils
from grammar import Grammar


def compute_first_sets(grammar: Grammar) -> Dict[str, Set[str]]:
    first: Dict[str, Set[str]] = {nt: set() for nt in grammar.nonterminals}

    changed = True
    while changed:
        changed = False
        for lhs, rhss in grammar.productions.items():
            for rhs in rhss:
                nullable_prefix = True
                for symbol in rhs:
                    if symbol == utils.EPSILON:
                        if utils.EPSILON not in first[lhs]:
                            first[lhs].add(utils.EPSILON)
                            changed = True
                        nullable_prefix = False
                        break

                    if symbol in grammar.terminals:
                        if symbol not in first[lhs]:
                            first[lhs].add(symbol)
                            changed = True
                        nullable_prefix = False
                        break

                    if symbol in grammar.nonterminals:
                        before = len(first[lhs])
                        first[lhs].update(first[symbol] - {utils.EPSILON})
                        if len(first[lhs]) != before:
                            changed = True
                        if utils.EPSILON in first[symbol]:
                            nullable_prefix = True
                            continue
                        nullable_prefix = False
                        break
                    # Unknown symbol treated as terminal
                    if symbol not in first[lhs]:
                        first[lhs].add(symbol)
                        changed = True
                    nullable_prefix = False
                    break

                if nullable_prefix:
                    if utils.EPSILON not in first[lhs]:
                        first[lhs].add(utils.EPSILON)
                        changed = True
    return first


def first_of_sequence(sequence: Sequence[str], first_sets: Dict[str, Set[str]], grammar: Grammar) -> Set[str]:
    result: Set[str] = set()
    if not sequence:
        result.add(utils.EPSILON)
        return result
    for symbol in sequence:
        if symbol == utils.EPSILON:
            result.add(utils.EPSILON)
            break
        if symbol in grammar.terminals:
            result.add(symbol)
            break
        if symbol in grammar.nonterminals:
            result.update(first_sets[symbol] - {utils.EPSILON})
            if utils.EPSILON in first_sets[symbol]:
                continue
            break
        # Treat unknown symbol as terminal-like
        result.add(symbol)
        break
    else:
        result.add(utils.EPSILON)
    return result


def compute_follow_sets(grammar: Grammar, first_sets: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    follow: Dict[str, Set[str]] = {nt: set() for nt in grammar.nonterminals}
    follow[grammar.start_symbol].add(utils.ENDMARKER)

    changed = True
    while changed:
        changed = False
        for lhs, rhss in grammar.productions.items():
            for rhs in rhss:
                for idx, symbol in enumerate(rhs):
                    if symbol not in grammar.nonterminals:
                        continue
                    beta = rhs[idx + 1 :]
                    first_beta = first_of_sequence(beta, first_sets, grammar)
                    before = len(follow[symbol])
                    follow[symbol].update(first_beta - {utils.EPSILON})
                    if utils.EPSILON in first_beta or not beta:
                        follow[symbol].update(follow[lhs])
                    if len(follow[symbol]) != before:
                        changed = True
    return follow

