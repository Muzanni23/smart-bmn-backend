from flask import Blueprint, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from models import db
from models.user import User
from flask_bcrypt import Bcrypt

auth = Blueprint('auth', __name__)
bcrypt = Bcrypt()

@auth.route('/login', methods=['POST'])
def login():
    if current_user.is_authenticated:
        return jsonify({"message": "Already authenticated", "user": current_user.username}), 200
        
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing JSON data"}), 400
        
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    if user and bcrypt.check_password_hash(user.password, password):
        login_user(user)
        return jsonify({
            "message": "Login successful",
            "user": {
                "username": user.username,
                "email": user.email,
                "role": user.role
            }
        }), 200
    else:
        return jsonify({"error": "Login failed. Invalid username or password."}), 401

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logout successful"}), 200

@auth.route('/status')
def status():
    if current_user.is_authenticated:
        return jsonify({
            "authenticated": True,
            "user": {
                "username": current_user.username,
                "role": current_user.role
            }
        }), 200
    return jsonify({"authenticated": False}), 200
