"""Make synthetic South African bank data: one transactions CSV per day, plus reference files.

Everything here is invented. The data is deliberately messy (mixed date and amount formats,
province spellings, duplicates, broken rows) because that is what the silver layer has to fix.
Same seed -> same data.
"""
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
N_CUSTOMERS = 4000
START, END = "2026-06-01", "2026-11-30"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

PROVINCES = {  # name: (share of customers, messy spellings)
    "Gauteng": (0.34, ["GP", "gauteng", "Gauteng "]),
    "Western Cape": (0.17, ["WC", "western cape", "W Cape"]),
    "KwaZulu-Natal": (0.18, ["KZN", "Kwazulu Natal", "KwaZulu-Natal "]),
    "Eastern Cape": (0.09, ["EC", "eastern cape", "E Cape"]),
    "Limpopo": (0.06, ["LP", "limpopo", "Limpopo "]),
    "Mpumalanga": (0.06, ["MP", "mpumalanga", "Mpumalanga "]),
    "North West": (0.04, ["NW", "north west", "North-West"]),
    "Free State": (0.04, ["FS", "free state", "Freestate"]),
    "Northern Cape": (0.02, ["NC", "northern cape", "N Cape"]),
}
# category: (share of card purchases, typical amount in rand, spread, share done online)
CATEGORIES = {
    "Groceries": (0.34, 320, 0.8, 0.06),
    "Fuel": (0.12, 620, 0.4, 0.00),
    "Fast food": (0.17, 130, 0.5, 0.25),
    "Clothing": (0.08, 520, 0.7, 0.25),
    "Airtime and data": (0.13, 60, 0.7, 0.80),
    "Electronics": (0.03, 1900, 0.9, 0.45),
    "Pharmacy": (0.07, 210, 0.7, 0.05),
    "Entertainment": (0.06, 190, 0.6, 0.70),
}
NAME_PARTS = {
    "Groceries": ["Mzansi Fresh", "Kasi Grocer", "Baobab Foods", "Umhlaba Market", "Protea Pantry"],
    "Fuel": ["Karoo Fuel", "N1 Energy", "Highveld Petroleum"],
    "Fast food": ["Shisa Corner", "Bunny Chow Bros", "Kota King", "Peri Palace"],
    "Clothing": ["Ndebele Threads", "Jozi Wear", "Cape Cotton"],
    "Airtime and data": ["TopUp Mzansi", "DataNow SA"],
    "Electronics": ["Volt City", "Gadget Lapa"],
    "Pharmacy": ["Aloe Pharmacy", "Impilo Health"],
    "Entertainment": ["Lekker Stream", "Ster Bioscope", "PlayLapa Games"],
}


