"""Exploration legere sans pandas - utilise csv + statistics."""
import csv
import os
import glob
import json
import statistics
from collections import Counter, defaultdict

DATA_DIR = r"D:\D"
POLCO_DIR = r"D:\D\1. FICHIERS"
RESULTS = {}

def safe_float(v):
    try:
        return float(v)
    except (ValueError, TypeError):
        return None

# ============================================================
# 1. POLCO
# ============================================================
print("=" * 60, flush=True)
print("1. POLCO", flush=True)
print("=" * 60, flush=True)

files = sorted(glob.glob(os.path.join(POLCO_DIR, "PRICING_FFL_*.csv")))
polco_prix_par_cps = defaultdict(dict)  # cps -> {date: prix}
polco_types = set()
polco_enseignes = set()
polco_zones = set()
all_prix = []
total_polco = 0

for f in files:
    date = os.path.basename(f).split("_")[-1].replace(".csv", "")
    count = 0
    cps_set = set()
    with open(f, encoding="latin1") as fh:
        for row in csv.reader(fh, delimiter=";"):
            if len(row) < 5:
                continue
            typ, ens, cps_raw, zone, prix_raw = row[0], row[1], row[2], row[3], row[4]
            cps = cps_raw.lstrip("0")
            prix = float(prix_raw.lstrip("0").replace(",", "."))
            polco_types.add(typ)
            polco_enseignes.add(ens)
            polco_zones.add(zone)
            all_prix.append(prix)
            polco_prix_par_cps[cps][date] = prix
            cps_set.add(cps)
            count += 1
    total_polco += count
    print(f"  {date}: {count} lignes, {len(cps_set)} CPS", flush=True)

all_cps = set(polco_prix_par_cps.keys())
dates_sorted = sorted(set(d for cps_data in polco_prix_par_cps.values() for d in cps_data.keys()))

# Stabilite
nb_changes = 0
for cps, prix_dict in polco_prix_par_cps.items():
    prices = [prix_dict.get(d) for d in dates_sorted]
    for i in range(1, len(prices)):
        if prices[i] is not None and prices[i-1] is not None and abs(prices[i] - prices[i-1]) > 0.001:
            nb_changes += 1

all_prix_sorted = sorted(all_prix)
n = len(all_prix_sorted)

print(f"\n  TOTAL: {total_polco} lignes, {len(all_cps)} CPS", flush=True)
print(f"  Types: {sorted(polco_types)}", flush=True)
print(f"  Enseignes: {sorted(polco_enseignes)}", flush=True)
print(f"  Prix: min={min(all_prix):.2f} med={all_prix_sorted[n//2]:.2f} max={max(all_prix):.2f} moy={statistics.mean(all_prix):.2f}", flush=True)
print(f"  Nb changements prix: {nb_changes}", flush=True)

