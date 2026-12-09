"""Generative AI and Coding Assistance Acknowledgement:
I acknowledge the use of Claude (Anthropic, https://www.anthropic.com/
to assist with code explanation, correction, debugging and review.
I also used Visual Studio Code IntelliSense for code completion
and autocomplete suggestions during development.
"""

import data_manager as dm
import risk_analyze
import transaction_monitor

try:                                    # the logic below still works without Tk
    import tkinter as tk
    from tkinter import ttk
except ImportError:                    
    tk = None

ALL = "All"
LEVELS_HIGH_TO_LOW = ["Critical", "High", "Medium", "Low"]

LEVEL_ROW_COLOUR = {"Low": "#e8f5e9", "Medium": "#fff8e1",
                    "High": "#ffe0b2", "Critical": "#ffcdd2"}
LEVEL_BAR_COLOUR = {"Low": "#43a047", "Medium": "#f9a825",
                    "High": "#ef6c00", "Critical": "#c62828"}
OUTCOME_BAR_COLOUR = {"not_flagged": "#43a047", "review": "#f9a825",
                      "investigate": "#c62828"}
INDICATOR_BAR_COLOUR = "#546e7a"


# without tkinter
def analyse(session):
    """Run monitoring, then the risk analysis, and store both in the session.
    Same calls the menu makes (options 4 and 5)."""
    session.flagged = transaction_monitor.run_checks(session.records)
    session.monitored = True
    session.report = risk_analyze.risk_report(session.flagged, len(session.records))
    return session.report


def not_flagged_count(report):
    """Transactions the monitor checked that raised no indicator."""
    return report["total_assessed"] - report["total_flagged"]


def indicator_counts(flagged):
    """{indicator code: how many transactions raised it}, most common first."""
    counts = {}
    for flag in flagged:
        for indicator in flag["indicators"]:
            counts[indicator["code"]] = counts.get(indicator["code"], 0) + 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))

def filter_assessments(assessments, level=ALL, outcome=ALL):
    """Keep the assessments matching the chosen level and outcome."""
    return [a for a in assessments
            if (level == ALL or a["level"] == level)
            and (outcome == ALL or a["outcome"] == outcome)]


def filter_records(records, text="", transaction_type=ALL):
    """Keep records of the chosen type whose ID, counterparty, reference or
    description contains the text (case-insensitive)."""
    text = text.strip().lower()
    kept = []
    for r in records:
        if transaction_type != ALL and r["transaction_type"] != transaction_type:
            continue
        if text:
            haystack = " ".join((r["transaction_id"], r["pay_source_recipient"],
                                 r["reference"], r["description"])).lower()
            if text not in haystack:
                continue
        kept.append(r)
    return kept


#  text shown in the detail panes
def explanation_text(a):
    """Plain-text explanation of one assessment (same content as the CLI)."""
    r = a["record"]
    lines = [
        f"{a['transaction_id']}   score {a['score']} ({a['level']})   "
        f"recommendation: {a['outcome'].upper()}",
        f"{r['date']} {r['time']}  {r['transaction_type']}  "
        f"{a['amount']:,.2f} (expected {r['expected_amount']:,.2f})  "
        f"{a['payment_method'] or 'n/a'}  {a['pay_source_recipient']}",
        "", "Why it was flagged:",
    ]
    for reason in a["reasons"]:
        lines.append(f"  +{reason['points']}  {reason['label']}")
        lines.append(f"      {reason['detail']}")
    lines += ["", f"Recommended action: {a['action']}",
              "(A recommendation only, not a finding that fraud occurred.)"]
    return "\n".join(lines)


