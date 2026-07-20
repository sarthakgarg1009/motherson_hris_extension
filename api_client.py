import requests
import json
from datetime import timedelta

def process_in_out_data(data):
    """
    Analyzes the API data to list timings and calculate early leaving.
    """
    # 1. Parse string if API returns JSON embedded in a string
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            print("Warning: API returned a string that is not valid JSON.")
            return

    # Try to find the list of records in the response
    records = data
    if isinstance(data, dict):
        # Look for the first list inside the dictionary
        for key, value in data.items():
            if isinstance(value, list):
                records = value
                break
                
    if not isinstance(records, list):
        print("Warning: Could not find a list of records in the data.")
        print("Raw Data:", json.dumps(data, indent=2))
        return

    # Configuration for early leaving policy
    TARGET_HOURS = timedelta(hours=9, minutes=15)
    MAX_EARLY_LEAVE = timedelta(hours=2)
    total_early_leave_used = timedelta(0)
    early_leave_days = []

    print("\n" + "="*45)
    print("               IN/OUT TIMINGS")
    print("="*45)
    
    for row in records:
        # Extract fields based on actual API response
        date = row.get('entry_date', 'Unknown Date')
        if 'T' in date:  # Convert '2026-06-26T00:00:00' -> '2026-06-26'
            date = date.split('T')[0]
            
        in_time = row.get('InTime', '-')
        out_time = row.get('OutTime', '-')
        
        # Look for the total hours worked today
        total_hours_str = row.get('totalhrs', '0:00')
        
        extra_info = ""
        # If today is a working day and OutTime is the same as InTime (or empty), calculate leave time
        if in_time not in ('-', 'WOF') and (out_time == in_time or not out_time):
            try:
                in_h, in_m = map(int, in_time.split(':'))
                in_td = timedelta(hours=in_h, minutes=in_m)
                leave_td = in_td + TARGET_HOURS
                
                leave_h = leave_td.seconds // 3600
                leave_m = (leave_td.seconds // 60) % 60
                
                # Convert to 12-hour format for readability
                ampm = "PM" if leave_h >= 12 else "AM"
                disp_h = leave_h if leave_h <= 12 else leave_h - 12
                if disp_h == 0: disp_h = 12
                
                extra_info = f"  <-- To complete 9h15m, you should leave at {disp_h:02d}:{leave_m:02d} {ampm} ({leave_h:02d}:{leave_m:02d})"
            except Exception:
                pass
        
        print(f"Date: {date} | In: {in_time} | Out: {out_time} | Total: {total_hours_str}{extra_info}")
        
        # Parse total hours (assuming format "HH:MM")
        worked_time = timedelta(0)
        try:
            if isinstance(total_hours_str, str) and ':' in total_hours_str:
                parts = total_hours_str.split(':')
                h, m = int(parts[0]), int(parts[1])
                worked_time = timedelta(hours=h, minutes=m)
            elif isinstance(total_hours_str, (int, float)): # If it's a decimal like 8.5
                worked_time = timedelta(hours=total_hours_str)
        except Exception:
            pass # Ignore parsing errors for missing/invalid data

        # Check for early leaving (Only count days where the person actually worked)
        if timedelta(0) < worked_time < TARGET_HOURS:
            shortfall = TARGET_HOURS - worked_time
            total_early_leave_used += shortfall
            
            # Format shortfall to H:M
            shortfall_hrs = shortfall.seconds // 3600
            shortfall_mins = (shortfall.seconds // 60) % 60
            
            early_leave_days.append({
                'date': date,
                'shortfall_str': f"{shortfall_hrs}h {shortfall_mins}m"
            })

    # Summary Output
    print("\n" + "="*45)
    print("           EARLY LEAVING SUMMARY")
    print("="*45)
    
    if not early_leave_days:
        print("No early leaving taken in this period.")
    else:
        for day in early_leave_days:
            print(f"Date: {day['date']} | Early Leave Taken: {day['shortfall_str']}")

    used_hrs = total_early_leave_used.seconds // 3600
    used_mins = (total_early_leave_used.seconds // 60) % 60
    
    left = MAX_EARLY_LEAVE - total_early_leave_used
    
    print("-" * 45)
    print(f"Total Early Leave Allowed : 2h 0m")
    print(f"Total Early Leave Used    : {used_hrs}h {used_mins}m")
    
    if left.total_seconds() < 0:
        exceeded = total_early_leave_used - MAX_EARLY_LEAVE
        exceeded_hrs = exceeded.seconds // 3600
        exceeded_mins = (exceeded.seconds // 60) % 60
        print(f"Total Early Leave Left    : 0h 0m")
        print(f"\n⚠️  WARNING: You exceeded the early leave limit by {exceeded_hrs}h {exceeded_mins}m!")
    else:
        left_hrs = left.seconds // 3600
        left_mins = (left.seconds // 60) % 60
        print(f"Total Early Leave Left    : {left_hrs}h {left_mins}m")
    print("="*45 + "\n")


def fetch_in_out_time(employee_id, date_from, date_to, auth_token):
    # API Endpoint
    url = "https://hrisone.mindeservices.com/ats/api/InOutTime/GetInOutTimeDetail"
    
    params = {
        "employeeID": employee_id,
        "dateFrom": date_from,
        "dateTo": date_to
    }
    
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    
    try:
        print(f"Fetching data from {url}...")
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status() 
        
        data = response.json()
        print("Successfully fetched data!")
        
        # Uncomment this to see the raw JSON if you need to debug field names:
        # print(json.dumps(data, indent=4)) 
        
        # Process and analyze the data
        process_in_out_data(data)
        
        return data
        
    except requests.exceptions.RequestException as e:
        print(f"\nError fetching data: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response status code: {e.response.status_code}")
            print(f"Response text: {e.response.text}")
        return None

if __name__ == "__main__":
    # --- Configuration ---
    EMPLOYEE_ID = "undefined"
    DATE_FROM = "26-Jun-2026"
    DATE_TO = "25-Jul-2026"
    
    # IMPORTANT: Put your actual authorization token here
    AUTH_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6IkU3QzRFMEU4NEM0ODBCRDFDMjhFM0NDQ0I2ODBBMUEwRDdENjY0MUQiLCJ0eXAiOiJKV1QiLCJ4NXQiOiI1OFRnNkV4SUM5SENqanpNdG9DaG9OZldaQjAifQ.eyJuYmYiOjE3ODQxMTE2MDcsImV4cCI6MTgxNTY0NzYwNywiaXNzIjoiaHR0cHM6Ly9ocmlzb25lLm1pbmRlc2VydmljZXMuY29tL2lkc2VydmVyIiwiYXVkIjpbImh0dHBzOi8vaHJpc29uZS5taW5kZXNlcnZpY2VzLmNvbS9pZHNlcnZlci9yZXNvdXJjZXMiLCJFQ0RNIiwiSFJNUyIsIk15U3BhY2UiLCJWTVMiLCJUTVMiLCJHRU0iLCJFTVMiLCJQQVMiLCJQUE0iXSwiY2xpZW50X2lkIjoiaHJpc29uZS5taW5kZXNlcnZpY2VzLmNvbSIsInN1YiI6IjYxNjEzODkiLCJhdXRoX3RpbWUiOjE3ODQxMTE2MDMsImlkcCI6ImxvY2FsIiwiaWQiOiI2MTYxMzg5IiwibmFtZSI6IlNhcnRoYWsgIEdhcmciLCJlbWFpbCI6IlNBUlRIQUsuR0FSR0BNT1RIRVJTT04uQ09NIiwicm9sZSI6IkxSTiIsInByb2ZpbGUiOiJ7XCJVc2VySURcIjo2MTYxMzg5LFwiRW1wbG95ZWVJRFwiOlwiODQ1NFwiLFwiRW1wbG95ZWVHVUlfSURcIjpcIjY1ODQ2MWY0LTNkZTItNDRkOS04NGI3LTExNTQ0N2Y2NTRmZlwiLFwiVXNlck5hbWVcIjpcIlNBUlRIQUsuR0FSR1wiLFwiUGFzc3dvcmRcIjpudWxsLFwiVXNlckZ1bGxOYW1lXCI6XCJTYXJ0aGFrICBHYXJnXCIsXCJFbWFpbFwiOlwiU0FSVEhBSy5HQVJHQE1PVEhFUlNPTi5DT01cIixcIkxhc3RMb2dpblwiOlwiMjAyNi0wNy0xNVQxNjowMzoyNy4xOTgwMzY3KzA1OjMwXCIsXCJMYW5ndWFnZVwiOm51bGwsXCJDb21wYW55SURcIjpcIk1UQ1wiLFwiRG9tYWluXCI6XCJNSU5EXCIsXCJUb2tlbl9JZFwiOm51bGwsXCJFQ0RNX1NlcnZlcklkXCI6XCIwXCIsXCJJUF9BZGRyZXNzXCI6XCIxMC4yNTAuMzguMTA2XCIsXCJQcm92aWRlck5hbWVcIjpudWxsLFwiVXNlclBob3RvXCI6XCJcIixcIlVzZXJGaXJzdExvZ2luXCI6XCIwMVwiLFwiU2Vzc2lvblRpbWVPdXRcIjowLFwiUmVtZW1iZXJNZVwiOmZhbHNlLFwiTGVnYWxFbnRpdHlJRFwiOjQ0MDExLFwiT3BlcmF0aW5nQ29tcGFueUlEXCI6MzMwNDEsXCJMb2dpblJvbGVzXCI6W3tcIlJvbGVJRFwiOjQxLFwiQXBwSURcIjo2LFwiUm9sZUNvZGVcIjpcIkxSTlwiLFwiUm9sZURlc2NyaXB0aW9uXCI6XCJMZWFybmVyXCIsXCJBcHBfQ29kZVwiOlwiTE1TXCJ9XSxcIkFwcENvZGVcIjpudWxsfSIsImVtcGxveWVlLnByb2ZpbGUiOiJ7XCJFbXBsb3llZUlEXCI6MTA0MTg5LFwiRW1wbG95ZWVVSURcIjpcIjY1ODQ2MWY0LTNkZTItNDRkOS04NGI3LTExNTQ0N2Y2NTRmZlwiLFwiRW1wVHlwZVwiOlwic3RcIixcIkRhdGVPZkpvaW5pbmdcIjpcIjIwMjUtMTEtMjFUMDA6MDA6MDBcIixcIkNvbXBhbnlGdWxsTmFtZVwiOlwiTW90aGVyc29uIFRlY2hub2xvZ3kgU2VydmljZXMgTGltaXRlZFwiLFwiVXNlclBob3RvXCI6XCJcIixcIlJlcG9ydGluZ01hbmFnZXJcIjpcIjEwNzI5NFwiLFwiVGVuSURcIjoyMjAzOSxcIlRlblNob3J0Q29kZVwiOlwiTUlORFwiLFwiTGVnRW50U2hvcnRDb2RlXCI6XCJNVENcIixcIkRlc2lnbmF0aW9uXCI6XCJTZW5pb3IgRW5naW5lZXJcIn0iLCJlbXBsb3llZS5hcHBsaWNhdGlvbnMiOiJbe1wiQXBwSURcIjoxLFwiQXBwQ29kZVwiOlwiRUNETVwiLFwiQXBwRGVzY3JpcHRpb25cIjpcIkVDRE0gQWRtaW5cIixcIkNvbm5lY3Rpb25JRFwiOjB9LHtcIkFwcElEXCI6MyxcIkFwcENvZGVcIjpcIkhSTVNcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJIb21lXCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjQsXCJBcHBDb2RlXCI6XCJBVFNcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJBdHRlbmRhbmNlXCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjUsXCJBcHBDb2RlXCI6XCJQTVNcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJQZXJmb3JtYW5jZVwiLFwiQ29ubmVjdGlvbklEXCI6MH0se1wiQXBwSURcIjo2LFwiQXBwQ29kZVwiOlwiTE1TXCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiZS1MZWFybmluZyBcIixcIkNvbm5lY3Rpb25JRFwiOjB9LHtcIkFwcElEXCI6NyxcIkFwcENvZGVcIjpcIlRNU1wiLFwiQXBwRGVzY3JpcHRpb25cIjpcIlRyYWluaW5nXCIsXCJDb25uZWN0aW9uSURcIjoxMH0se1wiQXBwSURcIjo4LFwiQXBwQ29kZVwiOlwiVk1TXCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiVmlzaXRvclwiLFwiQ29ubmVjdGlvbklEXCI6MTJ9LHtcIkFwcElEXCI6OSxcIkFwcENvZGVcIjpcIk15U3BhY2VcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJNeSBQcm9maWxlXCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjEwLFwiQXBwQ29kZVwiOlwiSk9CU1wiLFwiQXBwRGVzY3JpcHRpb25cIjpcIlJlY3J1aXRtZW50XCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjExLFwiQXBwQ29kZVwiOlwiSk1TXCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiT24tQm9hcmRpbmdcIixcIkNvbm5lY3Rpb25JRFwiOi0xfSx7XCJBcHBJRFwiOjEyLFwiQXBwQ29kZVwiOlwiRUFTWVwiLFwiQXBwRGVzY3JpcHRpb25cIjpcIkVhc3lcIixcIkNvbm5lY3Rpb25JRFwiOjB9LHtcIkFwcElEXCI6NDEsXCJBcHBDb2RlXCI6XCJNeVByb2ZpbGVcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJNeSBTcGFjZVwiLFwiQ29ubmVjdGlvbklEXCI6MH0se1wiQXBwSURcIjo0MixcIkFwcENvZGVcIjpcIk9yZ0NoYXJ0XCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiT3JnYW5pemF0aW9uIENoYXJ0XCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjQzLFwiQXBwQ29kZVwiOlwiTXlUZWFtXCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiVGVhbSAmIFByb2ZpbGVcIixcIkNvbm5lY3Rpb25JRFwiOi0xfSx7XCJBcHBJRFwiOjQ3LFwiQXBwQ29kZVwiOlwiMzYwXCIsXCJBcHBEZXNjcmlwdGlvblwiOlwiMzYwIEZlZWRiYWNrXCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjQ4LFwiQXBwQ29kZVwiOlwiSFJBbmFseXRpY3NcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJIUiBBbmFseXRpY3MgXCIsXCJDb25uZWN0aW9uSURcIjowfSx7XCJBcHBJRFwiOjQ5LFwiQXBwQ29kZVwiOlwiRURPQ1wiLFwiQXBwRGVzY3JpcHRpb25cIjpcImVNUHJvLURvY3NcIixcIkNvbm5lY3Rpb25JRFwiOjB9LHtcIkFwcElEXCI6NTAsXCJBcHBDb2RlXCI6XCJKT1lcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJKb3lAV29ya1wiLFwiQ29ubmVjdGlvbklEXCI6MH0se1wiQXBwSURcIjo1MSxcIkFwcENvZGVcIjpcIlBBU1wiLFwiQXBwRGVzY3JpcHRpb25cIjpcIklNUEFDVFwiLFwiQ29ubmVjdGlvbklEXCI6MH0se1wiQXBwSURcIjo1MixcIkFwcENvZGVcIjpcIkVNU1wiLFwiQXBwRGVzY3JpcHRpb25cIjpcIkV4aXQgTWFuYWdlbWVudCBTeXN0ZW1cIixcIkNvbm5lY3Rpb25JRFwiOjV9LHtcIkFwcElEXCI6NTMsXCJBcHBDb2RlXCI6XCJUQUxcIixcIkFwcERlc2NyaXB0aW9uXCI6XCJUcmFpbmluZyAmIExlYXJuaW5nXCIsXCJDb25uZWN0aW9uSURcIjowfV0iLCJzY29wZSI6WyJvcGVuaWQiLCJwcm9maWxlIiwiZW1wbG95ZWUucHJvZmlsZSIsImVtcGxveWVlLmFwcGxpY2F0aW9ucyIsIkVDRE0iLCJIUk1TIiwiTXlTcGFjZSIsIlZNUyIsIlRNUyIsIkdFTSIsIkVNUyIsIlBBUyIsIlBQTSJdLCJhbXIiOlsicHdkIl19.OgNdOPKESKvkYEizfxwa_2aI6BUvKqpl99ZX5M7cRSDWq5kEt9xCH0j7mxagBX-jqzXBO8fdLmqY4MTqtibQw332m4sEAiVKHOvMUJ79qekCgSihYZPSKbVjSomaFjg68-fLsNSobCuZQGubHxEtmpUreAFbL4UPnjkH39RoLYp1L_kAqrIZqKOnnnrXdWEArGd-5ncDEEYf85RgdkMX-BWB_6zsyVH6xr-4-o6V-1NyzHnkJUbcgvSmwvMRZLtIOPuMjh0XqxeW2fpfgw8SQhJkmsDYhu_tLY6NTyC7WYuQfE9WJLxhLQ30JavEvOpjqY9IPGnSXAvASjHWi1Fs8jLILwIrivVtCjihwayrTawuC8OhvS2uEptwM1S3u2q37pGO21ePfnSHgdhaqn5TsIOHnzquW4aVoT_feb9IqogNXJ9ZXGR2BPqZ0Hwz5_EmzxX85tXsLKxB-QZLPTkGBOuJm8JOqgle7y_HyrA7KNE1zV1241z6OsgGZGKl7jJSkwf3pGRcEqFwX1RFss-EQS3Lit4lK2qhYG_ys4MY0pVLsqbcDzervgApILXl1SJowcdrYipOSwLetGzoCpVWbKcGvSlHN89Qkch5mpwkoKsvtfoMRxEODeytH9HV2WF41rcWeFVZZJDARm6VeZLWtxMAU8mCJOGl2tL7o61zD3Y" 
    
    fetch_in_out_time(EMPLOYEE_ID, DATE_FROM, DATE_TO, AUTH_TOKEN)
