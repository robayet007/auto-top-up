import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import random
import logging

import threading

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Thread lock to prevent concurrent initialization of undetected_chromedriver
# which often causes [WinError 183]
driver_lock = threading.Lock()

# Lock to ensure only one bot interacts with the login gate at a time
# This prevents Garena from blocking multiple simultaneous login attempts
login_gate_lock = threading.Lock()

# Default Garena shop URL for reset_for_reuse (when app does not pass shop_url)
GARENA_SHOP_URL = "https://shop.garena.my/?app=100067&channel=202953"


def create_driver(headless=False):
    """Create a Chrome driver with shared options. Used by bot and by app for persistent browser."""
    options = uc.ChromeOptions()
    if headless:
        options.add_argument("--headless")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")
    with driver_lock:
        driver = uc.Chrome(
            options=options,
            use_subprocess=True,
            version_main=144,
            headless=headless,
        )
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {
            "userAgent": 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36'
        })
        return driver


class GarenaTopUpBot:
    def __init__(self, headless=False, steps=None, fast_mode=False, driver=None, shared_driver=False):
        self.headless = headless
        self.steps = steps  # optional list to record step-by-step progress with duration
        self.fast_mode = fast_mode  # minimal delays for ~5s total (BDMB/UPBD only)
        self._shared_driver = shared_driver
        if driver is not None:
            self.driver = driver
        else:
            self.driver = self._setup_driver()
        wait_sec = 8 if fast_mode else 20
        self.wait = WebDriverWait(self.driver, wait_sec)

    def _record_step(self, name, start_time):
        """Append a completed step with duration (seconds) for UI response section."""
        if self.steps is not None:
            self.steps.append({"step": name, "duration_seconds": round(time.time() - start_time, 1)})

    def _setup_driver(self):
        return create_driver(self.headless)

    def random_sleep(self, min_s=0.01, max_s=0.05):
        if self.fast_mode:
            time.sleep(random.uniform(0.02, 0.08))
        else:
            time.sleep(random.uniform(min_s, max_s))

    def human_type(self, element, text):
        from selenium.webdriver.common.action_chains import ActionChains
        actions = ActionChains(self.driver)
        actions.move_to_element(element).click().perform()
        self.random_sleep(0.2, 0.5)
        element.clear()
        
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.2)) # Random typing speed
        
        self.random_sleep(0.5, 1.0)

    def paste_type(self, element, text):
        """Pastes text into an element quickly."""
        try:
            element.clear()
            element.send_keys(text)
            self.random_sleep(0.1, 0.2)
        except Exception as e:
            logging.error(f"Paste failed: {e}")
            element.send_keys(text)
    def smooth_scroll(self, amount):
        try:
            current_scroll = self.driver.execute_script("return window.pageYOffset;")
            target_scroll = current_scroll + amount
            max_scroll = self.driver.execute_script("return document.body.scrollHeight;")
            
            if target_scroll > max_scroll: target_scroll = max_scroll
            
            while current_scroll < target_scroll:
                scroll_step = random.randint(20, 60)
                current_scroll += scroll_step
                if current_scroll > target_scroll:
                    current_scroll = target_scroll
                
                self.driver.execute_script(f"window.scrollTo(0, {current_scroll});")
                time.sleep(random.uniform(0.01, 0.04))
        except:
             self.driver.execute_script(f"window.scrollBy(0, {amount});")

    def human_click(self, element):
        try:
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
            self.driver.execute_script("arguments[0].click();", element)
            # If it's a real button that needs a click event
            self.driver.execute_script("var evObj = document.createEvent('MouseEvents'); evObj.initEvent('click', true, false); arguments[0].dispatchEvent(evObj);", element)
        except:
             try:
                 element.click()
             except:
                 pass
            
    def check_for_restriction(self):
        if self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Access is temporarily restricted')]"):
            logging.error("BOT DETECTED: Access is temporarily restricted.")
            return True
        return False

    def login_and_start(self, player_id):
        # Add a small random delay to spread out multiple browsers (minimal in fast mode)
        delay = random.uniform(0.15, 0.4) if self.fast_mode else random.uniform(1.0, 3.0)
        time.sleep(delay)
        
        # Use login_gate_lock to ensure only one bot submits the ID at a time
        with login_gate_lock:
            try:
                t0 = time.time()
                target_url = "https://shop.garena.my/?app=100067&channel=202953"
                logging.info(f"Navigating to: {target_url} (Player ID: {player_id})")
                self.driver.get(target_url)
                self.random_sleep(0.3 if self.fast_mode else 1, 0.6 if self.fast_mode else 2)
                self._record_step("Garena shop page loaded", t0)

                if self.check_for_restriction():
                    return False

                # Step 1: Find Input
                logging.info(f"Step 1: finding input field for {player_id}...")
                
                try:
                    input_selector = (By.CSS_SELECTOR, "input[placeholder='Please enter player ID here']")
                    
                    try:
                        input_field = WebDriverWait(self.driver, 10).until(
                            EC.visibility_of_element_located(input_selector)
                        )
                    except:
                        if self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Logout')]"):
                            logging.info(f"Player {player_id} already logged in.")
                            t3 = time.time()
                            ok = self._check_and_click_proceed()
                            if ok:
                                self._record_step("Player ID logged in", t3)
                            return ok
                        logging.error(f"Could not find input field for {player_id}!")
                        self.driver.save_screenshot(f"no_input_{player_id}.png")
                        return False

                    if input_field:
                        t1 = time.time()
                        logging.info(f"Pasting ID: {player_id}")
                        self.paste_type(input_field, player_id)
                        self._record_step("Player ID entered", t1)
                        
                        t2 = time.time()
                        logging.info(f"Clicking Login button for {player_id}...")
                        login_btn = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Login') and @type='submit']")
                        self.human_click(login_btn)
                        self.random_sleep(0.5 if self.fast_mode else 2, 1.2 if self.fast_mode else 4)
                        self._record_step("Login clicked", t2)
                        
                        t3 = time.time()
                        ok = self._check_and_click_proceed()
                        if ok:
                            self._record_step("Player ID logged in", t3)
                        return ok

                except Exception as e:
                     logging.error(f"Login Interaction Failed for {player_id}: {e}")
                     self.driver.save_screenshot(f"fail_{player_id}.png")
                     return False

            except Exception as e:
                logging.error(f"Login/Start Failed for {player_id}: {e}")
                return False

    def _check_and_click_proceed(self):
        logging.info("Searching for 'Proceed' button and Player Nickname...")
        nickname_found = False
        
        for _ in range(30):
            try:
                # 1. Look for the login info box which usually contains nickname and proceed button
                box_data = self.driver.execute_script("""
                    const elements = Array.from(document.querySelectorAll('div, form, section'));
                    // Look for a container that appeared or contains "Proceed" or "Payment"
                    const box = elements.find(el => {
                        const style = window.getComputedStyle(el);
                        if (style.display === 'none' || style.visibility === 'hidden') return false;
                        const text = el.innerText.toUpperCase();
                        return text.includes('PROCEED') || text.includes('PAYMENT') || (text.includes('LOGOUT') && text.length < 200);
                    });
                    
                    if (box) {
                        return {
                            text: box.innerText,
                            html: box.outerHTML,
                            buttons: Array.from(box.querySelectorAll('button, [role="button"], a')).map(b => b.innerText)
                        };
                    }
                    return null;
                """)

                if not nickname_found:
                    try:
                        # Direct check for "Username:" element shown in user screenshot
                        usernames = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Username:') or contains(text(), 'username:')]")
                        for u_el in usernames:
                            u_text = u_el.text
                            if "Username:" in u_text:
                                nickname = u_text.split("Username:")[-1].strip()
                                if nickname:
                                    logging.info(f"PLAYER NICKNAME DETECTED (Username): {nickname}")
                                    print(f"PLAYER NAME: {nickname}")
                                    nickname_found = True
                                    break
                    except: pass

                if box_data and not nickname_found:
                    # Clean up the box text to find name
                    text = box_data['text']
                    lines = [l.strip() for l in text.split('\n') if l.strip()]
                    
                    for line in lines:
                        u_line = line.upper()
                        # Match specifically if it contains Nickname or Username
                        if "NICKNAME:" in u_line or "USERNAME:" in u_line:
                            nickname = line.split(":")[-1].strip()
                            if nickname:
                                logging.info(f"PLAYER NICKNAME DETECTED (via regex): {nickname}")
                                print(f"PLAYER NAME: {nickname}")
                                nickname_found = True
                                break
                        
                        # Fallback heuristic
                        if any(x in u_line for x in ["PROCEED", "PAYMENT", "LOGIN", "LOGOUT", "CANCEL", "SUCCESS", "BACK"]):
                            continue
                        if ":" in line:
                            nickname = line.split(":")[-1].strip()
                        else:
                            nickname = line.strip()
                            
                        if len(nickname) > 2:
                            logging.info(f"PLAYER NICKNAME DETECTED (heuristic): {nickname}")
                            print(f"PLAYER NAME: {nickname}")
                            nickname_found = True
                            break

                # 2. Click logic
                clicked = self.driver.execute_script("""
                    const targets = Array.from(document.querySelectorAll('button, div, p, span, a'))
                        .filter(el => {
                            const text = (el.innerText || "").toUpperCase();
                            return (text.includes('PROCEED') || text.includes('PAYMENT') || text.includes('CONFIRM')) && 
                                   el.offsetParent !== null;
                        });
                    
                    if (targets.length > 0) {
                        // Click the most "button-like" or the last one found
                        const target = targets[targets.length - 1];
                        target.scrollIntoView({block: 'center'});
                        target.click();
                        const evt = document.createEvent('MouseEvents');
                        evt.initEvent('click', true, true);
                        target.dispatchEvent(evt);
                        return true;
                    }
                    return false;
                """)
                
                if clicked:
                    logging.info("Clicked Proceed/Payment button.")
                    self.random_sleep(0.2 if self.fast_mode else 0.5, 0.4 if self.fast_mode else 1.0)
                    return True

                if "Diamond" in self.driver.page_source or "Package" in self.driver.page_source:
                    return True

            except: pass
            self.random_sleep(0.1, 0.2)
        
        logging.error("Failed to click Proceed button or find nickname.")
        return False

    def _dismiss_notification_popup(self):
        """Dismiss 'Show notifications' popup (Block/Allow) so it does not block clicks."""
        try:
            # Try multiple selectors; notification popup can be in different structures
            selectors = [
                "//button[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'BLOCK')]",
                "//button[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'ALLOW')]",
                "//*[@role='button' and contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'BLOCK')]",
                "//*[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'BLOCK') and (name()='button' or name()='a' or @role='button')]",
            ]
            for xpath in selectors:
                btns = self.driver.find_elements(By.XPATH, xpath)
                for b in btns:
                    try:
                        if b.is_displayed():
                            b.click()
                            logging.info("Dismissed notification popup.")
                            self.random_sleep(0.3, 0.6)
                            return
                    except Exception:
                        pass
        except Exception:
            pass

    def _ensure_unipin_context(self, unipin_handle=None):
        """Ensure driver is on the UniPin tab and default content (for retries)."""
        try:
            if unipin_handle and unipin_handle in self.driver.window_handles:
                self.driver.switch_to.window(unipin_handle)
            self.driver.switch_to.default_content()
        except Exception:
            pass

    def _find_and_click_physical_vouchers(self):
        """Find and click 'Physical Vouchers' in main doc or any iframe. Returns True if clicked. Leaves driver in that frame."""
        # Use . (string value) so we match elements whose text OR descendant text contains "Physical Voucher"
        phys_xpath = "//*[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'PHYSICAL VOUCHER')]"

        def find_clickable_target(el):
            """Bubble up to a parent that is a good click target (row/card)."""
            for _ in range(8):
                try:
                    h = el.size.get("height", 0) if el.size else 0
                    tag = el.tag_name.lower()
                    if h >= 35 or tag in ("a", "button", "li") or (tag == "div" and h >= 20):
                        return el
                    parent = el.find_element(By.XPATH, "..")
                    if parent == el:
                        return el
                    el = parent
                except Exception:
                    return el
            return el

        def try_click_in_current_context():
            try:
                elms = self.driver.find_elements(By.XPATH, phys_xpath)
                for el in elms:
                    if not el.is_displayed():
                        continue
                    target = find_clickable_target(el)
                    try:
                        self.human_click(target)
                        return True
                    except Exception:
                        try:
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", target)
                            return True
                        except Exception:
                            pass
            except Exception:
                pass
            return False

        if try_click_in_current_context():
            return True
        self.driver.switch_to.default_content()
        frames = self.driver.find_elements(By.TAG_NAME, "iframe")
        for frame in frames:
            try:
                self.driver.switch_to.frame(frame)
                if try_click_in_current_context():
                    return True
                for sf in self.driver.find_elements(By.TAG_NAME, "iframe"):
                    try:
                        self.driver.switch_to.frame(sf)
                        if try_click_in_current_context():
                            return True
                        self.driver.switch_to.parent_frame()
                    except Exception:
                        self.driver.switch_to.parent_frame()
                self.driver.switch_to.default_content()
            except Exception:
                self.driver.switch_to.default_content()
        return False

    def _find_and_click_voucher_type(self, voucher_keywords, is_bdmb=True):
        """Find and click the expanded card (UniPin Voucher or UP Gift Card), excluding the Physical Vouchers header.
        is_bdmb: True = UniPin Voucher card, False = UP Gift Card card."""
        t = "translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')"
        if is_bdmb:
            # UniPin Voucher card: must contain "UNIPIN VOUCHER", must NOT contain "UP GIFT CARD" (excludes header "UniPin UP GIFT CARD")
            xpath = f"//*[contains({t}, 'UNIPIN VOUCHER') and not(contains({t}, 'UP GIFT CARD'))]"
        else:
            # UP Gift Card card: must contain "UP GIFT CARD", must NOT contain "UNIPIN" (excludes header "UniPin UP GIFT CARD")
            xpath = f"//*[contains({t}, 'UP GIFT CARD') and not(contains({t}, 'UNIPIN'))]"

        def find_clickable_target(el):
            for _ in range(8):
                try:
                    h = el.size.get("height", 0) if el.size else 0
                    tag = el.tag_name.lower()
                    if h >= 35 or tag in ("a", "button", "li") or (tag == "div" and h >= 20):
                        return el
                    parent = el.find_element(By.XPATH, "..")
                    if parent == el:
                        return el
                    el = parent
                except Exception:
                    return el
            return el

        def try_click_in_current_context():
            try:
                elms = self.driver.find_elements(By.XPATH, xpath)
                for el in elms:
                    if not el.is_displayed():
                        continue
                    target = find_clickable_target(el)
                    try:
                        self.human_click(target)
                        return True
                    except Exception:
                        try:
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", target)
                            return True
                        except Exception:
                            pass
            except Exception:
                pass
            return False

        if try_click_in_current_context():
            return True
        self.driver.switch_to.default_content()
        frames = self.driver.find_elements(By.TAG_NAME, "iframe")
        for frame in frames:
            try:
                self.driver.switch_to.frame(frame)
                if try_click_in_current_context():
                    return True
                for sf in self.driver.find_elements(By.TAG_NAME, "iframe"):
                    try:
                        self.driver.switch_to.frame(sf)
                        if try_click_in_current_context():
                            return True
                        self.driver.switch_to.parent_frame()
                    except Exception:
                        self.driver.switch_to.parent_frame()
                self.driver.switch_to.default_content()
            except Exception:
                self.driver.switch_to.default_content()
        return False

    def process_unipin_transaction(self, package_name, voucher_code):
        try:
            logging.info("Waiting for Package Selection Interface...")
            self.random_sleep(0.1 if self.fast_mode else 0.2, 0.25 if self.fast_mode else 0.5)
            
            if self.check_for_restriction():
                return False, "Access restricted by Garena (Bot Detection)"
            
            # Step 1: Select Package (text can be in child nodes; clickable area is often the parent card)
            t_pkg = time.time()
            logging.info(f"Selecting Package: {package_name}")
            if self.fast_mode:
                time.sleep(0.3)
            else:
                self.random_sleep(0.1, 0.3)
            
            def find_clickable_package_parent(el):
                """Bubble up to a parent that is a good click target (card/row)."""
                for _ in range(10):
                    try:
                        tag = el.tag_name.lower()
                        h = el.size.get("height", 0) if el.size else 0
                        w = el.size.get("width", 0) if el.size else 0
                        # Card-like: div/section with reasonable size, or button/label
                        if tag in ("button", "a", "label", "li") or (h >= 30 and w >= 60):
                            return el
                        parent = el.find_element(By.XPATH, "..")
                        if parent == el:
                            return el
                        el = parent
                    except Exception:
                        return el
                return el

            try:
                # Match by descendant text (.) so "25 Diamond" inside nested span/div is found
                package_wait = 8 if self.fast_mode else 5
                WebDriverWait(self.driver, package_wait).until(
                    EC.presence_of_element_located((By.XPATH, f"//*[contains(., '{package_name}')]"))
                )
                # Find all elements containing package name, pick the best clickable one
                candidates = self.driver.find_elements(By.XPATH, f"//*[contains(., '{package_name}')]")
                package_element = None
                for el in candidates:
                    try:
                        if not el.is_displayed():
                            continue
                        # Prefer element whose text equals or strongly matches (the actual option, not a big container)
                        txt = (el.text or "").strip()
                        if package_name in txt and len(txt) < 80:  # option/card text, not whole page
                            package_element = find_clickable_package_parent(el)
                            break
                        if not package_element and package_name in (el.get_attribute("innerText") or ""):
                            package_element = find_clickable_package_parent(el)
                    except Exception:
                        continue
                if not package_element and candidates:
                    # Fallback: first visible candidate, climb to clickable parent
                    for el in candidates:
                        try:
                            if el.is_displayed():
                                package_element = find_clickable_package_parent(el)
                                break
                        except Exception:
                            continue
                if not package_element:
                    raise Exception("No clickable package element found")
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", package_element)
                self.random_sleep(0.05, 0.15)
                self.human_click(package_element)
                logging.info("Clicked Package item.")
                self._record_step("Package selected", t_pkg)
            except Exception as e:
                logging.error(f"Could not find package '{package_name}': {e}")
                self.driver.save_screenshot("package_not_found.png")
                return False, f"Package '{package_name}' not found on page"

            self.random_sleep(0.05 if self.fast_mode else 0.1, 0.15 if self.fast_mode else 0.3)

            # Step 1.5: Click the big Red "Proceed to Payment" button that appears AFTER package selection
            t_proceed = time.time()
            logging.info("Step 1.5: Clicking final 'Proceed to Payment' button...")
            try:
                # Target the big red button at the bottom
                final_proceed_btn = WebDriverWait(self.driver, 3 if self.fast_mode else 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Proceed') or contains(., 'Payment')] | //div[contains(@class, 'proceed') and @role='button'] | //*[contains(@class, 'red') and contains(text(), 'Payment')]"))
                )
                self.human_click(final_proceed_btn)
                logging.info("Clicked the final Proceed to Payment button.")
                self._record_step("Proceed to Payment clicked", t_proceed)
            except Exception as e:
                logging.warning(f"Final Proceed button not found or already on next screen: {e}")
            
            self.random_sleep(0.4 if self.fast_mode else 1.0, 0.8 if self.fast_mode else 2.0)

            # Switch to UniPin tab/window if payment opened in new tab or same-tab redirect
            t_unipin = time.time()
            initial_handles = list(self.driver.window_handles)
            poll_interval = 0.2 if self.fast_mode else 0.5
            for _ in range(10):
                time.sleep(poll_interval)
                try:
                    now = list(self.driver.window_handles)
                    if len(now) > len(initial_handles):
                        for h in now:
                            if h not in initial_handles:
                                self.driver.switch_to.window(h)
                                logging.info("Switched to new tab/window (UniPin).")
                                break
                        break
                    if "unipin" in (self.driver.current_url or "").lower() or "unibox" in (self.driver.current_url or "").lower():
                        logging.info("UniPin URL detected in current tab.")
                        break
                except Exception:
                    pass
            self._record_step("UniPin tab opened", t_unipin)

            # Dismiss notification popup so it does not block clicks (do it early so it does not overlay)
            self._dismiss_notification_popup()
            self.random_sleep(0.2 if self.fast_mode else 0.5, 0.4 if self.fast_mode else 1.0)

            # Wait for UniPin "Select Payment Channel" / "Physical Vouchers" to be present
            try:
                WebDriverWait(self.driver, 5 if self.fast_mode else 10).until(
                    EC.presence_of_element_located((
                        By.XPATH,
                        "//*[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'PHYSICAL VOUCHER') or contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'SELECT PAYMENT CHANNEL')]"
                    ))
                )
                self.random_sleep(0.3, 0.7)
            except Exception:
                pass

            # Step 2 & 3: Channel selection — URL bypass (BDMB/UPBD) or Physical Vouchers click
            voucher_code = voucher_code.strip()
            is_updb = voucher_code.upper().startswith("UPBD")
            is_bdmb = voucher_code.upper().startswith("BDMB")

            if is_bdmb or is_updb:
                # URL bypass: remove ?lg=en, add /659?b=1 (UniPin Voucher) or /670?b=1 (UP Gift Card)
                t_payment = time.time()
                logging.info("Step 2 & 3: Navigating via URL (no Physical Vouchers click).")
                try:
                    current_url = self.driver.current_url or ""
                    base = current_url.split("?")[0].rstrip("/")
                    base = base.replace("unibox/d", "unibox/c")
                    if is_bdmb:
                        new_url = base + "/659?b=1"
                        logging.info("BDMB: navigating to UniPin Voucher URL.")
                    else:
                        new_url = base + "/670?b=1"
                        logging.info("UPBD: navigating to UP Gift Card URL.")
                    self.driver.get(new_url)
                    self.random_sleep(0.6 if self.fast_mode else 2.0, 1.2 if self.fast_mode else 3.0)
                    try:
                        WebDriverWait(self.driver, 5 if self.fast_mode else 10).until(
                            EC.presence_of_element_located((
                                By.CSS_SELECTOR,
                                "input[placeholder*='PIN'], input[placeholder*='Code'], input[placeholder*='Serial'], input[placeholder*='serial']"
                            ))
                        )
                    except Exception:
                        pass
                    self.random_sleep(0.3, 0.7)
                    self._record_step("Payment option (URL) reached", t_payment)
                except Exception as e:
                    logging.error(f"URL bypass failed: {e}")
                    self.driver.save_screenshot("unipin_url_bypass_fail.png")
                    return False, f"URL bypass failed: {str(e)}"
            else:
                # Fallback: Physical Vouchers + voucher type click
                logging.info("Step 2 & 3: Selecting Channel & Voucher Type (click flow)...")
                unipin_handle = self.driver.current_window_handle
                if is_bdmb:
                    voucher_keywords = ["UNIPIN VOUCHER", "UNIPIN CV"]
                else:
                    voucher_keywords = ["UP GIFT CARD", "UPBD"]

                def aggressive_click_sequence():
                    self._ensure_unipin_context(unipin_handle)
                    logging.info("Attempting to click Physical Vouchers...")
                    if not self._find_and_click_physical_vouchers():
                        logging.warning("Could not click Physical Vouchers.")
                        self.driver.save_screenshot("physical_voucher_not_clicked.png")
                        return False
                    try:
                        WebDriverWait(self.driver, 8).until(
                            EC.presence_of_element_located((
                                By.XPATH,
                                "//*[contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'UNIPIN VOUCHER') or contains(translate(., 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'UP GIFT CARD')]"
                            ))
                        )
                        self.random_sleep(0.5, 1.0)
                    except Exception:
                        pass
                    self.random_sleep(1.0, 2.0)
                    logging.info(f"Targeting payment card: {'UniPin Voucher' if is_bdmb else 'UP Gift Card'}")
                    if not self._find_and_click_voucher_type(voucher_keywords, is_bdmb=is_bdmb):
                        logging.warning(f"Could not click voucher type {voucher_keywords[0]}.")
                        self.driver.save_screenshot("physical_voucher_not_clicked.png")
                        return False
                    self.random_sleep(1.0, 1.5)
                    pin_inputs = self.driver.find_elements(By.CSS_SELECTOR, "input[placeholder*='PIN'], input[placeholder*='Code']")
                    if not pin_inputs:
                        self.driver.switch_to.default_content()
                        for frame in self.driver.find_elements(By.TAG_NAME, "iframe"):
                            try:
                                self.driver.switch_to.frame(frame)
                                pin_inputs = self.driver.find_elements(By.CSS_SELECTOR, "input[placeholder*='PIN'], input[placeholder*='Code']")
                                if pin_inputs:
                                    break
                                self.driver.switch_to.default_content()
                            except Exception:
                                self.driver.switch_to.default_content()
                    if pin_inputs:
                        logging.info("Navigation to PIN entry successful.")
                        return True
                    self.driver.save_screenshot("physical_voucher_not_clicked.png")
                    return False

                for attempt in range(5):
                    if aggressive_click_sequence():
                        break
                    logging.info(f"Retrying Channel selection sequence... (Attempt {attempt})")
                    self.driver.save_screenshot(f"channel_retry_{attempt}.png")
                    self.random_sleep(1.0, 2.0)

            # Step 4: Enter Voucher Details (Serial and PIN)
            logging.info("Step 4: Entering Voucher Details...")
            self.random_sleep(0.2, 0.5)
            
            # Helper to find inputs in current context
            def find_voucher_inputs():
                s_in = self.driver.find_elements(By.CSS_SELECTOR, "input[placeholder*='Serial'], input[placeholder*='serial'], input[id*='serial'], input[name*='serial']")
                p_in = self.driver.find_elements(By.CSS_SELECTOR, "input[placeholder*='PIN'], input[placeholder*='pin'], input[type='password'], input[id*='pin'], input[name*='pin'], input[placeholder*='Code'], input[placeholder*='code']")
                return s_in, [el for el in p_in if el.is_displayed()]

            # Split by space or just use whole if no space
            parts = voucher_code.split()
            serial = parts[0] if len(parts) > 1 else ""
            pin = parts[-1] 
            clean_serial = serial.replace("-", "").strip()
            clean_pin = pin.replace("-", "").strip()
            
            serial_inputs, pin_inputs = [], []
            for retry in range(5):
                serial_inputs, pin_inputs = find_voucher_inputs()
                if pin_inputs: break
                
                # Check iframes again if not found
                self.driver.switch_to.default_content()
                iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
                for frame in iframes:
                    try:
                        self.driver.switch_to.frame(frame)
                        serial_inputs, pin_inputs = find_voucher_inputs()
                        if pin_inputs: break
                        # Nested
                        sub_frames = self.driver.find_elements(By.TAG_NAME, "iframe")
                        for sf in sub_frames:
                            try:
                                self.driver.switch_to.frame(sf)
                                serial_inputs, pin_inputs = find_voucher_inputs()
                                if pin_inputs: break
                                self.driver.switch_to.parent_frame()
                            except: pass
                        if pin_inputs: break
                        self.driver.switch_to.default_content()
                    except: self.driver.switch_to.default_content()
                
                if pin_inputs: break
                self.random_sleep(0.2, 0.4)

            if pin_inputs:
                t_key = time.time()
                pin_inputs.sort(key=lambda x: (x.location['y'], x.location['x']))
                # Fill Serial
                if serial_inputs and clean_serial:
                    self.paste_type(serial_inputs[0], clean_serial)
                
                # Fill PIN
                if len(pin_inputs) >= 4:
                    chunks = [clean_pin[i:i+4] for i in range(0, len(clean_pin), 4)]
                    for i in range(min(len(chunks), len(pin_inputs))):
                        self.paste_type(pin_inputs[i], chunks[i])
                else:
                    self.paste_type(pin_inputs[0], clean_pin)
                self._record_step("Key pasted", t_key)
            else:
                logging.error("Final Failure: Could not find PIN/Code fields!")
                return False, "Could not find PIN/Code input fields on the page."

            if not pin_inputs:
                logging.error("Final Failure: Could not find any input field for PIN/Code!")
                self.driver.save_screenshot("no_input_found_pin.png")
                return False, "No PIN input fields found."
            
            # Step 5: Confirm
            t_confirm = time.time()
            logging.info("Step 5: Clicking Confirm...")
            try:
                self.random_sleep(0.1, 0.2)
                
                # Proactive: Also try to press Enter on the last input as a fallback
                try:
                    from selenium.webdriver.common.keys import Keys
                    # Last input used was either target_pin_input or one of pin_inputs
                    active_el = self.driver.switch_to.active_element
                    if active_el:
                        logging.info("Sending ENTER key to active element as fallback.")
                        active_el.send_keys(Keys.ENTER)
                except:
                    pass

                confirm_selectors = [
                    "//button[contains(translate(text(), 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'CONFIRM')]",
                    "//button[contains(text(), 'Confirm')]",
                    "//button[contains(text(), 'Submit')]",
                    "//button[contains(text(), 'Proceed')]",
                    "//button[@type='submit']",
                    "//*[contains(@class, 'confirm') and (name()='button' or name()='div')]"
                ]
                
                confirm_btn = None
                for selector in confirm_selectors:
                    try:
                        elements = self.driver.find_elements(By.XPATH, selector)
                        for el in elements:
                            if el.is_displayed():
                                confirm_btn = el
                                break
                        if confirm_btn: break
                    except: continue

                if confirm_btn:
                    logging.info(f"Found Confirm button: {confirm_btn.text}. Clicking...")
                    self.human_click(confirm_btn)
                    self._record_step("Confirm clicked", t_confirm)
                else:
                    logging.error("Could not find Confirm button!")
                    self.driver.save_screenshot("confirm_btn_not_found.png")
                    return False, "Could not find the 'Confirm' button on the payment page."
            except Exception as e:
                 logging.error(f"Confirm Button Failed: {e}")
                 self.driver.save_screenshot("confirm_btn_fail.png")
                 return False, f"Error clicking confirm button: {str(e)}"

            self.random_sleep(0.1, 0.2)
            
            # Try to capture the actual result message from the screen
            final_msg = "Top-up process finished. Please check the game."
            try:
                # Common UniPin success/error elements
                result_elements = self.driver.find_elements(By.XPATH, "//*[contains(@class, 'success') or contains(@class, 'error') or contains(@class, 'status') or contains(@class, 'message')]")
                for el in result_elements:
                    if el.is_displayed() and len(el.text) > 5:
                        final_msg = el.text
                        break
            except:
                pass

            self.driver.save_screenshot("unipin_result.png")
            
            # Check for common success indicators
            page_text = self.driver.page_source.lower()
            if "success" in page_text or "successful" in page_text or "completed" in page_text:
                 return True, final_msg
            
            return True, final_msg # Return true but with the captured message

        except Exception as e:
            logging.error(f"UniPin Transaction Failed: {e}")
            self.driver.save_screenshot("unipin_error.png")
            return False, str(e)

    def reset_for_reuse(self, shop_url=None):
        """Close extra tabs and navigate to shop URL so the same driver can be reused."""
        shop_url = shop_url or GARENA_SHOP_URL
        try:
            handles = list(self.driver.window_handles)
            if len(handles) > 1:
                self.driver.switch_to.window(handles[0])
                for h in handles[1:]:
                    try:
                        self.driver.switch_to.window(h)
                        self.driver.close()
                    except Exception:
                        pass
                self.driver.switch_to.window(handles[0])
            self.driver.get(shop_url)
        except Exception as e:
            logging.warning(f"reset_for_reuse failed: {e}")

    def close(self, shop_url=None):
        try:
            if self._shared_driver:
                self.reset_for_reuse(shop_url)
            else:
                self.driver.quit()
        except Exception:
            pass

if __name__ == "__main__":
    # Test Data provided by USER
    # Example 1: BDMB (UniPin Voucher)
    TEST_UID = "1711537287" 
    TEST_PACKAGE = "25 Diamond" 
    TEST_CODE_BDMB = "BDMB-U-S-01370133 2563-3917-5626-24365"
    
    # Example 2: UPBD (UP Gift Card) - placeholder example
    # TEST_CODE_UPBD = "UPBD-1234567890123456"

    bot = GarenaTopUpBot(headless=False)
    try:
        # Use Example 1 for test
        if bot.login_and_start(TEST_UID):
            bot.process_unipin_transaction(TEST_PACKAGE, TEST_CODE_BDMB)
    finally:
        time.sleep(30)
        bot.close()
