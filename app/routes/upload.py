from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app, session, send_file, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Patient, Sample, TestResult
from datetime import datetime
import os
import uuid
import pandas as pd
from werkzeug.utils import secure_filename
import io

upload = Blueprint('upload', __name__)

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}
MAX_PREVIEW_ROWS = 100

RESULT_MAPPING = {
    '阳性': 'positive',
    '阴性': 'negative',
    '待复核': 'inconclusive',
    'positive': 'positive',
    'negative': 'negative',
    'inconclusive': 'inconclusive'
}

PATIENT_TEMPLATE_HEADERS = ['姓名', '身份证号', '电话', '性别', '年龄', '地址']
RESULT_TEMPLATE_HEADERS = ['样本条码', '检测结果', '实验室', '备注']

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_upload_dir():
    upload_dir = current_app.config['UPLOAD_FOLDER']
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir)
    return upload_dir

def generate_temp_filename(original_filename):
    ext = os.path.splitext(original_filename)[1]
    return f"{uuid.uuid4().hex}{ext}"

def read_excel_file(filepath):
    try:
        if filepath.endswith('.csv'):
            df = pd.read_csv(filepath, dtype=str)
        else:
            df = pd.read_excel(filepath, dtype=str)
        return df, None
    except Exception as e:
        return None, str(e)

def validate_patient_data(row):
    errors = []
    warnings = []
    
    name = str(row.get('姓名', '')).strip()
    id_card = str(row.get('身份证号', '')).strip()
    phone = str(row.get('电话', '')).strip() if pd.notna(row.get('电话')) else ''
    gender = str(row.get('性别', '')).strip() if pd.notna(row.get('性别')) else ''
    age_str = str(row.get('年龄', '')).strip() if pd.notna(row.get('年龄')) else ''
    address = str(row.get('地址', '')).strip() if pd.notna(row.get('地址')) else ''
    
    if not name:
        errors.append('姓名不能为空')
    if not id_card:
        errors.append('身份证号不能为空')
    elif len(id_card) not in [15, 18]:
        errors.append('身份证号格式不正确')
    
    if phone and len(phone) not in [11, 12]:
        warnings.append('电话号码格式可能不正确')
    
    age = None
    if age_str:
        try:
            age = int(float(age_str))
            if age < 0 or age > 150:
                warnings.append('年龄值可能不正确')
        except:
            warnings.append('年龄格式不正确')
    
    if gender and gender not in ['男', '女']:
        warnings.append('性别值可能不正确')
    
    return {
        'name': name,
        'id_card': id_card,
        'phone': phone,
        'gender': gender,
        'age': age,
        'address': address
    }, errors, warnings

def validate_result_data(row):
    errors = []
    warnings = []
    
    sample_code = str(row.get('样本条码', '')).strip()
    result = str(row.get('检测结果', '')).strip()
    laboratory = str(row.get('实验室', '')).strip() if pd.notna(row.get('实验室')) else ''
    remark = str(row.get('备注', '')).strip() if pd.notna(row.get('备注')) else ''
    
    if not sample_code:
        errors.append('样本条码不能为空')
    if not result:
        errors.append('检测结果不能为空')
    
    normalized_result = None
    if result:
        normalized_result = RESULT_MAPPING.get(result.lower() if isinstance(result, str) else result)
        if not normalized_result:
            errors.append(f'检测结果 "{result}" 不正确，应为：阳性/阴性/待复核 或 positive/negative/inconclusive')
    
    return {
        'sample_code': sample_code,
        'result': normalized_result,
        'laboratory': laboratory,
        'remark': remark
    }, errors, warnings

def clean_temp_files():
    upload_dir = get_upload_dir()
    now = datetime.now()
    for filename in os.listdir(upload_dir):
        filepath = os.path.join(upload_dir, filename)
        if os.path.isfile(filepath):
            file_age = now - datetime.fromtimestamp(os.path.getmtime(filepath))
            if file_age.total_seconds() > 3600:
                try:
                    os.remove(filepath)
                except:
                    pass

