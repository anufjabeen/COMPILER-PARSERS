# CFG Parser Workbench

Interactive playground for LL(1), LR(0), SLR(1), CLR(1), and LALR(1) parser construction and evaluation.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate  # or source .venv/bin/activate on Unix
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## Features
- Grammar definition with epsilon (`ε`) and custom start symbol
- FIRST and FOLLOW computation
- LL(1) parse table generation
- LR(0), SLR(1), CLR(1), LALR(1) canonical collections with ACTION/GOTO tables
- Conflict detection and reporting
- Input string parsing with visual parse tree (D3 with zoom & pan)
- Responsive, warm-themed UI with tabbed outputs

