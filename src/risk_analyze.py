"""
risk_analyzer.py - Applies risk rules, calculates risk scores,
and explains suspicious indicators.

Generative AI and Coding Assistance Acknowledgement:
I acknowledge the use of ChatGPT (OpenAI, https://chatgpt.com/)
to assist with code explanation, correction, debugging and review.
I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.
"""

FEE_TOLERANCE_PCT = 3.0
INVESTIGATE_SCORE = 40
FEE_SALE_METHOD = "card"
FEE_EXPLAINED_POINTS = 10
SMALL_GAP_POINTS = 20    
SECONDARY_WEIGHT = 0.5   # indicators after the strongest count at this share of their points
LEVELS = [(80, "Critical"), (60, "High"), (40, "Medium"), (0, "Low")]
LEVEL_NAMES = ["Low", "Medium", "High", "Critical"]

INDICATORS = {
    "amount_mismatch": (None, "Amount differs from expected"),
    "no_expected_record": (45, "Nothing in the books explains this amount"),
    "split_below_limit": (50, "Multiple transfers just under approval limit"),
    "duplicate_payment": (50, "Duplicate payment detected"),
    "large_amount": (35, "Unusually large amount"), #inactive
    "off_hours": (20, "Transaction outside normal business hours"),
}
ACTIONS = {
    "satisfied": "No further action required based on the available checks.",
    "review": "Administrator should verify the discrepancy.",
    "investigate": "Further investigation is recommended based on the combined risk indicators.",
}

def gap_percent(record):
    """Difference between recorded and expected amount, as a % of expected.
    Returns None when no amount was expected (there is nothing to compare)."""
    if record["expected_amount"] == 0:
        return None
    return (record["amount"] - record["expected_amount"]) / record["expected_amount"] * 100


def card_sale_for(related):
   
    for other in related or []:
        if (other["transaction_type"] == "sale"
                and other["payment_method"] == FEE_SALE_METHOD):
            return other
    return None


def fee_can_explain(record, related=()):
    """A processing fee can explain a gap only when the record is a bank
    transfer RECEIVED, SHORT of what was expected, and it settles a CARD sale. ..."""
    return (record["transaction_type"] == "bank_transfer"
            and record["direction"] == "in"
            and record["amount"] < record["expected_amount"]
            and card_sale_for(related) is not None)


def score_indicator(indicator, record, related=()):
    """Return (points, label, explanation text) for ONE indicator."""
    code = indicator["code"]
    points, label = INDICATORS.get(code, (20, code.replace("_", " ").capitalize()))
    detail = indicator["detail"]

    if code == "amount_mismatch":
        gap = gap_percent(record)
        if gap is None:                      # nothing expected: cannot size the gap
            points = 20
        else:
            size = abs(gap)
            if size <= FEE_TOLERANCE_PCT:
                points = (FEE_EXPLAINED_POINTS if fee_can_explain(record, related)
                          else SMALL_GAP_POINTS)
            elif size <= 10:
                points = 40
            else:
                points = 60

            if size > FEE_TOLERANCE_PCT:
                detail += f" - too large to be a processing fee (limit {FEE_TOLERANCE_PCT:.0f}%)"
            elif fee_can_explain(record, related):
                sale = card_sale_for(related)
                detail += (f" - small shortfall consistent with a card processing fee "
                           f"(settles card sale {sale['transaction_id']})")
            else:
                detail += " - small, but a processing fee does not explain this one"
    return points, label, detail

def apply_combining_rule(reasons):
    reasons.sort(key=lambda r: -r["base_points"])      # stable: ties keep their order
    for position, reason in enumerate(reasons):
        if position == 0:
            reason["points"] = reason["base_points"]
        else:
            reason["points"] = int(reason["base_points"] * SECONDARY_WEIGHT)
            reason["detail"] += (
                    f" [weighted at {SECONDARY_WEIGHT:.0%} "
                    f"to reduce overlapping risk contributions]")
    return min(sum(r["points"] for r in reasons), 100)


def risk_level(score):
    """Turn a 0-100 score into Low, Medium, High or Critical."""
    for floor, name in LEVELS:
        if score >= floor:
            return name



def assess_transaction(flag):
    """Assess ONE flagged transaction from transaction_monitor.

    Scores each indicator, combines the scores using a weighted rule,
    assigns the risk level, applies the outcome rules, and attaches
    the recommended action."""
    record = flag["record"]
    
    related = flag.get("related", [])
    codes = {i["code"] for i in flag["indicators"]}

    reasons = []
    for indicator in flag["indicators"]:
        points, label, detail = score_indicator(indicator, record, related)
        reasons.append({"code": indicator["code"], "label": label,
                        "points": points, "base_points": points, "detail": detail})
    score = apply_combining_rule(reasons)

    gap = gap_percent(record)
    if not codes:
        outcome = "satisfied"                         # nothing flagged
    elif (codes == {"amount_mismatch"} and gap is not None
          and abs(gap) <= FEE_TOLERANCE_PCT and fee_can_explain(record, related)):
        outcome = "review"                            # small gap a fee explains
    elif score >= INVESTIGATE_SCORE:
        outcome = "investigate"                       # unexplained, higher risk
    else:
        outcome = "review"                            # minor indicators only

    return {
        "transaction_id": record["transaction_id"],
        "amount": record["amount"],
        "payment_method": record["payment_method"],
        "pay_source_recipient": record["pay_source_recipient"],
        "score": score,
        "level": risk_level(score),
        "outcome": outcome,
        "reasons": reasons,
        "action": ACTIONS[outcome],
        "record": record,
    }


def risk_report(flagged, total_transactions):
    """Build the complete risk assessment report.

    flagged             list of flags from transaction_monitor (may be empty)
    total_transactions  how many transactions the monitor checked

    Returns the report dict described at the top of this file. Does no
    detection, printing or input, so any interface can use it."""
    flagged = flagged or []                                        # 1. receive (empty is fine)
    assessments = [assess_transaction(flag) for flag in flagged]   # 2. assess each
    assessments.sort(key=lambda a: -a["score"])                    # 3. rank (stable: ties keep original order)

    risk_levels = {name: 0 for name in LEVEL_NAMES}                # 4. statistics
    outcomes = {"satisfied": max(total_transactions - len(flagged), 0),
                "review": 0, "investigate": 0}
    for a in assessments:
        risk_levels[a["level"]] += 1
        outcomes[a["outcome"]] += 1

    return {                                                       # 5. return it all
        "total_assessed": total_transactions,
        "total_flagged": len(flagged),
        "risk_levels": risk_levels,
        "outcomes": outcomes,
        "actions": dict(ACTIONS),
        "assessments": assessments,
    }