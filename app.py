from flask import Flask, request, jsonify, session
from flask_cors import CORS
from datetime import datetime, timezone, timedelta
import json
import uuid
import os
import hashlib
import secrets

# Initialize Flask app for Vercel
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# Enable CORS for all routes
CORS(app, supports_credentials=True)

# In-memory storage (for demo - use external database in production)
products_db = [
    {"id": 1, "name": "Joggers", "price": 2999, "stock": 50, "image": "👖"},
    {"id": 2, "name": "Polo Gym Shirts", "price": 3499, "stock": 30, "image": "👔"},
    {"id": 3, "name": "Hoodies & Sweatshirts", "price": 4199, "stock": 25, "image": "🧥"},
    {"id": 4, "name": "T-Shirts", "price": 3799, "stock": 20, "image": "👕"},
    {"id": 5, "name": "Gym Shorts", "price": 2499, "stock": 40, "image": "🩳"},
    {"id": 6, "name": "Sports Bras", "price": 5999, "stock": 15, "image": "🎽"}
]

# In-memory storage for users, cart and orders
users_db = {}  # Store users by email
sessions_db = {}  # Store active sessions
cart_sessions = {}
orders_db = {}

# Helper function to hash passwords
def hash_password(password):
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

# Helper function to generate session token
def generate_session_token():
    """Generate a secure random session token"""
    return secrets.token_urlsafe(32)

@app.route('/')
def home():
    """API root endpoint"""
    return jsonify({
        'message': 'SharpGaze E-commerce API is running!',
        'status': 'success',
        'endpoints': {
            'auth': {
                'register': '/api/auth/register',
                'login': '/api/auth/login',
                'logout': '/api/auth/logout',
                'check': '/api/auth/check'
            },
            'products': '/api/products',
            'search': '/api/search',
            'cart': '/api/cart',
            'checkout': '/api/checkout',
            'orders': '/api/orders',
            'health': '/api/health'
        }
    })

# ========== AUTHENTICATION ENDPOINTS ==========

