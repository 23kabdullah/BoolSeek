# Boolean IR System — Trump Speeches
## Information Retrieval Assignment

---

## Files
```
ir_engine.py        ← Core engine (preprocessor, indexes, query processor)
gui.py              ← Tkinter GUI application
main.py             ← Entry point (CLI + GUI launcher)
requirements.txt    ← Dependencies (none beyond stdlib!)
```

---

## Setup

### 1. Folder Structure
```
your_project/
├── ir_engine.py
├── gui.py
├── main.py
├── Stopword-List.txt
├── speeches/
│   ├── speech_0.txt
│   ├── speech_1.txt
│   └── ... (all 56 speeches)
└── indexes/          ← auto-created when you build
```

### 2. Install Requirements
```bash
pip install -r requirements.txt
```
> No external libraries needed beyond Python's standard library!

---

## Running

### GUI Mode (Recommended — gets bonus marks)
```bash
python main.py --gui
```

Or with explicit paths:
```bash
python main.py --gui --speeches ./speeches --stopwords ./Stopword-List.txt
```

### CLI Mode
```bash
python main.py --speeches ./speeches --stopwords ./Stopword-List.txt
```

### Force rebuild of indexes
```bash
python main.py --rebuild --speeches ./speeches
```

---

## Query Syntax

| Query | Meaning |
|-------|---------|
| `running` | Single term |
| `NOT hammer` | Documents NOT containing "hammer" |
| `actions AND wanted` | Documents with BOTH terms |
| `united OR plane` | Documents with EITHER term |
| `t1 AND t2 AND t3` | 3-term AND |
| `t1 OR t2 OR t3` | 3-term OR |
| `biggest AND ( near OR box )` | Grouped query |
| `NOT (united AND plane)` | NOT of AND |
| `after years /1` | Proximity: "after" and "years" within 1 word |
| `Hillary Clinton` | Phrase query (treated as AND) |

---

## Architecture

### Preprocessing Pipeline
1. **Case folding** — convert all text to lowercase
2. **Tokenization** — extract alphabetic tokens via regex `[a-z]+`
3. **Stopword removal** — filter against provided stopword list
4. **Stemming** — Porter Stemmer (pure Python, no external libs)

### Inverted Index
- Maps each term → sorted list of document IDs (posting list)
- Binary presence model: term is either present (1) or absent (0)
- Saved to `indexes/inverted_index.json`

### Positional Index
- Maps each term → {doc_id → [positions]}
- Positions are token offsets in the document
- Used for proximity queries `t1 t2 /k`
- Saved to `indexes/positional_index.json`

### Boolean Query Processor
- Parses free-form boolean expressions
- Supports: AND, OR, NOT, grouped expressions, proximity
- Uses set operations on posting lists for efficient evaluation

---

## Gold Standard Evaluation
In the GUI, go to the **Gold Standard** tab, point it to `Querry_List.txt`,
and click **Run All** to evaluate all 10 example queries and see
precision/recall against the gold standard.

---

## Notes
- When you get the remaining speeches (up to speech_55.txt), just place them
  in the `speeches/` folder and rebuild the indexes. No code changes needed.
- The system auto-loads saved indexes if they exist, saving rebuild time.
