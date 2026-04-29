from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models import User, Role

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('账户已被禁用，请联系管理员', 'danger')
                return redirect(url_for('auth.login'))
            
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('main.index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('auth/login.html')

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已成功注销', 'success')
    return redirect(url_for('auth.login'))

@auth.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if not current_user.has_role('admin'):
        flash('只有管理员可以创建新用户', 'danger')
        return redirect(url_for('main.index'))
    
    roles = Role.query.all()
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        name = request.form.get('name')
        phone = request.form.get('phone')
        role_id = request.form.get('role_id')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('auth.register'))
        
        if email and User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(url_for('auth.register'))
        
        user = User(
            username=username,
            email=email,
            name=name,
            phone=phone,
            role_id=role_id
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash(f'用户 {username} 创建成功', 'success')
        return redirect(url_for('auth.user_list'))
    
    return render_template('auth/register.html', roles=roles)

@auth.route('/users')
@login_required
def user_list():
    if not current_user.has_role('admin'):
        flash('只有管理员可以查看用户列表', 'danger')
        return redirect(url_for('main.index'))
    
    users = User.query.all()
    return render_template('auth/user_list.html', users=users)

@auth.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def user_edit(user_id):
    if not current_user.has_role('admin') and current_user.id != user_id:
        flash('没有权限编辑此用户', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(user_id)
    roles = Role.query.all()
    
    if request.method == 'POST':
        user.email = request.form.get('email')
        user.name = request.form.get('name')
        user.phone = request.form.get('phone')
        
        if current_user.has_role('admin'):
            user.role_id = request.form.get('role_id')
            user.is_active = request.form.get('is_active') == 'on'
        
        new_password = request.form.get('new_password')
        if new_password:
            user.set_password(new_password)
            flash('密码已更新', 'success')
        
        db.session.commit()
        flash('用户信息已更新', 'success')
        return redirect(url_for('auth.user_list'))
    
    return render_template('auth/user_edit.html', user=user, roles=roles)

@auth.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
def user_delete(user_id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以删除用户', 'danger')
        return redirect(url_for('main.index'))
    
    if current_user.id == user_id:
        flash('不能删除自己的账户', 'danger')
        return redirect(url_for('auth.user_list'))
    
    user = User.query.get_or_404(user_id)
    username = user.username
    
    db.session.delete(user)
    db.session.commit()
    
    flash(f'用户 {username} 已删除', 'success')
    return redirect(url_for('auth.user_list'))
