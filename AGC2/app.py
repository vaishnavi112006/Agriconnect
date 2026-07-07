from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import random
from sqlalchemy import or_

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:root@localhost/farmer_customer_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/videos', exist_ok=True)

# Add custom nl2br filter
@app.template_filter('nl2br')
def nl2br(value):
    return value.replace('\n', '<br>')

# Add route to serve video files with correct MIME type
@app.route('/static/videos/<path:filename>')
def serve_video(filename):
    return send_from_directory('static/videos', filename, mimetype='video/mp4')

# Allowed file extensions
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Initialize SQLAlchemy
db = SQLAlchemy()
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Order statuses
ORDER_STATUSES = [
    'Order Confirmed',
    'Processing',
    'Out for Delivery',
    'Delivered',
    'Cancelled'
]

# Database Models
class User(UserMixin, db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(15), nullable=False)
    location = db.Column(db.String(200), nullable=False, default='Not specified')
    user_type = db.Column(db.String(20), nullable=False, default='customer')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    vegetables = db.relationship('Vegetable', backref='farmer', lazy=True)
    orders = db.relationship('Order', backref='customer', lazy=True)
    reviews_given = db.relationship('Review', foreign_keys='Review.customer_id', backref='customer', lazy=True)
    reviews_received = db.relationship('Review', foreign_keys='Review.farmer_id', backref='farmer', lazy=True)
    cart = db.relationship('Cart', backref='user', uselist=False, lazy=True)

class Vegetable(db.Model):
    __tablename__ = 'vegetable'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, nullable=False)
    farmer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    description = db.Column(db.Text)
    image_filename = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    orders = db.relationship('Order', backref='vegetable', lazy=True)
    reviews = db.relationship('Review', backref='vegetable', lazy=True)

    @property
    def image_url(self):
        if self.image_filename:
            return url_for('static', filename=f'uploads/{self.image_filename}')
        return url_for('static', filename='default_vegetable.jpg')

