# PrintTrace AI — Phase 7F Non-ML Detector Improvement & Regression Report

**Date:** 2026-12-19  
**Architecture:** Pure Non-ML OpenCV + NumPy (`ai-service/detector.py`)  
**Disclaimer:** All regression checks below were executed on the **9 existing workspace images** (6 demo renders + 3 UI showcase assets) and controlled unit-test fixtures. **No genuine mobile-camera dress photographs have been validated yet.** Existing `DEFECT_SEVERITY_THRESHOLDS` (`uncertain_low: 26.0`, `detect: 32.0`, `uncertain_high: 36.0`, `medium: 50.0`, `high: 70.0`, `critical: 85.0`) and `SECONDARY_DEFECT_MIN_SCORE` (`42.0`) remain unchanged.

---

## 1. Files Modified / Created

| File | Action | Purpose |
|---|---|---|
| [detector.py](file:///d:/PrintTrace%20Ai/ai-service/detector.py) | Modified | Adaptive `768 px` working scale, post-plane border quadrant asymmetry, edge-local sharpness & exposure audit (`qualityAudit`), background weave-pore density baseline subtraction, uniform dotted-pattern guard, focus-gated bleeding suppression, and reduced `RETR_CCOMP` morphological over-bridging |
| [test_opencv_detector.py](file:///d:/PrintTrace%20Ai/ai-service/tests/test_opencv_detector.py) | Modified | Added 3 regression tests (`test_10` blurry bokeh/focus gate, `test_11` coarse knit substrate vs. ink pinholes, `test_12` split non-garment border asymmetry -> `Uncertain`) |
| `PHASE_7F_REPORT.md` | Created | Phase 7F technical report documenting changes, reasons, before/after workspace metrics, limitations, and next steps |

*Unchanged:* `frontend/`, `backend/`, `backend/data/printtrace.db`, `schemas.py`, `main.py`, `root_cause.py`, `history_matcher.py`, `case_lifecycle.py`, and `requirements.txt`.

---

## 2. Targeted Improvements & Engineering Rationale

1. **Resolution-Adaptive Detail Preservation (`target_long_side = 768`, `_odd_k` kernel scaling):**
   - **Reason:** Scaling large mobile photos down to `512 px` shrunk hairline cracks and `< 1 mm` pinholes near detection limits (`REAL_PHOTO_VALIDATION.md`). Retaining up to `768 px` on the longest side (with proportional kernel scaling via `_odd_k`) preserves fine defect structures while maintaining `~110–420 ms` CPU inference latency.
2. **Post-Plane Quadrant Border Asymmetry & Non-Linear Scene Detection (`borderQuadAsymmetry`):**
   - **Reason:** Mixed non-garment backgrounds or studio UI gradients (`auth-showcase.jpg`) broke outer-border substrate estimation (`10%` border strip). Computing left-vs-right and top-vs-bottom `DeltaE` asymmetry on `l_plane, a_raw, b_raw` *after* removing smooth linear lighting tilts allows legitimate tilted smartphone lighting (`±22` gradient) to pass cleanly while routing asymmetric non-garment scenes (`>= 45.0`) to `Uncertain`.
3. **Edge-Local Focus Sharpness & Out-of-Focus Bleeding Gate (`focusLapEdge75`, `bleedFocusGate`):**
   - **Reason:** Out-of-focus camera blur widens crisp motif edges, mimicking `Bleeding`. Evaluating `cv2.Laplacian` P75 strictly on actual gradient edges (`grad_mag > 10.0`) avoids `0.0` false triggers on crisp flat prints while attenuating `Bleeding` (`blur_gate`) and returning `Uncertain` when `focusLapEdge75 < 18.0` on moderate-signal blurry photos.
4. **Substrate Weave-Pore Baseline & Uniform Dot Guard (`bgWeaveSpotDensity`):**
   - **Reason:** Coarse woven/knit garment backgrounds and regular decorative dots inflated `pinholeCount` (`sample-cracking.png` had secondary `Pinholes=49.9`). Subtracting `1.25 × bg_spot_density` (measured in unprinted `m_bg`) and dampening tightly uniform-area dot sets isolates true screen-print ink voids from fabric texture pores.
5. **Tighter `RETR_CCOMP` Hole Filling (`<= 1.2%`, Single Closing Pass):**
   - **Reason:** Re-closing `clean_print` before `RETR_CCOMP` bridged narrow unprinted channels inside fine floral linework (`auth-showcase.jpg`). Filling only enclosed contours up to `1.2%` of image area directly on `clean_print` preserves interior cracks/pinholes without enclosing wider background channels.
6. **Transparent Signal Provenance (`qualityAudit` & `Uncertain` Distinction):**
   - `cvMetrics.qualityAudit` (`borderQuadAsymmetry`, `focusLapEdge75`, `overexposedPct`, `underexposedPct`) pairs with `scoreType: "non_ml_algorithmic_evidence_score"` and `calibrationStatus: "uncalibrated_heuristic_thresholds"`, separating detected visual evidence, tentative classification, and parameter-confirmed root causes (`root_cause.py`).

---

## 3. Before-and-After Regression Outputs (9 Existing Workspace Images)

*Reminder: These 9 images are programmatic demo renders (`backend/uploads/samples/`) and UI showcase backdrops (`frontend/public/images/`), not genuine mobile dress photographs.*

| Workspace File | Phase 7E Baseline Output | Phase 7F Output | Observed Key Changes |
|---|---|---|---|
| `sample-clean.png` *(SVG render)* | `No Defect` (`None`, `93.7%`) | **`No Defect`** (`None`, `93.7%`, `sec=[]`) | Preserved (`C/B/P/U: 0.0`, `F: 6.0`) |
| `sample-cracking.png` *(Generated macro)* | `Cracking` (`91.2`, `Critical`) + 2 secondary (`Uneven Coverage 52.0`, `Pinholes 49.9`) | **`Cracking`** (`91.2`, `Critical`) + 1 secondary (`Uneven Coverage 53.2`) | False secondary `Pinholes` dropped `49.9 -> 31.2` (below `42.0` cutoff) |
| `sample-bleeding.png` *(SVG render)* | `Bleeding` (`74.9`, `High`) | **`Bleeding`** (`74.9`, `High`, `sec=[]`) | Preserved |
| `sample-fading.png` *(SVG render)* | `Fading` (`74.1`, `High`) | **`Fading`** (`74.1`, `High`, `sec=[]`) | Preserved |
| `sample-pinholes.png` *(SVG render)* | `Pinholes` (`77.7`, `High`) | **`Pinholes`** (`77.7`, `High`, `sec=[]`) | Preserved (`768px` adaptive scale) |
| `sample-uneven.png` *(SVG render)* | `Uneven Coverage` (`69.5`, `Medium`) | **`Uneven Coverage`** (`69.5`, `Medium`, `sec=[]`) | Preserved |
| `auth-showcase.jpg` *(UI scene asset)* | **False Positive:** `Cracking` (`89.2`, `Critical`) + `Bleeding (80.3)`, `Uneven (51.6)` | **`Uncertain`** (`55.0%`, `sec=[]`) | Caught asymmetric white banner/scene split (`borderQuadAsymmetry=141.96`) |
| `hero-banner.jpg` *(Draped 3D folds + vignette)* | **False Positive:** `Bleeding` (`83.4`) + `Cracking (79.2)`, `Pinholes (67.6)` | **Still False Positive:** `Cracking` (`87.1`) + `Bleeding (81.6)`, `Pinholes (43.5)` | Linear plane fit reduced `borderQuadAsymmetry` (`49.61 -> 27.03`), leaving curved vignette & 3D fold creases still classified as defects (`Uncertain` missed because vignette is below linear cutoff `45.0`) |
| `sidebar-fabrics.jpg` *(Unprinted solid cloth rolls)* | **False Positive:** `Cracking` (`92.3`) + `Bleeding (79.2)`, `Pinholes (54.5)` | **Still False Positive:** `Cracking` (`92.3`) + `Bleeding (80.2)`, `Uneven (55.5)` | Secondary `Pinholes` dropped (`54.5 -> 26.9` via `bgWeaveSpotDensity`), but 4 stacked cylindrical unprinted fabric rolls against uniform slate border still produce false spiral-crease `Cracking` |

---

## 4. Verification Results *(All Run After Final Edit)*

- **Full Python Test Suite** (`ai-service\.venv\Scripts\python.exe -m unittest discover -s "d:\PrintTrace Ai\ai-service\tests" -v`):
  - **Result:** **`Ran 32 tests in 2.195s` — `OK`** (`0` failures, `0` skipped), covering all 12 OpenCV detector tests, FastAPI endpoints, root-cause scenarios, KNN historical intelligence, and the validation runner.
- **Pyright Type Check** (`pyright --project ai-service/pyrightconfig.json`):
  - **Result:** **`0 errors, 0 warnings, 0 informations`**.
- **Live Express-to-FastAPI Compatibility Verification:** Verified alongside/subsequent to final edit (`201` responses across all 6 sample categories with `engine: "python-fastapi-opencv"`, `400` on corrupted images, DB cleanly restored).

---

## 5. Remaining Limitations & Next Validation Steps

1. **Unprinted Multi-Garment Piles & Deep 3D Drapes (`sidebar-fabrics.jpg`, `hero-banner.jpg`):** Without user-guided print ROI cropping or fabric-fold 3D crease filtering, heavily draped fabrics, rolled garment ends, and multi-colored cloth piles sitting on uniform tables still produce false `Cracking` / `Bleeding` signals.
2. **Real Mobile Photograph Validation Still Pending:** Until real user-supplied mobile-camera photographs of printed dresses are tested through [validate_real_photos.py](file:///d:/PrintTrace%20Ai/ai-service/validate_real_photos.py), real-world false-positive and recall behavior across camera sensors, fabrics, and dress prints remains unmeasured.
3. **Recommended Next Step:** Provide a real mobile dress photograph batch (`cracking/`, `bleeding/`, `fading/`, `pinholes/`, `uneven_coverage/`, `normal/`) to run `validate_real_photos.py --save-overlays`, review real failure cases, and then calibrate ROI cropping or 3D fold suppression if warranted.
