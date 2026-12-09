# Company Financial Fraud Detection and Risk Monitoring System

**I acknowledge the use of ChatGPT (OpenAI, https://chatgpt.com/) to review the README for clarity, structure, completeness and technical presentation. The feedback was considered when preparing the final version.**

## PURPOSE

This project is a Python-based financial transaction monitoring application designed for a small gadget retail business. Its purpose is to help the business administrator identify suspicious financial activity, notice discrepancies between recorded sales and bank transactions, and highlight transactions that may require further investigation.

The system acts as a decision-support tool. It flags unusual activity for human review rather than automatically concluding that fraud has occurred.

## OVERVIEW

The application is broken into separate Python modules, each responsible for a specific part of the system's functionality.

### main.py

Acts as the application's entry point. It starts the command-line application, handles administrator authentication, presents the main menu and manages navigation between the different features.

### data_manager.py

Handles the loading, validation, saving and management of transaction records stored in CSV files.

Data structures such as dictionaries and lists are used to organise and manage transaction records. File-handling techniques support reading and writing transaction data.

### transaction_monitor.py

Responsible for examining financial records, matching related transactions and identifying discrepancies or suspicious transaction patterns.

Monitoring checks include amount mismatches, missing expected records, duplicate supplier payments and potential split transactions.

Binary search is also implemented to locate specific transactions efficiently using transaction IDs, provided the records are sorted by the search key.

### test_monitor.py
Runs each monitoring check on the dataset.

### risk_analyze.py

Responsible for applying predefined risk rules, calculating risk scores, assigning risk levels and explaining suspicious indicators.

Control-flow structures, including 'if', 'elif' and 'else' statements, are used to evaluate different transaction conditions and determine appropriate outcomes.

For example:
- If a payment matches the expected amount, it is satisfactory.
- If a difference is explained by normal payment-processing fees, it may require review or be accounted for.
- If an unexplained discrepancy is identified, it may be flagged for further investigation.

### generate_dataset.py

Generates a synthetic financial transaction dataset tailored to the gadget retail business.

The dataset includes normal transactions and predefined scenarios such as duplicate supplier payments, legitimate supplier instalments, cash-counting discrepancies and supplier overpayments.

Public datasets, including IBM AML, were used as references when designing the synthetic data. A fixed random seed supports reproducibility, allowing consistent results during testing and evaluation.
### gui.py

The graphical version of the whole menu, built with Tkinter. It shows a masked login window, loading of the CSV file, a form for adding a transaction, search by ID, running the monitoring checks, a risk report with an explanation for each flagged transaction, logout, and a button that opens the dashboard.

### dashboard.py
The Tkinter investigation dashboard, with Overview, Alerts and Transactions tabs. It shows summary figures and charts, a ranked list of alerts that can be filtered by risk level and outcome, and a searchable list of transactions with Find by ID.

## HOW TO RUN

From the project folder:

- Command-line application: python src/main.py
- Graphical application: python src/gui_app.py
- Dashboard on its own: python src/dashboard.py
- Regenerate the dataset: python src/generate_dataset.py
- Run the monitoring test: python test_monitor.py

Log in with the administrator account defined in main.py. Records must be loaded before search, monitoring, the risk report, the dashboard or adding a transaction can be used.

## DEVELOPMENT STATUS

**Current functionality:**

Command-line application with administrator login (three attempts), table-driven menu and navigation.
CSV transaction loading, validation, saving and adding new transactions.
Transaction monitoring checks and transaction searching using binary search.
Risk analysis: scoring, risk levels, outcomes and explanations.
Tkinter application with the same functions as the command-line menu, and an investigation dashboard.
Synthetic transaction dataset generation and validation (438 transactions, each with a known scenario and expected outcome).

## LIMITATIONS

- The command-line login reads the password with input() because getpass did not work in the development terminal, so the password is visible. The graphical login masks it.
- The only account is defined in the source code, and its password is stored as an unsalted SHA-256 hash.
- The large-amount and off-hours checks exist but are not enabled in the main pipeline.
- A duplicate payment is missed when its expected amount equals its amount.
Some thresholds are repeated in more than one file, and the explanation text is formatted in both main.py and dashboard.py.


## FUTURE IMPROVEMENTS

Potential future enhancements include:

- Security: read the password with getpass in a real terminal, use salted hashing such as hashlib.scrypt, and keep credentials out of the source code.
- Enabling the large-amount and off-hours checks in the main pipeline and testing them on messier data.
- Refining duplicate-payment detection (for example by comparing expected amounts per invoice) and expanding transaction-monitoring scenarios.
- Expanding automated testing and evaluating the system on more realistic data, measuring false positives and false negatives.
- Exploring machine learning techniques to complement the existing rule-based monitoring approach.
- Exploring Retrieval-Augmented Generation (RAG) to retrieve similar past cases and support explanations and access to the relevant company financial documentation.