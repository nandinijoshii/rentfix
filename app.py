from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from models import db, User, Property, Tenant, Payment, Maintenance, Notification
import os
from werkzeug.utils import secure_filename
from datetime import datetime

# ======================================
# FLASK APP
# ======================================

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

# ======================================
# LOGIN MANAGER
# ======================================

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ======================================
# HELPERS & SEED DATA
# ======================================

def seed_data():
    if User.query.count() == 0:
        # Create users
        admin = User(fullname="System Admin", email="admin@rentfix.com", password=generate_password_hash("admin123"), role="Admin")
        owner = User(fullname="Rajesh Kumar", email="owner@rentfix.com", password=generate_password_hash("owner123"), role="Owner")
        tenant_user = User(fullname="Amit Sharma", email="tenant@rentfix.com", password=generate_password_hash("tenant123"), role="Tenant")
        
        db.session.add_all([admin, owner, tenant_user])
        db.session.commit()
        
        # Create properties
        p1 = Property(title="Luxurious 2BHK Apartment", address="102, Green Glen Layout", city="Bangalore", rent=25000, bedrooms=2, bathrooms=2, image="apartment1.jpg", status="Rented", owner_id=owner.id)
        p2 = Property(title="Spacious 3BHK Villa", address="Plot 45, Sector 5", city="Noida", rent=45000, bedrooms=3, bathrooms=3, image="villa1.jpg", status="Available", owner_id=owner.id)
        p3 = Property(title="Cozy 1BHK Studio", address="7A, Park Street", city="Kolkata", rent=12000, bedrooms=1, bathrooms=1, image="studio1.jpg", status="Available", owner_id=owner.id)
        
        db.session.add_all([p1, p2, p3])
        db.session.commit()
        
        # Create tenant info
        t1 = Tenant(fullname="Amit Sharma", email="tenant@rentfix.com", phone="9876543210", property_id=p1.id)
        db.session.add(t1)
        db.session.commit()
        
        # Create payments
        pay1 = Payment(tenant_id=t1.id, amount=25000, status="Paid", payment_method="UPI")
        pay2 = Payment(tenant_id=t1.id, amount=25000, status="Paid", payment_method="Bank Transfer")
        db.session.add_all([pay1, pay2])
        db.session.commit()
        
        # Create maintenance complaint
        m1 = Maintenance(tenant_id=t1.id, complaint="Water leakage in master bathroom faucet.", priority="Medium", status="Pending")
        db.session.add(m1)
        db.session.commit()
        
        # Create notifications
        n1 = Notification(user_id=owner.id, message="New tenant registered: Amit Sharma")
        n2 = Notification(user_id=owner.id, message="New complaint received for Luxurious 2BHK Apartment")
        n3 = Notification(user_id=admin.id, message="Welcome to RentFix admin dashboard!")
        n4 = Notification(user_id=tenant_user.id, message="Welcome to your RentFix tenant account!")
        
        db.session.add_all([n1, n2, n3, n4])
        db.session.commit()
        
        print("Demo database seeded successfully.")

# Create DB and seed
with app.app_context():
    db.create_all()
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    seed_data()

# ======================================
# CONTEXT PROCESSORS
# ======================================
@app.context_processor
def inject_globals():
    if current_user.is_authenticated:
        notif_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        return dict(global_notif_count=notif_count)
    return dict(global_notif_count=0)

# ======================================
# HOME / LANDING
# ======================================

@app.route("/")
def home():
    return render_template("landing.html")

# ======================================
# LOGIN / REGISTER / LOGOUT
# ======================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("Login Successful", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid Email or Password", "danger")
            
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        fullname = request.form.get("fullname")
        email = request.form.get("email")
        role = request.form.get("role")
        password = request.form.get("password")
        confirm = request.form.get("confirm_password")
        
        if password != confirm:
            flash("Passwords do not match", "danger")
            return redirect(url_for("register"))
            
        existing = User.query.filter_by(email=email).first()
        if existing:
            flash("Email already exists", "warning")
            return redirect(url_for("register"))
            
        hashed_password = generate_password_hash(password)
        new_user = User(
            fullname=fullname,
            email=email,
            role=role,
            password=hashed_password
        )
        db.session.add(new_user)
        db.session.commit()
        
        # If user is Tenant, check if they exist in Tenants table, otherwise add them
        if role == "Tenant":
            existing_tenant = Tenant.query.filter_by(email=email).first()
            if not existing_tenant:
                t = Tenant(fullname=fullname, email=email, phone="", property_id=None)
                db.session.add(t)
                db.session.commit()
                
        # Send Notification to Admin
        admins = User.query.filter_by(role="Admin").all()
        for admin in admins:
            notif = Notification(user_id=admin.id, message=f"New user registered: {fullname} ({role})")
            db.session.add(notif)
        db.session.commit()
        
        flash("Registration Successful. Please Login.", "success")
        return redirect(url_for("login"))
        
    return render_template("register.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged Out Successfully", "info")
    return redirect(url_for("login"))

