import os
from datetime import timedelta
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager, create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity
)
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

# Normalize postgres:// to postgresql:// for cloud database compatibility
db_url = os.getenv("DATABASE_URL", "sqlite:///mobile_app.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "change-this-secret-key-before-deploying")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=1)
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = timedelta(days=30)

db = SQLAlchemy(app)
jwt = JWTManager(app)


# 1. DATABASE MODELS
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    items = db.relationship("Item", backref="owner", lazy=True, cascade="all, delete-orphan")


class Item(db.Model):
    """User-owned resource (Tasks, Notes, Orders, Expenses, etc.)"""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default="")
    is_completed = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "is_completed": self.is_completed
        }


with app.app_context():
    db.create_all()


# 2. CLEAN JSON ERROR HANDLERS
@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({"error": "Token has expired. Please refresh or log in again."}), 401


@jwt.invalid_token_loader
def invalid_token_callback(error):
    return jsonify({"error": "Invalid authentication token."}), 401


@jwt.unauthorized_loader
def missing_token_callback(error):
    return jsonify({"error": "Authorization header missing."}), 401


# 3. AUTHENTICATION ROUTES
@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "name": "Mobile REST API",
        "status": "online",
        "health": "/api/health"
    }), 200


@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({"status": "online"}), 200


@app.route("/api/auth/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid or missing JSON body. Set Content-Type: application/json"}), 400

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not name or not email or not password:
        return jsonify({"error": "Name, email, and password are required."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password)
    )
    db.session.add(user)
    db.session.commit()

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify({
        "message": "Account created successfully",
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "access_token": access_token,
        "refresh_token": refresh_token
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid or missing JSON body. Set Content-Type: application/json"}), 400

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify({
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "access_token": access_token,
        "refresh_token": refresh_token
    }), 200


@app.route("/api/auth/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    new_access_token = create_access_token(identity=user_id)
    return jsonify({"access_token": new_access_token}), 200


@app.route("/api/auth/me", methods=["GET"])
@jwt_required()
def get_profile():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"id": user.id, "name": user.name, "email": user.email}), 200


# 4. MOBILE CRUD + SEARCH & PAGINATION
@app.route("/api/items", methods=["POST"])
@jwt_required()
def create_item():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid or missing JSON body. Set Content-Type: application/json"}), 400

    title = str(data.get("title", "")).strip()
    description = str(data.get("description", "")).strip()

    if not title:
        return jsonify({"error": "Title is required."}), 400

    item = Item(title=title, description=description, user_id=user_id)
    db.session.add(item)
    db.session.commit()

    return jsonify({"message": "Item created", "item": item.to_dict()}), 201


@app.route("/api/items", methods=["GET"])
@jwt_required()
def get_items():
    user_id = int(get_jwt_identity())
    page = max(1, request.args.get("page", 1, type=int))
    limit = min(50, max(1, request.args.get("limit", 10, type=int)))
    search_query = request.args.get("q", "", type=str).strip()

    query = Item.query.filter_by(user_id=user_id)
    if search_query:
        query = query.filter(Item.title.ilike(f"%{search_query}%"))

    paginated = query.order_by(Item.id.desc()).paginate(page=page, per_page=limit, error_out=False)

    return jsonify({
        "items": [item.to_dict() for item in paginated.items],
        "page": paginated.page,
        "total_pages": paginated.pages,
        "total_items": paginated.total
    }), 200


@app.route("/api/items/<int:item_id>", methods=["PUT"])
@jwt_required()
def update_item(item_id):
    user_id = int(get_jwt_identity())
    item = Item.query.filter_by(id=item_id, user_id=user_id).first()

    if not item:
        return jsonify({"error": "Item not found."}), 404

    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid or missing JSON body. Set Content-Type: application/json"}), 400

    if "title" in data and str(data["title"]).strip():
        item.title = str(data["title"]).strip()
    if "description" in data:
        item.description = str(data["description"]).strip()
    if "is_completed" in data:
        item.is_completed = bool(data["is_completed"])

    db.session.commit()
    return jsonify({"message": "Item updated", "item": item.to_dict()}), 200


@app.route("/api/items/<int:item_id>", methods=["DELETE"])
@jwt_required()
def delete_item(item_id):
    user_id = int(get_jwt_identity())
    item = Item.query.filter_by(id=item_id, user_id=user_id).first()

    if not item:
        return jsonify({"error": "Item not found."}), 404

    db.session.delete(item)
    db.session.commit()
    return jsonify({"message": "Item deleted"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
