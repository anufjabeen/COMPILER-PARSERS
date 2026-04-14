from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import utils


_id_counter = itertools.count()


@dataclass
class ParseNode:
    symbol: str
    children: List["ParseNode"] = field(default_factory=list)
    node_id: int = field(default_factory=lambda: next(_id_counter))

    def to_dict(self) -> Dict:
        return {
            "symbol": self.symbol,
            "children": [child.to_dict() for child in self.children],
        }


def build_branch(symbol: str, children: Optional[List[ParseNode]] = None) -> ParseNode:
    return ParseNode(symbol=symbol, children=list(children or []))


def build_ll1_parse_tree(grammar, parse_table: Dict[str, Dict[str, List[str]]], tokens: List[str]) -> Optional[ParseNode]:
    """
    Build a parse tree for LL(1) using top-down expansion.
    Returns root node on success, otherwise None.
    """
    input_stream = list(tokens) + [utils.ENDMARKER]
    root = ParseNode(grammar.start_symbol)
    stack: List[tuple[str, ParseNode]] = []
    stack.append((utils.ENDMARKER, ParseNode(utils.ENDMARKER)))
    stack.append((grammar.start_symbol, root))

    index = 0
    while stack:
        top_symbol, node = stack.pop()
        current_token = input_stream[index] if index < len(input_stream) else None

        if top_symbol == utils.ENDMARKER and current_token == utils.ENDMARKER:
            return root

        if top_symbol in grammar.terminals or top_symbol == utils.ENDMARKER:
            if top_symbol == current_token:
                node.symbol = current_token
                index += 1
                continue
            return None

        if top_symbol in grammar.nonterminals:
            prod = parse_table.get(top_symbol, {}).get(current_token)
            if not prod:
                return None
            if prod == [utils.EPSILON]:
                node.children.append(ParseNode(utils.EPSILON))
                continue
            children = [ParseNode(sym) for sym in prod]
            node.children.extend(children)
            for sym, child in reversed(list(zip(prod, children))):
                stack.append((sym, child))
            continue

        return None

    # Accept only if input consumed
    if index == len(input_stream) - 1:
        return root
    return None


def build_lr_parse_tree(augmented_grammar, action_table: Dict[int, Dict[str, Dict]], goto_table: Dict[int, Dict[str, int]], tokens: List[str]) -> Optional[ParseNode]:
    """
    Build a parse tree for LR-family parsers using bottom-up construction.
    Applies to LR(0), SLR(1), CLR(1), LALR(1).
    """
    input_stream = list(tokens) + [utils.ENDMARKER]
    state_stack: List[int] = [0]
    node_stack: List[ParseNode] = []
    index = 0

    while True:
        state = state_stack[-1]
        current_token = input_stream[index] if index < len(input_stream) else utils.ENDMARKER
        action = action_table.get(state, {}).get(current_token)
        if not action:
            return None

        if action["type"] == "shift":
            node_stack.append(ParseNode(current_token))
            state_stack.append(action["to"])
            index += 1
        elif action["type"] == "reduce":
            lhs = action["lhs"]
            rhs = action["rhs"]
            children: List[ParseNode] = []
            if rhs == [utils.EPSILON]:
                children = [ParseNode(utils.EPSILON)]
            else:
                for _ in rhs:
                    state_stack.pop()
                    children.insert(0, node_stack.pop())

            goto_state = goto_table[state_stack[-1]].get(lhs)
            if goto_state is None:
                return None
            parent = ParseNode(lhs, children)
            node_stack.append(parent)
            state_stack.append(goto_state)
        elif action["type"] == "accept":
            if len(node_stack) != 1:
                return None
            root = node_stack[-1]
            if root.symbol == augmented_grammar.start_symbol:
                if len(root.children) == 1:
                    root = root.children[0]

            return root
        else:
            return None

