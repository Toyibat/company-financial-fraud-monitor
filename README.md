# Company Financial Fraud Detection and Risk Monitoring System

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

### risk_analyze.py

Responsible for applying predefined risk rules, calculating risk scores, assigning risk levels and explaining suspicious indicators.

Control-flow structures, including 'if', 'elif' and 'else' statements, are used to evaluate different transaction conditions and determine appropriate outcomes.

For example:
- If a payment matches the expected amount, it may be classified as satisfactory.
- If a difference is explained by normal payment-processing fees, it may require review or be accounted for.
- If an unexplained discrepancy is identified, it may be flagged for further investigation.

### generate_dataset.py

Generates a synthetic financial transaction dataset tailored to the gadget retail business.

The dataset includes normal transactions and predefined scenarios such as duplicate supplier payments, legitimate supplier instalments, cash-counting discrepancies and supplier overpayments.

Public datasets, including IBM AML, were used as references when designing the synthetic data. A fixed random seed supports reproducibility, allowing consistent results during testing and evaluation.

## DEVELOPMENT STATUS

The project is being developed incrementally, with functionality organised into separate modules.

Current development includes:
- Command-line application structure, administrator authentication and menu navigation.
- CSV transaction loading, validation, saving and transaction management.
- Transaction monitoring checks and transaction searching using binary search.
- Synthetic transaction dataset generation and validation.

The risk analysis module and graphical user interface are still under development.

## FUTURE IMPROVEMENTS

Potential future enhancements include:
- dashboard.py: this will provide the graphical user interface using Python's Tkinter library. It is intended to allow the administrator to interact with the system through a graphical dashboard in addition to the command-line interface.
- Refining duplicate-payment detection and expanding transaction-monitoring scenarios.
- Improving risk scoring and investigation reporting.
- Expanding automated testing and system evaluation.
- Exploring machine learning techniques to complement the existing rule-based monitoring approach.
- Exploring Retrieval-Augmented Generation (RAG) to support investigation explanations and access to relevant financial documentation.