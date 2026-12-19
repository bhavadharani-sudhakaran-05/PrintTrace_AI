# PrintTrace AI — Phase 7E Real-World Mobile Photograph Validation Protocol & Baseline Audit

**Date:** 2026-12-19  
**Architecture State:** Non-ML OpenCV + NumPy (`detector.py`, Phase 7B–7D thresholds unmodified)  
**Production DB Impact:** Zero (`validate_real_photos.py` runs strictly read-only against images without touching `backend/data/printtrace.db`).

---

## 1. Real-World Mobile Photograph Validation Protocol

Because factory visits and physical production swatch collection are unavailable, real-world validation uses **ordinary mobile-camera photographs of printed dresses/garments provided by the user** or **publicly licensed photographs with verified permissions** (`CC0`, `CC BY`, `CC BY-SA`).

### 1.1 Intake & Ground-Truth Rules
1. **No Synthetic Substitutes:** Never mix AI-generated images, Photoshop edits, or screen captures of vector mockups into real-photo validation batches.
2. **Paired Capture Protocol (Recommended for Every Dress):**
   - For each garment evaluated, capture **1 Full-Print / Garment Overview photo** AND **2–3 Close-Up Defect / Clean ROI photos** whenever possible, recording `photo_type` (`full_dress` vs `closeup`), `expected_class` (`cracking`, `bleeding`, `fading`, `pinholes`, `uneven_coverage`, `normal`), `fabric_color`, `ink_color`, and `lighting` in an optional CSV manifest.
3. **Directory Organization for Automated Evaluation:**
   Place user-provided photos in a local evaluation folder outside production datasets (e.g., `mobile_validation_batch/`):
   ```text
   mobile_validation_batch/
     cracking/
     bleeding/
     fading/
     pinholes/
     uneven_coverage/
     normal/            # clean printed motifs & intentional multi-color/decorative designs
   ```
   *(Or place flat filenames in one folder paired with a `manifest.csv` containing `filename,expected_class,photo_type,lighting,notes`.)*
4. **Non-Mutating Execution Command (`validate_real_photos.py`):**
   ```powershell
   & "d:\PrintTrace Ai\ai-service\.venv\Scripts\python.exe" "d:\PrintTrace Ai\ai-service\validate_real_photos.py" `
     --input "<path-to-mobile-photos>" `
     --output-dir "d:\PrintTrace Ai\ai-service\validation_runs\trial_01" `
     --save-overlays `
     --include-root-cause
   ```
   Review generated `validation_summary.md`, `validation_summary.json`, and `overlays/*_overlay.png` before recommending any threshold changes.

---

## 2. Mobile Photograph Capture Requirements

| Parameter | Close-Up Print / Defect Photo *(Primary Target)* | Full Dress / Whole-Garment Photo *(Stress & Framing Test)* |
|---|---|---|
| **Distance & Framing** | `10–25 cm` perpendicular (`90°`) camera angle; printed artwork fills **60–85%** of frame with a visible `10–20%` unprinted garment border | `60–120 cm` flat-lay or hanging shot; garment laid flat on a contrasting neutral sheet/surface |
| **Background Surface** | Unprinted garment fabric itself should occupy the outer `10%` frame border (avoid wooden tables, hands, or room backgrounds in frame) | Plain, unpatterned neutral backdrop (light beige/grey for dark dresses; dark navy/charcoal sheet for white dresses) — **avoid busy tiles/carpets** |
| **Fabric Preparation** | Smooth/flatten folds manually with light tension so shadows do not cross the printed motif | Smooth major pleats/drapes as flat as practical; record intentional folds if testing crease resilience |
| **Lighting** | Diffuse daylight (near window, indirect) or overhead white LED; **turn flash OFF** to avoid specular glare spots | Uniform ambient room/daylight without harsh directional window beams or body shadows |
| **Focus & Compression** | Tap-to-focus lock on the textile yarn weave & print edge; save original camera `JPG`/`PNG`/`WEBP` (`>= 1000 px`, min `512 px`; avoid compressed WhatsApp re-saves) | Original camera resolution `>= 1200 px`; ensure print motif region itself spans at least `250×250 px` |
| **Forbidden Edits** | No beauty filters, AI sharpening, portrait bokeh blur, color-boost filters, or screenshot crops of digital artwork | No background-blur portrait mode (causes artificial `Bleeding` halo false positives) |

---

## 3. Baseline Evaluation on Existing Workspace Images