def main():
    rng = np.random.default_rng(SEED)
    days = pd.date_range(START, END)
    n_days = len(days)
    prov = np.array(list(PROVINCES))
    prov_p = np.array([v[0] for v in PROVINCES.values()])

    # ---------- customers and accounts ----------
    n = N_CUSTOMERS
    segment = rng.choice(["Student", "Everyday", "Professional", "Private"], n, p=[0.17, 0.52, 0.25, 0.06])
    base = pd.Series(segment).map({"Student": 3500, "Everyday": 11000, "Professional": 34000, "Private": 95000}).to_numpy()
    income = np.round(base * rng.lognormal(0, 0.3, n), -2)
    home = rng.choice(len(prov), n, p=prov_p)
    age = np.where(segment == "Student", rng.integers(18, 26, n), rng.integers(22, 78, n))
    joined = pd.Timestamp("2026-05-31") - pd.to_timedelta(rng.integers(30, 4000, n), unit="D")
    cust_id = np.array([f"C{i:05d}" for i in range(1, n + 1)])
    acc_id = np.array([f"A{i:06d}" for i in rng.permutation(np.arange(100000, 100000 + n))])

    # ---------- merchants ----------
    m_rows = []
    for cat, names in NAME_PARTS.items():
        for name in names:
            for p in prov:
                m_rows.append((name, cat, p))
    merchants = pd.DataFrame(m_rows, columns=["brand", "category", "province"])
    merchants.insert(0, "merchant_id", [f"M{i:04d}" for i in range(1, len(merchants) + 1)])
    merchants["merchant_name"] = merchants.brand + " " + merchants.province
    lookup = {k: g.merchant_id.to_numpy() for k, g in merchants.groupby(["category", "province"])}

    # ---------- where each customer is each day (home, or away on a trip) ----------
    where = np.repeat(home[:, None], n_days, axis=1)
    for c in np.repeat(np.arange(n), rng.poisson(0.7, n)):
        s, length = rng.integers(0, n_days), rng.integers(2, 9)
        where[c, s:s + length] = rng.choice(len(prov), p=prov_p)

    # ---------- everyday spending ----------
    dom = days.day.to_numpy()
    factor = np.where((dom >= 25) | (dom <= 4), 1.45, np.where(dom >= 17, 0.75, 0.95))
    factor = factor * np.where(days.day_of_week >= 4, 1.2, 0.93)
    factor[days == "2026-11-27"] *= 1.9  # Black Friday
    rate = pd.Series(segment).map({"Student": 0.45, "Everyday": 0.6, "Professional": 0.95, "Private": 1.2}).to_numpy()
    rate = rate * rng.lognormal(0, 0.35, n)
    counts = rng.poisson(rate[:, None] * factor[None, :])
    c_ix, d_ix = np.nonzero(counts)
    rep = counts[c_ix, d_ix]
    c_ix, d_ix = np.repeat(c_ix, rep), np.repeat(d_ix, rep)
    k = len(c_ix)
    hour_p = np.array([4, 2, 1, 1, 2, 5, 16, 32, 42, 48, 54, 60, 68, 64, 58, 60, 68, 78, 74, 58, 40, 26, 15, 8], float)
    secs = rng.choice(24, k, p=hour_p / hour_p.sum()) * 3600 + rng.integers(0, 3600, k)
    kind = rng.choice(["CARD", "ATM", "EFT"], k, p=[0.80, 0.08, 0.12])
    cats = np.array(list(CATEGORIES))
    cat = rng.choice(len(cats), k, p=np.array([v[0] for v in CATEGORIES.values()]))
    med, sig, online_p = (np.array([v[i] for v in CATEGORIES.values()])[cat] for i in (1, 2, 3))
    scale = (income / 15000) ** 0.45
    amount = med * scale[c_ix] * rng.lognormal(0, sig)
    channel = np.where(kind == "CARD", np.where(rng.random(k) < online_p, "ONLINE", "POS"), kind)
    amount = np.where(kind == "ATM", np.maximum(1, np.round(rng.lognormal(np.log(600), 0.6, k) * scale[c_ix] / 100)) * 100, amount)
    amount = np.where(kind == "EFT", rng.lognormal(np.log(650), 0.9, k) * scale[c_ix], amount)
    p_ix = where[c_ix, d_ix]
    # Some card machines are registered at a head office, so the province on the record is wrong.
    wrong = (channel == "POS") & (rng.random(k) < 0.0006)
    p_ix = np.where(wrong, 0, p_ix)
    # Merchants are listed category -> brand -> province, so the row number can be worked out directly.
    n_brands = np.array([len(NAME_PARTS[x]) for x in cats])
    first = np.concatenate([[0], np.cumsum(n_brands)[:-1]]) * len(prov)
    m_ix = first[cat] + (rng.random(k) * n_brands[cat]).astype(int) * len(prov) + p_ix
    merch = np.where(kind == "CARD", merchants.merchant_id.to_numpy().astype(str)[m_ix], "")
    # Each customer pays the same few people, and sometimes someone new.
    benef = np.where(kind == "EFT", np.where(rng.random(k) < 0.88,
                     [f"B{c:05d}{j}" for c, j in zip(c_ix, rng.integers(0, 6, k))],
                     [f"BX{x:07d}" for x in rng.integers(0, 10**7, k)]), "")
    tx = pd.DataFrame(dict(c=c_ix, ts=days.to_numpy()[d_ix] + pd.to_timedelta(secs, unit="s"), channel=channel,
                           direction="DEBIT", amount=amount, merchant_id=merch, beneficiary_id=benef,
                           province=prov[p_ix], fraud=""))

    # ---------- salaries and debit orders ----------
    extra = []
    payday = rng.choice([15, 25, 25, 25, 28], n)
    for m in pd.period_range(START, END, freq="M"):
        extra.append(pd.DataFrame(dict(c=np.arange(n), ts=[m.start_time + pd.Timedelta(days=int(p) - 1, hours=3) for p in payday],
                     channel="SALARY", direction="CREDIT", amount=income, merchant_id="", beneficiary_id="", province="", fraud="")))
    n_do = rng.integers(1, 6, n)
    do_c = np.repeat(np.arange(n), n_do)
    do_amt = np.repeat(income, n_do) * rng.uniform(0.01, 0.09, len(do_c))
    for m in pd.period_range(START, END, freq="M"):
        extra.append(pd.DataFrame(dict(c=do_c, ts=m.start_time + pd.Timedelta(hours=4), channel="DEBIT_ORDER", direction="DEBIT",
                     amount=do_amt, merchant_id="", beneficiary_id=[f"DO{c:05d}{i % 7}" for i, c in enumerate(do_c)], province="", fraud="")))

    # Keep people roughly within their means: everyday spending plus debit orders is 60-100% of income.
    months = n_days / 30.4
    fixed = np.bincount(do_c, weights=do_amt, minlength=n)
    everyday = np.bincount(tx.c, weights=tx.amount, minlength=n) / months
    room = np.maximum(income * rng.uniform(0.6, 1.0, n) - fixed, income * 0.2)
    tx["amount"] *= np.minimum(1, room / np.maximum(everyday, 1))[tx.c]
    cash = tx.channel == "ATM"
    tx.loc[cash, "amount"] = np.maximum(1, np.round(tx.amount[cash] / 50)) * 50

    # ---------- fraud, and innocent behaviour that looks like it ----------
    rows = []
    online_m = np.concatenate([lookup[("Airtime and data", p)] for p in prov] + [lookup[("Entertainment", p)] for p in prov])
    elec = np.concatenate([lookup[("Electronics", p)] for p in prov])

    def add(c, ts, ch, amt, m="", b="", p="", f=""):
        rows.append((c, ts, ch, "DEBIT", amt, m, b, p, f))

    def moment(h0, h1):
        return days[int(rng.integers(20, n_days - 2))] + pd.Timedelta(hours=int(rng.integers(h0, h1)), seconds=int(rng.integers(0, 3600)))

    for _ in range(130):  # card testing: tiny online payments, then a big one
        c, t, hp = int(rng.integers(n)), moment(0, 24), prov[int(rng.integers(len(prov)))]
        for _ in range(int(rng.integers(3, 9))):
            t += pd.Timedelta(seconds=int(rng.integers(20, 150)))
            add(c, t, "ONLINE", rng.uniform(2, 40), rng.choice(online_m), p=hp, f="card_testing")
        for _ in range(int(rng.integers(1, 4))):
            t += pd.Timedelta(minutes=int(rng.integers(2, 25)))
            add(c, t, "ONLINE", rng.uniform(1500, 14000), rng.choice(elec), p=hp, f="card_testing")
    for _ in range(150):  # cloned card: used in person far from where the customer is
        c, t = int(rng.integers(n)), moment(8, 21)
        here = where[c, (t.normalize() - days[0]).days]
        far = int(rng.choice([i for i in range(len(prov)) if i != here]))
        for _ in range(int(rng.integers(1, 5))):
            t += pd.Timedelta(minutes=int(rng.integers(4, 40)))
            g = rng.choice(["Electronics", "Clothing", "Groceries", "Fuel"])
            add(c, t, "POS", rng.uniform(300, 6500), rng.choice(lookup[(g, prov[far])]), p=prov[far], f="cloned_card")
    for _ in range(110):  # account takeover: night-time EFTs to a brand-new beneficiary
        c, t, payee = int(rng.integers(n)), moment(0, 5), f"BX{int(rng.integers(0, 10**7)):07d}"
        for _ in range(int(rng.integers(2, 6))):
            t += pd.Timedelta(minutes=int(rng.integers(1, 9)))
            add(c, t, "EFT", min(income[c] * rng.uniform(0.1, 0.5), 50000), b=payee, p=prov[home[c]], f="account_takeover")
    for _ in range(160):  # quiet fraud: one ordinary-looking online purchase. Hard to catch on purpose.
        c, t = int(rng.integers(n)), moment(7, 23)
        add(c, t, "ONLINE", rng.uniform(150, 2500), rng.choice(online_m), p=prov[home[c]], f="stolen_card_details")
    for _ in range(90):  # innocent: a burst of small in-game purchases
        c, t = int(rng.integers(n)), moment(14, 23)
        for _ in range(int(rng.integers(3, 8))):
            t += pd.Timedelta(seconds=int(rng.integers(40, 260)))
            add(c, t, "ONLINE", rng.uniform(10, 49), rng.choice(online_m), p=prov[home[c]])
    for _ in range(60):  # innocent: paying someone new late at night in more than one go
        c, t, payee = int(rng.integers(n)), moment(0, 5), f"BX{int(rng.integers(0, 10**7)):07d}"
        for _ in range(int(rng.integers(1, 4))):
            t += pd.Timedelta(minutes=int(rng.integers(1, 15)))
            add(c, t, "EFT", income[c] * rng.uniform(0.02, 0.2), b=payee, p=prov[home[c]])
    for _ in range(500):  # innocent: a planned big purchase
        c, t = int(rng.integers(n)), moment(9, 19)
        p = prov[where[c, (t.normalize() - days[0]).days]]
        add(c, t, rng.choice(["POS", "ONLINE"]), min(income[c] * rng.uniform(0.15, 0.7), 45000), rng.choice(lookup[("Electronics", p)]), p=p)
    extra.append(pd.DataFrame(rows, columns=["c", "ts", "channel", "direction", "amount", "merchant_id", "beneficiary_id", "province", "fraud"]))

    tx = pd.concat([tx, *extra], ignore_index=True)
    tx["ts"] = tx.ts.astype("datetime64[s]")
    tx = tx[(tx.ts >= START) & (tx.ts < days[-1] + pd.Timedelta(days=1))]
    tx = tx.sort_values(["ts", "c"], kind="stable").reset_index(drop=True)
    k = len(tx)
    tx["transaction_id"] = [f"T{i:08d}" for i in range(1, k + 1)]
    tx["account_id"] = acc_id[tx.c]
    tx["amount"] = np.maximum(tx.amount.round(2), 1)
    declined = (tx.direction == "DEBIT") & (tx.fraud == "") & (rng.random(k) < 0.018)
    tx["status"] = np.where(declined, "DECLINED", "APPROVED")

    # ---------- fraud reports arrive later, like in real life ----------
    fr = tx.loc[tx.fraud != "", ["transaction_id", "ts", "fraud"]]
    reports = pd.DataFrame(dict(transaction_id=fr.transaction_id, fraud_type=fr.fraud,
                                reported_date=(fr.ts.dt.normalize() + pd.to_timedelta(rng.integers(0, 22, len(fr)), unit="D")).dt.strftime("%Y-%m-%d")))

    # ---------- now make it messy ----------
    out = tx[["transaction_id", "account_id", "ts", "channel", "direction", "amount", "merchant_id", "beneficiary_id", "province", "status"]].copy()
    file_day = out.ts.dt.normalize()
    slash_days = set(rng.choice(days.strftime("%Y-%m-%d"), 25, replace=False))  # one source system uses DD/MM/YYYY
    is_slash = file_day.dt.strftime("%Y-%m-%d").isin(slash_days)
    out["transaction_ts"] = np.where(is_slash, out.ts.dt.strftime("%d/%m/%Y %H:%M:%S"), out.ts.dt.strftime("%Y-%m-%d %H:%M:%S"))
    style, plain = rng.random(k), out.amount.map("{:.2f}".format)
    out["amount"] = np.where(style < 0.02, out.amount.map(lambda a: "R " + f"{a:,.2f}".replace(",", " ")),
                             np.where(style < 0.04, plain.str.replace(".", ",", regex=False), plain))
    pick, var = rng.random(k) < 0.08, rng.integers(0, 3, k)
    out["province"] = [PROVINCES[p][1][v] if (m and p) else p for p, m, v in zip(out.province, pick, var)]
    card = out.merchant_id != ""
    lost_merchant = card & (rng.random(k) < 0.003)
    out.loc[lost_merchant, "merchant_id"] = ""
    broken = rng.random(k) < 0.0004
    broken &= ~tx.fraud.ne("").to_numpy()
    half = rng.random(k) < 0.5
    out.loc[broken & half, "amount"] = "ERR"
    out.loc[broken & ~half, "account_id"] = ""
    out["file_day"] = file_day
    dup = out[rng.random(k) < 0.005].copy()  # the source resends some rows in the next day's file
    dup["file_day"] = (dup.file_day + pd.Timedelta(days=1)).clip(upper=days[-1])
    out = pd.concat([out, dup], ignore_index=True)

    # ---------- write ----------
    if RAW.exists():
        shutil.rmtree(RAW)
    (RAW / "transactions").mkdir(parents=True)
    cols = ["transaction_id", "account_id", "transaction_ts", "channel", "direction", "amount", "merchant_id", "beneficiary_id", "province", "status"]
    for day, g in out.groupby("file_day"):
        g[cols].to_csv(RAW / "transactions" / f"transactions_{day:%Y-%m-%d}.csv", index=False)
    pd.DataFrame(dict(customer_id=cust_id, segment=segment, age=age, home_province=prov[home], monthly_income=income,
                      joined_date=joined.strftime("%Y-%m-%d"))).to_csv(RAW / "customers.csv", index=False)
    pd.DataFrame(dict(account_id=acc_id, customer_id=cust_id, account_type=np.where(segment == "Student", "Student", "Cheque"))
                 ).to_csv(RAW / "accounts.csv", index=False)
    merchants[["merchant_id", "merchant_name", "brand", "category", "province"]].to_csv(RAW / "merchants.csv", index=False)
    reports.to_csv(RAW / "fraud_reports.csv", index=False)
    # The answer key: lets us prove the pipeline removed exactly what it should have.
    manifest = dict(rows_written=len(out), real_transactions=k, duplicates=len(dup), broken=int(broken.sum()), fraud_transactions=len(reports))
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(manifest)


if __name__ == "__main__":
    main()
