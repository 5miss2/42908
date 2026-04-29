from flask import Blueprint, render_template, request
from flask_login import login_required
from app.models import Patient, Sample, TestResult
from app import db
from datetime import datetime, timedelta
from sqlalchemy import func

report = Blueprint('report', __name__)

def safe_parse_date(date_str, default=None):
    if not date_str:
        return default
    try:
        return datetime.strptime(date_str, '%Y-%m-%d')
    except (ValueError, TypeError):
        return default

@report.route('/report/dashboard')
@login_required
def dashboard():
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
    
    total_patients = Patient.query.count()
    total_samples = Sample.query.count()
    total_results = TestResult.query.count()
    
    positive_count = TestResult.query.filter_by(result=TestResult.RESULT_POSITIVE).count()
    negative_count = TestResult.query.filter_by(result=TestResult.RESULT_NEGATIVE).count()
    inconclusive_count = TestResult.query.filter_by(result=TestResult.RESULT_INCONCLUSIVE).count()
    
    status_stats = db.session.query(
        Sample.status,
        func.count(Sample.id).label('count')
    ).group_by(Sample.status).all()
    
    status_counts = {
        'registered': 0,
        'sampled': 0,
        'stored': 0,
        'tested': 0
    }
    for status, count in status_stats:
        status_counts[status] = count
    
    last_7_days = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_start = datetime.combine(day, datetime.min.time())
        day_end = datetime.combine(day, datetime.max.time())
        
        day_patients = Patient.query.filter(
            Patient.created_at >= day_start,
            Patient.created_at <= day_end
        ).count()
        
        day_samples = Sample.query.filter(
            Sample.created_at >= day_start,
            Sample.created_at <= day_end
        ).count()
        
        day_results = TestResult.query.filter(
            TestResult.test_time >= day_start,
            TestResult.test_time <= day_end
        ).count()
        
        last_7_days.append({
            'date': day.strftime('%Y-%m-%d'),
            'patients': day_patients,
            'samples': day_samples,
            'results': day_results
        })
    
    stats = {
        'today': {
            'patients': today_patients,
            'samples': today_samples,
            'results': today_results
        },
        'total': {
            'patients': total_patients,
            'samples': total_samples,
            'results': total_results
        },
        'results': {
            'positive': positive_count,
            'negative': negative_count,
            'inconclusive': inconclusive_count
        },
        'status': status_counts,
        'last_7_days': last_7_days
    }
    
    return render_template('report/dashboard.html', stats=stats)

@report.route('/report/daily')
@login_required
def daily_report():
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    today = datetime.utcnow().date()
    
    if not start_date:
        start_date = (today - timedelta(days=7)).strftime('%Y-%m-%d')
    if not end_date:
        end_date = today.strftime('%Y-%m-%d')
    
    start_datetime = safe_parse_date(start_date, datetime.combine(today - timedelta(days=7), datetime.min.time()))
    end_datetime = safe_parse_date(end_date, datetime.combine(today, datetime.max.time())) + timedelta(days=1)
    
    daily_stats = []
    current_date = start_datetime.date()
    
    while current_date < end_datetime.date():
        day_start = datetime.combine(current_date, datetime.min.time())
        day_end = datetime.combine(current_date, datetime.max.time())
        
        patients = Patient.query.filter(
            Patient.created_at >= day_start,
            Patient.created_at <= day_end
        ).count()
        
        samples = Sample.query.filter(
            Sample.created_at >= day_start,
            Sample.created_at <= day_end
        ).count()
        
        sampled = Sample.query.filter(
            Sample.sampling_time >= day_start,
            Sample.sampling_time <= day_end
        ).count()
        
        results = TestResult.query.filter(
            TestResult.test_time >= day_start,
            TestResult.test_time <= day_end
        ).count()
        
        positive = TestResult.query.filter(
            TestResult.test_time >= day_start,
            TestResult.test_time <= day_end,
            TestResult.result == TestResult.RESULT_POSITIVE
        ).count()
        
        daily_stats.append({
            'date': current_date.strftime('%Y-%m-%d'),
            'patients': patients,
            'samples': samples,
            'sampled': sampled,
            'results': results,
            'positive': positive
        })
        
        current_date += timedelta(days=1)
    
    return render_template('report/daily.html', daily_stats=daily_stats, start_date=start_date, end_date=end_date)

@report.route('/report/summary')
@login_required
def summary_report():
    total_patients = Patient.query.count()
    total_samples = Sample.query.count()
    total_results = TestResult.query.count()
    
    positive_count = TestResult.query.filter_by(result=TestResult.RESULT_POSITIVE).count()
    negative_count = TestResult.query.filter_by(result=TestResult.RESULT_NEGATIVE).count()
    inconclusive_count = TestResult.query.filter_by(result=TestResult.RESULT_INCONCLUSIVE).count()
    
    pending_samples = Sample.query.filter(
        Sample.status != Sample.STATUS_TESTED
    ).count()
    
    status_stats = db.session.query(
        Sample.status,
        func.count(Sample.id).label('count')
    ).group_by(Sample.status).all()
    
    status_counts = {
        'registered': 0,
        'sampled': 0,
        'stored': 0,
        'tested': 0
    }
    for status, count in status_stats:
        status_counts[status] = count
    
    summary = {
        'total_patients': total_patients,
        'total_samples': total_samples,
        'total_results': total_results,
        'positive_count': positive_count,
        'negative_count': negative_count,
        'inconclusive_count': inconclusive_count,
        'pending_samples': pending_samples,
        'status_counts': status_counts,
        'positive_rate': round((positive_count / total_results * 100), 2) if total_results > 0 else 0
    }
    
    return render_template('report/summary.html', summary=summary)
