from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()


# ===========================
# USER TABLE
# ===========================

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    fullname = db.Column(db.String(120), nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False)

    password = db.Column(db.String(250), nullable=False)

    role = db.Column(db.String(50), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ===========================
# PROPERTY TABLE
# ===========================

class Property(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150))

    address = db.Column(db.String(250))

    city = db.Column(db.String(120))

    rent = db.Column(db.Integer)

    bedrooms = db.Column(db.Integer)

    bathrooms = db.Column(db.Integer)

    image = db.Column(db.String(250))

    status = db.Column(db.String(50), default="Available")

    owner_id = db.Column(db.Integer)


# ===========================
# TENANT TABLE
# ===========================

class Tenant(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    fullname = db.Column(db.String(150))

    phone = db.Column(db.String(20))

    email = db.Column(db.String(120))

    property_id = db.Column(db.Integer)

    joining_date = db.Column(db.DateTime, default=datetime.utcnow)


# ===========================
# PAYMENT TABLE
# ===========================

class Payment(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    tenant_id = db.Column(db.Integer)

    amount = db.Column(db.Integer)

    payment_date = db.Column(db.DateTime, default=datetime.utcnow)

    status = db.Column(db.String(50))

    payment_method = db.Column(db.String(50))


# ===========================
# MAINTENANCE TABLE
# ===========================

class Maintenance(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    tenant_id = db.Column(db.Integer)

    complaint = db.Column(db.Text)

    priority = db.Column(db.String(50))

    status = db.Column(db.String(50))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ===========================
# NOTIFICATION TABLE
# ===========================

class Notification(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, nullable=False)

    message = db.Column(db.String(250), nullable=False)

    is_read = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)