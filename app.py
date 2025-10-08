from flask import Flask, render_template, request, redirect, url_for, flash, session, make_response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
import io, csv, os

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET','change-this-secret')

db_url = os.getenv('DATABASE_URL', 'sqlite:///lab_system.db')
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    age = db.Column(db.String(20), nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    date_tested = db.Column(db.String(30), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    categories = db.relationship('TestCategory', backref='patient', cascade='all, delete-orphan', lazy=True)

class TestCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(120), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    results = db.relationship('TestResult', backref='category', cascade='all, delete-orphan', lazy=True)

class TestResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('test_category.id'), nullable=False)
    test_name = db.Column(db.String(200), nullable=False)
    result_value = db.Column(db.String(200), nullable=True)
    unit = db.Column(db.String(50), nullable=True)
    status = db.Column(db.String(20), nullable=True)

CATEGORIES = {
    "Clinical Chemistry": [("Triglyceride","mg/dl"),("Total Cholesterol","mg/dl"),("HDL","mg/dl"),("LDL","mg/dl"),
                           ("FBS","mg/dl"),("Random Blood Sugar","mg/dl"),("Creatinine","mg/dl"),("Blood Uric Acid","mg/dl"),
                           ("Blood Urea Nitrogen","mg/dl"),("SGOT/AST","IU/L"),("SGPT/ALT","IU/L"),("Sodium","mEq/L"),
                           ("Potassium","mEq/L"),("Chloride","mEq/L"),("Calcium","mg/dl"),("HBA1C","%")],
    "Hematology":[("Hemoglobin","g/dl"),("Hematocrit","%"),("RBC Count","10^6/uL"),("WBC Count","/uL"),
                  ("Neutrophils","%"),("Lymphocytes","%"),("Monocytes","%"),("Eosinophils","%"),("Basophils","%"),("Platelets","/uL"),
                  ("CT","sec"),("BT","min"),("Blood Type","")],
    "Clinical Microscopy":[("Color",""),("Transparency",""),("Glucose",""),("Protein",""),("pH",""),("Specific Gravity",""),
                           ("WBC",""),("RBC",""),("Epithelial Cells",""),("Amorphous Urates/Phosphates",""),("Mucus Threads",""),("Bacteria",""),("Others","")],
    "Fecalysis":[("Color",""),("Consistency",""),("WBC",""),("RBC",""),("Ova or Parasite",""),("Fat Globule",""),("Others","")],
    "Serology":[("TSH","uIU/mL"),("T4","ug/dL"),("T3","ng/mL"),("PSA","ng/mL"),("NS1",""),("IgG",""),("IgM","")]
}

with app.app_context():
    db.create_all()
    if not Employee.query.filter_by(email='admin@knh.com').first():
        admin = Employee(email='admin@knh.com', password=generate_password_hash('admin123'))
        db.session.add(admin); db.session.commit()

def require_login():
    return 'user' in session

@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pwd = request.form['password']
        user = Employee.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, pwd):
            session['user'] = user.email
            return redirect(url_for('dashboard'))
        flash('Invalid credentials','danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if not require_login(): return redirect(url_for('login'))
    q = request.args.get('q','').strip()
    if q:
        patients = Patient.query.filter(Patient.name.ilike(f"%{q}%")).order_by(Patient.number).all()
    else:
        patients = Patient.query.order_by(Patient.number).all()
    return render_template('dashboard.html', patients=patients, q=q)

@app.route('/add_patient', methods=['GET','POST'])
def add_patient():
    if not require_login(): return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form['name']
        age = request.form.get('age') or None
        gender = request.form.get('gender') or None
        date_tested = request.form.get('date_tested') or None
        last = db.session.query(db.func.max(Patient.number)).scalar() or 0
        number = int(last) + 1
        p = Patient(number=number, name=name, age=age, gender=gender, date_tested=date_tested)
        db.session.add(p); db.session.commit()
        flash('Patient added','success')
        return redirect(url_for('dashboard'))
    return render_template('add_patient.html')

@app.route('/edit_patient/<int:patient_id>', methods=['GET','POST'])
def edit_patient(patient_id):
    if not require_login(): return redirect(url_for('login'))
    p = Patient.query.get_or_404(patient_id)
    if request.method == 'POST':
        p.name = request.form['name']
        p.age = request.form.get('age') or None
        p.gender = request.form.get('gender') or None
        p.date_tested = request.form.get('date_tested') or None
        db.session.commit()
        flash('Patient updated','success')
        return redirect(url_for('dashboard'))
    return render_template('edit_patient.html', patient=p)

@app.route('/delete_patient/<int:patient_id>', methods=['POST'])
def delete_patient(patient_id):
    if not require_login(): return redirect(url_for('login'))
    p = Patient.query.get_or_404(patient_id)
    cats = TestCategory.query.filter_by(patient_id=p.id).all()
    for c in cats:
        TestResult.query.filter_by(category_id=c.id).delete()
    TestCategory.query.filter_by(patient_id=p.id).delete()
    db.session.delete(p); db.session.commit()
    flash('Patient deleted','info')
    return redirect(url_for('dashboard'))

@app.route('/patient/<int:patient_id>')
def patient_view(patient_id):
    if not require_login(): return redirect(url_for('login'))
    p = Patient.query.get_or_404(patient_id)
    categories = TestCategory.query.filter_by(patient_id=p.id).order_by(TestCategory.created_at.desc()).all()
    return render_template('patient_view.html', patient=p, categories=categories)

@app.route('/add_results/<int:patient_id>', methods=['GET','POST'])
def add_results(patient_id):
    if not require_login(): return redirect(url_for('login'))
    p = Patient.query.get_or_404(patient_id)
    chosen = None
    if request.method == 'POST' and request.form.get('action') == 'choose_category':
        chosen = request.form.get('category')
        return render_template('add_results.html', patient=p, categories=CATEGORIES, chosen=chosen)
    if request.method == 'POST' and request.form.get('action') == 'save_results':
        category_name = request.form.get('category_name')
        cat = TestCategory(category=category_name, patient_id=p.id)
        db.session.add(cat); db.session.commit()
        tests = CATEGORIES.get(category_name, [])
        for test, unit in tests:
            val = request.form.get(test)
            if category_name in ['Clinical Microscopy','Fecalysis']:
                status = None
            else:
                status = request.form.get(f'{test}_status') or None
            if val and val.strip() != '':
                tr = TestResult(category_id=cat.id, test_name=test, result_value=val, unit=unit, status=status)
                db.session.add(tr)
        db.session.commit()
        flash('Results saved','success')
        return redirect(url_for('patient_view', patient_id=p.id))
    return render_template('add_results.html', patient=p, categories=CATEGORIES)

@app.route('/category/<int:category_id>')
def category_view(category_id):
    if not require_login(): return redirect(url_for('login'))
    cat = TestCategory.query.get_or_404(category_id)
    results = TestResult.query.filter_by(category_id=cat.id).all()
    p = Patient.query.get_or_404(cat.patient_id)
    return render_template('category_view.html', category=cat, results=results, patient=p)

@app.route('/edit_result/<int:result_id>', methods=['GET','POST'])
def edit_result(result_id):
    if not require_login(): return redirect(url_for('login'))
    r = TestResult.query.get_or_404(result_id)
    if request.method == 'POST':
        r.result_value = request.form.get('result_value')
        if TestCategory.query.get(r.category_id).category not in ['Clinical Microscopy','Fecalysis']:
            r.status = request.form.get('status') or r.status
        db.session.commit()
        flash('Result updated','success')
        return redirect(url_for('category_view', category_id=r.category_id))
    return render_template('edit_result.html', result=r, category=TestCategory.query.get(r.category_id))

@app.route('/delete_result/<int:result_id>', methods=['POST'])
def delete_result(result_id):
    if not require_login(): return redirect(url_for('login'))
    r = TestResult.query.get_or_404(result_id)
    cid = r.category_id
    db.session.delete(r); db.session.commit()
    flash('Result deleted','info')
    return redirect(url_for('category_view', category_id=cid))

@app.route('/print_category/<int:category_id>')
def print_category(category_id):
    cat = TestCategory.query.get_or_404(category_id)
    results = TestResult.query.filter_by(category_id=cat.id).all()
    p = Patient.query.get_or_404(cat.patient_id)
    return render_template('print_category.html', category=cat, results=results, patient=p)

@app.route('/download_category/<int:category_id>')
def download_category(category_id):
    cat = TestCategory.query.get_or_404(category_id)
    results = TestResult.query.filter_by(category_id=cat.id).all()
    p = Patient.query.get_or_404(cat.patient_id)
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['Patient', 'Number', 'Date Tested', 'Category', 'Test', 'Result', 'Unit', 'Status'])
    for r in results:
        cw.writerow([p.name, p.number, p.date_tested, cat.category, r.test_name, r.result_value, r.unit or '', r.status or ''])
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = f"attachment; filename=patient_{p.number}_{cat.category}.csv"
    output.headers["Content-type"] = "text/csv"
    return output

if __name__ == '__main__':
    app.run(debug=True)
