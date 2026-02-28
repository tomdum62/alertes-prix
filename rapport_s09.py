"""
Rapport alertes prix F&L -- S09-26, journee du 27/02/2026
Source: 'Indices detail Jour BASE.csv' (actualise) + CSV6 (operations) + POLCO
7 regles, impact pts d'indice, output HTML
"""
import csv
import json
import os
from collections import defaultdict
from datetime import datetime

CSV_MAIN = "D:/D/Indices détail Jour BASE.csv"
CSV6 = "D:/D/New_Query_2026_01_26_7_48pm (6).csv"
POLCO_DIR = "D:/D/1. FICHIERS"
TARGET_WEEK = "SEMAINE FFL S09-26"
PREV_WEEK = "SEMAINE FFL S08-26"
TARGET_DATE = "2026-02-27"
WEEKS_LOAD = {TARGET_WEEK, PREV_WEEK}

# 4 previous weeks for R4 absence check
PREV_4W = {"SEMAINE FFL S05-26", "SEMAINE FFL S06-26",
           "SEMAINE FFL S07-26", "SEMAINE FFL S08-26"}

def sf(v, d=0.0):
    try:
        if v and v.strip() and v.strip() != 'null':
            return float(v)
        return d
    except (ValueError, TypeError):
        return d

# =================================================================
# PASS 1: Full scan for R4 presence + collect S08/S09 data
# =================================================================
print("=" * 60)
print("PASS 1: Scan complet (presence + chargement S08/S09)...")

presence_26 = defaultdict(set)
seen_in_25 = set()
cps_famille = {}
cps_designation = {}
base_names = {}  # CODBAS -> Nom_Base

# S09 data per day (for 27/02 detail) and per week (for aggregates)
rows_target_date = []      # rows of 27/02
rows_target_week = []      # all S09 rows
rows_prev_week = []         # all S08 rows

# National aggregates: now with MFIL/MADH decomposition
nat_marges = defaultdict(lambda: {"mlni_val": 0, "mfil_val": 0, "madh_val": 0, "ca": 0, "n": 0})
fam_marges = defaultdict(lambda: {"mlni_val": 0, "mfil_val": 0, "madh_val": 0, "ca": 0, "n": 0})
ca_total_ens = defaultdict(float)

