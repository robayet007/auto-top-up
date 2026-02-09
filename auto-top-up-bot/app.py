import os
from flask import Flask, render_template, request, jsonify
from topup_bot import GarenaTopUpBot, create_driver, GARENA_SHOP_URL
import logging
import threading

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Persistent browser: one browser stays open from first request, reused for all top-ups
USE_PERSISTENT_BROWSER = os.environ.get("PERSISTENT_BROWSER", "1") == "1"
shared_driver = None
shared_driver_lock = threading.Lock()

# When persistent browser is on, only one request at a time uses the single browser
MAX_CONCURRENT_BROWSERS = 1 if USE_PERSISTENT_BROWSER else 5
topup_semaphore = threading.Semaphore(MAX_CONCURRENT_BROWSERS)

@app.route('/')
def home():
    return render_template('index.html')

def _run_topup_with_bot(bot, player_id, package, key, fast_mode, steps):
    """Run login + transaction; returns (success, message) and caller handles close/response."""
    import time
    login_success = bot.login_and_start(player_id)
    if not login_success:
        return False, "Login/Start Failed. Check Player ID or Network.", steps
    transaction_success, message = bot.process_unipin_transaction(package, key)
    if not fast_mode:
        time.sleep(1)
    return transaction_success, message, steps


@app.route('/process-topup', methods=['POST'])
def process_topup():
    global shared_driver
    data = request.json
    player_id = data.get('playerId')
    package = data.get('package')
    key = data.get('key')
    fast_mode = data.get('fastMode', False)

    if not all([player_id, package, key]):
        return jsonify({"status": "error", "message": "Missing required fields"}), 400

    logging.info(f"Received Top-Up Request: PID={player_id}, Pkg={package}, fast_mode={fast_mode}. Waiting for slot...")

    with topup_semaphore:
        logging.info(f"Slot acquired. Processing Top-Up: PID={player_id}")
        bot = None
        steps = []
        try:
            if USE_PERSISTENT_BROWSER:
                with shared_driver_lock:
                    if shared_driver is None:
                        logging.info("Creating persistent browser (first request).")
                        shared_driver = create_driver(headless=False)
                    bot = GarenaTopUpBot(
                        driver=shared_driver,
                        headless=False,
                        steps=steps,
                        fast_mode=fast_mode,
                        shared_driver=True,
                    )
                transaction_success, message, steps = _run_topup_with_bot(
                    bot, player_id, package, key, fast_mode, steps
                )
                try:
                    bot.close(shop_url=GARENA_SHOP_URL)
                except Exception:
                    pass
                if not transaction_success and "Login/Start Failed" in message:
                    return jsonify({"status": "error", "message": message, "steps": steps}), 500
                if transaction_success:
                    return jsonify({"status": "success", "message": message, "steps": steps})
                return jsonify({"status": "error", "message": message, "steps": steps}), 500
            else:
                # Non-persistent: new browser per request
                bot = GarenaTopUpBot(headless=False, steps=steps, fast_mode=fast_mode)
                transaction_success, message, steps = _run_topup_with_bot(
                    bot, player_id, package, key, fast_mode, steps
                )
                try:
                    bot.close()
                except Exception:
                    pass
                if not transaction_success and "Login/Start Failed" in message:
                    return jsonify({"status": "error", "message": message, "steps": steps}), 500
                if transaction_success:
                    return jsonify({"status": "success", "message": message, "steps": steps})
                return jsonify({"status": "error", "message": message, "steps": steps}), 500
        except Exception as e:
            logging.error(f"Error in process_topup: {str(e)}")
            if USE_PERSISTENT_BROWSER and shared_driver is not None:
                dr = shared_driver
                shared_driver = None
                try:
                    dr.quit()
                except Exception:
                    pass
            if bot and not USE_PERSISTENT_BROWSER:
                try:
                    bot.close()
                except Exception:
                    pass
            return jsonify({"status": "error", "message": f"Critical Error: {str(e)}", "steps": steps}), 500

if __name__ == '__main__':
    # Use threaded=True to handle multiple incoming requests
    # Flask will keep them waiting at the semaphore
    app.run(debug=False, port=5000, threaded=True, host='0.0.0.0')
