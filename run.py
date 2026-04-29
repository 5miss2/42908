from app import create_app, db
from app.models import User, Role, Patient, Sample, TestResult

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db, 
        'User': User, 
        'Role': Role, 
        'Patient': Patient, 
        'Sample': Sample, 
        'TestResult': TestResult
    }

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # 创建默认角色
        from app.models import Role
        if not Role.query.filter_by(name='admin').first():
            admin_role = Role(name='admin', description='系统管理员')
            db.session.add(admin_role)
        
        if not Role.query.filter_by(name='registrar').first():
            registrar_role = Role(name='registrar', description='登记人员')
            db.session.add(registrar_role)
        
        if not Role.query.filter_by(name='sampler').first():
            sampler_role = Role(name='sampler', description='采样人员')
            db.session.add(sampler_role)
        
        if not Role.query.filter_by(name='laboratory').first():
            lab_role = Role(name='laboratory', description='实验室人员')
            db.session.add(lab_role)
        
        if not Role.query.filter_by(name='viewer').first():
            viewer_role = Role(name='viewer', description='查询人员')
            db.session.add(viewer_role)
        
        # 创建默认管理员账户
        if not User.query.filter_by(username='admin').first():
            admin_user = User(
                username='admin',
                email='admin@example.com',
                name='系统管理员',
                role_id=1  # 管理员角色
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
        
        db.session.commit()
        print('数据库初始化完成！')
        print('默认管理员账户: admin / admin123')
    
    app.run(debug=True, host='0.0.0.0', port=5000)
