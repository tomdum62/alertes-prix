"""
Prototype alertes prix F&L -- Semaine S08-26 (V2)
CSV6 = operations (100% promo, a NOPCOM)
CSV7 = tout perimetre (promo + HP, a indices concurrent)
R4 = presence/absence (pas volume)
R5 = agrege par semaine (pas jour)
"""
import csv
import json
import os
from collections import defaultdict

CSV6 = "D:/D/New_Query_2026_01_26_7_48pm (6).csv"
CSV7 = "D:/D/New_Query_2026_01_26_7_48pm (7).csv"
POLCO_DIR = "D:/D/1. FICHIERS"
TARGET_WEEK = "SEMAINE FFL S08-26"
PREV_WEEK = "SEMAINE FFL S07-26"
WEEKS_LOAD = {TARGET_WEEK, PREV_WEEK}

# Weeks for R4 presence check (4 semaines avant S08)
PREV_4W = {"SEMAINE FFL S04-26", "SEMAINE FFL S05-26",
           "SEMAINE FFL S06-26", "SEMAINE FFL S07-26"}

def sf(v, d=0.0):
    try:
        return float(v) if v and v.strip() else d
    except (ValueError, TypeError):
        return d

# =================================================================
# PASS 1: CSV7 full scan for R4 (presence per week)
# =================================================================
print("=" * 60)
print("PASS 1: Scan CSV7 complet (presence par semaine)...")

presence_26 = defaultdict(set)   # (ens, cps) -> set of 2026 weeks
seen_in_25 = set()               # (ens, cps) seen in any 2025 week
cps_famille = {}                 # (ens, cps) -> famille name

# Also collect S08 data inline to avoid double-read
csv7_s08 = []
csv7_s07 = []

nat_marges = defaultdict(lambda: {"mlni_val": 0, "ca": 0, "n": 0})
fam_marges = defaultdict(lambda: {"mlni_val": 0, "ca": 0, "n": 0})

