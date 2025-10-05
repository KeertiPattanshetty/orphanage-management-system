from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os
from datetime import datetime
import secrets

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///orphanage.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Admin secret key for registration
ADMIN_SECRET_KEY = "admin123456"

# Initialize database
db = SQLAlchemy(app)

# Define Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    user_type = db.Column(db.String(10), nullable=False)  # 'admin' or 'user'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    adoption_requests = db.relationship('AdoptionRequest', backref='user', lazy=True)
    donations = db.relationship('Donation', backref='user', lazy=True)
    
    def __repr__(self):
        return f'<User {self.username}>'

class Child(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    background = db.Column(db.Text, nullable=True)
    medical_condition = db.Column(db.Text, nullable=True)
    admission_date = db.Column(db.DateTime, default=datetime.utcnow)
    is_adopted = db.Column(db.Boolean, default=False)
    
    # Relationships
    adoption_requests = db.relationship('AdoptionRequest', backref='child', lazy=True)
    
    def __repr__(self):
        return f'<Child {self.name}>'

class AdoptionRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    child_id = db.Column(db.Integer, db.ForeignKey('child.id'), nullable=False)
    adopter_name = db.Column(db.String(100), nullable=False)
    adopter_address = db.Column(db.Text, nullable=False)
    adopter_phone = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'rejected'
    request_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<AdoptionRequest {self.id}>'

class Donation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    donor_name = db.Column(db.String(100), nullable=False)
    donor_email = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    message = db.Column(db.Text, nullable=True)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Donation {self.id}>'

# Create a function to create tables
def create_tables():
    with app.app_context():
        db.create_all()

# Routes for authentication
@app.route('/')
def index():
    return render_template('base.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')
        admin_key = request.form.get('admin_key', '')
        
        # Check if user already exists
        user_exists = User.query.filter_by(email=email).first()
        if user_exists:
            flash('Email already exists.')
            return redirect(url_for('signup'))
        
        # Validate admin registration with secret key
        if user_type == 'admin' and admin_key != ADMIN_SECRET_KEY:
            flash('Invalid admin secret key')
            return redirect(url_for('signup'))
        
        # Create new user
        new_user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            user_type=user_type
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created successfully!')
        return redirect(url_for('login'))
    
    return render_template('auth/signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        # Check if user exists and password is correct
        if not user or not check_password_hash(user.password, password):
            flash('Please check your login details and try again.')
            return redirect(url_for('login'))
        
        # Set session
        session['user_id'] = user.id
        session['user_type'] = user.user_type
        
        # Redirect based on user type
        if user.user_type == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
            
    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# Admin routes
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    children_count = Child.query.filter_by(is_adopted=False).count()
    adoption_requests = AdoptionRequest.query.filter_by(status='pending').count()
    donations = Donation.query.count()
    
    return render_template(
        'admin/dashboard.html', 
        children_count=children_count,
        adoption_requests=adoption_requests,
        donations=donations
    )

@app.route('/admin/add_child', methods=['GET', 'POST'])
def add_child():
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        age = request.form.get('age')
        gender = request.form.get('gender')
        background = request.form.get('background')
        medical_condition = request.form.get('medical_condition')
        
        new_child = Child(
            name=name,
            age=age,
            gender=gender,
            background=background,
            medical_condition=medical_condition,
            admission_date=datetime.now(),
            is_adopted=False
        )
        
        db.session.add(new_child)
        db.session.commit()
        
        flash('Child added successfully!')
        return redirect(url_for('children_list'))
    
    return render_template('admin/add_child.html')

@app.route('/admin/children')
def children_list():
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    children = Child.query.all()
    return render_template('admin/children_list.html', children=children)

@app.route('/admin/child/update/<int:id>', methods=['GET', 'POST'])
def update_child(id):
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    child = Child.query.get_or_404(id)
    
    if request.method == 'POST':
        child.name = request.form.get('name')
        child.age = request.form.get('age')
        child.gender = request.form.get('gender')
        child.background = request.form.get('background')
        child.medical_condition = request.form.get('medical_condition')
        child.is_adopted = True if request.form.get('is_adopted') else False
        
        db.session.commit()
        flash('Child information updated!')
        return redirect(url_for('children_list'))
    
    return render_template('admin/add_child.html', child=child)

@app.route('/admin/adoption_requests')
def adoption_requests():
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    requests = AdoptionRequest.query.all()
    return render_template('admin/adopters.html', adoption_requests=requests)

@app.route('/admin/adoption_request/<int:id>/<action>')
def handle_adoption_request(id, action):
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    request = AdoptionRequest.query.get_or_404(id)
    
    if action == 'approve':
        request.status = 'approved'
        request.child.is_adopted = True
        flash('Adoption request approved!')
    elif action == 'reject':
        request.status = 'rejected'
        flash('Adoption request rejected!')
    
    db.session.commit()
    return redirect(url_for('adoption_requests'))

@app.route('/admin/donors')
def admin_donors():
    if 'user_id' not in session or session['user_type'] != 'admin':
        flash('Access denied: Admin privileges required')
        return redirect(url_for('login'))
    
    donations = Donation.query.all()
    return render_template('admin/donors.html', donations=donations)

# User routes
@app.route('/user/my_adoption_requests')
def my_adoption_requests():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get all adoption requests made by the current user
    user_requests = AdoptionRequest.query.filter_by(user_id=session['user_id']).all()
    
    # For each request, get the child's information
    requests_data = []
    for request in user_requests:
        child = Child.query.get(request.child_id)
        requests_data.append({
            'request': request,
            'child': child
        })
    
    return render_template('user/my_adoption_requests.html', requests_data=requests_data)


@app.route('/user/dashboard')
def user_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get pending adoption requests count for this user
    pending_requests = AdoptionRequest.query.filter_by(
        user_id=session['user_id'], 
        status='pending'
    ).count()
    
    return render_template('user/dashboard.html', pending_requests=pending_requests)

@app.route('/user/adopter')
def adopter_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get all unadopted children
    children = Child.query.filter_by(is_adopted=False).all()
    return render_template('user/adopter.html', children=children)

@app.route('/user/adopt/<int:child_id>', methods=['POST'])
def adopt_child(child_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Check if the child exists and is not adopted
    child = Child.query.get_or_404(child_id)
    if child.is_adopted:
        flash('This child is already adopted')
        return redirect(url_for('adopter_page'))
    
    # Create adoption request
    name = request.form.get('name')
    address = request.form.get('address')
    phone = request.form.get('phone')
    reason = request.form.get('reason')
    
    new_request = AdoptionRequest(
        user_id=session['user_id'],
        child_id=child_id,
        adopter_name=name,
        adopter_address=address,
        adopter_phone=phone,
        reason=reason,
        status='pending'
    )
    
    db.session.add(new_request)
    db.session.commit()
    
    flash('Adoption request submitted successfully!')
    return redirect(url_for('adopter_page'))

@app.route('/user/donor', methods=['GET', 'POST'])
def donor_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        amount = request.form.get('amount')
        message = request.form.get('message')
        
        new_donation = Donation(
            user_id=session['user_id'],
            donor_name=name,
            donor_email=email,
            amount=amount,
            message=message,
            date=datetime.now()
        )
        
        db.session.add(new_donation)
        db.session.commit()
        
        flash('Thank you for your donation!')
        return redirect(url_for('donor_page'))
    
    # Get orphanage staff contacts for display
    staff_contacts = [
        {'name': 'John Doe', 'position': 'Director', 'phone': '123-456-7890', 'email': 'john@orphanage.org'},
        {'name': 'Jane Smith', 'position': 'Administrative Officer', 'phone': '123-456-7891', 'email': 'jane@orphanage.org'},
        {'name': 'Mike Johnson', 'position': 'Caretaker', 'phone': '123-456-7892', 'email': 'mike@orphanage.org'},
    ]
    
    return render_template('user/donor.html', staff_contacts=staff_contacts)

if __name__ == '__main__':
    # Create tables before running the app
    create_tables()
    app.run(debug=True)