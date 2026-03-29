"""
gui.py
======
Graphical User Interface for the Boolean IR System.
Built with Tkinter — no external GUI dependencies needed.

Features:
  - Folder/file selection for speeches and stopwords
  - Build indexes or load pre-built ones
  - Query panel supporting AND / OR / NOT / proximity
  - Results panel with doc names and count
  - Index browser tab (inverted index, positional index stats)
  - Gold standard query runner tab
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import json

# Local module
from ir_engine import IRSystem


# ══════════════════════════════════════════════════════════════
#  COLOUR PALETTE  (dark editorial theme)
# ══════════════════════════════════════════════════════════════
BG        = "#0f1117"   # deep navy-black
PANEL     = "#1a1d27"   # slightly lighter panel
ACCENT    = "#e8c84a"   # gold accent  (Trump campaign gold)
ACCENT2   = "#4a9eff"   # blue highlight
TEXT      = "#e8e8e8"   # primary text
SUBTEXT   = "#8a8fa8"   # secondary text
SUCCESS   = "#4caf6e"   # green
WARN      = "#e87a4a"   # orange-red
BORDER    = "#2c3047"   # subtle border
ENTRY_BG  = "#252839"   # input background


FONT_HEAD  = ("Georgia", 18, "bold")
FONT_SUBH  = ("Georgia", 12, "bold")
FONT_BODY  = ("Consolas", 10)
FONT_SMALL = ("Consolas", 9)
FONT_BTN   = ("Georgia", 10, "bold")


# ══════════════════════════════════════════════════════════════
#  HELPER WIDGETS
# ══════════════════════════════════════════════════════════════

def styled_button(parent, text, command, color=ACCENT, fg=BG, **kwargs):
    btn = tk.Button(
        parent, text=text, command=command,
        bg=color, fg=fg, font=FONT_BTN,
        relief="flat", bd=0, padx=14, pady=6,
        activebackground=ACCENT2, activeforeground=BG,
        cursor="hand2", **kwargs
    )
    return btn


def styled_label(parent, text, font=FONT_BODY, fg=TEXT, **kwargs):
    return tk.Label(parent, text=text, font=font,
                    bg=BG, fg=fg, **kwargs)


def styled_entry(parent, width=45, **kwargs):
    e = tk.Entry(parent, width=width, font=FONT_BODY,
                 bg=ENTRY_BG, fg=TEXT, insertbackground=ACCENT,
                 relief="flat", bd=4, **kwargs)
    return e


# ══════════════════════════════════════════════════════════════
#  MAIN APPLICATION WINDOW
# ══════════════════════════════════════════════════════════════

class IRApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Boolean IR System — Trump Speeches")
        self.configure(bg=BG)
        self.geometry("1100x720")
        self.minsize(900, 600)

        self.ir: IRSystem = None
        self.index_built = False

        self._build_ui()

    # ── Top header bar ─────────────────────────────────────────

    def _build_ui(self):
        self._build_header()
        self._build_notebook()
        self._build_statusbar()

    def _build_header(self):
        hdr = tk.Frame(self, bg=ACCENT, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(hdr, text="★  BOOLEAN IR SYSTEM",
                 font=("Georgia", 16, "bold"),
                 bg=ACCENT, fg=BG).pack(side="left", padx=20, pady=10)

        tk.Label(hdr, text="Trump Speeches  |  Inverted & Positional Index",
                 font=("Consolas", 10),
                 bg=ACCENT, fg="#3a2a00").pack(side="left", padx=4, pady=10)

    # ── Notebook tabs ──────────────────────────────────────────

    def _build_notebook(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",
                        background=PANEL, foreground=SUBTEXT,
                        font=FONT_BTN, padding=[14, 6])
        style.map("TNotebook.Tab",
                  background=[("selected", BORDER)],
                  foreground=[("selected", ACCENT)])

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=0, pady=0)

        self.tab_setup  = tk.Frame(nb, bg=BG)
        self.tab_query  = tk.Frame(nb, bg=BG)
        self.tab_index  = tk.Frame(nb, bg=BG)
        self.tab_gold   = tk.Frame(nb, bg=BG)

        nb.add(self.tab_setup,  text="  ⚙  Setup  ")
        nb.add(self.tab_query,  text="  🔍  Query  ")
        nb.add(self.tab_index,  text="  📋  Index Browser  ")
        nb.add(self.tab_gold,   text="  🏆  Gold Standard  ")

        self._build_setup_tab()
        self._build_query_tab()
        self._build_index_tab()
        self._build_gold_tab()

    # ── Status bar ─────────────────────────────────────────────

    def _build_statusbar(self):
        bar = tk.Frame(self, bg=BORDER, height=26)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        self.status_var = tk.StringVar(value="Ready. Configure paths and build indexes.")
        tk.Label(bar, textvariable=self.status_var,
                 font=FONT_SMALL, bg=BORDER, fg=SUBTEXT,
                 anchor="w").pack(side="left", padx=10)

    def set_status(self, msg, color=SUBTEXT):
        self.status_var.set(msg)

    # ══════════════════════════════════════════════════════════
    #  TAB 1 — SETUP
    # ══════════════════════════════════════════════════════════

    def _build_setup_tab(self):
        pad = dict(padx=20, pady=8)
        f = self.tab_setup

        styled_label(f, "Index Configuration",
                     font=FONT_SUBH, fg=ACCENT).pack(anchor="w", **pad)

        # Speeches folder
        row1 = tk.Frame(f, bg=BG)
        row1.pack(fill="x", **pad)
        styled_label(row1, "Speeches Folder:", fg=SUBTEXT).pack(side="left")
        self.speeches_var = tk.StringVar(value=os.path.abspath("speeches"))
        styled_entry(row1, textvariable=self.speeches_var, width=52).pack(side="left", padx=8)
        styled_button(row1, "Browse", self._browse_speeches,
                      color=BORDER, fg=TEXT).pack(side="left")

        # Stopwords file
        row2 = tk.Frame(f, bg=BG)
        row2.pack(fill="x", **pad)
        styled_label(row2, "Stopword File:  ", fg=SUBTEXT).pack(side="left")
        self.stopword_var = tk.StringVar(value=os.path.abspath("Stopword-List.txt"))
        styled_entry(row2, textvariable=self.stopword_var, width=52).pack(side="left", padx=8)
        styled_button(row2, "Browse", self._browse_stopwords,
                      color=BORDER, fg=TEXT).pack(side="left")

        # Index save dir
        row3 = tk.Frame(f, bg=BG)
        row3.pack(fill="x", **pad)
        styled_label(row3, "Index Save Dir: ", fg=SUBTEXT).pack(side="left")
        self.indexdir_var = tk.StringVar(value=os.path.abspath("indexes"))
        styled_entry(row3, textvariable=self.indexdir_var, width=52).pack(side="left", padx=8)
        styled_button(row3, "Browse", self._browse_indexdir,
                      color=BORDER, fg=TEXT).pack(side="left")

        # Separator
        tk.Frame(f, bg=BORDER, height=1).pack(fill="x", padx=20, pady=6)

        # Action buttons
        btn_row = tk.Frame(f, bg=BG)
        btn_row.pack(anchor="w", **pad)
        styled_button(btn_row, "▶  Build Indexes", self._build_indexes).pack(side="left", padx=4)
        styled_button(btn_row, "↺  Load Saved Indexes", self._load_indexes,
                      color=ACCENT2, fg=BG).pack(side="left", padx=4)

        # Progress / log
        styled_label(f, "Build Log:", fg=SUBTEXT).pack(anchor="w", padx=20, pady=(12, 2))
        self.build_log = scrolledtext.ScrolledText(
            f, height=14, font=FONT_SMALL,
            bg=PANEL, fg=TEXT, insertbackground=ACCENT,
            relief="flat", bd=0, wrap="word")
        self.build_log.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        # Stats row
        self.stats_var = tk.StringVar(value="—")
        styled_label(f, "", textvariable=self.stats_var,
                     fg=SUCCESS, font=FONT_SMALL).pack(anchor="w", padx=20, pady=4)

    def _browse_speeches(self):
        d = filedialog.askdirectory(title="Select Speeches Folder")
        if d:
            self.speeches_var.set(d)

    def _browse_stopwords(self):
        f = filedialog.askopenfilename(title="Select Stopword File",
                                       filetypes=[("Text", "*.txt"), ("All", "*.*")])
        if f:
            self.stopword_var.set(f)

    def _browse_indexdir(self):
        d = filedialog.askdirectory(title="Select Index Save Directory")
        if d:
            self.indexdir_var.set(d)

    def _log(self, msg):
        self.build_log.insert("end", msg + "\n")
        self.build_log.see("end")
        self.update_idletasks()

    def _build_indexes(self):
        speeches = self.speeches_var.get().strip()
        stopwords = self.stopword_var.get().strip()
        idx_dir = self.indexdir_var.get().strip()

        if not os.path.isdir(speeches):
            messagebox.showerror("Error", f"Speeches folder not found:\n{speeches}")
            return

        self.build_log.delete("1.0", "end")
        self.set_status("Building indexes…")

        def worker():
            try:
                self._log(f"Speech folder : {speeches}")
                self._log(f"Stopword file : {stopwords}")
                self._log(f"Index save dir: {idx_dir}")
                self._log("")

                self.ir = IRSystem(speeches, stopwords, idx_dir)

                self._log("Loading documents…")
                self.ir.build_indexes()
                s = self.ir.stats()
                self._log(f"✓ Loaded {s['num_docs']} documents")
                self._log(f"✓ Vocabulary: {s['vocab_size']:,} terms")
                self._log(f"✓ Stopwords : {s['num_stopwords']} words removed")

                self._log("\nSaving indexes to disk…")
                self.ir.save_indexes()
                self._log("✓ Indexes saved successfully!")

                self.index_built = True
                self.stats_var.set(
                    f"✓ Ready  |  Docs: {s['num_docs']}  |  "
                    f"Vocab: {s['vocab_size']:,}  |  Stopwords: {s['num_stopwords']}")
                self.set_status("Indexes built and saved.")
                self._log("\n✅ System ready for queries!")
                self._populate_index_browser()

            except Exception as e:
                self._log(f"\n❌ Error: {e}")
                import traceback
                self._log(traceback.format_exc())
                self.set_status("Error during indexing.")

        threading.Thread(target=worker, daemon=True).start()

    def _load_indexes(self):
        stopwords = self.stopword_var.get().strip()
        idx_dir = self.indexdir_var.get().strip()
        speeches = self.speeches_var.get().strip()

        self.build_log.delete("1.0", "end")
        self.set_status("Loading saved indexes…")

        def worker():
            try:
                self.ir = IRSystem(speeches, stopwords, idx_dir)
                if not self.ir.indexes_exist():
                    self._log("❌ No saved indexes found in that directory.")
                    self._log("   Please build indexes first.")
                    self.set_status("No saved indexes found.")
                    return

                self._log(f"Loading from: {idx_dir}")
                self.ir.load_indexes()
                s = self.ir.stats()
                self._log(f"✓ Docs   : {s['num_docs']}")
                self._log(f"✓ Vocab  : {s['vocab_size']:,} terms")
                self._log("✅ System ready for queries!")

                self.index_built = True
                self.stats_var.set(
                    f"✓ Ready  |  Docs: {s['num_docs']}  |  "
                    f"Vocab: {s['vocab_size']:,}")
                self.set_status("Indexes loaded.")
                self._populate_index_browser()

            except Exception as e:
                self._log(f"\n❌ Error: {e}")
                import traceback
                self._log(traceback.format_exc())
                self.set_status("Error loading indexes.")

        threading.Thread(target=worker, daemon=True).start()

    # ══════════════════════════════════════════════════════════
    #  TAB 2 — QUERY
    # ══════════════════════════════════════════════════════════

    def _build_query_tab(self):
        f = self.tab_query

        # ── Query examples helper ──────────────────────────────
        help_frame = tk.Frame(f, bg=PANEL)
        help_frame.pack(fill="x", padx=20, pady=(14, 4))
        tk.Label(help_frame,
                 text="Query syntax examples:",
                 font=FONT_SMALL, bg=PANEL, fg=ACCENT).grid(row=0, column=0, columnspan=6, sticky="w", padx=8, pady=4)

        examples = [
            ("running",           "Single term"),
            ("NOT hammer",        "NOT query"),
            ("actions AND wanted","AND query"),
            ("united OR plane",   "OR query"),
            ("pakistan OR afganistan OR aid", "3-term OR"),
            ("biggest AND ( near OR box )",  "AND + group"),
            ("after years /1",    "Proximity /k"),
            ("Hillary Clinton",   "Phrase (AND)"),
        ]
        for i, (ex, label) in enumerate(examples):
            btn = tk.Button(
                help_frame, text=ex,
                font=("Consolas", 8), bg=BORDER, fg=ACCENT2,
                relief="flat", bd=0, padx=6, pady=3, cursor="hand2",
                command=lambda q=ex: self._set_query(q))
            btn.grid(row=1 + i//4, column=i % 4, padx=4, pady=2, sticky="w")

        # ── Query input ────────────────────────────────────────
        qrow = tk.Frame(f, bg=BG)
        qrow.pack(fill="x", padx=20, pady=10)
        styled_label(qrow, "Query:", fg=SUBTEXT).pack(side="left")
        self.query_var = tk.StringVar()
        qe = styled_entry(qrow, textvariable=self.query_var, width=55)
        qe.pack(side="left", padx=10)
        qe.bind("<Return>", lambda e: self._run_query())
        styled_button(qrow, "Search ▶", self._run_query).pack(side="left")
        styled_button(qrow, "Clear", self._clear_query,
                      color=BORDER, fg=TEXT).pack(side="left", padx=6)

        # ── Results area ───────────────────────────────────────
        res_frame = tk.Frame(f, bg=BG)
        res_frame.pack(fill="both", expand=True, padx=20, pady=4)

        # Left: result list
        left = tk.Frame(res_frame, bg=BG)
        left.pack(side="left", fill="both", expand=True)

        self.result_count_var = tk.StringVar(value="Results: —")
        tk.Label(left, textvariable=self.result_count_var,
                 font=FONT_SUBH, bg=BG, fg=ACCENT).pack(anchor="w", pady=(0, 4))

        list_frame = tk.Frame(left, bg=BORDER, bd=1)
        list_frame.pack(fill="both", expand=True)
        self.result_list = tk.Listbox(
            list_frame, font=FONT_BODY,
            bg=PANEL, fg=TEXT, selectbackground=ACCENT2,
            selectforeground=BG, relief="flat", bd=0,
            activestyle="none")
        sb = tk.Scrollbar(list_frame, command=self.result_list.yview)
        self.result_list.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.result_list.pack(fill="both", expand=True)

        # Right: explanation / details
        right = tk.Frame(res_frame, bg=BG, width=280)
        right.pack(side="right", fill="y", padx=(16, 0))
        right.pack_propagate(False)

        styled_label(right, "Explanation", font=FONT_SUBH, fg=ACCENT).pack(anchor="w")
        self.explain_box = scrolledtext.ScrolledText(
            right, height=8, font=FONT_SMALL,
            bg=PANEL, fg=TEXT, relief="flat", bd=0, wrap="word")
        self.explain_box.pack(fill="both", expand=True)

    def _set_query(self, q):
        self.query_var.set(q)

    def _clear_query(self):
        self.query_var.set("")
        self.result_list.delete(0, "end")
        self.result_count_var.set("Results: —")
        self.explain_box.delete("1.0", "end")

    def _run_query(self):
        if not self.index_built or self.ir is None:
            messagebox.showwarning("Not Ready", "Please build or load indexes first.")
            return
        query = self.query_var.get().strip()
        if not query:
            return

        doc_ids, explanation = self.ir.query(query)

        # Populate list
        self.result_list.delete(0, "end")
        for doc_id in doc_ids:
            fname = self.ir.get_filename(doc_id)
            self.result_list.insert("end", f"  Doc {doc_id:>3}  —  {fname}")

        self.result_count_var.set(f"Results: {len(doc_ids)} document(s) found")
        self.explain_box.delete("1.0", "end")
        self.explain_box.insert("end",
            f"Query    : {query}\n"
            f"Operation: {explanation}\n\n"
            f"Doc IDs  : {sorted(doc_ids)}\n")
        self.set_status(f"Query done — {len(doc_ids)} result(s)")

    # ══════════════════════════════════════════════════════════
    #  TAB 3 — INDEX BROWSER
    # ══════════════════════════════════════════════════════════

    def _build_index_tab(self):
        f = self.tab_index

        styled_label(f, "Index Browser",
                     font=FONT_SUBH, fg=ACCENT).pack(anchor="w", padx=20, pady=(12, 4))

        # Search bar
        srow = tk.Frame(f, bg=BG)
        srow.pack(fill="x", padx=20, pady=4)
        styled_label(srow, "Look up term:", fg=SUBTEXT).pack(side="left")
        self.idx_search_var = tk.StringVar()
        se = styled_entry(srow, textvariable=self.idx_search_var, width=30)
        se.pack(side="left", padx=8)
        se.bind("<Return>", lambda e: self._lookup_term())
        styled_button(srow, "Look Up", self._lookup_term, color=ACCENT2, fg=BG).pack(side="left")

        self.idx_result = scrolledtext.ScrolledText(
            f, height=12, font=FONT_BODY,
            bg=PANEL, fg=TEXT, relief="flat", bd=0, wrap="word")
        self.idx_result.pack(fill="both", expand=True, padx=20, pady=8)

        styled_label(f, "Top 50 terms by document frequency:",
                     fg=SUBTEXT, font=FONT_SMALL).pack(anchor="w", padx=20)
        self.top_terms_box = scrolledtext.ScrolledText(
            f, height=8, font=FONT_SMALL,
            bg=PANEL, fg=SUBTEXT, relief="flat", bd=0, wrap="word")
        self.top_terms_box.pack(fill="x", padx=20, pady=(2, 12))

    def _lookup_term(self):
        if not self.index_built:
            return
        raw = self.idx_search_var.get().strip()
        if not raw:
            return
        term = self.ir.preprocessor.process_query_term(raw)
        posting = self.ir.inv_index.get_posting(term)
        positions_sample = {}
        for doc_id in posting[:10]:  # Show positions for first 10 docs
            pos = self.ir.pos_index.get_positions(term, doc_id)
            positions_sample[doc_id] = pos[:8]  # First 8 positions

        self.idx_result.delete("1.0", "end")
        self.idx_result.insert("end",
            f"Raw term     : {raw}\n"
            f"Stemmed      : {term}\n"
            f"Doc frequency: {len(posting)}\n"
            f"Posting list : {posting}\n\n"
            f"Positions (first 10 docs, first 8 positions each):\n"
        )
        for doc_id, pos in positions_sample.items():
            fname = self.ir.get_filename(doc_id)
            self.idx_result.insert("end", f"  Doc {doc_id} ({fname}): {pos}\n")

    def _populate_index_browser(self):
        if not self.index_built:
            return
        # Sort terms by doc frequency descending
        top = sorted(self.ir.inv_index.index.items(),
                     key=lambda x: len(x[1]), reverse=True)[:50]
        self.top_terms_box.delete("1.0", "end")
        for term, posting in top:
            self.top_terms_box.insert(
                "end", f"{term:<20} df={len(posting):>4}   docs={posting[:8]}{'…' if len(posting)>8 else ''}\n")

    # ══════════════════════════════════════════════════════════
    #  TAB 4 — GOLD STANDARD
    # ══════════════════════════════════════════════════════════

    def _build_gold_tab(self):
        f = self.tab_gold

        styled_label(f, "Gold Standard Query Evaluation",
                     font=FONT_SUBH, fg=ACCENT).pack(anchor="w", padx=20, pady=(12, 4))

        # File picker
        grow = tk.Frame(f, bg=BG)
        grow.pack(fill="x", padx=20, pady=4)
        styled_label(grow, "Query file:", fg=SUBTEXT).pack(side="left")
        self.gold_file_var = tk.StringVar(value=os.path.abspath("Querry_List.txt"))
        styled_entry(grow, textvariable=self.gold_file_var, width=48).pack(side="left", padx=8)
        styled_button(grow, "Browse", self._browse_gold,
                      color=BORDER, fg=TEXT).pack(side="left")
        styled_button(grow, "▶  Run All", self._run_gold,
                      color=ACCENT).pack(side="left", padx=10)

        self.gold_output = scrolledtext.ScrolledText(
            f, font=FONT_SMALL,
            bg=PANEL, fg=TEXT, relief="flat", bd=0, wrap="word")
        self.gold_output.pack(fill="both", expand=True, padx=20, pady=8)

        # Tag colors
        self.gold_output.tag_config("query",   foreground=ACCENT,  font=("Consolas", 10, "bold"))
        self.gold_output.tag_config("match",   foreground=SUCCESS)
        self.gold_output.tag_config("nomatch", foreground=WARN)
        self.gold_output.tag_config("info",    foreground=SUBTEXT)

    def _browse_gold(self):
        f = filedialog.askopenfilename(title="Select Query File",
                                       filetypes=[("Text", "*.txt"), ("All", "*.*")])
        if f:
            self.gold_file_var.set(f)

    def _run_gold(self):
        if not self.index_built:
            messagebox.showwarning("Not Ready", "Please build or load indexes first.")
            return
        gfile = self.gold_file_var.get().strip()
        if not os.path.exists(gfile):
            messagebox.showerror("Error", f"File not found:\n{gfile}")
            return

        # Parse gold file: alternating query / result-set lines
        queries = []
        with open(gfile, 'r', encoding='utf-8', errors='ignore') as fh:
            lines = [l.rstrip('\r\n') for l in fh.readlines()]

        i = 0
        while i < len(lines):
            qline = lines[i].strip()
            if not qline:
                i += 1
                continue
            if i + 1 < len(lines) and lines[i + 1].strip().startswith('{'):
                gold_line = lines[i + 1].strip()
                # Parse set from string like {'0', '1', '2'}
                try:
                    gold_set = set(
                        int(x.strip().strip("'\""))
                        for x in gold_line.strip('{}').split(',')
                        if x.strip().strip("'\"").isdigit()
                    )
                except Exception:
                    gold_set = set()
                queries.append((qline, gold_set))
                i += 2
            else:
                i += 1

        out = self.gold_output
        out.delete("1.0", "end")
        out.insert("end", f"Running {len(queries)} gold standard queries…\n\n", "info")

        total_match = 0
        for qtext, gold_set in queries:
            result_ids, explanation = self.ir.query(qtext)
            result_set = set(result_ids)

            # Intersection with available docs only
            available = self.ir.inv_index.all_doc_ids
            gold_available = gold_set & available

            precision = len(result_set & gold_available) / len(result_set) if result_set else 0
            recall    = len(result_set & gold_available) / len(gold_available) if gold_available else 1

            match_icon = "✓" if result_set == gold_available else "≈"
            if result_set == gold_available:
                total_match += 1

            out.insert("end", f"\nQuery: {qtext}\n", "query")
            out.insert("end",
                f"  Got     : {sorted(result_set)}\n"
                f"  Expected: {sorted(gold_available)} (from available docs)\n"
                f"  {match_icon}  Precision={precision:.2f}  Recall={recall:.2f}\n",
                "match" if result_set == gold_available else "nomatch")

        out.insert("end",
            f"\n{'─'*60}\n"
            f"Exact matches (within loaded docs): {total_match}/{len(queries)}\n",
            "info")

    # ══════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = IRApp()
    app.mainloop()