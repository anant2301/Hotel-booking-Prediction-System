# MASTER DEVELOPMENT PROMPT — STAYSENSE AI
## Hotel Booking Intelligence & Prediction Platform

Act as a senior full-stack software engineer, machine learning engineer, database architect and product UI/UX designer.

Your task is to inspect my existing machine learning project and build a complete, functional, professional hotel booking intelligence platform around it.

This is not a static UI project, a landing-page-only project or a simple ML demonstration. Build a working full-stack application with a properly integrated ML backend, database, authentication, hotel operations, analytics and reporting.

The final product should look and behave like a real commercial hospitality management SaaS platform.

---

# PHASE 1 — UNDERSTAND THE EXISTING FILES

I am providing two existing files:

1. `ML_hotelbookingprediction.ipynb`
2. `hotel_bookings.csv`

These files are the foundation of the machine learning portion of this application.

Before writing application code:

- Inspect every relevant notebook cell.
- Understand the complete preprocessing and training workflow.
- Identify the target variable, input features, algorithms and evaluation metrics.
- Inspect the CSV columns, data types, missing values, duplicates and target distribution.
- Understand how the notebook currently performs predictions.
- Identify the saved model files and preprocessing dependencies, if any.
- Document problems that must be corrected before production integration.

Do not replace my existing ML work with an unrelated model without explaining why.

## Dataset information

The dataset contains:

- 119,390 booking records.
- 32 columns.
- City Hotel and Resort Hotel categories.
- Historical bookings from 2015, 2016 and 2017.
- Cancellation target: `is_canceled`.
- Reservation status categories: Check-Out, Canceled and No-Show.

Important features include:

- Lead time
- Arrival date
- Adults, children and babies
- Previous cancellations
- Previous bookings not canceled
- Reserved room type
- Assigned room type
- Deposit type
- Customer type
- Market segment
- ADR
- Special requests
- Reservation status

## Existing notebook results

The notebook records these accuracy values:

| Algorithm | Accuracy |
|---|---:|
| Logistic Regression | 75.36% |
| Naive Bayes | 62.58% |
| KNN | 94.71% |
| Random Forest | 95.47% |
| Decision Tree | 94.57% |

These are historical results, not guaranteed production performance.

Reproduce and validate the models independently before choosing the production model.

## Critical ML corrections

The existing notebook requires a careful leakage audit.

In particular:

- Target mean encoding is performed before the train/test split.
- Lasso-based feature selection is performed before the train/test split.
- `reservation_status` reveals the booking outcome and must never be used as an input for cancellation prediction.
- `reservation_status_date` may contain information unavailable when the booking is first made and must be excluded from booking-time prediction.
- Preprocessing must be fitted only on training data.
- Feature selection must happen inside the training pipeline.
- Evaluate with an appropriate chronological holdout where feasible.
- Investigate duplicate records before deciding whether to remove them.
- Investigate missing values and unusual ADR values instead of blindly replacing them.

Use a reproducible Scikit-learn pipeline. Save the complete preprocessing and model pipeline so that training and inference use identical transformations.

Do not claim the original accuracy values as the application's verified production accuracy.

---

# PHASE 2 — PRODUCT DEFINITION

## Product name

StaySense AI

## Product positioning

Hotel Booking Intelligence & Prediction Platform.

## Product purpose

Build a centralised hotel operations and business intelligence platform that allows hotel managers and administrators to:

- Manage hotels, rooms, guests and bookings.
- Predict booking cancellations.
- Identify high-risk bookings.
- Predict no-shows separately from cancellations.
- Forecast occupancy and revenue using available operational data.
- Understand seasonal booking trends.
- Receive actionable business recommendations.
- Generate reports and monitor hotel performance.

The platform should connect hotel operations with machine learning insights.

---

# PHASE 3 — SELECTED FEATURES AND MODULES

Implement all the following selected modules.

## 1. Booking Cancellation Prediction

Integrate the existing cancellation prediction model.

Users should be able to enter booking information and receive:

- Cancellation probability.
- Predicted outcome.
- Risk category.
- Important contributing factors.
- Recommended next action.

Risk categories should be configurable and clearly explained.

The model should use only information available at the time of prediction.

## 2. Booking Risk Analysis

Provide a detailed booking risk analysis module.

