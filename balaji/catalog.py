"""
Test catalog for Sri Balaji X-Ray, E.C.G. & Clinical Laboratory.

Sources:
  * the lab's own printed report forms (Haematology, Bio Chemistry, Serology, Urine/Faeces)
    including the hand-written female ranges;
  * the Agappe Mispa i180/i200 CLIA kit inserts (thyroid, fertility hormones, tumour markers,
    vitamins);
  * values that were missing on the forms were filled from standard published adult ranges
    (marked "VERIFY" below) - the lab should confirm or edit them in Tests -> Edit.

Everything here is only the starting data; all of it can be edited inside the application.

Parameter tuple (see P()):
    name, unit, low, high, low_female, high_female, ref_text, normal_value, options, adult_only
      - low/high          numeric limits used for H / L flags (None = no limit that side)
      - low_f/high_f      female limits (None = same as above)
      - ref_text          extra text printed in the Normal column
      - normal_value      for qualitative results: anything else is flagged
      - options           suggestions offered while typing, separated by |
      - adult_only        flags only for patients aged 18+ (children use the kit table)

A test's "note" is printed under its results. Lines containing " | " form a small table
(first line = header); other lines print as a bold caption; a blank line starts a new table.
"""

CATALOG_VERSION = "3"

SECTION_ORDER = ["Haematology", "Biochemistry", "Serology", "Thyroid", "Fertility Hormones",
                 "Tumour Markers", "Vitamins", "Clinical Pathology"]


def P(name, unit="", low=None, high=None, low_f=None, high_f=None,
      text="", normal="", options="", adult_only=False):
    return (name, unit, low, high, low_f, high_f, text, normal, options, 1 if adult_only else 0)


NEG = "Negative|Positive"
NONREACT = "Non-Reactive|Reactive"
NIL = "Nil|Trace|+|++|+++|++++"
TITRES = "Not agglutinated|1:20|1:40|1:80|1:160|1:320|1:640"


# --------------------------------------------------------------------------- kit reference tables
def _age_table(caption, unit, rows):
    lines = [caption, f"Group | Age | Reference range ({unit})"]
    lines += [f"{g} | {a} | {r}" for g, a, r in rows]
    return "\n".join(lines)


_AGES = [("Infants", "1-3 Days"), ("", "4-30 Days"), ("", "1-3 Months"), ("", "4-12 Months"),
         ("Child", "1-6 Years"), ("", "7-17 Years"),
         ("Pregnant", "0-12 Weeks"), ("", "12-25 Weeks"), ("", "25-40 Weeks"), ("Adults", "")]


def _thyroid(caption, unit, values):
    return _age_table(caption, unit, [(g, a, v) for (g, a), v in zip(_AGES, values)])


T3_TABLE = _thyroid("Total T3 - reference ranges (kit insert)", "nmol/L",
                    ["0.44-3.54", "0.44-3.55", "0.72-3.41", "0.84-3.56", "1.22-3.39", "1.11-3.09",
                     "1.14-2.82", "1.40-3.45", "1.40-3.50", "0.85-2.68"])
T4_TABLE = _thyroid("Total T4 - reference ranges (kit insert)", "nmol/L",
                    ["58.00-240.00", "60.00-220.00", "63.00-215.00", "68.00-205.00", "70.00-195.00",
                     "70.00-185.00", "80.0-193.6", "85.0-205", "88.3-210", "60.72-170"])
TSH_TABLE = _thyroid("TSH - reference ranges (kit insert)", "µIU/mL",
                     ["1.40-28.00", "0.80-13.00", "0.70-11.00", "0.70-8.50", "0.80-6.10", "0.50-5.00",
                      "0.056-4.58", "0.28-4.20", "0.34-4.50", "0.3-4.3"])