### 3.1 Provenance Reality Check
- **Genuine mobile-camera photographs of real printed dresses currently in workspace:** **`0`**.
- Existing workspace assets comprise:
  - `6` demo images in `backend/uploads/samples/`: `5` programmatic Sharp SVG renders (`sample-clean.png`, `sample-bleeding.png`, `sample-fading.png`, `sample-pinholes.png`, `sample-uneven.png`) and `1` generated photorealistic macro render (`sample-cracking.png`, `800×600`, cracked floral print on dark jersey weave).
  - `3` UI layout images in `frontend/public/images/`: `auth-showcase.jpg` (multi-roll factory scene + white UI fade), `hero-banner.jpg` (draped 3D folded blue fabric + left dark vignette), and `sidebar-fabrics.jpg` (unprinted rolled cloths on dark studio backdrop).

### 3.2 Measured Results from Existing `detector.py` (Unmodified Thresholds)

| File | Origin Type | Visual Content | Primary Prediction | Severity | Signal% | Print ROI% | Secondary Defects Flagged | Assessment |
|---|---|---|---|---|---:|---:|---|---|
| `backend/uploads/samples/sample-clean.png` | SVG Render | Crisp cream petals on woven indigo | **No Defect** | `None` | `93.7` | `13.12%` | None | **Correct** |
| `backend/uploads/samples/sample-cracking.png` | Generated Macro | Cracked floral ink on navy jersey knit | **Cracking** | `Critical` | `94.8` | `46.80%` | `Uneven Coverage (52.0)`, `Pinholes (49.9)` | Primary **Correct**; secondary alerts triggered by raised petal-crack shadows & decorative center dots |
| `backend/uploads/samples/sample-bleeding.png` | SVG Render | Soft pink/blue ink halos on woven indigo | **Bleeding** | `High` | `89.8` | `13.51%` | None | **Correct** |
| `backend/uploads/samples/sample-fading.png` | SVG Render | Low-contrast washed-out slate print | **Fading** | `High` | `95.0` | `15.53%` | None | **Correct** |
| `backend/uploads/samples/sample-pinholes.png` | SVG Render | Circular voids in solid cream ink | **Pinholes** | `High` | `97.2` | `33.72%` | None | **Correct** |
| `backend/uploads/samples/sample-uneven.png` | SVG Render | Uneven radial ink density on indigo | **Uneven Coverage** | `High` | `87.8` | `13.74%` | None | **Correct** |
| `frontend/public/images/auth-showcase.jpg` | UI Scene Asset | White fade + machinery + 4 patterned fabric rolls | **Cracking** | `Critical` | `88.7` | `30.79%` | `Bleeding (80.3)`, `Uneven Coverage (51.6)` | **False Positive** (background white gradient broke border estimation; intricate fine floral lines bridged into crack shapes; background bokeh triggered `Bleeding`) |
| `frontend/public/images/hero-banner.jpg` | UI Banner Asset | Draped 3D folds, dark vignette, clean curved print stripes | **Bleeding** | `High` | `85.8` | `19.40%` | `Cracking (79.2)`, `Pinholes (67.6)` | **False Positive** (drape shading + blur + vignette mimicked halo bleed; 3D fold creases triggered `Cracking`; knit texture pores triggered `Pinholes`) |
| `frontend/public/images/sidebar-fabrics.jpg` | UI Backdrop Asset | 4 solid unprinted dyed cloth rolls on dark backdrop | **Cracking** | `Critical` | `90.1` | `22.18%` | `Bleeding (79.2)`, `Pinholes (54.5)` | **False Positive** (all cloth rolls segmented as `m_print` vs slate table; rolled fabric spiral shadows triggered `Cracking`; terry/knit texture triggered `Pinholes`) |

---

## 4. Category-by-Category & Environmental Failure Analysis

### 4.1 Environmental & Camera Interference Factors
1. **Background Interference (Full Dress Photos):** `_segment_printed_regions()` assumes the outer `10%` border strip is unprinted garment substrate. In full-dress mobile photos where floor/wall/bedsheet pixels occupy the frame edges, the **entire garment** becomes `m_print` (verified on `sidebar-fabrics.jpg` and `auth-showcase.jpg`), causing garment edges, hems, and seams to be misread as print boundaries or cracks.
2. **Lighting, Vignettes & Specular Flash:** Border plane subtraction (`_fit_border_illumination`) handles smooth planar tilts well, but radial flash hotspots, left-to-right vignette overlays (`hero-banner.jpg`), and specular ink sheen create steep non-linear luminance gradients inside `m_core`, inflating `Uneven Coverage`.
3. **3D Garment Folds & Creases:** Deep dress pleats create narrow dark shadow valleys (`3–8 px` wide) crossing printed ink (`hero-banner.jpg`). Because `L_norm` only fits a global linear plane, narrow fold shadows survive and score as **`Cracking`** (`79.2`).
4. **Camera Distance, Focus Blur & Bokeh:** Soft focus or portrait-mode blur spreads crisp motif edges across `5–14 px`, directly inflating chromatic `bleedHaloPct` and `radialRollOffRatio` (`hero-banner.jpg` `83.4`, `auth-showcase.jpg` `80.3`). Conversely, shooting from too far (`> 100 cm`) shrinks `0.2–2 mm` `Pinholes` below `3 px` at `512 px` scaling, risking **missed detections**.
5. **Clean Multi-Color & Intricate Decorative Patterns:**
   - Widely spaced crisp solid multi-color motifs pass cleanly (`test_1_clean_prints_light_dark_and_multicolor_pass_no_defect`).
   - **Delicate fine linework / dense lace-like floral prints** (`auth-showcase.jpg`) have narrow unprinted gaps (`2–5 px`) that get bridged by `MORPH_CLOSE(5×5)` + `RETR_CCOMP`, making clean decorative background gaps look like **`Cracking`**.
   - **Intentional polka-dot / flower-stamen micro-dots** (`sample-cracking.png` center dots) and **coarse terry/slub knit weave pores** (`sidebar-fabrics.jpg`) mimic **`Pinholes`**.

