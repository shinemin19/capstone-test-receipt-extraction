# MyCents — Data Collection & OCR Testing Guide

## Overview

This guide covers two critical tasks for the MyCents categorization pipeline:

1. **Database Data Collection** — Populating the Product DB, Brand DB, and Keyword DB used in Steps 1–4 of our sequential categorization pipeline.
2. **OCR Testing** — Evaluating Tesseract OCR accuracy across different receipt formats and bank screenshots.

---

## Part 1: Database Data Collection

Our categorization pipeline relies on three separate MongoDB databases that are queried sequentially. Each serves a distinct purpose and requires a different data collection approach.

### 1.1 Product Database (Step 1 — Exact Match)

**Purpose:** Maps specific product names directly to categories. This is the first and most confident step (95% confidence).

**Schema:**

```json
{
  "product_name": "Big Mac",
  "category": "Food & Dining",
  "subcategory": "Fast Food",
  "source": "manual",
  "added_date": "2026-03-21"
}
```

**Categories to cover:**

| Category | Examples |
|----------|----------|
| Food & Dining | Big Mac, Pad Thai, Iced Americano, Green Curry |
| Groceries | Mama Instant Noodles, Dutch Mill Yogurt, CP Chicken Breast |
| Transport | BTS Skytrain, Grab Ride, Bolt, MRT Token |
| Shopping | Uniqlo T-Shirt, Nike Air Force 1, Samsung Galaxy Case |
| Health & Wellness | Tylenol, Dentyne Sugar Free, Biore Sunscreen |
| Bills & Utilities | AIS Mobile Top-up, TRUE Internet, MEA Electric Bill |
| Entertainment | Netflix Subscription, Spotify Premium, Movie Ticket |
| Education | Udemy Course, Coursera Subscription |

**How to collect:**

#### Method 1 — Supermarket & Convenience Store Products

Thailand's major retailers publish or display product names that match what appears on receipts.

1. **7-Eleven / FamilyMart / Lawson** — Visit a branch and photograph 5–10 receipts covering common items. Transcribe the exact product names as they appear on the receipt (these are the strings OCR will extract).
2. **Tops / Big C / Lotus's** — Same approach. Focus on grocery items. Their receipts often use abbreviated names (e.g., "CP CHKN BRST 500G"), so record both the abbreviated and full versions.
3. **Online stores** — Browse Tops Online, Lotus's Online, or Makro Online. Product names listed there closely match what appears on receipts.

**Target:** ~100–150 products from convenience stores, ~150–200 from supermarkets.

#### Method 2 — Restaurant & Food Chain Menus

1. **Fast food chains** — McDonald's, KFC, Burger King, MK Restaurant, Shabushi, Sizzler. Get the menu item names exactly as they appear on receipts.
2. **Grab Food / LINE MAN / Robinhood** — Screenshot order histories. The item names in these apps match what merchants print.
3. **Coffee shops** — Starbucks, Café Amazon, Inthanin, After You. Common drink names.

**Target:** ~100–150 food items.

#### Method 3 — Google Product Taxonomy

Use Google's public product taxonomy as a reference for structuring categories:
`https://www.google.com/basepages/producttype/taxonomy.en-US.txt`

This file contains thousands of product type paths. Filter for categories relevant to personal expenses in Thailand.

#### Method 4 — Manual Entry from Real Receipts

The most valuable data source. Collect real receipts from team members over 2 weeks:

1. Each team member saves every receipt they get for 14 days.
2. Photograph each receipt.
3. Transcribe item names exactly as printed.
4. Map each item to the correct category.
5. Enter into the Product DB.

This gives us real-world product names with real OCR-matching text.

**Target:** ~50–100 items from real receipts across all 3 team members.

---

### 1.2 Brand Database (Step 3 — Brand Recognition)

**Purpose:** Maps recognized brand names to categories. When OCR text contains a known brand, the system can infer the category even if the specific product isn't in the Product DB.

**Schema:**

```json
{
  "brand_name": "Maybelline",
  "category": "Shopping",
  "subcategory": "Cosmetics",
  "aliases": ["MAYBELLINE", "maybelline new york", "MNY"],
  "source": "manual",
  "added_date": "2026-03-21"
}
```

**How to collect:**

#### By Category