# ======================================
# DASHBOARD
# ======================================

@app.route("/dashboard")
@login_required
def dashboard():
    role = current_user.role
    
    if role == "Admin":
        total_properties = Property.query.count()
        total_tenants = Tenant.query.count()
        total_payments = Payment.query.count()
        total_maintenance = Maintenance.query.count()
        
        recent_payments = Payment.query.order_by(Payment.payment_date.desc()).limit(5).all()
        recent_maintenance = Maintenance.query.order_by(Maintenance.created_at.desc()).limit(5).all()
        
    elif role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        total_properties = len(properties)
        
        if prop_ids:
            tenants = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all()
            tenant_ids = [t.id for t in tenants]
            total_tenants = len(tenants)
        else:
            tenants = []
            tenant_ids = []
            total_tenants = 0
            
        if tenant_ids:
            total_payments = Payment.query.filter(Payment.tenant_id.in_(tenant_ids)).count()
            recent_payments = Payment.query.filter(Payment.tenant_id.in_(tenant_ids)).order_by(Payment.payment_date.desc()).limit(5).all()
            
            total_maintenance = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).count()
            recent_maintenance = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).order_by(Maintenance.created_at.desc()).limit(5).all()
        else:
            total_payments = 0
            recent_payments = []
            total_maintenance = 0
            recent_maintenance = []
            
    else:  # Tenant
        tenant = Tenant.query.filter_by(email=current_user.email).first()
        if tenant:
            total_properties = 1 if tenant.property_id else 0
            total_tenants = 1
            
            total_payments = Payment.query.filter_by(tenant_id=tenant.id).count()
            recent_payments = Payment.query.filter_by(tenant_id=tenant.id).order_by(Payment.payment_date.desc()).limit(5).all()
            
            total_maintenance = Maintenance.query.filter_by(tenant_id=tenant.id).count()
            recent_maintenance = Maintenance.query.filter_by(tenant_id=tenant.id).order_by(Maintenance.created_at.desc()).limit(5).all()
        else:
            total_properties = 0
            total_tenants = 0
            total_payments = 0
            recent_payments = []
            total_maintenance = 0
            recent_maintenance = []
            
    # Mappings for lists
    tenants_map = {t.id: t.fullname for t in Tenant.query.all()}
    props_map = {p.id: p.title for p in Property.query.all()}
    
    return render_template(
        "dashboard.html",
        properties=total_properties,
        tenants=total_tenants,
        payments=total_payments,
        maintenance=total_maintenance,
        recent_payments=recent_payments,
        recent_maintenance=recent_maintenance,
        tenants_map=tenants_map,
        props_map=props_map
    )

# ======================================
# PROPERTY MANAGEMENT
# ======================================

@app.route("/properties")
@login_required
def properties():
    role = current_user.role
    if role == "Admin":
        property_list = Property.query.all()
    elif role == "Owner":
        property_list = Property.query.filter_by(owner_id=current_user.id).all()
    else:  # Tenant
        tenant = Tenant.query.filter_by(email=current_user.email).first()
        if tenant and tenant.property_id:
            property_list = [Property.query.get(tenant.property_id)]
        else:
            property_list = []
            
    # Map owner names
    owners_map = {u.id: u.fullname for u in User.query.filter_by(role="Owner").all()}
    owners_map[1] = "System Admin" # fallback admin
    
    # Check if a property is occupied
    occupied_props = [t.property_id for t in Tenant.query.all() if t.property_id]
    
    return render_template(
        "properties.html",
        properties=property_list,
        owners_map=owners_map,
        occupied_props=occupied_props
    )

