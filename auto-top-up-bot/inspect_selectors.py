import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
import time
import json

def inspect_page():
    options = uc.ChromeOptions()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--start-maximized")
    
    driver = uc.Chrome(options=options, use_subprocess=True, version_main=144)
    
    try:
        print("Navigating...")
        driver.get("https://shop.garena.my/?app=100067&channel=202953")
        time.sleep(5) # Wait for load
        
        # Save Page Source
        with open("debug_page.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("Saved debug_page.html")
        
        # Look for potential login buttons
        buttons = driver.find_elements(By.XPATH, "//*[contains(text(), 'Player ID') or contains(text(), 'Login') or @class='login-icon']")
        print(f"Found {len(buttons)} potential login elements:")
        for b in buttons:
            try:
                print(f" - Tag: {b.tag_name}, Text: '{b.text}', Class: '{b.get_attribute('class')}', ID: '{b.get_attribute('id')}'")
            except:
                pass
                
    except Exception as e:
        print(f"Error: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    inspect_page()
