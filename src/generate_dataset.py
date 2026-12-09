"""
Generative AI and Coding Assistance Acknowledgement:
I acknowledge the use of Claude (Anthropic, https://www.anthropic.com/) and ChatGPT (OpenAI, https://chatgpt.com/)
to assist with code explanation, correction, debugging and review.
I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.


generate_dataset.py - This synthetic transactions.csv was made for the project instead of manually creating it. IBM dataset was used as inspiration

The fixed seed means everyone who runs it gets the identical file (repeatable results for the report).

The company is intentionally made small to make it realistic: one store, one bank account.
Instead of random numbers, every row comes from a SCENARIO with a known
outcome, so that the monitor and risk analyzer can be evaluated against the truth.

The design is based on public transaction datasets (IBM AML: timestamp, payment
format, amount, laundering label; PaySim: type, amount, balances, fraud flag):
    time           - timestamp (for unusual times)
    payment_method - "Payment Format" / "type"
    direction      - money in or out of the business
    pay_source_recipient/counterparty   - who the money came from / went to
    reference      - links a sale to its bank or an invoice to
                      its payment (duplicates share a reference)
    scenario / expected_outcome - our ground truth for evaluation 
Our own extra column is expected_amount, which should show the risk rules.

The three scenarios added to the original dataset (amounts are the constants below):
    legit_instalment      a supplier invoice paid in two instalments with the same
                          reference (NOT a duplicate)                  -> satisfied
    cash_count_error      the day's cash sales are recorded in full, but the deposit
                          is a little short (expected amount stays the full
                          sales figure)                                -> review
    supplier_overpayment  an invoice paid for more than it was worth   -> investigate
They use their own random generator (rng_new), so every row that existed before
keeps exactly the same values.

"""





import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path
import math

SEED = 42
START, END = date(2026, 1, 1), date(2026, 3, 31)
CARD_FEE_RATE = 0.015           # normal processor fee, already in expected_amount
APPROVAL_LIMIT = 500_000        # transfers above this need manager approval

LARGE_AMT_LIMIT = 2_000_000     # the monitor treats a single amount above this as large
OPENING_HOUR = 7 * 60           # the monitor's business hours, in minutes after midnight
CLOSING_HOUR = 22 * 60          # 22:00
NEAR_APPROVAL_LIMIT_RATIO = 0.90  # the monitor treats 90%-100% of the approval limit as "just under"
MIN_SPLIT_COUNT = 2             # the monitor flags this many near-limit transfers in a day

NEW_SCENARIO_COUNT = 3          # how many times each added scenario appears
INSTALMENT_INVOICE = 200000    # supplier invoice that is paid in two instalments
INSTALMENT_AMOUNT = 100000     # each instalment
CASH_RECORDED = 160000          # cash sales recorded for the day
CASH_DEPOSITED = 159500         # cash actually deposited (500 short)
OVERPAY_INVOICE = 280000        # the invoice
OVERPAY_PAID = 296000           # what was actually paid (16,000 too much)



FIELDS = [
    "transaction_id", "date", "time", "transaction_type", "payment_method",
    "direction", "pay_source_recipient", "reference", "amount", "expected_amount",
    "description", "recorded_by", "scenario", "expected_outcome","approval_required"
]

# every scenario that is allowed in the dataset (a misspelt one is caught by check_dataset)
KNOWN_SCENARIOS = {
    "normal", "fee_difference", "unexplained_shortfall", "duplicate_payment",
    "unmatched_payment", "large_transfer", "off_hours_transfer", "structuring",
    "unauthorized_refund", "legit_instalment", "cash_count_error", "supplier_overpayment",
}

OUTCOME = {"normal": "satisfied", "legit_instalment": "satisfied",
           "fee_difference": "review", "cash_count_error": "review",
           "supplier_overpayment": "investigate"}   # all else: investigate

SUPPLIERS = {                    
    "Apple_LTD": (120000, 30000),
    "Side_Quest_electronics": (200000, 40000),
    "Argos": (90000, 20000),
    "Keele_Gadgets": (70000, 15000),
    "Anees_Mobiles": (25000, 6000),
    "Nokia_Retails": (18000, 4000),
}

rng = random.Random(SEED) # we use this so that everyone who runs this gets the identical file (repeatable results for the report).
rng_new = random.Random(SEED + 1) # for the new scenarios (a separate generator, so the original rows do not change)
rows = []
counters = {"SINV": 0, "REF": 0, "TRF": 0} # store the last used number for each reference type, so that we can generate unique references.

