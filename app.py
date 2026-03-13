from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, timezone, timedelta

# 1. 앱 설정
app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///qna.db'

# 2. DB 및 로그인 매니저 초기화
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# 3. 데이터베이스 모델 정의
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(50))
    is_admin = db.Column(db.Boolean, default=False)

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reply = db.Column(db.Text)
    status = db.Column(db.String(20), default='답변대기')
    author = db.relationship('User', backref=db.backref('posts', lazy=True))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# 4. 라우트 (로그인 및 로그아웃)
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            login_user(user)
            return redirect(url_for('board_list'))
        flash('아이디 또는 비밀번호가 틀렸습니다.')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# 임시 게시판 목록 (다음 단계를 위해 생성)
@app.route('/board')
@login_required
def board_list():
    page = request.args.get('page', 1, type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # 기본 쿼리 생성
    query = Post.query

    # 기간 조회 로직 추가
    if start_date and end_date:
        # 문자열로 들어온 날짜를 datetime 객체로 변환 (시작일 00:00:00 ~ 종료일 23:59:59)
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
        query = query.filter(Post.created_at.between(start_dt, end_dt))

    pagination = query.order_by(Post.created_at.desc()).paginate(page=page, per_page=3)
    posts = pagination.items
    from datetime import timedelta
    return render_template('board_list.html', posts=posts, pagination=pagination, 
                           start_date=start_date, end_date=end_date, timedelta=timedelta)

# 5. 글 쓰기 기능
@app.route('/write', methods=['GET', 'POST'])
@login_required
def write():
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        
        # 새로운 게시글 객체 생성
        new_post = Post(
            title=title, 
            content=content, 
            author_id=current_user.id,
            status='답변대기'
        )
        db.session.add(new_post)
        db.session.commit()
        return redirect(url_for('board_list'))
        
    return render_template('write.html')

# 6. 상세 보기 및 글 수정 기능 + 답변 등록 기능
@app.route('/post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    
    # POST 요청: 글 수정 (저장 버튼 클릭 시)
    if request.method == 'POST':
        if current_user.is_admin:
            # 관리자인 경우: 답변 저장 및 상태 업데이트
            reply_content = request.form.get('reply')
            post.reply = reply_content
            post.status = '답변완료'
            db.session.commit()
            return redirect(url_for('board_list'))
        elif post.author_id == current_user.id:
            # 일반 사용자인 경우: 본인 글 수정
            post.title = request.form.get('title')
            post.content = request.form.get('content')
            db.session.commit()
            return redirect(url_for('board_list'))
        else:
            flash("본인이 작성한 글만 수정할 수 있습니다.")
            return redirect(url_for('board_list'))
    
    # GET 요청: 상세 페이지 보여주기
    from datetime import timedelta
    return render_template('post_detail.html', post=post, timedelta=timedelta)

# 7. 글 삭제 기능
@app.route('/post/<int:post_id>/delete', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    # 본인 확인
    if post.author_id != current_user.id:
        flash("본인이 작성한 글만 삭제할 수 있습니다.")
    else:
        db.session.delete(post)
        db.session.commit()
    
    return redirect(url_for('board_list'))

# DB 생성 및 초기 데이터 주입
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        test_user1 = User(username='IFT0001', password='IFT123!!', name='홍길동', is_admin=False)
        test_user2 = User(username='user2', password='user123!!', name='김순자', is_admin=False)
        admin_user = User(username='admin', password='admin123!!', name='김관리', is_admin=True)
        
        db.session.add_all([test_user1, test_user2, admin_user])
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)
