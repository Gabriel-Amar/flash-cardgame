"""
Debug script: loads question 11 (the one from the user's screenshot),
clicks Show Answers, then saves the full page source and a screenshot.
Run once, then inspect debug_source.html to see the real DOM.
"""
import sys, io, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

COOKIES = [
    {"name": "__fjsid",        "value": "493615bd0babae77f79efb6139bf3103",   "domain": "www.freecram.com", "path": "/"},
    {"name": "ASP.NET_SessionId","value": "y5iavhu3tk0fbnn3jmv5mdlv",        "domain": "www.freecram.com", "path": "/"},
    {"name": "cf_clearance",   "value": "QmlXnECj42i20Gn_riRYlA_30EjRrO6HOyDBAI6.3eY-1782745837-1.2.1.1-9gt.m.UhTKGsMI0CG0wpHyD_MsfRweVUnN3A3DYNqc6gnUXjf6x7jARB92NJcp8HxAMLhXl0Nq0msBy0fNTtxRuZ71KvGJA5h6vXsBSO931S0GdhvjTWsJDqpno.LuYkoxSumDUuxMN40y0CfeTDOGP.zGaBU_Ty.O8u9ShgRq.UbpkrX6lffeGRICFh_ypS5KLU2qnIAw8FZ7YxDWH3R9mI90yZ.xlQxqanwGWmwHdVJzT_xq5_I82UI5rN5heznBMzZHdyZvbwY6buxfMtzv.vRlSAXzBLxhKmeTd1W3lfIuOAM39ZSGp0X1sTivuucmDQDhf.FRoqu5wSeQitrw",
                                "domain": ".freecram.com", "path": "/", "secure": True},
    {"name": "ClientID",       "value": "0a893b4254262d4e4d11733f5846b8fd",   "domain": "www.freecram.com", "path": "/"},
    {"name": "Member",         "value": "2Trcd5kC5UCKs+HnJIk5UxxJ+92eDaHIpuQcqGiOz4pEun3UCE0/tWdpVEnf5sLFRCtyn6KQMYWpbjcqxoSGVJxKZOb9JeTUEYxj519Apyg=",
                                "domain": "www.freecram.com", "path": "/"},
    {"name": "MemberIntID",    "value": "105531",                              "domain": "www.freecram.com", "path": "/"},
    {"name": "MemberStringID", "value": "floccocam@gmail.com",                "domain": "www.freecram.com", "path": "/"},
    {"name": "SessionID",      "value": "dce46ddc-4bfc-4c40-be42-715acf392423","domain": "www.freecram.com", "path": "/"},
]

BASE_URL = ("https://www.freecram.com/testengine/testing.php"
            "?o=FC2603250355203680204&e=SC-200&v=SC-200%20V21.95#practice/testing/11")

opts = Options()
opts.add_argument("--window-size=1400,900")
opts.add_argument("--disable-blink-features=AutomationControlled")
opts.add_experimental_option("excludeSwitches", ["enable-automation"])
opts.add_experimental_option("useAutomationExtension", False)
opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36")

service = Service(ChromeDriverManager().install())
driver  = webdriver.Chrome(service=service, options=opts)
driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument",
    {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"})

# Inject cookies
driver.get("https://www.freecram.com/")
time.sleep(3)
for c in COOKIES:
    try: driver.add_cookie(c)
    except: pass

# Navigate to Q11
driver.get(BASE_URL)
time.sleep(5)
driver.save_screenshot("debug_q11_before.png")
print("Screenshot 1 saved (before answers)")

# Reveal answers
driver.execute_script("displayASEs()")
time.sleep(2)
driver.save_screenshot("debug_q11_after.png")
print("Screenshot 2 saved (after answers)")

# Save full DOM
with open("debug_source.html", "w", encoding="utf-8") as f:
    f.write(driver.page_source)
print("Full page source saved to debug_source.html")

# Print all elements with class containing 'qa'
from bs4 import BeautifulSoup
soup = BeautifulSoup(driver.page_source, "html.parser")

print("\n=== ALL QA-RELATED DIVS ===")
for el in soup.find_all(True, class_=lambda c: c and 'qa' in ' '.join(c).lower()):
    print(f"  <{el.name} class='{' '.join(el.get('class',[]))}' id='{el.get('id','')}'>")
    txt = el.get_text(separator='|', strip=True)[:120]
    print(f"    text: {txt}")

print("\n=== IMAGES IN PAGE ===")
for img in soup.find_all("img"):
    print(f"  src={img.get('src')} | data-src={img.get('data-src')} | onload={img.get('onload','')[:40]}")

input("\nPress Enter to close browser...")
driver.quit()