@app.route("/add-property", methods=["GET", "POST"])
@login_required
def add_property():
    if current_user.role not in ["Owner", "Admin"]:
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        title = request.form["title"]
        address = request.form["address"]
        city = request.form["city"]
        rent = int(request.form["rent"])
        bedrooms = int(request.form["bedrooms"])
        bathrooms = int(request.form["bathrooms"])
        
        image = request.files.get("image")
        filename = ""
        if image and image.filename != "":
            filename = secure_filename(image.filename)
            image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            
        prop = Property(
            title=title,
            address=address,
            city=city,
            rent=rent,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            image=filename,
            owner_id=current_user.id,
            status="Available"
        )
        db.session.add(prop)
        db.session.commit()
        
        # Notify
        notif = Notification(user_id=current_user.id, message=f"Property added successfully: {title}")
        db.session.add(notif)
        db.session.commit()
        
        flash("Property Added Successfully", "success")
        return redirect(url_for("properties"))
        
    return render_template("add_property.html")

@app.route("/edit-property/<int:id>", methods=["GET", "POST"])
@login_required
def edit_property(id):
    prop = Property.query.get_or_404(id)
    if current_user.role != "Admin" and prop.owner_id != current_user.id:
        flash("Unauthorized access", "danger")
        return redirect(url_for("properties"))
        
    if request.method == "POST":
        prop.title = request.form["title"]
        prop.address = request.form["address"]
        prop.city = request.form["city"]
        prop.rent = int(request.form["rent"])
        prop.bedrooms = int(request.form["bedrooms"])
        prop.bathrooms = int(request.form["bathrooms"])
        prop.status = request.form.get("status", prop.status)
        
        image = request.files.get("image")
        if image and image.filename != "":
            filename = secure_filename(image.filename)
            image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            prop.image = filename
            
        db.session.commit()
        flash("Property Updated Successfully", "success")
        return redirect(url_for("properties"))
        
    return render_template("edit_property.html", property=prop)

@app.route("/delete-property/<int:id>")
@login_required
def delete_property(id):
    prop = Property.query.get_or_404(id)
    if current_user.role != "Admin" and prop.owner_id != current_user.id:
        flash("Unauthorized access", "danger")
        return redirect(url_for("properties"))
        
    # Free up any tenants renting this property
    tenants = Tenant.query.filter_by(property_id=id).all()
    for t in tenants:
        t.property_id = None
    
    db.session.delete(prop)
    db.session.commit()
    
    flash("Property Deleted Successfully", "success")
    return redirect(url_for("properties"))

# ======================================
# TENANT MANAGEMENT
# ======================================

@app.route("/tenants")
@login_required
def tenants():
    role = current_user.role
    if role == "Admin":
        tenant_list = Tenant.query.all()
    elif role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        tenant_list = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all() if prop_ids else []
    else:  # Tenant
        tenant_list = Tenant.query.filter_by(email=current_user.email).all()
        
    props_map = {p.id: p.title for p in Property.query.all()}
    return render_template("tenants.html", tenants=tenant_list, props_map=props_map)

@app.route("/add-tenant", methods=["GET", "POST"])
@login_required
def add_tenant():
    if current_user.role not in ["Owner", "Admin"]:
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        fullname = request.form["fullname"]
        email = request.form["email"]
        phone = request.form["phone"]
        property_id = request.form.get("property_id")
        
        if property_id == "" or property_id == "None":
            property_id = None
        else:
            property_id = int(property_id)
            
        new_tenant = Tenant(
            fullname=fullname,
            email=email,
            phone=phone,
            property_id=property_id
        )
        db.session.add(new_tenant)
        
        # If property was assigned, update status to Rented
        if property_id:
            prop = Property.query.get(property_id)
            if prop:
                prop.status = "Rented"
                
        db.session.commit()
        
        # Auto-create User account if not exists
        existing_user = User.query.filter_by(email=email).first()
        if not existing_user:
            # Send Notification that a tenant user needs register
            notif = Notification(user_id=current_user.id, message=f"Tenant registered. User account needs to be created for email: {email}")
            db.session.add(notif)
            db.session.commit()
            
        flash("Tenant Added Successfully", "success")
        return redirect(url_for("tenants"))
        
    # Get available properties for dropdown
    if current_user.role == "Admin":
        avail_properties = Property.query.filter((Property.status == "Available") | (Property.status == None)).all()
    else:
        avail_properties = Property.query.filter_by(owner_id=current_user.id).filter((Property.status == "Available") | (Property.status == None)).all()
        
    return render_template("add_tenant.html", properties=avail_properties)

