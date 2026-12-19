# PrintTrace AI — Phase 7A Non-ML Architecture Migration Audit

**Date:** 2026-12-19  
**Audit Scope:** Complete inspection of `d:\PrintTrace Ai` to plan a **100% Non-ML, Zero-Training-Dataset architecture** using traditional computer vision (OpenCV + NumPy / Sharp), mathematical metrics, domain-rule root-cause reasoning, KNN parameter matching, and SQLite intelligence.  
**Audit Status:** Read-only audit complete. Zero existing code files, frontend components, backend routes, database schemas, or dependencies were modified.

---

## 1. Existing Architecture Inventory

PrintTrace AI currently spans three tiers:

### 1.1 Frontend (`frontend/`) — React + Vite + Tailwind CSS
- **Entry & Routing:** [App.jsx](file:///d:/PrintTrace%20Ai/frontend/src/App.jsx), [main.jsx](file:///d:/PrintTrace%20Ai/frontend/src/main.jsx), [client.js](file:///d:/PrintTrace%20Ai/frontend/src/api/client.js).
- **Pages:** `AuthPage.jsx`, `DashboardPage.jsx`, `NewAnalysisPage.jsx`, `AnalyticsPage.jsx`, `HistoryPage.jsx`, `SettingsPage.jsx`.
- **UI Cards & Modals:** `UploadCard.jsx`, `ProductionDetailsCard.jsx`, `AnalysisResultCard.jsx`, `BatchDetailModal.jsx`, `HistoricalInsightsCard.jsx`, `QualityChartCard.jsx`, `RecentActivityCard.jsx`, `HeroBanner.jsx`, `Sidebar.jsx`, `TopBar.jsx`.
- **Visual Defect Contract Expected by UI:** Displays `defect_detected`, `defect_type`, `confidence_pct`, `severity`, percentage bounding box (`bbox_x`, `bbox_y`, `bbox_w`, `bbox_h`), `cv_metrics`, `possible_root_causes`, `root_cause_factors`, `suggested_actions`, `primary_action`, and `historical` batch matches.

### 1.2 Backend (`backend/`) — Node.js + Express + Embedded SQLite (`node:sqlite`)
- **Server & Routes:** [server.js](file:///d:/PrintTrace%20Ai/backend/src/server.js) (`PORT=5000`), `routes/{auth.js, dashboard.js, analyze.js, batches.js, analytics.js, settings.js}`.
- **Database:** [database.js](file:///d:/PrintTrace%20Ai/backend/src/db/database.js) (`backend/data/printtrace.db`) and PostgreSQL parity reference [schema.sql](file:///d:/PrintTrace%20Ai/backend/sql/schema.sql) with tables `users`, `production_batches`, `defect_inspections`, `activity_logs`, `system_settings`.
- **Services:**
  - [imageAnalyzer.js](file:///d:/PrintTrace%20Ai/backend/src/services/imageAnalyzer.js): Checks `AI_SERVICE_URL` (`http://localhost:8000/health`), submits `POST /analyze` to FastAPI when available, and automatically falls back to embedded `analyzePixelsWithSharp()` (`node-sharp-cv`).
  - [rootCauseEngine.js](file:///d:/PrintTrace%20Ai/backend/src/services/rootCauseEngine.js): Parameter correlation engine for all 6 outcome states (`Cracking`, `Bleeding`, `Fading`, `Pinholes`, `Uneven Coverage`, `No Defect`).
  - [historyIntelligence.js](file:///d:/PrintTrace%20Ai/backend/src/services/historyIntelligence.js): SQLite similarity scoring, recurring pattern aggregation, and combo statistics.
  - [mailer.js](file:///d:/PrintTrace%20Ai/backend/src/services/mailer.js): Email verification notifications.
- **Demo Assets:** `backend/scripts/generateSamples.js` & `backend/uploads/samples/` (`sample-bleeding.png`, `sample-clean.png`, `sample-cracking.png`, `sample-fading.png`, `sample-pinholes.png`, `sample-uneven.png`).

### 1.3 Python AI Microservice (`ai-service/`) — FastAPI + OpenCV + Scikit-learn + Legacy ML Stack
- **API & Validation:** [main.py](file:///d:/PrintTrace%20Ai/ai-service/main.py) (`/health`, `/analyze`, `/investigate`, `/historical/match`, `/historical/cases`, `/historical/feedback`) and [schemas.py](file:///d:/PrintTrace%20Ai/ai-service/schemas.py).
- **Non-ML CV Prototype (Currently Disconnected from `/analyze`):** [detector.py](file:///d:/PrintTrace%20Ai/ai-service/detector.py) (`detect_textile_defect()`).
- **Rule-Based Root Cause & Historical KNN Modules (Fully Non-ML & Active):**
  - [root_cause.py](file:///d:/PrintTrace%20Ai/ai-service/root_cause.py) + [knowledge_base.json](file:///d:/PrintTrace%20Ai/ai-service/knowledge_base.json)
  - [history_matcher.py](file:///d:/PrintTrace%20Ai/ai-service/history_matcher.py) (`NearestNeighbors` + `StandardScaler`)
  - [case_lifecycle.py](file:///d:/PrintTrace%20Ai/ai-service/case_lifecycle.py) (`historical_cases` + outcome feedback tables in `printtrace.db`)
- **Legacy ML / Dataset Pipeline (Unusable Online & Now Out of Scope):**
  - [train_mobilenetv3.py](file:///d:/PrintTrace%20Ai/ai-service/train_mobilenetv3.py) (`MODEL_PATH = models/mobilenetv3_printtrace.pth`, never trained)
  - `ai-service/scripts/` (`validate_and_split.py`, `audit_dataset.py`, `dataset_readiness.py`, `acquisition_intake.py`, `review_annotations.py`, `source_registry.py`)
  - `ai-service/datasets/` (`textile_defects/*` all `0` images, `raw/`, `COLLECTION_GUIDE.md`, `DATASET_AUDIT.md`, `READINESS_REPORT.*`, `*_template.csv`)

---

## 2. ML Dependencies, Files, Endpoints & References (Target Cleanup for Approved Phase)

*Note: Per Phase 7A restrictions, none of these have been deleted or altered yet.*

### 2.1 Python Dependencies (`ai-service/requirements.txt`)
| Package | Current Version | Migration Action | Reason |
|---|---|---|---|
| `torch` | `2.5.1` | **Remove** | Deep learning tensor/training engine (~500+ MB); unused without MobileNetV3 |
| `torchvision` | `0.20.1` | **Remove** | CNN architectures & ImageNet weights; unused without MobileNetV3 |
| `fastapi` | `0.115.6` | **Keep** | Core microservice API framework |
| `uvicorn` | `0.34.0` | **Keep** | ASGI HTTP server |
| `python-multipart` | `0.0.20` | **Keep** | Multipart image upload handling |
| `opencv-python` | `4.10.0.84` | **Keep** | Core traditional CV engine (morphology, LAB/HSV, contours, FFT/gradients) |
| `numpy` | `1.26.4` | **Keep** | Matrix math, percentiles, histograms, spatial statistics |
| `scikit-learn` | `1.5.2` | **Keep** | Traditional non-trained algorithmic `NearestNeighbors` KNN + `StandardScaler` in `history_matcher.py` (optional K-Means color quantization for print ROI) |
| `pillow` | `11.0.0` | **Keep** | Fast image format/EXIF/resolution validation |
| `httpx` | `0.28.1` | **Keep** | FastAPI `TestClient` test runner |

### 2.2 ML Files, Endpoints & References to Archive/Refactor Later
1. **Files to Archive or Remove:**
   - `ai-service/train_mobilenetv3.py`
   - `ai-service/scripts/{validate_and_split.py, audit_dataset.py, dataset_readiness.py, acquisition_intake.py, review_annotations.py, source_registry.py}`
   - `ai-service/datasets/` *(empty `textile_defects/` folders, `raw/`, CSV templates, dataset readiness/collection guides; `DATASET_AUDIT.md` may optionally be archived as historical project rationale)*
   - ML/dataset-only unit tests: `ai-service/tests/test_dataset_readiness.py`, `ai-service/tests/test_acquisition_workflow.py`, and dataset validation tests in `ai-service/tests/test_phase2_and_rules.py`
2. **Code & Contract References to Refactor:**
   - `ai-service/main.py`: Remove `MODEL_PATH` check and `503 model_unavailable` / `501` stubs in `/analyze` (lines 30, 99–113, 139–157); wire `/analyze` to the upgraded Non-ML OpenCV inspection pipeline (`detector.py`) and return full `AnalyzeResponse` compatible with Express `imageAnalyzer.js`.
   - `ai-service/schemas.py`: Update `HealthResponse` (`mobilenetv3_model_available`, `model_path` -> replace/augment with `cv_engine_ready`, `analysis_engine: "opencv_numpy_non_ml_v2"`, `root_cause_engine`, `historical_intelligence`), and add explicit `AnalyzeResponse` schema.
   - `ai-service/tests/test_fastapi_endpoints.py`: Update `test_1_health_reports_untrained_model_honestly` and `test_2_analyze_validates_images_and_refuses_fake_predictions` to assert real OpenCV classification, bounding boxes, severity, and `cvMetrics`.
   - Documentation & Comments: Update [README.md](file:///d:/PrintTrace%20Ai/README.md#L18-L49) (`PyTorch` references) and comment in [imageAnalyzer.js](file:///d:/PrintTrace%20Ai/backend/src/services/imageAnalyzer.js#L7) (`OpenCV/PyTorch`).

---

## 3. Existing Feature Readiness vs. Migration Gaps

| Planned Capability | Current Status | Notes & Gaps Found During Audit |
|---|---|---|
| **1. Printed Region Extraction** | **Not Implemented** | Both `detector.py` and `imageAnalyzer.js` resize the entire photo to `256×256` without isolating printed artwork from dress folds, tabletop backgrounds, or unprinted textile margins. |
| **2–6. Five Defect Inspections** | **Prototype Only (`node-sharp-cv` active; `detector.py` unused)** | FastAPI `/analyze` currently refuses (`503`), forcing Express onto `analyzePixelsWithSharp()`. Both `detector.py` and `imageAnalyzer.js` rely on `local_mean > 145` (`bright_mask`), which **misses cracks/pinholes on dark-colored prints**, confuses crisp printed borders/weave with defects, and uses fixed `256×256` resolution (too coarse for small `pinholes`). |
| **7. Defect Severity Assessment** | **Basic Prototype** | Fixed heuristics (`<32 None`, `>=46 Medium`, `>=72 High`) lacking defect area-ratio (`defect_area / print_area`) and `Critical` tier calibration (`schema.sql` documents `Low, Medium, High, Critical`). |
| **8. Visual Evidence & Region Highlighting** | **Basic Prototype** | Current bounding box (`bbox`) uses a fixed `w=44.0%, h=48.0%` rectangle centered on an `8×8` tile index. Does not produce tight contour-fitted bounding boxes, secondary hotspots, or annotated defect overlay maps. |
| **9–10. Parameter Root Cause & Corrective Actions** | **Already Complete** | `root_cause.py` + `knowledge_base.json` (Python) and `rootCauseEngine.js` (Express) already distinguish confirmed vs. possible causes, validate telemetry bounds, and output corrective/verification steps. |
| **11. Historical Case Matching & Solution Reuse** | **Already Complete** | `history_matcher.py` (Scikit-learn `NearestNeighbors` KNN + `MIN_DOMAIN_SCALES`), `case_lifecycle.py` (trusted resolution feedback), and Express `historyIntelligence.js` work cleanly without ML training. |
| **12. Quality Analytics & Reports** | **Already Complete** | `dashboard.js`, `analytics.js`, `batches.js`, `AnalyticsPage.jsx`, `HistoryPage.jsx`, and `BatchDetailModal.jsx` function end-to-end on SQLite. |

---

## 4. Proposed Non-ML Algorithms (OpenCV + NumPy)

To analyze real smartphone fabric/dress photographs reliably at `512×512` (working resolution preserving fine cracks and micro-pinholes) without labelled training data:

### Stage 0 — Illumination Normalization & Printed Region Extraction (`M_print`, `M_margin`)
1. **Image Standardization & Illumination Flattening:**
   - Resize longest side to `512 px` (preserving aspect ratio for geometry, padding or tracking normalized `[0..100%]` coords).
   - Convert BGR $\rightarrow$ CIE `LAB` (`L*, a*, b*`). Compute smooth background illumination field `L_bg = GaussianBlur(L*, sigma≈35)` and apply local illumination normalization (`L_norm = clip(L* - L_bg + mean(L*), 0, 255)`) plus gentle `CLAHE(clipLimit=1.5)` so dress folds and camera vignetting do not create false dark regions.
2. **Garment Substrate vs. Printed Artwork Separation:**
   - Estimate dominant unprinted substrate color `(L_sub, a_sub, b_sub)` from the outer garment border clusters (excluding extreme out-of-frame scene pixels via central ROI / GrabCut-lite saliency if a dress sits on a table).
   - Compute perceptual color contrast $\Delta E_{76} = \sqrt{(L^* - L_{\text{sub}})^2 + (a^* - a_{\text{sub}})^2 + (b^* - b_{\text{sub}})^2}$ combined with local spatial entropy/saturation difference.
   - Threshold via adaptive Otsu + morphological closing (`MORPH_CLOSE`, `5×5`) + area filtering (`area >= 0.5%` of image) to yield:
     - **`M_print` (Printed Region Mask):** All ink-covered artwork/logo zones (works equally for **white ink on black cloth** and **dark ink on light cloth**).
     - **`M_print_interior`:** `erode(M_print, 4 px)` — interior ink body excluding crisp artwork outlines so normal graphic borders never trigger crack/pinhole alerts.
     - **`M_margin`:** `dilate(M_print, 16 px) & ~dilate(M_print, 1 px)` — immediate unprinted textile halo surrounding print edges.
     - **Weave Guard (Optional FFT Suppression):** Identify high-frequency periodic grid peaks in 2D FFT magnitude of `M_margin` so regular knit/woven yarn texture does not inflate crack/pinhole scores.

### Algorithm 1 — Cracking Inspection
- **Physical Signature:** Brittle cured ink splits into jagged, elongated micro-fissures inside `M_print_interior` exposing underlying substrate color.
- **Mathematical Pipeline:**
  1. Compute dual-polarity morphological **Black-Hat** (dark cracks inside bright ink) and **Top-Hat** (light substrate showing through dark ink cracks) across linear/cross structuring elements (`5×5`, `9×9`), keeping only pixels whose color moves toward `(L_sub, a_sub, b_sub)` ($\Delta E_{\text{pixel,sub}} < \Delta E_{\text{ink,sub}} \cdot 0.65$).
  2. Combine with Hessian ridge/eigenvalue response (or multi-angle Sobel second-derivative ridges) inside `M_print_interior`.
  3. Extract connected components (`cv2.connectedComponentsWithStats`) and retain components with **elongation / linearity** ($\text{perimeter}^2 / (4\pi \cdot \text{area}) \ge 2.2$ or aspect ratio $\ge 2.5$) and skeletonized length $\ge 8\text{ px}$.
  4. **Score:** Combines normalized crack skeleton length density inside `M_print_interior`, fissure count, and substrate exposure contrast.

### Algorithm 2 — Bleeding Inspection
- **Physical Signature:** Ink/dye wicks along textile capillaries past printed borders into `M_margin`, creating feathery, low-sharpness color halos matching the print hue.
- **Mathematical Pipeline:**
  1. Compute Euclidean distance transform `D = cv2.distanceTransform(~M_print, L2)` across `M_margin` (`1..16 px` outside print borders).
  2. Measure **Chromatic Halo Leakage:** Find pixels in `M_margin` (`D in [2, 14]`) where substrate chroma deviation $\Delta E_{ab}(a^*, b^*; a_{\text{sub}}, b_{\text{sub}}) > \tau_{\text{chroma}}$ AND pixel hue angle aligns within $\pm 30^\circ$ of the nearest `M_print` ink boundary hue.
  3. Measure **Edge Roll-off Width ($w_{90\rightarrow10}$):** Sample radial `a*b*` chromatic profiles perpendicular to the print edge contour; crisp prints transition in `1–3 px`, while bleeding exhibits a wide, monotonic ramp (`5–15 px`) with **low Laplacian peak relative to color spread** (distinguishes soft dye feathering from sharp multi-color artwork).
  4. **Score:** Weighted product of leaked halo area %, radial ramp width, and edge-softness ratio.

### Algorithm 3 — Fading Inspection
- **Physical Signature:** Over-curing, scorch, or insufficient ink transfer dulls color saturation, compresses tonal contrast inside `M_print`, and (on white/light prints) introduces thermal yellowing (`+b*`).
- **Mathematical Pipeline:**
  1. Exclude intentional white/achromatic prints from saturation penalties by checking `M_print` luminance vs substrate luminance (`abs(mean_L_print - L_sub)`).
  2. Compute **Print Chroma Strength** (`75th` and `90th` percentiles of $C^* = \sqrt{{a^*}^2 + {b^*}^2}$ inside `M_print_interior` — percentiles prevent sparse highlights from skewing the result).
  3. Compute **Print-to-Substrate Perceptual Separation** ($\Delta E_{\text{print,sub}}$) and **Internal Contrast Span** (`P90(L*) - P10(L*)` and `std(C*)` inside `M_print`).
  4. Flag thermal scorch / yellowing index (`+b*` elevation in bright ink regions when correlated with high temperature/time parameters).
  5. **Score:** Driven by suppressed $\Delta E_{\text{print,sub}}$, collapsed `C*_p90` on colored prints, and flat tonal histogram spread (inversely gated so sharp bleeding edges or localized cracks do not masquerade as global fading).

### Algorithm 4 — Pinholes Inspection
- **Physical Signature:** Air bubbles, dust, or clogged mesh create discrete, tiny circular un-inked voids inside solid ink regions.
- **Mathematical Pipeline:**
  1. Apply multi-scale **Difference-of-Gaussians (DoG)** and isotropic **Black-Hat + Top-Hat** (`disk(5)` and `disk(9)`) inside `M_print_interior` (supporting both dark voids on light ink and light voids on dark ink).
  2. Filter candidate spots whose pixel color approaches substrate `(L_sub, a_sub, b_sub)` (`substrate_similarity >= 0.55`).
  3. Run `connectedComponentsWithStats` and retain only compact micro-voids: area `4–220 px`, **circularity** $4\pi A / P^2 \ge 0.48$, and bounding-box aspect ratio $\le 2.0$. *(Rejects elongated cracks and background yarn intersections.)*
  4. **Score:** Combines spatial pinhole count density (`voids per 10k print px`), total void area %, and spot intensity contrast.

### Algorithm 5 — Uneven Coverage Inspection
- **Physical Signature:** Starved ink or uneven squeegee pressure creates patchy, streaky ink density variations and weave show-through across regions of the *same* nominal print color.
- **Mathematical Pipeline:**
  1. **Color-Cluster Isolation (Multi-Color Graphic Guard):** Run fast `MiniBatchKMeans` or OpenCV `kmeans` (`k = 1..4` selected via elbow/silhouette on `LAB` inside `M_print_interior`) to separate intentional multi-color artwork zones. Evaluate uniformity **within each solid-color ink cluster** (`area >= 5%` of `M_print`), preventing multi-color logos from triggering false uneven coverage!
  2. Partition each dominant ink cluster into local grid blocks (`16×16` cells) and measure **Intra-Ink Spatial $\Delta E$ Dispersion** ($\text{IQR}(\Delta E_{\text{cell}})$ and spatial block-to-block gradient).
  3. Compute **Squeegee Banding / Streak Index** via 1D horizontal & vertical projection variance inside the ink mask, plus **Micro-Weave Show-Through Ratio** (fraction of interior ink pixels falling near `(L_sub, a_sub, b_sub)` without forming crisp cracks or circular pinholes).
  4. **Score:** Combines intra-cluster density variance, directional streak banding, and diffuse weave show-through.

---

## 5. Severity Assessment, Confidence & Visual Evidence Calculation

### 5.1 Bounded Severity Calculation (`0–100` Scale)
Each defect computes a physical visual score $V_c \in [0, 100]$ from **Defect Area Fraction** ($A_{\text{defect}} / A_{\text{print}}$), **Peak Signal Intensity** ($z$-score / $\Delta E$), and **Spatial Dispersion**. Optional process-parameter corroboration adds a capped contextual nudge ($\le +6$ points, never triggering a defect from `0` visual evidence alone).

Severity maps cleanly to [schema.sql](file:///d:/PrintTrace%20Ai/backend/sql/schema.sql#L44) tiers:
- $V_{\max} < 32$ $\rightarrow$ **`No Defect`** (`severity = "None"`)
- $32 \le V_{\max} < 50$ $\rightarrow$ **`Low`**
- $50 \le V_{\max} < 70$ $\rightarrow$ **`Medium`**
- $70 \le V_{\max} < 85$ $\rightarrow$ **`High`**
- $V_{\max} \ge 85$ $\rightarrow$ **`Critical`**

*(Note: Unlike ML probability, `confidencePct` should reflect deterministic signal margin $\text{clamp}(55 + 0.45 \cdot V_{\max} + 0.25 \cdot (V_{\max} - V_{\text{2nd}}), 55, 98)$ — measuring visual evidence strength and separation from runner-up defect scores, transparently documented as CV rule strength rather than statistical ML posterior probability.)*

### 5.2 Visual Evidence & Defect-Region Highlighting
1. **Contour-Fitted Primary Bounding Box (`bbox`):** Compute the connected component cluster (or smoothed `16×16` density peak window for diffuse `Fading`/`Uneven Coverage`) on the winning defect mask `M_winner`, returning exact tight normalized percentages `{x, y, w, h}` instead of a hardcoded `44% × 48%` box.
2. **Extended Evidence Inside `cv_metrics` JSON (Zero Schema Change):** Store `printedAreaPct`, `defectAreaPct`, `secondaryDefectBoxes` (up to 3 localized sub-regions), `primarySubstrateDeltaE`, `affectedClusterCount`, and `evidenceSummary` inside the existing `defect_inspections.cv_metrics` JSON field.
3. **Optional Visual Overlay Rendering (Future Enhancement):** Save or return a contour/heatmap overlay PNG (highlighting `M_print` outline in cyan and `M_winner` hotspots in red/amber) alongside the original photo for `AnalysisResultCard.jsx` and `BatchDetailModal.jsx` if UI opt-in is later approved.

---

## 6. Root Cause, Corrective Actions & Historical Intelligence Integration

- **Preservation of Existing Engines:**
  - Python `ai-service/root_cause.py` + `knowledge_base.json` and `history_matcher.py` + `case_lifecycle.py` already run 100% deterministically without ML training.
  - Because `history_matcher.py` uses **Scikit-learn `NearestNeighbors`** (a pure geometric Euclidean distance index over standardized production parameters `temperature_c`, `curing_time_sec`, `printing_pressure_bar`, `mesh_count`, `ambient_humidity_pct`, `print_speed_m_min` with `MIN_DOMAIN_SCALES`), it satisfies the user requirement as a traditional mathematical algorithm.
- **Planned Closed-Loop Synergy:**
  - Pass `defect_type`, `severity`, `cv_metrics` quantitative severity (e.g., `defectAreaPct`), and `production_params` from `/analyze` into `investigate_with_historical_reuse()` cleanly.
  - Keep Node.js Express (`analyze.js` + `rootCauseEngine.js` + `historyIntelligence.js`) working identically — when Python FastAPI is running on `:8000`, `tryPythonAiService()` receives upgraded `python-fastapi-opencv` detection results; when FastAPI is offline, Express gracefully falls back to `node-sharp-cv` (optionally upgraded in a later phase for closer parity).

---

## 7. Technical Limitations (Uncontrolled Mobile Photographs Without Golden Reference)

1. **No Master / Reference Artwork Comparison:** Without a "golden" digital design or defect-free reference template, traditional CV cannot mathematically distinguish *intentional* graphic styling (e.g., vintage distressed cracked fonts, watercolor bleed gradients, halftone fade patterns, intentional speckled splatter prints) from real production defects.
2. **Fabric Folds, Drapes & Specular Lighting:** Casual dress/garment photos contain 3D wrinkles, ambient shadows, and camera flash hotspots. Although `LAB` illumination flattening mitigates gradual shading, sharp shadow creases inside bright ink can mimic cracks if lighting is directional.
3. **Unknown Physical Scale (Pixels vs. Millimeters):** Without a calibration marker or fixed camera working distance, `0.2–2 mm` screen-print `pinholes` cannot be physically measured in millimeters; thresholds must use relative pixel-ratio bands calibrated against `M_print` size.
4. **Motion Blur & Heavy JPEG Compression:** Out-of-focus mobile shots soften crisp print boundaries (raising false `Bleeding` scores) and smear tiny `Pinholes`.
5. **Single-Label Primary Output vs. Mixed Defects:** Existing `defect_inspections.defect_type` stores one primary label per inspection (`Cracking`, `Bleeding`, `Fading`, `Pinholes`, `Uneven Coverage`, or `No Defect`), though `cv_metrics` records all 5 sub-scores simultaneously.

---

## 8. Phase-by-Phase Non-ML Migration Roadmap

*All code modifications and dependency changes await explicit user approval before execution.*

### Phase 7B — OpenCV Inspection Engine Upgrade & FastAPI Wiring (`ai-service/`)
1. Upgrade `ai-service/detector.py` with Stage 0 (`LAB` illumination normalization + `M_print`/`M_margin` ROI segmentation), the 5 multi-polarity defect algorithms (`Cracking`, `Bleeding`, `Fading`, `Pinholes`, `Uneven Coverage`), tight contour `bbox`, and `Low/Medium/High/Critical` severity scoring.
2. Update `ai-service/schemas.py` and `ai-service/main.py` to remove the `MODEL_PATH` / `503 model_unavailable` gate in `/analyze`, wire `/analyze` directly to the new OpenCV engine (preserving strict input validation `400/422`), and update `/health` telemetry cleanly.

### Phase 7C — ML Artifact Cleanup & Dependency Slimming
1. Remove `torch` and `torchvision` from `ai-service/requirements.txt` (keeping `fastapi`, `uvicorn`, `opencv-python`, `numpy`, `scikit-learn`, `pillow`, `httpx`).
2. Archive or remove `train_mobilenetv3.py`, `scripts/` dataset collection utilities, empty `datasets/textile_defects/` folders, and ML-specific dataset tests upon explicit user confirmation.
3. Update `README.md` and code comments (`imageAnalyzer.js`) to reflect the pure Non-ML CV + Rule-Engine + KNN architecture.

### Phase 7D — Integration Parity & Verification (Backend / Optional UI Evidence)
1. Verify Express `backend/src/services/imageAnalyzer.js` integration with live FastAPI `:8000` across all 6 demo samples (`backend/uploads/samples/*`) plus dark-ground and synthetic-stress OpenCV unit test patterns (kept strictly inside ephemeral unit tests, never saved as ML training data).
2. *(Optional, if approved)* Surface `printedAreaPct` / `defectAreaPct` / visual hotspot overlays from `cv_metrics` in `AnalysisResultCard.jsx` and `BatchDetailModal.jsx` without altering existing database schemas.

---

## 9. Risks & Testing Requirements

| Risk | Mitigation | Verification / Test Requirement |
|---|---|---|
| **Dark-ink false negatives** (`bright_mask > 145` legacy flaw) | Replace brightness-only mask with $\Delta E$ substrate contrast `M_print` + dual-polarity Top-Hat/Black-Hat | Unit test cracking & pinholes on both **white ink on dark cloth** and **dark ink on light cloth** |
| **Multi-color print false `Uneven Coverage`** | Segment `M_print` into dominant ink color clusters before measuring intra-cluster variance | Unit test clean 3-color geometric print $\rightarrow$ must classify `No Defect` |
| **Crisp print edge triggering false `Cracking`/`Bleeding`** | Erode `M_print` by `4 px` for interior cracks/pinholes; measure chromatic roll-off width for `Bleeding` | Unit test crisp high-contrast logo print $\rightarrow$ low crack & bleed scores |
| **Breaking Express / SQLite contract** | Keep exact `analyze.js` JSON keys + zero DB schema changes | Run Node/Express `/api/analyze` integration test against live FastAPI `:8000` and offline fallback |
| **Regressing Root Cause & KNN tests** | Do not alter `root_cause.py`, `knowledge_base.json`, `history_matcher.py`, `case_lifecycle.py` | Run full Python `unittest` suite (`test_root_cause_scenarios.py`, `test_historical_intelligence.py`, updated `test_fastapi_endpoints.py`, new `test_opencv_detector.py`) + `pyright` (`0 errors`) |

---

**Awaiting your approval** to begin **Phase 7B** (and confirm whether you want ML training scripts/datasets archived or deleted in **Phase 7C**).