**Food & Dining Brands:**
- Fast food: McDonald's, KFC, Burger King, Pizza Hut, Domino's, MK, Shabushi, Yayoi, Fuji, Bonchon, Subway
- Coffee: Starbucks, Café Amazon, Inthanin, True Coffee, DD (Dunkin')
- Bakery: After You, Mister Donut, Yamazaki, S&P

**Grocery Brands:**
- CP, Betagro, Mama, Wai Wai, Dutch Mill, Meiji, Oishi, Singha, Chang, Tipco, UFC, Bireley's

**Health & Wellness Brands:**
- Tylenol, Panadol, Biore, Nivea, Dentyne, Colgate, Sensodyne, Dettol, Betadine

**Shopping / Cosmetics Brands:**
- Maybelline, L'Oréal, MAC, Innisfree, The Face Shop, Uniqlo, H&M, Zara, Nike, Adidas, Converse, Vans

**Transport Brands:**
- Grab, Bolt, LINE MAN, BTS, MRT, ARL (Airport Rail Link)

**Bills / Telecom Brands:**
- AIS, DTAC, TRUE, 3BB, TOT, MEA, PEA, MWA

**Entertainment Brands:**
- Netflix, Spotify, YouTube Premium, Disney+, HBO Go, Major Cineplex, SF Cinema

#### Important Notes

- Store brand names in **lowercase** for matching, but keep the display version too.
- Include common **aliases and abbreviations** (e.g., "MCD" for McDonald's, "SBX" for Starbucks).
- Some receipts print the **branch name** instead of the brand (e.g., "CentralWorld MCD" — we need to recognize "MCD").

**Target:** ~200–300 brands total across all categories.

---

### 1.3 Keyword Database (Step 4 — Keyword Matching)

**Purpose:** Maps generic keywords to categories. When no product or brand match is found, the system looks for category-indicative words in the OCR text.

**Schema:**

```json
{
  "keyword": "toothpaste",
  "category": "Health & Wellness",
  "confidence_weight": 0.85,
  "source": "manual",
  "added_date": "2026-03-21"
}
```

**How to collect:**

Think about what words on a receipt strongly signal a specific category. These are not product names or brands — they are generic descriptive words.

#### Food & Dining Keywords
`meal, rice, noodle, soup, curry, drink, coffee, tea, latte, juice, water, food, chicken, pork, beef, fish, shrimp, burger, pizza, sushi, sashimi, dessert, cake, bread, salad, fries, combo, set meal, iced, hot, frappe, smoothie, milkshake`

#### Groceries Keywords
`milk, egg, butter, cheese, yogurt, oil, sugar, salt, flour, sauce, snack, chips, biscuit, cereal, instant, frozen, vegetable, fruit, fresh, organic, canned, pack, bottle, carton`

#### Transport Keywords
`fare, ride, trip, taxi, fuel, petrol, diesel, gasoline, parking, toll, highway, expressway, train, bus, ticket, token, top-up, transit`

#### Shopping Keywords
`shirt, pants, shoes, dress, jacket, bag, accessories, cosmetic, makeup, perfume, lipstick, foundation, skincare, lotion, serum, sunscreen, clothes, fashion, wear`

#### Health & Wellness Keywords
`medicine, pharmacy, drug, tablet, capsule, vitamin, supplement, dental, clinic, hospital, doctor, checkup, toothpaste, toothbrush, shampoo, soap, tissue, sanitizer`

#### Bills & Utilities Keywords
`electric, electricity, water bill, internet, mobile, phone, subscription, monthly, payment, premium, plan, package, broadband, fiber`

#### Entertainment Keywords
`movie, cinema, ticket, concert, game, subscription, streaming, amusement, bowling, karaoke, arcade`

#### Confidence Weight Guidelines

Not all keywords are equally strong signals. Assign weights:

| Weight | Meaning | Example |
|--------|---------|---------|
| 0.90–1.00 | Almost certain | "cinema" → Entertainment |
| 0.75–0.89 | Strong signal | "toothpaste" → Health & Wellness |
| 0.60–0.74 | Moderate signal | "water" → could be Groceries or Food |
| Below 0.60 | Weak / ambiguous | "set" → could be anything |

Avoid keywords with a weight below 0.60 unless paired with other context. The pipeline's threshold is 70% confidence, so weak keywords alone won't trigger a match.

**Target:** ~200–300 keywords across all categories.

---

### 1.4 Data Collection Workflow Summary

```
Week 1 (Days 1–3):   Collect real receipts from all 3 team members
Week 1 (Days 4–7):   Transcribe receipts → populate Product DB
                      Research brands online → populate Brand DB
Week 2 (Days 1–3):   Brainstorm and compile keywords → populate Keyword DB
Week 2 (Days 4–5):   Cross-check for duplicates, fix typos, normalize casing
Week 2 (Days 6–7):   Final review, export counts, verify coverage
```

### 1.5 Data Storage Format

All three databases will be stored in MongoDB. For the initial data collection phase, use JSON files that can be bulk-imported later.

**Directory structure:**

```
mycents-data/
├── product_db/
│   ├── convenience_store_products.json
│   ├── supermarket_products.json
│   ├── restaurant_items.json
│   └── other_products.json
├── brand_db/
│   └── brands.json
├── keyword_db/
│   └── keywords.json
└── ocr_test/
    ├── receipts/
    ├── screenshots/
    └── results/
```

**Bulk import to MongoDB:**

```bash
mongoimport --db mycents --collection products --file product_db/convenience_store_products.json --jsonArray
mongoimport --db mycents --collection brands --file brand_db/brands.json --jsonArray
mongoimport --db mycents --collection keywords --file keyword_db/keywords.json --jsonArray
```

### 1.6 Target Numbers

| Database | Target Count | Coverage Goal |
|----------|-------------|---------------|
| Product DB | 400–500 items | 80% of normal daily purchases |
| Brand DB | 200–300 brands | Major brands in Thailand market |
| Keyword DB | 200–300 keywords | All 8 expense categories covered |
| **Total** | **~800–1,100 entries** | |

---

## Part 2: OCR Testing

### 2.1 Objective

Evaluate Tesseract OCR's accuracy on the types of images MyCents will process. Our target is ≥85% accuracy on clear receipts and bank screenshots.

### 2.2 Test Categories

We need to test OCR across different input types since users will upload various kinds of images:

| Test Category | Description | Expected Difficulty |
|---------------|-------------|-------------------|
| Printed receipts (clear) | 7-Eleven, Starbucks, restaurant receipts in good condition | Easy |
| Printed receipts (crumpled/faded) | Receipts that have been folded, crumpled, or faded from heat | Medium |
| Thermal receipts (aged) | Old thermal paper receipts where ink has started fading | Hard |
| Bank app screenshots | Screenshots from SCB, KBank, Bangkok Bank, Krungsri apps | Easy |
| E-wallet screenshots | Screenshots from TrueMoney, PromptPay, Rabbit LINE Pay | Easy–Medium |
| Grab/LINE MAN order screenshots | Food delivery order summaries | Medium |
| Handwritten notes | Users who photograph hand-written expense notes | Hard (out of scope for v1) |

### 2.3 Test Setup

#### Install Tesseract

```bash
# On macOS
brew install tesseract

# On Ubuntu/Debian
sudo apt-get install tesseract-ocr

# On Windows
# Download installer from: https://github.com/UB-Mannheim/tesseract/wiki

# Verify installation
tesseract --version
```

#### Install Thai + English Language Packs

```bash
# Ubuntu/Debian
sudo apt-get install tesseract-ocr-eng tesseract-ocr-tha

# macOS
brew install tesseract-lang
```

#### Python Setup

```bash
pip install pytesseract Pillow opencv-python pandas
```

### 2.4 Test Script

Use the following Python script to run OCR on test images and log results:

```python
import pytesseract
from PIL import Image
import cv2
import os
import json
from datetime import datetime

def preprocess_image(image_path):
    """Preprocess image for better OCR accuracy."""
    img = cv2.imread(image_path)
    
    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Apply thresholding to get black text on white background
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    # Optional: denoise
    denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)
    
    return denoised

def run_ocr(image_path, lang="eng+tha"):
    """Run OCR on an image and return extracted text."""
    # Run on original
    original_text = pytesseract.image_to_string(
        Image.open(image_path), 
        lang=lang
    )
    
    # Run on preprocessed
    preprocessed = preprocess_image(image_path)
    preprocessed_text = pytesseract.image_to_string(
        preprocessed, 
        lang=lang
    )
    
    return {
        "original": original_text.strip(),
        "preprocessed": preprocessed_text.strip()
    }

def test_ocr_batch(test_folder, output_file="ocr_results.json"):
    """Run OCR on all images in a folder and save results."""
    results = []
    
    for filename in sorted(os.listdir(test_folder)):
        if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            filepath = os.path.join(test_folder, filename)
            print(f"Processing: {filename}")
            
            ocr_output = run_ocr(filepath)
            
            results.append({
                "filename": filename,
                "original_text": ocr_output["original"],
                "preprocessed_text": ocr_output["preprocessed"],
                "timestamp": datetime.now().isoformat(),
                # Fill these manually after reviewing
                "actual_items": [],
                "extracted_items": [],
                "accuracy_score": None,
                "notes": ""
            })
    
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\nResults saved to {output_file}")
    print(f"Total images processed: {len(results)}")

# Run the test
test_ocr_batch("ocr_test/receipts/")
test_ocr_batch("ocr_test/screenshots/", "ocr_results_screenshots.json")
```

### 2.5 Test Procedure

**For each test image:**

1. **Photograph/screenshot** the receipt or bank app screen.
2. **Run OCR** using the script above (both original and preprocessed versions).
3. **Manually record** the actual items and amounts on the receipt (this is the ground truth).
4. **Compare** OCR output against ground truth.
5. **Score accuracy** using the formula below.

### 2.6 Accuracy Metrics

Calculate accuracy at two levels:

#### Item-Level Accuracy

```
Item Accuracy = (Correctly extracted items) / (Total actual items) × 100
```

An item is "correctly extracted" if the OCR output contains the item name closely enough that our fuzzy matching (Step 2) would catch it.

#### Field-Level Accuracy

For each item, check if these fields were correctly extracted:

| Field | Weight | Example |
|-------|--------|---------|
| Item name | 40% | "Big Mac Meal" |
| Price/amount | 35% | "฿199.00" |
| Date | 15% | "21/03/2026" |
| Total | 10% | "TOTAL ฿425.91" |

```
Field Accuracy = Σ(correct_field × weight) / Σ(weight) × 100
```

### 2.7 Test Data Collection

Collect at least the following number of test images:

| Category | Minimum Count | Source |
|----------|--------------|--------|
| 7-Eleven receipts | 5 | Buy items at 7-Eleven |
| Supermarket receipts | 5 | Tops, Big C, Lotus's |
| Restaurant receipts | 5 | Various restaurants |
| Coffee shop receipts | 3 | Starbucks, Café Amazon |
| Bank app screenshots | 5 | SCB, KBank, BBL |
| E-wallet screenshots | 3 | TrueMoney, PromptPay |
| Food delivery screenshots | 3 | Grab, LINE MAN |
| Faded/crumpled receipts | 3 | Old receipts |
| **Total** | **32+** | |

### 2.8 Recording Results

Create a spreadsheet or use this JSON structure to track results:

```json
{
  "test_id": "REC-001",
  "category": "7-Eleven receipt",
  "image_file": "7eleven_001.jpg",
  "image_quality": "clear",
  "language": "Thai + English mixed",
  "actual_items": [
    {"name": "CP Chicken Breast", "price": 45.00},
    {"name": "Mama Shrimp Tom Yum", "price": 7.00},
    {"name": "Singha Water 600ml", "price": 10.00}
  ],
  "ocr_extracted_items": [
    {"name": "CP CHKN BRST", "price": 45.00},
    {"name": "MAMA SHRMP TY", "price": 7.00},
    {"name": "SINGHA WTR 600", "price": 10.00}
  ],
  "actual_total": 62.00,
  "ocr_total": 62.00,
  "item_accuracy": 100,
  "field_accuracy": 85,
  "preprocessing_helped": true,
  "notes": "Abbreviated names but prices correct. Fuzzy match would handle abbreviations."
}
```

### 2.9 Expected Outcomes

Based on Tesseract's known capabilities and our technical feasibility assessment:

| Input Type | Expected Accuracy | Notes |
|------------|------------------|-------|
| Clear printed receipts | 85–95% | Should meet our ≥85% target |
| Bank app screenshots | 90–98% | Digital text is clean |
| E-wallet screenshots | 85–95% | Depends on app layout |
| Faded thermal receipts | 50–70% | Preprocessing will help but may still struggle |
| Mixed Thai+English | 75–90% | Thai characters may reduce accuracy slightly |

### 2.10 If Accuracy is Below Target

If Tesseract doesn't hit ≥85% for a category, try these improvements in order:

1. **Better preprocessing** — Adjust threshold values, try adaptive thresholding, increase contrast.
2. **Different PSM modes** — Tesseract has page segmentation modes. Try `--psm 6` (uniform block) or `--psm 4` (single column) for receipts.
3. **Custom training** — Train Tesseract on Thai receipt fonts if standard models underperform.
4. **Alternative OCR** — Consider Google Cloud Vision API or EasyOCR as a backup (though these have cost implications).

---

## Appendix: Quick Reference Checklist

### Database Collection Checklist

- [ ] Collected 5+ real receipts per team member (15+ total)
- [ ] Transcribed all items from real receipts into Product DB
- [ ] Added convenience store products (7-Eleven, FamilyMart)
- [ ] Added supermarket products (Tops, Big C, Lotus's)
- [ ] Added restaurant/fast food menu items
- [ ] Added coffee shop items
- [ ] Compiled brand list with aliases
- [ ] Compiled keyword list with confidence weights
- [ ] Normalized all text to lowercase for matching
- [ ] Removed duplicates across all databases
- [ ] Exported JSON files ready for MongoDB import
- [ ] Verified at least 400 Product DB entries
- [ ] Verified at least 200 Brand DB entries
- [ ] Verified at least 200 Keyword DB entries

### OCR Testing Checklist

- [ ] Tesseract installed with English + Thai language packs
- [ ] Python environment set up with pytesseract, Pillow, OpenCV
- [ ] Collected 32+ test images across all categories
- [ ] Ran OCR on all images (original + preprocessed)
- [ ] Recorded ground truth for each image
- [ ] Calculated item-level accuracy per category
- [ ] Calculated field-level accuracy per category
- [ ] Documented which categories meet ≥85% target
- [ ] Documented improvement strategies for underperforming categories
- [ ] Compiled final accuracy report with summary table
