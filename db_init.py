from app import db, Resident, Room, Bed, PhoneNumber, app
from datetime import date

with app.app_context():
    db.drop_all()
    db.create_all()

    # Rooms and beds
    r101 = Room(code="101", capacity=2)
    r102 = Room(code="102", capacity=1)
    db.session.add_all([r101, r102])
    db.session.flush()
    # create default beds
    db.session.add_all([Bed(room=r101, code="A"), Bed(room=r101, code="B")])
    db.session.add_all([Bed(room=r102, code="A")])

    # Residents
    alice = Resident(first_name="Alice", last_name="Brown", dob="1950-03-01")
    bob   = Resident(first_name="Bob", last_name="Chen", dob="1946-08-11")
    db.session.add_all([alice, bob])

    # Phones
    phones = [
        PhoneNumber(e164="+18705550001", carrier="CarrierX"),
        PhoneNumber(e164="+18705550002", carrier="CarrierX"),
        PhoneNumber(e164="+18705550003", carrier="CarrierY"),
    ]
    db.session.add_all(phones)

    db.session.commit()
    print("Database initialized with sample data.")