# - help
def money(value):
    return round(value, 2)


def clock(start_hour, end_hour,source = None):
    source = source or rng
    
    minutes = source.randint(int(start_hour * 60), int(end_hour * 60) - 1)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def next_business_day(day):
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def business_day_on_or_after(day):
    """The same day if it is a weekday, otherwise the following Monday."""
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def next_ref(prefix):
    counters[prefix] += 1
    return f"{prefix}-{counters[prefix]:04d}"


def add(day, time, ttype, method, direction, counterparty, ref, amount,
        expected, description, by, scenario="normal"):
    rows.append({
        "date": day.isoformat(), "time": time, "transaction_type": ttype,
        "payment_method": method, "direction": direction,
        "pay_source_recipient": counterparty, "reference": ref,
        "amount": f"{money(amount):.2f}", "expected_amount": f"{money(expected):.2f}",
        "description": description, "recorded_by": by, "scenario": scenario,
        "expected_outcome": OUTCOME.get(scenario, "investigate"),
        # approval depends on the amount actually paid out, not on the invoice amount
        "approval_required": "yes" if direction == "out" and money(amount) > APPROVAL_LIMIT else "no"
    })


# normal activity
def build_normal(days, fee_days, shortfall_days, count_error_days):
    for day in days:
        factor = {5: 1.2, 6: 0.6}.get(day.weekday(), 1.0)       # Sat busy, Sun slow
        cash = max(20_000, rng.gauss(65_000, 12_000) * factor)
        card = max(30_000, rng.gauss(95_000, 18_000) * factor)
        if day in count_error_days:               # only the chosen days get the cash figure recorded
            cash = CASH_RECORDED
        tag = day.strftime("%Y%m%d")              #  needed on EVERY day,
        bank_day = next_business_day(day)         

        add(day, clock(21, 21.75), "sale", "cash", "in", "Walk-in customers",
            f"CASH-{tag}", cash, cash, "Daily cash sales", rng.choice(["C01", "C02", "C03"]))
        add(day, clock(21, 21.75), "sale", "card", "in", "Walk-in customers",
            f"POS-{tag}", card, card, "Daily card sales", rng.choice(["C01", "C02", "C03"]))

        deposit = cash
        deposit_scenario = "normal"
        if day in shortfall_days:                 # cash goes missing before the bank
            deposit = cash * (1 - rng.uniform(0.12, 0.35))
            deposit_scenario = "unexplained_shortfall"
        elif day in count_error_days:             # miscounted: CASH_DEPOSITED banked, CASH_RECORDED expected
            deposit = CASH_DEPOSITED
            deposit_scenario = "cash_count_error"
        add(bank_day, clock(10, 15), "bank_transfer", "cash", "in",
            "Own account (cash deposit)", f"CASH-{tag}", deposit, cash,
            "Cash deposit", "A01", deposit_scenario)

        expected_settlement = card * (1 - CARD_FEE_RATE)
        settlement = expected_settlement
        settle_scenario = "normal"
        if day in fee_days:                       # a bit more fee than expected
            settlement = expected_settlement * (1 - rng.uniform(0.005, 0.025))
            settle_scenario = "fee_difference"
        add(bank_day, clock(9, 11), "bank_transfer", "bank_transfer", "in",
            "PayGate Card Processor", f"POS-{tag}", settlement, expected_settlement,
            "Card settlement", "BANK", settle_scenario)


def build_supplier_payments(days):
    paid = []
    for day in days:
        if day.weekday() == 2:                    # supplier run every Wednesday
            for name in rng.sample(list(SUPPLIERS), rng.choice([2, 3])):
                mean, spread = SUPPLIERS[name]
                amount = max(5_000, rng.gauss(mean, spread))
                add(day, clock(10, 16), "supplier_payment", "bank_transfer", "out",
                    name, next_ref("SINV"), amount, amount,
                    "Supplier invoice payment", "A01")
                paid.append(rows[-1])
       
    return paid


def build_normal_refunds(days):
    for day in rng.sample(days, 12):
        amount = rng.uniform(1_500, 6_000)
        add(day, clock(10, 19), "refund", rng.choice(["cash", "card"]), "out",
            "Customer refund", next_ref("REF"), amount, amount,
            "Customer refund - returned item", rng.choice(["C01", "C02"]))