FT3_TABLE = _thyroid("Free T3 - reference ranges (kit insert)", "pmol/L",
                     ["1.83-10.39", "2.00-10.00", "2.90-9.60", "3.52-9.21", "3.94-8.70", "3.90-8.20",
                      "3.90-6.54", "3.30-6.02", "3.18-5.77", "3.3-7.3"])
FT4_TABLE = _thyroid("Free T4 - reference ranges (kit insert)", "pmol/L",
                     ["11.07-33.75", "11.46-31.03", "11.50-29.82", "11.84-27.97", "12.36-24.99",
                      "12.49-23.80", "12.60-23.50", "10.22-19.78", "9.40-17.92", "12.06-23"])

def _profile(caption, heads, value_lists):
    lines = [caption, "Group | Age | " + " | ".join(heads)]
    for i, (g, a) in enumerate(_AGES):
        lines.append(f"{g} | {a} | " + " | ".join(v[i] for v in value_lists))
    return "\n".join(lines)


_T3V = ["0.44-3.54", "0.44-3.55", "0.72-3.41", "0.84-3.56", "1.22-3.39", "1.11-3.09", "1.14-2.82", "1.40-3.45",
        "1.40-3.50", "0.85-2.68"]
_T4V = ["58.00-240.00", "60.00-220.00", "63.00-215.00", "68.00-205.00", "70.00-195.00", "70.00-185.00",
        "80.0-193.6", "85.0-205", "88.3-210", "60.72-170"]
_TSHV = ["1.40-28.00", "0.80-13.00", "0.70-11.00", "0.70-8.50", "0.80-6.10", "0.50-5.00", "0.056-4.58",
         "0.28-4.20", "0.34-4.50", "0.3-4.3"]
_FT3V = ["1.83-10.39", "2.00-10.00", "2.90-9.60", "3.52-9.21", "3.94-8.70", "3.90-8.20", "3.90-6.54", "3.30-6.02",
         "3.18-5.77", "3.3-7.3"]
_FT4V = ["11.07-33.75", "11.46-31.03", "11.50-29.82", "11.84-27.97", "12.36-24.99", "12.49-23.80", "12.60-23.50",
         "10.22-19.78", "9.40-17.92", "12.06-23"]
TFT_TABLE = _profile("Thyroid profile - reference ranges (kit insert)",
                     ["T3 (nmol/L)", "T4 (nmol/L)", "TSH (µIU/mL)"], [_T3V, _T4V, _TSHV])
FTFT_TABLE = _profile("Free thyroid profile - reference ranges (kit insert)",
                      ["FT3 (pmol/L)", "FT4 (pmol/L)", "TSH (µIU/mL)"], [_FT3V, _FT4V, _TSHV])

PRL_TABLE = """Prolactin - reference ranges (kit insert)
Gender | Age | Expected value (ng/mL)
Male | 5-9 Years | Upto 10.80
Male | 10-14 Years | Upto 6.60
Male | 15-17 Years | 4.08-11.90
Male | Adult | 3.63-16.86
Female | 5-8 Years | 5.63-10.90
Female | 9-13 Years | 4.10-16.03
Female | 14-17 Years | 5.00-17.73
Female | Adult | 4.75-23.10
Female | Pregnant | 15.83-183.24
Female | Postmenopausal (>50 Years) | 3.17-17.51"""

FSH_TABLE = """FSH - reference ranges, adults (kit insert, 5th-95th percentile)
Subject | Physiological cycle | Range (mIU/mL)
Male | - | 1.40-11.86
Female | Follicular phase | 3.31-11.94
Female | Ovulation phase | 4.40-20.73
Female | Luteal phase | 1.52-7.33
Female | Post menopause | 24.41-129.67

FSH - children
Age | Male (mIU/mL) | Female (mIU/mL)
5-9 Years | 0.2-5.63 | 0.7-6.66
10-13 Years | 0.5-6.40 | 0.8-11.45
14-17 Years | 0.8-12.77 | 0.6-13.73"""

