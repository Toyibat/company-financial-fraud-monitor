"""
gui.py - Tkinter front end for the Transaction Monitoring and Risk Analysis System.

This file is the GUI version of the whole text-based menu: login, load records,
enter a transaction, search by ID, run monitoring, risk report and log out.

    login hash and user list     main.hash_password, main.USERS, main.MAX_LOGIN_ATEMPTS
    validation of a transaction  data_manager.parse_row (the same rules as loading a file)
    ID, approval rule, saving    data_manager.next_transaction_id / append_record / APPROVAL_LIMIT
    monitoring and risk report   dashboard.analyse, risk_analyze.risk_report
    searching                    transaction_monitor.find_by_id (binary search), match_by_reference
    explanations                 dashboard.explanation_text and dashboard.record_text
    dashboard                    dashboard.DashboardApp (opened from the "Dashboard" button)

The functions near the top do not need Tkinter, so they can be tested without a window.
The password box masks what is typed, which the text version could not do because
getpass did not work in the terminal.

Generative AI and Coding Assistance Acknowledgement:
I acknowledge the use of Claude (Anthropic, https://www.anthropic.com/)
to assist with code explanation, correction, debugging and review.
I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.

"""

import sys
from datetime import date, datetime
from pathlib import Path

# This makes the imports below work wherever this file sits (project folder or src/).
# Could be - python gui.py, python src/gui.py), it will run.
_GUI = Path(__file__).resolve().parent
for _folder in (_GUI, _GUI / "src", _GUI.parent):
    if _folder.is_dir() and str(_folder) not in sys.path:
        sys.path.append(str(_folder))

import dashboard
import data_manager as dm
import risk_analyze
import transaction_monitor as tm
from main import APPTITLE, MAX_LOGIN_ATEMPTS, USERS, Session, hash_password

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    tk = None

FORM_CHOICES = {
    "transaction_type": dm.TRANSACTION_TYPES,
    "payment_method": dm.PAYMENT_METHODS,
    "direction": dm.DIRECTIONS,
}
FORM_FIELDS = [
    ("date", "Date (YYYY-MM-DD)"),
    ("time", "Time (HH:MM, blank = now)"),
    ("transaction_type", "Transaction type"),
    ("payment_method", "Payment method"),
    ("direction", "Direction"),
    ("pay_source_recipient", "Source / recipient"),
    ("reference", "Reference"),
    ("amount", "Amount recorded"),
    ("expected_amount", "Expected amount"),
    ("description", "Description"),
    ("recorded_by", "Recorded by"),
]


def check_login(username, password):
    """True when the username exists and the SHA-256 hash of the password matches."""
    return username in USERS and USERS[username] == hash_password(password)


def load_into_session(session):
    """Load the data file into the session. Returns (success, message)."""
    if not dm.DATA_FILE.exists():
        return False, f"Data file not found: {dm.DATA_FILE}"
    try:
        records, problems = dm.load_records(dm.DATA_FILE)
    except (OSError, ValueError) as err:
        return False, f"Could not load the file: {err}"
    session.records = records
    dm.clear_results(session)
    message = f"Loaded {len(records)} transactions from {dm.DATA_FILE.name}."
    if problems:
        message += f" {len(problems)} row(s) skipped, first: {problems[0]}"
    return True, message


def prepare_for_new_transaction(session):
    """New IDs must follow the records already in the file, so load them first if needed."""
    if session.records or dm.oldest_id_in_file() == 0:
        return True, ""
    return load_into_session(session)


def build_new_record(values, records):
    """Turn the form's text values into a validated record.
    Returns (record, "") when valid, or (None, reason) when not."""
    direction = values["direction"].strip().lower()
    try:
        amount = float(values["amount"].strip())
    except ValueError:
        amount = None          
    approval = "yes" if direction == "out" and amount is not None and amount > dm.APPROVAL_LIMIT else "no"
    row = {
        "transaction_id": dm.next_transaction_id(records),
        "time": values["time"].strip() or datetime.now().strftime(dm.TIME_FORMAT),
        "scenario": "",
        "expected_outcome": "",
        "approval_required": approval,
    }
    row.update({name: values[name] for name, _ in FORM_FIELDS if name != "time"})
    try:
        return dm.parse_row(row), ""
    except ValueError as err:
        return None, str(err)