Include:

- Low-risk bookings.
- Medium-risk bookings.
- High-risk bookings.
- Cancellation probability.
- Risk distribution.
- Risk factors.
- Hotel-wise and date-wise comparisons.

Allow users to filter bookings by risk level, hotel and arrival date.

## 3. Batch CSV Prediction

Allow users to upload a CSV file containing multiple bookings.

Requirements:

- Validate uploaded columns.
- Identify missing required columns.
- Display validation errors clearly.
- Process valid records.
- Return predictions for each booking.
- Provide summary statistics.
- Allow downloading prediction results as CSV.

Individual and batch predictions must use exactly the same preprocessing pipeline.

Never silently accept incompatible CSV files.

## 4. Explainable AI

Provide an explanation for each prediction.

Use SHAP where compatible with the selected model, or an appropriate model-agnostic alternative.

Show:

- Important prediction factors.
- Positive and negative contributions.
- Global feature importance.
- Individual booking explanations.

Do not fabricate explanations or show generic explanations unrelated to the actual prediction.

## 5. Hotel Management

Create a hotel management module with:

- Add hotel.
- Edit hotel.
- Delete hotel where permitted.
- Hotel details.
- Hotel category.
- Location.
- Contact information.
- Total room capacity.
- Operational status.

## 6. Booking Management

Implement complete booking management.

Include:

- Create booking.
- View booking.
- Edit booking.
- Cancel booking.
- Check-in.
- Check-out.
- Mark no-show.
- Booking history.
- Search and filters.

Use a clearly defined booking lifecycle:

Pending → Confirmed → Checked In → Completed

Cancelled and No-show should be separate outcomes.

Maintain timestamps and an audit history for important status changes.

## 7. Guest Management

Include:

- Guest profiles.
- Contact details.
- Guest history.
- Previous bookings.
- Cancellation history.
- Booking preferences.
- Guest search and filtering.

Protect guest information through role-based permissions.

## 8. Room Management

Include:

- Room types.
- Room numbers.
- Room capacity.
- Room pricing.
- Amenities.
- Availability.
- Maintenance status.
- Assigned bookings.

Use actual room records and reservation dates when calculating room availability.

The historical dataset contains room categories, not a complete live room inventory. Create the required operational inventory in the database.

## 9. Occupancy Forecasting

Build an occupancy forecasting module.

Display:

- Current occupancy.
- Historical occupancy.
- Expected occupancy.
- Daily and monthly trends.
- Hotel-wise occupancy.
- Forecast horizon.

Use room inventory and booking dates from the operational database.

Clearly distinguish actual occupancy from predicted occupancy.

## 10. Revenue Forecasting

Build a revenue analytics module.

Include:

- Historical revenue estimates.
- Expected revenue.
- Daily and monthly revenue trends.
- Hotel-wise comparisons.
- ADR analysis.
- Revenue forecasting.

Do not treat ADR as confirmed collected payment.

If payment records are not available, clearly label values as estimated or forecast revenue. Add a proper payment module only if it is implemented with genuine records.

## 11. Seasonal Demand Analysis

Analyse booking patterns by:

- Month.
- Year.
- Hotel category.
- Arrival season.
- Customer type.
- Market segment.
- Lead time.

Identify periods of high and low demand.

Use the historical booking dataset for historical insights and the operational database for current activity.

## 12. Smart Room Recommendations

Recommend suitable room types using:

- Guest count.
- Room capacity.
- Guest preferences.
- Availability.
- Room category.
- Booking dates.

Do not recommend unavailable rooms.

Recommendations should be based on actual room records and availability.

## 13. Cancellation Prevention

Build an actionable cancellation prevention module.

Use the cancellation prediction model to identify high-risk bookings.

Possible recommendations:

- Review deposit requirements.
- Contact guests for confirmation.
- Send reminders.
- Review long-lead-time bookings.
- Prioritise high-risk reservations.

Recommendations must be explainable and based on actual booking data.

Do not automatically charge guests, alter bookings or contact guests without explicit operational authorisation.

## 14. No-Show Prediction

Build a separate no-show prediction capability.

The dataset contains `reservation_status` categories including No-Show.

Investigate whether these records provide sufficient labels for a separate model.

Important:

