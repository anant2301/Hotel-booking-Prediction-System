# StaySense AI — Hotel Booking Intelligence & Prediction Platform

StaySense AI is a full-stack hospitality operations, booking intelligence, and machine learning platform built around the Hotel Booking Demand dataset (`hotel_bookings.csv`) and the original exploratory notebook (`ML_hotelbookingprediction.ipynb`).

> **Integrity & Original Files:** Both `hotel_bookings.csv` (119,390 records) and `ML_hotelbookingprediction.ipynb` remain completely untouched.

---

## Architecture & Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide React (`frontend/`)
- **Backend:** Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic (`backend/`)
- **Database:** PostgreSQL 18 (with SQLite supported for isolated automated tests)
- **Machine Learning:** Scikit-learn, Pandas, NumPy, Joblib, SHAP (`TreeExplainer`)
- **Authentication & Security:** JWT (`PyJWT`), `bcrypt` password hashing, strict backend RBAC (`super_admin`, `hotel_manager`, `hotel_staff`, `data_analyst`), hotel-level data isolation, and audit logging
- **Reporting:** ReportLab (PDF executive reports) and Pandas (CSV exports)

---

## ML Leakage Audit & Verified Production Models

The original `ML_hotelbookingprediction.ipynb` recorded up to 95.47% accuracy due to post-outcome and preprocessing leakage:
1. **`reservation_status_date`** (parsed into `year`, `month`, `date`) was included as features, leaking cancellation vs checkout dates.
2. **Target mean encoding** and **Lasso feature selection** were fitted on the entire dataset before `train_test_split`.
3. **Random splitting** allowed **31,994 exact duplicate rows** to appear in both train and test sets.
4. **Negative/extreme ADR values** (`-6.38`, `5400.0`) caused `np.log1p` NaNs and silent row drops.

### StaySense AI Production Pipeline (`backend/app/ml/train_pipeline.py`)
- Excludes `reservation_status`, `reservation_status_date`, `assigned_room_type`, and raw `arrival_date_year`.
- Fits `BookingFeatureEngineer`, `SimpleImputer`, `StandardScaler`, `OneHotEncoder`, and country grouping strictly inside a `scikit-learn` `Pipeline` on training data (`< 2017-04-01`, 91,380 rows).
- Evaluates on a **chronological holdout** (`>= 2017-04-01`, 27,830 rows; 21,644 deduplicated rows):
  - **Selected Model (`Random Forest`):** `ROC-AUC = 0.8654`, `PR-AUC = 0.8271`, `Accuracy = 76.33%`, `Precision = 79.81%`, `Brier Score = 0.1535`.
- **No-Show Investigation:** No-shows represent only `1.01%` (`1,207 / 119,390`) of records. Balanced ML candidates achieved `ROC-AUC = 0.753` but low precision (`0.019–0.036`, `F1 = 0.056`) due to extreme class imbalance. Therefore, StaySense AI transparently serves a clearly-labelled **Rule-Based No-Show Risk Indicator** alongside the evaluated ML experiment benchmarks.

---

## Windows PowerShell Setup Instructions

### 1. Configure Environment Variables
Copy `.env.example` to `backend\.env` and set your PostgreSQL password and a strong JWT secret:

```powershell
Copy-Item .env.example backend\.env
```

Generate a secure `JWT_SECRET_KEY`:

```powershell
backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Update `backend\.env`:
```env
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PG_PASSWORD@localhost:5432/staysense_ai
JWT_SECRET_KEY=YOUR_GENERATED_SECRET
```

### 2. Install Backend Dependencies
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
```

### 3. Configure PostgreSQL & Initialize Database
Create the `staysense_ai` database in PostgreSQL 18:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -c "CREATE DATABASE staysense_ai;"
```

Run Alembic migrations:

```powershell
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
```

### 4. Train (or Verify) ML Models
Pre-trained artifacts are saved under `backend\app\ml\artifacts\`. To re-train from `hotel_bookings.csv`:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.ml.train_pipeline
```

### 5. Create the First Super Administrator (or Seed Operational Demo Data)
Create your Super Admin account:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.cli create-admin --email admin@staysense.ai --name "Platform Admin" --password "YourStrongPassword123!"
```

Optionally seed sample hotels, physical rooms, guests, bookings, and role accounts (`manager@staysense.ai`, `staff@staysense.ai`, `analyst@staysense.ai`):

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.cli seed-demo --admin-password "YourAdminPassword!" --staff-password "YourStaffPassword!"
```

### 6. Start the FastAPI Backend
```powershell
Set-Location backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
Swagger API documentation is available at `http://127.0.0.1:8000/docs`.

### 7. Install & Start the React Frontend
```powershell
Set-Location frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 8. Run Automated Tests
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -v
```

To verify the production frontend bundle:
```powershell
Set-Location frontend
npm run build
```

---

## Project Structure

```text
Hotel booking Prediction System/
├── hotel_bookings.csv                  # Original dataset (untouched)
├── ML_hotelbookingprediction.ipynb     # Original notebook (untouched)
├── sample_bookings_template.csv        # Sample batch CSV template
├── .env.example
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── alembic.ini
│   ├── alembic/versions/0001_initial_schema.py
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── cli.py
│   │   ├── core/                       # JWT, bcrypt, RBAC & hotel scoping
│   │   ├── models/                     # SQLAlchemy ORM models
│   │   ├── schemas/                    # Pydantic request/response schemas
│   │   ├── services/                   # ML inference, audit, settings
│   │   ├── ml/                         # Leakage-free training, SHAP explainer, artifacts
│   │   └── api/v1/                     # FastAPI REST endpoints
│   └── tests/                          # Pytest integration & ML tests
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    └── src/
        ├── api/client.js
        ├── context/AuthContext.jsx
        ├── components/                 # Layout, SortableTable, NativeDialog, badges
        └── pages/                      # All 22 operational, ML, BI & admin pages
```