def save_new_record(session, record):
    """Append the record to the CSV and the session. Returns (success, message)."""
    try:
        dm.append_record(record)
    except OSError as err:
        return False, f"Could not save transaction: {err}"
    session.records.append(record)
    dm.clear_results(session)
    return True, (f"Saved {record['transaction_id']} (approval required: "
                  f"{record['approval_required']}). Run monitoring to include it in the results.")


def monitoring_summary(report):
    """One line describing the outcome of a monitoring run."""
    total, flagged = report["total_assessed"], report["total_flagged"]
    outcomes = report["outcomes"]
    share = flagged / total * 100 if total else 0
    return (f"Checked {total} transactions: {flagged} flagged ({share:.1f}%). "
            f"Investigate {outcomes['investigate']}, review {outcomes['review']}.")


def search_transaction(session, text):
    """Find one transaction by ID with binary search (same as menu option 3).
    Returns (found, text to display)."""
    if tm.parse_id_number(text) is None:
        return False, "That is not a valid transaction ID. Use a form like TXN0042 or 42."
    record, comparisons = tm.find_by_id(session.records, text)
    if record is None:
        return False, f"Not found ({comparisons} comparisons by binary search)."
    total = len(session.records)
    flag = next((f for f in session.flagged
                 if f["transaction_id"] == record["transaction_id"]), None)
    detail = dashboard.record_text(record, flag)
    if not session.monitored:
        detail = (detail.split("\n\nNot flagged")[0]
                  + "\n\nMonitoring has not been run, so no indicators are shown.")
    lines = [f"Found in {comparisons} comparison(s) by binary search "
             f"({total} records; a linear scan could need up to {total}).", "", detail]
    if tm.has_reference(record):
        key = record["reference"].strip().casefold()
        related = [r for r in tm.match_by_reference(session.records)[key] if r is not record]
        if related:
            lines += ["", f"Other records with reference {record['reference']}:"]
            lines += [f"  {r['transaction_id']}  {r['date']}  {r['transaction_type']}  "
                      f"{r['amount']:,.2f} (expected {r['expected_amount']:,.2f})" for r in related]
    return True, "\n".join(lines)


def build_risk_report(session):
    # Build and store the risk report from the monitor's flags (menu option 5).
    # Returns (report, "") or (None, reason).
    if not session.monitored:
        return None, "Monitoring has not been run on the current records. Use 'Run monitoring' first."
    session.report = risk_analyze.risk_report(session.flagged, len(session.records))
    return session.report, ""


def risk_report_summary(report):
    outcomes, actions = report["outcomes"], report["actions"]
    lines = [f"{report['total_assessed']} transactions assessed, {report['total_flagged']} flagged."]
    lines += [f"{name:<12}{outcomes[name]:>5}   {actions[name]}"
              for name in ("satisfied", "review", "investigate")]
    if report["assessments"]:
        lines.append("Risk levels: " + "   ".join(f"{n} {c}" for n, c in report["risk_levels"].items()))
    lines.append("Recommendations only: it doesn't confirm fraud occurred.")
    return lines