LH_TABLE = """LH - reference ranges, adults (kit insert, 5th-95th percentile)
Subject | Physiological cycle | Range (IU/L)
Male | - | 1.66-8.81
Female | Follicular phase | 2.27-13.52
Female | Ovulation phase | 13.01-96.02
Female | Luteal phase | 0.98-11.65
Female | Post menopause | 7.23-58.51

LH - children
Age | Female (IU/L) | Male (IU/L)
3-7 Years | Upto 0.30 | Upto 0.30
8-9 Years | Upto 0.80 | Upto 0.50
10-11 Years | Upto 4.53 | Upto 2.95
12-14 Years | Upto 11.17 | 0.20-4.16
15-17 Years | 1.0-15.93 | 0.30-4.50"""

AMH_TABLE = """AMH - reference ranges (kit insert, 2.5th-97.5th percentile)
Gender | Age | Range (ng/mL)
Male | > 20 Years | 0.78-21.28
Female | 20-25 Years | 0.43-15.30
Female | 26-30 Years | 0.45-9.99
Female | 31-35 Years | 0.07-7.37
Female | 36-40 Years | 0.12-7.52
Female | 41-45 Years | 0.04-5.61
Female | 46-50 Years | 0.04-2.43
Female | PCOS | 2.04-19.17"""

BHCG_TABLE = """Beta HCG - reference ranges (kit insert)
Weeks of gestation | 95% interval (IU/L)
Non-pregnant | < 1 - 3.1
3-4 Weeks | 3.1-650
5-6 Weeks | 250-40000
6-10 Weeks | 5391-189226
11-15 Weeks | 22397-187824
16-22 Weeks | 10032-76108
23-40 Weeks | 1162-73999
Healthy non-pregnant individuals: < 5.0 IU/L. 5.0 - 25.0 IU/L may indicate early pregnancy."""

VITD_TABLE = """Vitamin D status (kit insert)
Status | 25-OH Vitamin D (ng/mL)
Severe Deficient | < 10
Deficient | < 20
Insufficient | 20-30
Sufficient | > 30"""

LIPID_TABLE = """Lipid risk levels
Level | Total Cholesterol (mg/dl) | HDL Cholesterol (mg/dl) | LDL Cholesterol (mg/dl) | Triglycerides (mg/dl)
Desirable | < 200 | > 35 | < 130 | < 160
Normal Risk | 200-220 | 20-35 | 130-160 | 160-350
High Risk | > 220 | < 20 | > 160 | > 350"""

MANTOUX_NOTE = ("Read 48-72 hours after the test. Induration < 5 mm: Negative;  5-9 mm: Doubtful;  "
                "10 mm or more: Positive (5 mm is significant in high-risk patients).")
WIDAL_NOTE = ("A titre of 1:80 or more for 'O' and 1:160 or more for 'H' is generally considered significant. "
              "A rising titre in a repeat sample after 7-10 days is more reliable.")

