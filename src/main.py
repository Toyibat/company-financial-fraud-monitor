"""
Generative AI and Coding Assistance Acknowledgement:

I acknowledge the use of ChatGPT (OpenAI, https://chatgpt.com/)
to assist with code explanation, correction, debugging and review
in this file.

I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.
"""



# This is the application entry point for the Financial Transaction Monitoring and Risk Analysis System
""" The responsibility of this main.py file is to start the application, log the admin in
,show the mainmenu, and manage the navigation on the app. 

 Note that each menu option points to a function in another module;
 data_manager.py will store, retrieve and manage transaction data.
 transaction_monitor.py will search using binary search and check transaction data.
 risk_analyzer.py will analyze the risk of transactions.
 dashboard.py will display transaction monitoring summaries.
 To add a feature later, write and create the module and add menuItem to menu below


"""

import getpass
import hashlib
import importlib
from dataclasses import dataclass, field
from typing import Any

APPTITLE = "Transaction Monitoring and Risk Analysis System"
LINE="=" * 60
MAX_LOGIN_ATEMPTS = 3

USERS = {
    "admin": hashlib.sha256(b"admin123").hexdigest(), # For demo purpose, the password is hashed using SHA-256 and admin123 is the placeholder password.
}

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# FOR LOGGING IN
# This function authenticates the administrator before accessing the application, it will return true if the admin login is successful, otherwise it will return false. The admin has a maximum of 3 attempts to login before the application exits.
def login(session):
    print(f"\n{LINE}\n {APPTITLE} \n{LINE}\n Admin Login")

    for attempt in range(1,MAX_LOGIN_ATEMPTS + 1):
        username = input("Username: ").strip()
        password = input("Password: ")
        #password = getpass.getpass("Password: ")

        hashed_password = hashlib.sha256(password.encode()).hexdigest()

        if username in USERS and USERS[username] == hashed_password:
            print(f"\n  Welcome, {username}.")
            session.user = username
            return True
        
        remaining = MAX_LOGIN_ATEMPTS - attempt
        print(f"login unsuccessful. Attempts left: {remaining}")
    print("\n  Too many failed attempts. Exiting.")
    return False

# for CLI presentation
def print_report(report):
    """this shows the report summary and the ranked list."""
    outcomes = report["outcomes"]
    print(f"\n  RISK REPORT - {report['total_assessed']} transactions assessed, "
          f"{report['total_flagged']} flagged")
    print(f"    satisfied    {outcomes['satisfied']:>5}   (no further action, based on available checks)")
    print(f"    review       {outcomes['review']:>5}   (administrator please verify!)")
    print(f"    investigate  {outcomes['investigate']:>5}   (highrisk spotted,admin should investigate)")
    
    if not report["assessments"]:
        print("\n  No transactions were flagged.")
        return
    levels = report["risk_levels"]
    print("\n  Risk levels:  " + "   ".join(f"{name} {count}" for name, count in levels.items()))
    print("\n  Recommendations only: these are not decisions about whether fraud occurred.")
    print(f"\n  {'#':<4}{'ID':<9}{'Score':>6}  {'Level':<9}{'Outcome':<13}"
          f"{'Amount':>14}  Pay source / recipient")
    for rank, a in enumerate(report["assessments"], start=1):
        print(f"  {rank:<4}{a['transaction_id']:<9}{a['score']:>6}  "
              f"{a['level']:<9}{a['outcome']:<13}{a['amount']:>14,.2f}  "
              f"{a['pay_source_recipient'][:22]}")


def print_explanation(assessment):
    """Show the full explanation for one assessed transaction."""
    r = assessment["record"]
    print(f"\n  {assessment['transaction_id']}   score {assessment['score']} "
          f"({assessment['level']})   recommendation: {assessment['outcome'].upper()}")
    print(f"  {r['date']} {r['time']}  {r['transaction_type']}  "
          f"{assessment['amount']:,.2f} (expected {r['expected_amount']:,.2f})  "
          f"{assessment['payment_method'] or 'n/a'}  {assessment['pay_source_recipient']}")
    print("  Why it was flagged:")
    for reason in assessment["reasons"]:
        print(f"    +{reason['points']:<3}{reason['label']}")
        print(f"        {reason['detail']}")
    print(f"  Recommended action: {assessment['action']}")