class GuiApp:
    """Login screen, then the main window. Holds the shared Session."""

    def __init__(self, root, session):
        self.root = root
        self.session = session
        self.attempts_used = 0
        root.title(APPTITLE)
        root.geometry("760x460")
        self.show_login()

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    # login
    def show_login(self):
        self.clear()
        frame = ttk.Frame(self.root, padding=30)
        frame.pack(expand=True)
        ttk.Label(frame, text=APPTITLE, font=("TkDefaultFont", 14, "bold")).grid(columnspan=2, pady=(0, 14))
        ttk.Label(frame, text="Username").grid(row=1, column=0, sticky="e", pady=4)
        ttk.Label(frame, text="Password").grid(row=2, column=0, sticky="e", pady=4)
        self.username_var, self.password_var = tk.StringVar(), tk.StringVar()
        user_entry = ttk.Entry(frame, textvariable=self.username_var, width=24)
        pass_entry = ttk.Entry(frame, textvariable=self.password_var, width=24, show="*")
        user_entry.grid(row=1, column=1, padx=6)
        pass_entry.grid(row=2, column=1, padx=6)
        self.login_button = ttk.Button(frame, text="Log in", command=self.attempt_login)
        self.login_button.grid(row=3, columnspan=2, pady=10)
        self.login_message = tk.StringVar()
        ttk.Label(frame, textvariable=self.login_message).grid(row=4, columnspan=2)
        for entry in (user_entry, pass_entry):
            entry.bind("<Return>", lambda _e: self.attempt_login())
        user_entry.focus_set()

    def attempt_login(self):
        username = self.username_var.get().strip()
        if check_login(username, self.password_var.get()):
            self.session.user = username
            self.show_main()
            return
        self.attempts_used += 1
        remaining = MAX_LOGIN_ATEMPTS - self.attempts_used
        self.password_var.set("")
        if remaining <= 0:
            self.login_message.set("Too many failed attempts. Closing.")
            self.login_button.state(["disabled"])
            self.root.after(1500, self.root.destroy)
        else:
            self.login_message.set(f"Login unsuccessful. Attempts left: {remaining}")

    # main
    def show_main(self):
        self.clear()
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(fill="x")
        for text, command in (("Load records", self.load_records),
                              ("Add transaction", self.open_add_form),
                              ("Run monitoring", self.run_monitoring),
                              ("Risk report", self.open_risk_report),
                              ("Dashboard", self.open_dashboard)):
            ttk.Button(bar, text=text, command=command).pack(side="left", padx=2)
        ttk.Button(bar, text="Log out", command=self.log_out).pack(side="right")
        find = ttk.Frame(self.root, padding=(8, 0, 8, 6))
        find.pack(fill="x")
        ttk.Label(find, text="Search by ID:").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(find, textvariable=self.search_var, width=16)
        search_entry.pack(side="left", padx=4)
        search_entry.bind("<Return>", lambda _e: self.search())
        ttk.Button(find, text="Search", command=self.search).pack(side="left")
        self.status_var = tk.StringVar()
        ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w",
                  padding=(8, 2)).pack(fill="x", side="bottom")
        self.log_box = tk.Text(self.root, wrap="word", state="disabled", background="#fafafa")
        self.log_box.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self.log(f"Welcome, {self.session.user}. Use 'Load records' to begin.")
        self.update_status()

    def update_status(self):
        state = "monitoring up to date" if self.session.monitored else "monitoring not run"
        self.status_var.set(f"User: {self.session.user}   |   "
                            f"{len(self.session.records)} records   |   {state}")

    def log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def load_records(self):
        _ok, message = load_into_session(self.session)
        self.log(message)
        self.update_status()

    def run_monitoring(self):
        if not self.session.records:
            self.log("No records loaded. Use 'Load records' first.")
            return
        self.log(monitoring_summary(dashboard.analyse(self.session)))
        self.update_status()

    def search(self):
        if not self.session.records:
            self.log("No records loaded. Use 'Load records' first.")
            return
        _found, text = search_transaction(self.session, self.search_var.get())
        self.log(text)

    def open_risk_report(self):
        if not self.session.records:
            self.log("No records loaded. Use 'Load records' first.")
            return
        report, reason = build_risk_report(self.session)
        if report is None:
            self.log(reason)
            return
        RiskReportWindow(self, report)

    def log_out(self):
        """This takes you back to the login screen with a fresh session, as logging out and in again."""
        self.session = Session()
        self.attempts_used = 0
        self.show_login()

    def open_dashboard(self):
        if not self.session.records:
            self.log("No records loaded. Use 'Load records' first.")
            return
        dashboard.DashboardApp(tk.Toplevel(self.root), self.session)

    def open_add_form(self):
        ok, message = prepare_for_new_transaction(self.session)
        if message:
            self.log(message)
        if ok:
            AddTransactionForm(self)
        self.update_status()


