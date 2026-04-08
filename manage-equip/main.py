from fastapi import FastAPI, Form, Depends, Request, HTTPException, Body
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload
from datetime import date, datetime
import math
import json
from sqlalchemy import func
from apscheduler.schedulers.background import BackgroundScheduler
import uvicorn
from database import engine, Base, get_db, SessionLocal
from models import User, Equipment, Location, Booking, BookingEquipment, BookingLocation, sync_db_schema
from email_utils import send_email, get_confirmation_template, get_status_template

from starlette.middleware.sessions import SessionMiddleware
from passlib.context import CryptContext
import passlib.handlers.bcrypt as bcrypt
import webbrowser
import os
import sys
from fastapi.templating import Jinja2Templates


app = FastAPI()


app.add_middleware(SessionMiddleware, secret_key="SUPER_SECRET_KEY_FOR_SESSIONS")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

Base.metadata.create_all(bind=engine)
sync_db_schema()

templates = Jinja2Templates(directory="templates")

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS  # for EXE
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

templates = Jinja2Templates(directory=resource_path("templates"))

# =====================================
# AUTH UTILS
# =====================================
def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()


# =====================================
# HELPER: RESOLVE DOCTOR FOR EMAIL
# =====================================
def resolve_doctor_for_email(db: Session, booking_user_id: int, doctor_name: str):
    """
    Returns the correct User to send email to.
    - If booking was made by a Doctor → return that user directly.
    - If booking was made by an Admin (on behalf of doctor) → find doctor by full name or username.
    """
    user = db.query(User).filter(User.id == booking_user_id).first()

    if user and user.role == "Admin":
        # Admin booked on behalf — find doctor by "First Last" name
        doctor_user = db.query(User).filter(
            func.lower(func.concat(User.first_name, " ", User.last_name)) == doctor_name.lower().strip()
        ).first()
        # Fallback: try username match
        if not doctor_user:
            doctor_user = db.query(User).filter(
                func.lower(User.username) == doctor_name.lower().strip()
            ).first()
        return doctor_user

    # Doctor booked themselves
    return user


# =====================================
# AUTO STATUS UPDATE (BACKGROUND JOB)
# =====================================
def update_equipment_status():
    db = SessionLocal()
    now = datetime.now()

    bookings = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment),
        joinedload(Booking.booking_locations)
    ).all()

    for booking in bookings:
        if booking.status not in ("Pending", "Active"):
            continue

        if now < booking.start_time:
            booking.status = "Pending"
        elif booking.start_time <= now <= booking.end_time:
            booking.status = "Active"
        else:
            if booking.status != "Completed":
                booking.status = "Completed"

                for eq in booking.equipments:
                    equipment = eq.equipment
                    equipment.status = "Available"

                    for b_loc in booking.booking_locations:
                        if not b_loc.applied_to_static:
                            eq_obj = db.query(Equipment).filter(Equipment.id == b_loc.equipment_id).first()
                            if eq_obj and eq_obj.is_portable:
                                stat_loc = db.query(Location).filter(Location.equipment_id == b_loc.equipment_id).first()
                                if stat_loc:
                                    if b_loc.ward is not None: stat_loc.ward = b_loc.ward
                                    if b_loc.floor is not None: stat_loc.floor = b_loc.floor
                                    if b_loc.room_no is not None: stat_loc.room_no = b_loc.room_no
                                else:
                                    stat_loc = Location(
                                        equipment_id=b_loc.equipment_id,
                                        ward=b_loc.ward or "",
                                        floor=b_loc.floor,
                                        room_no=b_loc.room_no or ""
                                    )
                                    db.add(stat_loc)
                                b_loc.applied_to_static = True
                                b_loc.applied_at = now
                            else:
                                b_loc.applied_to_static = True
                                b_loc.applied_at = now

    db.commit()
    db.close()


scheduler = BackgroundScheduler()
scheduler.add_job(update_equipment_status, "interval", minutes=1)
scheduler.start()