n_total = 0
with open(CSV7, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        n_total += 1
        # Exclure horticole (filiere 42)
        if row.get("CODE_FILIERE_ACHAT", "") == "42":
            continue
        w = row["Semaine_FFL"]
        ens = row["Enseigne"]
        cps = row["CODE_PRODUIT_STANDARD"]
        k = (ens, cps)
        fam = row.get("LIBELLE_FAMILLE", "")

        # R4: track presence
        if "-26" in w:
            presence_26[k].add(w)
        elif "-25" in w:
            seen_in_25.add(k)

        if fam:
            cps_famille[k] = fam

        # Collect S07/S08 data
        if w == TARGET_WEEK:
            csv7_s08.append(row)
            ca = sf(row["CA_TTC"])
            nat_marges[(ens, cps)]["mlni_val"] += sf(row["MLNI_Val"])
            nat_marges[(ens, cps)]["ca"] += ca
            nat_marges[(ens, cps)]["n"] += 1
            fam_marges[(ens, fam)]["mlni_val"] += sf(row["MLNI_Val"])
            fam_marges[(ens, fam)]["ca"] += ca
            fam_marges[(ens, fam)]["n"] += 1

print(f"  Lignes scannees: {n_total:,}")
print(f"  S08: {len(csv7_s08):,} rows")
print(f"  Produits 2026: {len(presence_26):,}")
print(f"  Produits vus en 2025: {len(seen_in_25):,}")

# =================================================================
# LOAD CSV6 (promo) for S07 + S08
# =================================================================
print("\n" + "=" * 60)
print("CHARGEMENT CSV6 (Operations = promo)...")

csv6_promo = defaultdict(lambda: {"pvc_w": 0, "ca": 0, "nopcom": "", "n": 0, "famille": ""})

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
        d["n"] += 1
        d["nopcom"] = row.get("NOPCOM", "").strip() or d["nopcom"]
        d["famille"] = row.get("LIBELLE_FAMILLE", "") or d["famille"]

promo_keys_s07 = {(k[0], k[1], k[2]) for k in csv6_promo if k[3] == PREV_WEEK}
promo_keys_s08 = {(k[0], k[1], k[2]) for k in csv6_promo if k[3] == TARGET_WEEK}
promo_cps_s08 = {(k[0], k[1]) for k in csv6_promo if k[3] == TARGET_WEEK}

print(f"  S07 promo: {len(promo_keys_s07):,} (ens,cps,base)")
print(f"  S08 promo: {len(promo_keys_s08):,}")
print(f"  Sorties promo S07->S08: {len(promo_keys_s07 - promo_keys_s08):,}")

# =================================================================
# LOAD POLCO
# =================================================================
print("\n" + "=" * 60)
print("CHARGEMENT POLCO...")

polco_files = sorted([
    f for f in os.listdir(POLCO_DIR)
    if f.startswith("PRICING_FFL_") and f.endswith(".csv")
])
latest_polco = polco_files[-1] if polco_files else None
print(f"  Fichier: {latest_polco}")

polco_prices = {}
if latest_polco:
    with open(os.path.join(POLCO_DIR, latest_polco), "r", encoding="cp1252") as f:
        for line in f:
            parts = line.strip().split(";")
            if len(parts) >= 5:
                cps = parts[2].lstrip("0")
                prix_str = parts[4].replace(",", ".")
                try:
                    prix = float(prix_str)
                except ValueError:
                    continue
                if prix > 0:
                    polco_prices[cps] = prix

print(f"  {len(polco_prices)} CPS avec prix POLCO")

# =================================================================
# APPLY RULES
# =================================================================
print("\n" + "=" * 60)
print("APPLICATION DES 7 REGLES -- S08-26")
print("=" * 60)

alerts = defaultdict(list)
alert_counts = defaultdict(lambda: defaultdict(int))

def add_alert(rule, sev, desc, **kw):
    alerts[rule].append({"severity": sev, "desc": desc, **kw})
    alert_counts[rule][sev] += 1

# -----------------------------------------------------------------
# R1: SORTIE DE PROMO
# -----------------------------------------------------------------
print("\n--- R1: Sortie de Promo ---")

sorties = promo_keys_s07 - promo_keys_s08

csv7_pvc_s08 = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for row in csv7_s08:
    k = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    csv7_pvc_s08[k]["pvc_w"] += pvc * abs(ca) if ca else 0
    csv7_pvc_s08[k]["ca"] += ca

r1_checked = 0
for k in sorties:
    pk = (*k, PREV_WEEK)
    p = csv6_promo.get(pk)
    if not p or p["ca"] <= 0:
        continue
    pvc_promo = p["pvc_w"] / p["ca"]
    hp = csv7_pvc_s08.get(k)
    if not hp or hp["ca"] <= 0:
        continue
    pvc_hp = hp["pvc_w"] / hp["ca"]
    if pvc_promo <= 0:
        continue
    r1_checked += 1

    hausse = (pvc_hp / pvc_promo - 1) * 100
    if hausse > 25:
        add_alert("R1", "CRITIQUE",
            f"+{hausse:.1f}% post-promo (>{25}%)",
            enseigne=k[0], cps=k[1], base=k[2],
            pvc_promo=round(pvc_promo, 2), pvc_hp=round(pvc_hp, 2),
            famille=csv6_promo[pk].get("famille", ""))
    elif hausse > 20:
        add_alert("R1", "WARNING",
            f"+{hausse:.1f}% post-promo (>{20}%)",
            enseigne=k[0], cps=k[1], base=k[2],
            pvc_promo=round(pvc_promo, 2), pvc_hp=round(pvc_hp, 2),
            famille=csv6_promo[pk].get("famille", ""))

print(f"  Sorties de promo: {len(sorties):,}, verifiees: {r1_checked}")
print(f"  Alertes: {dict(alert_counts['R1'])}")

# -----------------------------------------------------------------
# R2: COHERENCE PROMO / HORS PROMO
# -----------------------------------------------------------------
print("\n--- R2: Coherence Promo / Hors Promo ---")

r2_promo_pvc = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for k, d in csv6_promo.items():
    if k[3] != TARGET_WEEK or d["ca"] <= 0:
        continue
    ck = (k[0], k[1])
    r2_promo_pvc[ck]["pvc_w"] += d["pvc_w"]
    r2_promo_pvc[ck]["ca"] += d["ca"]

r2_hp_pvc = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for row in csv7_s08:
    k3 = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    if k3 in promo_keys_s08:
        continue
    ck = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"])
    if ck not in promo_cps_s08:
        continue
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    if ca > 0:
        r2_hp_pvc[ck]["pvc_w"] += pvc * ca
        r2_hp_pvc[ck]["ca"] += ca

r2_checked = 0
for ck in r2_promo_pvc:
    if ck not in r2_hp_pvc:
        continue
    p, h = r2_promo_pvc[ck], r2_hp_pvc[ck]
    if p["ca"] <= 0 or h["ca"] <= 0:
        continue
    r2_checked += 1
    pvc_p = p["pvc_w"] / p["ca"]
    pvc_h = h["pvc_w"] / h["ca"]
    if pvc_p <= 0:
        continue
    ecart = (pvc_h / pvc_p - 1) * 100
    if ecart > 15:
        sev = "CRITIQUE" if ecart > 25 else "WARNING"
        add_alert("R2", sev,
            f"HP +{ecart:.1f}% vs promo meme semaine",
            enseigne=ck[0], cps=ck[1],
            pvc_promo=round(pvc_p, 2), pvc_hp=round(pvc_h, 2),
            famille=cps_famille.get(ck, ""))

print(f"  CPS avec promo+HP: {r2_checked}")
print(f"  Alertes: {dict(alert_counts['R2'])}")

# -----------------------------------------------------------------
# R3: MARGE ANORMALE HORS PROMO
# -----------------------------------------------------------------
print("\n--- R3: Marge Anormale (HP) ---")

r3_checked = 0
for row in csv7_s08:
    k3 = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    if k3 in promo_keys_s08:
        continue
    mlni_taux = sf(row["MLNI_Taux"])
    ca = sf(row["CA_TTC"])
    if ca <= 0:
        continue
    r3_checked += 1
    if mlni_taux >= 10:
        continue

    k_nat = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"])
    nat = nat_marges.get(k_nat)
    mlni_nat = (nat["mlni_val"] / nat["ca"] * 100) if nat and nat["ca"] > 0 else None
    ecart_nat = (mlni_taux - mlni_nat) if mlni_nat is not None else None

    if mlni_taux < 0:
        sev, desc = "CRITIQUE", f"MLNI {mlni_taux:.1f}% negative HP"
    elif mlni_taux < 5:
        sev, desc = "CRITIQUE", f"MLNI {mlni_taux:.1f}% tres faible HP"
    else:
        sev, desc = "WARNING", f"MLNI {mlni_taux:.1f}% < 10% HP"

    if ecart_nat is not None and ecart_nat < -10:
        desc += f" (vs nat {mlni_nat:.1f}%, ecart {ecart_nat:+.0f}pts)"
        sev = "CRITIQUE"

    add_alert("R3", sev, desc,
        enseigne=row["Enseigne"], cps=row["CODE_PRODUIT_STANDARD"],
        base=row["CODBAS"], famille=row.get("LIBELLE_FAMILLE", ""),
        mlni=round(mlni_taux, 1))

print(f"  Lignes HP: {r3_checked}")
print(f"  Alertes: {dict(alert_counts['R3'])}")

# -----------------------------------------------------------------
# R4: ENTREE EN SAISON / NOUVEL ARTICLE (presence/absence)
# Absent 4+ semaines avant S08 et present en S08
# -----------------------------------------------------------------
print("\n--- R4: Entree en Saison / Nouvel Article ---")

in_s08 = {k for k, weeks in presence_26.items() if TARGET_WEEK in weeks}
absent_4w = set()
for k in in_s08:
    if not (presence_26[k] & PREV_4W):
        absent_4w.add(k)

new_articles = absent_4w - seen_in_25
returning = absent_4w & seen_in_25

for k in new_articles:
    fam = cps_famille.get(k, "")
    add_alert("R4", "INFO",
        f"Nouvel article (jamais vu en N-1)",
        enseigne=k[0], cps=k[1], famille=fam)

for k in returning:
    fam = cps_famille.get(k, "")
    # Check how long absent: was it in S01-S03?
    early = presence_26[k] & {"SEMAINE FFL S01-26", "SEMAINE FFL S02-26", "SEMAINE FFL S03-26"}
    if early:
        add_alert("R4", "WARNING",
            f"Retour apres absence 4+ sem (vu en debut 2026)",
            enseigne=k[0], cps=k[1], famille=fam)
    else:
        add_alert("R4", "CRITIQUE",
            f"Retour apres longue absence (absent depuis 2025)",
            enseigne=k[0], cps=k[1], famille=fam)

print(f"  Produits en S08: {len(in_s08)}, absents 4+ sem: {len(absent_4w)}")
print(f"  Nouveaux articles: {len(new_articles)}")
print(f"  Retours (entree saison): {len(returning)}")
print(f"  Alertes: {dict(alert_counts['R4'])}")

# -----------------------------------------------------------------
# R5: POSITIONNEMENT CONCURRENT -- AGREGE PAR SEMAINE
# On agrege par (ens, cps, base) sur toute la semaine S08
# au lieu de generer une alerte par jour
# -----------------------------------------------------------------
print("\n--- R5: Positionnement Concurrent (agrege semaine) ---")

# Aggregate S08 by (ens, cps, base)
r5_agg = defaultdict(lambda: {"idx_lcl_w": 0, "ca_lcl": 0,
                                "idx_lidl_w": 0, "ca_lidl": 0,
                                "mlni_val": 0, "ca": 0, "fam": ""})
for row in csv7_s08:
    ca = sf(row["CA_TTC"])
    if ca <= 0:
        continue
    k = (row["Enseigne"], row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    d = r5_agg[k]
    d["mlni_val"] += sf(row["MLNI_Val"])
    d["ca"] += ca
    d["fam"] = row.get("LIBELLE_FAMILLE", "") or d["fam"]

    idx_lcl = sf(row.get("Indice_LCL_Hebdo", ""))
    if 10 < idx_lcl < 500:
        d["idx_lcl_w"] += idx_lcl * ca
        d["ca_lcl"] += ca

    idx_lidl = sf(row.get("Indice_LIDL_Hebdo", ""))
    if 10 < idx_lidl < 500:
        d["idx_lidl_w"] += idx_lidl * ca
        d["ca_lidl"] += ca

r5_with_idx = 0
for k, d in r5_agg.items():
    if d["ca"] <= 0:
        continue
    mlni_taux = d["mlni_val"] / d["ca"] * 100

    # LCL (ITM)
    if d["ca_lcl"] > 0:
        idx_lcl = d["idx_lcl_w"] / d["ca_lcl"]
        r5_with_idx += 1

        if idx_lcl > 115 and mlni_taux > 30:
            sev = "CRITIQUE" if idx_lcl > 125 and mlni_taux > 35 else "WARNING"
            add_alert("R5", sev,
                f"Idx LCL={idx_lcl:.0f} + MLNI={mlni_taux:.1f}% (sem.)",
                enseigne=k[0], cps=k[1], base=k[2], famille=d["fam"])
        elif idx_lcl > 140:
            add_alert("R5", "WARNING",
                f"Idx LCL={idx_lcl:.0f} (>40% plus cher, sem.)",
                enseigne=k[0], cps=k[1], base=k[2], famille=d["fam"])

    # LIDL (NETTO)
    if k[0] == "NETTO" and d["ca_lidl"] > 0:
        idx_lidl = d["idx_lidl_w"] / d["ca_lidl"]
        if idx_lidl > 115 and mlni_taux > 25:
            add_alert("R5", "WARNING",
                f"NETTO Idx LIDL={idx_lidl:.0f} + MLNI={mlni_taux:.1f}%",
                enseigne="NETTO", cps=k[1], base=k[2], famille=d["fam"])

print(f"  Produits agreges: {len(r5_agg):,}, avec indice: {r5_with_idx}")
print(f"  Alertes: {dict(alert_counts['R5'])}")

# -----------------------------------------------------------------
# R6: SANS CONCURRENT -- agrege par semaine aussi
# -----------------------------------------------------------------
print("\n--- R6: Sans Concurrent (agrege semaine) ---")

r6_checked = 0
for k, d in r5_agg.items():
    if d["ca"] <= 0:
        continue
    # Sans concurrent = pas d'indice LCL ni LIDL
    if d["ca_lcl"] > 0 or d["ca_lidl"] > 0:
        continue
    r6_checked += 1

    mlni_taux = d["mlni_val"] / d["ca"] * 100
    fam_key = (k[0], d["fam"])
    fm = fam_marges.get(fam_key)
    if not fm or fm["ca"] <= 0:
        continue
    mlni_fam = fm["mlni_val"] / fm["ca"] * 100
    ecart = mlni_taux - mlni_fam

    if ecart > 20 and mlni_taux > 40:
        add_alert("R6", "WARNING",
            f"MLNI {mlni_taux:.1f}% >> fam {mlni_fam:.1f}% (+{ecart:.0f}pts, sans conc.)",
            enseigne=k[0], cps=k[1], base=k[2], famille=d["fam"])
    elif ecart < -20 and mlni_taux < 10:
        add_alert("R6", "CRITIQUE",
            f"MLNI {mlni_taux:.1f}% << fam {mlni_fam:.1f}% ({ecart:.0f}pts, sans conc.)",
            enseigne=k[0], cps=k[1], base=k[2], famille=d["fam"])

print(f"  Produits sans concurrent: {r6_checked}")
print(f"  Alertes: {dict(alert_counts['R6'])}")

# -----------------------------------------------------------------
# R7: POLCO -- agrege par semaine (1 alerte par CPS x base)
# -----------------------------------------------------------------
print("\n--- R7: POLCO ---")

r7_agg = defaultdict(lambda: {"pvc_w": 0, "ca": 0})
for row in csv7_s08:
    if row["Enseigne"] != "INTERMARCHE":
        continue
    k = (row["CODE_PRODUIT_STANDARD"], row["CODBAS"])
    ca = sf(row["CA_TTC"])
    pvc = sf(row["PVC_Moyen_Pondere"])
    if ca > 0:
        r7_agg[k]["pvc_w"] += pvc * ca
        r7_agg[k]["ca"] += ca

r7_matched = 0
for k, d in r7_agg.items():
    if d["ca"] <= 0:
        continue
    cps = k[0].lstrip("0")
    polco_prix = polco_prices.get(cps)
    if polco_prix is None:
        continue
    r7_matched += 1

    pvc = d["pvc_w"] / d["ca"]
    ecart = (pvc / polco_prix - 1) * 100

    if abs(ecart) > 5:
        if abs(ecart) > 15:
            sev = "CRITIQUE"
        elif abs(ecart) > 10:
            sev = "WARNING"
        else:
            sev = "INFO"
        direction = "au-dessus" if ecart > 0 else "en-dessous"
        add_alert("R7", sev,
            f"PVC {pvc:.2f} vs POLCO {polco_prix:.2f} ({ecart:+.1f}%, {direction})",
            enseigne="INTERMARCHE", cps=k[0], base=k[1])

print(f"  CPS x Base matchees POLCO: {r7_matched}")
print(f"  Alertes: {dict(alert_counts['R7'])}")

# =================================================================
# SYNTHESE
# =================================================================
print("\n" + "=" * 60)
print("SYNTHESE PROTOTYPE S08-26 (V2)")
print("=" * 60)

RULE_NAMES = {
    "R1": "Sortie Promo",
    "R2": "Coherence Promo/HP",
    "R3": "Marge Anormale HP",
    "R4": "Saison / Nouvel Article",
    "R5": "Positionnement Concurrent",
    "R6": "Sans Concurrent",
    "R7": "POLCO",
}

total = 0
for rule in ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]:
    n = sum(alert_counts[rule].values())
    total += n
    sev_str = ", ".join(f"{s}={c}" for s, c in sorted(alert_counts[rule].items()))
    print(f"  {rule} ({RULE_NAMES[rule]:25s}): {n:>6}  ({sev_str})")

print(f"\n  TOTAL: {total:,} alertes")

if total > 5000:
    print(f"\n  /!\\ {total:,} alertes = PAS ACTIONNABLE, resserrer les seuils")
elif total > 1000:
    print(f"\n  /!\\ {total:,} alertes = volume eleve, prioriser par CA/tonnage")
elif total > 200:
    print(f"\n  OK {total:,} alertes = volume gerable avec priorisation")
else:
    print(f"\n  OK {total:,} alertes = volume gerable")

# Examples
print("\n" + "=" * 60)
print("EXEMPLES (5 par regle)")
print("=" * 60)
for rule in ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]:
    print(f"\n--- {rule}: {RULE_NAMES[rule]} ---")
    for a in alerts[rule][:5]:
        print(f"  [{a['severity']}] {a['desc']}")
        d = {k: v for k, v in a.items() if k not in ("severity", "desc")}
        if d:
            print(f"    {d}")
    if not alerts[rule]:
        print("  (aucune alerte)")

# Save
output = {
    "semaine": TARGET_WEEK,
    "total": total,
    "rules": {}
}
for rule in ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]:
    output["rules"][rule] = {
        "name": RULE_NAMES[rule],
        "total": sum(alert_counts[rule].values()),
        "severities": dict(alert_counts[rule]),
        "examples": alerts[rule][:10]
    }

with open("D:/CD/GitHub/alertes-prix/prototype_results_s08.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"\nSauvegarde: prototype_results_s08.json")
