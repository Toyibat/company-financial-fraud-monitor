
from transaction_monitor import find_by_id
FEE_TOLERANCE_PCT = 3.0       
INVESTIGATE_SCORE = 40        

LEVELS = [(80, "Critical"), (60, "High"), (40, "Medium"), (0, "Low")]

INDICATORS = {
    "amount_mismatch": (None, "Amount differs from expected"),
    "no_expected_record": (45, "Nothing in the books explains this amount"),
    "split_below_limit": (50, "Multiple transfers just under approval limit"),
    "duplicate_payment": (50, "Duplicate payment detected"),
    "unmatched_receipt": (40, "Bank receipt with no sales record of sale"),
}
ACTIONS = {
    "satisfied": "No further action required based on the available checks.",
    "review": "Administrator should verify the discrepancy.",
    "investigate": "Requires further investigation because of high risk.",
}
def gap_percent(record):
    """Difference between recorded and expected amount, as a % of expected.
    Returns None when no amount was expected (there is nothing to compare)."""
    if record["expected_amount"] == 0:
        return None
    return (record["amount"] - record["expected_amount"]) / record["expected_amount"] * 100

def risk_level(score):
    """Turn a 0-100 score into Low, Medium, High or Critical."""
    for floor, name in LEVELS:
        if score >= floor:
            return name