from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app import db
from app.models import Sample, Patient
from datetime import datetime

sampling = Blueprint('sampling', __name__)

def safe_int(value, default=None):
    if value is None or value == '':
        return default
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default

@sampling.route('/sampling', methods=['GET', 'POST'])
@login_required
def sampling_bind():
    if request.method == 'POST':
        sample_code = request.form.get('sample_code')
        id_card = request.form.get('id_card')
        sampling_location = request.form.get('sampling_location')
        
        sample = Sample.query.filter_by(sample_code=sample_code).first()
        if not sample:
            flash('样本条码不存在', 'danger')
            return redirect(url_for('sampling.sampling_bind'))
        
        if sample.status != Sample.STATUS_REGISTERED:
            flash(f'样本状态为 {sample.status}，无法进行采样绑定', 'danger')
            return redirect(url_for('sampling.sampling_bind'))
        
        patient = Patient.query.filter_by(id_card=id_card).first()
        if not patient:
            flash('身份证号对应的人员不存在，请先进行人员登记', 'danger')
            return redirect(url_for('sampling.sampling_bind'))
        
        if sample.patient_id and sample.patient_id != patient.id:
            flash('样本已绑定其他人员', 'danger')
            return redirect(url_for('sampling.sampling_bind'))
        
        sample.patient_id = patient.id
        sample.sampling_time = datetime.utcnow()
        sample.sampling_location = sampling_location
        sample.sampler_id = current_user.id
        sample.status = Sample.STATUS_SAMPLED
        
        db.session.commit()
        
        flash(f'采样绑定成功！样本条码: {sample_code}', 'success')
        return redirect(url_for('sampling.sampling_bind'))
    
    return render_template('sampling/bind.html')

@sampling.route('/sampling/quick', methods=['GET', 'POST'])
@login_required
def quick_sampling():
    if request.method == 'POST':
        sample_code = request.form.get('sample_code')
        name = request.form.get('name')
        id_card = request.form.get('id_card')
        phone = request.form.get('phone')
        gender = request.form.get('gender')
        age = request.form.get('age')
        address = request.form.get('address')
        sampling_location = request.form.get('sampling_location')
        
        if not sample_code or not name or not id_card:
            flash('样本条码、姓名和身份证号为必填项', 'danger')
            return redirect(url_for('sampling.quick_sampling'))
        
        patient = Patient.query.filter_by(id_card=id_card).first()
        if patient:
            patient.name = name
            patient.phone = phone
            patient.gender = gender
            patient.age = safe_int(age)
            patient.address = address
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
            db.session.flush()
        
        sample = Sample.query.filter_by(sample_code=sample_code).first()
        if sample:
            if sample.status != Sample.STATUS_REGISTERED:
                flash(f'样本状态为 {sample.status}，无法进行采样', 'danger')
                return redirect(url_for('sampling.quick_sampling'))
            sample.patient_id = patient.id
        else:
            sample = Sample(
                sample_code=sample_code,
                patient_id=patient.id,
                status=Sample.STATUS_REGISTERED
            )
            db.session.add(sample)
        
        sample.sampling_time = datetime.utcnow()
        sample.sampling_location = sampling_location
        sample.sampler_id = current_user.id
        sample.status = Sample.STATUS_SAMPLED
        
        db.session.commit()
        
        flash(f'快速采样成功！样本条码: {sample_code}', 'success')
        return redirect(url_for('sampling.quick_sampling'))
    
    return render_template('sampling/quick.html')

@sampling.route('/sampling/history')
@login_required
def sampling_history():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    
    query = Sample.query.filter(Sample.status == Sample.STATUS_SAMPLED)
    
    if search:
        query = query.join(Patient).filter(
            Sample.sample_code.contains(search) | 
            Patient.name.contains(search) | 
            Patient.id_card.contains(search)
        )
    
    pagination = query.order_by(Sample.sampling_time.desc()).paginate(page=page, per_page=per_page, error_out=False)
    samples = pagination.items
    
    return render_template('sampling/history.html', samples=samples, pagination=pagination, search=search)
