from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import date, datetime
from dateutil.parser import parse as dateparse
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key'  # replace later
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nursing_home.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Models ---
class Resident(db.Model):
    __tablename__ = 'residents'
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name  = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.String(10))  # YYYY-MM-DD
    active = db.Column(db.Integer, default=1)  # soft archive
    created_at = db.Column(db.String(25), default=lambda: datetime.utcnow().isoformat())

    stays = db.relationship('Stay', backref='resident', lazy=True, cascade="all, delete-orphan")
    phone_assignments = db.relationship('PhoneAssignment', backref='resident', lazy=True, cascade="all, delete-orphan")
    notes = db.relationship('Note', backref='resident', lazy=True, cascade="all, delete-orphan")

    @property
    def in_house(self):
        today = date.today().isoformat()
        for s in self.stays:
            if s.status == 'active' and s.start_date <= today and (s.end_date is None or s.end_date >= today):
                return True
        return False

class Room(db.Model):
    __tablename__ = 'rooms'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    capacity = db.Column(db.Integer, default=1)
    beds = db.relationship('Bed', backref='room', lazy=True, cascade="all, delete-orphan")

class Bed(db.Model):
    __tablename__ = 'beds'
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False)
    code = db.Column(db.String(10), nullable=False)

class Stay(db.Model):
    __tablename__ = 'stays'
    id = db.Column(db.Integer, primary_key=True)
    resident_id = db.Column(db.Integer, db.ForeignKey('residents.id'), nullable=False)
    bed_id = db.Column(db.Integer, db.ForeignKey('beds.id'), nullable=False)
    start_date = db.Column(db.String(10), nullable=False)  # YYYY-MM-DD
    end_date = db.Column(db.String(10))  # null = current
    status = db.Column(db.String(20), default='active')  # planned/active/completed/canceled
    created_at = db.Column(db.String(25), default=lambda: datetime.utcnow().isoformat())

    bed = db.relationship('Bed', lazy=True)

class PhoneNumber(db.Model):
    __tablename__ = 'phone_numbers'
    id = db.Column(db.Integer, primary_key=True)
    e164 = db.Column(db.String(20), unique=True, nullable=False)  # +18705551234
    carrier = db.Column(db.String(50))
    status = db.Column(db.String(20), default='available')  # available/assigned/lost/retired
    note = db.Column(db.Text)

    assignments = db.relationship('PhoneAssignment', backref='phone', lazy=True, cascade="all, delete-orphan")

class PhoneAssignment(db.Model):
    __tablename__ = 'phone_assignments'
    id = db.Column(db.Integer, primary_key=True)
    phone_id = db.Column(db.Integer, db.ForeignKey('phone_numbers.id'), nullable=False)
    resident_id = db.Column(db.Integer, db.ForeignKey('residents.id'), nullable=False)
    start_date = db.Column(db.String(10), nullable=False)
    end_date = db.Column(db.String(10))
    status = db.Column(db.String(20), default='active')  # active/completed/canceled
    created_at = db.Column(db.String(25), default=lambda: datetime.utcnow().isoformat())

class Note(db.Model):
    __tablename__ = 'notes'
    id = db.Column(db.Integer, primary_key=True)
    resident_id = db.Column(db.Integer, db.ForeignKey('residents.id'), nullable=False)
    body = db.Column(db.Text, nullable=False)
    pinned = db.Column(db.Integer, default=0)
    created_at = db.Column(db.String(25), default=lambda: datetime.utcnow().isoformat())

# --- Helpers ---
def parse_ymd(s):
    if not s:
        return None
    try:
        return dateparse(s).date().isoformat()
    except Exception:
        return None