# anomaly/potential fraud scenarios
def build_anomalies(days, weekdays, supplier_rows):
    # duplicate payment: same invoice paid twice, 1 to 5 business days later
    eligible = [r for r in supplier_rows
                if datetime.fromisoformat(r["date"]).date() <= END - timedelta(days=4)
                and r["reference"].startswith("SINV")]
    for original in rng.sample(eligible, 4):
        later = datetime.fromisoformat(original["date"]).date()
        for _ in range(rng.randint(1, 5)):        # step forward one business day at a time,
            later = next_business_day(later)      # so the weekday varies and is never a weekend
        add(later, clock(10, 16), "supplier_payment", "bank_transfer", "out",
            original["pay_source_recipient"], original["reference"],
            float(original["amount"]), 0.0, "Supplier invoice payment", "A01",
            "duplicate_payment")

    # payment with no invoice to a new payee
    for name in ["Apex Logistics Services", "Delta Facilities Ltd",
                 "QuickFix Maintenance", "Omega Consulting"]:
        add(rng.choice(weekdays), clock(10, 16), "supplier_payment", "bank_transfer",
            "out", name, "N/A", rng.uniform(40_000, 180_000), 0.0,
            "Service payment", "A01", "unmatched_payment")

    # very large transfers out, always above the monitor's large-amount limit
    for name in ["Kestrel Holdings", "Ridgeway Ventures", "Unlisted Trading Co"]:
        add(rng.choice(weekdays), clock(11, 15), "bank_transfer", "bank_transfer",
            "out", name, next_ref("TRF"), rng.uniform(LARGE_AMT_LIMIT + 100_000, 3_500_000), 0.0,
            "Funds transfer", "A01", "large_transfer")

    # transfers in the middle of the night (01:00-04:30, outside the monitor's business hours)
    for name in ["Nova Capital Ltd", "Blue Harbour Traders", "Crestline Partners"]:
        add(rng.choice(weekdays), clock(1, 4.5), "bank_transfer", "bank_transfer",
            "out", name, next_ref("TRF"), rng.uniform(300_000, 900_000), 0.0,
            "Funds transfer", "A01", "off_hours_transfer")


    for day in rng.sample(weekdays, 2):
        for slot in ("09:30", "11:15", "14:00"):
            add(day, slot, "bank_transfer", "bank_transfer", "out", "Zenith Ventures",
                next_ref("TRF"), rng.uniform(470_000, APPROVAL_LIMIT - 1_000), 0.0,
                "Funds transfer", "A01", "structuring")

    # refunds with no original sale, done by one cashier nearing closing time
    for day in rng.sample(days, 6):
        add(day, clock(20.5, 21.5), "refund", "cash", "out", "Customer refund",
            next_ref("REF"), rng.uniform(8_000, 22_000), 0.0,
            "Customer refund - returned item", "C03", "unauthorized_refund")


# Defining the new scenarios to add to the dataset
def new_scenario(weekdays):
    """ i) Legitimate supplier instalments: one INSTALMENT_INVOICE paid as
    two INSTALMENT_AMOUNT instalments, 14 days apart, with the SAME invoice reference (not a duplicate)
    ii) (the cash-counting error is made inside build_normal, because it changes an existing day's cash sale and deposit)
    iii) supplier overpayment: an OVERPAY_INVOICE invoice is paid as OVERPAY_PAID
    """
    # i) legitimate supplier instalments
    early_time = [d for d in weekdays if d <= END - timedelta(days=20)]
    for name in rng_new.sample(list(SUPPLIERS), NEW_SCENARIO_COUNT):
        ref = next_ref("SINV")
        first = rng_new.choice(early_time)
        second = business_day_on_or_after(first + timedelta(days=14))
        for number, pay_day in enumerate((first, second), start=1):
            add(pay_day, clock(10, 16, rng_new), "supplier_payment", "bank_transfer", "out",
                name, ref, INSTALMENT_AMOUNT, INSTALMENT_AMOUNT,
                f"Supplier invoice instalment {number} of 2", "A01", "legit_instalment")

    # iii) supplier overpayment (this loop belongs INSIDE the function)
    for name in rng_new.sample(list(SUPPLIERS), NEW_SCENARIO_COUNT):
        add(rng_new.choice(weekdays), clock(10, 16, rng_new), "supplier_payment",
            "bank_transfer", "out", name, next_ref("SINV"), OVERPAY_PAID, OVERPAY_INVOICE,
            "Supplier invoice payment", "A01", "supplier_overpayment")