# --------------------------------------------------------------------------- tests
# (code, name, section, sample, price, fasting, [parameters], note)
TESTS = [
    # ===================================================== HAEMATOLOGY
    ("CBC", "Complete Blood Count (CBC)", "Haematology", "EDTA Whole Blood", 500, 0, [
        P("Total W.B.C. Count", "cells/cu mm", 4000, 11000),                       # VERIFY
        P("Neutrophils", "%", 40, 75),
        P("Lymphocytes", "%", 20, 45),
        P("Eosinophils", "%", 1, 6),
        P("Monocytes", "%", 2, 8),
        P("Basophils", "%", 0, 1),
        P("Total R.B.C. Count", "million/cu mm", 4.5, 5.5, 3.8, 4.8),              # VERIFY
        P("Haemoglobin", "gms%", 13.0, 17.0, 12.0, 15.0),                           # VERIFY
        P("P.C.V.", "%", 42, 52, 36, 48),
        P("M.C.V.", "fl", 82, 93),
        P("M.C.H.", "pg", 27, 32),
        P("M.C.H.C.", "g/dl", 31, 35),
        P("Platelet Count", "/cu mm", 150000, 450000),                              # VERIFY
    ], ""),
    ("HB", "Haemoglobin", "Haematology", "EDTA Whole Blood", 150, 0, [
        P("Haemoglobin", "gms%", 13.0, 17.0, 12.0, 15.0),
    ], ""),
    ("TCDC", "Total & Differential Count (TC, DC)", "Haematology", "EDTA Whole Blood", 150, 0, [
        P("Total W.B.C. Count", "cells/cu mm", 4000, 11000),
        P("Neutrophils", "%", 40, 75),
        P("Lymphocytes", "%", 20, 45),
        P("Eosinophils", "%", 1, 6),
        P("Monocytes", "%", 2, 8),
        P("Basophils", "%", 0, 1),
    ], ""),
    ("RBC", "Total R.B.C. Count", "Haematology", "EDTA Whole Blood", 100, 0, [
        P("Total R.B.C. Count", "million/cu mm", 4.5, 5.5, 3.8, 4.8),
    ], ""),
    ("PLT", "Platelet Count", "Haematology", "EDTA Whole Blood", 150, 0, [
        P("Platelet Count", "/cu mm", 150000, 450000),
    ], ""),
    ("PCV", "P.C.V. & Red Cell Indices", "Haematology", "EDTA Whole Blood", 150, 0, [
        P("P.C.V.", "%", 42, 52, 36, 48),
        P("M.C.V.", "fl", 82, 93),
        P("M.C.H.", "pg", 27, 32),
        P("M.C.H.C.", "g/dl", 31, 35),
    ], ""),
    ("ESR", "E.S.R. (Westergren)", "Haematology", "EDTA Whole Blood", 60, 0, [
        P("E.S.R. - 30 mts", "mm"),                                                 # no standard range
        P("E.S.R. - 60 mts", "mm", 0, 15, 0, 20),                                   # VERIFY
    ], ""),
    ("AEC", "Absolute Eosinophil Count", "Haematology", "EDTA Whole Blood", 250, 0, [
        P("Absolute Eosinophil Count", "/cu mm", None, 500),                        # VERIFY
    ], ""),
    ("BGRP", "Blood Group & Rh Type", "Haematology", "EDTA Whole Blood", 50, 0, [
        P("Blood Group", options="A|B|AB|O"),
        P("Rh. Type", options="Positive|Negative"),
    ], ""),
    ("BTCT", "Bleeding Time & Clotting Time", "Haematology", "Capillary Blood", 100, 0, [
        P("Bleeding Time", "mts / sec", text="1 - 5 mts"),                          # VERIFY (Duke)
        P("Clotting Time", "mts / sec", text="2 - 8 mts"),                          # VERIFY (capillary)
    ], ""),
    ("PT", "Prothrombin Time (PT)", "Haematology", "Citrated Plasma", 350, 0, [
        P("Prothrombin Time - Test", "sec", 11, 13.5),                              # VERIFY
        P("Prothrombin Time - Control", "sec"),
        P("INR", "", 0.8, 1.2),
    ], ""),
    ("MP", "Malarial Parasites", "Haematology", "EDTA Whole Blood", 300, 0, [
        P("Malarial Parasites", normal="Not seen", options="Not seen|P. vivax seen|P. falciparum seen"),
    ], ""),
    ("MF", "Micro Filaria", "Haematology", "Night Blood Smear", 100, 0, [
        P("Micro Filaria", normal="Not seen", options="Not seen|Seen"),
    ], ""),
    ("GRAM", "Gram's Stain", "Haematology", "Smear", 150, 0, [
        P("Gram's Stain"),
    ], ""),
    ("AFB", "A.F.B. Stain", "Haematology", "Sputum", 150, 0, [
        P("A.F.B. Stain", normal="No AFB seen", options="No AFB seen|AFB seen (scanty)|AFB seen (1+)|AFB seen (2+)|AFB seen (3+)"),
    ], ""),
    ("COOMBS", "Coomb's Test (Direct / Indirect)", "Haematology", "Serum / EDTA", 400, 0, [
        P("Coomb's Test - Direct", normal="Negative", options=NEG),
        P("Coomb's Test - Indirect", normal="Negative", options=NEG),
    ], ""),
    ("BPIC", "Blood Picture (Peripheral Smear) - by Pathologist", "Haematology", "EDTA Whole Blood", 600, 0, [
        P("R.B.C."), P("W.B.C."), P("Platelets"), P("Impression"),
    ], ""),
    ("MANTOUX", "Mantoux Test", "Haematology", "Intradermal", 100, 0, [
        P("Test Given On"),
        P("Result Read On"),
        P("Induration", "mm"),
    ], MANTOUX_NOTE),

    # ===================================================== BIOCHEMISTRY
    ("FBS", "Blood Sugar - Fasting", "Biochemistry", "Fluoride Plasma", 50, 1, [
        P("Blood Sugar - Fasting", "mgm%", 60, 110),
    ], ""),
    ("RBS", "Blood Sugar - Random", "Biochemistry", "Fluoride Plasma", 50, 0, [
        P("Blood Sugar - Random", "mgm%", 80, 140),
    ], ""),
    ("PPBS", "Blood Sugar - Post Prandial", "Biochemistry", "Fluoride Plasma", 50, 0, [
        P("Blood Sugar - Post Prandial", "mgm%", 80, 160),
    ], ""),
    ("HBA1C", "HbA1c", "Biochemistry", "EDTA Whole Blood", 600, 0, [
        P("HbA1c", "%", 4.5, 6.3),
    ], ""),
    ("UREA", "Blood Urea", "Biochemistry", "Serum", 200, 0, [
        P("Blood Urea", "mgm%", 10, 45),
    ], ""),
    ("CREAT", "Serum Creatinine", "Biochemistry", "Serum", 200, 0, [
        P("Serum Creatinine", "mgm%", 0.7, 1.1),
    ], ""),
    ("URIC", "Serum Uric Acid", "Biochemistry", "Serum", 250, 0, [
        P("Serum Uric Acid", "mgm%", 3.5, 7.2, 2.6, 6.0),
    ], ""),
    ("CA", "Serum Calcium", "Biochemistry", "Serum", 350, 0, [
        P("Serum Calcium", "mg/dl", 8.8, 10.2),
    ], ""),
    ("LIPID", "Lipid Profile", "Biochemistry", "Serum", 700, 1, [
        P("Serum Cholesterol", "mgm%", None, 200),
        P("Serum HDL Cholesterol", "mgm%", 35, None),
        P("Serum LDL Cholesterol", "mgm%", None, 130),
        P("V.L.D.L.", "mgm%", None, 40),
        P("Serum Triglycerides", "mgm%", None, 160),
    ], LIPID_TABLE),
    ("CHOL", "Serum Cholesterol", "Biochemistry", "Serum", 250, 1, [
        P("Serum Cholesterol", "mgm%", None, 200),
    ], ""),
    ("TG", "Serum Triglycerides", "Biochemistry", "Serum", 250, 1, [
        P("Serum Triglycerides", "mgm%", None, 160),
    ], ""),
    ("LFT", "Liver Function Test (LFT)", "Biochemistry", "Serum", 1000, 0, [
        P("Serum Bilirubin - Total", "mgm%", 0.2, 1.0),
        P("Serum Bilirubin - Direct", "mgm%", 0.0, 0.3),
        P("Serum Bilirubin - Indirect", "mgm%", 0.2, 0.8),
        P("Serum Protein - Total", "gm%", 6.0, 8.3),
        P("Albumin", "gm%", 3.2, 5.0),
        P("Globulin", "gm%", 1.8, 3.6),
        P("S.G.O.T.", "IU/L", None, 37, None, 31),
        P("S.G.P.T.", "IU/L", None, 40, None, 35),
        P("Alkaline Phosphatase", "IU/L", 80, 306, 64, 306),
        P("Gamma GT (GGT)", "IU/L", 8, 61, 5, 36),                                 # VERIFY (online)
    ], ""),
    ("BILI", "Serum Bilirubin", "Biochemistry", "Serum", 300, 0, [
        P("Serum Bilirubin - Total", "mgm%", 0.2, 1.0),
        P("Serum Bilirubin - Direct", "mgm%", 0.0, 0.3),
        P("Serum Bilirubin - Indirect", "mgm%", 0.2, 0.8),
    ], ""),
    ("PROT", "Serum Protein (Total, Albumin, Globulin)", "Biochemistry", "Serum", 300, 0, [
        P("Serum Protein - Total", "gm%", 6.0, 8.3),
        P("Albumin", "gm%", 3.2, 5.0),
        P("Globulin", "gm%", 1.8, 3.6),
    ], ""),
    ("SGOT", "S.G.O.T.", "Biochemistry", "Serum", 300, 0, [
        P("S.G.O.T.", "IU/L", None, 37, None, 31),
    ], ""),
    ("SGPT", "S.G.P.T.", "Biochemistry", "Serum", 300, 0, [
        P("S.G.P.T.", "IU/L", None, 40, None, 35),
    ], ""),
    ("ALP", "Alkaline Phosphatase", "Biochemistry", "Serum", 300, 0, [
        P("Alkaline Phosphatase", "IU/L", 80, 306, 64, 306),
    ], ""),
    ("GGT", "Gamma GT (GGT)", "Biochemistry", "Serum", 300, 0, [
        P("Gamma GT (GGT)", "IU/L", 8, 61, 5, 36),                                 # VERIFY (online)
    ], ""),
    ("ELEC", "Serum Electrolytes", "Biochemistry", "Serum", 1000, 0, [
        P("Sodium (Na)", "m.mol/L", 136, 145),
        P("Potassium (K)", "m.mol/L", 3.5, 5.1),
        P("Chloride (Cl)", "m.mol/L", 98, 107),
        P("Bicarbonate", "m.mol/L", 22, 29),
    ], ""),

    # ===================================================== SEROLOGY
    ("WIDAL", "Widal Test", "Serology", "Serum", 300, 0, [
        P("S. Typhi \"O\"", options=TITRES),
        P("S. Typhi \"H\"", options=TITRES),
        P("S. Paratyphi A \"H\"", options=TITRES),
        P("S. Paratyphi B \"H\"", options=TITRES),
    ], WIDAL_NOTE),
    ("HIV", "HIV I & II", "Serology", "Serum", 350, 0, [
        P("HIV I", normal="Non-Reactive", options=NONREACT),
        P("HIV II", normal="Non-Reactive", options=NONREACT),
    ], ""),
    ("VDRL", "V.D.R.L. Quantitative", "Serology", "Serum", 250, 0, [
        P("V.D.R.L.", normal="Non-Reactive", options="Non-Reactive|Reactive 1:1|Reactive 1:2|Reactive 1:4|Reactive 1:8|Reactive 1:16|Reactive 1:32"),
    ], ""),
    ("RA", "R.A. Factor", "Serology", "Serum", 350, 0, [
        P("R.A. Factor", "IU/L", None, 20),
    ], ""),
    ("ASO", "A.S.O. Titre", "Serology", "Serum", 350, 0, [
        P("A.S.O. Titre", "IU/L", None, 200),
    ], ""),
    ("CRP", "C Reactive Protein", "Serology", "Serum", 350, 0, [
        P("C Reactive Protein", "mg/L", None, 6),
    ], ""),
    ("HBSAG", "Hepatitis B (Australia Antigen)", "Serology", "Serum", 350, 0, [
        P("Hepatitis B (HBsAg)", normal="Non-Reactive", options=NONREACT),
    ], ""),
    ("HCV", "Hepatitis 'C' Virus", "Serology", "Serum", 500, 0, [
        P("Hepatitis 'C' Virus", normal="Non-Reactive", options=NONREACT),
    ], ""),
    ("DENGUE", "Dengue (IgG / IgM / NS1 Ag) - ELISA", "Serology", "Serum", 1300, 0, [
        P("Dengue IgG", normal="Negative", options=NEG),
        P("Dengue IgM", normal="Negative", options=NEG),
        P("Dengue NS1 Antigen", normal="Negative", options=NEG),
    ], ""),

    # ===================================================== THYROID (Agappe CLIA)
    ("T3", "Total T3 (Triiodothyronine)", "Thyroid", "Serum", 250, 0, [
        P("Total T3", "nmol/L", 0.85, 2.68, adult_only=True),
    ], T3_TABLE),
    ("T4", "Total T4 (Thyroxine)", "Thyroid", "Serum", 250, 0, [
        P("Total T4", "nmol/L", 60.72, 170, adult_only=True),
    ], T4_TABLE),
    ("TSH", "TSH (Thyroid Stimulating Hormone)", "Thyroid", "Serum", 450, 0, [
        P("TSH", "µIU/mL", 0.3, 4.3, adult_only=True),
    ], TSH_TABLE),
    ("FT3", "Free T3", "Thyroid", "Serum", 350, 0, [
        P("Free T3", "pmol/L", 3.3, 7.3, adult_only=True),
    ], FT3_TABLE),
    ("FT4", "Free T4", "Thyroid", "Serum", 350, 0, [
        P("Free T4", "pmol/L", 12.06, 23, adult_only=True),
    ], FT4_TABLE),
    ("TFT", "Thyroid Profile (T3, T4, TSH)", "Thyroid", "Serum", 600, 0, [
        P("Total T3", "nmol/L", 0.85, 2.68, adult_only=True),
        P("Total T4", "nmol/L", 60.72, 170, adult_only=True),
        P("TSH", "µIU/mL", 0.3, 4.3, adult_only=True),
    ], TFT_TABLE),
    ("FTFT", "Free Thyroid Profile (FT3, FT4, TSH)", "Thyroid", "Serum", 700, 0, [
        P("Free T3", "pmol/L", 3.3, 7.3, adult_only=True),
        P("Free T4", "pmol/L", 12.06, 23, adult_only=True),
        P("TSH", "µIU/mL", 0.3, 4.3, adult_only=True),
    ], FTFT_TABLE),

    # ===================================================== FERTILITY HORMONES (Agappe CLIA)
    ("FSH", "FSH (Follicle Stimulating Hormone)", "Fertility Hormones", "Serum", 700, 0, [
        P("FSH", "mIU/mL", text="See table below"),
    ], FSH_TABLE),
    ("LH", "LH (Luteinizing Hormone)", "Fertility Hormones", "Serum", 700, 0, [
        P("LH", "IU/L", text="See table below"),
    ], LH_TABLE),
    ("PRL", "Prolactin", "Fertility Hormones", "Serum", 700, 0, [
        P("Prolactin", "ng/mL", 3.63, 16.86, 4.75, 23.10, adult_only=True),
    ], PRL_TABLE),
    ("AMH", "AMH (Anti-Mullerian Hormone)", "Fertility Hormones", "Serum", 1500, 0, [
        P("AMH", "ng/mL", text="See table below"),
    ], AMH_TABLE),
    ("BHCG", "Beta HCG", "Fertility Hormones", "Serum", 1000, 0, [
        P("Beta HCG", "IU/L", text="Non-pregnant: < 5.0"),
    ], BHCG_TABLE),

    # ===================================================== TUMOUR MARKERS (Agappe CLIA)
    ("PSA", "Total PSA (Prostate Specific Antigen)", "Tumour Markers", "Serum", 1000, 0, [
        P("Total PSA", "ng/mL", None, 4.03),
    ], ""),
    ("CA125", "CA 125 (Cancer Antigen 125)", "Tumour Markers", "Serum", 1000, 0, [
        P("CA 125", "U/mL", None, 37.22),
    ], ""),

    # ===================================================== VITAMINS (Agappe CLIA)
    ("VITD", "25-OH Vitamin D", "Vitamins", "Serum", 1100, 0, [
        P("25-OH Vitamin D", "ng/mL", 30, None),
    ], VITD_TABLE),
    ("VITB12", "Vitamin B12", "Vitamins", "Serum", 1100, 0, [
        P("Vitamin B12", "pg/mL", 206, 765),
    ], ""),

    # ===================================================== CLINICAL PATHOLOGY (urine & faeces)
    ("URINE", "Urine Analysis", "Clinical Pathology", "Urine", 250, 0, [
        P("Colour", options="Pale Yellow|Yellow|Dark Yellow|Amber|Red|Colourless"),
        P("Appearance", options="Clear|Slightly Turbid|Turbid"),
        P("Reaction", options="Acidic|Alkaline|Neutral"),
        P("Specific Gravity"),
        P("Albumin", options=NIL),
        P("Sugar - Fasting", options=NIL),
        P("Sugar - Random", options=NIL),
        P("Sugar - Post Prandial", options=NIL),
        P("Acetone", options="Negative|Positive"),
        P("Urobilinogen", options="Normal|Increased"),
        P("Bile Pigments", options="Negative|Positive"),
        P("Bile Salts", options="Negative|Positive"),
        P("Pus Cells", "/HPF"),
        P("R.B.C.", "/HPF"),
        P("Epithelial Cells", "/HPF"),
        P("Flagellates", "/HPF"),
        P("Casts", "/HPF", options="Nil|Hyaline casts|Granular casts|RBC casts|WBC casts"),
        P("Crystals", options="Nil|Calcium oxalate|Uric acid|Amorphous phosphates|Triple phosphate"),
        P("Others"),
    ], ""),
    ("UPT", "Urine Pregnancy Test", "Clinical Pathology", "Urine", 150, 0, [
        P("Pregnancy Test", options="Negative|Positive"),
    ], ""),
    ("MALB", "Urine Micro Albumin", "Clinical Pathology", "Urine", 600, 0, [
        P("Micro Albumin", "mg/Lit", None, 20),
    ], ""),
    ("STOOL", "Faeces Examination", "Clinical Pathology", "Stool", 450, 0, [
        P("Colour"),
        P("Consistency", options="Formed|Semi-formed|Loose|Watery"),
        P("Ova", options="Not seen|Seen"),
        P("Cysts", options="Not seen|Seen"),
        P("Amoebae", options="Not seen|Seen"),
        P("Flagellates", options="Not seen|Seen"),
        P("Fat Globules", options="Nil|Present"),
        P("Reducing Sugar", options="Negative|Positive"),
        P("pH"),
        P("Occult Blood", options="Negative|Positive"),
    ], ""),
]

# (code, name, price, [test codes])
PACKAGES = [
    ("PKG-FEVER", "Fever Profile", 1299, ["CBC", "ESR", "MP", "WIDAL", "DENGUE", "URINE"]),
    ("PKG-DIAB", "Diabetic Profile", 699, ["FBS", "PPBS", "HBA1C", "CREAT", "URINE"]),
    ("PKG-MHC", "Master Health Check-up", 2499, ["CBC", "ESR", "FBS", "PPBS", "LIPID", "LFT", "UREA",
                                                  "CREAT", "URIC", "TSH", "URINE"]),
    ("PKG-FERT", "Female Fertility Profile", 2499, ["FSH", "LH", "PRL", "AMH", "TSH"]),
    ("PKG-ANC", "Antenatal Profile", 1199, ["CBC", "BGRP", "RBS", "HIV", "HBSAG", "HCV", "VDRL", "URINE", "TSH"]),
]
