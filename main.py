from datetime import date
from flask import Flask, abort, render_template, redirect, url_for, flash
from flask_bootstrap import Bootstrap5
from flask_ckeditor import CKEditor
from flask_gravatar import Gravatar
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user , login_required
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, Text, ForeignKey
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
import os
from dotenv import load_dotenv
from datetime import date
# Import your forms from the forms.py
from forms import CreatePostForm
from forms import RegisterForm
from forms import LoginForm
from forms import CommentForm
from forms import ContactForm
from datetime import date
load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get("secret_key")
ckeditor = CKEditor(app)
Bootstrap5(app)
from datetime import date

@app.context_processor
def inject_date():
    return {
        "date": date
    }

def author_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        post = db.get_or_404(BlogPost, kwargs["post_id"])

        if post.author_id != current_user.id:
            abort(403)

        return f(*args, **kwargs)
    return decorated
my_email = os.environ.get("email")
my_email_password = os.environ.get("password")
# TODO: Configure Flask-Login
# CREATE DATABASE
class Base(DeclarativeBase):
    pass
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DB_URI",
    "sqlite:///posts.db"
)
db = SQLAlchemy(model_class=Base)
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    # One user -> many posts
    posts: Mapped[list["BlogPost"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )

    # One user -> many comments
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )


class BlogPost(db.Model):
    __tablename__ = "blog_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    title: Mapped[str] = mapped_column(
        String(250),
        unique=True,
        nullable=False
    )

    subtitle: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    date: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    body: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    img_url: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    # Many posts -> one user
    author: Mapped["User"] = relationship(
        back_populates="posts"
    )

    # One post -> many comments
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan"
    )


class Comment(db.Model):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    post_id: Mapped[int] = mapped_column(
        ForeignKey("blog_posts.id"),
        nullable=False
    )

    # Many comments -> one user
    author: Mapped["User"] = relationship(
        back_populates="comments"
    )

    # Many comments -> one post
    post: Mapped["BlogPost"] = relationship(
        back_populates="comments"
    )


with app.app_context():
    db.create_all()


# TODO: Use Werkzeug to hash the user's password when creating a new user.
@app.route('/register',methods = ['GET','POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        name = (form.name.data or "").strip()
        email = (form.email.data or "").strip()
        password = form.password.data or ""
        safe_password  = generate_password_hash(
            password = password,
            method="scrypt",
            salt_length=16
        )
        user = User.query.filter_by(email = email).first()
        if user:
            flash("Sorry, this Email is alredy registered","danger")
            return redirect(url_for('register'))
        else:
            new_user = User(
                email = email,
                name = name,
                password = safe_password
            )
            db.session.add(new_user)
            db.session.commit()
            return redirect(url_for('login'))
    return render_template("register.html",form = form)


# TODO: Retrieve a user from the database based on their email.
@app.route('/login',methods = ['GET','POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        email = (form.email.data or "").strip()
        password = form.password.data or ""
        user = User.query.filter_by(email = email).first()
        if not user or not check_password_hash(user.password , password):
            flash("Invalid email and password or Your not registered", "danger")
            return redirect(url_for('login'))
        else:
            login_user(user)
            return redirect(url_for('get_all_posts'))
    return render_template("login.html",form = form)


@app.route('/logout')
def logout():
    logout_user()
    flash("You have been Logout","info")
    return redirect(url_for('get_all_posts'))


@app.route('/')
def get_all_posts():
    result = db.session.execute(db.select(BlogPost))
    posts = result.scalars().all()
    return render_template("index.html", all_posts=posts)


# TODO: Allow logged-in users to comment on posts
@app.route("/post/<int:post_id>" , methods = ["GET","POST"])
def show_post(post_id):
    requested_post = db.get_or_404(BlogPost, post_id)
    form = CommentForm()
    if form.validate_on_submit():
        if not current_user.is_authenticated:
            flash("Sorry, you have to login first" , "info")
            return redirect(url_for("login"))
        new_comment  = Comment(
            text = form.comment.data or "",
            author = current_user,
            post = requested_post
        )
        db.session.add(new_comment)
        db.session.commit()
        return redirect(url_for('show_post', post_id = post_id))
    return render_template("post.html", post=requested_post , comment_form = form ,current_user = current_user)


# TODO: Use a decorator so only an admin user can create a new post
@app.route("/new-post", methods=["GET", "POST"])
def add_new_post():
    if not current_user.is_authenticated:
        flash("Sorry, you have to login first" , "info")
        return redirect(url_for('login'))
    form = CreatePostForm()
    if form.validate_on_submit():
        new_post = BlogPost(
            title=form.title.data,
            subtitle=form.subtitle.data,
            body=form.body.data,
            img_url=form.img_url.data,
            date=date.today().strftime("%B %d, %Y"),
            author = current_user
        )
        db.session.add(new_post)
        db.session.commit()
        return redirect(url_for("get_all_posts"))
    return render_template("make-post.html", form=form)


# TODO: Use a decorator so only an admin user can edit a post
@app.route("/edit-post/<int:post_id>", methods=["GET", "POST"])
@author_required
@login_required
def edit_post(post_id):
    post = db.get_or_404(BlogPost, post_id)
    edit_form = CreatePostForm(
        title=post.title,
        subtitle=post.subtitle,
        img_url=post.img_url,
        body=post.body
    )
    if edit_form.validate_on_submit():
        post.title = edit_form.title.data
        post.subtitle = edit_form.subtitle.data
        post.img_url = edit_form.img_url.data
        post.body = edit_form.body.data
        db.session.commit()
        return redirect(url_for("show_post", post_id=post.id))
    return render_template("make-post.html", form=edit_form, is_edit=True)


# TODO: Use a decorator so only an admin user can delete a post
@app.route("/delete/<int:post_id>")
@author_required
@login_required
def delete_post(post_id):
    if(not current_user.is_authenticated):
        flash("Sorry you have to login first" , "info")
        return redirect(url_for('login'))
    post_to_delete = db.get_or_404(BlogPost, post_id)
    db.session.delete(post_to_delete)
    db.session.commit()
    return redirect(url_for('get_all_posts'))


@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()

    if form.validate_on_submit():
        try:
            with smtplib.SMTP("smtp.gmail.com", 587) as connection:
                connection.starttls()
                connection.login(user=my_email, password=my_email_password)
                print("EMAIL_USER:", os.environ.get("EMAIL_USER"))
                print("EMAIL_PASS:", os.environ.get("EMAIL_PASS"))
                print("Password length:", len(os.environ.get("EMAIL_PASS", "")))
                connection.sendmail(
                    from_addr=my_email,
                    to_addrs="harshbaghel0078@gmail.com",
                    msg=f"Subject: Blog Contact\n\n"
                        f"Name: {form.name.data}\n"
                        f"Email: {form.email.data}\n"
                        f"Phone: {form.number.data}\n"
                        f"Message: {form.message.data}"
                )

            flash("Message sent successfully!", "success")
            return redirect(url_for("contact"))

        except Exception as e:
            print("Error:", e)
            flash("Failed to send message. Try again.", "danger")

    return render_template("contact.html", form=form)
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

if __name__ == "__main__":
    app.run(debug=True, port=5002)
