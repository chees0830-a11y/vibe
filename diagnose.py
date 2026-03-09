"""
Chrome Driver & Config Diagnostic Script (ASCII only)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

print("=" * 60)
print("1. ENV CHECK")
print("=" * 60)
chrome_dir = os.getenv('CHROME_USER_DATA_DIR', '')
print(f"  CHROME_USER_DATA_DIR : {chrome_dir}")
print(f"  CHROME_PROFILE_NAME  : {os.getenv('CHROME_PROFILE_NAME')}")

print()
print("=" * 60)
print("2. CHROME PROFILE DIRECTORY EXISTS?")
print("=" * 60)
if os.path.exists(chrome_dir):
    print(f"  [OK] Path exists: {chrome_dir}")
    profile_path = os.path.join(chrome_dir, os.getenv('CHROME_PROFILE_NAME', 'Default'))
    if os.path.exists(profile_path):
        print(f"  [OK] Profile exists: {profile_path}")
    else:
        print(f"  [FAIL] Profile NOT found: {profile_path}")
        print("  Profiles found in User Data:")
        for d in os.listdir(chrome_dir):
            if os.path.isdir(os.path.join(chrome_dir, d)):
                print(f"    - {d}")
else:
    print(f"  [FAIL] Path does NOT exist: {chrome_dir}")

from config import TARGET_BUILDINGS
print()
print("=" * 60)
print("3. BUILDINGS.JSON LOAD CHECK")
print("=" * 60)
if TARGET_BUILDINGS:
    print(f"  [OK] {len(TARGET_BUILDINGS)} buildings loaded")
    for b in TARGET_BUILDINGS[:2]:
        print(f"    {b}")
else:
    print("  [FAIL] Target buildings list is EMPTY")

print()
print("=" * 60)
print("4. CHROME DRIVER INIT TEST")
print("=" * 60)
print("  (Close all Chrome windows before this test!)")

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

options = Options()
if chrome_dir:
    options.add_argument(f"user-data-dir={chrome_dir}")
options.add_argument(f"profile-directory={os.getenv('CHROME_PROFILE_NAME', 'Default')}")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)

try:
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    print("  [OK] Chrome Driver started successfully!")
    print(f"  Current URL: {driver.current_url}")
    driver.quit()
except Exception as e:
    print(f"  [FAIL] Chrome Driver Error:")
    print(f"  {e}")
