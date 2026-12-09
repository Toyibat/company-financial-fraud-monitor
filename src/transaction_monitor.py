"""
Generative AI and Coding Assistance Acknowledgement:

I acknowledge the use of Claude for this section
to assist with code correction and debugging 

I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.
"""

from datetime import datetime
from data_manager import id_key

def parse_id_number(text): 

    text = text.strip().upper()
    if text.startswith("TXN"):
        text = text[3:]
    return int(text) if text.isdigit() else None

def binary_search(records, target_number):
    """ This should search transactions using ID
        It should return (index, comparisons) if found or -1, comparisons if id not found
    """
    low = 0
    high = len(records) - 1
    comparisons = 0 

    while low <= high:
        mid = (low + high) // 2
        comparisons += 1 
        mid_number = id_key(records[mid])

        if mid_number == target_number:
            return mid, comparisons
        elif mid_number < target_number:
            low = mid + 1
        else:
            high = mid - 1

    return -1, comparisons

def find_by_id(records, text):
    """ This should look up a transaction from what the user typed and return the record or None if its not found"""
    number = parse_id_number(text)
    if number is None:
        return None, 0
    index, comparisons = binary_search(records, number)
    return (records[index] if index >= 0 else None), comparisons

# for matching using dictionary, we need to check if a record has a reference, and then group records by reference.

def has_reference(record):
    reference = record["reference"].strip().casefold()
    return reference not in ("", "n/a")  # this is to make it case insensitive lower and uppercase


def match_by_reference(records):
    """Group records that share the same reference."""
    groups = {}

    for record in records:
        if has_reference(record):
            reference = record["reference"].strip().casefold()
            groups.setdefault(reference, []).append(record)

    return groups

MISMATCH_TOLERANCE = 0.005
# date and time to help
def to_date(record):
    return datetime.strptime(record["date"], "%Y-%m-%d").date()

def minutes_after_midnight(record):
    hours, minutes = record["time"].split(":")
    return int(hours) * 60 + int(minutes)

# checking for anomalies in the records like amount mismatches or missing expected records.
def check_amount_mismatch(records):
    """check if recorded/stored amount differs from the expected amount."""
    for r in records:
        if r["expected_amount"] > 0:
            difference = r["amount"] - r["expected_amount"]
            if abs(difference) > MISMATCH_TOLERANCE:
                percent = difference / r["expected_amount"] * 100
                yield (r, "amount_mismatch",
                       f"recorded {r['amount']:,.2f} but expected "
                       f"{r['expected_amount']:,.2f} ({percent:+.1f}%)")

def check_no_expected_record(records):
    """Money moved with nothing to explain it."""
    for r in records:
        if r["expected_amount"] == 0 and r["amount"] > 0:
            yield (r, "no_expected_record",
                   f"{r['amount']:,.2f} recorded with no matching expected amount")

APPROVAL_LIMIT = 500000 
LARGE_AMT_LIMIT = 2000000
OPENING_HOUR = 7*60
CLOSING_HOUR = 22*60  #22:00
NEAR_APPROVAL_LIMIT_RATIO = 0.90  
MIN_SPLIT_COUNT = 2 

def check_duplicate_payment(records):
    """Check whether cumulative payments against an invoice exceed the expected amount."""
    invoices = {}
    for r in records:
        if r["transaction_type"] != "supplier_payment" or not has_reference(r):
            continue
        key = (r["reference"], r["pay_source_recipient"])
        invoice = invoices.setdefault(
            key, {"first": r, "payments": 0, "paid": 0.0, "expected": 0.0})
        invoice["payments"] += 1
        invoice["paid"] += r["amount"]
        invoice["expected"] += r["expected_amount"]

        if invoice["payments"] > 1 and invoice["paid"] > invoice["expected"] + MISMATCH_TOLERANCE:
            first = invoice["first"]
            yield (r, "duplicate_payment",
                   f"payments against {r['reference']} to {r['pay_source_recipient']} now total "
                   f"{invoice['paid']:,.2f} but only {invoice['expected']:,.2f} was expected "
                   f"(first paid in {first['transaction_id']} on {first['date']})")


def check_large_amount(records):
    """A single amount far above normal day-2-day amount being recorded."""
    for r in records:
        if r["amount"] > LARGE_AMT_LIMIT:
            yield (r, "large_amount",
                   f"{r['amount']:,.2f} exceeds {LARGE_AMT_LIMIT:,.0f}")


def check_off_hours(records):
    """RecordS outside business hours (will need the time column)."""
    for r in records:
        if not r["time"]or not r["time"].strip():
            continue
        minute = minutes_after_midnight(r)
        if minute < OPENING_HOUR or minute >= CLOSING_HOUR:
            yield (r, "off_hours",
                   f"recorded at {r['time']}, outside "
                   f"{OPENING_HOUR // 60:02d}:00-{CLOSING_HOUR // 60:02d}:00")


