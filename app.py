import os
import json
import secrets
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, session

app = Flask(__name__)
app.secret_key = 'friendhub-2025-final-key'
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024
ALLOWED_EXTENSIONS = {'zip', 'jar', 'rar', 'mcworld', 'mcpack'}
ALLOWED_IMAGES = {'png', 'jpg', 'jpeg', 'gif'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_image(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGES

def read_users():
    users = []
    if os.path.exists('user.txt'):
        with open('user.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 4:
                        users.append({
                            'username': parts[0],
                            'email': parts[1],
                            'password': parts[2],
                            'stars': int(parts[3])
                        })
    return users

def write_users(users):
    with open('user.txt', 'w', encoding='utf-8') as f:
        for u in users:
            f.write(f"{u['username']}|{u['email']}|{u['password']}|{u['stars']}\n")

def get_user_by_login(login):
    users = read_users()
    for u in users:
        if u['username'] == login or u['email'] == login:
            return u
    return None

def get_user_by_username(username):
    users = read_users()
    for u in users:
        if u['username'] == username:
            return u
    return None

def save_user(username, email, password):
    users = read_users()
    if any(u['username'] == username or u['email'] == email for u in users):
        return False
    hashed = generate_password_hash(password)
    users.append({'username': username, 'email': email, 'password': hashed, 'stars': 5})
    write_users(users)
    return True

def update_user_stars(username, stars):
    users = read_users()
    for u in users:
        if u['username'] == username:
            u['stars'] = stars
            write_users(users)
            return True
    return False

def save_file(title, description, filename, category, price, author, cover=None, images=None):
    files = read_files()
    new_id = max([f['id'] for f in files], default=0) + 1
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_desc = description.replace('\n', '\\n').replace('|', '｜')
    safe_title = title.replace('\n', ' ').replace('|', '｜')
    cover_img = cover if cover else ''
    extra_imgs = json.dumps(images if images else [])
    with open('files.txt', 'a', encoding='utf-8') as f:
        f.write(f"{new_id}|{safe_title}|{safe_desc}|{filename}|{category}|{price}|{author}|{timestamp}|{cover_img}|{extra_imgs}\n")

def read_files():
    files = []
    if os.path.exists('files.txt'):
        with open('files.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) >= 10:
                        desc = parts[2].replace('\\n', '\n').replace('｜', '|')
                        title = parts[1].replace('｜', '|')
                        cover = parts[8] if len(parts) > 8 else ''
                        try:
                            images = json.loads(parts[9]) if len(parts) > 9 else []
                        except:
                            images = []
                        files.append({
                            'id': int(parts[0]),
                            'title': title,
                            'description': desc,
                            'filename': parts[3],
                            'category': parts[4],
                            'price': float(parts[5]),
                            'author': parts[6],
                            'timestamp': parts[7],
                            'cover': cover,
                            'images': images
                        })
    return files

def read_topics():
    topics = []
    if os.path.exists('topics.txt'):
        with open('topics.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 5:
                        topics.append({
                            'id': int(parts[0]),
                            'title': parts[1],
                            'author': parts[2],
                            'category': parts[3],
                            'created': parts[4]
                        })
    return topics

def save_topic(title, author, category):
    topics = read_topics()
    new_id = max([t['id'] for t in topics], default=0) + 1
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open('topics.txt', 'a', encoding='utf-8') as f:
        f.write(f"{new_id}|{title}|{author}|{category}|{created}\n")
    return new_id

def read_comments():
    comments = []
    if os.path.exists('comments.txt'):
        with open('comments.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 5:
                        comments.append({
                            'id': int(parts[0]),
                            'topic_id': int(parts[1]),
                            'author': parts[2],
                            'content': parts[3],
                            'timestamp': parts[4]
                        })
    return comments

def save_comment(topic_id, author, content):
    comments = read_comments()
    new_id = max([c['id'] for c in comments], default=0) + 1
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open('comments.txt', 'a', encoding='utf-8') as f:
        f.write(f"{new_id}|{topic_id}|{author}|{content}|{timestamp}\n")

def read_servers():
    servers = []
    if os.path.exists('servers.txt'):
        with open('servers.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) >= 3:
                        servers.append({
                            'id': int(parts[0]),
                            'name': parts[1],
                            'host': parts[2],
                            'port': int(parts[3]) if len(parts) > 3 else 25565,
                            'author': parts[4] if len(parts) > 4 else '—'
                        })
    return servers

def save_server(name, host, port, author):
    servers = read_servers()
    new_id = max([s['id'] for s in servers], default=0) + 1
    with open('servers.txt', 'a', encoding='utf-8') as f:
        f.write(f"{new_id}|{name}|{host}|{port}|{author}\n")

def read_ratings():
    ratings = []
    if os.path.exists('ratings.txt'):
        with open('ratings.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 4:
                        ratings.append({
                            'file_id': int(parts[0]),
                            'user': parts[1],
                            'rating': int(parts[2]),
                            'comment': parts[3]
                        })
    return ratings

def save_rating(file_id, username, rating, comment):
    ratings = read_ratings()
    if any(r['file_id'] == file_id and r['user'] == username for r in ratings):
        return False
    with open('ratings.txt', 'a', encoding='utf-8') as f:
        f.write(f"{file_id}|{username}|{rating}|{comment}\n")
    return True

def get_average_rating(file_id):
    ratings = [r for r in read_ratings() if r['file_id'] == file_id]
    if not ratings:
        return 0, 0
    avg = sum(r['rating'] for r in ratings) / len(ratings)
    return round(avg, 1), len(ratings)

def read_purchases():
    purchases = {}
    if os.path.exists('purchases.txt'):
        with open('purchases.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    user, file_id = line.strip().split('|')
                    if user not in purchases:
                        purchases[user] = set()
                    purchases[user].add(int(file_id))
    return purchases

def save_purchase(username, file_id):
    with open('purchases.txt', 'a', encoding='utf-8') as f:
        f.write(f"{username}|{file_id}\n")

def has_purchased(username, file_id):
    purchases = read_purchases()
    return file_id in purchases.get(username, set())

def log_transaction(username, type_, amount, description):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open('transactions.txt', 'a', encoding='utf-8') as f:
        f.write(f"{username}|{type_}|{amount}|{description}|{timestamp}\n")

def get_user_transactions(username):
    transactions = []
    if os.path.exists('transactions.txt'):
        with open('transactions.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 5 and parts[0] == username:
                        transactions.append({
                            'type': parts[1],
                            'amount': int(parts[2]),
                            'description': parts[3],
                            'timestamp': parts[4]
                        })
    return transactions

def read_promos():
    promos = {}
    if os.path.exists('promo.txt'):
        with open('promo.txt', 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    parts = line.strip().split('|')
                    if len(parts) == 3:
                        code, reward, used_by = parts
                        promos[code] = {'reward': int(reward), 'used_by': used_by}
    return promos

def save_promo(code, reward):
    with open('promo.txt', 'a', encoding='utf-8') as f:
        f.write(f"{code}|{reward}|\n")

def use_promo(code, username):
    promos = read_promos()
    if code in promos and promos[code]['used_by'] == '':
        reward = promos[code]['reward']
        with open('promo.txt', 'w', encoding='utf-8') as f:
            for c, data in promos.items():
                used = username if c == code else data['used_by']
                f.write(f"{c}|{data['reward']}|{used}\n")
        user = get_user_by_username(username)
        if user:
            update_user_stars(username, user['stars'] + reward)
            log_transaction(username, 'promo', reward, f'Promo: {code}')
        return reward
    return None

import socket
import threading
server_status_cache = {}
server_cache_time = {}

def check_server_status(host, port=25565, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except:
        return False

def get_cached_server_status(host, port=25565):
    key = f"{host}:{port}"
    now = datetime.now()
    if key not in server_cache_time or (now - server_cache_time[key]).total_seconds() > 30:
        def update_status():
            server_status_cache[key] = check_server_status(host, port)
            server_cache_time[key] = now
        threading.Thread(target=update_status, daemon=True).start()
    return server_status_cache.get(key, False)

@app.context_processor
def inject_user():
    if 'username' in session:
        user = get_user_by_username(session['username'])
        if user:
            return {'current_user': user, 'logged_in': True}
    return {'current_user': None, 'logged_in': False}

@app.route('/')
def index():
    files = read_files()
    recent_files = sorted(files, key=lambda x: x['id'], reverse=True)[:8]
    for f in recent_files:
        f['avg_rating'], f['rating_count'] = get_average_rating(f['id'])
    
    user_files = []
    if 'username' in session:
        user_files = [f for f in read_files() if f['author'] == session['username']]
        user_files = sorted(user_files, key=lambda x: x['id'], reverse=True)[:4]
        for f in user_files:
            f['avg_rating'], f['rating_count'] = get_average_rating(f['id'])
    
    return render_template('index.html', resources=recent_files, user_files=user_files)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'username' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        if len(username) < 3 or len(username) > 20:
            flash('Имя от 3 до 20 символов', 'danger')
        elif not '@' in email:
            flash('Некорректный email', 'danger')
        elif save_user(username, email, password):
            session['username'] = username
            flash('Регистрация успешна! +5 звёзд 🌟', 'success')
            return redirect(url_for('index'))
        else:
            flash('Пользователь уже существует', 'danger')
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        login_input = request.form['login'].strip()
        password = request.form['password']
        user = get_user_by_login(login_input)
        if user and check_password_hash(user['password'], password):
            session['username'] = user['username']
            flash(f'Привет, {user["username"]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Неверный логин/email или пароль', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Вы вышли', 'info')
    return redirect(url_for('index'))

@app.route('/profile')
def profile():
    if 'username' not in session:
        return redirect(url_for('login'))
    user = get_user_by_username(session['username'])
    if not user:
        session.pop('username', None)
        return redirect(url_for('logout'))
    user_files = [f for f in read_files() if f['author'] == user['username']]
    transactions = get_user_transactions(user['username'])
    return render_template('profile.html', user=user, user_files=user_files, transactions=transactions)

@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    if 'username' not in session:
        return redirect(url_for('login'))
    user = get_user_by_username(session['username'])
    if not user:
        return redirect(url_for('logout'))
    
    if request.method == 'POST':
        new_nick = request.form['nickname'].strip()
        if 3 <= len(new_nick) <= 20:
            users = read_users()
            if any(u['username'] == new_nick for u in users if u['username'] != user['username']):
                flash('Этот ник уже занят', 'danger')
            else:
                for u in users:
                    if u['username'] == user['username']:
                        u['username'] = new_nick
                        break
                write_users(users)
                session['username'] = new_nick
                flash('Ник успешно изменён!', 'success')
                return redirect(url_for('profile'))
        else:
            flash('Ник от 3 до 20 символов', 'danger')
    
    return render_template('edit_profile.html', user=user)

@app.route('/profile/promo', methods=['GET', 'POST'])
def promo():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    message = None
    message_type = None  # 'success', 'danger'
    
    if request.method == 'POST':
        code = request.form['code'].strip().upper()
        if not code:
            message = "Введите промокод!"
            message_type = "danger"
        else:
            reward = use_promo(code, session['username'])
            if reward is not None:
                message = f"✅ Промокод активирован! Вам начислено {reward} звёзд!"
                message_type = "success"
            else:
                # Проверим, существует ли такой промокод
                promos = read_promos()
                if code in promos:
                    message = "❌ Этот промокод уже использован!"
                else:
                    message = "❌ Промокод не найден или недействителен!"
                message_type = "danger"
    
    return render_template('promo.html', message=message, message_type=message_type)

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        category = request.form['category'].strip().lower()
        try:
            price = float(request.form.get('price', 0))
        except:
            price = 0
        file = request.files['file']
        cover = request.files.get('cover')
        image1 = request.files.get('image1')
        image2 = request.files.get('image2')
        image3 = request.files.get('image3')
        
        if not title or not description or not category:
            flash('Все поля обязательны', 'danger')
        elif file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            base, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], filename)):
                filename = f"{base}_{counter}{ext}"
                counter += 1
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            cover_name = ''
            if cover and cover.filename and allowed_image(cover.filename):
                cover_name = f"avatar_{session['username']}.png"
                cover.save(os.path.join(app.config['UPLOAD_FOLDER'], cover_name))
            
            images = []
            for i, img in enumerate([image1, image2, image3], 1):
                if img and img.filename and allowed_image(img.filename):
                    img_name = f"img{i}_{filename.rsplit('.', 1)[0]}.jpg"
                    img.save(os.path.join(app.config['UPLOAD_FOLDER'], img_name))
                    images.append(img_name)
            
            save_file(title, description, filename, category, price, session['username'], cover_name, images)
            flash('Файл загружен!', 'success')
            return redirect(url_for('resources'))
        else:
            flash('Недопустимый формат файла', 'danger')
    return render_template('upload.html')

@app.route('/file/edit/<int:file_id>', methods=['GET', 'POST'])
def edit_file(file_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    files = read_files()
    file_item = next((f for f in files if f['id'] == file_id), None)
    if not file_item or file_item['author'] != session['username']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('profile'))
    
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        try:
            price = float(request.form.get('price', file_item['price']))
        except:
            price = file_item['price']
        if not title or not description:
            flash('Заполните все поля', 'danger')
        else:
            files = read_files()
            for f in files:
                if f['id'] == file_id:
                    f['title'] = title
                    f['description'] = description
                    f['price'] = price
                    break
            with open('files.txt', 'w', encoding='utf-8') as f:
                for fi in files:
                    safe_desc = fi['description'].replace('\n', '\\n').replace('|', '｜')
                    safe_title = fi['title'].replace('\n', ' ').replace('|', '｜')
                    cover = fi.get('cover', '')
                    images = json.dumps(fi.get('images', []))
                    f.write(f"{fi['id']}|{safe_title}|{safe_desc}|{fi['filename']}|{fi['category']}|{fi['price']}|{fi['author']}|{fi['timestamp']}|{cover}|{images}\n")
            flash('Файл обновлён!', 'success')
            return redirect(url_for('resource', resource_id=file_id))
    
    return render_template('edit_file.html', file=file_item)

@app.route('/resources')
def resources():
    category = request.args.get('category')
    author = request.args.get('author')
    free_only = request.args.get('free')
    q = request.args.get('q', '').strip()
    
    files = read_files()
    
    if q:
        files = [f for f in files if q.lower() in f['title'].lower() or q.lower() in f['description'].lower()]
    if category:
        files = [f for f in files if f['category'] == category]
    if author:
        files = [f for f in files if f['author'] == author]
    if free_only:
        files = [f for f in files if f['price'] == 0]
    
    for f in files:
        f['avg_rating'], f['rating_count'] = get_average_rating(f['id'])
    
    files = sorted(files, key=lambda x: x['id'], reverse=True)
    return render_template('resources.html', resources=files, category=category)

@app.route('/resource/<int:resource_id>')
def resource(resource_id):
    files = read_files()
    file_item = next((f for f in files if f['id'] == resource_id), None)
    if not file_item:
        flash('Файл не найден', 'danger')
        return redirect(url_for('resources'))
    avg_rating, rating_count = get_average_rating(resource_id)
    ratings = [r for r in read_ratings() if r['file_id'] == resource_id]
    return render_template('resource.html', resource=file_item, avg_rating=avg_rating, rating_count=rating_count, ratings=ratings)

@app.route('/download/<filename>')
def download(filename):
    if 'username' not in session:
        return redirect(url_for('login'))
    buyer = get_user_by_username(session['username'])
    files = read_files()
    file_item = next((f for f in files if f['filename'] == filename), None)
    if not file_item:
        flash('Файл не найден', 'danger')
        return redirect(url_for('resources'))
    
    author = file_item['author']
    price = file_item['price']
    
    if price > 0 and not has_purchased(buyer['username'], file_item['id']):
        if buyer['stars'] < price:
            flash('Недостаточно звёзд!', 'danger')
            return redirect(url_for('resource', resource_id=file_item['id']))
        
        update_user_stars(buyer['username'], buyer['stars'] - int(price))
        
        author_user = get_user_by_username(author)
        if author_user:
            reward = int(price * 0.9)
            update_user_stars(author, author_user['stars'] + reward)
        
        save_purchase(buyer['username'], file_item['id'])
        log_transaction(buyer['username'], 'spend', -price, 'Purchase: ' + file_item['title'])
        if author_user:
            log_transaction(author, 'income', reward, 'Sale: ' + file_item['title'])
        
        flash(f'Purchase complete! Author received {reward} stars.', 'success')
    
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/rate/<int:file_id>', methods=['POST'])
def rate_file(file_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    rating = int(request.form['rating'])
    comment = request.form.get('comment', '').strip()[:200]
    if 1 <= rating <= 5:
        if save_rating(file_id, session['username'], rating, comment):
            flash('Thank you for rating!', 'success')
        else:
            flash('You already rated this file', 'warning')
    else:
        flash('Rating from 1 to 5', 'danger')
    return redirect(url_for('resource', resource_id=file_id))

@app.route('/forum')
def forum():
    cat = request.args.get('cat')
    topics = read_topics()
    if cat:
        topics = [t for t in topics if t['category'] == cat]
    topics = sorted(topics, key=lambda x: x['id'], reverse=True)
    return render_template('forum.html', topics=topics, category=cat)

@app.route('/forum/create', methods=['GET', 'POST'])
def create_topic():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title'].strip()
        category = request.form['category']
        if not title or len(title) > 150:
            flash('Title required (max 150 chars)', 'danger')
        else:
            topic_id = save_topic(title, session['username'], category)
            flash('Topic created!', 'success')
            return redirect(url_for('topic', topic_id=topic_id))
    return render_template('create_topic.html')

@app.route('/forum/topic/<int:topic_id>', methods=['GET', 'POST'])
def topic(topic_id):
    topics = read_topics()
    topic_item = next((t for t in topics if t['id'] == topic_id), None)
    if not topic_item:
        flash('Topic not found', 'danger')
        return redirect(url_for('forum'))
    comments = [c for c in read_comments() if c['topic_id'] == topic_id]
    comments = sorted(comments, key=lambda x: x['id'])
    if request.method == 'POST':
        if 'username' not in session:
            return redirect(url_for('login'))
        content = request.form['content'].strip()
        if content and len(content) <= 500:
            save_comment(topic_id, session['username'], content)
            flash('Message sent!', 'success')
            return redirect(url_for('topic', topic_id=topic_id))
        else:
            flash('Message must be 1-500 chars', 'danger')
    category_labels = {
        'help': '🆘 Help',
        'bug': '🐞 Bugs',
        'suggestion': '💡 Suggestions',
        'chat': '💬 Chat'
    }
    category_label = category_labels.get(topic_item['category'], '💬 Chat')
    return render_template('topic.html', topic=topic_item, comments=comments, category_label=category_label)

@app.route('/servers')
def servers():
    server_list = read_servers()
    for s in server_list:
        s['online'] = get_cached_server_status(s['host'], s['port'])
    return render_template('servers.html', servers=server_list)

@app.route('/servers/add', methods=['GET', 'POST'])
def add_server():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form['name'].strip()
        host = request.form['host'].strip()
        port = request.form.get('port', '25565').strip() or '25565'
        try:
            port = int(port)
        except:
            flash('Port must be a number', 'danger')
            return render_template('add_server.html')
        if not name or not host:
            flash('Fill all fields', 'danger')
        elif len(name) > 50 or len(host) > 100:
            flash('Names too long', 'danger')
        else:
            save_server(name, host, port, session['username'])
            flash('Server added!', 'success')
            return redirect(url_for('servers'))
    return render_template('add_server.html')

@app.route('/admin')
def admin():
    if 'username' not in session:
        return redirect(url_for('login'))
    user = get_user_by_username(session['username'])
    if user['email'] != 'albert2011albert2011@gmail.com':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    users = read_users()
    files = read_files()
    topics = read_topics()
    comments = read_comments()
    promos = read_promos()
    return render_template('admin.html', users=users, files=files, topics=topics, comments=comments, promos=promos)

@app.route('/admin/give_stars/<username>', methods=['POST'])
def give_stars(username):
    if 'username' not in session:
        return redirect(url_for('login'))
    admin_user = get_user_by_username(session['username'])
    if admin_user['email'] != 'albert2011albert2011@gmail.com':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    target_user = get_user_by_username(username)
    if not target_user:
        flash('User not found', 'danger')
        return redirect(url_for('admin'))
    try:
        amount = int(request.form.get('amount', 0))
        if 1 <= amount <= 10000:
            update_user_stars(username, target_user['stars'] + amount)
            flash(f'{amount} stars given to {username}', 'success')
        else:
            flash('1-10000 stars', 'danger')
    except:
        flash('Error', 'danger')
    return redirect(url_for('admin'))

@app.route('/admin/delete_user/<username>', methods=['POST'])
def delete_user(username):
    if 'username' not in session:
        return redirect(url_for('login'))
    admin_user = get_user_by_username(session['username'])
    if admin_user['email'] != 'albert2011albert2011@gmail.com':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    if username == 'albert2011albert2011@gmail.com':
        flash('Cannot delete yourself!', 'danger')
        return redirect(url_for('admin'))
    users = read_users()
    users = [u for u in users if u['username'] != username]
    write_users(users)
    files = read_files()
    files = [f for f in files if f['author'] != username]
    with open('files.txt', 'w', encoding='utf-8') as f:
        for fi in files:
            safe_desc = fi['description'].replace('\n', '\\n').replace('|', '｜')
            safe_title = fi['title'].replace('\n', ' ').replace('|', '｜')
            f.write(f"{fi['id']}|{safe_title}|{safe_desc}|{fi['filename']}|{fi['category']}|{fi['price']}|{fi['author']}|{fi['timestamp']}|{fi.get('cover', '')}|{json.dumps(fi.get('images', []))}\n")
    topics = read_topics()
    topics = [t for t in topics if t['author'] != username]
    with open('topics.txt', 'w', encoding='utf-8') as f:
        for t in topics:
            f.write(f"{t['id']}|{t['title']}|{t['author']}|{t['category']}|{t['created']}\n")
    comments = read_comments()
    comments = [c for c in comments if c['author'] != username]
    with open('comments.txt', 'w', encoding='utf-8') as f:
        for c in comments:
            f.write(f"{c['id']}|{c['topic_id']}|{c['author']}|{c['content']}|{c['timestamp']}\n")
    flash(f'User {username} deleted', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/delete_file/<int:file_id>', methods=['POST'])
def delete_file(file_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    admin_user = get_user_by_username(session['username'])
    if admin_user['email'] != 'albert2011albert2011@gmail.com':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    files = read_files()
    file_to_delete = None
    for f in files:
        if f['id'] == file_id:
            file_to_delete = f
            break
    if not file_to_delete:
        flash('File not found', 'danger')
        return redirect(url_for('admin'))
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file_to_delete['filename'])
    if os.path.exists(filepath):
        os.remove(filepath)
    if file_to_delete.get('cover'):
        cover_path = os.path.join(app.config['UPLOAD_FOLDER'], file_to_delete['cover'])
        if os.path.exists(cover_path):
            os.remove(cover_path)
    for img in file_to_delete.get('images', []):
        img_path = os.path.join(app.config['UPLOAD_FOLDER'], img)
        if os.path.exists(img_path):
            os.remove(img_path)
    files = [f for f in files if f['id'] != file_id]
    with open('files.txt', 'w', encoding='utf-8') as f:
        for fi in files:
            safe_desc = fi['description'].replace('\n', '\\n').replace('|', '｜')
            safe_title = fi['title'].replace('\n', ' ').replace('|', '｜')
            f.write(f"{fi['id']}|{safe_title}|{safe_desc}|{fi['filename']}|{fi['category']}|{fi['price']}|{fi['author']}|{fi['timestamp']}|{fi.get('cover', '')}|{json.dumps(fi.get('images', []))}\n")
    flash(f'File "{file_to_delete["title"]}" deleted', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/create_promo', methods=['POST'])
def create_promo():
    if 'username' not in session:
        return redirect(url_for('login'))
    user = get_user_by_username(session['username'])
    if user['email'] != 'albert2011albert2011@gmail.com':
        return redirect(url_for('index'))
    reward = int(request.form['reward'])
    code = secrets.token_urlsafe(8).upper()
    save_promo(code, reward)
    flash(f'Promo created: {code} for {reward} stars', 'success')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    for f in ['user.txt', 'files.txt', 'topics.txt', 'comments.txt', 'servers.txt', 'ratings.txt', 'purchases.txt', 'transactions.txt', 'promo.txt']:
        if not os.path.exists(f):
            open(f, 'w', encoding='utf-8').close()
    app.run(debug=True, host='0.0.0.0', port=21480)