def record_text(record, flag):
    """Plain-text detail of one record and the indicators raised for it."""
    lines = [
        f"{record['transaction_id']}   {record['date']} {record['time'] or '--:--'}",
        f"Type: {record['transaction_type']}   Method: {record['payment_method'] or 'n/a'}"
        f"   Direction: {record['direction'] or 'n/a'}",
        f"Counterparty: {record['pay_source_recipient'] or 'n/a'}",
        f"Reference: {record['reference'] or 'n/a'}",
        f"Amount: {record['amount']:,.2f}   Expected: {record['expected_amount']:,.2f}",
        f"Description: {record['description']}",
        f"Recorded by: {record['recorded_by'] or 'n/a'}",
    ]
    if flag:
        lines += ["", "Indicators raised by monitoring:"]
        lines += [f"  - {i['code']}: {i['detail']}" for i in flag["indicators"]]
    else:
        lines += ["", "Not flagged: the implemented checks raised no indicators. "
                      "This does not prove the transaction is genuine."]
    return "\n".join(lines)


# 2. THE WINDOW
class DashboardApp:
    """Tkinter window. Holds a reference to the shared Session."""

    def __init__(self, root, session):
        self.root = root
        self.session = session
        self.alert_by_iid = {}
        self.base_message = ""

        root.title("Transaction Monitoring - Investigation Dashboard")
        root.geometry("1180x720")
        root.minsize(980, 600)
        self._build_toolbar()
        self._build_tabs()
        self._build_statusbar()

        if not session.monitored:
            analyse(session)
        self.refresh_all()

    #  layout
    def _build_toolbar(self):
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="Run monitoring", command=self.rerun).pack(side="left")
        ttk.Button(bar, text="Close", command=self.root.destroy).pack(side="right")

    def _build_statusbar(self):
        self.status_var = tk.StringVar()
        ttk.Label(self.root, textvariable=self.status_var, relief="sunken",
                  anchor="w", padding=(8, 2)).pack(fill="x", side="bottom")

    def _build_tabs(self):
        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self.overview_tab = ttk.Frame(self.tabs, padding=10)
        self.alerts_tab = ttk.Frame(self.tabs, padding=10)
        self.records_tab = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(self.overview_tab, text="Overview")
        self.tabs.add(self.alerts_tab, text="Alerts")
        self.tabs.add(self.records_tab, text="Transactions")
        self._build_overview()
        self._build_alerts()
        self._build_records()

    # overview
    def _build_overview(self):
        cards = ttk.Frame(self.overview_tab)
        cards.pack(fill="x")
        self.card_vars = {}
        for key, title in (("total", "Transactions checked"), ("flagged", "Flagged"),
                           ("not_flagged", "Not flagged"),
                           ("investigate", "Recommend investigation"),
                           ("review", "Recommend review")):
            box = ttk.LabelFrame(cards, text=title, padding=(14, 6))
            box.pack(side="left", expand=True, fill="x", padx=4)
            var = tk.StringVar(value="-")
            ttk.Label(box, textvariable=var, font=("TkDefaultFont", 20, "bold")).pack()
            self.card_vars[key] = var

        charts = ttk.Frame(self.overview_tab)
        charts.pack(fill="both", expand=True, pady=(12, 0))
        self.charts = {}
        for key in ("outcomes", "levels", "indicators"):
            canvas = tk.Canvas(charts, background="white", highlightthickness=1,
                               highlightbackground="#bbbbbb", height=260, width=300)
            canvas.pack(side="left", expand=True, fill="both", padx=4)
            canvas.bind("<Configure>", lambda _e: self.draw_charts())
            self.charts[key] = canvas
        ttk.Label(self.overview_tab, padding=(0, 8), wraplength=1100, justify="left",
                  text="Recommendations only: they point the administrator to what "
                       "to look at, they are not findings that fraud occurred. "
                       "'Not flagged' only means the implemented checks raised no "
                       "indicator: it does not mean a transaction is genuine or that "
                       "fraud is impossible.").pack(anchor="w")

    def draw_charts(self):
        report = self.session.report
        if not report:
            return
        self._bar_chart(self.charts["outcomes"], "Flagged and not flagged",
                        [("Not flagged", not_flagged_count(report),
                          OUTCOME_BAR_COLOUR["not_flagged"]),
                         ("Review", report["outcomes"]["review"],
                          OUTCOME_BAR_COLOUR["review"]),
                         ("Investigate", report["outcomes"]["investigate"],
                          OUTCOME_BAR_COLOUR["investigate"])])
        self._bar_chart(self.charts["levels"], "Risk levels (flagged only)",
                        [(k, v, LEVEL_BAR_COLOUR[k]) for k, v in report["risk_levels"].items()])
        self._bar_chart(self.charts["indicators"], "Indicators raised",
                        [(k, v, INDICATOR_BAR_COLOUR)
                         for k, v in indicator_counts(self.session.flagged).items()])

    @staticmethod
    def _bar_chart(canvas, title, items):
        """Horizontal bars drawn on a Canvas: label, bar, value."""
        canvas.delete("all")
        width = max(canvas.winfo_width(), 200)
        canvas.create_text(10, 14, text=title, anchor="w",
                           font=("TkDefaultFont", 10, "bold"))
        if not items or max(v for _, v, _ in items) == 0:
            canvas.create_text(width / 2, 120, text="Nothing to show")
            return
        label_w, value_w, top, step = 150, 48, 38, 34
        biggest = max(v for _, v, _ in items)
        room = max(width - label_w - value_w - 24, 20)
        for i, (label, value, colour) in enumerate(items):
            y = top + i * step
            bar_end = label_w + max(room * value / biggest, 1)
            canvas.create_text(10, y + 11, text=label.replace("_", " "), anchor="w")
            canvas.create_rectangle(label_w, y, bar_end, y + 22, fill=colour, outline="")
            canvas.create_text(bar_end + 6, y + 11, text=f"{value:,}", anchor="w")

    #  alerts
    def _build_alerts(self):
        top = ttk.Frame(self.alerts_tab)
        top.pack(fill="x")
        ttk.Label(top, text="Risk level").pack(side="left")
        self.level_var = tk.StringVar(value=ALL)
        level_box = ttk.Combobox(top, textvariable=self.level_var, state="readonly",
                                 width=10, values=[ALL] + LEVELS_HIGH_TO_LOW)
        level_box.pack(side="left", padx=(4, 14))
        ttk.Label(top, text="Outcome").pack(side="left")
        self.outcome_var = tk.StringVar(value=ALL)
        outcome_box = ttk.Combobox(top, textvariable=self.outcome_var, state="readonly",
                                   width=12, values=[ALL, "investigate", "review"])
        outcome_box.pack(side="left", padx=4)


        for box in (level_box, outcome_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.fill_alerts())
        self.alert_count_var = tk.StringVar()
        ttk.Label(top, textvariable=self.alert_count_var).pack(side="right")

        columns = ("rank", "id", "score", "level", "outcome", "amount", "counterparty")
        heads = ("#", "ID", "Score", "Level", "Outcome", "Amount", "Paid by / to")
        widths = (40, 80, 60, 80, 90, 120, 260)
        table = ttk.Frame(self.alerts_tab)
        table.pack(fill="x", pady=(8, 0))
        self.alert_tree = ttk.Treeview(table, columns=columns,
                                       show="headings", height=10, selectmode="browse")
        for col, head, width in zip(columns, heads, widths):
            self.alert_tree.heading(col, text=head)
            self.alert_tree.column(col, width=width,
                                   anchor="e" if col in ("rank", "score", "amount") else "w")
        
        for level, colour in LEVEL_ROW_COLOUR.items():
            self.alert_tree.tag_configure(level, background=colour)
        scroll = ttk.Scrollbar(table, command=self.alert_tree.yview)
        self.alert_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.alert_tree.pack(side="left", fill="x", expand=True)
        self.alert_tree.bind("<<TreeviewSelect>>", lambda _e: self.show_alert())

        self.explain = tk.Text(self.alerts_tab, height=10, wrap="word",
                               state="disabled", background="#fafafa")
        self.explain.pack(fill="both", expand=True, pady=(8, 0))

    def fill_alerts(self):
        rows = filter_assessments(self.session.report.get("assessments", []),
                                  self.level_var.get(), self.outcome_var.get())
        self.alert_tree.delete(*self.alert_tree.get_children())
        self.alert_by_iid = {}
        for rank, a in enumerate(rows, start=1):
            iid = a["transaction_id"]
            self.alert_by_iid[iid] = a
            self.alert_tree.insert("", "end", iid=iid, tags=(a["level"],), values=(
                rank, iid, a["score"], a["level"], a["outcome"], f"{a['amount']:,.2f}",
                a["pay_source_recipient"]))
        total = len(self.session.report.get("assessments", []))
        self.alert_count_var.set(f"Showing {len(rows)} of {total} flagged")
        self._set_text(self.explain, "Select a flagged transaction to see why it was flagged."
                       if rows else "No flagged transactions match these filters.")

    def show_alert(self):
        selected = self.alert_tree.selection()
        if selected:
            self._set_text(self.explain, explanation_text(self.alert_by_iid[selected[0]]))

    # transactions
    def _build_records(self):
        top = ttk.Frame(self.records_tab)
        top.pack(fill="x")
        ttk.Label(top, text="Search").pack(side="left")
        self.search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.search_var, width=26).pack(side="left", padx=(4, 14))
        self.search_var.trace_add("write", lambda *_: self.fill_records())
        ttk.Label(top, text="Type").pack(side="left")
        self.type_var = tk.StringVar(value=ALL)
        type_box = ttk.Combobox(top, textvariable=self.type_var, state="readonly",
                                width=16, values=[ALL] + dm.TRANSACTION_TYPES)
        type_box.pack(side="left", padx=4)
        type_box.bind("<<ComboboxSelected>>", lambda _e: self.fill_records())
        self.only_flagged_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Flagged only", variable=self.only_flagged_var,
                        command=self.fill_records).pack(side="left", padx=10)

        ttk.Label(top, text="Find by ID").pack(side="left", padx=(20, 0))
        self.find_var = tk.StringVar()
        find_entry = ttk.Entry(top, textvariable=self.find_var, width=10)
        find_entry.pack(side="left", padx=4)
        find_entry.bind("<Return>", lambda _e: self.find_id())
        ttk.Button(top, text="Find", command=self.find_id).pack(side="left")
        self.find_msg_var = tk.StringVar()
        ttk.Label(top, textvariable=self.find_msg_var).pack(side="left", padx=8)

        columns = ("id", "date", "time", "type", "method", "dir", "who", "amount",
                   "expected", "flag")
        heads = ("ID", "Date", "Time", "Type", "Method", "Dir", "Paid by / to",
                 "Amount", "Expected", "Flag")
        widths = (75, 85, 55, 110, 100, 40, 200, 110, 110, 50)
        self.rec_detail = tk.Text(self.records_tab, height=12, wrap="word",
                                  state="disabled", background="#fafafa")
        self.rec_detail.pack(fill="x", pady=(8, 0), side="bottom")
        table = ttk.Frame(self.records_tab)
        table.pack(fill="both", expand=True, pady=(8, 0))
        self.rec_tree = ttk.Treeview(table, columns=columns,
                                     show="headings", height=10, selectmode="browse")
        for col, head, width in zip(columns, heads, widths):
            self.rec_tree.heading(col, text=head)
            self.rec_tree.column(col, width=width,
                                 anchor="e" if col in ("amount", "expected") else "w")
        for level, colour in LEVEL_ROW_COLOUR.items():
            self.rec_tree.tag_configure(level, background=colour)
        scroll = ttk.Scrollbar(table, command=self.rec_tree.yview)
        self.rec_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.rec_tree.pack(side="left", fill="both", expand=True)
        self.rec_tree.bind("<<TreeviewSelect>>", lambda _e: self.show_record())

    def fill_records(self):
        rows = filter_records(self.session.records, self.search_var.get(),
                              self.type_var.get())
        flags = {f["transaction_id"] for f in self.session.flagged}
        levels = {a["transaction_id"]: a["level"]
                  for a in self.session.report.get("assessments", [])}
        if self.only_flagged_var.get():
            rows = [r for r in rows if r["transaction_id"] in flags]
        self.rec_tree.delete(*self.rec_tree.get_children())
        for r in rows:
            tid = r["transaction_id"]
            self.rec_tree.insert("", "end", iid=tid, tags=(levels.get(tid, ""),), values=(
                tid, r["date"], r["time"], r["transaction_type"], r["payment_method"],
                r["direction"], r["pay_source_recipient"], f"{r['amount']:,.2f}",
                f"{r['expected_amount']:,.2f}", "!" if tid in flags else ""))
        self.set_message(f"{len(rows)} of {len(self.session.records)} transactions shown")

    def show_record(self):
        selected = self.rec_tree.selection()
        if not selected:
            return
        record, _ = transaction_monitor.find_by_id(self.session.records, selected[0])
        if record is None:
            return
        flag = next((f for f in self.session.flagged
                     if f["transaction_id"] == record["transaction_id"]), None)
        self._set_text(self.rec_detail, record_text(record, flag))

    def find_id(self):
        """Find a record by ID with the binary search from transaction_monitor."""
        text = self.find_var.get().strip()
        if not text:
            return
        record, comparisons = transaction_monitor.find_by_id(self.session.records, text)
        if record is None:
            self.find_msg_var.set(f"Not found ({comparisons} comparisons)")
            return
        tid = record["transaction_id"]
        self.find_msg_var.set(f"Found {tid} in {comparisons} comparisons "
                              f"(of {len(self.session.records)} records)")
        if not self.rec_tree.exists(tid):          # the record is not in the filtered list, so reset the filters
            self.search_var.set("")
            self.type_var.set(ALL)
            self.only_flagged_var.set(False)
            self.fill_records()
        self.rec_tree.selection_set(tid)
        self.rec_tree.see(tid)
        self.tabs.select(self.records_tab)

    #  refresh
    def refresh_cards(self):
        report = self.session.report
        if not report:
            return
        self.card_vars["total"].set(f"{report['total_assessed']:,}")
        self.card_vars["flagged"].set(f"{report['total_flagged']:,}")
        self.card_vars["not_flagged"].set(f"{not_flagged_count(report):,}")
        self.card_vars["investigate"].set(f"{report['outcomes']['investigate']:,}")
        self.card_vars["review"].set(f"{report['outcomes']['review']:,}")

    def refresh_all(self):
        state = "monitoring up to date" if self.session.monitored else "monitoring not run"
        self.set_message(f"User: {self.session.user or '-'}   |   "
                         f"{len(self.session.records)} records   |   {state}",
                         permanent=True)
        self.refresh_cards()
        self.draw_charts()
        self.fill_alerts()
        self.fill_records()

    def set_message(self, text, permanent=False):
        """Status bar: user / record count / monitoring state, then the
        latest message."""
        if permanent:
            self.base_message = text
            self.status_var.set(text)
        else:
            self.status_var.set(f"{self.base_message}   |   {text}")

    def rerun(self):
        analyse(self.session)
        self.refresh_all()

    @staticmethod
    def _set_text(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")


#  MENU FEATURE
def show_dashboard(session):
    """Menu option 6: open the dashboard. Returns when the window is closed."""
    if tk is None:
        print("\n  The dashboard needs Tkinter, which is not available here.")
        print("  Install Tkinter and try again.")
        return
    try:
        root = tk.Tk()
    except tk.TclError as err:
        print(f"\n  Could not open a window: {err}")
        return
    print("\n  Dashboard opened. Close the window to return to the menu.")
    DashboardApp(root, session)
    root.mainloop()


if __name__ == "__main__":
    # Quick test: load the data file and open the dashboard.
    from main import Session
    demo = Session(user="admin")
    demo.records, _problems = dm.load_records()
    show_dashboard(demo)