@upload.route('/upload/patients', methods=['GET', 'POST'])
@login_required
def upload_patients():
    clean_temp_files()
    
    if request.method == 'POST':
        action = request.form.get('action', 'preview')
        
        if action == 'preview':
            if 'file' not in request.files:
                flash('没有选择文件', 'danger')
                return redirect(request.url)
            
            file = request.files['file']
            
            if file.filename == '':
                flash('没有选择文件', 'danger')
                return redirect(request.url)
            
            if not allowed_file(file.filename):
                flash('不支持的文件格式', 'danger')
                return redirect(request.url)
            
            upload_dir = get_upload_dir()
            temp_filename = generate_temp_filename(file.filename)
            filepath = os.path.join(upload_dir, temp_filename)
            file.save(filepath)
            
            df, error = read_excel_file(filepath)
            if error:
                os.remove(filepath)
                flash(f'文件读取失败: {error}', 'danger')
                return redirect(request.url)
            
            preview_data = []
            validation_errors = []
            total_errors = 0
            total_warnings = 0
            
            for index, row in df.iterrows():
                row_num = index + 2
                data, errors, warnings = validate_patient_data(row)
                
                if errors:
                    total_errors += len(errors)
                    validation_errors.append({
                        'row': row_num,
                        'type': 'error',
                        'messages': errors
                    })
                
                if warnings:
                    total_warnings += len(warnings)
                    validation_errors.append({
                        'row': row_num,
                        'type': 'warning',
                        'messages': warnings
                    })
                
                preview_data.append({
                    'row': row_num,
                    'data': data,
                    'has_error': len(errors) > 0,
                    'has_warning': len(warnings) > 0
                })
            
            session['patient_upload_file'] = temp_filename
            session['patient_preview_data'] = preview_data[:MAX_PREVIEW_ROWS]
            session['patient_total_rows'] = len(df)
            session['patient_validation_errors'] = validation_errors
            
            return render_template('upload/patients.html', 
                                   preview_data=preview_data[:MAX_PREVIEW_ROWS],
                                   total_rows=len(df),
                                   validation_errors=validation_errors,
                                   total_errors=total_errors,
                                   total_warnings=total_warnings,
                                   show_preview=True)
        
        elif action == 'confirm':
            temp_filename = session.get('patient_upload_file')
            if not temp_filename:
                flash('会话已过期，请重新上传', 'danger')
                return redirect(request.url)
            
            upload_dir = get_upload_dir()
            filepath = os.path.join(upload_dir, temp_filename)
            
            if not os.path.exists(filepath):
                flash('文件已过期，请重新上传', 'danger')
                session.pop('patient_upload_file', None)
                session.pop('patient_preview_data', None)
                return redirect(request.url)
            
            df, error = read_excel_file(filepath)
            if error:
                flash(f'文件读取失败: {error}', 'danger')
                return redirect(request.url)
            
            success_count = 0
            update_count = 0
            fail_count = 0
            fail_details = []
            
            try:
                for index, row in df.iterrows():
                    row_num = index + 2
                    try:
                        data, errors, _ = validate_patient_data(row)
                        
                        if errors:
                            fail_count += 1
                            fail_details.append(f'行{row_num}: {"; ".join(errors)}')
                            continue
                        
                        existing_patient = Patient.query.filter_by(id_card=data['id_card']).first()
                        
                        if existing_patient:
                            existing_patient.name = data['name']
                            existing_patient.phone = data['phone']
                            existing_patient.gender = data['gender']
                            existing_patient.age = data['age']
                            existing_patient.address = data['address']
                            update_count += 1
                        else:
                            patient = Patient(
                                name=data['name'],
                                id_card=data['id_card'],
                                phone=data['phone'],
                                gender=data['gender'],
                                age=data['age'],
                                address=data['address']
                            )
                            db.session.add(patient)
                            success_count += 1
                        
                        if (index + 1) % 100 == 0:
                            db.session.commit()
                    
                    except Exception as e:
                        fail_count += 1
                        fail_details.append(f'行{row_num}: {str(e)}')
                        continue
                
                db.session.commit()
                
                flash(f'导入完成：新增 {success_count} 人，更新 {update_count} 人，失败 {fail_count} 人', 
                      'success' if fail_count == 0 else 'warning')
                
                if fail_details:
                    flash(f'失败详情: {"; ".join(fail_details[:10])}', 'danger')
            
            except Exception as e:
                db.session.rollback()
                flash(f'导入失败: {str(e)}', 'danger')
            
            finally:
                try:
                    if os.path.exists(filepath):
                        os.remove(filepath)
                except:
                    pass
                
                session.pop('patient_upload_file', None)
                session.pop('patient_preview_data', None)
                session.pop('patient_total_rows', None)
                session.pop('patient_validation_errors', None)
            
            return redirect(url_for('registration.patient_list'))
    
    return render_template('upload/patients.html', show_preview=False)

