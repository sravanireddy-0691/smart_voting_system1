import sqlite3
import random
import datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash

app = Flask(__name__)
app.secret_key = 'smart_voting_super_secret_key_2026'

def get_db():
    conn = sqlite3.connect('voting_system.db')
    conn.row_factory = sqlite3.Row
    return conn

def log_audit(voter_id, attempt_type, ip_address, status):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (voter_id, attempt_type, ip_address, status) VALUES (?, ?, ?, ?)",
        (voter_id, attempt_type, ip_address, status)
    )
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return render_template('index.html')

# ============================================
# NEW REGISTRATION ROUTE ADDED HERE
# ============================================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        voter_id = request.form.get('voter_id', '').strip().upper()
        name = request.form.get('name', '').strip()
        aadhaar = request.form.get('aadhaar', '').strip()
        mobile = request.form.get('mobile', '').strip()
        user_ip = request.remote_addr

        # Validation: Check if all fields are filled
        if not voter_id or not name or not aadhaar or not mobile:
            flash("All fields are required!", "danger")
            return redirect(url_for('register'))

        # Validation: Aadhaar must be 12 digits
        if len(aadhaar) != 12 or not aadhaar.isdigit():
            flash("Aadhaar number must be 12 digits!", "danger")
            return redirect(url_for('register'))

        # Validation: Mobile must be 10 digits
        if len(mobile) != 10 or not mobile.isdigit():
            flash("Mobile number must be 10 digits!", "danger")
            return redirect(url_for('register'))

        conn = get_db()
        cursor = conn.cursor()

        # Check if Voter ID already exists
        cursor.execute("SELECT * FROM voters WHERE voter_id = ?", (voter_id,))
        if cursor.fetchone():
            flash("Voter ID already exists! Please use a different ID.", "warning")
            conn.close()
            return redirect(url_for('register'))

        # Check if Aadhaar already exists
        cursor.execute("SELECT * FROM voters WHERE aadhaar = ?", (aadhaar,))
        if cursor.fetchone():
            flash("This Aadhaar number is already registered!", "warning")
            conn.close()
            return redirect(url_for('register'))

        # Insert new voter
        cursor.execute(
            "INSERT INTO voters (voter_id, name, aadhaar, mobile, has_voted, voted_at) VALUES (?, ?, ?, ?, 0, NULL)",
            (voter_id, name, aadhaar, mobile)
        )
        conn.commit()
        conn.close()

        log_audit(voter_id, "NEW_VOTER_REGISTERED", user_ip, "SUCCESS")
        flash("Voter registered successfully! You can now login with your credentials.", "success")
        return redirect(url_for('index'))

    # If GET request, render the registration page
    return render_template('register.html')

@app.route('/verify-voter', methods=['POST'])
def verify_voter():
    voter_id = request.form.get('voter_id', '').strip().upper()
    aadhaar = request.form.get('aadhaar', '').strip()
    user_ip = request.remote_addr

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM voters WHERE voter_id = ? AND aadhaar = ?", (voter_id, aadhaar))
    voter = cursor.fetchone()

    if not voter:
        log_audit(voter_id, "LOGIN_FAILED", user_ip, "INVALID_CREDENTIALS")
        flash("Invalid Voter ID or Aadhaar Number! Verification failed.", "danger")
        return redirect(url_for('index'))

    if voter['has_voted'] == 1:
        log_audit(voter_id, "DUPLICATE_VOTE_ATTEMPT", user_ip, "BLOCKED_ALREADY_VOTED")
        flash("SECURITY ALERT: This Voter ID has ALREADY cast a vote! Fraudulent attempt logged.", "warning")
        return redirect(url_for('index'))

    # Generate 6-digit OTP
    otp = str(random.randint(100000, 999999))
    session['temp_voter_id'] = voter['voter_id']
    session['temp_voter_name'] = voter['name']
    session['otp'] = otp
    session['otp_mobile'] = voter['mobile']

    log_audit(voter_id, "OTP_GENERATED", user_ip, "SUCCESS")
    return redirect(url_for('otp_verify'))