def bed_is_free(bed_id, start_ymd, end_ymd=None, exclude_stay_id=None):
    # simplistic overlap check
    q = Stay.query.filter(Stay.bed_id == bed_id, Stay.status == 'active')
    if exclude_stay_id:
        q = q.filter(Stay.id != exclude_stay_id)
    for s in q:
        s_start = s.start_date
        s_end = s.end_date or "9999-12-31"
        new_start = start_ymd
        new_end = end_ymd or "9999-12-31"
        if not (new_end < s_start or new_start > s_end):
            return False
    return True

def phone_is_free(phone_id, start_ymd, end_ymd=None, exclude_assign_id=None):
    q = PhoneAssignment.query.filter(PhoneAssignment.phone_id == phone_id, PhoneAssignment.status == 'active')
    if exclude_assign_id:
        q = q.filter(PhoneAssignment.id != exclude_assign_id)
    for a in q:
        a_start = a.start_date
        a_end = a.end_date or "9999-12-31"
        new_start = start_ymd
        new_end = end_ymd or "9999-12-31"
        if not (new_end < a_start or new_start > a_end):
            return False
    return True

# --- Routes ---
@app.route("/")
def index():
    residents = Resident.query.order_by(Resident.last_name, Resident.first_name).all()
    phones_available = PhoneNumber.query.filter_by(status='available').count()
    in_house = sum(1 for r in residents if r.in_house)
    total_residents = len(residents)
    total_phones = PhoneNumber.query.count()
    return render_template("index.html",
                           in_house=in_house,
                           total_residents=total_residents,
                           phones_available=phones_available,
                           total_phones=total_phones,
                           residents=residents[:10])

# Residents
@app.route("/residents")
def list_residents():
    q = request.args.get("q", "").strip()
    qry = Resident.query
    if q:
        like = f"%{q}%"
        qry = qry.filter((Resident.first_name.ilike(like)) | (Resident.last_name.ilike(like)))
    residents = qry.order_by(Resident.last_name, Resident.first_name).all()
    return render_template("residents.html", residents=residents, q=q)

@app.route("/residents/new", methods=["POST"])
def create_resident():
    first = request.form.get("first_name","").strip()
    last = request.form.get("last_name","").strip()
    dob = parse_ymd(request.form.get("dob","").strip())
    if not first or not last:
        flash("First and last name required", "error")
        return redirect(url_for("list_residents"))
    r = Resident(first_name=first, last_name=last, dob=dob)
    db.session.add(r)
    db.session.commit()
    flash("Resident created", "success")
    return redirect(url_for("resident_detail", resident_id=r.id))

@app.route("/residents/<int:resident_id>")
def resident_detail(resident_id):
    r = Resident.query.get_or_404(resident_id)
    beds = Bed.query.join(Room).order_by(Room.code, Bed.code).all()
    phones = PhoneNumber.query.order_by(PhoneNumber.e164).all()
    return render_template("resident_detail.html", r=r, beds=beds, phones=phones)

@app.route("/residents/<int:resident_id>/note", methods=["POST"])
def add_note(resident_id):
    r = Resident.query.get_or_404(resident_id)
    body = request.form.get("body","").strip()
    if not body:
        flash("Note cannot be empty", "error")
        return redirect(url_for("resident_detail", resident_id=resident_id))
    n = Note(resident_id=r.id, body=body, pinned=1 if request.form.get("pinned") else 0)
    db.session.add(n)
    db.session.commit()
    flash("Note added", "success")
    return redirect(url_for("resident_detail", resident_id=resident_id))

# Rooms & Beds
@app.route("/rooms")
def list_rooms():
    rooms = Room.query.order_by(Room.code).all()
    return render_template("rooms.html", rooms=rooms)

@app.route("/rooms/new", methods=["POST"])
def create_room():
    code = request.form.get("code","").strip()
    capacity = int(request.form.get("capacity","1") or 1)
    if not code:
        flash("Room code required", "error")
        return redirect(url_for("list_rooms"))
    rm = Room(code=code, capacity=capacity)
    db.session.add(rm)
    # create default one bed if capacity=1; else label A, B, C...
    labels = [chr(ord('A') + i) for i in range(capacity)]
    for lab in labels:
        db.session.add(Bed(room=rm, code=lab))
    db.session.commit()
    flash("Room created with beds", "success")
    return redirect(url_for("list_rooms"))