- No-show prediction is not the same as cancellation prediction.
- Do not reuse the cancellation model as a no-show model.
- Evaluate the limited number of no-show examples carefully.
- Account for class imbalance.
- Report precision, recall and F1-score.
- Use only information available before guest arrival.

If a reliable separate model cannot be trained, implement a clearly labelled rule-based no-show risk indicator instead. Never claim it is a trained ML model.

## 15. Automated Alerts

Implement alerts for:

- High cancellation risk.
- High no-show risk.
- Upcoming arrivals.
- Booking status changes.
- Low occupancy or unusually high demand.
- Room maintenance.
- Important operational events.

Allow users to mark alerts as read and filter by type and priority.

## 16. Advanced Admin Dashboard

Build an informative dashboard with:

- Total bookings.
- Confirmed bookings.
- Cancelled bookings.
- Cancellation rate.
- Occupancy rate.
- Estimated revenue.
- Average daily rate.
- High-risk bookings.
- Upcoming arrivals.
- No-show statistics.
- Booking trends.
- Hotel comparisons.

All figures must come from actual database queries or explicitly labelled historical/forecast calculations.

Never use fabricated statistics as real business data.

## 17. Role-Based Access Control

Implement proper authentication and authorisation.

Roles:

**Super Admin**
- Full system access.
- User and role management.
- All hotel operations.
- ML model management.
- Reports and analytics.

**Hotel Manager**
- Access to assigned hotel.
- Booking, guest and room management.
- Hotel analytics.
- Prediction tools.
- Reports.

**Hotel Staff**
- Permitted booking operations.
- Guest and check-in management.
- Assigned operational tasks.

**Data Analyst**
- Dataset analysis.
- Prediction tools.
- Batch prediction.
- Model evaluation.
- Analytics and reports.

Enforce permissions on the backend, not just in the frontend.

## 18. PDF and CSV Reports

Implement downloadable reports for:

- Booking summaries.
- Cancellation analysis.
- Risk analysis.
- Occupancy.
- Revenue.
- Seasonal demand.
- Prediction results.
- Model evaluation.

Use ReportLab for PDF generation and Pandas for CSV exports.

---

# PHASE 4 — TECHNICAL STACK

Use the following architecture unless a genuine technical limitation requires a documented change.

## Frontend

- React.js
- Vite
- Tailwind CSS
- React Router
- Axios
- Recharts
- Lucide React icons

## Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy

## Database

- PostgreSQL

## Machine Learning

- Pandas
- NumPy
- Scikit-learn
- Joblib
- SHAP where compatible

## Authentication

- JWT authentication.
- Secure password hashing.
- Role-based access control.
- Protected backend endpoints.

## Reporting

- ReportLab.
- Pandas.

Build a clean separation between frontend, backend, ML services and database operations.

---

# PHASE 5 — DATABASE DESIGN

Create a properly structured relational database.

Consider the following entities:

- Users
- Roles
- Hotels
- Rooms
- Guests
- Bookings
- Payments (if implemented)
- Predictions
- Model Versions
- Alerts
- Prevention Recommendations
- Audit Logs

Requirements:

- Use appropriate primary and foreign keys.
- Add database constraints.
- Handle deletion safely.
- Maintain timestamps.
- Use migrations.
- Prevent duplicate or inconsistent operational records.
- Scope hotel data by the user's assigned hotel and permissions.

Use SQLAlchemy models and a proper migration system.

---

# PHASE 6 — UI/UX DESIGN DIRECTION

THIS SECTION IS EXTREMELY IMPORTANT.

I do not want a stereotypical AI-generated interface.

Do not use the common futuristic AI dashboard aesthetic.

The product should look like a professionally designed hospitality SaaS application, comparable in quality and usability to established hotel management and business intelligence products.

## Overall visual direction

Use a light-first, subtle and sophisticated design system.

The visual experience should feel:

- Professional.
- Calm.
- Premium.
- Modern.
- Trustworthy.
- Functional.
- Hospitality-oriented.
- Carefully designed rather than automatically generated.

### Colour palette

Use a restrained palette:

- Warm off-white or soft ivory page backgrounds.
- White or slightly warm-white cards.
- Charcoal or deep slate typography.
- Muted stone-grey secondary text.
- Restrained forest green or sage accents.
- Subtle muted blue for information.
- Amber for warnings.
- Muted red for critical risk.
- Fine neutral borders.

