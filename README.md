# PrintTrace AI
**AI-Powered Root Cause Investigation for Textile Printing Failures**

PrintTrace AI detects textile printing defects from uploaded fabric photographs, correlates them with production batch parameters (ink properties, fabric type, curing temperature, curing time, printing pressure), investigates the most likely root causes, recommends corrective actions, and tracks historical defect patterns across batches.

## 6 Core Modules
1. **Production Batch & Material Profiling** — Records ink type, viscosity, fabric type, GSM, curing temperature, curing time, pressure, mesh count, and ambient humidity.
2. **AI-Based Print Defect Detection** — Analyzes printed fabric images (`JPG`, `PNG`, `WEBP`) to detect **Cracking**, **Bleeding**, **Fading**, **Pinholes**, and **Uneven Coverage** with defect localization bounding boxes and confidence scores.
3. **AI Root Cause Investigation** — Correlates visual defects with batch parameters to score root-cause factors (e.g., insufficient curing time, low temperature, excessive printing pressure, ink-substrate mismatch).
4. **Intelligent Corrective Action** — Generates actionable remediation steps and allows engineers to log verification notes and resolution status.
5. **Historical Defect Intelligence** — Searches and compares prior batches to detect recurring defect patterns and similar historical cases.
6. **Quality Intelligence Dashboard** — Interactive Chart.js dashboards for defect trends, defect distribution, root-cause frequency, and ink/fabric performance.

## Tech Stack
- **Frontend**: React.js, Vite, Tailwind CSS, Chart.js (`react-chartjs-2`), Lucide Icons
- **Backend**: Node.js, Express.js, Multer, Sharp (embedded pixel-level CV analyzer)
- **Database**: Embedded Node SQLite (`node:sqlite`, zero-config) + PostgreSQL schema (`backend/sql/schema.sql`)
- **AI Service (Optional Microservice)**: Python, FastAPI, OpenCV, PyTorch / Scikit-learn (`ai-service/`)

## Running Locally

### 1. Install Dependencies
```bash
npm run install:all
```

### 2. Generate Sample Fabric Images (already pre-generated in `backend/uploads/samples/`)
```bash
npm run generate:samples
```

### 3. Start Backend & Frontend
Terminal 1 (Express API on `http://localhost:5000`):
```bash
npm run dev:backend
```

Terminal 2 (React + Vite on `http://localhost:5173`):
```bash
npm run dev:frontend
```

### 4. Optional: Run Python FastAPI OpenCV AI Service (`http://localhost:8000`)
```bash
cd ai-service
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
When the FastAPI service is running, the Node.js backend automatically routes image inference through it; otherwise it uses the built-in Sharp computer-vision analyzer.