# =====================================
# AUTH ROUTES
# =====================================
@app.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    if user_id and role:
        if role == "Admin":
            return RedirectResponse(url="/admin-dashboard")
        else:
            return RedirectResponse(url="/doctor-dashboard")
    return templates.TemplateResponse("login-page.html", {"request": request})


@app.post("/doctor-register")
def doctor_register(
    first_name: str = Form(...),
    last_name: str = Form(...),
    username: str = Form(...),
    email: str = Form(...),
    reg_no: str = Form(...),
    department: str = Form(None),
    specialty: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter((User.username == username) | (User.email == email)).first()
    if existing:
        return JSONResponse(status_code=400, content={"detail": "Username or email already exists"})

    new_user = User(
        first_name=first_name,
        last_name=last_name,
        username=username,
        email=email,
        reg_no=reg_no,
        department=department,
        specialty=specialty,
        password_hash=pwd_context.hash(password),
        role="Doctor",
        is_approved=True
    )
    db.add(new_user)
    db.commit()
    return JSONResponse(content={"message": "Registration successful"})


@app.post("/doctor-login")
def doctor_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if not user or not pwd_context.verify(password, user.password_hash):
        return JSONResponse(status_code=401, content={"detail": "Invalid credentials"})

    request.session["user_id"] = user.id
    request.session["username"] = user.username
    request.session["role"] = user.role

    url = "/admin-dashboard" if user.role == "Admin" else "/doctor-dashboard"
    return JSONResponse(content={"message": "Login successful", "redirect": url})


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)


# =====================================
# ADMIN DASHBOARD
# =====================================
@app.get("/admin-dashboard", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id or role != "Admin":
        return RedirectResponse(url="/", status_code=303)

    all_eq = db.query(Equipment).options(
        joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
    ).all()

    total = len(all_eq)
    available = sum(1 for e in all_eq if e.realtime_status == "Available")
    inuse = sum(1 for e in all_eq if e.realtime_status == "In Use")
    maintenance = sum(1 for e in all_eq if e.realtime_status == "Under Maintenance")
    alerts = []

    for eq in all_eq:
        rt = eq.realtime_status
        brand_str = f" ({eq.brand})" if eq.brand else ""
        if rt == "Under Maintenance":
            alerts.append({
                "level": "high",
                "message": f"{eq.name}{brand_str} is currently under maintenance",
                "sub": "Critical"
            })
        elif (eq.current_usage_hours or 0) >= (eq.usage_hours or 1):
            alerts.append({
                "level": "medium",
                "message": f"{eq.name}{brand_str} needs maintenance (Usage limit exceeded)",
                "sub": "Medium"
            })

    recent_bookings = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment)
    ).order_by(Booking.created_at.desc()).limit(5).all()

    activities = []

    def time_ago(dt):
        if not dt: return "Just now"
        diff = (datetime.now() - dt).total_seconds()
        if diff < 60: return "Just now"
        if diff < 3600: return f"{int(diff//60)}m ago"
        if diff < 86400: return f"{int(diff//3600)}h ago"
        return f"{int(diff//86400)}d ago"

    for b in recent_bookings:
        eq_names = ", ".join([f"{e.equipment.name} ({e.equipment.brand or 'No Brand'})" for e in b.equipments]) if b.equipments else "Equipment"
        activities.append({
            "type": "booking",
            "title": f"{eq_names} booked by {b.doctor_name or 'Staff'}",
            "sub": f"Scheduled for {b.booking_date.strftime('%Y-%m-%d') if b.booking_date else ''}",
            "time": time_ago(b.created_at)
        })

    return templates.TemplateResponse("admin.html", {
        "request": request,
        "username": username,
        "role": role,
        "total": total,
        "available": available,
        "inuse": inuse,
        "maintenance": maintenance,
        "alerts": alerts[:5],
        "activities": activities
    })


# =====================================
# ADD EQUIPMENT PAGE
# =====================================
@app.get("/add-equip-page", response_class=HTMLResponse)
def add_equip_page(request: Request):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id or role != "Admin":
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse("manage-equip.html", {
        "request": request, "username": username, "role": role
    })


