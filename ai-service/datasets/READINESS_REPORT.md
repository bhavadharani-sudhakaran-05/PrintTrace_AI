# PrintTrace AI — Dataset Readiness Report

- **Generated At (UTC):** `2026-12-17T18:09:35.698123+00:00`
- **Dataset Root:** `D:\PrintTrace Ai\ai-service\datasets\textile_defects`
- **Minimum Images Per Class Required:** `100`
- **Training Readiness Verdict:** **NOT READY FOR TRAINING**

## 1. Image Count Per Class

| Class | Valid Images | Status |
|---|---:|---|
| `cracking` | 0 | MISSING |
| `bleeding` | 0 | MISSING |
| `fading` | 0 | MISSING |
| `pinholes` | 0 | MISSING |
| `uneven_coverage` | 0 | MISSING |
| `normal` | 0 | MISSING |

- **Total Valid Images:** `0`
- **Missing Classes:** `['cracking', 'bleeding', 'fading', 'pinholes', 'uneven_coverage', 'normal']`

## 2. Invalid & Rejected Images

- **Rejected / Invalid Count:** `0`

## 3. Duplicate & Near-Duplicate Images

- **Exact Duplicates (SHA-256):** `0`
- **Near-Duplicates (dHash <= 4):** `0`

## 4. Annotation Completeness

- **annotations.csv Present:** `False`
- **Total CSV Rows:** `0`
- **Total Scanned Images:** `0`
- **Complete Verified Metadata Images:** `0` (`0.0%`)
- **Unannotated Images Count:** `0`
- **Incomplete Metadata Rows:** `0`
- **Orphan CSV Rows:** `0`

## 5. Blocking Reasons

- annotations.csv is missing (required for verified dataset completeness)
- Missing classes (0 valid images): ['cracking', 'bleeding', 'fading', 'pinholes', 'uneven_coverage', 'normal']