def show_risk_report(session):
    """Menu option: will build the risk report using the monitor's flags, show it,
    then explain any transaction the administrator asks about."""
    if not session.monitored:
        print("\n  Monitoring has not been run on the current records.")
        print("  Use 'Run transaction monitoring' first, then come back here.")
        return

    risk_report = load_feature("risk_analyze", "risk_report")
    find_by_id = load_feature("transaction_monitor", "find_by_id")
    if risk_report is None or find_by_id is None:
        return

    report = risk_report(session.flagged, len(session.records))
    session.report = report              # kept for the dashboard / RAG assistant
    print_report(report)

    by_id = {a["transaction_id"]: a for a in report["assessments"]}
    while True:
        text = input("\n  Explain which transaction? (ID, or Enter to finish): ").strip()
        if not text:
            return
        record, _ = find_by_id(session.records, text)
        if record is None:
            print("  No transaction with that ID.")
        elif record["transaction_id"] in by_id:
            print_explanation(by_id[record["transaction_id"]])
        else:
            print(f"\n  {record['transaction_id']}: SATISFIED. {report['actions']['satisfied']}")


    
# session class to store shared application data during an active session
@dataclass
class Session:
     user: str = ""
     records: list = field(default_factory=list)
     flagged: list = field(default_factory=list)
     monitored: bool = False
     report: dict = field(default_factory=dict)
     @property
     def has_records(self):
        return len(self.records) > 0

# For help
def ask_choice(prompt, expected):
    """Keep asking until the input is one of the expected options."""
    while True:
        choice = input(prompt).strip()
        if choice in expected:
            return choice
        print(f"  Invalid choice. Options: {', '.join(sorted(expected))}")
 
 
def pause():
    input("\nPress Enter to continue...")


def load_feature(module_name, function_name):
    """Import a function on demand. This is used to avoid loading modules that are not yet implemented."""

    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as err:
        if err.name == module_name:
            print(f"\n  [Not built yet] {module_name}")
        else:
            print(f"\n  [Could not load {module_name}] missing module: {err.name}")
        return None
    except ImportError as err:
        print(f"\n  [Could not load {module_name}] {err!r}")
        return None

    function = getattr(module, function_name, None)
    if function is None:
        print(f"\n  [Not built yet] {module_name}.{function_name}")
    return function

# FOR THE MENU

@dataclass (frozen=True)
class MenuItem:
    label: str
    module: str = "" 
    function: str = "" 
    needs_records: bool = False # it could be true if the record is needed to be passed to the function. i.e if the function needs a transaction record to analyze, this will be set to True.
    handler: Any = None
MENU={
    "1": MenuItem("Load transaction records", "data_manager", "load_transactions"),

    "2": MenuItem("Enter a new transaction", "data_manager", "add_transaction"),

    "3": MenuItem("Search transaction by ID", "transaction_monitor", "search_by_id", True),

    "4": MenuItem("Run transaction monitoring", "transaction_monitor", "run_monitoring", True),

    "5": MenuItem("Risk analysis report", needs_records=True, handler=show_risk_report),

    "6": MenuItem("Investigation dashboard", "dashboard", "show_dashboard", True),

    # For more feature (using RAG)"7": MenuItem("Investigation assistant (RAG)", "rag_assistant", "explain_flagged", True)
}
 # For navigating the menu and running the feature

 
 #feature
def run_feature(item, session):
    """Run a menu entry: a local handler, or a function loaded on demand."""
    if item.needs_records and not session.has_records:
        print("\n  No records loaded. Use option 1 to load transactions first.")
        return
    feature = item.handler or load_feature(item.module, item.function)
    if feature is not None:
        feature(session)

# navigation

def show_menu(session):
    print(f"\n{LINE}\n  MAIN MENU   (user: {session.user}, "
          f"records loaded: {len(session.records)})\n{LINE}")
    for key, item in MENU.items():
        print(f"  {key}. {item.label}")
    print("  0. Log out and exit")
 
 
def main_loop(session):
    while True:
        show_menu(session)
        choice = ask_choice("\nSelect an option: ", set(MENU) | {"0"})
        if choice == "0":
            return
        run_feature(MENU[choice], session)
        pause()
 
 
def main():
    session = Session()
    try:
        if login(session):
            main_loop(session)
    except (KeyboardInterrupt, EOFError):
        print("\n\n  Interrupted.")
    print("\n  goodbye.\n")
 
 
if __name__ == "__main__":
    main()
