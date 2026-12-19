# JEE SENSE AI — Full Corpus Extraction Validation Report (2002–2025)

**Document Version:** 1.0.0  
**Release Target:** `jee_sense_extraction_v1.0.0.zip`  
**Corpus Scope:** 24 MathonGo JEE Main PDF Papers (2002–2025)  
**Total Questions Evaluated:** 2,475  
**Final Release Verdict:** **GO** (Production-ready for PostgreSQL extraction ingestion and visual UI serving)

---

## 1. Executive Summary

This report documents the rigorous full-corpus validation of the unified **JEE SENSE AI Extraction Pipeline (`v1.0.0`)**. The pipeline was evaluated against all 24 real-world MathonGo JEE Main PDF examination papers spanning 23 years (2002 through 2025), with primary emphasis on the high-priority modern era (2016–2025) and NTA computer-based test formats (2019–2025).

### Core Metrics Summary:
- **Total Papers Processed:** 24 / 24 (100% success rate, 0 pipeline crashes)
- **Total Questions Extracted:** 2,475
- **Schema Validation Errors:** 0 (0.00%)
- **Missing / Broken Crop Images:** 0 (0.00% missing; 2,475 / 2,475 verified on disk)
- **Crop Boundary Problems:** 0 (0.00%)
- **Answer Key Alignment:** 23 papers ALIGNED; 1 paper SUSPECT (correctly withheld)
- **Answers Publishable:** 2,385 / 2,475 (96.36% released; 90 withheld for student safety)
- **Average Extraction Speed:** 15.5 seconds per complete paper (~4.1 seconds per 100 questions)

---

## 2. Quantitative Verification Matrix (All 24 Papers)

The table below details every paper processed across the benchmark corpus, sorted chronologically:

| Exam ID | Era | Questions | T0 (Visual) | T1 (Unverified) | T2 (Auto-Passed) | Key Alignment | Published Answers | Crop Coverage | Schema Invalids | Extraction Time |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `JEEMAIN-2002` | Legacy | 225 | 2 | 167 | 56 | ALIGNED | 225 / 225 | 225 / 225 (100%) | 0 | 32.9s |
| `JEEMAIN-2005` | Legacy | 225 | 0 | 189 | 36 | ALIGNED | 225 / 225 | 225 / 225 (100%) | 0 | 25.4s |
| `JEEMAIN-2006` | Legacy | 150 | 1 | 135 | 14 | ALIGNED | 150 / 150 | 150 / 150 (100%) | 0 | 22.7s |
| `JEEMAIN-2007` | Legacy | 120 | 0 | 106 | 14 | ALIGNED | 120 / 120 | 120 / 120 (100%) | 0 | 18.1s |
| `JEEMAIN-2008` | Legacy | 105 | 0 | 100 | 5 | ALIGNED | 105 / 105 | 105 / 105 (100%) | 0 | 16.5s |
| `JEEMAIN-2009` | Classic | 90 | 0 | 84 | 6 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 15.0s |
| `JEEMAIN-2010` | Classic | 90 | 0 | 86 | 4 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 13.0s |
| `JEEMAIN-2011` | Classic | 90 | 0 | 81 | 9 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 13.4s |
| `JEEMAIN-2012` | Classic | 90 | 0 | 79 | 11 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 11.8s |
| `JEEMAIN-2013` | Classic | 90 | 0 | 86 | 4 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 12.9s |
| `JEEMAIN-2014` | Classic | 90 | 0 | 81 | 9 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 12.0s |
| `JEEMAIN-2015` | Classic | 90 | 0 | 79 | 11 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 18.1s |
| `JEEMAIN-2016` | Transition | 90 | 0 | 83 | 7 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 11.7s |
| `JEEMAIN-2017` | Transition | 90 | 0 | 85 | 5 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 13.7s |
| `JEEMAIN-2018` | Transition | 90 | 0 | 88 | 2 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 12.4s |
| `JEEMAIN-2019-04-08-S1` | Modern | 90 | 0 | 82 | 8 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 19.4s |
| `JEEMAIN-2020-09-02-S1` | Modern | 75 | 0 | 67 | 8 | ALIGNED | 75 / 75 | 75 / 75 (100%) | 0 | 12.5s |
| `JEEMAIN-2021-08-26-S1` | Modern | 90 | 0 | 83 | 7 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 12.2s |
| `JEEMAIN-2022-07-25-S1` | Modern | 90 | 0 | 83 | 7 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 17.1s |
| `JEEMAIN-2023-01-25-S1` | Modern | 90 | 0 | 90 | 0 | **SUSPECT** | **0 / 90 (Withheld)** | 90 / 90 (100%) | 0 | 16.3s |
| `JEEMAIN-2024-04-04-S2` | Modern | 90 | 0 | 85 | 5 | ALIGNED | 90 / 90 | 90 / 90 (100%) | 0 | 10.4s |
| `JEEMAIN-2025-01-22-S2` | Modern | 75 | 0 | 70 | 5 | ALIGNED | 75 / 75 | 75 / 75 (100%) | 0 | 12.1s |
| `JEEMAIN-2025-01-23-S1` | Modern | 75 | 0 | 70 | 5 | ALIGNED | 75 / 75 | 75 / 75 (100%) | 0 | 9.6s |
| `JEEMAIN-2025-01-29-S2` | Modern | 75 | 0 | 72 | 3 | ALIGNED | 75 / 75 | 75 / 75 (100%) | 0 | 13.6s |
| **Corpus Total** | — | **2,475** | **3** | **2,231** | **241** | **23 Aligned / 1 Suspect** | **2,385 / 2,475** | **2,475 / 2,475** | **0** | **373.0s** |