@upload.route('/upload/results', methods=['GET', 'POST'])
@login_required
def upload_results():
    clean_temp_files()
    
    if request.method == 'POST':
        action = request.form.get('action', 'preview')
        
        if action == 'preview':
            if 'file' not in request.files:
                flash('没有选择文件', 'danger')
                return redirect(request.url)
            
            file = request.files['file']
            
            if file.filename == '':
                flash('没有选择文件', 'danger')
                return redirect(request.url)
            
            if not allowed_file(file.filename):
                flash('不支持的文件格式', 'danger')
                return redirect(request.url)
            
            upload_dir = get_upload_dir()
            temp_filename = generate_temp_filename(file.filename)
            filepath = os.path.join(upload_dir, temp_filename)
            file.save(filepath)
            
            df, error = read_excel_file(filepath)
            if error:
                os.remove(filepath)
                flash(f'文件读取失败: {error}', 'danger')
                return redirect(request.url)
            
            preview_data = []
            validation_errors = []
            total_errors = 0
            total_warnings = 0
            
            for index, row in df.iterrows():
                row_num = index + 2
                data, errors, warnings = validate_result_data(row)
                
                sample = None
                sample_status = None
                if data['sample_code']:
                    sample = Sample.query.filter_by(sample_code=data['sample_code']).first()
                    if sample:
                        sample_status = sample.status
                
                if errors:
                    total_errors += len(errors)
                    validation_errors.append({
                        'row': row_num,
                        'type': 'error',
                        'messages': errors
                    })
                
                if warnings:
                    total_warnings += len(warnings)
                    validation_errors.append({
                        'row': row_num,
                        'type': 'warning',
                        'messages': warnings
                    })
                
                preview_data.append({
                    'row': row_num,
                    'data': {
                        'sample_code': data['sample_code'],
                        'result': data['result'],
                        'result_display': row.get('检测结果', ''),
                        'laboratory': data['laboratory'],
                        'remark': data['remark']
                    },
                    'sample_status': sample_status,
                    'sample_exists': sample is not None,
                    'has_error': len(errors) > 0,
                    'has_warning': len(warnings) > 0
                })
            
            session['result_upload_file'] = temp_filename
            session['result_preview_data'] = preview_data[:MAX_PREVIEW_ROWS]
            session['result_total_rows'] = len(df)
            session['result_validation_errors'] = validation_errors
            
            return render_template('upload/results.html',
                                   preview_data=preview_data[:MAX_PREVIEW_ROWS],
                                   total_rows=len(df),
                                   validation_errors=validation_errors,
                                   total_errors=total_errors,
                                   total_warnings=total_warnings,
                                   show_preview=True)
        
        elif action == 'confirm':
            temp_filename = session.get('result_upload_file')
            if not temp_filename:
                flash('会话已过期，请重新上传', 'danger')
                return redirect(request.url)
            
            upload_dir = get_upload_dir()
            filepath = os.path.join(upload_dir, temp_filename)
            
            if not os.path.exists(filepath):
                flash('文件已过期，请重新上传', 'danger')
                session.pop('result_upload_file', None)
                session.pop('result_preview_data', None)
                return redirect(request.url)
            
            df, error = read_excel_file(filepath)
            if error:
                flash(f'文件读取失败: {error}', 'danger')
                return redirect(request.url)
            
            success_count = 0
            fail_count = 0
            fail_details = []
            
            try:
                for index, row in df.iterrows():
                    row_num = index + 2
                    try:
                        data, errors, _ = validate_result_data(row)
                        
                        if errors:
                            fail_count += 1
                            fail_details.append(f'行{row_num}: {"; ".join(errors)}')
                            continue
                        
                        sample = Sample.query.filter_by(sample_code=data['sample_code']).first()
                        
                        if not sample:
                            fail_count += 1
                            fail_details.append(f'行{row_num}: 样本 {data["sample_code"]} 不存在')
                            continue
                        
                        if sample.status == Sample.STATUS_TESTED:
                            fail_count += 1
                            fail_details.append(f'行{row_num}: 样本 {data["sample_code"]} 已录入结果')
                            continue
                        
                        test_result = TestResult(
                            sample_id=sample.id,
                            result=data['result'],
                            test_time=datetime.utcnow(),
                            tester_id=current_user.id,
                            laboratory=data['laboratory'],
                            remark=data['remark']
                        )
                        
                        sample.status = Sample.STATUS_TESTED
                        db.session.add(test_result)
                        success_count += 1
                        
                        if (index + 1) % 100 == 0:
                            db.session.commit()
                    
                    except Exception as e:
                        fail_count += 1
                        fail_details.append(f'行{row_num}: {str(e)}')
                        continue
                
                db.session.commit()
                
                flash(f'导入完成：成功 {success_count} 条，失败 {fail_count} 条',
                      'success' if fail_count == 0 else 'warning')
                
                if fail_details:
                    flash(f'失败详情: {"; ".join(fail_details[:10])}', 'danger')
            
            except Exception as e:
                db.session.rollback()
                flash(f'导入失败: {str(e)}', 'danger')
            
            finally:
                try:
                    if os.path.exists(filepath):
                        os.remove(filepath)
                except:
                    pass
                
                session.pop('result_upload_file', None)
                session.pop('result_preview_data', None)
                session.pop('result_total_rows', None)
                session.pop('result_validation_errors', None)
            
            return redirect(url_for('result.result_query'))
    
    return render_template('upload/results.html', show_preview=False)