# =====================================
# VIEW / UPDATE / DELETE PAGE
# =====================================
@app.get("/update-delete-page", response_class=HTMLResponse)
def update_delete_page(request: Request, page: int = 1, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id or role != "Admin":
        return RedirectResponse(url="/", status_code=303)

    per_page = 10
    total = db.query(Equipment).count()

    all_eq_for_counts = db.query(Equipment).options(
        joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
    ).all()

    available = sum(1 for e in all_eq_for_counts if e.realtime_status == "Available")
    inuse = sum(1 for e in all_eq_for_counts if e.realtime_status == "In Use")
    maintenance = sum(1 for e in all_eq_for_counts if e.realtime_status == "Under Maintenance")

    equipments = (
        db.query(Equipment)
        .options(
            joinedload(Equipment.location),
            joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
        )
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    total_pages = math.ceil(total / per_page)

    return templates.TemplateResponse("edit-equip.html", {
        "request": request,
        "username": username,
        "role": role,
        "equipments": equipments,
        "page": page,
        "total_pages": total_pages,
        "total": total,
        "available": available,
        "inuse": inuse,
        "maintenance": maintenance
    })


# =====================================
# ADD EQUIPMENT
# =====================================
@app.post("/add-equipment")
def add_equipment(
    name: str = Form(...),
    category: str = Form(...),
    brand: str = Form(None),
    is_portable: str = Form("true"),
    purchase_date: date | None = Form(None),
    floor: int | None = Form(None),
    ward: str | None = Form(None),
    room_no: str | None = Form(None),
    status: str = Form("Available"),
    usage_hours: int = Form(0),
    db: Session = Depends(get_db)
):
    equipment = Equipment(
        name=name,
        category=category,
        brand=brand,
        is_portable=is_portable.lower() == "true",
        purchase_date=purchase_date,
        status=status,
        usage_hours=usage_hours
    )
    db.add(equipment)
    db.commit()
    db.refresh(equipment)

    location = Location(
        equipment_id=equipment.id,
        floor=floor,
        ward=ward,
        room_no=room_no
    )
    db.add(location)
    db.commit()

    return RedirectResponse(url="/update-delete-page?added=success", status_code=303)


# =====================================
# EDIT PAGE
# =====================================
@app.get("/edit/{equipment_id}", response_class=HTMLResponse)
def edit_equipment(equipment_id: int, request: Request, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).options(
        joinedload(Equipment.location),
        joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
    ).filter(Equipment.id == equipment_id).first()

    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")

    return templates.TemplateResponse("view-equip.html", {
        "request": request,
        "username": request.session.get("username"),
        "role": request.session.get("role"),
        "equipment": equipment,
        "location": equipment.location
    })


# =====================================
# UPDATE EQUIPMENT
# =====================================
@app.post("/update/{equipment_id}")
def update_equipment(
    equipment_id: int,
    name: str = Form(...),
    category: str = Form(...),
    brand: str = Form(None),
    is_portable: str = Form("true"),
    status: str = Form(...),
    usage_hours: int = Form(...),
    floor: int = Form(...),
    ward: str = Form(...),
    room_no: str = Form(...),
    db: Session = Depends(get_db)
):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")

    equipment.name = name
    equipment.category = category
    equipment.brand = brand
    equipment.is_portable = is_portable.lower() == "true"
    equipment.usage_hours = usage_hours

    if (equipment.current_usage_hours or 0) >= (usage_hours or 1):
        equipment.status = "Under Maintenance"
    else:
        equipment.status = status

    if equipment.location:
        equipment.location.floor = floor
        equipment.location.ward = ward
        equipment.location.room_no = room_no
    else:
        db.add(Location(equipment_id=equipment.id, floor=floor, ward=ward, room_no=room_no))

    db.commit()
    return RedirectResponse(url="/update-delete-page?updated=success", status_code=303)


# =====================================
# DELETE EQUIPMENT
# =====================================
@app.get("/delete/{equipment_id}")
def delete_equipment(equipment_id: int, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")

    if equipment.location:
        db.delete(equipment.location)
    db.delete(equipment)
    db.commit()

    return RedirectResponse(url="/update-delete-page?deleted=success", status_code=303)


# =====================================
# EQUIPMENT BOOKING PAGE
# =====================================
@app.get("/equipment-booking-page", response_class=HTMLResponse)
def equipment_booking_page(request: Request, db: Session = Depends(get_db)):
    all_eq = db.query(Equipment).options(joinedload(Equipment.location)).all()
    equipments = [
        e for e in all_eq
        if e.status != "Under Maintenance" and (e.current_usage_hours or 0) < (e.usage_hours or 1)
    ]
    return templates.TemplateResponse("booking-page.html", {
        "request": request,
        "username": request.session.get("username"),
        "role": request.session.get("role"),
        "equipments": equipments
    })


# =====================================
# MAINTENANCE PAGE
# =====================================
@app.get("/maintenance-page", response_class=HTMLResponse)
def maintenance_page(request: Request, db: Session = Depends(get_db)):
    maintenance_equipment = (
        db.query(Equipment)
        .filter(Equipment.status == "Under Maintenance")
        .options(joinedload(Equipment.location))
        .all()
    )
    return templates.TemplateResponse("maintenance.html", {
        "request": request,
        "username": request.session.get("username"),
        "role": request.session.get("role"),
        "equipments": maintenance_equipment
    })


# =====================================
# BOOK EQUIPMENT
# =====================================
@app.post("/book-equipment")
def book_equipment(
    request: Request,
    staff: str = Form(...),
    purpose: str = Form(...),
    priority: str = Form(...),
    date_str: str = Form(..., alias="date"),
    start_time: str = Form(...),
    end_time: str = Form(...),
    equipment_ids: str = Form(...),
    equipment_locations: str = Form(None),
    db: Session = Depends(get_db)
):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse(status_code=401, content={"detail": "Authentication required", "success": False})

    try:
        now = datetime.now()
        booking_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        start_dt = datetime.combine(booking_date, datetime.strptime(start_time, "%H:%M").time())
        end_dt = datetime.combine(booking_date, datetime.strptime(end_time, "%H:%M").time())

        if start_dt < now:
            return JSONResponse(status_code=400, content={"detail": "Booking date and time must be in the future", "success": False})

        if end_dt <= start_dt:
            return JSONResponse(status_code=400, content={"detail": "End time cannot be before start time", "success": False})

        ids = [int(i.strip()) for i in equipment_ids.split(",")]

        # Validate all equipment
        for eq_id in ids:
            eq = db.query(Equipment).filter(Equipment.id == eq_id).first()
            if not eq:
                return JSONResponse(status_code=404, content={"detail": f"Equipment {eq_id} not found", "success": False})

            if eq.status == "Under Maintenance" or (eq.current_usage_hours or 0) >= (eq.usage_hours or 1):
                return JSONResponse(status_code=400, content={"detail": f"{eq.name} needs maintenance and cannot be booked", "success": False})

            conflict = (
                db.query(Booking)
                .join(BookingEquipment)
                .filter(
                    BookingEquipment.equipment_id == eq_id,
                    Booking.start_time < end_dt,
                    Booking.end_time > start_dt
                ).first()
            )
            if conflict:
                return JSONResponse(status_code=400, content={"detail": f"Equipment {eq_id} already booked for this time", "success": False})

        # Create booking
        booking = Booking(
            user_id=user_id,
            doctor_name=staff,
            purpose=purpose,
            priority=priority,
            booking_date=booking_date,
            start_time=start_dt,
            end_time=end_dt,
            status="Requested",
            created_at=datetime.now(),
            notes=None
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)

        # Parse locations
        loc_data = {}
        if equipment_locations:
            try:
                loc_data = json.loads(equipment_locations)
            except Exception:
                pass

        # Link equipment to booking
        for eq_id in ids:
            db.add(BookingEquipment(booking_id=booking.id, equipment_id=eq_id))

            eq = db.query(Equipment).filter(Equipment.id == eq_id).first()
            if eq and eq.is_portable:
                loc_info = loc_data.get(str(eq_id))
                if loc_info:
                    floor_val = loc_info.get("floor")
                    db.add(BookingLocation(
                        booking_id=booking.id,
                        equipment_id=eq_id,
                        ward=loc_info.get("ward"),
                        floor=int(floor_val) if floor_val else None,
                        room_no=loc_info.get("room_no")
                    ))

            if eq:
                duration_hours = (end_dt - start_dt).total_seconds() / 3600.0
                eq.current_usage_hours = (eq.current_usage_hours or 0.0) + duration_hours

        db.commit()

        # =====================================
        # SEND CONFIRMATION EMAIL TO DOCTOR
        # =====================================
        try:
            eq_names = ", ".join([
                db.query(Equipment).filter(Equipment.id == i).first().name
                for i in ids
            ])
            doctor_user = resolve_doctor_for_email(db, user_id, staff)

            if doctor_user and doctor_user.email:
                html = get_confirmation_template(
                    doctor_name=f"{doctor_user.first_name} {doctor_user.last_name}",
                    equipment_name=eq_names,
                    date=date_str,
                    start_time=start_time,
                    end_time=end_time
                )
                send_email(doctor_user.email, "Booking Request Received – MedicareHub", html)
            else:
                print(f"[EMAIL] Could not resolve doctor user for name: {staff}")
        except Exception as email_err:
            print(f"[EMAIL] Failed to send confirmation: {email_err}")

        return JSONResponse(status_code=200, content={
            "message": "Booking created successfully",
            "success": True,
            "booking_id": booking.id
        })

    except ValueError as ve:
        return JSONResponse(status_code=400, content={"detail": f"Invalid date/time format: {str(ve)}", "success": False})
    except Exception as e:
        db.rollback()
        print(f"Booking error: {str(e)}")
        return JSONResponse(status_code=500, content={"detail": f"Server error: {str(e)}", "success": False})


# =====================================
# EQUIPMENT AVAILABILITY CHECK
# =====================================
@app.get("/equipment-availability/{equipment_id}")
def equipment_availability(
    equipment_id: int,
    date: str,
    start_time: str,
    end_time: str,
    db: Session = Depends(get_db)
):
    try:
        start_dt = datetime.combine(
            datetime.strptime(date, "%Y-%m-%d").date(),
            datetime.strptime(start_time, "%H:%M").time()
        )
        end_dt = datetime.combine(
            datetime.strptime(date, "%Y-%m-%d").date(),
            datetime.strptime(end_time, "%H:%M").time()
        )
        conflict = (
            db.query(Booking)
            .join(BookingEquipment)
            .filter(
                BookingEquipment.equipment_id == equipment_id,
                Booking.start_time < end_dt,
                Booking.end_time > start_dt
            ).first()
        )
        return {"available": conflict is None}
    except Exception as e:
        print(f"Availability check error: {str(e)}")
        return {"available": False, "error": str(e)}


# =====================================
# MONITOR BOOKINGS PAGE
# =====================================
@app.get("/monitor-bookings-page", response_class=HTMLResponse)
def monitor_bookings_page(request: Request, db: Session = Depends(get_db)):
    bookings = (
        db.query(Booking)
        .options(joinedload(Booking.equipments))
        .order_by(Booking.start_time.desc())
        .all()
    )
    return templates.TemplateResponse("monitor-bookings.html", {
        "request": request,
        "bookings": bookings
    })


@app.get("/api/bookings-by-date")
def get_bookings_by_date(date: str, db: Session = Depends(get_db)):
    selected_date = datetime.strptime(date, "%Y-%m-%d").date()
    bookings = (
        db.query(Booking)
        .options(
            joinedload(Booking.equipments)
            .joinedload(BookingEquipment.equipment)
            .joinedload(Equipment.location)
        )
        .filter(Booking.booking_date == selected_date)
        .all()
    )

    result = []
    for booking in bookings:
        for eq in booking.equipments:
            equipment = eq.equipment
            brand_str = f" ({equipment.brand})" if equipment.brand else ""
            result.append({
                "id": booking.id,
                "equipment": f"{equipment.name}{brand_str}",
                "ward": equipment.location.ward if equipment.location else "",
                "location": f"Floor {equipment.location.floor}, Room {equipment.location.room_no}" if equipment.location else "",
                "doctor": booking.doctor_name,
                "date": booking.booking_date.strftime("%Y-%m-%d"),
                "startTime": booking.start_time.strftime("%H:%M"),
                "endTime": booking.end_time.strftime("%H:%M"),
                "purpose": booking.purpose,
                "status": booking.status
            })
    return result


# =====================================
# ADMIN BOOKING REQUESTS API
# =====================================
@app.get("/api/admin/pending-requests")
def get_pending_requests(db: Session = Depends(get_db)):
    requests = (
        db.query(Booking)
        .options(joinedload(Booking.equipments).joinedload(BookingEquipment.equipment))
        .filter(Booking.status == "Requested")
        .order_by(Booking.created_at.desc())
        .all()
    )

    result = []
    for r in requests:
        eq_names = ", ".join([e.equipment.name for e in r.equipments])
        result.append({
            "id": r.id,
            "doctor_name": r.doctor_name,
            "purpose": r.purpose,
            "priority": r.priority,
            "equipment": eq_names,
            "date": r.booking_date.strftime("%Y-%m-%d") if r.booking_date else "",
            "time": f"{r.start_time.strftime('%H:%M')} - {r.end_time.strftime('%H:%M')}",
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M") if r.created_at else ""
        })
    return result


@app.post("/api/admin/approve-booking/{booking_id}")
def approve_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment)
    ).filter(Booking.id == booking_id).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    now = datetime.now()
    if now < booking.start_time:
        booking.status = "Pending"
    elif booking.start_time <= now <= booking.end_time:
        booking.status = "Active"
    else:
        booking.status = "Completed"

    db.commit()

    # =====================================
    # SEND APPROVAL EMAIL TO DOCTOR
    # =====================================
    try:
        doctor_user = resolve_doctor_for_email(db, booking.user_id, booking.doctor_name)
        if doctor_user and doctor_user.email:
            eq_names = ", ".join([e.equipment.name for e in booking.equipments])
            html = get_status_template(
                doctor_name=f"{doctor_user.first_name} {doctor_user.last_name}",
                status="Approved",
                equipment_name=eq_names,
                date=str(booking.booking_date)
            )
            send_email(doctor_user.email, "Booking Approved – MedicareHub", html)
        else:
            print(f"[EMAIL] Could not resolve doctor for booking {booking_id}")
    except Exception as email_err:
        print(f"[EMAIL] Failed to send approval email: {email_err}")

    return {"message": "Booking approved", "status": booking.status}


@app.post("/api/admin/reject-booking/{booking_id}")
def reject_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment)
    ).filter(Booking.id == booking_id).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = "Rejected"
    db.commit()

    # =====================================
    # SEND REJECTION EMAIL TO DOCTOR
    # =====================================
    try:
        doctor_user = resolve_doctor_for_email(db, booking.user_id, booking.doctor_name)
        if doctor_user and doctor_user.email:
            eq_names = ", ".join([e.equipment.name for e in booking.equipments])
            html = get_status_template(
                doctor_name=f"{doctor_user.first_name} {doctor_user.last_name}",
                status="Rejected",
                equipment_name=eq_names,
                date=str(booking.booking_date)
            )
            send_email(doctor_user.email, "Booking Rejected – MedicareHub", html)
        else:
            print(f"[EMAIL] Could not resolve doctor for booking {booking_id}")
    except Exception as email_err:
        print(f"[EMAIL] Failed to send rejection email: {email_err}")

    return {"message": "Booking rejected"}


