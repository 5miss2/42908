from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app import db
from app.models import Sample, Patient, TestResult
from datetime import datetime

result = Blueprint('result', __name__)

@result.route('/result/input', methods=['GET', 'POST'])
@login_required
def result_input():
    if request.method == 'POST':
        sample_code = request.form.get('sample_code')
        test_result = request.form.get('result')
        laboratory = request.form.get('laboratory')
        remark = request.form.get('remark')
        
        sample = Sample.query.filter_by(sample_code=sample_code).first()
        
        if not sample:
            flash('样本条码不存在', 'danger')
            return redirect(url_for('result.result_input'))
        
        if sample.status == Sample.STATUS_TESTED:
            flash('该样本已录入检测结果', 'warning')
            return redirect(url_for('result.result_detail', sample_id=sample.id))
        
        if sample.status not in [Sample.STATUS_SAMPLED, Sample.STATUS_STORED]:
            flash(f'样本状态为 {sample.status}，无法录入结果', 'danger')
            return redirect(url_for('result.result_input'))
        
        test_result_obj = TestResult(
            sample_id=sample.id,
            result=test_result,
            test_time=datetime.utcnow(),
            tester_id=current_user.id,
            laboratory=laboratory,
            remark=remark
        )
        
        sample.status = Sample.STATUS_TESTED
        
        db.session.add(test_result_obj)
        db.session.commit()
        
        flash('检测结果录入成功', 'success')
        return redirect(url_for('result.result_detail', sample_id=sample.id))
    
    return render_template('result/input.html')

@result.route('/result/batch_input', methods=['GET', 'POST'])
@login_required
def batch_result_input():
    if request.method == 'POST':
        results_data = request.form.get('results_data', '').strip().split('\n')
        results_data = [line.strip() for line in results_data if line.strip()]
        
        success_count = 0
        fail_count = 0
        fail_messages = []
        
        for line in results_data:
            parts = line.split(',')
            if len(parts) < 2:
                fail_count += 1
                fail_messages.append(f'格式错误: {line}')
                continue
            
            sample_code = parts[0].strip()
            test_result = parts[1].strip()
            laboratory = parts[2].strip() if len(parts) > 2 else ''
            remark = parts[3].strip() if len(parts) > 3 else ''
            
            sample = Sample.query.filter_by(sample_code=sample_code).first()
            
            if not sample:
                fail_count += 1
                fail_messages.append(f'{sample_code}: 样本不存在')
                continue
            
            if sample.status == Sample.STATUS_TESTED:
                fail_count += 1
                fail_messages.append(f'{sample_code}: 已录入结果')
                continue
            
            test_result_obj = TestResult(
                sample_id=sample.id,
                result=test_result,
                test_time=datetime.utcnow(),
                tester_id=current_user.id,
                laboratory=laboratory,
                remark=remark
            )
            
            sample.status = Sample.STATUS_TESTED
            db.session.add(test_result_obj)
            success_count += 1
        
        db.session.commit()
        
        if success_count > 0:
            flash(f'成功录入 {success_count} 个结果', 'success')
        if fail_count > 0:
            flash(f'录入失败 {fail_count} 个: {"; ".join(fail_messages[:5])}', 'danger')
        
        return redirect(url_for('result.batch_result_input'))
    
    return render_template('result/batch_input.html')

@result.route('/result/<int:sample_id>')
@login_required
def result_detail(sample_id):
    sample = Sample.query.get_or_404(sample_id)
    test_result = TestResult.query.filter_by(sample_id=sample.id).first()
    
    return render_template('result/detail.html', sample=sample, test_result=test_result)

def safe_parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, '%Y-%m-%d')
    except (ValueError, TypeError):
        return None

def mask_id_card(id_card):
    if not id_card or len(id_card) < 8:
        return id_card
    return id_card[:4] + '*' * (len(id_card) - 8) + id_card[-4:]

@result.route('/result/query', methods=['GET', 'POST'])
@login_required
def result_query():
    results = []
    search_params = {}
    
    if request.method == 'POST':
        search_type = request.form.get('search_type')
        search_value = request.form.get('search_value')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        
        search_params = {
            'search_type': search_type,
            'search_value': search_value,
            'start_date': start_date,
            'end_date': end_date
        }
        
        query = TestResult.query.join(Sample).join(Patient)
        
        if search_value:
            if search_type == 'sample_code':
                query = query.filter(Sample.sample_code.contains(search_value))
            elif search_type == 'name':
                query = query.filter(Patient.name.contains(search_value))
            elif search_type == 'id_card':
                query = query.filter(Patient.id_card.contains(search_value))
        
        start_datetime = safe_parse_date(start_date)
        end_datetime = safe_parse_date(end_date)
        
        if start_datetime:
            query = query.filter(TestResult.test_time >= start_datetime)
        if end_datetime:
            query = query.filter(TestResult.test_time <= end_datetime)
        
        results = query.order_by(TestResult.test_time.desc()).all()
    
    return render_template('result/query.html', results=results, search_params=search_params)

@result.route('/result/public_query', methods=['GET', 'POST'])
def public_result_query():
    result = None
    error = None
    
    if request.method == 'POST':
        id_card = request.form.get('id_card')
        sample_code = request.form.get('sample_code')
        
        query = TestResult.query.join(Sample).join(Patient)
        
        if id_card:
            query = query.filter(Patient.id_card == id_card)
        if sample_code:
            query = query.filter(Sample.sample_code == sample_code)
        
        if not id_card and not sample_code:
            error = '请输入身份证号或样本条码'
        else:
            result = query.order_by(TestResult.test_time.desc()).first()
            if not result:
                error = '未找到检测结果'
    
    return render_template('result/public_query.html', result=result, error=error)