@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register a new user"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Validate required fields
        required_fields = ['name', 'email', 'password']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'success': False, 'error': f'{field} is required'}), 400
        
        email = data['email'].lower().strip()
        name = data['name'].strip()
        password = data['password']
        mobile = data.get('mobile', '').strip()
        
        # Check if user already exists
        if email in users_db:
            return jsonify({'success': False, 'error': 'Email already registered'}), 400
        
        # Validate email format (basic validation)
        if '@' not in email or '.' not in email:
            return jsonify({'success': False, 'error': 'Invalid email format'}), 400
        
        # Validate password length
        if len(password) < 6:
            return jsonify({'success': False, 'error': 'Password must be at least 6 characters'}), 400
        
        # Create new user
        user_id = str(uuid.uuid4())
        users_db[email] = {
            'id': user_id,
            'name': name,
            'email': email,
            'password': hash_password(password),
            'mobile': mobile,
            'created_at': datetime.now(timezone.utc).isoformat(),
            'orders': []
        }
        
        return jsonify({
            'success': True,
            'message': 'Registration successful! Please login.',
            'user_id': user_id
        }), 201
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login user"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        email = data.get('email', '').lower().strip()
        password = data.get('password', '')
        
        if not email or not password:
            return jsonify({'success': False, 'error': 'Email and password are required'}), 400
        
        # Check if user exists
        user = users_db.get(email)
        if not user:
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        
        # Verify password
        if user['password'] != hash_password(password):
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        
        # Create session
        session_id = generate_session_token()
        sessions_db[session_id] = {
            'user_id': user['id'],
            'email': user['email'],
            'name': user['name'],
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        return jsonify({
            'success': True,
            'message': 'Login successful!',
            'session_id': session_id,
            'user': {
                'id': user['id'],
                'name': user['name'],
                'email': user['email']
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """Logout user"""
    try:
        session_id = request.headers.get('Session-ID') or request.get_json().get('session_id')
        
        if session_id and session_id in sessions_db:
            del sessions_db[session_id]
            return jsonify({'success': True, 'message': 'Logged out successfully'})
        
        return jsonify({'success': True, 'message': 'Already logged out'})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/auth/check', methods=['GET'])
def check_auth():
    """Check if session is valid"""
    try:
        session_id = request.headers.get('Session-ID')
        
        if session_id and session_id in sessions_db:
            session_data = sessions_db[session_id]
            return jsonify({
                'success': True,
                'authenticated': True,
                'user': {
                    'name': session_data['name'],
                    'email': session_data['email']
                }
            })
        
        return jsonify({'success': True, 'authenticated': False})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== SEARCH ENDPOINT ==========

@app.route('/api/search', methods=['GET'])
def search_products():
    """Search products"""
    try:
        query = request.args.get('q', '').lower()
        
        if not query or len(query) < 2:
            return jsonify({'success': True, 'results': products_db})
        
        # Filter products by name
        results = [
            p for p in products_db 
            if query in p['name'].lower()
        ]
        
        return jsonify({
            'success': True,
            'query': query,
            'results': results,
            'count': len(results)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== PRODUCT ENDPOINTS ==========

@app.route('/api/products', methods=['GET'])
def get_products():
    """Get all products"""
    return jsonify({
        'success': True,
        'products': products_db,
        'count': len(products_db)
    })

@app.route('/api/products/<int:product_id>', methods=['GET'])
def get_product(product_id):
    """Get a specific product"""
    product = next((p for p in products_db if p['id'] == product_id), None)
    if product:
        return jsonify({'success': True, 'product': product})
    return jsonify({'success': False, 'error': 'Product not found'}), 404

# ========== CART ENDPOINTS ==========

@app.route('/api/cart', methods=['POST'])
def update_cart():
    """Update cart session"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Get session ID from header or generate new one
        session_id = request.headers.get('Session-ID') or data.get('session_id', str(uuid.uuid4()))
        cart_data = data.get('cart', [])
        
        # Store cart in memory
        cart_sessions[session_id] = {
            'cart': cart_data,
            'updated_at': datetime.now(timezone.utc).isoformat()
        }
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'message': 'Cart updated successfully',
            'cart': cart_data
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/cart/<session_id>', methods=['GET'])
def get_cart(session_id):
    """Get cart for session"""
    cart_session = cart_sessions.get(session_id)
    if cart_session:
        return jsonify({
            'success': True,
            'cart': cart_session['cart'],
            'session_id': session_id
        })
    return jsonify({'success': True, 'cart': [], 'session_id': session_id})

# ========== CHECKOUT ENDPOINT ==========

@app.route('/api/checkout', methods=['POST'])
def checkout():
    """Process checkout"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
            
        items = data.get('items', [])
        total = data.get('total', 0)
        
        # Get user session if available
        session_id = request.headers.get('Session-ID') or data.get('session_id')
        user_info = None
        
        if session_id and session_id in sessions_db:
            session_data = sessions_db[session_id]
            user_email = session_data['email']
            user_info = users_db.get(user_email)
        
        if not items:
            return jsonify({'success': False, 'error': 'Cart is empty'}), 400
        
        # Generate order ID
        order_id = f"SG{datetime.now().strftime('%Y%m%d')}{str(uuid.uuid4())[:8].upper()}"
        
        # Validate stock and calculate total
        calculated_total = 0
        order_items = []
        
        for item in items:
            product = next((p for p in products_db if p['id'] == item['id']), None)
            if not product:
                return jsonify({'success': False, 'error': f'Product {item["id"]} not found'}), 400
            
            if product['stock'] < item['quantity']:
                return jsonify({
                    'success': False, 
                    'error': f'Insufficient stock for {product["name"]}. Available: {product["stock"]}'
                }), 400
            
            item_total = product['price'] * item['quantity']
            calculated_total += item_total
            
            order_items.append({
                'product_id': product['id'],
                'product_name': product['name'],
                'price': product['price'],
                'quantity': item['quantity'],
                'total': item_total
            })
            
            # Update stock
            product['stock'] -= item['quantity']
        
        # Create order
        order = {
            'order_id': order_id,
            'items': order_items,
            'customer_email': user_info['email'] if user_info else data.get('email', ''),
            'customer_name': user_info['name'] if user_info else data.get('name', ''),
            'customer_phone': user_info['mobile'] if user_info else data.get('phone', ''),
            'total_amount': calculated_total,
            'status': 'confirmed',
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        # Store order
        orders_db[order_id] = order
        
        # Add order to user's order history if logged in
        if user_info:
            user_info['orders'].append(order_id)
        
        # Clear cart
        if session_id in cart_sessions:
            cart_sessions[session_id] = {'cart': [], 'updated_at': datetime.now(timezone.utc).isoformat()}
        
        return jsonify({
            'success': True,
            'order_id': order_id,
            'message': 'Order placed successfully!',
            'order': order,
            'total': calculated_total
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== ORDER ENDPOINTS ==========

@app.route('/api/orders', methods=['GET'])
def get_orders():
    """Get orders (for logged in user or all for admin)"""
    try:
        # Check if user is logged in
        session_id = request.headers.get('Session-ID')
        
        if session_id and session_id in sessions_db:
            session_data = sessions_db[session_id]
            user_email = session_data['email']
            user = users_db.get(user_email)
            
            if user:
                # Get user's orders
                user_orders = [orders_db[order_id] for order_id in user['orders'] if order_id in orders_db]
                user_orders.sort(key=lambda x: x['created_at'], reverse=True)
                
                return jsonify({
                    'success': True,
                    'orders': user_orders,
                    'count': len(user_orders)
                })
        
        # Return all orders (admin view - in production, add admin check)
        orders_list = list(orders_db.values())
        orders_list.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            'success': True,
            'orders': orders_list,
            'count': len(orders_list)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/orders/<order_id>', methods=['GET'])
def get_order(order_id):
    """Get specific order details"""
    order = orders_db.get(order_id)
    if order:
        return jsonify({'success': True, 'order': order})
    return jsonify({'success': False, 'error': 'Order not found'}), 404

# ========== ADMIN ENDPOINTS ==========

@app.route('/api/admin/users', methods=['GET'])
def get_all_users():
    """Get all registered users (admin endpoint)"""
    users_list = [
        {
            'id': user['id'],
            'name': user['name'],
            'email': user['email'],
            'mobile': user['mobile'],
            'created_at': user['created_at'],
            'orders_count': len(user['orders'])
        }
        for user in users_db.values()
    ]
    
    return jsonify({
        'success': True,
        'users': users_list,
        'count': len(users_list)
    })

@app.route('/api/admin/stats', methods=['GET'])
def get_stats():
    """Get system statistics"""
    return jsonify({
        'success': True,
        'stats': {
            'total_users': len(users_db),
            'active_sessions': len(sessions_db),
            'total_products': len(products_db),
            'total_orders': len(orders_db),
            'active_carts': len(cart_sessions)
        }
    })

# ========== HEALTH CHECK ==========

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'version': '2.0.0',
        'stats': {
            'users_count': len(users_db),
            'products_count': len(products_db),
            'orders_count': len(orders_db),
            'sessions_count': len(sessions_db),
            'cart_sessions': len(cart_sessions)
        }
    })

# Handle CORS preflight requests
@app.before_request
def handle_preflight():
    if request.method == "OPTIONS":
        response = jsonify({'success': True})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add('Access-Control-Allow-Headers', "*")
        response.headers.add('Access-Control-Allow-Methods', "*")
        return response

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'success': False, 'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'success': False, 'error': 'Internal server error'}), 500

# Vercel requires this to be the default export
if __name__ == '__main__':
    app.run(debug=True, port=5000)

# For Vercel deployment
def handler(request):
    return app(request)