# =====================================
# MONITOR EQUIPMENT PAGE
# =====================================
@app.get("/monitor-page", response_class=HTMLResponse)
def monitor_equipment_page(request: Request, page: int = 1, db: Session = Depends(get_db)):
    per_page = 10

    all_equipments = db.query(Equipment).options(
        joinedload(Equipment.location),
        joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
    ).all()

    equipment_with_status = [
        {'equipment': eq, 'status': eq.realtime_status}
        for eq in all_equipments
    ]

    total = len(equipment_with_status)
    available = sum(1 for e in equipment_with_status if e['status'] == 'Available')
    inuse = sum(1 for e in equipment_with_status if e['status'] == 'In Use')
    maintenance = sum(1 for e in equipment_with_status if e['status'] == 'Under Maintenance')

    start_idx = (page - 1) * per_page
    paginated_equipments = equipment_with_status[start_idx:start_idx + per_page]
    total_pages = (total + per_page - 1) // per_page

    class EquipmentWithStatus:
        def __init__(self, equipment, status):
            self.id = equipment.id
            self.name = equipment.name
            self.brand = equipment.brand
            self.category = equipment.category
            self.usage_hours = equipment.usage_hours or 1
            self.current_usage_hours = equipment.current_usage_hours or 0.0
            self.location = equipment.location
            self.status = status

    equipments = [EquipmentWithStatus(e['equipment'], e['status']) for e in paginated_equipments]

    return templates.TemplateResponse("monitor.html", {
        "request": request,
        "equipments": equipments,
        "page": page,
        "total_pages": total_pages,
        "total": total,
        "available": available,
        "inuse": inuse,
        "maintenance": maintenance
    })


