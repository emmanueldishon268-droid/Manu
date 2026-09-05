from flask import Flask, render_template_string, request, redirect
import requests, base64, json, os
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

app = Flask(__name__)

# === PUT YOUR KEYS HERE ONCE ===
CONSUMER_KEY = os.getenv("MPESA_KEY", "YOUR_CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("MPESA_SECRET", "YOUR_CONSUMER_SECRET")
SHORTCODE = os.getenv("SHORTCODE", "174379")
PASSKEY = os.getenv("PASSKEY", "YOUR_PASSKEY")

DATA_FILE = "tenants.json"

def load_tenants():
    if os.path.exists(DATA_FILE):
        return json.loads(open(DATA_FILE).read())
    return []

def save_tenants(data):
    open(DATA_FILE, 'w').write(json.dumps(data))

def push_stk(phone, amount, house):
    try:
        tok = requests.get("https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials",
                           auth=(CONSUMER_KEY, CONSUMER_SECRET), timeout=10).json()['access_token']
        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        pwd = base64.b64encode((SHORTCODE + PASSKEY + ts).encode()).decode()
        payload = {
            "BusinessShortCode": SHORTCODE, "Password": pwd, "Timestamp": ts,
            "TransactionType": "CustomerPayBillOnline", "Amount": int(amount),
            "PartyA": phone, "PartyB": SHORTCODE, "PhoneNumber": phone,
            "CallBackURL": "https://example.com/callback",
            "AccountReference": house, "TransactionDesc": f"Weekly {house}"
        }
        r = requests.post("https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest",
                          json=payload, headers={"Authorization": f"Bearer {tok}"}, timeout=10)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

def weekly_job():
    for t in load_tenants():
        print(f"Pushing {t['amount']} to {t['house']} {t['phone']}")
        push_stk(t['phone'], t['amount'], t['house'])

scheduler = BackgroundScheduler()
scheduler.add_job(weekly_job, 'cron', day_of_week='mon', hour=9, minute=0)
scheduler.start()

HTML = """
<h2>M-PAYTOKEN Weekly STK Pusher</h2>
<p>Last run will be every Monday 9am</p>
<form method="post">
 House: <input name="house" required>
 Phone (254...): <input name="phone" required>
 Amount: <input name="amount" type="number" required>
 <button>Add</button>
</form>
<hr>
<ul>
{% for t in tenants %}
<li>{{t.house}} - {{t.phone}} - KES {{t.amount}} <a href="/delete/{{loop.index0}}">remove</a> <a href="/push/{{loop.index0}}">Push Now</a></li>
{% endfor %}
</ul>
<form action="/run-all" method="post"><button>Push STK to ALL NOW (test)</button></form>
"""

@app.route("/", methods=["GET","POST"])
def home():
    tenants = load_tenants()
    if request.method=="POST":
        tenants.append({"house":request.form['house'], "phone":request.form['phone'], "amount":request.form['amount']})
        save_tenants(tenants)
        return redirect("/")
    return render_template_string(HTML, tenants=tenants)

@app.route("/delete/<int:i>")
def delete(i):
    t=load_tenants(); t.pop(i); save_tenants(t); return redirect("/")

@app.route("/push/<int:i>")
def push_one(i):
    t=load_tenants()[i]; push_stk(t['phone'], t['amount'], t['house']); return f"Pushed to {t['house']}"

@app.route("/run-all", methods=["POST"])
def run_all():
    weekly_job(); return "Pushed to all tenants!"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)