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
