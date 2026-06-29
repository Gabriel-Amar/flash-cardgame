import os
import re
import sys
import io
import json
import time
import requests

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# ─── Force UTF-8 stdout ───────────────────────────────────────────────────────
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

# ═════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION  — edit these values to control the run
# ═════════════════════════════════════════════════════════════════════════════

BASE_URL = (
    "https://www.freecram.com/testengine/testing.php"
    "?o=FC2603250355203680204&e=SC-200&v=SC-200%20V21.95"
    "#practice/testing/1"
)

START_Q          = 1      # First question to scrape (1-based)
END_Q            = 463    # Last question to scrape (inclusive)
DELAY            = 2.5    # Seconds to wait between questions (be polite)
HEADLESS         = False  # True = invisible browser; False = visible window
DOWNLOAD_IMAGES  = True   # Download question/explanation images locally
IMAGE_FOLDER     = "freecram_images"
OUTPUT_TXT       = "freecram_sc200.txt"
OUTPUT_JSON      = "freecram_sc200.json"
CHECKPOINT_FILE  = "freecram_checkpoint.json"  # progress is saved here after each question

# How long (seconds) to wait for the question to appear after page load / after clicking Next
PAGE_LOAD_TIMEOUT = 30

# ─── Cookies (paste fresh values here when they expire) ───────────────────────
COOKIES = [
    {
        "name":   "__fjsid",
        "value":  "493615bd0babae77f79efb6139bf3103",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "__wrtcips",
        "value":  "93.41.116.74%2C2001%3Ab07%3A646a%3A2a9%3Af86c%3A7c5a%3A863a%3Aafab",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "ASP.NET_SessionId",
        "value":  "y5iavhu3tk0fbnn3jmv5mdlv",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "cf_clearance",
        "value":  "QmlXnECj42i20Gn_riRYlA_30EjRrO6HOyDBAI6.3eY-1782745837-1.2.1.1-9gt.m.UhTKGsMI0CG0wpHyD_MsfRweVUnN3A3DYNqc6gnUXjf6x7jARB92NJcp8HxAMLhXl0Nq0msBy0fNTtxRuZ71KvGJA5h6vXsBSO931S0GdhvjTWsJDqpno.LuYkoxSumDUuxMN40y0CfeTDOGP.zGaBU_Ty.O8u9ShgRq.UbpkrX6lffeGRICFh_ypS5KLU2qnIAw8FZ7YxDWH3R9mI90yZ.xlQxqanwGWmwHdVJzT_xq5_I82UI5rN5heznBMzZHdyZvbwY6buxfMtzv.vRlSAXzBLxhKmeTd1W3lfIuOAM39ZSGp0X1sTivuucmDQDhf.FRoqu5wSeQitrw",
        "domain": ".freecram.com",
        "path":   "/",
        "secure": True,
    },
    {
        "name":   "ClientID",
        "value":  "0a893b4254262d4e4d11733f5846b8fd",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "Member",
        "value":  "2Trcd5kC5UCKs+HnJIk5UxxJ+92eDaHIpuQcqGiOz4pEun3UCE0/tWdpVEnf5sLFRCtyn6KQMYWpbjcqxoSGVJxKZOb9JeTUEYxj519Apyg=",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "MemberIntID",
        "value":  "105531",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "MemberStringID",
        "value":  "floccocam@gmail.com",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "myEmail",
        "value":  "floccocam@gmail.com",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "SessionID",
        "value":  "dce46ddc-4bfc-4c40-be42-715acf392423",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "statid",
        "value":  "3815478",
        "domain": "www.freecram.com",
        "path":   "/",
    },
    {
        "name":   "visitorNum",
        "value":  "3",
        "domain": "www.freecram.com",
        "path":   "/",
    },
]

# ═════════════════════════════════════════════════════════════════════════════


