# AI DataPrep Platform

**AI-Enhanced Data Preparation, Estimation & Report Writing Platform**

## Quick Start

### 1. Backend (FastAPI + Python 3.11)

```bash
cd backend

# Windows
start.bat

# Linux/Mac
chmod +x start.sh && ./start.sh
```

The backend starts at **http://localhost:8000**
API docs at **http://localhost:8000/docs**

**Default login:** `admin@dataprep.ai` / `admin123`

### 2. Frontend (React + Vite + Tailwind)

```bash
cd frontend

# Windows
start.bat

# Linux/Mac
chmod +x start.sh && ./start.sh
```

The frontend starts at **http://localhost:5173**

---

## Architecture

```
dataprep/
├── backend/                    # FastAPI Python backend
│   ├── app/
│   │   ├── main.py             # App entry point
│   │   ├── config.py           # Settings (env vars)
│   │   ├── database.py         # SQLAlchemy setup
│   │   ├── models/             # DB models (User, Dataset, Estimation, Report)
│   │   ├── schemas/            # Pydantic schemas
│   │   ├── api/v1/             # API routes
│   │   │   ├── auth.py         # Login/register/me
│   │   │   ├── datasets.py     # Upload, list, preview, anomalies
│   │   │   ├── estimations.py  # ML estimations
│   │   │   ├── reports.py      # PDF/DOCX/PPTX generation
│   │   │   └── analytics.py    # Dashboard stats
│   │   ├── services/
│   │   │   ├── parser.py       # Multi-format file parsing
│   │   │   ├── cleaner.py      # AI data cleaning + validation
│   │   │   ├── anomaly.py      # Fraud & anomaly detection
│   │   │   ├── estimator.py    # ML models (regression, TS, statistical, BOQ)
│   │   │   └── reporter.py     # PDF/DOCX/PPTX report generation
│   │   └── core/
│   │       ├── auth.py         # JWT middleware
│   │       └── security.py     # Password hashing, token creation
│   ├── requirements.txt
│   └── .env.example
│
└── frontend/                   # React + TypeScript + Vite + Tailwind
    ├── src/
    │   ├── App.tsx              # Routes
    │   ├── main.tsx             # Entry point
    │   ├── index.css            # Tailwind + design system
    │   ├── types/               # TypeScript types
    │   ├── services/api.ts      # Axios API client
    │   ├── store/auth.ts        # Zustand auth state
    │   ├── components/          # Reusable components
    │   └── pages/               # Page components
    ├── tailwind.config.js
    ├── vite.config.ts
    └── package.json
```

---

## Features

### Data Ingestion
- CSV, TSV, Excel (.xlsx, .xls)
- JSON, JSONL, XML, YAML
- PDF (text extraction), TXT, DOCX
- Images (PNG, JPG, TIFF)
- Drag-and-drop upload with progress

### Intelligent Parsing
- Auto-detect encoding (chardet)
- Type inference (numeric, datetime, categorical, text)
- Multi-sheet Excel support
- JSON/XML/YAML → DataFrame flattening

### AI Data Cleaning
- Null imputation (median/mean/mode with plain-English explanations)
- Duplicate removal
- Outlier detection (IQR method)
- Type standardization (currency symbols, date formats)
- Column snake_case renaming
- India-specific validation: Aadhaar (12-digit + Verhoeff checksum), PAN, phone, email, PIN code

### Anomaly & Fraud Detection
- IQR extreme outlier flagging (3×IQR)
- Duplicate ID detection (Aadhaar, PAN, UID)
- Income/age mismatch detection
- Rare value flagging
- Human-in-the-loop review queue (approve/reject)
- Fraud risk scores (0-100)

### ML Estimations
- **Regression**: Linear, Ridge, Random Forest, Gradient Boosting (auto-selects best by CV R²)
- **Time Series**: Linear trend + seasonal decomposition + forecast
- **Statistical Analysis**: Descriptive stats, normality tests, correlation matrix
- **BOQ Estimation**: Bill of Quantities with contingency + overhead

### Report Generation
- PDF, DOCX, PPTX output
- Templates: Standard, Executive, Detailed, Government
- Auto-generated AI narrative
- Charts embedded in PDF
- Multi-language support (8 languages)

### Dashboard
- KPI cards: datasets, quality scores, anomalies, reports
- Quality score trend chart
- Anomaly breakdown pie chart
- Recent activity feed

### Authentication
- JWT-based (24h access tokens)
- Roles: Admin, Analyst, Viewer
- bcrypt password hashing
- Rate limiting (5 attempts / 15 min)

---

## API Reference

Base URL: `http://localhost:8000/api/v1`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/login` | Login, get JWT |
| POST | `/auth/register` | Register user |
| GET | `/auth/me` | Current user |
| POST | `/datasets/upload` | Upload file(s) |
| GET | `/datasets/` | List datasets |
| GET | `/datasets/{id}` | Dataset detail |
| GET | `/datasets/{id}/preview` | Data preview |
| GET | `/datasets/{id}/anomalies` | Anomaly flags |
| POST | `/datasets/{id}/anomalies/{fid}/review` | Review anomaly |
| DELETE | `/datasets/{id}` | Delete dataset |
| POST | `/estimations/` | Create estimation |
| GET | `/estimations/` | List estimations |
| GET | `/estimations/{id}` | Estimation result |
| POST | `/reports/` | Generate report |
| GET | `/reports/` | List reports |
| GET | `/reports/{id}/download/{format}` | Download PDF/DOCX/PPTX |
| GET | `/analytics/dashboard` | Dashboard stats |
| GET | `/analytics/quality-trend` | Quality trend |

---

## Configuration

Copy `backend/.env.example` to `backend/.env` and set:

```env
SECRET_KEY=your-32-char-secret-key-here
DATABASE_URL=sqlite:///./dataprep.db
OPENAI_API_KEY=sk-...       # Optional: for AI narratives
MAX_UPLOAD_SIZE_MB=100
DEBUG=true
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + TypeScript + Vite |
| Styling | Tailwind CSS + custom design system |
| State | Zustand + React Query |
| Charts | Recharts |
| Backend | FastAPI + Python 3.11 |
| ORM | SQLAlchemy 2.0 |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Auth | JWT + bcrypt |
| ML | scikit-learn, scipy, statsmodels |
| Reports | ReportLab (PDF), python-docx (DOCX), python-pptx (PPTX) |
| Parsing | pandas, openpyxl, pypdf, python-docx, lxml, PyYAML |

---

## Color System (Design Tokens)

| Token | Hex | Usage |
|-------|-----|-------|
| Teal | `#00d4aa` | Primary, success |
| Gold | `#f5c842` | Warnings, highlights |
| Azure | `#4f9cf9` | Info, links |
| Crimson | `#ff5c5c` | Errors, critical |
| Ink-800 | `#0e0f14` | Page background |
| Ink-700 | `#171923` | Card background |
| Ink-600 | `#1f2535` | Input/sidebar |