def check_split_below_limit(records):
    """Several transfers to one payee on one day, each just under the
    approval limit (splitting a large payment to avoid approval)."""
    lower = APPROVAL_LIMIT * NEAR_APPROVAL_LIMIT_RATIO
    groups = {}
    for r in records:
        if (r["transaction_type"] == "bank_transfer" and r["direction"] != "in"
                and lower <= r["amount"] < APPROVAL_LIMIT):
            groups.setdefault((r["date"], r["pay_source_recipient"]), []).append(r)
    for (day, payee), group in groups.items():
        if len(group) >= MIN_SPLIT_COUNT:
            total = sum(r["amount"] for r in group)
            for r in group:
                yield (r, "split_below_limit",
                       f"Potential split-payment pattern: {len(group)} outgoing bank "
                       f"transfers to {payee} on {day} totalled £{total:,.2f}. "
                       f"Each transfer was below the £{APPROVAL_LIMIT:,.0f} approval "
                       f"threshold. Review the related transactions together.")
# To check
CHECKS = [
    check_amount_mismatch,
    check_no_expected_record,
    check_duplicate_payment,
    check_split_below_limit,
    ]

def run_checks(records):
    """Run every check and group findings per transaction."""
    found = {}

    for check in CHECKS:
        for record, code, detail in check(records):
            entry = found.setdefault(
                record["transaction_id"],
                {"record": record, "indicators": []}
            )
            entry["indicators"].append({
                "code": code,
                "detail": detail
            })

    groups = match_by_reference(records)
    flagged = []

    for entry in sorted(found.values(), key=lambda e: id_key(e["record"])):
        record = entry["record"]

        flagged.append({
            "transaction_id": record["transaction_id"],
            "record": record,
            "difference": record["amount"] - record["expected_amount"],
            "indicators": entry["indicators"],
            # Other records sharing this reference provide context
            # for the risk analyzer.
            "related": [
                r for r in groups.get(
                    record["reference"].strip().casefold(), []
                )
                if r is not record
            ] if has_reference(record) else [],
        })

    return flagged

#search a transaction by ID (this is the part that was missing)
def show_record(record):
    print(f"\n  {record['transaction_id']}")
    rows = [
        ("Date / time", f"{record['date']} {record['time']}".strip()),
        ("Type", f"{record['transaction_type']} ({record['direction'] or 'n/a'}, "
                 f"{record['payment_method'] or 'n/a'})"),
        ("Paid by / to", record["pay_source_recipient"] or "-"),
        ("Reference", record["reference"] or "-"),
        ("Amount", f"{record['amount']:,.2f}"),
        ("Expected", f"{record['expected_amount']:,.2f}"),
        ("Description", record["description"] or "-"),
        ("Recorded by", record["recorded_by"] or "-"),
        ("Approval", record["approval_required"] or "-"),
    ]
    for label, value in rows:
        print(f"    {label:<13}{value}")


def search_by_id(session):
    """Menu option: find one transaction by ID using binary search (find_by_id)."""
    text = input("  Transaction ID (e.g. TXN0042 or 42): ")
    if parse_id_number(text) is None:
        print("\n  That is not a valid transaction ID.")
        return

    record, comparisons = find_by_id(session.records, text)
    if record is None:
        print(f"\n  Not found ({comparisons} comparisons by binary search).")
        return

    print(f"\n  Found in {comparisons} comparison(s) by binary search "
          f"({len(session.records)} records; a linear scan could need "
          f"up to {len(session.records)}).")
    show_record(record)

# for same reference
    if has_reference(record):
       reference = record["reference"].strip().casefold()

       related = [
        r for r in match_by_reference(session.records)[reference]
        if r is not record
       ]
       if related:
            print(f"\n  Other records with reference {record['reference']}:")
            for other in related:
                print(f"    {other['transaction_id']}  {other['date']}  "
                      f"{other['transaction_type']:<16} {other['amount']:>12,.2f}  "
                      f"(expected {other['expected_amount']:,.2f})")

    # indicators, if monitoring has been run
    for flag in session.flagged:
        if flag["transaction_id"] == record["transaction_id"]:
            print("\n  Flagged by monitoring:")
            for indicator in flag["indicators"]:
                print(f"    - {indicator['code']}: {indicator['detail']}")
            break


def run_monitoring(session):
    """Menu option: run every check and store the flags in the session."""
    session.flagged = run_checks(session.records)
    session.monitored = True
    total = len(session.records)
    count = len(session.flagged)

    if not session.records:
     print("\n  No transactions available to monitor.")
     return
    print(f"\n  Checked {total} transactions: {count} flagged "
          f"({count / total * 100:.1f}%).")
    if not session.flagged:
     return

    by_code = {}
    for flag in session.flagged:
        for indicator in flag["indicators"]:
            by_code[indicator["code"]] = by_code.get(indicator["code"], 0) + 1
    print("\n  Indicators raised:")
    for code, number in sorted(by_code.items(), key=lambda item: -item[1]):
        print(f"    {code:<20} {number}")

    print(f"\n  {'ID':<9}{'Date':<12}{'Amount':>14}{'Expected':>14}  Indicators")
    for flag in session.flagged:
        r = flag["record"]
        codes = ", ".join(i["code"] for i in flag["indicators"])
        print(f"  {r['transaction_id']:<9}{r['date']:<12}{r['amount']:>14,.2f}"
              f"{r['expected_amount']:>14,.2f}  {codes}")
    print("\n  Use 'Search transaction by ID' to see the detail behind any flag.")