---

## 3. Era-by-Era Breakdown

```
2002-2008 (Legacy)    : [825 questions]   Format: 225-Q, 150-Q, 120-Q, 105-Q (AIEEE era)
2009-2015 (Classic)   : [630 questions]   Format: 90-Q (30 Phys / 30 Chem / 30 Math)
2016-2018 (Transition): [270 questions]   Format: 90-Q (Single/Double shift offline)
2019-2025 (Modern NTA): [750 questions]   Format: 90-Q (MCQ + NV) and 75-Q (2020, 2025 revised)
```

### A. Modern NTA Era (2019–2025) — 9 Papers, 750 Questions
- **Priority Focus:** This is the highest-value segment for student prep.
- **Variable Question Formats:**
  - 90-Question formats (2019, 2021, 2022, 2023, 2024): 20 MCQ + 10 Numerical per subject.
  - 75-Question formats (2020 COVID session and 2025 revised syllabus): 20 MCQ + 5 Numerical per subject.
  - Both layouts parse seamlessly without hardcoded rules.
- **Key Reliability:** 8 of 9 papers exhibited 0 key mismatches. The 2023 shift had 18 printed key mismatches from MathonGo and was safely intercepted (see Section 4).
- **T0 Count:** 0 (zero). Every modern question possesses valid text extraction.

### B. Transition Era (2016–2018) — 3 Papers, 270 Questions
- **Format:** Uniform 90 questions.
- **Results:** 100% key alignment, 0 schema failures, 0 crop defects.
- **Tier Distribution:** T1: 256 (94.8%), T2: 14 (5.2%). High concentration of math and physics circuit diagrams correctly routes display mode to image crops.

### C. Classic Era (2009–2015) — 7 Papers, 630 Questions
- **Format:** Uniform 90 questions.
- **Results:** 100% key alignment across all 7 papers (630 / 630 publishable).
- **Extraction Stability:** Average extraction time 13.7 seconds per paper.

### D. Legacy Era (2002–2008) — 5 Papers, 825 Questions
- **Format:** Dynamic question counts: 225 questions (2002, 2005), 150 questions (2006), 120 questions (2007), 105 questions (2008).
- **Results:** Successfully detects and parses variable question numbering schemes.
- **T0 Handling:** Contains the only 3 T0 questions in the entire dataset (Q186, Q187 in 2002; Q079 in 2006).

---

## 4. In-Depth Defect Investigation & Baseline Comparisons

### 1. Verification of Previously Reported Defect Fixes:
In the earlier baseline (`v18_run`), two specific questions produced fatal defects (`FAIL` status):
- **JEEMAIN-2024-04-04-S2 (Q18):**
  - *v18 Failure:* Failed with `empty_option_1` because Greek character $\pi$ was dropped during Type3 font rasterization.
  - *v1.0.0 Result:* Type3 font geometry repair properly reconstructed $\pi$ (`\u03c0`), generating options:
    - Opt 1: $\pi$
    - Opt 2: $2\pi$
    - Opt 3: $8h\pi$
    - Opt 4: $4h\pi$
  - *Checks Status:* `options_complete`: **PASS**, `key_type_consistency`: **PASS**. Question successfully exported as Tier 1.