# =====================================
# REDIRECT
# =====================================
@app.get("/dashboard", response_class=RedirectResponse)
def dashboard_redirect():
    return RedirectResponse(url="/", status_code=303)


# =====================================
# MAINTENANCE STATUS API
# =====================================
@app.get("/api/maintenance/status")
def api_maintenance_status(db: Session = Depends(get_db)):
    all_eq = db.query(Equipment).options(
        joinedload(Equipment.location),
        joinedload(Equipment.bookings).joinedload(BookingEquipment.booking)
    ).all()

    available_list, under_maint_list, needs_maint_list = [], [], []

    for eq in all_eq:
        eq_dict = {
            "id": eq.id,
            "name": eq.name,
            "brand": eq.brand or "",
            "category": eq.category,
            "ward": eq.location.ward if eq.location else "",
            "usage_hours": int(eq.current_usage_hours or 0),
            "usage_limit": eq.usage_hours or 1,
            "status": eq.realtime_status,
            "maintenance_date": ""
        }
        if eq.status == "Under Maintenance":
            under_maint_list.append(eq_dict)
        elif (eq.current_usage_hours or 0) >= (eq.usage_hours or 1):
            needs_maint_list.append(eq_dict)
        else:
            available_list.append(eq_dict)

    return JSONResponse({
        "success": True,
        "total_equipment": len(all_eq),
        "available": len(available_list),
        "needs_maintenance": len(needs_maint_list),
        "under_maintenance": len(under_maint_list),
        "equipment": {
            "available": available_list,
            "under_maintenance": under_maint_list,
            "needs_maintenance": needs_maint_list
        }
    })


