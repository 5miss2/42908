from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Patient, Sample, TestResult
from datetime import datetime
import os
import pandas as pd
from werkzeug.utils import secure_filename

upload = Blueprint('upload', __name__)

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@upload.route('/upload/patients', methods=['GET', 'POST'])
@login_required
def upload_patients():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('没有选择文件', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('没有选择文件', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            upload_dir = current_app.config['UPLOAD_FOLDER']
            if not os.path.exists(upload_dir):
                os.makedirs(upload_dir)
            filepath = os.path.join(upload_dir, filename)
            file.save(filepath)
            
            try:
                if filename.endswith('.csv'):
                    df = pd.read_csv(filepath)
                else:
                    df = pd.read_excel(filepath)
                
                success_count = 0
                update_count = 0
                fail_count = 0
                
                for index, row in df.iterrows():
                    try:
                        name = str(row.get('姓名', ''))
                        id_card = str(row.get('身份证号', ''))
                        phone = str(row.get('电话', '')) if pd.notna(row.get('电话')) else ''
                        gender = str(row.get('性别', '')) if pd.notna(row.get('性别')) else ''
                        age = int(row.get('年龄')) if pd.notna(row.get('年龄')) else None
                        address = str(row.get('地址', '')) if pd.notna(row.get('地址')) else ''
                        
                        if not name or not id_card:
                            fail_count += 1
                            continue
                        
                        existing_patient = Patient.query.filter_by(id_card=id_card).first()
                        
                        if existing_patient:
                            existing_patient.name = name
                            existing_patient.phone = phone
                            existing_patient.gender = gender
                            existing_patient.age = age
                            existing_patient.address = address
                            update_count += 1
                        else:
                            patient = Patient(
                                name=name,
                                id_card=id_card,
                                phone=phone,
                                gender=gender,
                                age=age,
                                address=address
                            )
                            db.session.add(patient)
                            success_count += 1
                        
                        db.session.commit()
                    except Exception as e:
                        fail_count += 1
                        continue
                
                flash(f'导入完成：新增 {success_count} 人，更新 {update_count} 人，失败 {fail_count} 人', 'success')
                
            except Exception as e:
                flash(f'文件处理失败: {str(e)}', 'danger')
            
            return redirect(url_for('upload.upload_patients'))
        
        flash('不支持的文件格式', 'danger')
        return redirect(request.url)
    
    return render_template('upload/patients.html')

@upload.route('/upload/results', methods=['GET', 'POST'])
@login_required
def upload_results():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('没有选择文件', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('没有选择文件', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            upload_dir = current_app.config['UPLOAD_FOLDER']
            if not os.path.exists(upload_dir):
                os.makedirs(upload_dir)
            filepath = os.path.join(upload_dir, filename)
            file.save(filepath)
            
            try:
                if filename.endswith('.csv'):
                    df = pd.read_csv(filepath)
                else:
                    df = pd.read_excel(filepath)
                
                success_count = 0
                fail_count = 0
                fail_messages = []
                
                for index, row in df.iterrows():
                    try:
                        sample_code = str(row.get('样本条码', ''))
                        result = str(row.get('检测结果', ''))
                        laboratory = str(row.get('实验室', '')) if pd.notna(row.get('实验室')) else ''
                        remark = str(row.get('备注', '')) if pd.notna(row.get('备注')) else ''
                        
                        if not sample_code or not result:
                            fail_count += 1
                            fail_messages.append(f'行{index+2}: 缺少必要信息')
                            continue
                        
                        sample = Sample.query.filter_by(sample_code=sample_code).first()
                        
                        if not sample:
                            fail_count += 1
                            fail_messages.append(f'{sample_code}: 样本不存在')
                            continue
                        
                        if sample.status == Sample.STATUS_TESTED:
                            fail_count += 1
                            fail_messages.append(f'{sample_code}: 已录入结果')
                            continue
                        
                        test_result = TestResult(
                            sample_id=sample.id,
                            result=result,
                            test_time=datetime.utcnow(),
                            tester_id=current_user.id,
                            laboratory=laboratory,
                            remark=remark
                        )
                        
                        sample.status = Sample.STATUS_TESTED
                        db.session.add(test_result)
                        success_count += 1
                        
                        db.session.commit()
                    except Exception as e:
                        fail_count += 1
                        fail_messages.append(f'行{index+2}: {str(e)}')
                        continue
                
                flash(f'导入完成：成功 {success_count} 条，失败 {fail_count} 条', 'success')
                if fail_messages:
                    flash(f'失败详情: {"; ".join(fail_messages[:5])}', 'warning')
                
            except Exception as e:
                flash(f'文件处理失败: {str(e)}', 'danger')
            
            return redirect(url_for('upload.upload_results'))
        
        flash('不支持的文件格式', 'danger')
        return redirect(request.url)
    
    return render_template('upload/results.html')