RESULTS["polco"] = {
    "total": total_polco,
    "cps": len(all_cps),
    "prix_min": min(all_prix),
    "prix_med": all_prix_sorted[n//2],
    "prix_max": max(all_prix),
    "nb_changes": nb_changes,
}
print(flush=True)

# ============================================================
# 2. CSV (6) - Detail Operations
# ============================================================
print("=" * 60, flush=True)
print("2. CSV (6) - DETAIL OPERATIONS", flush=True)
print("=" * 60, flush=True)

csv6 = os.path.join(DATA_DIR, "New_Query_2026_01_26_7_48pm (6).csv")
rows6 = 0
dates6 = set()
enseignes6 = set()
bases6 = set()
produits6 = set()
familles6 = set()
type_op6 = Counter()
media6 = Counter()
mlni_vals = []
madh_vals = []
mfil_vals = []
mlni_neg = 0
madh_neg = 0
mfil_neg = 0
mlni_hi = 0
mlni_lo = 0
coef_pa_pc = []
coef_pc_pvc = []

with open(csv6, encoding="utf-8") as fh:
    reader = csv.DictReader(fh)
    for row in reader:
        rows6 += 1
        dates6.add(row["Date"])
        enseignes6.add(row["Enseigne"])
        bases6.add(row["CODBAS"])
        produits6.add(row["CODE_PRODUIT_STANDARD"])
        if row.get("LIBELLE_FAMILLE"):
            familles6.add(row["LIBELLE_FAMILLE"])
        if row.get("Type_Operation"):
            type_op6[row["Type_Operation"]] += 1
        if row.get("Media"):
            media6[row["Media"]] += 1

        mlni = safe_float(row.get("MLNI_Taux"))
        madh = safe_float(row.get("MADH_Taux"))
        mfil = safe_float(row.get("MFIL_Taux"))

        if mlni is not None:
            if rows6 % 10 == 0:  # sample 10%
                mlni_vals.append(mlni)
            if mlni < 0:
                mlni_neg += 1
            if mlni > 60:
                mlni_hi += 1
            if mlni < -5:
                mlni_lo += 1
        if madh is not None:
            if rows6 % 10 == 0:
                madh_vals.append(madh)
            if madh < 0:
                madh_neg += 1
        if mfil is not None:
            if rows6 % 10 == 0:
                mfil_vals.append(mfil)
            if mfil < 0:
                mfil_neg += 1

        c1 = safe_float(row.get("Coef_PA_PC"))
        c2 = safe_float(row.get("Coef_PC_PVC"))
        if c1 is not None and rows6 % 10 == 0:
            coef_pa_pc.append(c1)
        if c2 is not None and rows6 % 10 == 0:
            coef_pc_pvc.append(c2)

        if rows6 % 500000 == 0:
            print(f"  ...{rows6:,} lignes", flush=True)

print(f"\n  Total: {rows6:,} lignes", flush=True)
print(f"  Periode: {min(dates6)} -> {max(dates6)}", flush=True)
print(f"  Enseignes: {sorted(enseignes6)}", flush=True)
print(f"  Bases: {len(bases6)}, Produits: {len(produits6)}, Familles: {len(familles6)}", flush=True)

print(f"\n  Type_Operation:", flush=True)
for k, v in type_op6.most_common():
    print(f"    {k}: {v:,} ({v/rows6*100:.1f}%)", flush=True)
print(f"\n  Media:", flush=True)
for k, v in media6.most_common():
    print(f"    {k}: {v:,} ({v/rows6*100:.1f}%)", flush=True)

mlni_vals.sort()
madh_vals.sort()
mfil_vals.sort()

def pct(arr, p):
    idx = int(len(arr) * p / 100)
    return arr[min(idx, len(arr)-1)]

print(f"\n  MLNI_Taux ({len(mlni_vals):,} samples):", flush=True)
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {pct(mlni_vals, p):.2f}%", flush=True)
print(f"    Negatifs: {mlni_neg:,} ({mlni_neg/rows6*100:.2f}%)", flush=True)
print(f"    > 60%: {mlni_hi:,}, < -5%: {mlni_lo:,}", flush=True)

print(f"\n  MADH_Taux ({len(madh_vals):,} samples):", flush=True)
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {pct(madh_vals, p):.2f}%", flush=True)
print(f"    Negatifs: {madh_neg:,} ({madh_neg/rows6*100:.2f}%)", flush=True)

print(f"\n  MFIL_Taux ({len(mfil_vals):,} samples):", flush=True)
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {pct(mfil_vals, p):.2f}%", flush=True)
print(f"    Negatifs: {mfil_neg:,} ({mfil_neg/rows6*100:.2f}%)", flush=True)

coef_pa_pc.sort()
coef_pc_pvc.sort()
print(f"\n  Coef_PA_PC: min={coef_pa_pc[0]:.3f} P05={pct(coef_pa_pc,5):.3f} med={pct(coef_pa_pc,50):.3f} P95={pct(coef_pa_pc,95):.3f} max={coef_pa_pc[-1]:.3f}", flush=True)
print(f"  Coef_PC_PVC: min={coef_pc_pvc[0]:.3f} P05={pct(coef_pc_pvc,5):.3f} med={pct(coef_pc_pvc,50):.3f} P95={pct(coef_pc_pvc,95):.3f} max={coef_pc_pvc[-1]:.3f}", flush=True)

RESULTS["csv6"] = {
    "rows": rows6,
    "date_min": min(dates6), "date_max": max(dates6),
    "enseignes": sorted(enseignes6),
    "nb_bases": len(bases6), "nb_prod": len(produits6), "nb_fam": len(familles6),
    "type_op": dict(type_op6.most_common()),
    "media": dict(media6.most_common()),
    "mlni_p01": pct(mlni_vals,1), "mlni_p05": pct(mlni_vals,5), "mlni_p50": pct(mlni_vals,50),
    "mlni_p95": pct(mlni_vals,95), "mlni_p99": pct(mlni_vals,99),
    "mlni_neg": mlni_neg, "mlni_neg_pct": mlni_neg/rows6*100,
    "mlni_hi60": mlni_hi, "mlni_lo5": mlni_lo,
    "madh_p05": pct(madh_vals,5), "madh_p50": pct(madh_vals,50), "madh_p95": pct(madh_vals,95),
    "madh_neg": madh_neg, "madh_neg_pct": madh_neg/rows6*100,
    "mfil_p05": pct(mfil_vals,5), "mfil_p50": pct(mfil_vals,50), "mfil_p95": pct(mfil_vals,95),
    "mfil_neg": mfil_neg, "mfil_neg_pct": mfil_neg/rows6*100,
    "coef_pa_pc_p05": pct(coef_pa_pc,5), "coef_pa_pc_p50": pct(coef_pa_pc,50), "coef_pa_pc_p95": pct(coef_pa_pc,95),
    "coef_pc_pvc_p05": pct(coef_pc_pvc,5), "coef_pc_pvc_p50": pct(coef_pc_pvc,50), "coef_pc_pvc_p95": pct(coef_pc_pvc,95),
}
print(flush=True)

# ============================================================
# 3. CSV (7) - Indices concurrents
# ============================================================
print("=" * 60, flush=True)
print("3. CSV (7) - INDICES CONCURRENTS", flush=True)
print("=" * 60, flush=True)

csv7 = os.path.join(DATA_DIR, "New_Query_2026_01_26_7_48pm (7).csv")
rows7 = 0
has_lcl = 0
has_aldi = 0
has_lidl = 0
has_none = 0
maille_counts = Counter()
idx_lcl_vals = []
idx_aldi_vals = []
idx_lidl_vals = []
ecart_pvc_lcl = []

with open(csv7, encoding="utf-8") as fh:
    reader = csv.DictReader(fh)
    for row in reader:
        rows7 += 1
        lcl = safe_float(row.get("Prix_Moyen_LCL"))
        aldi = safe_float(row.get("Prix_Moyen_ALDI"))
        lidl = safe_float(row.get("Prix_Moyen_LIDL"))

        hl = lcl is not None and lcl > 0
        ha = aldi is not None and aldi > 0
        hd = lidl is not None and lidl > 0

        if hl: has_lcl += 1
        if ha: has_aldi += 1
        if hd: has_lidl += 1
        if not hl and not ha and not hd: has_none += 1

        m = row.get("Maille_Suivi", "")
        if m: maille_counts[m] += 1

        il = safe_float(row.get("Indice_LCL_Hebdo"))
        ia = safe_float(row.get("Indice_ALDI_Hebdo"))
        id_ = safe_float(row.get("Indice_LIDL_Hebdo"))

        if rows7 % 10 == 0:
            if il is not None: idx_lcl_vals.append(il)
            if ia is not None: idx_aldi_vals.append(ia)
            if id_ is not None: idx_lidl_vals.append(id_)

        pvc = safe_float(row.get("PVC_Moyen_Pondere"))
        if hl and pvc is not None and pvc > 0 and rows7 % 10 == 0:
            ecart_pvc_lcl.append((pvc / lcl - 1) * 100)

        if rows7 % 500000 == 0:
            print(f"  ...{rows7:,} lignes", flush=True)

print(f"\n  Total: {rows7:,} lignes", flush=True)
print(f"\n  Couverture prix concurrent:", flush=True)
print(f"    LCL:  {has_lcl:,} ({has_lcl/rows7*100:.1f}%)", flush=True)
print(f"    ALDI: {has_aldi:,} ({has_aldi/rows7*100:.1f}%)", flush=True)
print(f"    LIDL: {has_lidl:,} ({has_lidl/rows7*100:.1f}%)", flush=True)
print(f"    Aucun: {has_none:,} ({has_none/rows7*100:.1f}%)", flush=True)

print(f"\n  Maille:", flush=True)
for k, v in maille_counts.most_common():
    print(f"    {k}: {v:,} ({v/rows7*100:.1f}%)", flush=True)

idx_lcl_vals.sort()
idx_aldi_vals.sort()
idx_lidl_vals.sort()
ecart_pvc_lcl.sort()

for name, vals in [("Indice_LCL", idx_lcl_vals), ("Indice_ALDI", idx_aldi_vals), ("Indice_LIDL", idx_lidl_vals)]:
    if vals:
        print(f"\n  {name} ({len(vals):,} samples):", flush=True)
        for p in [5, 10, 25, 50, 75, 90, 95]:
            print(f"    P{p:02d}: {pct(vals, p):.1f}", flush=True)

if ecart_pvc_lcl:
    print(f"\n  Ecart PVC vs LCL % ({len(ecart_pvc_lcl):,} samples):", flush=True)
    for p in [5, 10, 25, 50, 75, 90, 95]:
        print(f"    P{p:02d}: {pct(ecart_pvc_lcl, p):+.1f}%", flush=True)

RESULTS["csv7"] = {
    "rows": rows7,
    "pct_lcl": has_lcl/rows7*100, "pct_aldi": has_aldi/rows7*100,
    "pct_lidl": has_lidl/rows7*100, "pct_none": has_none/rows7*100,
    "maille": dict(maille_counts.most_common()),
    "idx_lcl_p05": pct(idx_lcl_vals,5) if idx_lcl_vals else None,
    "idx_lcl_p50": pct(idx_lcl_vals,50) if idx_lcl_vals else None,
    "idx_lcl_p95": pct(idx_lcl_vals,95) if idx_lcl_vals else None,
    "ecart_pvc_lcl_p05": pct(ecart_pvc_lcl,5) if ecart_pvc_lcl else None,
    "ecart_pvc_lcl_p50": pct(ecart_pvc_lcl,50) if ecart_pvc_lcl else None,
    "ecart_pvc_lcl_p95": pct(ecart_pvc_lcl,95) if ecart_pvc_lcl else None,
}

with open(r"D:\CD\GitHub\alertes-prix\exploration_results.json", "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, indent=2, ensure_ascii=False, default=str)

print("\n" + "=" * 60, flush=True)
print("DONE -> exploration_results.json", flush=True)
print("=" * 60, flush=True)
