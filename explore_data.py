"""
Exploration des données F&L pour définir les règles d'alertes métier.
Travaille en chunks pour éviter les problèmes mémoire.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import sys
print("Starting...", flush=True)
import pandas as pd
print(f"pandas {pd.__version__} loaded", flush=True)
import glob
import json
import warnings
import gc
warnings.filterwarnings('ignore')

DATA_DIR = r"D:\D"
POLCO_DIR = r"D:\D\1. FICHIERS"
RESULTS = {}

# ============================================================
# 1. POLCO - Prix contraints nationaux (petit fichier)
# ============================================================
print("=" * 60)
print("1. POLCO - PRIX CONTRAINTS NATIONAUX")
print("=" * 60)

files = sorted(glob.glob(f"{POLCO_DIR}/PRICING_FFL_*.csv"))
all_polco = []
for f in files:
    date = f.split("_")[-1].replace(".csv", "")
    df = pd.read_csv(f, sep=";", header=None, encoding="latin1",
                     names=["Type", "Enseigne", "Code_CPS", "Zone", "Prix_brut"])
    df["Date_Fichier"] = date
    df["Code_CPS"] = df["Code_CPS"].astype(str).str.lstrip("0")
    df["Prix"] = df["Prix_brut"].astype(str).str.lstrip("0").str.replace(",", ".").astype(float)
    all_polco.append(df)
    print(f"  {date}: {len(df):>5} lignes, {df.Code_CPS.nunique():>4} CPS, prix moy={df.Prix.mean():.2f}")

polco = pd.concat(all_polco, ignore_index=True)
print(f"\n  TOTAL: {len(polco):,} lignes, {polco.Code_CPS.nunique()} CPS uniques")
print(f"  Types: {sorted(polco.Type.unique())}")
print(f"  Enseignes: {sorted(polco.Enseigne.unique())}")
print(f"  Zones: {sorted(polco.Zone.unique())}")
print(f"\n  Distribution prix:")
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {polco.Prix.quantile(p/100):.2f}")

# Stabilité prix
pivot = polco.pivot_table(index="Code_CPS", columns="Date_Fichier", values="Prix", aggfunc="first")
prix_changes = (pivot.diff(axis=1).abs() > 0.001).any(axis=1)
print(f"\n  CPS avec changement de prix: {prix_changes.sum()} / {len(pivot)} ({prix_changes.mean()*100:.1f}%)")

# Amplitude changements
diffs = pivot.diff(axis=1).stack()
diffs_nonzero = diffs[diffs.abs() > 0.001]
if len(diffs_nonzero) > 0:
    print(f"  Nb changements: {len(diffs_nonzero)}")
    print(f"  Amplitude moyenne: {diffs_nonzero.abs().mean():.2f} EUR")
    print(f"  Amplitude max: {diffs_nonzero.abs().max():.2f} EUR")

# Entrées/sorties
dates_sorted = sorted(polco.Date_Fichier.unique())
cps_first = set(polco[polco.Date_Fichier == dates_sorted[0]].Code_CPS)
cps_last = set(polco[polco.Date_Fichier == dates_sorted[-1]].Code_CPS)
print(f"  CPS entrés: {len(cps_last - cps_first)}")
print(f"  CPS sortis: {len(cps_first - cps_last)}")

nb_fichiers = polco.groupby("Code_CPS").Date_Fichier.nunique()
print(f"  CPS dans tous les fichiers ({len(dates_sorted)}): {(nb_fichiers == len(dates_sorted)).sum()}")
print(f"  CPS dans 1 seul fichier: {(nb_fichiers == 1).sum()}")

RESULTS["polco"] = {
    "total_lignes": len(polco),
    "cps_uniques": int(polco.Code_CPS.nunique()),
    "types": sorted(polco.Type.unique().tolist()),
    "enseignes": sorted(polco.Enseigne.unique().tolist()),
    "zones": sorted(polco.Zone.astype(str).unique().tolist()),
    "prix_median": float(polco.Prix.median()),
    "prix_p05": float(polco.Prix.quantile(0.05)),
    "prix_p95": float(polco.Prix.quantile(0.95)),
    "pct_avec_changement": float(prix_changes.mean() * 100),
    "nb_changements": int(len(diffs_nonzero)) if len(diffs_nonzero) > 0 else 0,
    "amplitude_moyenne": float(diffs_nonzero.abs().mean()) if len(diffs_nonzero) > 0 else 0,
    "cps_entres": len(cps_last - cps_first),
    "cps_sortis": len(cps_first - cps_last),
    "nb_fichiers": len(dates_sorted),
}

del polco, all_polco, pivot
gc.collect()
print()

# ============================================================
# 2. CSV (6) - Détail opérations (383MB) - par chunks
# ============================================================
print("=" * 60)
print("2. CSV (6) - DETAIL OPERATIONS (chunks)")
print("=" * 60)

csv6 = f"{DATA_DIR}/New_Query_2026_01_26_7_48pm (6).csv"
chunk_size = 100_000
stats6 = {
    "total_rows": 0, "dates": set(), "enseignes": set(), "bases": set(),
    "produits": set(), "familles": set(),
    "type_op": {}, "media": {},
    "mlni_vals": [], "madh_vals": [], "mfil_vals": [],
    "mlni_neg": 0, "madh_neg": 0, "mfil_neg": 0,
    "mlni_extreme_high": 0, "mlni_extreme_low": 0,
    "coef_pa_pc": [], "coef_pc_pvc": [],
}

for i, chunk in enumerate(pd.read_csv(csv6, chunksize=chunk_size)):
    stats6["total_rows"] += len(chunk)
    stats6["dates"].update(chunk.Date.unique())
    stats6["enseignes"].update(chunk.Enseigne.unique())
    stats6["bases"].update(chunk.CODBAS.unique())
    stats6["produits"].update(chunk.CODE_PRODUIT_STANDARD.unique())
    stats6["familles"].update(chunk.LIBELLE_FAMILLE.dropna().unique())

    for op in chunk.Type_Operation.dropna().unique():
        stats6["type_op"][op] = stats6["type_op"].get(op, 0) + int((chunk.Type_Operation == op).sum())
    for m in chunk.Media.dropna().unique():
        stats6["media"][m] = stats6["media"].get(m, 0) + int((chunk.Media == m).sum())

    mlni = chunk.MLNI_Taux.dropna()
    madh = chunk.MADH_Taux.dropna()
    mfil = chunk.MFIL_Taux.dropna()

    # Sample percentiles (garder 1000 valeurs par chunk)
    if len(mlni) > 0:
        stats6["mlni_vals"].extend(mlni.sample(min(1000, len(mlni))).tolist())
    if len(madh) > 0:
        stats6["madh_vals"].extend(madh.sample(min(1000, len(madh))).tolist())
    if len(mfil) > 0:
        stats6["mfil_vals"].extend(mfil.sample(min(1000, len(mfil))).tolist())

    stats6["mlni_neg"] += int((mlni < 0).sum())
    stats6["madh_neg"] += int((madh < 0).sum())
    stats6["mfil_neg"] += int((mfil < 0).sum())
    stats6["mlni_extreme_high"] += int((mlni > 60).sum())
    stats6["mlni_extreme_low"] += int((mlni < -5).sum())

    coef1 = chunk.Coef_PA_PC.dropna()
    coef2 = chunk.Coef_PC_PVC.dropna()
    if len(coef1) > 0:
        stats6["coef_pa_pc"].extend(coef1.sample(min(500, len(coef1))).tolist())
    if len(coef2) > 0:
        stats6["coef_pc_pvc"].extend(coef2.sample(min(500, len(coef2))).tolist())

    del chunk; gc.collect()
    if (i + 1) % 10 == 0:
        print(f"  ... {stats6['total_rows']:,} lignes traitées", flush=True)

print(f"\n  Total: {stats6['total_rows']:,} lignes")
print(f"  Période: {min(stats6['dates'])} -> {max(stats6['dates'])}")
print(f"  Enseignes: {stats6['enseignes']}")
print(f"  Bases: {len(stats6['bases'])}")
print(f"  Produits: {len(stats6['produits'])} CPS")
print(f"  Familles: {len(stats6['familles'])}")

print(f"\n  Types d'opération:")
for k, v in sorted(stats6["type_op"].items(), key=lambda x: -x[1]):
    print(f"    {k}: {v:,} ({v/stats6['total_rows']*100:.1f}%)")

print(f"\n  Media:")
for k, v in sorted(stats6["media"].items(), key=lambda x: -x[1]):
    print(f"    {k}: {v:,} ({v/stats6['total_rows']*100:.1f}%)")

mlni_s = pd.Series(stats6["mlni_vals"])
madh_s = pd.Series(stats6["madh_vals"])
mfil_s = pd.Series(stats6["mfil_vals"])

print(f"\n  MLNI_Taux (échantillon {len(mlni_s):,}):")
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {mlni_s.quantile(p/100):.2f}%")
print(f"    Négatifs: {stats6['mlni_neg']:,} ({stats6['mlni_neg']/stats6['total_rows']*100:.2f}%)")
print(f"    > 60%: {stats6['mlni_extreme_high']:,}")
print(f"    < -5%: {stats6['mlni_extreme_low']:,}")

print(f"\n  MADH_Taux (échantillon {len(madh_s):,}):")
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {madh_s.quantile(p/100):.2f}%")
print(f"    Négatifs: {stats6['madh_neg']:,} ({stats6['madh_neg']/stats6['total_rows']*100:.2f}%)")

print(f"\n  MFIL_Taux (échantillon {len(mfil_s):,}):")
for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
    print(f"    P{p:02d}: {mfil_s.quantile(p/100):.2f}%")
print(f"    Négatifs: {stats6['mfil_neg']:,} ({stats6['mfil_neg']/stats6['total_rows']*100:.2f}%)")

coef1_s = pd.Series(stats6["coef_pa_pc"])
coef2_s = pd.Series(stats6["coef_pc_pvc"])
print(f"\n  Coef_PA_PC: min={coef1_s.min():.3f} med={coef1_s.median():.3f} max={coef1_s.max():.3f}")
print(f"  Coef_PC_PVC: min={coef2_s.min():.3f} med={coef2_s.median():.3f} max={coef2_s.max():.3f}")

RESULTS["csv6"] = {
    "total_rows": stats6["total_rows"],
    "date_min": str(min(stats6["dates"])),
    "date_max": str(max(stats6["dates"])),
    "nb_enseignes": len(stats6["enseignes"]),
    "nb_bases": len(stats6["bases"]),
    "nb_produits": len(stats6["produits"]),
    "nb_familles": len(stats6["familles"]),
    "type_op": stats6["type_op"],
    "media": stats6["media"],
    "mlni_median": float(mlni_s.median()),
    "mlni_p05": float(mlni_s.quantile(0.05)),
    "mlni_p95": float(mlni_s.quantile(0.95)),
    "mlni_neg_pct": float(stats6["mlni_neg"] / stats6["total_rows"] * 100),
    "madh_median": float(madh_s.median()),
    "madh_neg_pct": float(stats6["madh_neg"] / stats6["total_rows"] * 100),
    "mfil_median": float(mfil_s.median()),
    "mfil_neg_pct": float(stats6["mfil_neg"] / stats6["total_rows"] * 100),
}

del stats6
gc.collect()
print()

# ============================================================
# 3. CSV (7) - Indices & prix concurrents (2.6GB) - chunks
# ============================================================
print("=" * 60)
print("3. CSV (7) - INDICES & PRIX CONCURRENTS (chunks)")
print("=" * 60)

csv7 = f"{DATA_DIR}/New_Query_2026_01_26_7_48pm (7).csv"
stats7 = {
    "total_rows": 0,
    "has_lcl": 0, "has_aldi": 0, "has_lidl": 0, "has_any": 0, "has_none": 0,
    "suivi": {}, "maille": {},
    "indice_lcl": [], "indice_aldi": [], "indice_lidl": [],
    "ecart_pvc_lcl": [],
}

for i, chunk in enumerate(pd.read_csv(csv7, chunksize=chunk_size)):
    stats7["total_rows"] += len(chunk)

    has_lcl = chunk.Prix_Moyen_LCL.notna() & (chunk.Prix_Moyen_LCL > 0)
    has_aldi = chunk.Prix_Moyen_ALDI.notna() & (chunk.Prix_Moyen_ALDI > 0)
    has_lidl = chunk.Prix_Moyen_LIDL.notna() & (chunk.Prix_Moyen_LIDL > 0)
    stats7["has_lcl"] += int(has_lcl.sum())
    stats7["has_aldi"] += int(has_aldi.sum())
    stats7["has_lidl"] += int(has_lidl.sum())
    stats7["has_any"] += int((has_lcl | has_aldi | has_lidl).sum())
    stats7["has_none"] += int((~has_lcl & ~has_aldi & ~has_lidl).sum())

    for m in chunk.Maille_Suivi.dropna().unique():
        stats7["maille"][m] = stats7["maille"].get(m, 0) + int((chunk.Maille_Suivi == m).sum())

    idx_lcl = chunk.Indice_LCL_Hebdo.dropna()
    idx_aldi = chunk.Indice_ALDI_Hebdo.dropna()
    idx_lidl = chunk.Indice_LIDL_Hebdo.dropna()

    if len(idx_lcl) > 0:
        stats7["indice_lcl"].extend(idx_lcl.sample(min(500, len(idx_lcl))).tolist())
    if len(idx_aldi) > 0:
        stats7["indice_aldi"].extend(idx_aldi.sample(min(500, len(idx_aldi))).tolist())
    if len(idx_lidl) > 0:
        stats7["indice_lidl"].extend(idx_lidl.sample(min(500, len(idx_lidl))).tolist())

    # Ecart PVC vs LCL
    mask = has_lcl & chunk.PVC_Moyen_Pondere.notna() & (chunk.PVC_Moyen_Pondere > 0)
    if mask.sum() > 0:
        ecart = ((chunk.loc[mask, "PVC_Moyen_Pondere"] / chunk.loc[mask, "Prix_Moyen_LCL"]) - 1) * 100
        stats7["ecart_pvc_lcl"].extend(ecart.sample(min(500, len(ecart))).tolist())

    del chunk; gc.collect()
    if (i + 1) % 10 == 0:
        print(f"  ... {stats7['total_rows']:,} lignes traitées", flush=True)

print(f"\n  Total: {stats7['total_rows']:,} lignes")

pct_lcl = stats7["has_lcl"] / stats7["total_rows"] * 100
pct_aldi = stats7["has_aldi"] / stats7["total_rows"] * 100
pct_lidl = stats7["has_lidl"] / stats7["total_rows"] * 100
pct_any = stats7["has_any"] / stats7["total_rows"] * 100
pct_none = stats7["has_none"] / stats7["total_rows"] * 100

print(f"\n  Couverture prix concurrent:")
print(f"    LCL:  {stats7['has_lcl']:,} ({pct_lcl:.1f}%)")
print(f"    ALDI: {stats7['has_aldi']:,} ({pct_aldi:.1f}%)")
print(f"    LIDL: {stats7['has_lidl']:,} ({pct_lidl:.1f}%)")
print(f"    Au moins 1: {stats7['has_any']:,} ({pct_any:.1f}%)")
print(f"    Aucun: {stats7['has_none']:,} ({pct_none:.1f}%)")

print(f"\n  Maille Suivi:")
for k, v in sorted(stats7["maille"].items(), key=lambda x: -x[1]):
    print(f"    {k}: {v:,} ({v/stats7['total_rows']*100:.1f}%)")

for name, vals in [("Indice_LCL_Hebdo", stats7["indice_lcl"]),
                   ("Indice_ALDI_Hebdo", stats7["indice_aldi"]),
                   ("Indice_LIDL_Hebdo", stats7["indice_lidl"])]:
    if vals:
        s = pd.Series(vals)
        print(f"\n  {name} (échantillon {len(s):,}):")
        for p in [5, 10, 25, 50, 75, 90, 95]:
            print(f"    P{p:02d}: {s.quantile(p/100):.1f}")

if stats7["ecart_pvc_lcl"]:
    ecart_s = pd.Series(stats7["ecart_pvc_lcl"])
    print(f"\n  Écart PVC vs LCL (%) (échantillon {len(ecart_s):,}):")
    for p in [5, 10, 25, 50, 75, 90, 95]:
        print(f"    P{p:02d}: {ecart_s.quantile(p/100):+.1f}%")

RESULTS["csv7"] = {
    "total_rows": stats7["total_rows"],
    "pct_lcl": pct_lcl, "pct_aldi": pct_aldi, "pct_lidl": pct_lidl,
    "pct_none": pct_none,
    "maille": stats7["maille"],
    "indice_lcl_median": float(pd.Series(stats7["indice_lcl"]).median()) if stats7["indice_lcl"] else None,
    "ecart_pvc_lcl_median": float(ecart_s.median()) if stats7["ecart_pvc_lcl"] else None,
}

# Save results
with open(r"D:\CD\GitHub\alertes-prix\exploration_results.json", "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, indent=2, ensure_ascii=False, default=str)

print("\n" + "=" * 60)
print("RESULTATS SAUVEGARDÉS -> exploration_results.json")
print("=" * 60)
