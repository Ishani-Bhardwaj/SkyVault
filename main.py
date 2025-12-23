from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
import os

# --- Flask Setup ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'this-is-secret'  # Change in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///skyvault.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max upload

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

# Create uploads folder if not exists
if not os.path.exists('uploads'):
    os.makedirs('uploads')

# --- Database Models ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

# --- Create database tables automatically ---
with app.app_context():
    db.create_all()

# --- Admin credentials (hardcoded for simplicity) ---
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

# --- Routes ---

# Signup
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Check if user already exists
        if User.query.filter_by(username=username).first():
            return "Username already exists!"

        # Hash and store password
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, password=hashed_pw)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))

    return render_template('register.html')

# Login
@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Admin login
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))

        # Normal user login
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            session['user'] = user.username
            return redirect(url_for('dashboard'))
        else:
            return "Invalid credentials!"

    return render_template('login.html')

# User dashboard
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['user'])

# Upload file
@app.route('/upload', methods=['POST'])
def upload():
    if 'user' not in session:
        return redirect(url_for('login'))

    file = request.files['file']
    if file:
        filename = file.filename
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        user = User.query.filter_by(username=session['user']).first()
        new_file = File(filename=filename, user_id=user.id)
        db.session.add(new_file)
        db.session.commit()

    return redirect(url_for('dashboard'))

# View uploaded files
@app.route('/files')
def files():
    if 'user' not in session:
        return redirect(url_for('login'))

    user = User.query.filter_by(username=session['user']).first()
    files = [f.filename for f in File.query.filter_by(user_id=user.id).all()]
    return render_template('files.html', files=files)

# Download file
@app.route('/download/<filename>')
def download(filename):
    if 'user' not in session:
        return redirect(url_for('login'))
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

# Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Admin dashboard
@app.route('/admin')
def admin_dashboard():
    if 'admin' not in session:
        return redirect(url_for('login'))

    students = []
    for user in User.query.all():
        count = File.query.filter_by(user_id=user.id).count()
        students.append((user.username, count))

    return render_template('admin_dashboard.html', students=students)

# Admin view of user files
@app.route('/admin/view/<username>')
def admin_view(username):
    if 'admin' not in session:
        return redirect(url_for('login'))

    user = User.query.filter_by(username=username).first()
    files = [f.filename for f in File.query.filter_by(user_id=user.id).all()]
    return render_template('files.html', files=files)

# --- Run locally ---
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