# Stays (check-in/out)
@app.route("/stays/checkin", methods=["POST"])
def check_in():
    resident_id = int(request.form.get("resident_id"))
    bed_id = int(request.form.get("bed_id"))
    start = parse_ymd(request.form.get("start_date"))
    if not start or not bed_is_free(bed_id, start):
        flash("Bed not available for that date or invalid date", "error")
        return redirect(url_for("resident_detail", resident_id=resident_id))
    st = Stay(resident_id=resident_id, bed_id=bed_id, start_date=start, status='active')
    db.session.add(st)
    db.session.commit()
    flash("Checked in", "success")
    return redirect(url_for("resident_detail", resident_id=resident_id))

@app.route("/stays/<int:stay_id>/checkout", methods=["POST"])
def check_out(stay_id):
    st = Stay.query.get_or_404(stay_id)
    end = parse_ymd(request.form.get("end_date"))
    if not end:
        flash("Invalid end date", "error")
        return redirect(url_for("resident_detail", resident_id=st.resident_id))
    st.end_date = end
    st.status = 'completed'
    db.session.commit()
    flash("Checked out", "success")
    return redirect(url_for("resident_detail", resident_id=st.resident_id))

# Phones
@app.route("/phones")
def list_phones():
    status = request.args.get("status", "")
    qry = PhoneNumber.query
    if status:
        qry = qry.filter(PhoneNumber.status == status)
    phones = qry.order_by(PhoneNumber.e164).all()
    return render_template("phones.html", phones=phones, status=status)

@app.route("/phones/new", methods=["POST"])
def create_phone():
    e164 = request.form.get("e164","").strip()
    carrier = request.form.get("carrier","").strip()
    if not e164.startswith("+"):
        flash("Phone must be in E.164 format, e.g., +18705551234", "error")
        return redirect(url_for("list_phones"))
    p = PhoneNumber(e164=e164, carrier=carrier, status='available')
    db.session.add(p)
    db.session.commit()
    flash("Phone added", "success")
    return redirect(url_for("list_phones"))

# Phone assignments
@app.route("/assign_phone", methods=["POST"])
def assign_phone():
    resident_id = int(request.form.get("resident_id"))
    phone_id = int(request.form.get("phone_id"))
    start = parse_ymd(request.form.get("start_date"))
    if not start or not phone_is_free(phone_id, start):
        flash("Phone not available for that date or invalid date", "error")
        return redirect(url_for("resident_detail", resident_id=resident_id))
    a = PhoneAssignment(resident_id=resident_id, phone_id=phone_id, start_date=start, status='active')
    # mark phone as assigned
    phone = PhoneNumber.query.get(phone_id)
    phone.status = 'assigned'
    db.session.add(a)
    db.session.commit()
    flash("Phone assigned", "success")
    return redirect(url_for("resident_detail", resident_id=resident_id))

@app.route("/assignments/<int:assignment_id>/end", methods=["POST"])
def end_assignment(assignment_id):
    a = PhoneAssignment.query.get_or_404(assignment_id)
    end = parse_ymd(request.form.get("end_date"))
    if not end:
        flash("Invalid end date", "error")
        return redirect(url_for("resident_detail", resident_id=a.resident_id))
    a.end_date = end
    a.status = 'completed'
    # free phone
    a.phone.status = 'available'
    db.session.commit()
    flash("Assignment ended; phone returned", "success")
    return redirect(url_for("resident_detail", resident_id=a.resident_id))

if __name__ == "__main__":
    # Create DB if not exists
    if not os.path.exists("nursing_home.db"):
        with app.app_context():
            db.create_all()
    app.run(debug=True)