class RiskReportWindow(tk.Toplevel if tk else object):
    """Ranked risk report with the explanation of the selected transaction."""

    def __init__(self, app, report):
        super().__init__(app.root)
        self.title("Risk analysis report")
        self.geometry("860x560")
        self.by_id = {a["transaction_id"]: a for a in report["assessments"]}
        ttk.Label(self, text="\n".join(risk_report_summary(report)), justify="left",
                  padding=8).pack(fill="x")
        columns = ("rank", "id", "score", "level", "outcome", "amount", "source")
        heads = ("#", "ID", "Score", "Level", "Outcome", "Amount", "Pay source / recipient")
        widths = (40, 80, 55, 80, 90, 110, 260)
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=8)
        self.table = ttk.Treeview(frame, columns=columns, show="headings", height=10)
        for col, head, width in zip(columns, heads, widths):
            self.table.heading(col, text=head)
            self.table.column(col, width=width, anchor="w" if col == "source" else "center")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        self.table.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        for rank, a in enumerate(report["assessments"], start=1):
            self.table.insert("", "end", iid=a["transaction_id"], values=(
                rank, a["transaction_id"], a["score"], a["level"], a["outcome"],
                f"{a['amount']:,.2f}", a["pay_source_recipient"]))
        self.detail = tk.Text(self, height=11, wrap="word", state="disabled", background="#fafafa")
        self.detail.pack(fill="x", padx=8, pady=8)
        self.table.bind("<<TreeviewSelect>>", self.show_selected)
        self.show_text("Select a transaction to see why it was flagged." if self.by_id
                       else "No transactions were flagged.")

    def show_text(self, text):
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.configure(state="disabled")

    def show_selected(self, _event=None):
        chosen = self.table.selection()
        if chosen:
            self.show_text(dashboard.explanation_text(self.by_id[chosen[0]]))


class AddTransactionForm(tk.Toplevel if tk else object):

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Enter a new transaction")
        self.vars = {}
        body = ttk.Frame(self, padding=14)
        body.pack()
        for row, (name, label) in enumerate(FORM_FIELDS):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="e", pady=3)
            var = tk.StringVar()
            if name in FORM_CHOICES:
                widget = ttk.Combobox(body, textvariable=var, values=FORM_CHOICES[name],
                                      state="readonly", width=22)
            else:
                widget = ttk.Entry(body, textvariable=var, width=25)
            widget.grid(row=row, column=1, padx=6)
            self.vars[name] = var
        self.vars["date"].set(date.today().isoformat())
        self.message = tk.StringVar()
        ttk.Label(body, textvariable=self.message, wraplength=330, foreground="#b00020").grid(
            columnspan=2, pady=(8, 0))
        buttons = ttk.Frame(body)
        buttons.grid(columnspan=2, pady=(8, 0))
        ttk.Button(buttons, text="Save", command=self.save).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=4)

    def save(self):
        values = {name: var.get() for name, var in self.vars.items()}
        record, reason = build_new_record(values, self.app.session.records)
        if record is None:
            self.message.set(reason)
            return
        _ok, message = save_new_record(self.app.session, record)
        self.app.log(message)
        self.app.update_status()
        self.destroy()


def main():
    """Open the application window. Running this file startsthe graphical version."""
    if tk is None:
        print("The graphical application needs Tkinter, install or run text version")
        return
    try:
        root = tk.Tk()
    except tk.TclError as err:
        print(f"Could not open a window: {err}")
        return
    GuiApp(root, Session())
    root.mainloop()


if __name__ == "__main__":
    main()
