from flask import Blueprint, render_template
from flask_login import login_required, current_user
from app.models import Patient, Sample, TestResult
from datetime import datetime, timedelta
from app import db

main = Blueprint('main', __name__)

@main.route('/')
@login_required
def index():
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    today_patients = Patient.query.filter(
        Patient.created_at >= today_start,
        Patient.created_at <= today_end
    ).count()
    
    today_samples = Sample.query.filter(
        Sample.created_at >= today_start,
        Sample.created_at <= today_end
    ).count()
    
    today_results = TestResult.query.filter(
        TestResult.test_time >= today_start,
        TestResult.test_time <= today_end
    ).count()
    
    positive_results = TestResult.query.filter(
        TestResult.test_time >= today_start,
        TestResult.test_time <= today_end,
        TestResult.result == TestResult.RESULT_POSITIVE
    ).count()
    
    pending_samples = Sample.query.filter(
        Sample.status != Sample.STATUS_TESTED
    ).count()
    
    total_patients = Patient.query.count()
    total_samples = Sample.query.count()
    total_results = TestResult.query.count()
    
    negative_count = TestResult.query.filter_by(result=TestResult.RESULT_NEGATIVE).count()
    positive_count = TestResult.query.filter_by(result=TestResult.RESULT_POSITIVE).count()
    inconclusive_count = TestResult.query.filter_by(result=TestResult.RESULT_INCONCLUSIVE).count()
    
    stats = {
        'today_patients': today_patients,
        'today_samples': today_samples,
        'today_results': today_results,
        'positive_results': positive_results,
        'pending_samples': pending_samples,
        'total': {
            'patients': total_patients,
            'samples': total_samples,
            'results': total_results
        },
        'results': {
            'negative': negative_count,
            'positive': positive_count,
            'inconclusive': inconclusive_count
        }
    }
    
    return render_template('main/index.html', stats=stats)