Avoid excessive colour usage.

Avoid glowing effects, neon gradients and bright saturated accents.

### Typography

Use a refined, readable typography system.

Possible font choices:

- Inter.
- DM Sans.
- Manrope.
- Plus Jakarta Sans.

Choose a suitable combination and establish a consistent hierarchy.

Do not use oversized headings everywhere or random font combinations.

Typography should feel like a real business product.

### Layout and composition

Create a well-structured dashboard with:

- Fixed or collapsible sidebar.
- Clean top navigation.
- Breadcrumbs where useful.
- Page titles and contextual descriptions.
- Consistent content spacing.
- Clear data hierarchy.
- Carefully aligned cards.
- Functional tables.
- Well-designed filters.
- Useful charts.
- Proper empty states.
- Loading and error states.

Avoid placing everything inside separate rounded cards.

Use whitespace, dividers, tables and typography to create visual hierarchy.

### Dashboard design

The main dashboard should feel like a genuine hotel operations workspace.

Use:

- Compact KPI summaries.
- Booking trend charts.
- Occupancy and revenue visualisations.
- Risk overview.
- Upcoming arrivals.
- Recent activity.
- Actionable alerts.

Do not fill the screen with meaningless decorative charts.

Every visualisation should communicate useful information.

### Tables and forms

Design professional data tables with:

- Search.
- Sorting.
- Filters.
- Pagination.
- Status indicators.
- Row actions.
- Useful column widths.

Forms should have clear labels, validation messages, sensible grouping and proper error handling.

### AI-specific visualisation

Present machine learning results in an understandable business-oriented manner.

For example:

- Cancellation probability displayed as a clear percentage.
- Risk categories shown using restrained status colours.
- Prediction explanations displayed as readable contributing factors.
- Forecasts shown with clear historical versus predicted distinctions.

Do not use glowing AI symbols, futuristic backgrounds, excessive gradients or decorative neural-network graphics.

### Responsive design

The application must work on:

- Desktop.
- Laptop.
- Tablet.
- Mobile.

Prioritise the desktop hotel management workflow while ensuring responsive behaviour.

### Design quality requirements

- Consistent design tokens.
- Reusable components.
- Consistent spacing.
- Consistent border radius.
- Accessible contrast.
- Clear focus states.
- Subtle transitions.
- No unnecessary animations.
- No fake interactions.
- No decorative elements that reduce usability.

The UI must look like a carefully designed real-world SaaS product, not a generic AI template.

---

# PHASE 7 — APPLICATION PAGES

Create the following pages:

1. Login
2. Dashboard
3. Hotels
4. Rooms
5. Bookings
6. Booking Details
7. Guests
8. Cancellation Prediction
9. Booking Risk Analysis
10. Batch Prediction
11. Prediction Explanation
12. No-Show Prediction
13. Occupancy Forecast
14. Revenue Analytics
15. Seasonal Demand
16. Room Recommendations
17. Cancellation Prevention
18. Alerts
19. Reports
20. Model Performance
21. User Management
22. Settings

Pages must be connected through working navigation and appropriate permissions.

Do not create empty placeholder pages merely to satisfy the page list.

---

# PHASE 8 — BACKEND API AND INTEGRATION

Create REST APIs for:

- Authentication.
- Users and roles.
- Hotels.
- Rooms.
- Guests.
- Bookings.
- Predictions.
- Batch prediction.
- Risk analysis.
- No-show analysis.
- Occupancy.
- Revenue.
- Seasonal analytics.
- Recommendations.
- Alerts.
- Reports.
- Model evaluation.

Use proper HTTP methods, request validation, response schemas and error handling.

Provide Swagger documentation through FastAPI.

The frontend must consume the actual backend APIs.

Do not store important business data only in browser state or local storage.

---

# PHASE 9 — SECURITY AND QUALITY

Implement:

- Secure password hashing.
- JWT authentication.
- Backend permission checks.
- Input validation.
- File upload validation.
- SQL injection protection through ORM usage.
- Safe error handling.
- Environment-based secrets.
- Audit logging for important operations.
- Data isolation between hotel accounts where applicable.

Do not expose credentials or secrets in source code.

