"""PetCare Clinic - a deliberately "legacy-style" monolith.

Legacy traits (on purpose, these are what we migrate/modernize later):
  * MySQL runs on the same server (localhost)
  * Pet photos are stored on the local disk (UPLOAD_DIR)
  * Config comes from a single .env file on the server
  * Runs as one process on one VM (no horizontal scaling: state lives on disk)
"""
import os
import uuid

import pymysql
import pymysql.cursors
from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, url_for)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-me")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB uploads

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "petcare"),
    "password": os.getenv("DB_PASSWORD", "petcare"),
    "database": os.getenv("DB_NAME", "petcare"),
    "cursorclass": pymysql.cursors.DictCursor,
    "autocommit": True,
}
UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "uploads"))
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif"}


def get_db():
    return pymysql.connect(**DB_CONFIG)


def query(sql, args=None, one=False, write=False):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args or ())
            if write:
                return cur.lastrowid
            return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()


# ----------------------------------------------------------------- health
@app.route("/health")
def health():
    try:
        query("SELECT 1", one=True)
        return {"status": "ok", "db": "up"}, 200
    except Exception as exc:  # noqa: BLE001
        return {"status": "degraded", "db": str(exc)}, 503


# ----------------------------------------------------------------- owners
@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    if q:
        owners = query(
            "SELECT * FROM owners WHERE last_name LIKE %s OR first_name LIKE %s "
            "ORDER BY last_name", (f"%{q}%", f"%{q}%"))
    else:
        owners = query("SELECT * FROM owners ORDER BY last_name")
    return render_template("index.html", owners=owners, q=q)


@app.route("/owners/new", methods=["GET", "POST"])
def owner_new():
    if request.method == "POST":
        f = request.form
        if not f.get("first_name") or not f.get("last_name"):
            flash("First and last name are required.")
            return render_template("owner_form.html"), 400
        oid = query(
            "INSERT INTO owners (first_name, last_name, phone, city) VALUES (%s,%s,%s,%s)",
            (f["first_name"], f["last_name"], f.get("phone"), f.get("city")), write=True)
        return redirect(url_for("owner_detail", owner_id=oid))
    return render_template("owner_form.html")


@app.route("/owners/<int:owner_id>")
def owner_detail(owner_id):
    owner = query("SELECT * FROM owners WHERE id=%s", (owner_id,), one=True)
    if not owner:
        abort(404)
    pets = query("SELECT * FROM pets WHERE owner_id=%s ORDER BY name", (owner_id,))
    return render_template("owner_detail.html", owner=owner, pets=pets)


# ------------------------------------------------------------------- pets
@app.route("/owners/<int:owner_id>/pets/new", methods=["GET", "POST"])
def pet_new(owner_id):
    owner = query("SELECT * FROM owners WHERE id=%s", (owner_id,), one=True)
    if not owner:
        abort(404)
    if request.method == "POST":
        f = request.form
        if not f.get("name"):
            flash("Pet name is required.")
            return render_template("pet_form.html", owner=owner), 400
        photo_name = None
        photo = request.files.get("photo")
        if photo and photo.filename:
            ext = photo.filename.rsplit(".", 1)[-1].lower()
            if ext not in ALLOWED_EXT:
                flash("Photo must be png/jpg/gif.")
                return render_template("pet_form.html", owner=owner), 400
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            photo_name = f"{uuid.uuid4().hex}_{secure_filename(photo.filename)}"
            photo.save(os.path.join(UPLOAD_DIR, photo_name))  # LEGACY: local disk
        pid = query(
            "INSERT INTO pets (owner_id, name, species, birth_date, photo) "
            "VALUES (%s,%s,%s,%s,%s)",
            (owner_id, f["name"], f.get("species", "dog"),
             f.get("birth_date") or None, photo_name), write=True)
        return redirect(url_for("pet_detail", pet_id=pid))
    return render_template("pet_form.html", owner=owner)


@app.route("/pets/<int:pet_id>")
def pet_detail(pet_id):
    pet = query("SELECT p.*, o.first_name, o.last_name FROM pets p "
                "JOIN owners o ON o.id=p.owner_id WHERE p.id=%s", (pet_id,), one=True)
    if not pet:
        abort(404)
    visits = query("SELECT * FROM visits WHERE pet_id=%s ORDER BY visit_date DESC", (pet_id,))
    return render_template("pet_detail.html", pet=pet, visits=visits)


@app.route("/pets/<int:pet_id>/visits/new", methods=["POST"])
def visit_new(pet_id):
    if not query("SELECT id FROM pets WHERE id=%s", (pet_id,), one=True):
        abort(404)
    f = request.form
    if not f.get("visit_date") or not f.get("description"):
        flash("Visit date and description are required.")
        return redirect(url_for("pet_detail", pet_id=pet_id))
    query("INSERT INTO visits (pet_id, visit_date, description) VALUES (%s,%s,%s)",
          (pet_id, f["visit_date"], f["description"]), write=True)
    return redirect(url_for("pet_detail", pet_id=pet_id))


@app.route("/uploads/<path:filename>")
def uploads(filename):
    return send_from_directory(UPLOAD_DIR, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