class FreegramScraper:
    """
    Selenium-based scraper for freecram.com exam questions.

    Navigation strategy
    -------------------
    The site is a JavaScript SPA — the URL hash is cosmetic. The only way to
    advance to the next question is to click the red "Next ▶" button.

    Cookie injection
    ----------------
    We open the site once without cookies, then inject the user's session
    cookies (including cf_clearance), then reload.

    Checkpoint / resume
    -------------------
    After every successfully scraped question the result is appended to
    CHECKPOINT_FILE. On restart, already-scraped questions are skipped by
    fast-forwarding via "Next" clicks.
    """

    BASE_IMAGE_URL = "https://www.freecram.com/testengine/"

    def __init__(self):
        self.driver = None
        self.wait   = None

    # ── Browser lifecycle ─────────────────────────────────────────────────────

    def _init_driver(self):
        """Start Chrome with anti-detection options and return the driver."""
        print("🚀 Launching Chrome browser...")

        opts = Options()
        if HEADLESS:
            opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1400,900")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        # Anti-detection: hide automation signals
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        # Match the user's real Chrome version so the UA isn't suspicious
        opts.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/149.0.0.0 Safari/537.36"
        )
        service = Service(ChromeDriverManager().install())
        driver  = webdriver.Chrome(service=service, options=opts)
        # Remove the webdriver property that Cloudflare checks
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
        )
        return driver

    def _inject_cookies(self):
        """
        Open the domain root first (needed to set cookies), inject all session
        cookies, then navigate to the real exam URL.
        """
        print("🍪 Injecting session cookies...")
        # Must visit the domain first so cookies can be set
        self.driver.get("https://www.freecram.com/")
        time.sleep(3)  # let any Cloudflare JS challenge run

        # Print current URL/title for debugging
        print(f"  📄 Page after root visit: {self.driver.title!r}  |  {self.driver.current_url}")

        for cookie in COOKIES:
            try:
                self.driver.add_cookie(cookie)
            except Exception as e:
                print(f"  ⚠️  Could not set cookie '{cookie['name']}': {e}")

        print("✅ Cookies injected — navigating to question 1...")
        self.driver.get(BASE_URL)
        time.sleep(5)  # give the SPA time to initialise

        print(f"  📄 Page after exam URL: {self.driver.title!r}  |  {self.driver.current_url}")
        self._debug_screenshot("after_load")

    def _debug_screenshot(self, label="debug"):
        """Save a screenshot to help diagnose issues."""
        try:
            path = os.path.abspath(f"debug_{label}.png")
            self.driver.save_screenshot(path)
            print(f"  📸 Screenshot saved: {path}")
        except Exception as e:
            print(f"  ⚠️  Could not save screenshot: {e}")

    def close(self):
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
            print("🛑 Browser closed.")

    # ── Page parsing ──────────────────────────────────────────────────────────

    def _get_current_question_number(self):
        """
        Read the h4 header showing 'NO. 11/463 - SC-200 V21.95' and return
        the question number as int. Returns None on failure.
        """
        try:
            # Try the h4 inside the qa container first
            elements = self.driver.find_elements(By.CSS_SELECTOR, "div.container.qa h4")
            if not elements:
                # Broader fallback: any h4 on the page
                elements = self.driver.find_elements(By.TAG_NAME, "h4")

            for el in elements:
                text = el.text.strip()
                match = re.search(r"NO\.\s*(\d+)", text)
                if match:
                    return int(match.group(1))
        except Exception:
            pass
        return None

    def _wait_for_question(self, timeout=PAGE_LOAD_TIMEOUT):
        """
        Wait until a question number is detectable on the page.
        Returns the question number, or None on timeout.
        """
        deadline = time.time() + timeout
        while time.time() < deadline:
            q = self._get_current_question_number()
            if q is not None:
                return q
            time.sleep(0.5)

        # Timeout — dump debug info
        print(f"  ⚠️  Timeout waiting for question. Current URL: {self.driver.current_url}")
        print(f"  ⚠️  Page title: {self.driver.title!r}")
        # Print first 500 chars of body text
        try:
            body = self.driver.find_element(By.TAG_NAME, "body").text[:500]
            print(f"  ⚠️  Body text preview:\n{body}")
        except Exception:
            pass
        self._debug_screenshot("timeout_waiting_for_question")
        return None

    def _click_show_answers(self):
        """
        Call the page's own displayASEs() JS function to reveal answers,
        then wait until the correct-answer span is visible.
        """
        try:
            self.driver.execute_script("displayASEs()")
            # Wait for the correct answer span to appear
            WebDriverWait(self.driver, 8).until(
                EC.visibility_of_element_located(
                    (By.CSS_SELECTOR, "span.qa_answer")
                )
            )
            time.sleep(0.3)   # tiny extra settle time
        except TimeoutException:
            # Hotspot question or already expanded — safe to continue
            pass
        except Exception as e:
            print(f"  ⚠️  show_answers: {e}")

    def _click_next(self, current_q_num):
        """
        Call the page's own qa_show(1) JS function to advance to the next
        question, then wait until the question number changes.
        """
        try:
            self.driver.execute_script("qa_show(1)")

            # Wait until question number increments (up to 10s)
            deadline = time.time() + 10
            while time.time() < deadline:
                new_q = self._get_current_question_number()
                if new_q is not None and new_q != current_q_num:
                    return True
                time.sleep(0.4)

            print("  ⚠️  Question number did not change after qa_show(1)")
            self._debug_screenshot("next_stuck")
            return False

        except Exception as e:
            print(f"  ❌ _click_next error: {e}")
            self._debug_screenshot("next_error")
            return False
    def _resolve_image_url(self, src):
        """Turn a relative image src into an absolute URL."""
        if not src:
            return None
        if src.startswith("http"):
            return src
        if src.startswith("//"):
            return "https:" + src
        return self.BASE_IMAGE_URL + src

    def _parse_question(self):
        """
        Parse the current page DOM and return a structured dict.
        """
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
     
        result = {
            "question_number":        None,
            "question_type":          None,   # "mcq" or "hotspot"
            "has_radio_options":      False,
            "question_text":          "",
            "options":                [],
            "correct_answer":         "",
            "explanation":            "",
            "question_image_urls":    [],
            "explanation_image_urls": [],
            "all_image_urls":         [],
        }

        # ── Anchor: find the real question panel by qaid attribute ─────────
        # qaid is ONLY present on the real question div, not the builder UI.
        qa_panel = soup.find("div", attrs={"qaid": True})
        if not qa_panel:
            print("  ⚠️  No div with qaid found — page may not have loaded")
            return result

        # The parent of qa_panel is the correct div.container.qa
        container = qa_panel.parent

        # ── Question number ────────────────────────────────────────────────
        h4 = container.find("h4")
        if h4:
            match = re.search(r"NO\.\s*(\d+)", h4.get_text())
            if match:
                result["question_number"] = int(match.group(1))

        # ── Question type ──────────────────────────────────────────────────
        qtype_raw = qa_panel.get("qtype", "1")
        result["question_type"] = "hotspot" if qtype_raw == "0" else "mcq"

        # ── Question text (join children; <br> → newline) ──────────────────
        parts = []
        for elem in qa_panel.children:
            if hasattr(elem, "name"):
                if elem.name == "br":
                    parts.append("\n")
                elif elem.name == "img":
                    pass   # images handled below
                else:
                    t = elem.get_text()
                    if t.strip():
                        parts.append(t)
            else:
                chunk = str(elem).strip()
                if chunk:
                    parts.append(chunk)
        result["question_text"] = "".join(parts).strip()

        # ── Question images ────────────────────────────────────────────────
        for img in qa_panel.find_all("img"):
            raw = img.get("src") or img.get("data-src") or ""
            url = self._resolve_image_url(raw)
            if url:
                result["question_image_urls"].append(url)

        # ── Answer options (from the real container only) ──────────────────
        options_div = container.find("div", class_="qa_options")
        if options_div:
            # Each real option is a <label class="radio"> with:
            #   <input .../> <b>A.</b> Option text here
            # Using separator=" " gives "A. Option text" with correct spacing.
            labels = options_div.find_all("label")
            real_labels = [
                lbl for lbl in labels
                if re.match(r"^[A-Z]\.", lbl.get_text(separator=" ", strip=True))
                and len(lbl.get_text(separator=" ", strip=True)) > 3  # skip "A. " alone
            ]
            if real_labels:
                result["has_radio_options"] = True
                result["question_type"]     = result["question_type"] or "mcq"
                for lbl in real_labels:
                    result["options"].append(lbl.get_text(separator=" ", strip=True))
            else:
                # options_div exists but is empty → hotspot
                result["has_radio_options"] = False
                result["question_type"]     = "hotspot"
        else:
            result["has_radio_options"] = False
            result["question_type"]     = result["question_type"] or "hotspot"

        # ── Correct answer ─────────────────────────────────────────────────
        # The answer is always in the HTML (display:none until displayASEs()),
        # so we can read it directly from the scoped container.
        answer_div = container.find("div", class_="qa_answerexplanation")
        if answer_div:
            span = answer_div.find("span", class_="qa_answer")
            if span:
                result["correct_answer"] = span.get_text(strip=True)

        # ── Explanation ────────────────────────────────────────────────────
        exp_panel = container.find(
            "div", class_=lambda c: c and "qa_explanation" in c.split()
        )
        if exp_panel:
            parts = []
            for elem in exp_panel.children:
                if hasattr(elem, "name"):
                    if elem.name == "br":
                        parts.append("\n")
                    elif elem.name == "img":
                        pass
                    else:
                        t = elem.get_text()
                        if t:
                            parts.append(t)
                else:
                    chunk = str(elem).strip()
                    if chunk:
                        parts.append(chunk)
            result["explanation"] = "".join(parts).strip()

            for img in exp_panel.find_all("img"):
                raw = img.get("src") or img.get("data-src") or ""
                url = self._resolve_image_url(raw)
                if url:
                    result["explanation_image_urls"].append(url)

        result["all_image_urls"] = (
            result["question_image_urls"] + result["explanation_image_urls"]
        )

        return result

    # ── Checkpoint helpers ────────────────────────────────────────────────────

    def _load_checkpoint(self):
        """Return (list_of_results, set_of_scraped_q_numbers)."""
        if not os.path.exists(CHECKPOINT_FILE):
            return [], set()
        try:
            with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            results = data if isinstance(data, list) else []
            scraped = {r["question_number"] for r in results if r.get("question_number")}
            print(f"📂 Checkpoint loaded: {len(results)} questions already scraped.")
            return results, scraped
        except Exception as e:
            print(f"⚠️  Could not read checkpoint: {e} — starting fresh.")
            return [], set()

    def _save_checkpoint(self, results):
        try:
            with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"  ⚠️  Could not write checkpoint: {e}")

    # ── Image downloader ──────────────────────────────────────────────────────

    def download_images(self, results, folder=IMAGE_FOLDER):
        """Download all question + explanation images into a local folder."""
        if not os.path.exists(folder):
            os.makedirs(folder)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.freecram.com/",
        }
        cookie_dict = {c["name"]: c["value"] for c in COOKIES}

        downloaded = skipped = 0
        for result in results:
            q_num = result.get("question_number", "unknown")
            for i, url in enumerate(result.get("all_image_urls", []), 1):
                raw_name  = url.split("/")[-1].split("?")[0]
                safe_name = re.sub(r"[^\w.\-]", "_", raw_name)
                filename  = f"q{q_num:04d}_img{i:02d}_{safe_name}"
                filepath  = os.path.join(folder, filename)

                if os.path.exists(filepath):
                    skipped += 1
                    continue
                try:
                    resp = requests.get(url, headers=headers, cookies=cookie_dict, timeout=15)
                    resp.raise_for_status()
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    downloaded += 1
                    print(f"  📥 q{q_num} img{i}: {filename}")
                except Exception as e:
                    print(f"  ❌ Failed to download {url}: {e}")

        print(f"\n📁 Images: {downloaded} downloaded, {skipped} already existed → {folder}/")

    # ── Output writers ────────────────────────────────────────────────────────

    def save_to_json(self, results, filename=OUTPUT_JSON):
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            print(f"📁 JSON saved → {filename}")
        except Exception as e:
            print(f"❌ Error saving JSON: {e}")

    def save_to_txt(self, results, filename=OUTPUT_TXT):
        try:
            with open(filename, "w", encoding="utf-8") as f:
                f.write("SC-200 EXAM QUESTIONS — FreeCram V21.95\n")
                f.write("=" * 60 + "\n\n")

                for r in results:
                    q_num  = r.get("question_number", "N/A")
                    q_type = r.get("question_type", "unknown")
                    f.write(f"QUESTION {q_num}  [{q_type.upper()}]\n")
                    f.write("-" * 60 + "\n")

                    if not r.get("has_radio_options"):
                        f.write("[HOTSPOT / IMAGE QUESTION — see images below]\n\n")

                    f.write(r.get("question_text", "") + "\n\n")

                    if r.get("question_image_urls"):
                        f.write("QUESTION IMAGES:\n")
                        for url in r["question_image_urls"]:
                            f.write(f"  {url}\n")
                        f.write("\n")

                    if r.get("options"):
                        f.write("OPTIONS:\n")
                        for opt in r["options"]:
                            f.write(f"  {opt}\n")
                        f.write("\n")

                    f.write(f"CORRECT ANSWER: {r.get('correct_answer', 'N/A')}\n\n")

                    if r.get("explanation"):
                        f.write(f"EXPLANATION:\n{r['explanation']}\n\n")

                    if r.get("explanation_image_urls"):
                        f.write("EXPLANATION IMAGES:\n")
                        for url in r["explanation_image_urls"]:
                            f.write(f"  {url}\n")
                        f.write("\n")

                    f.write("=" * 80 + "\n\n")

            print(f"📁 TXT  saved → {filename}")
        except Exception as e:
            print(f"❌ Error saving TXT: {e}")

    # ── Main run loop ─────────────────────────────────────────────────────────

    def run(self, start_q=START_Q, end_q=END_Q):
        """
        Main entry point. Navigates through all questions start_q → end_q,
        scraping each one, with checkpoint after every question.
        """
        # ── Load checkpoint ────────────────────────────────────────────────
        results, already_scraped = self._load_checkpoint()

        if already_scraped:
            resume_from = max(already_scraped) + 1
            print(f"▶️  Resuming from question {resume_from}")
        else:
            resume_from = start_q

        effective_start = max(start_q, resume_from)
        if effective_start > end_q:
            print(f"✅ All questions up to {end_q} are already in the checkpoint.")
            self.save_to_txt(results)
            self.save_to_json(results)
            return results

        # ── Browser init ───────────────────────────────────────────────────
        try:
            self.driver = self._init_driver()
            self.wait   = WebDriverWait(self.driver, PAGE_LOAD_TIMEOUT)
            self._inject_cookies()
        except Exception as e:
            print(f"❌ Failed to start browser: {e}")
            import traceback; traceback.print_exc()
            return results

        current_q = None

        try:
            # ── Wait for page to load first question ──────────────────────
            print(f"⏳ Waiting up to {PAGE_LOAD_TIMEOUT}s for first question to load...")
            current_q = self._wait_for_question(PAGE_LOAD_TIMEOUT)

            if current_q is None:
                print("❌ Could not detect question number after page load. Aborting.")
                print("   → Check debug_after_load.png and debug_timeout_waiting_for_question.png")
                return results

            print(f"✅ Page loaded. Currently on question {current_q}.")

            # ── Fast-forward to effective_start ───────────────────────────
            if effective_start > current_q:
                clicks_needed = effective_start - current_q
                print(f"⏩ Fast-forwarding {clicks_needed} clicks to reach Q{effective_start}...")
                for step in range(clicks_needed):
                    if not self._click_next(current_q):
                        print("❌ Fast-forward failed.")
                        return results
                    current_q = self._get_current_question_number() or (current_q + 1)
                    print(f"  ↪  Q{current_q} ({step+1}/{clicks_needed})", end="\r")
                print()

            # ── Scraping loop ──────────────────────────────────────────────
            total_to_scrape   = end_q - effective_start + 1
            scraped_this_run  = 0

            while True:
                current_q = self._get_current_question_number()
                if current_q is None:
                    print("⚠️  Lost question number — retrying in 2s...")
                    time.sleep(2)
                    current_q = self._get_current_question_number()
                    if current_q is None:
                        print("❌ Cannot determine question number. Saving and aborting.")
                        break

                if current_q > end_q:
                    print(f"\n✅ Reached end_q={end_q}. Stopping.")
                    break

                print(f"\n{'='*55}")
                print(f"📖 Scraping Q{current_q}/{end_q}  "
                      f"({scraped_this_run}/{total_to_scrape} done this run)")
                print(f"{'='*55}")

                # Reveal answers/explanation
                self._click_show_answers()

                # Parse
                data = self._parse_question()
                data["question_number"] = current_q  # ensure correctness

                q_type   = data.get("question_type", "?")
                has_opts = data.get("has_radio_options", False)
                answer   = data.get("correct_answer", "")
                imgs     = len(data.get("all_image_urls", []))
                print(f"  ✅ type={q_type}  radio={has_opts}  answer='{answer}'  imgs={imgs}")
                if data.get("question_text"):
                    preview = data["question_text"][:80].replace("\n", " ")
                    print(f"  📝 {preview}...")

                results.append(data)
                self._save_checkpoint(results)
                scraped_this_run += 1

                if current_q >= end_q:
                    print(f"\n🏁 Finished! All questions up to {end_q} scraped.")
                    break

                # Advance to next question
                print(f"  ⏩ Clicking Next...")
                if not self._click_next(current_q):
                    print("  ❌ Could not advance. Saving and stopping.")
                    break

                time.sleep(DELAY)

        except KeyboardInterrupt:
            print("\n⚠️  Interrupted by user. Saving progress...")
        except Exception as e:
            print(f"\n❌ Unexpected error: {e}")
            import traceback; traceback.print_exc()
        finally:
            self.close()

        return results