@app.route("/edit-tenant/<int:id>", methods=["GET", "POST"])
@login_required
def edit_tenant(id):
    tenant = Tenant.query.get_or_404(id)
    
    # Auth check
    if current_user.role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        if tenant.property_id not in prop_ids and tenant.property_id is not None:
            flash("Unauthorized access", "danger")
            return redirect(url_for("tenants"))
    elif current_user.role != "Admin":
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        old_prop_id = tenant.property_id
        tenant.fullname = request.form["fullname"]
        tenant.email = request.form["email"]
        tenant.phone = request.form["phone"]
        
        property_id = request.form.get("property_id")
        if property_id == "" or property_id == "None":
            tenant.property_id = None
        else:
            tenant.property_id = int(property_id)
            
        # Update old property status to Available if changed
        if old_prop_id and old_prop_id != tenant.property_id:
            old_p = Property.query.get(old_prop_id)
            if old_p:
                old_p.status = "Available"
                
        # Update new property status to Rented
        if tenant.property_id:
            new_p = Property.query.get(tenant.property_id)
            if new_p:
                new_p.status = "Rented"
                
        db.session.commit()
        flash("Tenant Details Updated Successfully", "success")
        return redirect(url_for("tenants"))
        
    # Get properties
    if current_user.role == "Admin":
        avail_properties = Property.query.filter((Property.status == "Available") | (Property.id == tenant.property_id)).all()
    else:
        avail_properties = Property.query.filter_by(owner_id=current_user.id).filter((Property.status == "Available") | (Property.id == tenant.property_id)).all()
        
    return render_template("edit_tenant.html", tenant=tenant, properties=avail_properties)

@app.route("/delete-tenant/<int:id>")
@login_required
def delete_tenant(id):
    tenant = Tenant.query.get_or_404(id)
    
    # Auth check
    if current_user.role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        if tenant.property_id not in prop_ids and tenant.property_id is not None:
            flash("Unauthorized access", "danger")
            return redirect(url_for("tenants"))
    elif current_user.role != "Admin":
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    # Reset property status to Available
    if tenant.property_id:
        prop = Property.query.get(tenant.property_id)
        if prop:
            prop.status = "Available"
            
    db.session.delete(tenant)
    db.session.commit()
    
    flash("Tenant Deleted Successfully", "success")
    return redirect(url_for("tenants"))

# ======================================
# PAYMENT MANAGEMENT
# ======================================

@app.route("/payments")
@login_required
def payments():
    role = current_user.role
    if role == "Admin":
        payment_list = Payment.query.all()
    elif role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        if prop_ids:
            tenants = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all()
            tenant_ids = [t.id for t in tenants]
            payment_list = Payment.query.filter(Payment.tenant_id.in_(tenant_ids)).all() if tenant_ids else []
        else:
            payment_list = []
    else:  # Tenant
        tenant = Tenant.query.filter_by(email=current_user.email).first()
        payment_list = Payment.query.filter_by(tenant_id=tenant.id).all() if tenant else []
        
    tenants_map = {t.id: t.fullname for t in Tenant.query.all()}
    return render_template("payments.html", payments=payment_list, tenants_map=tenants_map)

@app.route("/add-payment", methods=["GET", "POST"])
@login_required
def add_payment():
    if current_user.role not in ["Owner", "Admin"]:
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if request.method == "POST":
        tenant_id = int(request.form["tenant_id"])
        amount = int(request.form["amount"])
        status = request.form["status"]
        payment_method = request.form["payment_method"]
        
        new_pay = Payment(
            tenant_id=tenant_id,
            amount=amount,
            status=status,
            payment_method=payment_method
        )
        db.session.add(new_pay)
        db.session.commit()
        
        # Send Notification to Tenant User
        tenant = Tenant.query.get(tenant_id)
        if tenant:
            t_user = User.query.filter_by(email=tenant.email).first()
            if t_user:
                notif = Notification(user_id=t_user.id, message=f"New payment of ₹{amount} has been updated. Status: {status}")
                db.session.add(notif)
                db.session.commit()
                
        flash("Payment Added Successfully", "success")
        return redirect(url_for("payments"))
        
    # Get tenants list for dropdown
    if current_user.role == "Admin":
        tenant_list = Tenant.query.all()
    else:
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        tenant_list = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all() if prop_ids else []
        
    return render_template("add_payment.html", tenants=tenant_list)

