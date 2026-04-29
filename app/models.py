from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    users = db.relationship('User', backref='role', lazy='dynamic')

    def __repr__(self):
        return f'<Role {self.name}>'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(256))
    name = db.Column(db.String(64))
    phone = db.Column(db.String(20))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return self.role and self.role.name == role_name
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class Patient(db.Model):
    __tablename__ = 'patients'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)
    id_card = db.Column(db.String(18), unique=True, index=True, nullable=False)
    phone = db.Column(db.String(20))
    gender = db.Column(db.String(10))
    age = db.Column(db.Integer)
    address = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    samples = db.relationship('Sample', backref='patient', lazy='dynamic')
    
    def __repr__(self):
        return f'<Patient {self.name}>'

class Sample(db.Model):
    __tablename__ = 'samples'
    id = db.Column(db.Integer, primary_key=True)
    sample_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'))
    sampling_time = db.Column(db.DateTime)
    sampling_location = db.Column(db.String(128))
    sampler_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    status = db.Column(db.String(20), default='registered')  # registered, sampled, stored, tested
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    test_result = db.relationship('TestResult', backref='sample', uselist=False)
    
    STATUS_REGISTERED = 'registered'
    STATUS_SAMPLED = 'sampled'
    STATUS_STORED = 'stored'
    STATUS_TESTED = 'tested'
    
    def __repr__(self):
        return f'<Sample {self.sample_code}>'

class TestResult(db.Model):
    __tablename__ = 'test_results'
    id = db.Column(db.Integer, primary_key=True)
    sample_id = db.Column(db.Integer, db.ForeignKey('samples.id'))
    result = db.Column(db.String(20), nullable=False)  # positive, negative, inconclusive
    test_time = db.Column(db.DateTime, default=datetime.utcnow)
    tester_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    laboratory = db.Column(db.String(128))
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    RESULT_POSITIVE = 'positive'
    RESULT_NEGATIVE = 'negative'
    RESULT_INCONCLUSIVE = 'inconclusive'
    
    def __repr__(self):
        return f'<TestResult {self.result}>'
