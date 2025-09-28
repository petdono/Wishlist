from flask import Flask, render_template, request, redirect, url_for, jsonify, session
import json
from scraper import scrape_product_data
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from urllib.parse import urlparse
import os

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'wishlist.db')
os.makedirs(app.instance_path, exist_ok=True)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
migrate = Migrate(app, db)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    products = db.relationship('Product', backref='category', lazy=True)

    def __repr__(self):
        return f'<Category {self.name}>'

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)
    image = db.Column(db.String(200), nullable=True)
    url = db.Column(db.String(400), nullable=False)
    tags = db.Column(db.String(200), nullable=True)
    site = db.Column(db.String(50), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)

    def __repr__(self):
        return f'<Product {self.name}>'

with open('config.json') as config_file:
    config = json.load(config_file)

TAG_KEYWORDS = {
    "smart": ["smart", "intelligent"],
    "gaming": ["gaming", "rgb"],
    "wireless": ["wireless", "bluetooth"]
}

@app.context_processor
def inject_categories():
    categories = Category.query.all()
    return dict(categories=categories)

# ... (keep existing code until get_tags)

def get_tags(name):
    tags = []
    for tag, keywords in TAG_KEYWORDS.items():
        if any(keyword in name.lower() for keyword in keywords):
            tags.append(tag)
    return ",".join(tags)

def get_site_from_url(url):
    if not url:
        return None
    return urlparse(url).netloc

@app.route('/')
def index():
    query = Product.query
    
    tags = request.args.get('tags')
    min_price = request.args.get('min_price')
    max_price = request.args.get('max_price')
    site = request.args.get('site')

    if tags:
        tag_list = [tag.strip() for tag in tags.split(',')]
        for tag in tag_list:
            query = query.filter(Product.tags.contains(tag))
    
    if min_price:
        query = query.filter(Product.price >= float(min_price))
    
    if max_price:
        query = query.filter(Product.price <= float(max_price))

    if site:
        query = query.filter(Product.site.ilike(f'%{site}%'))

    products = query.all()
    return render_template('index.html', products=products)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == config['admin_username'] and password == config['admin_password']:
            session['admin'] = username
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error="Invalid credentials")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin', None)
    return redirect(url_for('index'))

@app.route('/admin/categories', methods=['GET', 'POST'])
def manage_categories():
    if session.get('admin') != config['admin_username']:
        return redirect(url_for('index'))

    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            name = request.form.get('name')
            if name and not Category.query.filter_by(name=name).first():
                new_category = Category(name=name)
                db.session.add(new_category)
                db.session.commit()
        elif action == 'edit':
            category_id = request.form.get('category_id')
            new_name = request.form.get('name')
            category = Category.query.get(category_id)
            if category and new_name and not Category.query.filter_by(name=new_name).first():
                category.name = new_name
                db.session.commit()
        elif action == 'delete':
            category_id = request.form.get('category_id')
            category = Category.query.get(category_id)
            if category:
                # Uncategorize products before deleting category
                for product in category.products:
                    product.category_id = None
                db.session.commit()
                db.session.delete(category)
                db.session.commit()
        return redirect(url_for('manage_categories'))

    categories = Category.query.all()
    return render_template('manage_categories.html', categories=categories)

@app.route('/add', methods=['GET', 'POST'])
def add_product():
    if session.get('admin') != config['admin_username']:
        return "Unauthorized", 401

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = float(request.form['price'])
        image = request.form['image']
        url = request.form['url']
        tags = request.form['tags']
        site = urlparse(url).hostname
        category_id = request.form.get('category')

        new_product = Product(name=name, description=description, price=price, image=image, url=url, tags=tags, site=site, category_id=category_id)
        db.session.add(new_product)
        db.session.commit()
        return redirect(url_for('index'))
    
    categories = Category.query.all()
    return render_template('add_product.html', categories=categories)

@app.route('/scrape', methods=['POST'])
def scrape():
    url = request.json.get('url')
    if not url:
        return jsonify({"error": "URL is required"}), 400
    
    try:
        data = scrape_product_data(url)
        if data:
            return jsonify(data)
        else:
            return jsonify({"error": "Unsupported website"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/product/<int:product_id>', methods=['GET', 'POST'])
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    product.tags = product.tags.split(',') if product.tags else []
    return render_template('product_detail.html', product=product)

@app.route('/edit-css', methods=['GET', 'POST'])
def edit_css():
    if session.get('admin') != config['admin_username']:
        return "Unauthorized", 401
        
    if request.method == 'POST':
        css_content = request.form.get('css')
        with open('static/css/style.css', 'w') as css_file:
            css_file.write(css_content)
        return redirect(url_for('index'))

    with open('static/css/style.css', 'r') as css_file:
        css_content = css_file.read()
    return render_template('edit_css.html', css_content=css_content)

@app.route('/delete/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    if session.get('admin') != config['admin_username']:
        return "Unauthorized", 401
    
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    return redirect(url_for('index'))

@app.cli.command("init-db")
def init_db_command():
    """Creates the database tables."""
    db.create_all()
    print("Initialized the database.")

if __name__ == '__main__':
    app.run(host="0.0.0.0")
