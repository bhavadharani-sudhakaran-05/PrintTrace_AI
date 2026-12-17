# PrintTrace AI — Dataset Collection Guide

This guide defines how to collect, photograph, and label **genuine textile-printing defect images** for the 6-class MobileNetV3 classifier under `ai-service/datasets/textile_defects/`.

---

## 1. General Photography & Quality Standards

- **Supported Formats:** `.jpg`, `.jpeg`, `.png`, `.webp` (RGB 3-channel color images; grayscale, CMYK, or corrupted files are rejected by validation).
- **Minimum Resolution:** `>= 224 × 224` px (recommended `640 × 480` to `1600 × 1200` px).
- **Camera Framing:** Top-down perpendicular (`90°`) macro/close-up shot covering `5 cm × 5 cm` to `15 cm × 15 cm` of the printed fabric surface. Keep printed weave fibers in sharp focus.
- **Lighting:** Consistent diffuse daylight or inspection-booth LED (`5000K–6500K`). Avoid harsh flash glare or heavy motion blur.
- **No Synthetic / Duplicate Leakage:**
  - Never place augmented copies (rotations, flips, brightness edits) into the raw class folders.
  - Record `production_batch_id` for every photo so multiple photos from the same garment/batch stay in the same train, validation, or test split.
- **Target Volume:** Minimum **150–300 raw unique images per class** (`900–1,800+` total) across multiple ink types (`Reactive`, `Plastisol`, `Water-Based`, `Discharge`, `Silicone`, `Pigment`) and fabric substrates (`Cotton`, `Polyester`, `Poly-Cotton Blend`, `Linen`).

---

## 2. Class-by-Class Visual Inclusion & Exclusion Criteria

| Target Class | Folder | What MUST Be Visible | What to EXCLUDE (Do Not Confuse) |
|---|---|---|---|
| **1. Cracking** | `cracking/` | Fractured, split, or flaking cured ink film showing jagged fissures exposing the underlying fabric weave (especially after stretch or curing). | Raw loom *weft cracks* or torn fabric threads (those are substrate weaving defects, not print cracking). |
| **2. Bleeding** | `bleeding/` | Dye or pigment wicking/migrating outward past the crisp printed edge into surrounding unprinted yarns, forming fuzzy halos or color fringes. | Random oil/grease/rust stains unrelated to printed ink edges. |
| **3. Fading** | `fading/` | Dull, washed-out, scorched, or low-saturation print coloration compared to the intended design shade (often caused by over-curing or wash-fastness loss). | Uniformly light pastel designs that were intentionally printed as light shades (include reference batch metadata). |
| **4. Pinholes** | `pinholes/` | Tiny circular un-inked voids/specks (`0.2 mm – 2 mm`) inside an otherwise solid printed ink layer (caused by air bubbles, lint, or mesh blockage). | Large physical fabric tears/holes punched through the textile (`FabriD` "Hole" class). |
| **5. Uneven Coverage** | `uneven_coverage/` | Patchy, streaky, or mottled ink density across a printed area where weave show-through or squeegee pressure variance creates light/dark bands. | Intentional distressed/vintage graphic artwork textures. |
| **6. Normal** | `normal/` | Clean, defect-free **printed** fabric showing crisp print edges, solid ink coverage, accurate color density, and zero cracks/pinholes/bleeding. | Unprinted plain solid fabric swatches (the model must distinguish good *prints* from defective *prints*, not unprinted vs printed). |

---

## 3. Metadata & Annotation Workflow

1. Place raw verified images into the matching folder under `ai-service/datasets/textile_defects/<class>/`.
2. Copy `ai-service/datasets/annotations_template.csv` to `ai-service/datasets/annotations.csv` and fill one row per image.
3. Allowed `defect_class` values: `cracking`, `bleeding`, `fading`, `pinholes`, `uneven_coverage`, `normal`.
4. Allowed `annotation_status` values: `verified`, `pending_review`, `rejected` (only `verified` rows are included in splits when `annotations.csv` is used).
5. Run dataset validation & leakage-safe splitting before training:
   ```powershell
   .\.venv\Scripts\python.exe scripts/validate_and_split.py
   ```