# crosschecking the dataset is consistent
def check_dataset(data):
    """Run every validation. Prints the result and returns True only if all pass."""
    problems = []
    checks_run = 0

    def check(condition, message):
        nonlocal checks_run
        checks_run += 1
        if not condition:
            problems.append(message)

    # transaction IDs: unique and sequential
    ids = [r["transaction_id"] for r in data]
    check(len(ids) == len(set(ids)), "transaction IDs are not unique")
    check(ids == [f"TXN{n:04d}" for n in range(1, len(data) + 1)],
          "transaction IDs are not sequential")

    lower_limit = APPROVAL_LIMIT * NEAR_APPROVAL_LIMIT_RATIO
    by_reference = {}
    structuring = {}
    previous = ("", "")
    for r in data:
        tid, scenario = r["transaction_id"], r["scenario"]
         # Validate transaction direction and payment method
        check(r["direction"] in ("in", "out"),
              f"{tid}: invalid transaction direction")
        
        check(r["payment_method"] in ("cash", "card", "bank_transfer"),
              f"{tid}: invalid payment method")

        # dates and times: valid, and in chronological order
        try:
            day = date.fromisoformat(r["date"])
            hour, minute_text = r["time"].split(":")
            minute = int(hour) * 60 + int(minute_text)
            check(0 <= int(hour) < 24 and 0 <= int(minute_text) < 60, f"{tid}: time {r['time']} is not valid")
        except ValueError:
            check(False, f"{tid}: invalid date or time ({r['date']} {r['time']})")
            continue
        check(previous <= (r["date"], r["time"]), f"{tid}: rows are not in chronological order")
        previous = (r["date"], r["time"])

        # amounts and expected amounts: numeric and not negative
        try:
            amount, expected = float(r["amount"]), float(r["expected_amount"])
        except ValueError:
            check(False, f"{tid}: amount or expected amount is not a number")
            continue
        check(amount >= 0, f"{tid}: amount is negative")
        check(expected >= 0, f"{tid}: expected amount is negative")
        check(math.isfinite(amount), f"{tid}: amount is not finite")
        check(math.isfinite(expected), f"{tid}: expected amount is not finite")

        # approval rule: the amount actually paid out, not the invoice amount
        needs_approval = "yes" if r["direction"] == "out" and amount > APPROVAL_LIMIT else "no"
        check(r["approval_required"] == needs_approval,
              f"{tid}: approval_required should be {needs_approval}")

        # scenario labels: a known scenario with the right expected outcome
        check(scenario in KNOWN_SCENARIOS, f"{tid}: unknown scenario '{scenario}' (spelling?)")
        check(r["expected_outcome"] == OUTCOME.get(scenario, "investigate"),
              f"{tid}: '{scenario}' should have outcome {OUTCOME.get(scenario, 'investigate')}")

        # payments that must fall on a business day
        if scenario in ("duplicate_payment", "legit_instalment", "supplier_overpayment"):
            check(day.weekday() < 5, f"{tid}: {scenario} is dated on a weekend")

        # scenarios the monitor has to be able to notice
        if scenario == "large_transfer":
            check(amount > LARGE_AMT_LIMIT, f"{tid}: large transfer is not above {LARGE_AMT_LIMIT:,}")
        if scenario == "off_hours_transfer":
            check(minute < OPENING_HOUR or minute >= CLOSING_HOUR,
                  f"{tid}: off-hours transfer is inside business hours")
        if scenario == "structuring":
            check(lower_limit <= amount < APPROVAL_LIMIT,
                  f"{tid}: structuring amount is outside {lower_limit:,.0f}-{APPROVAL_LIMIT:,}")
            structuring.setdefault((r["date"], r["pay_source_recipient"]), []).append(tid)
        if scenario == "supplier_overpayment":
            check(amount == OVERPAY_PAID and expected == OVERPAY_INVOICE,
                  f"{tid}: overpayment should be {OVERPAY_PAID:,} against an invoice of {OVERPAY_INVOICE:,}")
        if scenario == "cash_count_error":
            check(amount == CASH_DEPOSITED and expected == CASH_RECORDED,
                  f"{tid}: cash deposit should be {CASH_DEPOSITED:,} with {CASH_RECORDED:,} expected")

        by_reference.setdefault(r["reference"], []).append(r)

    # structuring: each group meets the same-day criteria
    for (day_text, payee), group in structuring.items():
        check(len(group) >= MIN_SPLIT_COUNT,
              f"structuring to {payee} on {day_text} has fewer than {MIN_SPLIT_COUNT} transfers")

    for ref, group in by_reference.items():
        scenarios = [r["scenario"] for r in group]

        # legitimate instalments: two payments, same supplier and reference, 14 days apart
        if "legit_instalment" in scenarios:
            check(len(group) == 2 and set(scenarios) == {"legit_instalment"},
                  f"{ref}: an instalment invoice should have exactly two instalment rows")
            check(len({r["pay_source_recipient"] for r in group}) == 1,
                  f"{ref}: instalments are not to the same supplier")
            check(all(float(r["amount"]) == INSTALMENT_AMOUNT == float(r["expected_amount"]) for r in group)
                  and sum(float(r["amount"]) for r in group) == INSTALMENT_INVOICE,
                  f"{ref}: instalments should be two payments of {INSTALMENT_AMOUNT:,}")
            if len(group) == 2:
                gap = (date.fromisoformat(group[1]["date"]) - date.fromisoformat(group[0]["date"])).days
                check(gap == 14, f"{ref}: instalments are {gap} days apart, not 14")

        # duplicate payments: one earlier normal payment, same supplier and amount,
        # and never mixed up with an instalment invoice
        if "duplicate_payment" in scenarios:
            originals = [r for r in group if r["scenario"] == "normal"]
            check(len(originals) == 1 and "legit_instalment" not in scenarios,
                  f"{ref}: a duplicate payment needs exactly one original and must not be an instalment")
            for dup in (r for r in group if r["scenario"] == "duplicate_payment"):
                if originals:
                    check(dup["pay_source_recipient"] == originals[0]["pay_source_recipient"]
                          and dup["amount"] == originals[0]["amount"]
                          and float(dup["expected_amount"]) == 0,
                          f"{ref}: the duplicate should repeat the original supplier and amount with expected 0")

        # cash-counting error: one sale of the recorded amount behind the deposit
        if "cash_count_error" in scenarios:
            sales = [r for r in group if r["transaction_type"] == "sale"]
            check(len(group) == 2 and len(sales) == 1 and float(sales[0]["amount"]) == CASH_RECORDED,
                  f"{ref}: the cash sale behind the count error should be {CASH_RECORDED:,}")

    # every added scenario really was generated (catches a function that is never called)
    counts = {}
    for r in data:
        counts[r["scenario"]] = counts.get(r["scenario"], 0) + 1
    check(counts.get("legit_instalment", 0) == 2 * NEW_SCENARIO_COUNT,
          f"expected {2 * NEW_SCENARIO_COUNT} instalment rows, found {counts.get('legit_instalment', 0)}")
    check(counts.get("cash_count_error", 0) == NEW_SCENARIO_COUNT,
          f"expected {NEW_SCENARIO_COUNT} cash-count errors, found {counts.get('cash_count_error', 0)}")
    check(counts.get("supplier_overpayment", 0) == NEW_SCENARIO_COUNT,
          f"expected {NEW_SCENARIO_COUNT} overpayments, found {counts.get('supplier_overpayment', 0)}")

    # report
    if problems:
        print(f"VALIDATION FAILED: {len(problems)} problem(s) found in {checks_run} checks")
        for message in problems[:20]:
            print(f"  - {message}")
        if len(problems) > 20:
            print(f"  ... and {len(problems) - 20} more")
        return False
    print(f"VALIDATION PASSED: {checks_run} checks on {len(data)} rows")
    return True