n_total = 0
n_horti = 0
with open(CSV_MAIN, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        n_total += 1
        if row.get("CODE_FILIERE_ACHAT", "") == "42":
            n_horti += 1
            continue

        w = row["Semaine_FFL"]
        ens = row["Enseigne"]
        cps = row["CODE_PRODUIT_STANDARD"]
        k = (ens, cps)
        fam = row.get("LIBELLE_FAMILLE", "")
        base = row["CODBAS"]

        # R4 presence
        if "-26" in w:
            presence_26[k].add(w)
        elif "-25" in w:
            seen_in_25.add(k)

        if fam:
            cps_famille[k] = fam
        desig = row.get("DESIGNATION_PRODUIT_STANDARD", "")
        if desig:
            cps_designation[cps] = desig
        nom_base = row.get("Nom_Base", "")
        if nom_base and base not in base_names:
            base_names[base] = nom_base

        # Collect weeks
        if w == TARGET_WEEK:
            rows_target_week.append(row)
            ca = sf(row["CA_TTC"])
            ca_total_ens[ens] += ca
            mlni_v = sf(row["MLNI_Val"])
            mfil_v = sf(row["MFIL_Val"])
            madh_v = sf(row["MADH_Val"])
            nat_marges[(ens, cps)]["mlni_val"] += mlni_v
            nat_marges[(ens, cps)]["mfil_val"] += mfil_v
            nat_marges[(ens, cps)]["madh_val"] += madh_v
            nat_marges[(ens, cps)]["ca"] += ca
            nat_marges[(ens, cps)]["n"] += 1
            vc = sf(row.get("Val_Cession", ""))
            nat_marges[(ens, cps)].setdefault("vc", 0)
            nat_marges[(ens, cps)]["vc"] += vc
            fam_marges[(ens, fam)]["mlni_val"] += mlni_v
            fam_marges[(ens, fam)]["mfil_val"] += mfil_v
            fam_marges[(ens, fam)]["madh_val"] += madh_v
            fam_marges[(ens, fam)]["ca"] += ca
            fam_marges[(ens, fam)]["n"] += 1
            if row["Date"] == TARGET_DATE:
                rows_target_date.append(row)
        elif w == PREV_WEEK:
            rows_prev_week.append(row)

print(f"  Total: {n_total:,} rows ({n_horti:,} horticole exclues)")
print(f"  S08: {len(rows_prev_week):,}, S09: {len(rows_target_week):,}")
print(f"  27/02: {len(rows_target_date):,} rows")
print(f"  CA S09: ITM={ca_total_ens.get('INTERMARCHE',0):,.0f}, NETTO={ca_total_ens.get('NETTO',0):,.0f}")

# =================================================================
# LOAD CSV6 (operations = promo) for S08 + S09
# =================================================================
print("\n" + "=" * 60)
print("CHARGEMENT CSV6 (Operations promo S08+S09)...")

csv6_promo = defaultdict(lambda: {"pvc_w": 0, "ca": 0, "nopcom": "", "famille": ""})

with open(CSV6, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row.get("CODE_FILIERE_ACHAT", "") == "42":
            continue
        w = row["Semaine_FFL"]
        if w not in WEEKS_LOAD:
            continue
        k = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"], w)
        ca = sf(row["CA_TTC"])
        pvc = sf(row["PVC_Moyen_Pondere"])
        d = csv6_promo[k]
        d["pvc_w"] += pvc * abs(ca) if ca else 0
        d["ca"] += ca
        d["nopcom"] = row.get("NOPCOM", "").strip() or d["nopcom"]
        d["famille"] = row.get("LIBELLE_FAMILLE", "") or d["famille"]

promo_keys_prev = {(k[0], k[1], k[2]) for k in csv6_promo if k[3] == PREV_WEEK}
promo_keys_target = {(k[0], k[1], k[2]) for k in csv6_promo if k[3] == TARGET_WEEK}
promo_cps_target = {(k[0], k[1]) for k in csv6_promo if k[3] == TARGET_WEEK}

print(f"  S08 promo: {len(promo_keys_prev):,}, S09 promo: {len(promo_keys_target):,}")
print(f"  Sorties promo: {len(promo_keys_prev - promo_keys_target):,}")

# =================================================================
# LOAD POLCO
# =================================================================
print("\n" + "=" * 60)
print("CHARGEMENT POLCO...")

polco_files = sorted([f for f in os.listdir(POLCO_DIR)
    if f.startswith("PRICING_FFL_") and f.endswith(".csv")])
latest_polco = polco_files[-1] if polco_files else None
print(f"  Fichier: {latest_polco}")

polco_prices = {}
if latest_polco:
    with open(os.path.join(POLCO_DIR, latest_polco), "r", encoding="cp1252") as f:
        for line in f:
            parts = line.strip().split(";")
            if len(parts) >= 5:
                cps = parts[2].lstrip("0")
                try:
                    prix = float(parts[4].replace(",", "."))
                except ValueError:
                    continue
                if prix > 0:
                    polco_prices[cps] = prix
print(f"  {len(polco_prices)} CPS")

# =================================================================
# APPLY 7 RULES on S09, detail on 27/02
# =================================================================
print("\n" + "=" * 60)
print(f"APPLICATION DES 7 REGLES -- S09-26 (detail 27/02)")
print("=" * 60)

alerts = defaultdict(list)
alert_counts = defaultdict(lambda: defaultdict(int))

def add_alert(rule, sev, desc, impact_eur=0, impact_pts=0, **kw):
    alerts[rule].append({"severity": sev, "desc": desc,
                          "impact_eur": round(impact_eur), "impact_pts": round(impact_pts, 4), **kw})
    alert_counts[rule][sev] += 1

# --- Build PVC lookup for target week (from main CSV) ---
pvc_target = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for row in rows_target_week:
    k = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    pvc_target[k]["pvc_w"] += pvc * abs(ca) if ca else 0
    pvc_target[k]["ca"] += ca

# -----------------------------------------------------------------
# R1: SORTIE DE PROMO
# -----------------------------------------------------------------
print("\n--- R1: Sortie de Promo ---")
sorties = promo_keys_prev - promo_keys_target

r1_n = 0
for k in sorties:
    pk = (*k, PREV_WEEK)
    p = csv6_promo.get(pk)
    if not p or p["ca"] <= 0:
        continue
    pvc_promo = p["pvc_w"] / p["ca"]
    hp = pvc_target.get(k)
    if not hp or hp["ca"] <= 0 or pvc_promo <= 0:
        continue
    pvc_hp = hp["pvc_w"] / hp["ca"]
    r1_n += 1
    hausse = (pvc_hp / pvc_promo - 1) * 100

    if hausse > 20:
        sev = "CRITIQUE" if hausse > 25 else "WARNING"
        add_alert("R1", sev, f"+{hausse:.1f}% post-promo",
            enseigne=k[0], cps=k[1], base=k[2],
            nom_base=base_names.get(k[2], ""), famille=p["famille"],
            designation=cps_designation.get(k[1], ""),
            pvc_promo=round(pvc_promo, 2), pvc_hp=round(pvc_hp, 2))

print(f"  Sorties: {len(sorties):,}, verifiees: {r1_n}, alertes: {dict(alert_counts['R1'])}")

# -----------------------------------------------------------------
# R2: COHERENCE PROMO / HORS PROMO
# -----------------------------------------------------------------
print("\n--- R2: Coherence Promo / Hors Promo ---")

r2_promo = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for k, d in csv6_promo.items():
    if k[3] != TARGET_WEEK or d["ca"] <= 0:
        continue
    ck = (k[0], k[1])
    r2_promo[ck]["pvc_w"] += d["pvc_w"]
    r2_promo[ck]["ca"] += d["ca"]

r2_hp = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for row in rows_target_week:
    k3 = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    if k3 in promo_keys_target:
        continue
    ck = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"])
    if ck not in promo_cps_target:
        continue
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    if ca > 0:
        r2_hp[ck]["pvc_w"] += pvc * ca
        r2_hp[ck]["ca"] += ca

r2_n = 0
for ck in r2_promo:
    if ck not in r2_hp:
        continue
    p, h = r2_promo[ck], r2_hp[ck]
    if p["ca"] <= 0 or h["ca"] <= 0:
        continue
    r2_n += 1
    pvc_p = p["pvc_w"] / p["ca"]
    pvc_h = h["pvc_w"] / h["ca"]
    if pvc_p <= 0:
        continue
    ecart = (pvc_h / pvc_p - 1) * 100
    if ecart > 15:
        sev = "CRITIQUE" if ecart > 25 else "WARNING"
        add_alert("R2", sev, f"HP +{ecart:.1f}% vs promo",
            enseigne=ck[0], cps=ck[1],
            famille=cps_famille.get(ck, ""),
            designation=cps_designation.get(ck[1], ""),
            pvc_promo=round(pvc_p, 2), pvc_hp=round(pvc_h, 2))

print(f"  Verifiees: {r2_n}, alertes: {dict(alert_counts['R2'])}")

# -----------------------------------------------------------------
# R3: MARGE ANORMALE vs NATIONAL (avec decomposition MFIL/MADH/MLNI)
# Agrege par (ens, cps, base) sur la semaine, compare au national
# Alerte si ecart MLNI > 15 pts vs national
# -----------------------------------------------------------------
print("\n--- R3: Marge Anormale vs National ---")

# Aggregate local margins per (ens, cps, base) for S09 HP only
r3_local = defaultdict(lambda: {"mlni_val": 0, "mfil_val": 0, "madh_val": 0,
                                  "ca": 0, "vc": 0, "n": 0,
                                  "fam": "", "nom_base": ""})
for row in rows_target_week:
    k3 = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    if k3 in promo_keys_target:
        continue
    ca = sf(row["CA_TTC"])
    if ca <= 0:
        continue
    d = r3_local[k3]
    d["mlni_val"] += sf(row["MLNI_Val"])
    d["mfil_val"] += sf(row["MFIL_Val"])
    d["madh_val"] += sf(row["MADH_Val"])
    d["ca"] += ca
    d["vc"] += sf(row.get("Val_Cession", ""))
    d["n"] += 1
    d["fam"] = row.get("LIBELLE_FAMILLE", "") or d["fam"]
    d["nom_base"] = row.get("Nom_Base", "") or d["nom_base"]

r3_n = 0
for k3, loc in r3_local.items():
    if loc["ca"] <= 0:
        continue
    r3_n += 1
    ens, cps, base = k3

    # Local taux
    mlni_loc = loc["mlni_val"] / loc["ca"] * 100
    madh_loc = loc["madh_val"] / loc["ca"] * 100
    mfil_loc = loc["mfil_val"] / loc["vc"] * 100 if loc["vc"] > 0 else 0

    # National taux
    nat = nat_marges.get((ens, cps))
    if not nat or nat["ca"] <= 0:
        continue
    mlni_nat = nat["mlni_val"] / nat["ca"] * 100
    madh_nat = nat["madh_val"] / nat["ca"] * 100
    mfil_nat = nat["mfil_val"] / nat.get("vc", 1) * 100 if nat.get("vc", 0) > 0 else 0

    ecart_mlni = mlni_loc - mlni_nat

    # Alert if ecart > 15 pts (either direction)
    if abs(ecart_mlni) < 15:
        continue

    if ecart_mlni < -15:
        sev = "CRITIQUE" if ecart_mlni < -25 else "WARNING"
        desc = f"MLNI {mlni_loc:.1f}% vs nat {mlni_nat:.1f}% ({ecart_mlni:+.0f} pts)"
    else:
        sev = "INFO"
        desc = f"MLNI {mlni_loc:.1f}% vs nat {mlni_nat:.1f}% ({ecart_mlni:+.0f} pts, marge haute)"

    add_alert("R3", sev, desc,
        enseigne=ens, cps=cps, base=base,
        nom_base=loc["nom_base"],
        famille=loc["fam"],
        designation=cps_designation.get(cps, ""),
        mfil_loc=round(mfil_loc, 1), mfil_nat=round(mfil_nat, 1),
        madh_loc=round(madh_loc, 1), madh_nat=round(madh_nat, 1),
        mlni_loc=round(mlni_loc, 1), mlni_nat=round(mlni_nat, 1),
        ecart_mlni=round(ecart_mlni, 1))

print(f"  Produits HP: {r3_n}, alertes: {dict(alert_counts['R3'])}")

# -----------------------------------------------------------------
# R4: SAISON / NOUVEL ARTICLE
# -----------------------------------------------------------------
print("\n--- R4: Saison / Nouvel Article ---")

in_target = {k for k, w in presence_26.items() if TARGET_WEEK in w}
absent_4w = {k for k in in_target if not (presence_26[k] & PREV_4W)}
new_articles = absent_4w - seen_in_25
returning = absent_4w & seen_in_25

for k in new_articles:
    add_alert("R4", "INFO", "Nouvel article (jamais vu en N-1)",
        enseigne=k[0], cps=k[1], famille=cps_famille.get(k, ""),
        designation=cps_designation.get(k[1], ""))

for k in returning:
    early = presence_26[k] & {"SEMAINE FFL S01-26", "SEMAINE FFL S02-26", "SEMAINE FFL S03-26"}
    if early:
        add_alert("R4", "WARNING", "Retour apres 4+ sem absence",
            enseigne=k[0], cps=k[1], famille=cps_famille.get(k, ""),
            designation=cps_designation.get(k[1], ""))
    else:
        add_alert("R4", "CRITIQUE", "Retour apres longue absence (depuis 2025)",
            enseigne=k[0], cps=k[1], famille=cps_famille.get(k, ""),
            designation=cps_designation.get(k[1], ""))

print(f"  Absents 4+ sem: {len(absent_4w)}, nouveaux: {len(new_articles)}, retours: {len(returning)}")
print(f"  Alertes: {dict(alert_counts['R4'])}")

# -----------------------------------------------------------------
# R5: POSITIONNEMENT CONCURRENT (agrege semaine + impact pts)
# -----------------------------------------------------------------
print("\n--- R5: Positionnement Concurrent ---")

r5_agg = defaultdict(lambda: {"idx_w": 0, "ca_idx": 0, "mlni_val": 0, "ca": 0,
                                "idx_lidl_w": 0, "ca_lidl": 0,
                                "fam": "", "ens": "", "nom_base": ""})
for row in rows_target_week:
    ca = sf(row["CA_TTC"])
    if ca <= 0:
        continue
    k = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    d = r5_agg[k]
    d["mlni_val"] += sf(row["MLNI_Val"])
    d["ca"] += ca
    d["fam"] = row.get("LIBELLE_FAMILLE", "") or d["fam"]
    d["ens"] = row["Enseigne"]
    d["nom_base"] = row.get("Nom_Base", "") or d["nom_base"]
    idx = sf(row.get("Indice_LCL_Hebdo", ""))
    if 10 < idx < 500:
        d["idx_w"] += idx * ca; d["ca_idx"] += ca
    idx_l = sf(row.get("Indice_LIDL_Hebdo", ""))
    if 10 < idx_l < 500:
        d["idx_lidl_w"] += idx_l * ca; d["ca_lidl"] += ca

for k, d in r5_agg.items():
    if d["ca"] <= 0:
        continue
    mlni = d["mlni_val"] / d["ca"] * 100
    ca_tot = ca_total_ens.get(d["ens"], 1)

    idx_val, source = None, None
    if d["ca_idx"] > 0:
        idx_val = d["idx_w"] / d["ca_idx"]
        if idx_val > 115 and mlni > 30:
            source = "LCL"
        elif idx_val > 140:
            source = "LCL"
    if d["ens"] == "NETTO" and d["ca_lidl"] > 0 and not source:
        idx_l = d["idx_lidl_w"] / d["ca_lidl"]
        if idx_l > 115 and mlni > 25:
            idx_val = idx_l; source = "LIDL"

    if source:
        imp_eur = d["ca"] * (idx_val - 100) / 100
        imp_pts = (idx_val - 100) * d["ca"] / ca_tot
        sev = "CRITIQUE" if imp_pts >= 0.01 else "WARNING"
        add_alert("R5", sev,
            f"Idx {source}={idx_val:.0f} MLNI={mlni:.1f}%",
            impact_eur=imp_eur, impact_pts=imp_pts,
            enseigne=d["ens"], cps=k[1], base=k[2],
            nom_base=d["nom_base"], famille=d["fam"],
            designation=cps_designation.get(k[1], ""),
            idx=round(idx_val, 1), mlni=round(mlni, 1))

print(f"  Alertes: {dict(alert_counts['R5'])}")

# -----------------------------------------------------------------
# R6: SANS CONCURRENT (agrege semaine)
# -----------------------------------------------------------------
print("\n--- R6: Sans Concurrent ---")

for k, d in r5_agg.items():
    if d["ca"] <= 0 or d["ca_idx"] > 0 or d["ca_lidl"] > 0:
        continue
    mlni = d["mlni_val"] / d["ca"] * 100
    fam_key = (d["ens"], d["fam"])
    fm = fam_marges.get(fam_key)
    if not fm or fm["ca"] <= 0:
        continue
    mlni_fam = fm["mlni_val"] / fm["ca"] * 100
    ecart = mlni - mlni_fam

    if ecart > 20 and mlni > 40:
        add_alert("R6", "WARNING",
            f"MLNI {mlni:.1f}% >> fam {mlni_fam:.1f}% (+{ecart:.0f}pts)",
            enseigne=d["ens"], cps=k[1], base=k[2],
            nom_base=d["nom_base"], famille=d["fam"],
            designation=cps_designation.get(k[1], ""))
    elif ecart < -20 and mlni < 10:
        add_alert("R6", "CRITIQUE",
            f"MLNI {mlni:.1f}% << fam {mlni_fam:.1f}% ({ecart:.0f}pts)",
            enseigne=d["ens"], cps=k[1], base=k[2],
            nom_base=d["nom_base"], famille=d["fam"],
            designation=cps_designation.get(k[1], ""))

print(f"  Alertes: {dict(alert_counts['R6'])}")

# -----------------------------------------------------------------
# R7: POLCO (agrege semaine)
# -----------------------------------------------------------------
print("\n--- R7: POLCO ---")

r7_agg = defaultdict(lambda: {"pvc_w": 0, "ca": 0, "nom_base": ""})
for row in rows_target_week:
    if row["Enseigne"] != "INTERMARCHE":
        continue
    k = (row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    if ca > 0:
        r7_agg[k]["pvc_w"] += pvc * ca
        r7_agg[k]["ca"] += ca
        r7_agg[k]["nom_base"] = row.get("Nom_Base", "") or r7_agg[k]["nom_base"]

for k, d in r7_agg.items():
    if d["ca"] <= 0:
        continue
    cps = k[0].lstrip("0")
    pp = polco_prices.get(cps)
    if pp is None:
        continue
    pvc = d["pvc_w"] / d["ca"]
    ecart = (pvc / pp - 1) * 100
    if abs(ecart) > 5:
        if abs(ecart) > 15: sev = "CRITIQUE"
        elif abs(ecart) > 10: sev = "WARNING"
        else: sev = "INFO"
        add_alert("R7", sev,
            f"PVC {pvc:.2f} vs POLCO {pp:.2f} ({ecart:+.1f}%)",
            enseigne="INTERMARCHE", cps=k[0], base=k[1],
            nom_base=d["nom_base"],
            designation=cps_designation.get(k[0], ""))

print(f"  Alertes: {dict(alert_counts['R7'])}")

# =================================================================
# SYNTHESE
# =================================================================
print("\n" + "=" * 60)
print("SYNTHESE S09-26")
print("=" * 60)

RULE_NAMES = {
    "R1": "Sortie Promo", "R2": "Coherence Promo/HP", "R3": "Marge Anormale HP",
    "R4": "Saison / Nouvel Article", "R5": "Positionnement Concurrent",
    "R6": "Sans Concurrent", "R7": "POLCO"
}

total = 0
for r in RULE_NAMES:
    n = sum(alert_counts[r].values())
    total += n
    print(f"  {r} ({RULE_NAMES[r]:25s}): {n:>5}  ({', '.join(f'{s}={c}' for s,c in sorted(alert_counts[r].items()))})")
print(f"\n  TOTAL: {total:,}")

# =================================================================
# GENERATE HTML REPORT
# =================================================================
print("\n" + "=" * 60)
print("GENERATION HTML...")

# Collect 27/02 detail for enrichment
date_bases = defaultdict(lambda: {"ca": 0, "rows": 0})
for row in rows_target_date:
    b = (row["Enseigne"], row["CODBAS"], row.get("Nom_Base", ""))
    date_bases[b]["ca"] += sf(row["CA_TTC"])
    date_bases[b]["rows"] += 1

html_parts = []
html_parts.append(f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Alertes Prix F&L - S09-26 - 27/02/2026</title>
<style>
:root {{
    --primary: #2D5A8A; --primary-light: #3d7ab8;
    --good: #10B981; --neutral: #F59E0B; --bad: #EF4444;
    --bg: #F1F5F9; --surface: #FFFFFF; --text: #1E293B;
    --text-muted: #64748B; --border: #E2E8F0;
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:'Segoe UI',system-ui,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
.header {{ background:linear-gradient(135deg,var(--primary),var(--primary-light)); color:white; padding:2rem; text-align:center; }}
.header h1 {{ font-size:1.8rem; margin-bottom:0.3rem; }}
.header .sub {{ opacity:0.85; font-size:0.95rem; }}
.container {{ max-width:1400px; margin:0 auto; padding:1.5rem; }}
.kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:1rem; margin:1.5rem 0; }}
.kpi {{ background:var(--surface); border-radius:10px; padding:1.2rem; text-align:center; box-shadow:0 1px 3px rgba(0,0,0,0.08); }}
.kpi .value {{ font-size:1.5rem; font-weight:700; color:var(--primary); }}
.kpi .label {{ font-size:0.8rem; color:var(--text-muted); margin-top:0.3rem; }}
.section {{ background:var(--surface); border-radius:12px; padding:1.5rem; margin-bottom:1.5rem; box-shadow:0 1px 3px rgba(0,0,0,0.08); }}
.section h2 {{ color:var(--primary); font-size:1.2rem; margin-bottom:1rem; padding-bottom:0.5rem; border-bottom:2px solid var(--bg); }}
.section h3 {{ font-size:1rem; margin:1.2rem 0 0.6rem; color:var(--text); }}
table {{ width:100%; border-collapse:collapse; font-size:0.85rem; }}
th {{ background:var(--primary); color:white; padding:0.6rem 0.5rem; text-align:left; position:sticky; top:0; }}
td {{ padding:0.5rem; border-bottom:1px solid var(--border); }}
tr:hover {{ background:#f8fafc; }}
.badge {{ font-size:0.7rem; padding:0.15rem 0.5rem; border-radius:20px; font-weight:600; display:inline-block; }}
.badge.CRITIQUE {{ background:#FEE2E2; color:#991B1B; }}
.badge.WARNING {{ background:#FEF3C7; color:#92400E; }}
.badge.INFO {{ background:#DBEAFE; color:#1E40AF; }}
.mono {{ font-family:'Cascadia Code','Consolas',monospace; font-size:0.82rem; }}
.impact-bar {{ display:inline-block; height:14px; background:var(--bad); border-radius:3px; min-width:2px; vertical-align:middle; opacity:0.7; }}
.nav {{ display:flex; gap:0.5rem; flex-wrap:wrap; margin-bottom:1.5rem; }}
.nav a {{ color:var(--primary); text-decoration:none; padding:0.4rem 0.8rem; border-radius:6px; font-size:0.85rem; font-weight:500; background:var(--surface); box-shadow:0 1px 2px rgba(0,0,0,0.06); }}
.nav a:hover {{ background:var(--bg); }}
.scroll-table {{ max-height:500px; overflow-y:auto; border:1px solid var(--border); border-radius:8px; }}
</style>
</head>
<body>
<div class="header">
    <h1>Alertes Prix F&L</h1>
    <div class="sub">Semaine S09-26 | Journee du 27/02/2026 | Hors Horticole</div>
</div>
<div class="container">
""")

# KPIs
total_critique = sum(alert_counts[r].get("CRITIQUE", 0) for r in RULE_NAMES)
total_warning = sum(alert_counts[r].get("WARNING", 0) for r in RULE_NAMES)
total_info = sum(alert_counts[r].get("INFO", 0) for r in RULE_NAMES)
impact_r5_total = sum(a["impact_pts"] for a in alerts["R5"])

html_parts.append(f"""
<div class="kpi-grid">
    <div class="kpi"><div class="value">{total:,}</div><div class="label">Alertes Total</div></div>
    <div class="kpi"><div class="value" style="color:var(--bad)">{total_critique}</div><div class="label">CRITIQUE</div></div>
    <div class="kpi"><div class="value" style="color:var(--neutral)">{total_warning}</div><div class="label">WARNING</div></div>
    <div class="kpi"><div class="value" style="color:var(--primary)">{total_info}</div><div class="label">INFO</div></div>
    <div class="kpi"><div class="value">{len(rows_target_date):,}</div><div class="label">Lignes 27/02</div></div>
    <div class="kpi"><div class="value">{impact_r5_total:.2f}</div><div class="label">Impact R5 (pts indice)</div></div>
</div>

<div class="nav">
    <a href="#r1">R1 Sortie Promo</a>
    <a href="#r2">R2 Coherence P/HP</a>
    <a href="#r3">R3 Marge HP</a>
    <a href="#r4">R4 Saison</a>
    <a href="#r5">R5 Concurrent</a>
    <a href="#r6">R6 Sans Concurrent</a>
    <a href="#r7">R7 POLCO</a>
</div>
""")

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

# --- R1 ---
r1_sorted = sorted(alerts["R1"], key=lambda a: -abs(sf(str(a.get("pvc_hp",0))) - sf(str(a.get("pvc_promo",0)))))
html_parts.append(f"""
<div class="section" id="r1">
<h2>R1 - Sortie de Promo ({len(alerts['R1'])} alertes)</h2>
<p>Produits en promo S08, sortis en S09. Hausse PVC &gt; 20% = alerte.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Enseigne</th><th>CPS</th><th>Base</th><th>Famille</th><th>Designation</th><th>PVC Promo</th><th>PVC HP</th><th>Hausse</th></tr>
""")
for a in r1_sorted:
    hausse = (sf(str(a.get("pvc_hp",0))) / sf(str(a.get("pvc_promo",1))) - 1) * 100 if sf(str(a.get("pvc_promo",0))) > 0 else 0
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{esc(a.get('enseigne',''))}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td class="mono" title="{esc(a.get('base',''))}">{esc(base_names.get(a.get('base',''), a.get('nom_base',a.get('base','')))[:18])}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:40])}</td>
<td class="mono">{a.get('pvc_promo','')}</td>
<td class="mono">{a.get('pvc_hp','')}</td>
<td class="mono" style="color:var(--bad)">+{hausse:.0f}%</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R2 ---
r2_sorted = sorted(alerts["R2"], key=lambda a: -(sf(str(a.get("pvc_hp",0)))/sf(str(a.get("pvc_promo",1)))-1)*100 if sf(str(a.get("pvc_promo",0)))>0 else 0)
html_parts.append(f"""
<div class="section" id="r2">
<h2>R2 - Coherence Promo / Hors Promo ({len(alerts['R2'])} alertes)</h2>
<p>Meme CPS en promo sur certaines bases et HP sur d'autres. Ecart PVC &gt; 15%.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Enseigne</th><th>CPS</th><th>Famille</th><th>Designation</th><th>PVC Promo</th><th>PVC HP</th><th>Ecart</th></tr>
""")
for a in r2_sorted:
    ecart = (sf(str(a.get("pvc_hp",0))) / sf(str(a.get("pvc_promo",1))) - 1) * 100 if sf(str(a.get("pvc_promo",0))) > 0 else 0
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{esc(a.get('enseigne',''))}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:40])}</td>
<td class="mono">{a.get('pvc_promo','')}</td>
<td class="mono">{a.get('pvc_hp','')}</td>
<td class="mono" style="color:var(--bad)">+{ecart:.0f}%</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R3 ---
r3_sorted = sorted(alerts["R3"], key=lambda a: a.get("ecart_mlni", 0))
html_parts.append(f"""
<div class="section" id="r3">
<h2>R3 - Marge Anormale vs National ({len(alerts['R3'])} alertes)</h2>
<p>Ecart MLNI local vs national &gt; 15 pts (hors promo). Decomposition MFIL / MADH / MLNI.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Ens.</th><th>CPS</th><th>Base</th><th>Famille</th><th>Designation</th>
<th>MFIL loc</th><th>MFIL nat</th><th>MADH loc</th><th>MADH nat</th><th>MLNI loc</th><th>MLNI nat</th><th>Ecart</th></tr>
""")
for a in r3_sorted:
    ecart = a.get("ecart_mlni", 0)
    color = "var(--bad)" if ecart < 0 else "var(--good)"
    nm = base_names.get(a.get("base",""), a.get("nom_base",""))
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{esc(a.get('enseigne','')[:5])}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td class="mono" title="{esc(nm)}">{esc(nm[:15])}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:30])}</td>
<td class="mono">{a.get('mfil_loc','-')}%</td>
<td class="mono" style="color:var(--text-muted)">{a.get('mfil_nat','-')}%</td>
<td class="mono">{a.get('madh_loc','-')}%</td>
<td class="mono" style="color:var(--text-muted)">{a.get('madh_nat','-')}%</td>
<td class="mono" style="font-weight:700">{a.get('mlni_loc','-')}%</td>
<td class="mono" style="color:var(--text-muted)">{a.get('mlni_nat','-')}%</td>
<td class="mono" style="color:{color};font-weight:700">{ecart:+.0f} pts</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R4 ---
r4_sorted = sorted(alerts["R4"], key=lambda a: (0 if a["severity"]=="CRITIQUE" else 1 if a["severity"]=="WARNING" else 2))
html_parts.append(f"""
<div class="section" id="r4">
<h2>R4 - Saison / Nouvel Article ({len(alerts['R4'])} alertes)</h2>
<p>Produits absents 4+ semaines puis presents en S09. Nouveaux = jamais vus en N-1.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Type</th><th>Enseigne</th><th>CPS</th><th>Famille</th><th>Designation</th></tr>
""")
for a in r4_sorted:
    type_txt = "Nouvel article" if a["severity"] == "INFO" else ("Retour longue abs." if a["severity"] == "CRITIQUE" else "Retour 4+ sem")
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{type_txt}</td>
<td>{esc(a.get('enseigne',''))}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:40])}</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R5 (TOP by impact pts) ---
r5_sorted = sorted(alerts["R5"], key=lambda a: -a.get("impact_pts", 0))
r5_impact_total = sum(a["impact_pts"] for a in alerts["R5"])
html_parts.append(f"""
<div class="section" id="r5">
<h2>R5 - Positionnement Concurrent ({len(alerts['R5'])} alertes, {r5_impact_total:.2f} pts indice)</h2>
<p>Croisement indice prix (&gt;115) + marge confortable (&gt;30% MLNI). Trie par impact pts d'indice.</p>
<h3>Top 50 par impact pts d'indice</h3>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Ens.</th><th>CPS</th><th>Base</th><th>Famille</th><th>Designation</th><th>Indice</th><th>MLNI</th><th>CA Hebdo</th><th>Impact pts</th><th>Impact EUR</th><th></th></tr>
""")
max_pts = r5_sorted[0]["impact_pts"] if r5_sorted else 1
for a in r5_sorted[:50]:
    bar_w = min(100, int(a["impact_pts"] / max_pts * 100))
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{esc(a.get('enseigne','')[:5])}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td class="mono" title="{esc(a.get('base',''))}">{esc(base_names.get(a.get('base',''), a.get('nom_base',a.get('base','')))[:18])}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:35])}</td>
<td class="mono" style="color:var(--bad)">{a.get('idx','')}</td>
<td class="mono">{a.get('mlni','')}%</td>
<td class="mono">{a.get('impact_eur',0):,.0f}</td>
<td class="mono" style="font-weight:700">{a['impact_pts']:.4f}</td>
<td class="mono">{a['impact_eur']:,.0f}</td>
<td><div class="impact-bar" style="width:{bar_w}px"></div></td>
</tr>""")
html_parts.append("</table></div>")

# R5 family summary
fam_r5 = defaultdict(lambda: {"pts": 0, "n": 0, "ca": 0})
for a in alerts["R5"]:
    fam_r5[a.get("famille","")]["pts"] += a["impact_pts"]
    fam_r5[a.get("famille","")]["n"] += 1
    fam_r5[a.get("famille","")]["ca"] += a["impact_eur"]

html_parts.append("""<h3>Impact par Famille</h3>
<div class="scroll-table"><table>
<tr><th>Famille</th><th>Alertes</th><th>Impact pts total</th><th>Impact EUR total</th></tr>""")
for fam, d in sorted(fam_r5.items(), key=lambda x: -x[1]["pts"])[:20]:
    html_parts.append(f"""<tr>
<td>{esc(fam)}</td>
<td class="mono">{d['n']}</td>
<td class="mono" style="font-weight:700">{d['pts']:.3f}</td>
<td class="mono">{d['ca']:,.0f} EUR</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R6 ---
r6_sorted = sorted(alerts["R6"], key=lambda a: (0 if a["severity"]=="CRITIQUE" else 1))
html_parts.append(f"""
<div class="section" id="r6">
<h2>R6 - Sans Concurrent ({len(alerts['R6'])} alertes)</h2>
<p>Produits sans indice concurrent. MLNI comparee a la famille nationale.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>Enseigne</th><th>CPS</th><th>Base</th><th>Famille</th><th>Designation</th><th>Detail</th></tr>
""")
for a in r6_sorted:
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td>{esc(a.get('enseigne',''))}</td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td class="mono" title="{esc(a.get('base',''))}">{esc(base_names.get(a.get('base',''), a.get('nom_base',a.get('base','')))[:18])}</td>
<td>{esc(a.get('famille',''))}</td>
<td>{esc(a.get('designation','')[:40])}</td>
<td>{esc(a['desc'])}</td>
</tr>""")
html_parts.append("</table></div></div>")

# --- R7 ---
r7_sorted = sorted(alerts["R7"], key=lambda a: (0 if a["severity"]=="CRITIQUE" else 1 if a["severity"]=="WARNING" else 2))
html_parts.append(f"""
<div class="section" id="r7">
<h2>R7 - POLCO ({len(alerts['R7'])} alertes)</h2>
<p>Ecart PVC vs prix contraint POLCO (&gt;5%). Fichier: {esc(latest_polco or '')}.</p>
<div class="scroll-table">
<table>
<tr><th>Sev.</th><th>CPS</th><th>Base</th><th>Designation</th><th>Detail</th></tr>
""")
for a in r7_sorted:
    html_parts.append(f"""<tr>
<td><span class="badge {a['severity']}">{a['severity']}</span></td>
<td class="mono">{esc(a.get('cps',''))}</td>
<td class="mono" title="{esc(a.get('base',''))}">{esc(base_names.get(a.get('base',''), a.get('nom_base',a.get('base','')))[:18])}</td>
<td>{esc(a.get('designation','')[:40])}</td>
<td class="mono">{esc(a['desc'])}</td>
</tr>""")
html_parts.append("</table></div></div>")

# Footer
html_parts.append(f"""
<div class="section" style="text-align:center; color:var(--text-muted); font-size:0.8rem;">
    Genere le {datetime.now().strftime('%d/%m/%Y %H:%M')} | Donnees S09-26 | Detail 27/02/2026 | Hors Horticole<br>
    Source: Indices detail Jour BASE.csv + CSV6 Operations + POLCO {esc(latest_polco or '')}
</div>
</div></body></html>""")

html_content = "\n".join(html_parts)
output_path = "D:/CD/GitHub/alertes-prix/rapport_s09_27fev.html"
with open(output_path, "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"\nHTML genere: {output_path} ({len(html_content):,} chars)")