# ======================================
# MAINTENANCE MANAGEMENT
# ======================================

@app.route("/maintenance")
@login_required
def maintenance():
    role = current_user.role
    if role == "Admin":
        complaints = Maintenance.query.all()
    elif role == "Owner":
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        if prop_ids:
            tenants = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all()
            tenant_ids = [t.id for t in tenants]
            complaints = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).all() if tenant_ids else []
        else:
            complaints = []
    else:  # Tenant
        tenant = Tenant.query.filter_by(email=current_user.email).first()
        complaints = Maintenance.query.filter_by(tenant_id=tenant.id).all() if tenant else []
        
    tenants_map = {t.id: t.fullname for t in Tenant.query.all()}
    props_map = {p.id: p.title for p in Property.query.all()}
    tenant_props = {t.id: t.property_id for t in Tenant.query.all()}
    
    return render_template("maintenance.html", complaints=complaints, tenants_map=tenants_map, props_map=props_map, tenant_props=tenant_props)

@app.route("/add-maintenance", methods=["GET", "POST"])
@login_required
def add_maintenance():
    if request.method == "POST":
        if current_user.role == "Tenant":
            tenant = Tenant.query.filter_by(email=current_user.email).first()
            tenant_id = tenant.id if tenant else None
        else:
            tenant_id = int(request.form["tenant_id"])
            
        complaint = request.form["complaint"]
        priority = request.form["priority"]
        
        if not tenant_id:
            flash("Tenant record not found. Cannot submit complaint.", "danger")
            return redirect(url_for("maintenance"))
            
        new_complaint = Maintenance(
            tenant_id=tenant_id,
            complaint=complaint,
            priority=priority,
            status="Pending"
        )
        db.session.add(new_complaint)
        db.session.commit()
        
        # Notify Owner
        tenant = Tenant.query.get(tenant_id)
        if tenant and tenant.property_id:
            prop = Property.query.get(tenant.property_id)
            if prop and prop.owner_id:
                notif = Notification(user_id=prop.owner_id, message=f"New maintenance complaint submitted by {tenant.fullname} ({priority} Priority)")
                db.session.add(notif)
                db.session.commit()
                
        flash("Complaint Submitted Successfully", "success")
        return redirect(url_for("maintenance"))
        
    # GET handling
    if current_user.role == "Tenant":
        return render_template("add_maintenance.html")
    else:
        # Get tenants list for dropdown
        if current_user.role == "Admin":
            tenant_list = Tenant.query.all()
        else:
            properties = Property.query.filter_by(owner_id=current_user.id).all()
            prop_ids = [p.id for p in properties]
            tenant_list = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all() if prop_ids else []
        return render_template("add_maintenance.html", tenants=tenant_list)

@app.route("/update-maintenance-status/<int:id>", methods=["POST"])
@login_required
def update_maintenance_status(id):
    if current_user.role not in ["Owner", "Admin"]:
        flash("Unauthorized access", "danger")
        return redirect(url_for("maintenance"))
        
    complaint = Maintenance.query.get_or_404(id)
    new_status = request.form.get("status")
    if new_status:
        complaint.status = new_status
        db.session.commit()
        
        # Notify Tenant
        tenant = Tenant.query.get(complaint.tenant_id)
        if tenant:
            t_user = User.query.filter_by(email=tenant.email).first()
            if t_user:
                notif = Notification(user_id=t_user.id, message=f"Your complaint status has been updated to: {new_status}")
                db.session.add(notif)
                db.session.commit()
                
        flash("Complaint Status Updated Successfully", "success")
        
    return redirect(url_for("maintenance"))

# ======================================
# REPORTS
# ======================================

