# PrintTrace AI — Dataset Collection Guide & Workflow

This guide defines how to collect, photograph, annotate, validate, and audit **genuine textile-printing defect images** for the 6-class MobileNetV3 classifier under `ai-service/datasets/textile_defects/`.

---

## 1. End-to-End Image Collection Workflow

1. **Stage Raw Captures (`ai-service/datasets/raw/`)**
   - Keep untouched original camera/factory imports organized by batch date inside `ai-service/datasets/raw/` so originals are always preserved.
   - Recommended filename convention: `<batch_id>_<fabric>_<ink>_<seq>.jpg` (e.g. `PT1201_cotton_reactive_01.jpg`).
2. **Quality & Format Screening**
   - **Supported Formats:** `.jpg`, `.jpeg`, `.png`, `.webp` (RGB 3-channel images).
   - **Minimum Resolution:** `>= 224 × 224` px (recommended `640 × 480` to `1600 × 1200` px).
   - **Camera Framing:** Top-down perpendicular (`90°`) macro/close-up shot covering `5 cm × 5 cm` to `15 cm × 15 cm` of printed fabric.
   - **Lighting:** Diffuse daylight or inspection-booth LED (`5000K–6500K`). Reject blurry, blank, or overexposed flash-glare photos.
3. **Assign Genuine Ground-Truth Folder**
   - Place each verified photo into exactly one of the six folders:
     - `ai-service/datasets/textile_defects/cracking/`
     - `ai-service/datasets/textile_defects/bleeding/`
     - `ai-service/datasets/textile_defects/fading/`
     - `ai-service/datasets/textile_defects/pinholes/`
     - `ai-service/datasets/textile_defects/uneven_coverage/`
     - `ai-service/datasets/textile_defects/normal/`
   - **No Synthetic or Mismatched Labels:** Never generate synthetic defect images as real training samples, and never relabel weaving/loom flaws (`Broken Yarn`, `Needle Mark`, `Torn Hole`) as printing defects.
4. **Register Approved Source (`ai-service/datasets/sources.csv`)**
   - Copy `ai-service/datasets/sources_template.csv` to `ai-service/datasets/sources.csv` and register each capture source (`source_id`, `source_type`, `capture_location`, `licence_or_permission`, `camera_device`, `collector_name`, `collection_date`, `status`).
5. **Stage & Intake With Authenticity & Duplicate Safeguards**
   - Run `acquisition_intake.py` to validate genuine textile photo texture, block exact/near-duplicates across all 6 classes, and record `pending_review` metadata in `annotations.csv`:
     ```powershell
     .\.venv\Scripts\python.exe scripts/acquisition_intake.py --image datasets/raw/sample.jpg --defect-class cracking --fabric-type Cotton --printing-method Screen --ink-type "Reactive Ink" --batch-id PT-1201 --source-id SRC-01
     ```
6. **Manual Verification & Review (`review_annotations.py`)**
   - Inspect `pending_review` records and explicitly verify, relabel, or reject each image:
     ```powershell
     .\.venv\Scripts\python.exe scripts/review_annotations.py --list-pending
     .\.venv\Scripts\python.exe scripts/review_annotations.py --verify sample.jpg --reviewer "Bhavadharani"
     ```
7. **Run Readiness & Leakage-Safe Split Checks**
   ```powershell
   .\.venv\Scripts\python.exe scripts/dataset_readiness.py
   .\.venv\Scripts\python.exe scripts/validate_and_split.py
   ```
   - Training (`train_mobilenetv3.py`) stays blocked until `READINESS_REPORT.json` reports `"ready_for_training": true`.

---

## 2. Class-by-Class Visual Inclusion & Exclusion Criteria

| Target Class | Folder | What MUST Be Visible | What to EXCLUDE (Do Not Confuse) |
|---|---|---|---|
| **1. Cracking** | `cracking/` | Fractured, split, or flaking cured ink film showing jagged fissures exposing the underlying fabric weave (especially after stretch or curing). | Raw loom *weft cracks* or torn fabric threads (substrate weaving defects, not print cracking). |
| **2. Bleeding** | `bleeding/` | Dye or pigment wicking/migrating outward past the crisp printed edge into surrounding unprinted yarns, forming fuzzy halos or color fringes. | Random oil/grease/rust stains unrelated to printed ink edges. |
| **3. Fading** | `fading/` | Dull, washed-out, scorched, or low-saturation print coloration compared to the intended design shade (often caused by over-curing or wash-fastness loss). | Uniformly light pastel designs that were intentionally printed as light shades (include reference batch metadata). |
| **4. Pinholes** | `pinholes/` | Tiny circular un-inked voids/specks (`0.2 mm – 2 mm`) inside an otherwise solid printed ink layer (caused by air bubbles, lint, or mesh blockage). | Large physical fabric tears/holes punched through the textile (`FabriD` "Hole" class). |
| **5. Uneven Coverage** | `uneven_coverage/` | Patchy, streaky, or mottled ink density across a printed area where weave show-through or squeegee pressure variance creates light/dark bands. | Intentional distressed/vintage graphic artwork textures. |
| **6. Normal** | `normal/` | Clean, defect-free **printed** fabric showing crisp print edges, solid ink coverage, accurate color density, and zero cracks/pinholes/bleeding. | Unprinted plain solid fabric swatches (the model must distinguish good *prints* from defective *prints*, not unprinted vs printed). |

---

## 3. Target Volume & Splitting Policy

- **Minimum Production Target:** **150–300 raw unique images per class** (`900–1,800+` total) across multiple ink types (`Reactive`, `Plastisol`, `Water-Based`, `Discharge`, `Silicone`, `Pigment`) and fabric substrates (`Cotton`, `Polyester`, `Poly-Cotton Blend`, `Linen`).
- **Duplicate & Leakage Prevention:**
  - Never place augmented copies (rotations, flips, crops) inside raw class folders.
  - `validate_and_split.py` runs SHA-256 exact hash + perceptual `dHash` deduplication before generating `70% Train / 15% Validation / 15% Test` manifests grouped by `production_batch_id`.
