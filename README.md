# CashIQ — AI-Powered Financial Intelligence Platform

CashIQ turns raw transactions into structured accounting intelligence, automated category classification, anomaly alerts, time-series cash-flow forecasts, recurring payment tracking, and controlled-tool AI assistance for startups and growing businesses.

---

## ⚡ Quick Start (Windows One-Click)

Simply double-click:
```bat
run_cashiq.bat
```
This automatically launches:
* **Backend API**: `http://localhost:8000` (API Docs at `http://localhost:8000/docs`)
* **Frontend Web App**: `http://localhost:3000`

---

## 🛠️ Step-by-Step Manual Setup

### 1. Prerequisites
Ensure you have installed:
* **Python** 3.10+ (Python 3.14 recommended)
* **Node.js** 18+ and `npm`

---

### 2. Backend Setup & Run

Open a terminal in the project directory:

```bash
cd backend
```

Install backend dependencies:
```bash
pip install -r requirements.txt
```

*(Optional)* Seed or re-seed the SQLite database with 150 days of realistic transactions, accounts, anomalies, recurring payments, and forecast trajectories:
```bash
python seed.py
```

Start the backend server:
```bash
python run.py
```
> The API will run at **`http://localhost:8000`**. You can explore the interactive OpenAPI documentation at **`http://localhost:8000/docs`**.

---

### 3. Frontend Setup & Run

Open a **second terminal** in the project directory:

```bash
cd frontend
```

Install frontend packages (already installed if `node_modules` exists):
```bash
npm install
```

Start the Vite development server:
```bash
npm run dev
```
> The application will open at **`http://localhost:3000`**.

---

## 🔑 Demo Login Credentials

Pre-seeded business workspace (**Apex Cloud Technologies**):

* **Email**: `demo@cashiq.io`
* **Password**: `password123`

*(You can also register a new account on the login page; a new dedicated business workspace is automatically created and isolated for you.)*

---

## 🏛️ Architecture & Implemented Features

1. **Dashboard & KPIs**:
   * Current Cash, 30-Day Income, Operating Expenses, Net Cash Flow, Burn-based Runway, Active Payables, and Receivables.
   * Cash-flow history chart, Income vs Expenses comparison, Category spend breakdown, and 14-day cash trajectory.
   * Algorithmic insights, upcoming recurring debits, and anomaly alerts.

2. **Transactions Ledger**:
   * Stored in integer minor units (cents/paise) to eliminate floating-point rounding errors.
   * Full CRUD: Create, Edit, Delete, Filter by Type / Category, Search, and Pagination.
   * **Supervised TF-IDF + Logistic Regression ML Categorization** trained on transaction text with confidence scores.
   * User confirmation/correction feedback loop to continuously refine model labels.

3. **Format-Aware Document & OCR Ingestion (v3.0)**:
   * **Images & Scanned Receipts**: Lazy-loaded CPU OCR engine supporting optional PaddleOCR (PP-OCR + selective PP-StructureV3), RapidOCR (PP-OCRv6 ONNX Runtime), native Windows OCR (`winocr`), and Tesseract fallbacks. Conditional image quality checks (EXIF, perspective correction, deskewing, CLAHE, adaptive thresholding) compared against the original image, with bounding-box preservation and targeted low-confidence crop retries.
   * **PDFs (Digital, Scanned & Mixed)**: PyMuPDF native text & structured table extraction for digital pages; OCR applied only to scanned/image pages with bounded parallelism preserving page order and column separation.
   * **CSV Files (Zero OCR)**: Robust encoding, delimiter, preamble header, and footer summary detection with Indian bank statement support (HDFC/SBI/ICICI/Axis, `DD/MM/YYYY`, `1,23,456.78`, UPI/UTR, separate debit/credit, running balance cross-validation).
   * **Financial Reconciliation & Provenance**: Extracts total, subtotal, GST/CGST/SGST/IGST, discount, GSTIN, invoice/ref #, payment method, and line items with deterministic arithmetic validation (`subtotal + tax - discount == total`), field-level confidence & source provenance, SHA-256 hash caching, and raw text retention.

