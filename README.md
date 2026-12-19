# PrintTrace AI
**Root Cause Investigation for Textile Printing Failures (Non-ML Computer Vision & Rule Intelligence)**

PrintTrace AI inspects uploaded printed-fabric photographs using **pure mathematical computer vision (OpenCV + NumPy / Sharp)** without deep learning models or labelled training datasets, correlates visual findings with production batch parameters (ink properties, fabric type, curing temperature, curing time, printing pressure, mesh count, and humidity), diagnoses root causes via a configurable domain rule engine, recommends corrective actions, and identifies recurring defects using historical KNN parameter matching.

## 6 Core Modules
1. **Production Batch & Material Profiling** — Records ink type, viscosity, fabric type, GSM, curing temperature, curing time, pressure, mesh count, print speed, and ambient humidity.
2. **Non-ML Print Defect Inspection** — Analyzes printed fabric images (`JPG`, `PNG`, `WEBP`) using CIE `LAB` illumination normalization, printed-region segmentation (`M_print` / `M_margin`), dual-polarity morphological filters, chromatic halo roll-off, and intra-ink dispersion to detect **Cracking**, **Bleeding**, **Fading**, **Pinholes**, **Uneven Coverage**, or **No Defect** with contour-fitted bounding boxes and evidence-backed severity.
3. **Domain Root Cause Investigation** — Evaluates batch parameters against ink/substrate operating windows (`knowledge_base.json`) to separate confirmed parameter violations from possible floor hypotheses.
4. **Intelligent Corrective Action** — Generates actionable remediation, verification, and prevention steps and logs engineer verification notes and resolution status.
5. **Historical Defect Intelligence** — Uses SQLite case records and Scikit-learn `NearestNeighbors` (traditional algorithmic KNN over normalized parameters) to surface recurring defect patterns and validated prior fixes.
6. **Quality Intelligence Dashboard** — Interactive Chart.js dashboards for defect trends, defect distribution, root-cause frequency, and ink/fabric performance.

## Tech Stack
- **Frontend**: React.js, Vite, Tailwind CSS, Chart.js (`react-chartjs-2`), Lucide Icons
- **Backend**: Node.js, Express.js, Multer, Sharp (embedded fallback CV analyzer)
- **Database**: Embedded Node SQLite (`node:sqlite`, zero-config) + PostgreSQL schema (`backend/sql/schema.sql`)
- **Vision & Analytics Service**: Python, FastAPI, OpenCV, NumPy, Pillow, Scikit-learn `NearestNeighbors` (`ai-service/`, zero PyTorch / zero ML training required)

## Running Locally

### 1. Install Node Dependencies
```bash
npm run install:all
```

### 2. Start the Python FastAPI OpenCV Service (`http://localhost:8000`)
```bash
cd ai-service
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
No trained `.pth` weights or labelled datasets are required. When the FastAPI service is running, the Node.js backend automatically routes `/api/analyze` image inspection through Python OpenCV + NumPy; otherwise it falls back seamlessly to the embedded Sharp CV analyzer.

### 3. Start Backend & Frontend
Terminal 1 (Express API on `http://localhost:5000`):
```bash
npm run dev:backend
```

Terminal 2 (React + Vite on `http://localhost:5173`):
```bash
npm run dev:frontend
```
