from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Sample, Patient
from datetime import datetime

sample = Blueprint('sample', __name__)

@sample.route('/sample/storage', methods=['GET', 'POST'])
@login_required
def sample_storage():
    if request.method == 'POST':
        sample_codes = request.form.get('sample_codes', '').strip().split('\n')
        sample_codes = [code.strip() for code in sample_codes if code.strip()]
        
        if not sample_codes:
            flash('请输入样本条码', 'danger')
            return redirect(url_for('sample.sample_storage'))
        
        success_count = 0
        fail_count = 0
        fail_messages = []
        
        for sample_code in sample_codes:
            sample_obj = Sample.query.filter_by(sample_code=sample_code).first()
            
            if not sample_obj:
                fail_count += 1
                fail_messages.append(f'{sample_code}: 样本不存在')
                continue
            
            if sample_obj.status != Sample.STATUS_SAMPLED:
                fail_count += 1
                fail_messages.append(f'{sample_code}: 样本状态为{sample_obj.status}，无法入库')
                continue
            
            sample_obj.status = Sample.STATUS_STORED
            success_count += 1
        
        db.session.commit()
        
        if success_count > 0:
            flash(f'成功入库 {success_count} 个样本', 'success')
        if fail_count > 0:
            flash(f'入库失败 {fail_count} 个样本: {"; ".join(fail_messages)}', 'danger')
        
        return redirect(url_for('sample.sample_storage'))
    
    return render_template('sample/storage.html')

@sample.route('/sample/storage/scan', methods=['GET', 'POST'])
@login_required
def scan_storage():
    if request.method == 'POST':
        sample_code = request.form.get('sample_code')
        
        if not sample_code:
            return jsonify({'success': False, 'message': '请输入样本条码'})
        
        sample_obj = Sample.query.filter_by(sample_code=sample_code).first()
        
        if not sample_obj:
            return jsonify({'success': False, 'message': '样本不存在'})
        
        if sample_obj.status != Sample.STATUS_SAMPLED:
            return jsonify({'success': False, 'message': f'样本状态为{sample_obj.status}，无法入库'})
        
        sample_obj.status = Sample.STATUS_STORED
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'样本 {sample_code} 入库成功',
            'sample_info': {
                'code': sample_obj.sample_code,
                'patient_name': sample_obj.patient.name if sample_obj.patient else '未知',
                'sampling_time': sample_obj.sampling_time.strftime('%Y-%m-%d %H:%M:%S') if sample_obj.sampling_time else '-'
            }
        })
    
    return render_template('sample/scan_storage.html')

@sample.route('/sample/storage/history')
@login_required
def storage_history():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    
    query = Sample.query.filter(Sample.status == Sample.STATUS_STORED)
    
    if search:
        query = query.join(Patient).filter(
            Sample.sample_code.contains(search) | 
            Patient.name.contains(search) | 
            Patient.id_card.contains(search)
        )
    
    pagination = query.order_by(Sample.updated_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    samples = pagination.items
    
    return render_template('sample/storage_history.html', samples=samples, pagination=pagination, search=search)