4. **Business-Context-Aware Anomaly Detection (v4.0)**:
   * **Multi-Signal Fusion & Taxonomy**: Combines statistical indicators (Median, IQR fences, MAD Z-scores) with Contextual Isolation Forest, merchant-category consistency checks, and transaction frequency/velocity.
   * **Industry-Specific Cold-Start Benchmarks**: Scales baseline medians and tolerances across domain verticals (SaaS/Tech, Restaurant/Food & Beverage, Retail/E-Commerce, Consulting/Agencies, Construction, Healthcare) so that, for example, a tech startup's first large server infrastructure purchase is recognized as legitimate operational scaling, while mismatched categories (e.g., medical supplies or bulk spices at a SaaS firm) are flagged for operational relevance.
   * **Transparent Risk Classification Taxonomy**: Distinguishes operational scale deviations from potential fraud:
     - `Operational (Unusual Size)`: Legitimate operational vertical, but amount deviates from historical median.
     - `Suspicious Operational Mismatch`: Expense category or merchant unaligned with business domain.
     - `High Fraud Risk / Confirmed Outlier`: Extreme multivariate outlier or burst velocity indicating potential unauthorized billing.
     - `Normal / Verified Legitimate`: Verified normal operational expenditure.
   * **Adaptive Learning & Baseline Protection**: User feedback (`legitimate`, `incorrect_category`, `genuine_anomaly`) adapts future merchant/category baselines and updates confirmed spending scales. Confirmed anomalies are strictly quarantined so fraudulent spikes never contaminate future normal baselines.

5. **Advanced Cash-Flow Forecasting & Chronological Backtesting (v4.0)**:
   * **Multi-Model Tournament**: Chronological train/test backtesting compares 4 algorithms on actual historical cash series:
     - 7-Day Rolling Moving Average (MA-7)
     - Simple Exponential Smoothing (SES)
     - Holt-Winters Additive (Trend + Day-of-Week Seasonality)
     - Seasonal Naive (7-day lag)
   * **Un-Fabricated Error Evaluation**: Computes true, un-fabricated MAE and RMSE from validation errors on held-out test windows.
   * **Dynamic Uncertainty Intervals**: Computes confidence intervals that expand realistically with horizon ($\sigma_{\text{resid}} \sqrt{d}$) using empirical test residual standard deviations.
   * **Seamless Chart Integration**: Merges the past 30 days of historical actual cash balances with projected daily forecasts, configurable across horizons (14, 30, 60, 90 days), with workspace currency awareness.

6. **Financial What-If Simulator & Health Score**:
   * **What-If Simulator**: Interactive numeric and slider controls to model expense variations, revenue fluctuations, and customer payment delays. Computes runway, net burn, and ending cash across best-case, expected-case, and worst-case scenarios, with Scenario Variance vs Baseline delta analytics.
   * **Transparent Financial Health Score**: Evaluates 5 core pillars (Cash Flow Stability, Burn & Expense Ratio, Reserve Runway, Receivables Collection, and Payables Liquidity). Displays overall letter grade, individual factor weights, driving metrics, and tailored recommendations.

7. **AI Financial Assistant**:
   * **Deterministic Tool Execution**: 10 controlled data retrieval tools (`getDashboardSummary`, `getCategorySpend`, `comparePeriods`, `getPayables`, `getReceivables`, `getForecast`, `getInsights`, `getAnomalies`, `getRecurringPayments`, `getRunwayAnalysis`).
   * **Network Error Resolution**: Guaranteed database queries with safe sorting (`order_by(Transaction.date.desc())`) and try-except error isolation preventing 500 Network Errors.
   * **Multi-Tenant Isolation**: Strict workspace-level scoping across all tools.
   * **Rich Markdown Rendering**: Clean UI presentation of formatted markdown, headers, bullet points, data tables, and inline code blocks.

8. **Transaction Categorization (TF-IDF + ML)**:
   * Supervised machine learning pipeline evaluating Multinomial Naive Bayes and Logistic Regression with TF-IDF n-gram vectorization.
   * Evaluated on a 17-class canonical SME chart of accounts and Indian banking dataset (98.28% test accuracy, 98.61% macro F1-score).
   * Generates calibrated prediction confidences and allows manual user corrections with automated active retraining.

9. **Security & Backend Reliability**:
   * Cryptographically secure 256-bit `SECRET_KEY` generation and `.env` persistence (no default unsafe static secrets).
   * Strict CORS origins enforcement restricted to configured frontend hosts.
   * Persistent Model Registry storing active ML model versions directly in the database (`ml_models` table).

---

## 🧪 Running Tests & ML Verification

```bash
# Run comprehensive automated test suite (23 tests: anomaly detection, forecasting backtest, simulator, reports, security, isolation)
cd backend
python -m pytest tests/test_enhanced_context_features.py tests/test_anomaly_detection.py tests/test_enhanced_features.py -v

# Run ML accuracy and system verification suite (100% categorizer accuracy, anomaly detection, forecaster verification)
cd ..
python test_accuracy.py
```
