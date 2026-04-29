from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app import db
from app.models import Patient, Sample
from datetime import datetime
import random
import string

registration = Blueprint('registration', __name__)

def generate_sample_code():
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f'NC{timestamp}{random_str}'

def safe_int(value, default=None):
    if value is None or value == '':
        return default
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default

@registration.route('/registration', methods=['GET', 'POST'])
@login_required
def register_patient():
    if request.method == 'POST':
        name = request.form.get('name')
        id_card = request.form.get('id_card')
        phone = request.form.get('phone')
        gender = request.form.get('gender')
        age = request.form.get('age')
        address = request.form.get('address')
        generate_sample = request.form.get('generate_sample') == 'on'
        
        if not name or not id_card:
            flash('姓名和身份证号为必填项', 'danger')
            return redirect(url_for('registration.register_patient'))
        
        existing_patient = Patient.query.filter_by(id_card=id_card).first()
        
        if existing_patient:
            patient = existing_patient
            patient.name = name
            patient.phone = phone
            patient.gender = gender
            patient.age = safe_int(age)
            patient.address = address
            flash('人员信息已更新', 'success')
        else:
            patient = Patient(
                name=name,
                id_card=id_card,
                phone=phone,
                gender=gender,
                age=safe_int(age),
                address=address
            )
            db.session.add(patient)
            flash('人员登记成功', 'success')
        
        db.session.commit()
        
        if generate_sample:
            sample_code = generate_sample_code()
            sample = Sample(
                sample_code=sample_code,
                patient_id=patient.id,
                status=Sample.STATUS_REGISTERED
            )
            db.session.add(sample)
            db.session.commit()
            flash(f'样本条码已生成: {sample_code}', 'success')
            return redirect(url_for('registration.sample_detail', sample_id=sample.id))
        
        return redirect(url_for('registration.patient_list'))
    
    return render_template('registration/register.html')

@registration.route('/patients')
@login_required
def patient_list():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    
    query = Patient.query
    if search:
        query = query.filter(
            Patient.name.contains(search) | 
            Patient.id_card.contains(search) | 
            Patient.phone.contains(search)
        )
    
    pagination = query.order_by(Patient.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    patients = pagination.items
    
    return render_template('registration/patient_list.html', patients=patients, pagination=pagination, search=search)

@registration.route('/patient/<int:patient_id>')
@login_required
def patient_detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    samples = Sample.query.filter_by(patient_id=patient.id).order_by(Sample.created_at.desc()).all()
    
    return render_template('registration/patient_detail.html', patient=patient, samples=samples)

@registration.route('/patient/<int:patient_id>/edit', methods=['GET', 'POST'])
@login_required
def patient_edit(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    if request.method == 'POST':
        patient.name = request.form.get('name')
        patient.id_card = request.form.get('id_card')
        patient.phone = request.form.get('phone')
        patient.gender = request.form.get('gender')
        age = request.form.get('age')
        patient.age = safe_int(age)
        patient.address = request.form.get('address')
        
        db.session.commit()
        flash('人员信息已更新', 'success')
        return redirect(url_for('registration.patient_detail', patient_id=patient.id))
    
    return render_template('registration/patient_edit.html', patient=patient)

@registration.route('/patient/<int:patient_id>/generate_sample', methods=['POST'])
@login_required
def generate_sample_for_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    sample_code = generate_sample_code()
    sample = Sample(
        sample_code=sample_code,
        patient_id=patient.id,
        status=Sample.STATUS_REGISTERED
    )
    db.session.add(sample)
    db.session.commit()
    
    flash(f'样本条码已生成: {sample_code}', 'success')
    return redirect(url_for('registration.sample_detail', sample_id=sample.id))

@registration.route('/sample/<int:sample_id>')
@login_required
def sample_detail(sample_id):
    sample = Sample.query.get_or_404(sample_id)
    return render_template('registration/sample_detail.html', sample=sample)

@registration.route('/samples')
@login_required
def sample_list():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    status = request.args.get('status', '')
    
    query = Sample.query
    if search:
        query = query.join(Patient).filter(
            Sample.sample_code.contains(search) | 
            Patient.name.contains(search) | 
            Patient.id_card.contains(search)
        )
    if status:
        query = query.filter(Sample.status == status)
    
    pagination = query.order_by(Sample.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    samples = pagination.items
    
    return render_template('registration/sample_list.html', samples=samples, pagination=pagination, search=search, status=status)