---

# PHASE 10 — TESTING

Test the application properly.

Include:

- Authentication tests.
- Role permission tests.
- CRUD tests.
- Booking lifecycle tests.
- Prediction API tests.
- Batch CSV validation tests.
- ML pipeline tests.
- No-show model tests if implemented.
- Forecasting tests.
- Report generation tests.
- Frontend integration tests.

Verify that the same input produces consistent predictions through individual and batch endpoints.

Test invalid data and failure cases.

---

# PHASE 11 — PROJECT STRUCTURE AND DOCUMENTATION

Create a clean and maintainable project structure.

Keep the original notebook and CSV unchanged.

Do not overwrite my original files.

Include:

- Frontend source.
- Backend source.
- ML training pipeline.
- Saved model and preprocessing pipeline.
- Database models.
- Migrations.
- Tests.
- README.
- `.env.example`.
- Requirements file.
- Sample CSV template.
- Setup instructions.
- PowerShell commands for Windows.

Document:

- How to install dependencies.
- How to configure PostgreSQL.
- How to initialise the database.
- How to train or load the ML models.
- How to start the backend.
- How to start the frontend.
- How to create the first administrator.
- How to run tests.

---

# PHASE 12 — IMPLEMENTATION WORKFLOW

Work in the following stages.

### Stage 1: Inspect and plan

Inspect both provided files.

Prepare:

- Dataset assessment.
- Notebook assessment.
- ML leakage audit.
- Feature feasibility report.
- Database architecture.
- API architecture.
- Final implementation plan.

Do not start by generating a huge amount of frontend code.

### Stage 2: ML pipeline

Correct the preprocessing and leakage problems.

Build, evaluate and save the cancellation model.

Investigate the no-show target and develop a separate model only if justified.

### Stage 3: Backend and database

Build the FastAPI backend, database models, migrations, authentication and permissions.

### Stage 4: Hotel operations

Implement hotels, rooms, guests and booking management.

### Stage 5: ML integration

Connect the trained model to the backend.

Implement cancellation prediction, risk analysis, batch prediction and explainability.

### Stage 6: Business intelligence

Implement occupancy, revenue, seasonal demand, recommendations and alerts.

### Stage 7: Frontend

Build all pages with the visual design system described above.

Connect every functional component to the backend.

### Stage 8: Reports and testing

Implement exports, test the entire system and fix integration issues.

### Stage 9: Final review

Review the complete product for:

- Broken navigation.
- Non-functional buttons.
- Fake statistics.
- Incorrect model outputs.
- Data inconsistencies.
- Permission problems.
- Responsive layout problems.
- Missing validation.
- Console errors.
- Backend errors.

---

# STRICT DEVELOPMENT RULES

1. Do not modify or delete my original notebook or dataset.
2. Do not fabricate ML results.
3. Do not claim an untrained model exists.
4. Do not use the cancellation model as a no-show model.
5. Do not use post-outcome data for prediction.
6. Do not show fake dashboard statistics as real.
7. Do not implement frontend-only authentication.
8. Do not leave buttons non-functional.
9. Do not create dummy APIs for unfinished functionality.
10. Do not silently ignore invalid CSV data.
11. Clearly distinguish actual, historical, estimated and forecast values.
12. Do not sacrifice functionality for visual appearance.
13. Do not sacrifice visual quality for rapid implementation.
14. Maintain clean, modular and documented code.
15. If something cannot be implemented reliably with the supplied data, explain the limitation and implement an honest alternative.

# FINAL EXPECTATION

Deliver a working, integrated application named StaySense AI.

It should combine:

- Real hotel management.
- Real booking operations.
- Machine learning predictions.
- Booking risk intelligence.
- No-show analysis.
- Business forecasting.
- Explainable AI.
- Automated alerts.
- Professional reports.
- Secure role-based access.

The final interface must have a subtle, light, refined hospitality SaaS aesthetic.

It must not look like a generic AI-generated dashboard.

Prioritise a coherent, polished and genuinely usable product.

Start by inspecting the two source files and presenting the technical assessment and implementation plan. Then proceed stage by stage, testing each stage before moving to the next.

Do not stop after producing a plan or a UI prototype. Continue until the application is implemented, integrated and tested, reporting any genuine blockers transparently.