# main
def main():
    days = [START + timedelta(days=i) for i in range((END - START).days + 1)]
    weekdays = [d for d in days if d.weekday() < 5]
    special = rng.sample(days[:-3], 15)          # keeping last days clear of bank lagging
    fee_days, shortfall_days = set(special[:10]), set(special[10:])
    count_error_days = set(rng_new.sample([d for d in days[:-3] if d not in special], NEW_SCENARIO_COUNT))

    build_normal(days, fee_days, shortfall_days, count_error_days)   # 1. normal transactions
    supplier_rows = build_supplier_payments(days)                    # 2. supplier payments
    build_normal_refunds(days)                                       # 3. refunds
    build_anomalies(days, weekdays, supplier_rows)                   # 4. existing anomalies
    new_scenario(weekdays)                                           # 5. the new scenarios

    rows.sort(key=lambda r: (r["date"], r["time"]))     # 6. sort, like a bank export
    for number, row in enumerate(rows, start=1):        # 7. sequential IDs
        row["transaction_id"] = f"TXN{number:04d}"
    if not check_dataset(rows):                         # 8. validate
        print("The CSV was NOT written because validation failed.")
        return
    path = Path(__file__).resolve().parent.parent / "data" / "transactions.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:   # 9. write only if it passed
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} transactions to {path.name}")


if __name__ == "__main__":
    main()