@app.route('/otp-verify')
def otp_verify():
    if 'temp_voter_id' not in session:
        return redirect(url_for('index'))
    return render_template('otp_verify.html', 
                           mobile=session.get('otp_mobile'),
                           demo_otp=session.get('otp'))

@app.route('/confirm-otp', methods=['POST'])
def confirm_otp():
    entered_otp = request.form.get('otp', '').strip()
    user_ip = request.remote_addr

    if entered_otp == session.get('otp'):
        session['authenticated_voter_id'] = session['temp_voter_id']
        session['voter_name'] = session['temp_voter_name']
        session.pop('otp', None)
        session.pop('temp_voter_id', None)
        log_audit(session['authenticated_voter_id'], "OTP_VERIFIED", user_ip, "AUTH_SUCCESS")
        return redirect(url_for('ballot'))
    else:
        log_audit(session.get('temp_voter_id', 'UNKNOWN'), "OTP_FAILED", user_ip, "WRONG_OTP")
        flash("Incorrect OTP! Please try again.", "danger")
        return redirect(url_for('otp_verify'))

@app.route('/ballot')
def ballot():
    if 'authenticated_voter_id' not in session:
        flash("Unauthorized access! Please verify your identity first.", "danger")
        return redirect(url_for('index'))

    voter_id = session['authenticated_voter_id']
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT has_voted FROM voters WHERE voter_id = ?", (voter_id,))
    voter = cursor.fetchone()

    if voter and voter['has_voted'] == 1:
        session.clear()
        flash("Vote already submitted for this ID.", "warning")
        return redirect(url_for('index'))

    cursor.execute("SELECT * FROM candidates")
    candidates = cursor.fetchall()
    conn.close()

    return render_template('ballot.html', candidates=candidates, voter_name=session.get('voter_name'))

@app.route('/cast-vote', methods=['POST'])
def cast_vote():
    if 'authenticated_voter_id' not in session:
        return jsonify({'status': 'error', 'message': 'Unauthorized session'}), 403

    voter_id = session['authenticated_voter_id']
    candidate_id = request.form.get('candidate_id')
    user_ip = request.remote_addr

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT has_voted FROM voters WHERE voter_id = ?", (voter_id,))
    voter = cursor.fetchone()

    if voter['has_voted'] == 1:
        conn.close()
        log_audit(voter_id, "DOUBLE_SUBMIT_ATTEMPT", user_ip, "BLOCKED")
        return jsonify({'status': 'error', 'message': 'Vote already registered!'}), 400

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("UPDATE voters SET has_voted = 1, voted_at = ? WHERE voter_id = ?", (now, voter_id))
    cursor.execute("UPDATE candidates SET votes = votes + 1 WHERE id = ?", (candidate_id,))
    conn.commit()

    cursor.execute("SELECT name, party FROM candidates WHERE id = ?", (candidate_id,))
    candidate = cursor.fetchone()
    conn.close()

    log_audit(voter_id, "VOTE_CAST_SUCCESS", user_ip, "SUCCESS")

    session['vote_receipt'] = {
        'voter_id': voter_id,
        'candidate_name': candidate['name'],
        'party': candidate['party'],
        'timestamp': now
    }

    session.pop('authenticated_voter_id', None)

    return jsonify({'status': 'success', 'redirect': url_for('success')})

@app.route('/success')
def success():
    receipt = session.get('vote_receipt')
    if not receipt:
        return redirect(url_for('index'))
    return render_template('success.html', receipt=receipt)

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM admins WHERE username = ? AND password = ?", (username, password))
        admin_user = cursor.fetchone()
        conn.close()

        if admin_user:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid Admin credentials!", "danger")

    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin'))

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM candidates ORDER BY votes DESC")
    candidates = cursor.fetchall()

    cursor.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 20")
    audit_logs = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) as total FROM voters")
    total_voters = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as voted FROM voters WHERE has_voted = 1")
    voted_count = cursor.fetchone()['voted']

    conn.close()

    return render_template('admin_dashboard.html', 
                           candidates=candidates, 
                           audit_logs=audit_logs,
                           total_voters=total_voters,
                           voted_count=voted_count)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(debug=True)