@app.route("/reports")
@login_required
def reports():
    if current_user.role not in ["Owner", "Admin"]:
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if current_user.role == "Admin":
        total_properties = Property.query.count()
        total_tenants = Tenant.query.count()
        total_payments = Payment.query.count()
        total_maintenance = Maintenance.query.count()
        
        # Sum revenue
        revenue = db.session.query(db.func.sum(Payment.amount)).filter_by(status="Paid").scalar() or 0
        
        # Status counts
        avail_count = Property.query.filter_by(status="Available").count()
        rented_count = Property.query.filter_by(status="Rented").count()
        
        # Maintenance status
        pending_m = Maintenance.query.filter_by(status="Pending").count()
        resolved_m = Maintenance.query.filter_by(status="Resolved").count()
        
    else:  # Owner
        properties = Property.query.filter_by(owner_id=current_user.id).all()
        prop_ids = [p.id for p in properties]
        total_properties = len(properties)
        
        avail_count = sum(1 for p in properties if p.status == "Available")
        rented_count = sum(1 for p in properties if p.status == "Rented")
        
        if prop_ids:
            tenants = Tenant.query.filter(Tenant.property_id.in_(prop_ids)).all()
            tenant_ids = [t.id for t in tenants]
            total_tenants = len(tenants)
        else:
            tenants = []
            tenant_ids = []
            total_tenants = 0
            
        if tenant_ids:
            total_payments = Payment.query.filter(Payment.tenant_id.in_(tenant_ids)).count()
            revenue = db.session.query(db.func.sum(Payment.amount)).filter(Payment.tenant_id.in_(tenant_ids)).filter_by(status="Paid").scalar() or 0
            total_maintenance = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).count()
            pending_m = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).filter_by(status="Pending").count()
            resolved_m = Maintenance.query.filter(Maintenance.tenant_id.in_(tenant_ids)).filter_by(status="Resolved").count()
        else:
            total_payments = 0
            revenue = 0
            total_maintenance = 0
            pending_m = 0
            resolved_m = 0
            
    return render_template(
        "reports.html",
        properties=total_properties,
        tenants=total_tenants,
        payments=total_payments,
        maintenance=total_maintenance,
        revenue=revenue,
        avail_count=avail_count,
        rented_count=rented_count,
        pending_m=pending_m,
        resolved_m=resolved_m
    )

# ==========================
# PROFILE & ACCOUNT MANAGEMENT
# ==========================

@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html")

@app.route("/edit-profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        fullname = request.form["fullname"]
        email = request.form["email"]
        password = request.form.get("password")
        
        # Check if email is already taken by someone else
        existing = User.query.filter(User.email == email, User.id != current_user.id).first()
        if existing:
            flash("Email is already registered by another account", "danger")
            return redirect(url_for("edit_profile"))
            
        current_user.fullname = fullname
        current_user.email = email
        
        if password and password != "":
            current_user.password = generate_password_hash(password)
            
        db.session.commit()
        flash("Profile Updated Successfully", "success")
        return redirect(url_for("profile"))
        
    return render_template("edit_profile.html")

# ==============================
# NOTIFICATIONS
# ==============================

@app.route("/notifications")
@login_required
def notifications():
    # Mark all notifications as read when landing on the page
    notifs = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    for n in notifs:
        n.is_read = True
    db.session.commit()
    
    return render_template("notification.html", notifications=notifs)

# ==============================
# ADMIN PANEL USER MANAGEMENT
# ==============================

@app.route("/admin")
@login_required
def admin():
    if current_user.role != "Admin":
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    users = User.query.all()
    return render_template("admin.html", users=users)

@app.route("/delete-user/<int:id>")
@login_required
def delete_user(id):
    if current_user.role != "Admin":
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if current_user.id == id:
        flash("You cannot delete your own admin account", "danger")
        return redirect(url_for("admin"))
        
    user = User.query.get_or_404(id)
    
    # If the user is a tenant, also remove from tenants table
    tenant = Tenant.query.filter_by(email=user.email).first()
    if tenant:
        if tenant.property_id:
            prop = Property.query.get(tenant.property_id)
            if prop:
                prop.status = "Available"
        db.session.delete(tenant)
        
    db.session.delete(user)
    db.session.commit()
    
    flash("User and associated records deleted successfully", "success")
    return redirect(url_for("admin"))

@app.route("/change-user-role/<int:id>", methods=["POST"])
@login_required
def change_user_role(id):
    if current_user.role != "Admin":
        flash("Unauthorized access", "danger")
        return redirect(url_for("dashboard"))
        
    if current_user.id == id:
        flash("You cannot change your own admin role", "danger")
        return redirect(url_for("admin"))
        
    user = User.query.get_or_404(id)
    new_role = request.form.get("role")
    if new_role in ["Admin", "Owner", "Tenant"]:
        user.role = new_role
        db.session.commit()
        flash(f"User role updated to {new_role} successfully", "success")
        
    return redirect(url_for("admin"))

# ======================================
# RUN APP
# ======================================

if __name__ == "__main__":
    app.run(debug=True)