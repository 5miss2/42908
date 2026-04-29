from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录以访问此页面'
    
    from app.routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint)
    
    from app.routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from app.routes.registration import registration as registration_blueprint
    app.register_blueprint(registration_blueprint)
    
    from app.routes.sampling import sampling as sampling_blueprint
    app.register_blueprint(sampling_blueprint)
    
    from app.routes.sample import sample as sample_blueprint
    app.register_blueprint(sample_blueprint)
    
    from app.routes.result import result as result_blueprint
    app.register_blueprint(result_blueprint)
    
    from app.routes.report import report as report_blueprint
    app.register_blueprint(report_blueprint)
    
    from app.routes.upload import upload as upload_blueprint
    app.register_blueprint(upload_blueprint)
    
    return app

from app import models