# ═════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("╔══════════════════════════════════════════════════════╗")
    print("║     FreeCram SC-200 Scraper — Selenium Edition       ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"  Questions : {START_Q} → {END_Q}")
    print(f"  Headless  : {HEADLESS}")
    print(f"  Delay     : {DELAY}s")
    print(f"  Images    : {'download' if DOWNLOAD_IMAGES else 'URLs only'}")
    print()

    scraper = FreegramScraper()
    results = scraper.run(start_q=START_Q, end_q=END_Q)

    if results:
        print(f"\n🎉 Total scraped: {len(results)} questions")

        mcq_count     = sum(1 for r in results if r.get("question_type") == "mcq")
        hotspot_count = sum(1 for r in results if r.get("question_type") == "hotspot")
        img_total     = sum(len(r.get("all_image_urls", [])) for r in results)
        print(f"  MCQ questions     : {mcq_count}")
        print(f"  Hotspot questions : {hotspot_count}")
        print(f"  Total images      : {img_total}")

        scraper.save_to_txt(results)
        scraper.save_to_json(results)

        if DOWNLOAD_IMAGES and img_total > 0:
            print(f"\n📥 Downloading {img_total} images...")
            scraper.download_images(results)

        print("\n✅ All done!")
    else:
        print("❌ No questions were scraped.")
        print("   Check debug_*.png screenshots in the current folder for clues.")