@app.post("/api/equipment/{equipment_id}/schedule-maintenance")
def schedule_maintenance(equipment_id: int, maintenance_date: str = Form(None), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if eq:
        eq.status = "Under Maintenance"
        db.commit()
    return JSONResponse({"success": True})


@app.post("/api/equipment/{equipment_id}/complete-maintenance")
def complete_maintenance(equipment_id: int, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if eq:
        eq.status = "Available"
        eq.current_usage_hours = 0.0
        db.commit()
    return JSONResponse({"success": True})


@app.post("/equipment-location-details")
def eq_location_details(payload: dict = Body(...), db: Session = Depends(get_db)):
    eq_ids = payload.get("equipment_ids", [])
    data = []
    for eq_id in eq_ids:
        eq = db.query(Equipment).options(joinedload(Equipment.location)).filter(Equipment.id == eq_id).first()
        if eq:
            data.append({
                "id": eq.id,
                "name": eq.name,
                "brand": eq.brand or "",
                "is_portable": eq.is_portable,
                "current_location": {
                    "ward": eq.location.ward if eq.location else "",
                    "floor": eq.location.floor if eq.location else "",
                    "room_no": eq.location.room_no if eq.location else ""
                }
            })
    return JSONResponse({"success": True, "data": data})


# =====================================
# DOCTOR DASHBOARD
# =====================================
@app.get("/doctor-dashboard", response_class=HTMLResponse)
def doctor_dashboard(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id:
        return RedirectResponse(url="/", status_code=303)

    bookings = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment)
    ).filter(Booking.user_id == user_id).order_by(Booking.start_time.desc()).limit(3).all()

    bookings_data = []
    for b in bookings:
        bookings_data.append({
            "id": f"REQ-{b.id:04d}",
            "purpose": b.purpose,
            "status": b.status,
            "priority": b.priority,
            "date": b.booking_date.strftime("%Y-%m-%d") if b.booking_date else "",
            "startTime": b.start_time.strftime("%H:%M") if b.start_time else "",
            "endTime": b.end_time.strftime("%H:%M") if b.end_time else "",
            "doctor": b.doctor_name,
            "location": b.notes or "Various",
            "equipment": [be.equipment.name for be in b.equipments if be.equipment]
        })

    total_bookings = db.query(Booking).filter(Booking.user_id == user_id).count()

    return templates.TemplateResponse("doctor-dashboard.html", {
        "request": request,
        "username": username,
        "role": role,
        "bookings_json": json.dumps(bookings_data),
        "total_bookings": total_bookings
    })


# =====================================
# REQUEST BOOKING PAGE (DOCTOR)
# =====================================
@app.get("/request-booking", response_class=HTMLResponse)
def request_booking_page(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id:
        return RedirectResponse(url="/", status_code=303)

    equipment_list = db.query(Equipment).options(joinedload(Equipment.location)).all()

    equipment_data = []
    for eq in equipment_list:
        equipment_data.append({
            "id": eq.id,
            "name": eq.name,
            "category": eq.category,
            "brand": eq.brand or "",
            "status": eq.realtime_status,
            "is_portable": eq.is_portable,
            "ward": eq.location.ward if eq.location else "Unknown"
        })

    return templates.TemplateResponse("request-booking.html", {
        "request": request,
        "username": username,
        "role": role,
        "equipment_json": json.dumps(equipment_data)
    })


# =====================================
# MY BOOKINGS PAGE (DOCTOR)
# =====================================
@app.get("/my-bookings", response_class=HTMLResponse)
def my_bookings_page(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    username = request.session.get("username")

    if not user_id:
        return RedirectResponse(url="/", status_code=303)

    bookings = db.query(Booking).options(
        joinedload(Booking.equipments).joinedload(BookingEquipment.equipment)
    ).filter(Booking.user_id == user_id).order_by(Booking.start_time.desc()).all()

    bookings_data = []
    for b in bookings:
        bookings_data.append({
            "id": f"REQ-{b.id:04d}",
            "purpose": b.purpose,
            "status": b.status,
            "priority": b.priority,
            "date": b.booking_date.strftime("%Y-%m-%d") if b.booking_date else "",
            "startTime": b.start_time.strftime("%H:%M") if b.start_time else "",
            "endTime": b.end_time.strftime("%H:%M") if b.end_time else "",
            "doctor": b.doctor_name,
            "location": b.notes or "Various",
            "equipment": [be.equipment.name for be in b.equipments if be.equipment]
        })

    return templates.TemplateResponse("my-bookings.html", {
        "request": request,
        "username": username,
        "role": role,
        "bookings_json": json.dumps(bookings_data)
    })



if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)


