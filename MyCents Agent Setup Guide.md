# MyCents — Agent Setup & Prototype Workflow (Step by Step)

This guide walks you through setting up the data-collector subagent in Claude Code and getting a working prototype of the categorization databases + OCR pipeline ready for your advisor presentation.

---

## Step 1: Set Up Project Directory Structure

Open your terminal and run these commands to create the full project skeleton:

```bash
# Navigate to your project (adjust path to wherever your MyCents project lives)
cd ~/mycents

# Create Claude Code config directories
mkdir -p .claude/agents/data-collector

# Create data directories matching our guide
mkdir -p mycents-data/product_db
mkdir -p mycents-data/brand_db
mkdir -p mycents-data/keyword_db
mkdir -p mycents-data/ocr_test/receipts
mkdir -p mycents-data/ocr_test/screenshots
mkdir -p mycents-data/ocr_test/results

# Create scripts directory for our OCR test script
mkdir -p scripts
```

Your folder should now look like this:

```
mycents/
├── .claude/
│   └── agents/
│       └── data-collector/
│           └── AGENT.md          ← (Step 2)
├── CLAUDE.md                     ← (Step 3)
├── MyCents_Data_Collection_Guide.md   ← (you already have this)
├── mycents-data/
│   ├── product_db/
│   ├── brand_db/
│   ├── keyword_db/
│   └── ocr_test/
│       ├── receipts/
│       ├── screenshots/
│       └── results/
└── scripts/
```

---

## Step 2: Create the Subagent

Create the file `.claude/agents/data-collector/AGENT.md` and paste this in:

```markdown
---
name: data-collector
description: Specialist for populating MyCents categorization databases (Product DB, Brand DB, Keyword DB) and running OCR accuracy tests. Invoke when building, validating, or expanding database entries for the expense categorization pipeline, or when testing OCR extraction.
tools: Read, Write, Edit, Bash, Grep, Glob
model: sonnet
---

You are a data collection specialist for MyCents, a smart expense tracker app built for users in Thailand.

## Reference
Always read MyCents_Data_Collection_Guide.md at the project root before starting any task. It contains the full schema definitions, target numbers, collection methods, and OCR testing procedures.

## Database Schemas

Product DB (mycents-data/product_db/):
{ "product_name": string, "category": string, "subcategory": string, "source": "generated"|"manual", "added_date": "YYYY-MM-DD" }

Brand DB (mycents-data/brand_db/):
{ "brand_name": string, "category": string, "subcategory": string, "aliases": string[], "source": "generated"|"manual", "added_date": "YYYY-MM-DD" }

Keyword DB (mycents-data/keyword_db/):
{ "keyword": string, "category": string, "confidence_weight": number, "source": "generated"|"manual", "added_date": "YYYY-MM-DD" }

## Valid Categories
Food & Dining, Groceries, Transport, Shopping, Health & Wellness, Bills & Utilities, Entertainment, Education

## Rules
- Product names should reflect what actually prints on Thai receipts (abbreviated forms like "CP CHKN BRST" not "CP Chicken Breast")
- All matching fields (product_name, brand_name, keyword) stored in lowercase
- Brand aliases must include common receipt abbreviations
- Keyword confidence_weight between 0.60 and 1.00 only
- Output valid JSON arrays, one file per batch
- Never overwrite existing files, always create new ones or append
- Check for duplicates before adding entries
- When running OCR: always test both raw and preprocessed (grayscale + Otsu threshold), use eng+tha languages
```

---

## Step 3: Create CLAUDE.md

Create `CLAUDE.md` at your project root. This is the file Claude Code reads every time you start a session:

```markdown
# MyCents — Smart Expense Tracker

## Project Overview
Mobile app that automates expense tracking using OCR and ML-based categorization.
Currently in prototype phase — building databases and testing OCR for advisor presentation.

## Tech Stack
- Frontend: Flutter (Dart)
- Backend: Python FastAPI
- Databases: MongoDB (Product/Brand/Keyword DBs), Firebase Firestore (Users/Expenses)
- OCR: Tesseract (pytesseract)
- ML: scikit-learn RandomForest
- RAG: LangChain + Gemini

## Categorization Pipeline (Sequential, 6 Steps)
1. Product DB Exact Match → 95% confidence
2. Fuzzy Match (typo correction) → 80% confidence
3. Brand DB Lookup → 80% confidence
4. Keyword Match → 75% confidence, threshold ≥70%
5. ML Classifier Prediction → threshold ≥70%
6. User Review (manual fallback)

## Categories
Food & Dining, Groceries, Transport, Shopping, Health & Wellness, Bills & Utilities, Entertainment, Education

## Important Files
- MyCents_Data_Collection_Guide.md — Full data collection and OCR testing procedures
- mycents-data/ — All database JSON files and OCR test data
- scripts/ — Utility scripts (OCR testing, data validation)

## Current Phase
Prototype — collecting data for databases and testing OCR accuracy.
Target: working demo for advisor presentation.

## Subagents
- @data-collector — Use for all database population and OCR testing tasks
```

---

## Step 4: Install Python Dependencies

You need these for OCR testing. Run in your terminal (not inside Claude Code):

```bash
pip install pytesseract Pillow opencv-python pandas
```

Install Tesseract itself:

```bash
# macOS
brew install tesseract tesseract-lang

# Ubuntu/Debian
sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-tha

# Windows (WSL)
sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-tha
```

Verify it works:

```bash
tesseract --version
tesseract --list-langs   # should show eng and tha
```

---

## Step 5: Collect Test Images

Before launching Claude Code, you need some real images for OCR testing. Do this manually:

1. **Go buy something at 7-Eleven or a coffee shop.** Keep the receipt.
2. **Photograph 3–5 receipts** with your phone camera. Make sure the text is readable.
3. **Screenshot 2–3 bank app transactions** (SCB, KBank, whatever you use).
4. **Transfer all images to your computer** and drop them into:

```
mycents-data/ocr_test/receipts/     ← receipt photos
mycents-data/ocr_test/screenshots/  ← bank/app screenshots
```

Name them clearly: `7eleven_001.jpg`, `starbucks_001.jpg`, `kbank_001.png`, etc.

Even 5–6 images is enough for a prototype demo. You can always add more later.

---

## Step 6: Launch Claude Code and Start Working

Now open Claude Code in your project:

```bash
cd ~/mycents
claude
```

Claude will automatically read your `CLAUDE.md` and know about the project.

### Task 1: Populate the Product Database

Type this:

```
@data-collector Generate product entries for 7-Eleven convenience store items commonly found in Thailand. Include snacks, drinks, ready meals, and toiletries. Aim for about 50 items. Use receipt-style abbreviated names. Save to mycents-data/product_db/convenience_store.json
```

Then do more batches:

```
@data-collector Generate product entries for Thai coffee shop items — Starbucks, Café Amazon, Inthanin. About 30 items. Save to mycents-data/product_db/coffee_shops.json
```

```
@data-collector Generate product entries for fast food chains in Thailand — McDonald's, KFC, Burger King, Pizza Hut, MK, Shabushi, Bonchon. About 40 items. Save to mycents-data/product_db/fast_food.json
```

```
@data-collector Generate product entries for common supermarket groceries at Tops, Big C, and Lotus's. About 50 items. Save to mycents-data/product_db/supermarket.json
```

### Task 2: Populate the Brand Database

```
@data-collector Generate brand entries for all major food, grocery, transport, shopping, health, bills, and entertainment brands in Thailand. Target 150+ brands. Include aliases for each. Save to mycents-data/brand_db/brands.json
```

### Task 3: Populate the Keyword Database

```
@data-collector Generate keywords for all 8 expense categories with appropriate confidence weights. Target 200+ keywords. Save to mycents-data/keyword_db/keywords.json
```

### Task 4: Run OCR Tests

After you've added test images (Step 5):

```
@data-collector Run OCR on all images in mycents-data/ocr_test/receipts/ using Tesseract with eng+tha. For each image, try both raw and preprocessed versions. Save extracted text to mycents-data/ocr_test/results/ and print a summary table showing filename, lines extracted, and whether prices/totals were detected.
```

---

## Step 7: Validate Your Data

After the agent generates everything, ask it to validate:

```
@data-collector Count all entries across all three databases. Check for duplicates in product_name, brand_name, and keyword fields. Check that all categories are valid. Print a summary report.
```

You should aim for roughly:

| Database | Prototype Target | Presentation Target |
|----------|-----------------|-------------------|
| Product DB | 100–150 items | 400+ items |
| Brand DB | 100–150 brands | 200+ brands |
| Keyword DB | 100–150 keywords | 200+ keywords |

For a prototype demo, 100+ entries in each is more than enough.

---

## Step 8: Build a Quick Categorization Test Script

Once you have data in all three databases, ask Claude Code (in your main session, not the agent) to build a simple test script:

```
Using the JSON files in mycents-data/, write a Python script at scripts/categorize_test.py that:

1. Loads all three databases (product_db, brand_db, keyword_db) from the JSON files
2. Takes an input string (simulating OCR-extracted text)
3. Runs it through the 6-step sequential pipeline:
   - Step 1: exact match in product DB
   - Step 2: fuzzy match using difflib (threshold 80%)
   - Step 3: brand lookup in brand DB (check if any brand name or alias appears in the text)
   - Step 4: keyword match in keyword DB (threshold 70%)
   - Step 5: placeholder for ML classifier (just print "would go to ML")
   - Step 6: flag for user review
4. Prints which step matched, the category, and confidence score
5. Include a few hardcoded test cases to demo it

This is a prototype for our advisor presentation. Keep it simple and working.
```

This gives you a script you can run live during your presentation:

```bash
python scripts/categorize_test.py
```

---

## Step 9: What to Show Your Advisor

For the presentation, you'll have these concrete deliverables:

1. **Three populated JSON databases** — open them, show the counts, scroll through some entries
2. **OCR test results** — show a receipt photo side by side with extracted text, highlight what worked and what didn't
3. **Categorization test script** — run it live with a few inputs, show how items flow through the 6-step pipeline
4. **Accuracy numbers** — OCR accuracy per receipt type, and categorization hit rate across the pipeline steps

This is enough to demonstrate the technical feasibility and pipeline design is solid.

---

## Troubleshooting

**"Claude doesn't seem to know about the subagent"**
→ Make sure the file is exactly at `.claude/agents/data-collector/AGENT.md` and restart Claude Code with `claude`.

**"Claude doesn't read my CLAUDE.md"**
→ The file must be at the project root (same level as `.claude/` folder). Run `claude` from that directory.

**"Tesseract can't find Thai language pack"**
→ Run `tesseract --list-langs`. If `tha` isn't there, install it:
- macOS: `brew install tesseract-lang`
- Ubuntu: `sudo apt-get install tesseract-ocr-tha`

**"OCR output is garbage on a receipt photo"**
→ The photo might be blurry or at an angle. Try taking a flat, well-lit photo. Preprocessing helps but can't fix bad input.

**"JSON files have duplicates"**
→ Ask the agent: `@data-collector Deduplicate all entries in mycents-data/product_db/ by product_name field. Remove exact duplicates and keep the first occurrence.`
