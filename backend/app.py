from __future__ import annotations

import traceback
from pathlib import Path
from typing import Dict, List

from flask import Flask, jsonify, request, send_from_directory

import clr_parser, first_follow, lalr_parser, ll1_parser, lr0_parser, slr_parser, utils
from grammar import Grammar

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(BASE_DIR / "static"),
        template_folder=str(BASE_DIR / "templates"),
        static_url_path="/static",
    )

    @app.route("/")
    def index():
        return send_from_directory(app.template_folder, "index.html")

    @app.route("/api/generate", methods=["POST"])
    def generate():
        try:
            payload = request.get_json(force=True) or {}
            grammar_text: str = payload.get("grammar", "")
            start_symbol: str | None = payload.get("startSymbol") or None
            parser_type: str = (payload.get("parserType") or "LL(1)").upper()
            input_string: str = payload.get("inputString", "")

            grammar = Grammar.from_text(grammar_text, start_symbol)
            augmented, augmented_start = grammar.augmented()
            first_sets = first_follow.compute_first_sets(grammar)
            follow_sets = first_follow.compute_follow_sets(grammar, first_sets)

            tokens = utils.tokenize_input(input_string, set(grammar.terminals))

            action_table: Dict[int, Dict[str, Dict]] | None = None
            goto_table: Dict[int, Dict[str, int]] | None = None
            canonical: List[Dict] = []
            conflicts: List[Dict] = []
            parse_root = None
            accepted = False
            message = ""

            action_display = None
            goto_display = None
            conflict_info: Dict = {"hasConflict": False, "type": None, "summary": "", "entries": []}
            action_conflict_cells: List[Dict] = []

            if parser_type in ("LL(1)", "LL1"):
                table, conflict_info = ll1_parser.build_table(grammar, first_sets, follow_sets)
                conflicts = conflict_info.get("entries", [])
                if conflict_info["hasConflict"]:
                    accepted = False
                    message = conflict_info["summary"]
                    parse_root = None
                else:
                    result = ll1_parser.parse(grammar, table, tokens)
                    accepted, message, parse_root = result.accepted, result.message, result.root
                action_display = {
                    nt: {t: " ".join(rhs) if rhs != [utils.EPSILON] else utils.EPSILON for t, rhs in col.items()}
                    for nt, col in table.items()
                }
                action_table = {}
                goto_table = {}
                goto_display = {}
            elif parser_type in ("LR(0)", "LR0"):
                action_table, goto_table, canonical, conflicts = lr0_parser.build_tables(grammar)
                if conflicts:
                    accepted, message, parse_root = False, conflicts[0]["message"], None
                else:
                    accepted, message, parse_root = lr0_parser.parse(augmented, action_table, goto_table, tokens)
                action_display = utils.stringify_action_table(action_table)
                goto_display = utils.stringify_goto_table(goto_table)
            elif parser_type in ("SLR(1)", "SLR1", "SLR"):
                action_table, goto_table, canonical, conflicts = slr_parser.build_tables(grammar)
                if conflicts:
                    accepted, message, parse_root = False, conflicts[0]["message"], None
                else:
                    accepted, message, parse_root = slr_parser.parse(augmented, action_table, goto_table, tokens)
                action_display = utils.stringify_action_table(action_table)
                goto_display = utils.stringify_goto_table(goto_table)
            elif parser_type in ("CLR(1)", "LR(1)", "CLR1", "LR1"):
                action_table, goto_table, canonical, conflicts = clr_parser.build_tables(grammar)
                if conflicts:
                    accepted, message, parse_root = False, conflicts[0]["message"], None
                else:
                    accepted, message, parse_root = clr_parser.parse(augmented, action_table, goto_table, tokens)
                action_display = utils.stringify_action_table(action_table)
                goto_display = utils.stringify_goto_table(goto_table)
            elif parser_type in ("LALR(1)", "LALR"):
                action_table, goto_table, canonical, conflicts = lalr_parser.build_tables(grammar)
                if conflicts:
                    accepted, message, parse_root = False, conflicts[0]["message"], None
                else:
                    accepted, message, parse_root = lalr_parser.parse(augmented, action_table, goto_table, tokens)
                action_display = utils.stringify_action_table(action_table)
                goto_display = utils.stringify_goto_table(goto_table)
            else:
                return jsonify({"error": f"Unknown parser type: {parser_type}"}), 400

            if conflicts and not conflict_info["hasConflict"]:
                conflict_info = {
                    "hasConflict": True,
                    "type": "LR",
                    "summary": conflicts[0]["message"],
                    "entries": conflicts,
                }
            action_conflict_cells = [
                {"state": str(c.get("state")), "symbol": c.get("symbol")} for c in conflicts if "state" in c
            ]

            augmented_rules = [
                utils.production_to_text(lhs, rhs) for lhs, rhs in augmented.production_list()
            ]

            response = {
                "parserType": parser_type,
                "augmentedGrammar": augmented_rules,
                "firstSets": utils.format_set_map(first_sets),
                "followSets": utils.format_set_map(follow_sets),
                "canonicalCollection": canonical,
                "actionTable": action_display,
                "gotoTable": goto_display,
                "parseTree": parse_root.to_dict() if parse_root else None,
                "parsingResult": {"accepted": accepted, "message": message},
                "conflicts": conflicts,
                "conflictInfo": conflict_info,
                "actionConflictCells": action_conflict_cells,
                "tokens": tokens + [utils.ENDMARKER],
            }
            return jsonify(response)
        except Exception as exc:  # pragma: no cover
            traceback.print_exc()
            return jsonify({"error": str(exc)}), 400

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)