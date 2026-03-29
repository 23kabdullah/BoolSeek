"""
main.py
=======
Command-line interface for the Boolean IR System.
Run this file directly for CLI mode, or import gui.py for GUI mode.

Usage:
    python main.py --speeches ./speeches --stopwords ./Stopword-List.txt
    python main.py --gui
"""

import os
import sys
import argparse
from ir_engine import IRSystem


# ─────────────────────────────────────────────
# CLI BANNER
# ─────────────────────────────────────────────

BANNER = r"""
╔══════════════════════════════════════════════════════════╗
║        BOOLEAN INFORMATION RETRIEVAL SYSTEM              ║
║        Trump Speeches  |  Inverted + Positional Index    ║
╚══════════════════════════════════════════════════════════╝

 Query syntax:
   term                         single term
   NOT term                     complement
   t1 AND t2                    intersection
   t1 OR t2                     union
   t1 AND t2 AND t3             3-term AND
   t1 OR t2 OR t3               3-term OR
   t1 AND (t2 OR t3)            grouped
   NOT (t1 AND t2)              NOT of AND
   t1 t2 /k                     proximity (within k words)
   Hillary Clinton              phrase (treated as AND)

 Type 'quit' or 'exit' to leave.
"""


def run_cli(ir: IRSystem):
    """Interactive command-line query loop."""
    print(BANNER)
    s = ir.stats()
    print(f"  Documents loaded : {s['num_docs']}")
    print(f"  Vocabulary size  : {s['vocab_size']:,} terms")
    print(f"  Stopwords        : {s['num_stopwords']}")
    print()

    while True:
        try:
            query = input("Query> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not query:
            continue
        if query.lower() in ('quit', 'exit'):
            print("Goodbye.")
            break

        doc_ids, explanation = ir.query(query)

        print(f"\n  [{explanation}]")
        print(f"  → {len(doc_ids)} document(s) found")
        if doc_ids:
            for doc_id in doc_ids:
                fname = ir.get_filename(doc_id)
                print(f"      Doc {doc_id:>3}  —  {fname}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Boolean IR System for Trump Speeches")

    parser.add_argument("--speeches",  default="speeches",
                        help="Path to folder containing speech .txt files")
    parser.add_argument("--stopwords", default="Stopword-List.txt",
                        help="Path to stopword list file")
    parser.add_argument("--indexdir",  default="indexes",
                        help="Directory to save/load indexes")
    parser.add_argument("--rebuild",   action="store_true",
                        help="Force rebuild of indexes even if saved ones exist")
    parser.add_argument("--gui",       action="store_true",
                        help="Launch the graphical user interface")

    args = parser.parse_args()

    # ── GUI mode ───────────────────────────────────────────────
    if args.gui:
        from gui import IRApp
        app = IRApp()
        # Pre-fill paths from arguments
        app.speeches_var.set(os.path.abspath(args.speeches))
        app.stopword_var.set(os.path.abspath(args.stopwords))
        app.indexdir_var.set(os.path.abspath(args.indexdir))
        app.mainloop()
        return

    # ── CLI mode ───────────────────────────────────────────────
    ir = IRSystem(
        speech_folder=args.speeches,
        stopword_file=args.stopwords,
        index_dir=args.indexdir
    )

    if not args.rebuild and ir.indexes_exist():
        print("Loading saved indexes…")
        ir.load_indexes()
    else:
        if not os.path.isdir(args.speeches):
            print(f"ERROR: Speeches folder not found: {args.speeches}")
            sys.exit(1)
        print("Building indexes…")
        ir.build_indexes()
        print("Saving indexes…")
        ir.save_indexes()

    run_cli(ir)


if __name__ == "__main__":
    main()