class Order(db.Model):
    __tablename__ = 'order'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    vegetable_id = db.Column(db.Integer, db.ForeignKey('vegetable.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='Order Confirmed')
    cancellation_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    review = db.relationship('Review', backref='order', uselist=False)

class Review(db.Model):
    __tablename__ = 'review'
    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    vegetable_id = db.Column(db.Integer, db.ForeignKey('vegetable.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CartItem(db.Model):
    __tablename__ = 'cart_item'
    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('cart.id'), nullable=False)
    vegetable_id = db.Column(db.Integer, db.ForeignKey('vegetable.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    vegetable = db.relationship('Vegetable', backref='cart_items')

class Cart(db.Model):
    __tablename__ = 'cart'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('CartItem', backref='cart', lazy=True, cascade='all, delete-orphan')

class ChatMessage(db.Model):
    __tablename__ = 'chat_message'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='chat_messages')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        name = request.form.get('name')
        mobile = request.form.get('mobile')
        location = request.form.get('location')
        user_type = request.form.get('user_type')

        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'danger')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)
        new_user = User(
            email=email, 
            password=hashed_password, 
            name=name, 
            mobile=mobile, 
            location=location,
            user_type=user_type
        )
        db.session.add(new_user)
        db.session.commit()

        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            if user.user_type == 'farmer':
                return redirect(url_for('farmer_dashboard'))
            else:
                return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid email or password!', 'danger')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/farmer/dashboard')
@login_required
def farmer_dashboard():
    if current_user.user_type != 'farmer':
        flash('Access denied. Farmers only.', 'danger')
        return redirect(url_for('home'))
    
    # Get farmer's vegetables
    vegetables = Vegetable.query.filter_by(farmer_id=current_user.id).all()
    
    # Get orders for farmer's vegetables
    orders = Order.query.join(Vegetable).filter(Vegetable.farmer_id == current_user.id).all()
    
    # Get reviews for farmer's vegetables
    reviews = Review.query.join(Order).join(Vegetable).filter(Vegetable.farmer_id == current_user.id).all()
    
    return render_template('farmer_dashboard.html', 
                         vegetables=vegetables, 
                         orders=orders, 
                         reviews=reviews)

@app.route('/customer/dashboard')
@login_required
def customer_dashboard():
    if current_user.user_type != 'customer':
        flash('Access denied. Customers only.', 'danger')
        return redirect(url_for('home'))
    
    # Get search parameters
    search_query = request.args.get('search', '').strip()
    filter_type = request.args.get('filter', 'all')
    
    # Get all vegetables for the main section
    all_vegetables = Vegetable.query.all()
    
    # Initialize search results
    search_vegetables = []
    search_farmers = []
    
    # Apply search if query exists
    if search_query:
        if filter_type != 'farmers':
            search_vegetables = Vegetable.query.filter(
                or_(
                    Vegetable.name.ilike(f'%{search_query}%'),
                    Vegetable.description.ilike(f'%{search_query}%')
                )
            ).all()
        
        if filter_type != 'vegetables':
            search_farmers = User.query.filter_by(user_type='farmer').filter(
                or_(
                    User.name.ilike(f'%{search_query}%'),
                    User.location.ilike(f'%{search_query}%')
                )
            ).all()
    
    # Get user's orders and reviews
    orders = Order.query.filter_by(customer_id=current_user.id).all()
    reviews = Review.query.filter_by(customer_id=current_user.id).all()
    
    return render_template('customer_dashboard.html', 
                         vegetables=all_vegetables,  # All vegetables for main section
                         search_vegetables=search_vegetables,  # Search results for vegetables
                         search_farmers=search_farmers,  # Search results for farmers
                         orders=orders,
                         reviews=reviews)

@app.route('/add_vegetable', methods=['POST'])
@login_required
def add_vegetable():
    if current_user.user_type != 'farmer':
        return redirect(url_for('home'))
    
    name = request.form.get('name')
    price = float(request.form.get('price'))
    stock = int(request.form.get('stock'))
    description = request.form.get('description')
    
    # Handle image upload
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Add timestamp to filename to make it unique
            filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_filename = filename
    
    new_vegetable = Vegetable(
        name=name,
        price=price,
        stock=stock,
        description=description,
        farmer_id=current_user.id,
        image_filename=image_filename
    )
    
    db.session.add(new_vegetable)
    db.session.commit()
    
    flash('Vegetable added successfully!', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/update_vegetable/<int:id>', methods=['POST'])
@login_required
def update_vegetable(id):
    vegetable = Vegetable.query.get_or_404(id)
    
    if vegetable.farmer_id != current_user.id:
        flash('You are not authorized to update this vegetable.', 'danger')
        return redirect(url_for('farmer_dashboard'))
    
    vegetable.name = request.form.get('name')
    vegetable.price = float(request.form.get('price'))
    vegetable.stock = int(request.form.get('stock'))
    vegetable.description = request.form.get('description')
    
    # Handle image update
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            # Delete old image if it exists
            if vegetable.image_filename:
                old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], vegetable.image_filename)
                if os.path.exists(old_image_path):
                    os.remove(old_image_path)
            
            filename = secure_filename(file.filename)
            filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            vegetable.image_filename = filename
    
    db.session.commit()
    flash('Vegetable updated successfully!', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/delete_vegetable/<int:id>')
@login_required
def delete_vegetable(id):
    vegetable = Vegetable.query.get_or_404(id)
    
    if vegetable.farmer_id != current_user.id:
        flash('You are not authorized to delete this vegetable.', 'danger')
        return redirect(url_for('farmer_dashboard'))
    
    db.session.delete(vegetable)
    db.session.commit()
    flash('Vegetable deleted successfully!', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/place_order', methods=['POST'])
@login_required
def place_order():
    if current_user.user_type != 'customer':
        return redirect(url_for('home'))
    
    vegetable_id = request.form.get('vegetable_id')
    quantity = int(request.form.get('quantity'))
    
    vegetable = Vegetable.query.get_or_404(vegetable_id)
    
    if quantity > vegetable.stock:
        flash('Not enough stock available!', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    total_price = vegetable.price * quantity
    
    # Create new order with initial status as 'Order Confirmed'
    order = Order(
        customer_id=current_user.id,
        vegetable_id=vegetable_id,
        quantity=quantity,
        total_price=total_price,
        status='Order Confirmed'
    )
    
    # Update vegetable stock
    vegetable.stock -= quantity
    
    db.session.add(order)
    db.session.commit()
    
    flash('Order placed successfully!', 'success')
    return redirect(url_for('customer_dashboard'))

@app.route('/cancel_order/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    # Check if the order belongs to the current user
    if order.customer_id != current_user.id:
        flash('You are not authorized to cancel this order.', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    # Check if order can be cancelled (only before 'Out for Delivery')
    if order.status in ['Out for Delivery', 'Delivered']:
        flash('Order cannot be cancelled at this stage.', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    # Get cancellation reason
    reason = request.form.get('reason', 'No reason provided')
    
    # Update order status and restore stock
    order.status = 'Cancelled'
    order.cancellation_reason = reason
    vegetable = Vegetable.query.get(order.vegetable_id)
    vegetable.stock += order.quantity
    
    # Create a notification for the farmer
    notification = f"Order #{order.id} has been cancelled by {current_user.name}. Reason: {reason}"
    flash(notification, 'info')
    
    db.session.commit()
    flash('Order cancelled successfully!', 'success')
    return redirect(url_for('customer_dashboard'))

@app.route('/add_review/<int:order_id>', methods=['POST'])
@login_required
def add_review(order_id):
    if current_user.user_type != 'customer':
        return redirect(url_for('home'))
    
    order = Order.query.get_or_404(order_id)
    
    # Check if the order belongs to the current user and is delivered
    if order.customer_id != current_user.id or order.status != 'Delivered':
        flash('You can only review delivered orders!', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    # Check if review already exists
    if order.review:
        flash('You have already reviewed this order!', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    # Get form data
    rating = int(request.form.get('rating'))
    comment = request.form.get('comment')
    
    # Create new review
    review = Review(
        farmer_id=order.vegetable.farmer_id,
        customer_id=current_user.id,
        vegetable_id=order.vegetable_id,
        order_id=order_id,
        rating=rating,
        comment=comment
    )
    
    db.session.add(review)
    db.session.commit()
    
    flash('Review submitted successfully!', 'success')
    return redirect(url_for('customer_dashboard'))

@app.route('/update_order_status/<int:order_id>', methods=['POST'])
@login_required
def update_order_status(order_id):
    if current_user.user_type != 'farmer':
        return redirect(url_for('home'))
    
    order = Order.query.get_or_404(order_id)
    vegetable = Vegetable.query.get(order.vegetable_id)
    
    if vegetable.farmer_id != current_user.id:
        flash('You are not authorized to update this order.', 'danger')
        return redirect(url_for('farmer_dashboard'))
    
    new_status = request.form.get('status')
    if new_status in ORDER_STATUSES:
        order.status = new_status
        db.session.commit()
        flash('Order status updated successfully!', 'success')
    else:
        flash('Invalid status!', 'danger')
    
    return redirect(url_for('farmer_dashboard'))

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    current_user.name = request.form.get('name')
    current_user.email = request.form.get('email')
    current_user.mobile = request.form.get('mobile')
    current_user.location = request.form.get('location')  # Update location
    db.session.commit()
    flash('Profile updated successfully!', 'success')
    return redirect(url_for('farmer_dashboard' if current_user.user_type == 'farmer' else 'customer_dashboard'))

@app.route('/farmer/profile/<int:farmer_id>')
def farmer_profile(farmer_id):
    farmer = User.query.filter_by(id=farmer_id, user_type='farmer').first_or_404()
    return render_template('farmer_profile.html', farmer=farmer)

@app.route('/add_to_cart/<int:vegetable_id>', methods=['POST'])
@login_required
def add_to_cart(vegetable_id):
    if current_user.user_type != 'customer':
        flash('Only customers can add items to cart', 'danger')
        return redirect(url_for('home'))
    
    quantity = float(request.form.get('quantity', 1))
    vegetable = Vegetable.query.get_or_404(vegetable_id)
    
    if quantity > vegetable.stock:
        flash('Requested quantity exceeds available stock', 'danger')
        return redirect(url_for('farmer_profile', farmer_id=vegetable.farmer_id))
    
    # Get or create cart
    cart = Cart.query.filter_by(customer_id=current_user.id).first()
    if not cart:
        cart = Cart(customer_id=current_user.id)
        db.session.add(cart)
        db.session.flush()  # Get cart ID
    
    # Check if item already in cart
    cart_item = CartItem.query.filter_by(cart_id=cart.id, vegetable_id=vegetable_id).first()
    if cart_item:
        cart_item.quantity += quantity
    else:
        cart_item = CartItem(cart_id=cart.id, vegetable_id=vegetable_id, quantity=quantity)
        db.session.add(cart_item)
    
    db.session.commit()
    flash('Item added to cart successfully', 'success')
    return redirect(url_for('view_cart'))

@app.route('/cart')
@login_required
def view_cart():
    if current_user.user_type != 'customer':
        flash('Only customers can view cart', 'danger')
        return redirect(url_for('home'))
    
    cart = Cart.query.filter_by(customer_id=current_user.id).first()
    if not cart:
        cart = Cart(customer_id=current_user.id)
        db.session.add(cart)
        db.session.commit()
    
    # Group items by farmer
    farmer_items = {}
    total_amount = 0
    
    cart_items = CartItem.query.filter_by(cart_id=cart.id).all()
    for item in cart_items:
        farmer = item.vegetable.farmer
        if farmer.id not in farmer_items:
            farmer_items[farmer.id] = {
                'farmer': farmer,
                'items': [],
                'subtotal': 0
            }
        
        item_total = item.quantity * item.vegetable.price
        farmer_items[farmer.id]['items'].append({
            'vegetable': item.vegetable,
            'quantity': item.quantity,
            'total': item_total,
            'id': item.id
        })
        farmer_items[farmer.id]['subtotal'] += item_total
        total_amount += item_total
    
    return render_template('cart.html', farmer_items=farmer_items, total_amount=total_amount)

@app.route('/update_cart_item/<int:item_id>', methods=['POST'])
@login_required
def update_cart_item(item_id):
    if current_user.user_type != 'customer':
        flash('Only customers can update cart', 'danger')
        return redirect(url_for('home'))
    
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.cart.customer_id != current_user.id:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('home'))
    
    quantity = float(request.form.get('quantity', 1))
    if quantity > cart_item.vegetable.stock:
        flash('Requested quantity exceeds available stock', 'danger')
        return redirect(url_for('view_cart'))
    
    if quantity <= 0:
        db.session.delete(cart_item)
    else:
        cart_item.quantity = quantity
    
    db.session.commit()
    flash('Cart updated successfully', 'success')
    return redirect(url_for('view_cart'))

@app.route('/remove_cart_item/<int:item_id>', methods=['POST'])
@login_required
def remove_cart_item(item_id):
    if current_user.user_type != 'customer':
        flash('Only customers can remove items from cart', 'danger')
        return redirect(url_for('home'))
    
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.cart.customer_id != current_user.id:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('home'))
    
    db.session.delete(cart_item)
    db.session.commit()
    flash('Item removed from cart', 'success')
    return redirect(url_for('view_cart'))

@app.route('/place_cart_order', methods=['POST'])
@login_required
def place_cart_order():
    if current_user.user_type != 'customer':
        flash('Only customers can place orders', 'danger')
        return redirect(url_for('home'))
    
    cart = Cart.query.filter_by(customer_id=current_user.id).first()
    if not cart:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('view_cart'))
    
    cart_items = CartItem.query.filter_by(cart_id=cart.id).all()
    if not cart_items:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('view_cart'))
    
    # Group items by farmer for separate orders
    farmer_items = {}
    for item in cart_items:
        farmer_id = item.vegetable.farmer_id
        if farmer_id not in farmer_items:
            farmer_items[farmer_id] = []
        farmer_items[farmer_id].append(item)
    
    # Create orders for each farmer
    for farmer_id, items in farmer_items.items():
        total_amount = sum(item.quantity * item.vegetable.price for item in items)
        
        # Create a separate order for each vegetable
        for item in items:
            order = Order(
                customer_id=current_user.id,
                vegetable_id=item.vegetable_id,
                quantity=item.quantity,
                total_price=item.quantity * item.vegetable.price,
                status='Order Confirmed'
            )
            db.session.add(order)
            
            # Update stock
            item.vegetable.stock -= item.quantity
    
    # Clear the cart
    for item in cart_items:
        db.session.delete(item)
    
    db.session.commit()
    flash('Orders placed successfully!', 'success')
    return redirect(url_for('customer_dashboard'))

# AI Assistant and Video Guides Routes
@app.route('/farmer/assistant')
@login_required
def farmer_assistant():
    if current_user.user_type != 'farmer':
        flash('Access denied. Farmers only.', 'danger')
        return redirect(url_for('home'))
    
    # Get chat history for the current user
    chat_history = ChatMessage.query.filter_by(user_id=current_user.id).order_by(ChatMessage.created_at.desc()).all()
    return render_template('farmer_assistant.html', chat_history=chat_history)

@app.route('/farmer/ask_assistant', methods=['POST'])
@login_required
def ask_assistant():
    if current_user.user_type != 'farmer':
        return jsonify({'error': 'Access denied'}), 403
    
    message = request.form.get('message', '').strip().lower()
    if not message:
        return jsonify({'error': 'Message is required'}), 400
    
    # Predefined responses for common farmer queries
    responses = {
        'upload': {
            'text': 'To upload a vegetable:\n1. Go to your dashboard\n2. Click "Add New Vegetable"\n3. Fill in the details:\n   - Name of the vegetable\n   - Price per kg\n   - Available stock in kg\n   - Description (optional)\n4. Upload a clear image of your vegetable\n5. Click "Add Vegetable"\n\nTips:\n- Use high-quality images\n- Be accurate with stock quantities\n- Set competitive prices\n- Write detailed descriptions'
        },
        'price': {
            'text': 'Setting the right price:\n1. Research current market prices\n2. Consider your costs:\n   - Production costs\n   - Transportation costs\n   - Storage costs\n   - Labor costs\n3. Add a reasonable profit margin (15-30%)\n4. Consider factors:\n   - Seasonal demand\n   - Quality of produce\n   - Competition\n   - Location\n\nTips:\n- Start with competitive prices\n- Adjust based on demand\n- Consider bulk discounts\n- Monitor market trends'
        },
        'stock': {
            'text': 'Managing stock effectively:\n1. Regular inventory checks\n2. Update stock after each sale\n3. Set minimum stock alerts\n4. Plan for seasonal demand\n5. Monitor expiry dates\n\nBest practices:\n- Keep accurate records\n- First-in-first-out (FIFO)\n- Proper storage conditions\n- Regular quality checks\n- Backup suppliers'
        },
        'delivery': {
            'text': 'Efficient delivery management:\n1. Process orders promptly\n2. Pack vegetables carefully:\n   - Use appropriate packaging\n   - Maintain freshness\n   - Prevent damage\n3. Schedule deliveries efficiently\n4. Update order status regularly\n5. Handle customer communication\n\nTips:\n- Plan delivery routes\n- Track delivery status\n- Handle complaints promptly\n- Maintain delivery records'
        },
        'order': {
            'text': 'Managing orders effectively:\n1. Check new orders regularly\n2. Update order status promptly:\n   - Order Confirmed\n   - Processing\n   - Out for Delivery\n   - Delivered\n3. Process orders in sequence\n4. Communicate with customers\n5. Handle cancellations professionally\n\nBest practices:\n- Respond quickly to new orders\n- Keep customers informed\n- Maintain order records\n- Follow up after delivery'
        },
        'profit': {
            'text': 'Maximizing profits:\n1. Optimize pricing strategy\n2. Reduce waste and losses\n3. Efficient inventory management\n4. Build customer relationships\n5. Diversify your products\n\nTips:\n- Track expenses carefully\n- Analyze sales data\n- Offer seasonal specials\n- Consider value-added products'
        },
        'customer': {
            'text': 'Building customer relationships:\n1. Provide excellent service\n2. Maintain product quality\n3. Respond to feedback\n4. Offer loyalty programs\n5. Regular communication\n\nTips:\n- Be transparent about prices\n- Share farming practices\n- Offer personalized service\n- Build trust through consistency'
        },
        'quality': {
            'text': 'Maintaining product quality:\n1. Proper harvesting techniques\n2. Correct storage conditions\n3. Regular quality checks\n4. Proper packaging\n5. Quick delivery\n\nTips:\n- Monitor temperature\n- Check for damage\n- Maintain cleanliness\n- Follow food safety guidelines'
        },
        'marketing': {
            'text': 'Effective marketing strategies:\n1. Highlight product quality\n2. Share your farming story\n3. Use social media\n4. Offer promotions\n5. Build a brand\n\nTips:\n- Take good photos\n- Write engaging descriptions\n- Share farming updates\n- Engage with customers'
        }
    }
    
    # Check for specific keywords in the message
    response = None
    
    # First, check for exact matches
    for key, value in responses.items():
        if key in message:
            response = value['text']
            break
    
    # If no exact match, try to find the most relevant response
    if not response:
        # Count keyword matches
        keyword_matches = {}
        for key in responses.keys():
            if key in message:
                keyword_matches[key] = message.count(key)
        
        if keyword_matches:
            # Get the most matched keyword
            best_match = max(keyword_matches.items(), key=lambda x: x[1])[0]
            response = responses[best_match]['text']
        else:
            # Default response with suggestions
            response = "I can help you with various aspects of farming and selling vegetables. Here are some topics you can ask about:\n\n" + \
                      "1. Uploading vegetables to the platform\n" + \
                      "2. Setting competitive prices\n" + \
                      "3. Managing your stock effectively\n" + \
                      "4. Handling deliveries and orders\n" + \
                      "5. Maximizing profits\n" + \
                      "6. Building customer relationships\n" + \
                      "7. Maintaining product quality\n" + \
                      "8. Marketing your products\n\n" + \
                      "Please ask a specific question about any of these topics, and I'll provide detailed guidance."
    
    # Save the chat message
    chat_message = ChatMessage(
        user_id=current_user.id,
        message=message,
        response=response
    )
    db.session.add(chat_message)
    db.session.commit()
    
    return jsonify({
        'response': response
    })

@app.route('/farmer/guides')
@login_required
def farmer_guides():
    if current_user.user_type != 'farmer':
        flash('Access denied. Farmers only.', 'danger')
        return redirect(url_for('home'))
    
    guides = [
        {
            'title': 'How to Upload Vegetables',
            'description': 'Learn how to add new vegetables to your inventory',
            'video_url': '/static/videos/upload_guide.mp4'
        },
        {
            'title': 'Setting the Right Price',
            'description': 'Guidelines for pricing your vegetables competitively',
            'video_url': '/static/videos/pricing_guide.mp4'
        },
        {
            'title': 'Managing Stock',
            'description': 'Best practices for inventory management',
            'video_url': '/static/videos/stock_guide.mp4'
        },
        {
            'title': 'Handling Deliveries',
            'description': 'Tips for efficient order processing and delivery',
            'video_url': '/static/videos/delivery_guide.mp4'
        },
        {
            'title': 'How to Use Our Website',
            'description': 'A guide to navigating and using our platform',
            'video_url': '/static/videos/website_guide.mp4'
        }
    ]
    
    return render_template('farmer_guides.html', guides=guides)

if __name__ == '__main__':
    with app.app_context():
        # Only create tables if they don't exist
        db.create_all()
        print("Database tables checked/created successfully!")
    app.run(debug=True) 