### 4.2 Five Defect Categories — Expected Mobile Risks

| Defect Category | False Positive Risks on Real Dress Photos | Missed Detection Risks on Real Dress Photos |
|---|---|---|
| **Cracking** | 3D dress fold shadows, narrow background gaps inside intricate floral prints (`auth-showcase.jpg`), zipper/stitch seams | Hairline micro-cracks narrower than `1.5 px` at full-dress distance; cracks near print outer boundaries eroded by `M_interior` |
| **Bleeding** | Out-of-focus edges / camera bokeh (`hero-banner.jpg`), soft gradients on tie-dye/watercolor prints, JPEG chroma subsampling (`4:2:0`) | Subtle dye haloing under low ambient saturation or on dark/black garments where chromatic contrast `a*, b*` is weak |
| **Fading** | Intentional muted pastel or greyscale prints photographed in dim indoor light without color reference | Localized spot fading or partial wash-out on prints surrounded by high-chroma neighboring graphics (`C*_p90` stays high) |
| **Pinholes** | Coarse fabric weave pores (`sidebar-fabrics.jpg`), dust/lint specs on garment surface, tiny intentional dotted artwork (`sample-cracking.png`) | Tiny pinholes `< 3 px` at `512` normalization when full-dress photo is captured too far away |
| **Uneven Coverage** | Curved 3D lighting falloff across folded dresses (`hero-banner.jpg`), intentional ombre/vintage distressed gradients, specular fabric sheen | Gradual uneven ink density confined strictly to narrow strokes (`< M_core` erosion width) |

---

## 5. Recommendations for Phase 7F *(Pending Approval — Not Yet Implemented)*

To avoid breaking existing performance while making PrintTrace AI reliable on user-supplied mobile dress photographs, the following targeted improvements are recommended once sample mobile photos are evaluated via `validate_real_photos.py`:

1. **Interactive / Optional ROI Crop (`printed_roi_box`) for Full-Dress Photos:** Allow the user (or an optional center-salient garment trim step) to isolate the printed motif region from room backgrounds before running `_segment_printed_regions()`, avoiding `sidebar-fabrics.jpg`-style whole-garment false segmentation.
2. **Focus Sharpness / Blur Guard Before Scoring `Bleeding`:** Compute edge sharpness inside `m_margin` / `m_print` (e.g., high-frequency gradient ratio); if the overall photo is motion-blurred or out of focus (`sharpness < floor`), cap `Bleeding` or flag **`Uncertain`** (`"Out-of-focus image may mimic ink bleeding"`).
3. **Chromatic vs. Shading Fold Discrimination (`Cracking` & `Uneven Coverage`):** In `Cracking`, verify whether dark linear troughs also shift `(a*, b*)` hue/chroma toward unprinted cloth rather than being pure `L*` fold shadows with unchanged ink hue! Similarly, dampen `Uneven Coverage` along smooth cylindrical `L*` fold gradients.
4. **Decorative Linework & Regular Polka-Dot Guards (`Cracking` / `Pinholes`):** Guard `Pinholes` against uniform-radius periodic grid dots (`std(area)/mean(area)` very low + regular spacing), and avoid `MORPH_CLOSE` bridging across multi-component narrow background channels (`< 5 px`).
5. **Higher-Resolution Inspection Tile (`768–1024 px`) for Close-Ups:** Preserve fine micro-cracks and `< 1 mm` pinholes instead of downscaling to `512 px` when high-res mobile photos (`3000+ px`) are uploaded.

---

**Next Step (Awaiting Your Approval):**  
Please provide a batch of real mobile-camera printed dress photographs (or approved public-licence test URLs/files) to evaluate through [validate_real_photos.py](file:///d:/PrintTrace%20Ai/ai-service/validate_real_photos.py), or approve specific Phase 7F detector refinements based on this baseline audit.
