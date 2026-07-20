# HRIS API Client (In/Out Time Tracker)

This is a small Python project designed to fetch employee attendance data (In/Out timings) from the HRIS API, calculate the hours worked per day, and track early leaving balances based on a 2-hour monthly quota policy.

## Prerequisites

- **Python 3.x**: Ensure you have Python installed on your machine.
- **API Token**: You must obtain your personal HRIS authorization token (Bearer token) to hit the API.

## Installation

1. **Open your Terminal (Command Prompt or PowerShell)**
2. **Navigate to the project directory:**
   ```bash
   cd "c:\Users\sarthak.garg\OneDrive - Motherson Group\Documents\hris"
   ```
3. **(Optional but Recommended) Create and activate a Virtual Environment:**
   Creating a virtual environment keeps this project's dependencies separate from your other Python projects.
   ```bash
   # Create the virtual environment
   python -m venv venv

   # Activate it (Windows)
   venv\Scripts\activate
   ```
   *(You should see `(venv)` appear at the beginning of your terminal prompt).*

4. **Install the required dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

Before running the script, you must update the configuration variables inside the script.

1. Open `api_client.py` in your preferred text editor or IDE.
2. Scroll to the very bottom of the file to the `--- Configuration ---` section.
3. Update the following variables:
   - `EMPLOYEE_ID`: Your employee ID.
   - `DATE_FROM`: Start date of the tracking period (e.g., `"26-Jun-2026"`).
   - `DATE_TO`: End date of the tracking period (e.g., `"25-Jul-2026"`).
   - `AUTH_TOKEN`: Replace `"YOUR_AUTHORIZATION_TOKEN_HERE"` with your actual API token.

## Running the Script

Once you have installed the requirements and added your token, execute the script by running:

```bash
python api_client.py
```

## How It Works

- **Daily Target**: The script assumes a target of **9 hours and 15 minutes** of work per day.
- **Early Leave Tracking**: It analyzes the API response to find the days where your worked hours were greater than 0 but less than 9 hours and 15 minutes.
- **Quota Tracking**: It calculates the time shortfall, marks it as early leaving, and deducts it from a **2-hour** total allowed policy.
- **Summary Report**: The output will print a summary of your daily timings, the exact dates you took early leave, the duration of each early leave, and how much early leave balance you have remaining.

## Troubleshooting

- **"Unknown Date" or "0:0" Totals**: The API might use different JSON keys for the data than the script initially guesses (like `AttendanceDate` instead of `Date`). If this happens, uncomment the line `print(json.dumps(data, indent=4))` in the `fetch_in_out_time` function in `api_client.py` to see the raw API output, and adjust the field names accordingly around lines 36-40.
- **Unauthorized (401) Error**: Double-check that your `AUTH_TOKEN` is correct, copied in its entirety without extra spaces, and hasn't expired.