@upload.route('/upload/template/patients')
@login_required
def download_patient_template():
    output = io.BytesIO()
    
    df = pd.DataFrame(columns=PATIENT_TEMPLATE_HEADERS)
    
    example_data = [
        ['张三', '110101199001011234', '13800138000', '男', 30, '北京市朝阳区'],
        ['李四', '110101199002022345', '13900139000', '女', 25, '北京市海淀区']
    ]
    
    for row in example_data:
        df.loc[len(df)] = row
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='人员信息')
    
    output.seek(0)
    
    return send_file(
        output,
        download_name='人员信息导入模板.xlsx',
        as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@upload.route('/upload/template/results')
@login_required
def download_result_template():
    output = io.BytesIO()
    
    df = pd.DataFrame(columns=RESULT_TEMPLATE_HEADERS)
    
    example_data = [
        ['NC202401010001', '阴性', '实验室A', ''],
        ['NC202401010002', '阳性', '实验室A', '需复核'],
        ['NC202401010003', '待复核', '实验室B', '']
    ]
    
    for row in example_data:
        df.loc[len(df)] = row
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='检测结果')
    
    output.seek(0)
    
    return send_file(
        output,
        download_name='检测结果导入模板.xlsx',
        as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@upload.route('/upload/cancel/patients')
@login_required
def cancel_patient_upload():
    temp_filename = session.get('patient_upload_file')
    if temp_filename:
        upload_dir = get_upload_dir()
        filepath = os.path.join(upload_dir, temp_filename)
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except:
            pass
    
    session.pop('patient_upload_file', None)
    session.pop('patient_preview_data', None)
    session.pop('patient_total_rows', None)
    session.pop('patient_validation_errors', None)
    
    flash('已取消上传', 'info')
    return redirect(url_for('upload.upload_patients'))

@upload.route('/upload/cancel/results')
@login_required
def cancel_result_upload():
    temp_filename = session.get('result_upload_file')
    if temp_filename:
        upload_dir = get_upload_dir()
        filepath = os.path.join(upload_dir, temp_filename)
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except:
            pass
    
    session.pop('result_upload_file', None)
    session.pop('result_preview_data', None)
    session.pop('result_total_rows', None)
    session.pop('result_validation_errors', None)
    
    flash('已取消上传', 'info')
    return redirect(url_for('upload.upload_results'))