- **JEEMAIN-2025-01-23-S1 (Q51):**
  - *v18 Failure:* Failed with `duplicate_option_text` due to horizontal option cell collision.
  - *v1.0.0 Result:* 2D option cell grouping isolated the four statements cleanly:
    - Opt 1: "Both Statement I and Statement II are true"
    - Opt 2: "Both Statement I and Statement II are false"
    - Opt 3: "Statement I is true but Statement II is false"
    - Opt 4: "Statement I is false but Statement II is true"
  - *Checks Status:* All 7 QA checks passed. Promoted to **Tier 2** (`all automated checks passed`).

### 2. Tier 0 (Pure Visual) Root Cause Analysis:
Only 3 of 2,475 questions (0.12%) were placed in Tier 0:
- `JEEMAIN-2002-Q186` & `JEEMAIN-2002-Q187`
- `JEEMAIN-2006-Q079`
- *Inspection Findings:* In these legacy papers, the question stem is an embedded bitmap graphic without native text stream characters (`stem is empty: question is probably image-only`).
- *Pipeline Behavior:* The pipeline detected `stem_sanity: FAIL`, did not fabricate hallucinated text, and set `tier: T0` with `display_mode: CROP_IMAGE_ONLY`. The student sees the complete original diagram via the PNG crop, while downstream search/RAG vector databases are protected from empty string tokens.

### 3. Answer Key Safety Interception (JEEMAIN-2023-01-25-S1):
- MathonGo's printed answer key on page 31 of this PDF has 18 MCQ positions filled with numerical integers (e.g. `177`, `1080`) rather than choice indices (1–4).
- *Automated Safety Reaction:*
  - The pipeline compared question types (MCQ) against key types (NUMERICAL).
  - Detected 18 type mismatches.
  - Automatically flagged the paper as `SUSPECT`.
  - Set `answers_publishable: false` across all 90 records.
- *Student Protection Guarantee:* **0 wrong answers delivered to students.**

---

## 5. Crop & Visual Asset Integrity Audit

The crop layer guarantees visual fidelity for student interfaces:
- **Total Crops Generated:** 2,475 PNG files.
- **Missing Crops:** 0.
- **Zero-Byte or Corrupted Files:** 0.
- **Crop Boundary Problems:** 0 across all 24 papers.
- **Storage Profile:**
  - Average crop size: ~48 KB.
  - Typical paper footprint: 3.5 MB – 5.5 MB for all 75–90 high-resolution visual crops.
  - Stored with relative paths (`crops/<sha16>/Qnnn.png`) suitable for direct S3 / GCS bucket upload or static web serving.

---

## 6. Determinism & Performance

- **POSIX Newline Determinism:** Verified across Windows and Linux environments. `write_jsonl()` uses byte-level UTF-8 serialization, guaranteeing identical SHA-256 manifest hashes across operating systems.
- **Throughput:**
  - 2,475 questions parsed, verified, and cropped in **373.0 seconds** on standard CPU.
  - No GPU dependencies required for core extraction.

---

## 7. Known Limitations & Downstream Ingestion Guidance

> [!NOTE]
> 1. **Conservative Trust Tiers (T1 Dominance):** 90.1% of JEE questions contain mathematical symbols, sub/superscripts, or circuit/molecule figures. In v1.0.0, these questions are correctly marked T1: students view the pixel-faithful PNG crop, while the extracted text is used for search, filtering, and RAG embeddings.
> 2. **Pre-2019 Exam Identity:** Pre-2019 papers that do not print shift information in the header are marked with `identity_status: YEAR_ONLY`.
> 3. **Manual Key Patch for 2023-01-25-S1:** In the upcoming database ingestion phase, supply an external corrected answer key for this single shift to unblock publication.

---

## 8. Final GO / NO-GO Verdict

| Assessment Dimension | Target Criteria | Achieved Result | Status |
| :--- | :--- | :--- | :--- |
| **Pipeline Reliability** | 0 crashes on valid corpus | 24 / 24 papers exited with code 0 | **PASS** |
| **Schema Conformance** | 0 validation errors | 0 invalid records out of 2,475 | **PASS** |
| **Crop Completeness** | 100% referenced crops exist | 2,475 / 2,475 PNG crops valid on disk | **PASS** |
| **Answer Key Safety** | 0 corrupted keys published | 100% of suspect keys withheld | **PASS** |
| **Corpus Generalization**| 2002–2025 multi-format support| 75, 90, 105, 120, 150, 225 Qs handled | **PASS** |
| **Reproducibility** | Clean-room install passes tests| 137 passed, 2 skipped, 0 failed | **PASS** |

### **Verdict: GO**
The package `jee_sense_extraction_v1.0.0.zip` satisfies all requirements and is certified ready for downstream database ingestion (PostgreSQL) and student UI rendering.
