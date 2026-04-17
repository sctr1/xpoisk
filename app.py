import os
from flask import Flask, request, jsonify, send_file, send_from_directory, abort
from flask_cors import CORS
from sqlalchemy import create_engine, Column, Integer, String, select
from sqlalchemy.orm import declarative_base, Session
import barcode
from barcode.writer import ImageWriter
import io
from werkzeug.utils import secure_filename

from config import Config

app = Flask(__name__, static_folder="static", static_url_path="/static")
CORS(app)

engine = create_engine(f"sqlite:///{Config.DB_PATH}", echo=False, future=True)
Base = declarative_base()

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    barcode = Column(String, nullable=False, unique=True)
    image = Column(String, nullable=True)

Base.metadata.create_all(engine)

def delete_product_image(image_filename):
    if image_filename:
        image_path = os.path.join(Config.IMAGES_DIR, image_filename)
        try:
            if os.path.exists(image_path):
                os.remove(image_path)
                print(f"Удален файл изображения: {image_filename}")
            else:
                print(f"Файл изображения не найден: {image_filename}")
        except Exception as e:
            print(f"Ошибка при удалении файла {image_filename}: {e}")

@app.get("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    with Session(engine) as session:
        if not q:
            return jsonify([])
        stmt = select(Product).where(Product.name.ilike(f"%{q}%")).limit(10)
        results = session.execute(stmt).scalars().all()
        return jsonify([
            {"id": p.id, "name": p.name, "barcode": p.barcode, "image": p.image}
            for p in results
        ])

@app.post("/api/add_product")
def api_add_product():
    name = request.form.get("name")
    barcode_value = request.form.get("barcode")
    image_file = request.files.get("image")
    if not name or not barcode_value:
        abort(400)

    filename = None
    if image_file and image_file.filename:
        filename = secure_filename(f"{barcode_value}.jpg")
        image_path = os.path.join(Config.IMAGES_DIR, filename)
        image_file.save(image_path)

    with Session(engine) as session:
        #проверка на задвоение товара
        existing_product = session.execute(
            select(Product).where(Product.barcode == barcode_value)
        ).scalar_one_or_none()
        
        if existing_product:
            #если товар есть удаляем его старое изображение
            delete_product_image(existing_product.image)
            #обновляем существующий товар
            existing_product.name = name
            existing_product.image = filename
        else:
            #создаем новый товар
            p = Product(name=name, barcode=barcode_value, image=filename)
            session.add(p)
        
        session.commit()
    return jsonify({"ok": True})

@app.post("/api/delete_product")
def api_delete_product():
    data = request.json
    pid = data.get("id")
    if not pid:
        abort(400)
    
    with Session(engine) as session:
        p = session.get(Product, pid)
        if not p:
            abort(404)
        #сохраняем имя файла изображения перед удалением товара
        image_filename = p.image
        #удаляем товар из бд
        session.delete(p)
        session.commit()
        #удаляем файл изображения после успешного удаления из базы
        if image_filename:
            delete_product_image(image_filename)
    
    return jsonify({"ok": True})

@app.get("/api/barcode_image/<barcode_value>")
def api_barcode_image(barcode_value):
    try:
        code = ''.join(filter(str.isdigit, barcode_value))
        if len(code) < 12:
            code = code.zfill(12)
        elif len(code) > 13:
            code = code[:13]

        ean_class = barcode.get_barcode_class('ean13')
        ean = ean_class(code, writer=ImageWriter())

        buffer = io.BytesIO()
        ean.write(buffer)
        buffer.seek(0)
        return send_file(buffer, mimetype="image/png", as_attachment=False)
    except Exception as e:
        print("Barcode generation error:", e)
        abort(400, "Invalid barcode")

@app.get("/images/<path:filename>")
def serve_image(filename):
    safe_path = os.path.join(Config.IMAGES_DIR, filename)
    if not os.path.exists(safe_path):
        abort(404)
    return send_file(safe_path)

@app.post("/api/check_secret")
def api_check_secret():
    data = request.json or {}
    code = data.get("code", "")
    return jsonify({"ok": Config.verify_password(code)})

@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.get("/auth")
def auth_page():
    return send_from_directory(app.static_folder, "auth.html")

@app.get("/admin")
def admin_page():
    return send_from_directory(app.static_folder, "admin.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)