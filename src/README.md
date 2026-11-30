
## PURPOSE
This directory contains the Python source files responsible for the application's core functionality. Each module handles a specific part of the system to keep the code organised and maintainable.

## MODULE OVERVIEW

### 'main.py'
The main entry point of the command-line application. It handles administrator login, displays the main menu, manages user interaction and controls navigation between application features.

### data_manager.py'
Handles transaction data management, including loading records from CSV files, validating transaction details, saving records and adding new transactions. It uses Python data structures such as lists and dictionaries to manage records.

### 'transaction_monitor.py'
Contains the transaction monitoring functions used to examine financial records and identify potential discrepancies. It includes checks for suspicious transaction patterns and uses binary search to locate transactions by ID when records are sorted.

### 'risk_analyze.py'
Responsible for analysing monitoring results, applying predefined risk rules and assigning risk levels to flagged transactions. It is being developed to provide explanations that support further investigation.

### 'generate_dataset.py'
Generates synthetic financial transaction records for testing and demonstrating the application. The dataset includes normal transactions and predefined scenarios representing different financial discrepancies and suspicious activities.

##  NOTES
The source code is organised in separate modules to support modularity and easy maintenance. Modules are integrated through the main application as development progresses.